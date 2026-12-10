#!/usr/bin/env bash
# Read-only. Reports every pod checked and every pod denied by the ops-api pod-image webhook (podimage.validator.ops-api.argocd) in evn.
# Source: live ops-api logs (exact per-request decisions, only since the current ops-api pod started; replaced pods are not visible).
# EKS audit log (CloudWatch) was dropped: the jumpbox role is denied logs:FilterLogEvents, GetLogEvents and StartQuery.
# Run on the jumpbox with the evn kube context selected: bash alv_pod_admission_report.sh
# Only writes under $WORKDIR. Optional overrides: WORKDIR, NS, STATE_LOOKUPS.
set -uo pipefail

WORKDIR="${WORKDIR:-/tmp/wk}"
NS="${NS:-argocd}"
OUT="$WORKDIR/alv-report-summary.txt"
LIVE="$WORKDIR/alv-live-decisions.tsv"
mkdir -p "$WORKDIR"
command -v jq >/dev/null || { echo "ERROR: jq not found" >&2; exit 1; }
exec > >(tee "$OUT") 2>&1

section() { echo; echo "===== $* ====="; }

section "context"
echo "kube_context=$(kubectl config current-context)"
kubectl get validatingwebhookconfiguration argo-wf-validating-webhook \
  -o jsonpath='{range .webhooks[*]}{.name} {.clientConfig.service.path} failurePolicy={.failurePolicy} timeout={.timeoutSeconds}{"\n"}{end}'
# Scope comes from the live webhook so the report follows whatever is deployed.
SCOPE=$(kubectl get validatingwebhookconfiguration argo-wf-validating-webhook -o json \
  | jq -c '.webhooks[] | select(.name == "podimage.validator.ops-api.argocd") | {rules, namespaceSelector, objectSelector}')
[ -n "$SCOPE" ] || { echo "ERROR: podimage.validator.ops-api.argocd not found in argo-wf-validating-webhook"; exit 1; }
echo "podimage_scope=$SCOPE"
EXCL_NS_JSON=$(jq -c '[.namespaceSelector.matchExpressions[]? | select(.key == "kubernetes.io/metadata.name" and .operator == "NotIn") | .values[]]' <<< "$SCOPE")
EXCL_APP_JSON=$(jq -c '[.objectSelector.matchExpressions[]? | select(.key == "app" and .operator == "NotIn") | .values[]]' <<< "$SCOPE")
echo "scope: all namespaces except $EXCL_NS_JSON; pods labelled app in $EXCL_APP_JSON are exempt"
kubectl -n "$NS" get cm ops-api-cm -o jsonpath='{.data.alv\.txt}' | awk -F: 'NF==2 && $1!=""' > "$WORKDIR/alv-live.txt"
echo "live_alv_entries=$(wc -l < "$WORKDIR/alv-live.txt")"
kubectl -n "$NS" get pods -l app=ops-api \
  -o jsonpath='{range .items[*]}{.metadata.name} started={.status.startTime} restarts={.status.containerStatuses[?(@.name=="ops-api")].restartCount} image={.spec.containers[?(@.name=="ops-api")].image}{"\n"}{end}'

