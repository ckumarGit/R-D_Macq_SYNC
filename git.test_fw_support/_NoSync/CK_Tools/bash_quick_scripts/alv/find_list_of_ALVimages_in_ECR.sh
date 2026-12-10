#!/usr/bin/env bash
# Read-only. Lists pod images whose name (after last '/') is in ALV, split into own ECR (MY_ECR_REPO) vs other registry.
# ALV is read from the live ops-api-cm ConfigMap (alv.txt), so it must already be deployed;
# use find_list_of_ALVimages_in_ECR_hardcoded.sh until then. MY_ECR_REPO default is hardcoded below.
# Only writes under $WORKDIR. Run on the jumpbox with the evn kube context selected.
# Optional overrides: WORKDIR, MY_ECR_REPO, SKIP_ECR=1 (skip the aws ecr repo check).
set -euo pipefail

WORKDIR="${WORKDIR:-/tmp/wk}"
ECR="${MY_ECR_REPO:-842602630922.dkr.ecr.ap-southeast-2.amazonaws.com/quasar.dataeks.evn.ecr}"
ECR="${ECR%/}"
mkdir -p "$WORKDIR"

NS=$(kubectl get cm -A --field-selector metadata.name=ops-api-cm -o jsonpath='{.items[*].metadata.namespace}' 2>/dev/null | awk '{print $1}')
[ -n "$NS" ] || { echo "ERROR: configmap ops-api-cm not found in any namespace" >&2; exit 1; }
kubectl -n "$NS" get cm ops-api-cm -o jsonpath='{.data.alv\.txt}' | awk -F: 'NF==2 && $1!="" {gsub(/[ \t]/,""); print}' > "$WORKDIR/alv.txt"
[ -s "$WORKDIR/alv.txt" ] || { echo "ERROR: alv.txt missing or empty in $NS/ops-api-cm (not merged yet? use find_list_of_ALVimages_in_ECR_hardcoded.sh)" >&2; exit 1; }

echo "context=$(kubectl config current-context) ns=$NS ecr=$ECR alv_entries=$(wc -l < "$WORKDIR/alv.txt")"

kubectl get pods -A -o jsonpath='{range .items[*]}{.metadata.namespace}/{.metadata.name}{" "}{range .spec.containers[*]}{.image}{" "}{end}{range .spec.initContainers[*]}{.image}{" "}{end}{range .spec.ephemeralContainers[*]}{.image}{" "}{end}{"\n"}{end}' > "$WORKDIR/pods.txt"

awk -v ecr="$ECR/" '
  NR==FNR { split($0,a,":"); alv[a[1]]=a[2]; next }
  { for (i=2;i<=NF;i++) { img=$i; ref=img; sub(/.*\//,"",ref); sub(/@.*/,"",ref); name=ref; sub(/:.*/,"",name)
      if (!(name in alv)) continue
      src=(index(img,ecr)==1)?"own":"other"
      print src "\t" name "\t" alv[name] "\t" img "\t" $1 } }' "$WORKDIR/alv.txt" "$WORKDIR/pods.txt" \
  | sort -u > "$WORKDIR/alv-pod-images.txt"

echo
echo "== distinct ALV-named images by source"
cut -f1,4 "$WORKDIR/alv-pod-images.txt" | sort -u | cut -f1 | sort | uniq -c

echo
echo "== per ALV name: distinct images from own ECR / other registry"
awk -F'\t' '!seen[$1 FS $4]++ { c[$2 FS $1]++; n[$2]=1 }
  END { for (k in n) printf "%-34s own=%d other=%d\n", k, c[k FS "own"]+0, c[k FS "other"]+0 }' "$WORKDIR/alv-pod-images.txt" | sort

echo
echo "== ALV-named images NOT from own ECR (image <tab> pod)"
awk -F'\t' '$1=="other" { print $4 "\t" $5 }' "$WORKDIR/alv-pod-images.txt"

awk -F'\t' '
  BEGIN { print "source\tname\talv_min\timage\tpod" }
  { ref=$4; sub(/.*\//,"",ref); sub(/@.*/,"",ref); tag=(ref ~ /:/) ? ref : ""; sub(/^[^:]*:/,"",tag)
    if (tag !~ /^[0-9]+\.[0-9]+\.[0-9]+$/) next
    split(tag,a,"."); split($3,b,".")
    for (i=1;i<=3;i++) {
      if (a[i]+0 < b[i]+0) { print; break }
      if (a[i]+0 > b[i]+0) break
    } }' "$WORKDIR/alv-pod-images.txt" > "$WORKDIR/alv-pod-images-below-min.txt"

echo
echo "== ALV names with no pod in cluster"
cut -d: -f1 "$WORKDIR/alv.txt" | sort -u > "$WORKDIR/alv-names.txt"
cut -f2 "$WORKDIR/alv-pod-images.txt" | sort -u | comm -23 "$WORKDIR/alv-names.txt" -

echo
echo "== ALV names with no repo under own ECR"
if [ "${SKIP_ECR:-0}" = "1" ]; then
  echo "skipped (SKIP_ECR=1)"
elif ! aws sts get-caller-identity >/dev/null 2>&1; then
  echo "skipped (no AWS credentials on this shell)"
else
  REGION=$(echo "$ECR" | cut -d. -f4)
  PREFIX="${ECR#*/}"
  while read -r n; do
    aws ecr describe-repositories --region "$REGION" --repository-names "$PREFIX/$n" >/dev/null 2>&1 || echo "$n"
  done < "$WORKDIR/alv-names.txt"
fi

echo
echo "detail (source, name, alv_min, image, pod): $WORKDIR/alv-pod-images.txt"
echo "below ALV minimum, with header ($(($(wc -l < "$WORKDIR/alv-pod-images-below-min.txt") - 1)) rows): $WORKDIR/alv-pod-images-below-min.txt"