# ---------- live ops-api logs ----------
# Columns: time, ops_api_pod, event, ns/pod, user_or_operation, detail
# event: received (every pod AdmissionReview), allowed / denied (script ran), errorhere (failed open), disabled (toggle off)
section "live ops-api logs"
: > "$LIVE"
for p in $(kubectl -n "$NS" get pods -l app=ops-api -o jsonpath='{.items[*].metadata.name}'); do
  for prev in "" "--previous"; do
    kubectl -n "$NS" logs "$p" -c ops-api $prev 2>/dev/null | awk -v p="$p${prev:+(prev)}" '
      function flush() { if (pend != "") { print pend "\t" reasons; pend = ""; reasons = "" } }
      /^[0-9][0-9][0-9][0-9]\/[0-9][0-9]\/[0-9][0-9] / {
        flush(); ts = $1 " " $2
        if ($3 == "AdmissionReview" && $5 == "Kind=Pod," && $NF ~ /^User=/) {
          ns = $6; sub(/^Namespace=/, "", ns); nm = $7; sub(/^Name=/, "", nm); op = $9; sub(/^Operation=/, "", op)
          print ts "\t" p "\treceived\t" ns "/" nm "\t" op "\t" substr($NF, 6); next }
        if ($3 == "validatePodImage" && $4 == "allowed") { d = $0; sub(/.* images=/, "", d); print ts "\t" p "\tallowed\t" $5 "\t-\t" d; next }
        if ($3 == "validatePodImage" && $4 == "denied") {
          u = $6; sub(/^user=/, "", u); sub(/:$/, "", u); r = $0; sub(/.* user=[^ ]*: /, "", r)
          pend = ts "\t" p "\tdenied\t" $5 "\t" u; reasons = r; next }
        if ($3 == "ERRORHERE" && $4 == "validatePodImage") {
          d = $0; sub(/^[^ ]+ [^ ]+ ERRORHERE validatePodImage /, "", d); k = "-"
          if (match(d, /(pod|for) [^ :]+\/[^ :]+/)) { k = substr(d, RSTART, RLENGTH); sub(/^(pod|for) /, "", k) }
          print ts "\t" p "\terrorhere\t" k "\t-\t" d; next }
        if ($0 ~ /IS_PODIMAGECHECK_ENABLED != Y/) { print ts "\t" p "\tdisabled\t" $NF "\t-\t-"; next }
        next }
      # Only script reason lines continue a deny; ops-api also writes undated HTTP access lines.
      /: (below ALV minimum |digest pins are not allowed|tag .* is not X\.Y\.Z)/ { if (pend != "") reasons = reasons " | " $0 }
      END { flush() }' >> "$LIVE"
  done
done
sort -o "$LIVE" "$LIVE"
if [ -s "$LIVE" ]; then
  echo "window: $(head -1 "$LIVE" | cut -f1) to $(tail -1 "$LIVE" | cut -f1) (current ops-api pod only; replaced pods are not visible)"
else
  echo "window: no pod-image log lines found"
fi
cnt() { awk -F'\t' -v e="$1" '$3 == e' "$LIVE" | wc -l; }
for e in received allowed denied errorhere disabled; do echo "$e=$(cnt "$e")"; done
echo "--- live denied and errorhere rows"
awk -F'\t' '$3=="denied"||$3=="errorhere"' "$LIVE" || true

# Pair each received row with a decision row for the same ns/pod (oldest first). The handler logs "received" before the
# script runs (up to the 30s webhook timeout), so a leftover near the end of its ops-api log may just not be written yet.
PENDING_SECS=30
NODEC="$WORKDIR/alv-live-no-decision.tsv"
declare -A last_s=()
while IFS=$'\t' read -r p t; do last_s[$p]=$(date -u -d "$t" +%s); done \
  < <(awk -F'\t' '{ last[$2] = $1 } END { for (p in last) print p "\t" last[p] }' "$LIVE")
awk -F'\t' '
  $3 == "received" { n[$4]++; q[$4, n[$4]] = $1 "\t" $2 "\t" $4 "\t" $5 "\t" $6; next }
  $3 == "allowed" || $3 == "denied" || $3 == "errorhere" || $3 == "disabled" { d[$4]++ }
  END { for (k in n) for (i = (d[k] + 1); i <= n[k]; i++) print q[k, i] }' "$LIVE" | sort \
  | while IFS=$'\t' read -r t p key op user; do
      if (( ${last_s[$p]} - $(date -u -d "$t" +%s) < PENDING_SECS )); then
        st=pending; why="decision not logged yet when read"
      else
        st=no_check
        # The only silent-allow paths in DF opsapi/ops_api_docker.go validatePodImage (origin/master 2f031831).
        case "$op" in
          UPDATE) why="UPDATE added no new image, all images already on the pod (ops_api_docker.go:515-536)" ;;
          CREATE) why="CREATE with no container images in the spec (ops_api_docker.go:534)" ;;
          *)      why="operation $op is not CREATE or UPDATE (ops_api_docker.go:505)" ;;
        esac
      fi
      printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$t" "$p" "$key" "$op" "$user" "$st" "$why"
    done > "$NODEC"
echo "--- live received without a logged decision (time, ops_api_pod, ns/pod, operation, user, status, reason, pod_state_now)"
echo "    no_check = allowed by the handler without a log line; reason is the handler code path for that operation"
echo "    pending  = within ${PENDING_SECS}s of the end of that ops-api log; decision not written yet when read, or ops-api stopped"
echo "    pod_state_now is read now, not at request time. ops-api does not log what an UPDATE changed."
STATE_LOOKUPS="${STATE_LOOKUPS:-50}"; i=0
while IFS=$'\t' read -r t p key op user st why; do
  i=$((i + 1))
  if [ "$i" -gt "$STATE_LOOKUPS" ]; then state="not looked up (STATE_LOOKUPS=$STATE_LOOKUPS)"
  else
    state=$(kubectl -n "${key%%/*}" get pod "${key#*/}" -o jsonpath='owner={.metadata.ownerReferences[0].kind}/{.metadata.ownerReferences[0].name} phase={.status.phase} deleting={.metadata.deletionTimestamp} finalizers={.metadata.finalizers}' 2>/dev/null) \
      || state="pod no longer exists"
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$t" "$p" "$key" "$op" "$user" "$st" "$why" "$state"
done < "$NODEC"

# Box table from "label<TAB>value" lines on stdin; first line is the header.
box_table() {
  awk -F'\t' '
    function rep(c, n,   s) { s = ""; while (n-- > 0) s = s c; return s }
    function rule(a, b, c) { return a rep("─", w1 + 2) b rep("─", w2 + 2) c }
    { l[NR] = $1; v[NR] = $2; if (length($1) > w1) w1 = length($1); if (length($2) > w2) w2 = length($2) }
    END {
      fmt = "│ %-" w1 "s │ %-" w2 "s │\n"
      print rule("┌", "┬", "┐")
      for (i = 1; i <= NR; i++) { printf fmt, l[i], v[i]; print (i < NR ? rule("├", "┼", "┤") : rule("└", "┴", "┘")) }
    }'
}
by_col() { awk -F'\t' -v c="$1" -v s="$2" '$6 == s { n[$c]++ } END { for (k in n) { printf "%s%s=%d", sep, k, n[k]; sep = ", " } }' "$NODEC"; }

n_rec=$(cnt received); n_all=$(cnt allowed); n_den=$(cnt denied); n_err=$(cnt errorhere); n_dis=$(cnt disabled)
n_nochk=$(awk -F'\t' '$6 == "no_check"' "$NODEC" | wc -l); n_pend=$(awk -F'\t' '$6 == "pending"' "$NODEC" | wc -l)
section "summary: ops-api live logs $(head -1 "$LIVE" | cut -f1) to $(tail -1 "$LIVE" | cut -f1) (current ops-api pod only)"
{
  printf 'Event\tCount\n'
  printf 'Received\t%s\n' "$n_rec"
  printf 'Allowed\t%s\n' "$n_all"
  printf 'Denied\t%s\n' "$n_den"
  # Image paths shortened to the name; full rows are listed above.
  awk -F'\t' '$3 == "denied" { r = $6; gsub(/[^ |\[]*\.[^ |\[]*\//, "", r); printf "\t%s %s: %s\n", $1, $4, r }' "$LIVE"
  printf 'Fail-opens (ERRORHERE)\t%s\n' "$n_err"
  awk -F'\t' '$3 == "errorhere" { r = $6; gsub(/[^ |\[]*\.[^ |\[]*\//, "", r); printf "\t%s %s: %s\n", $1, $4, r }' "$LIVE"
  printf 'Check disabled\t%s\n' "$n_dis"
  if [ "$n_nochk" -gt 0 ]; then
    printf 'No image check\t%s\n' "$n_nochk"
    awk -F'\t' '$6 == "no_check" { n[$7]++ } END { for (r in n) printf "\treason: %s = %d\n", r, n[r] }' "$NODEC"
    printf '\tby user: %s\n' "$(by_col 5 no_check)"
  else
    printf 'No image check\t0\n'
  fi
  if [ "$n_pend" -gt 0 ]; then
    printf 'Pending at log end\t%s (decision not logged yet; re-run to resolve: %s)\n' "$n_pend" "$(awk -F'\t' '$6 == "pending" { printf "%s%s", sep, $3; sep = " " }' "$NODEC")"
  else
    printf 'Pending at log end\t0\n'
  fi
  printf 'Balance check\t%s (received - allowed - denied - fail-opens - disabled - no check - pending; expect 0)\n' \
    "$(( n_rec - n_all - n_den - n_err - n_dis - n_nochk - n_pend ))"
} | box_table

echo; echo "Saved: $OUT, $LIVE, $NODEC"
