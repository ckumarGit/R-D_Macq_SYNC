# Pod & Argo Workflow History — Cheat Sheet

How to find pods created in the past (even deleted ones), their image version, creation time, and who triggered them.

Tested on jumpbox `dataeks:evn:139`, cluster `quasar_dataeks_evn_eks_11`, region `ap-southeast-2`.

---

## TL;DR — What works and what doesn't

| Source | Shows deleted pods? | Created time | Image | Who created | Works from jumpbox? |
|---|---|---|---|---|---|
| `kubectl get pods` | No | Yes | Yes | No | Yes |
| `kubectl get events` | Only ~1 hour | Yes | Yes | No | Yes |
| **Prometheus** (kube-state-metrics) | **Yes** (by retention) | Yes | Yes | Owner only (e.g. Workflow/ReplicaSet) | **Yes** |
| **Argo Server archive** | **Yes** (workflows) | Yes | via steps | Only if submitted via UI with SSO | **Yes** (with masterrole token) |
| EKS audit logs (CloudWatch) | Yes | Yes | Yes | **Yes — real username** | **No** — no `logs:*` permission |

**Best option:** Prometheus for pod history + Argo archive for workflow details.

---

## 1. Live pods only (kubectl)

`kubectl` only knows pods that still exist. Deleted pods are gone from the API.

```bash
kubectl get pods -A -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,IMAGE:.spec.containers[*].image' | grep automation
```

Recent events (kept only ~1 hour):

```bash
kubectl get events -A --field-selector involvedObject.kind=Pod,reason=Pulled \
  -o custom-columns='TIME:.lastTimestamp,NS:.metadata.namespace,POD:.involvedObject.name,MSG:.message' | grep automation
```

---

## 2. Pod history from Prometheus (recommended)

### Step 1 — Port-forward Prometheus (run once, keep it running)

```bash
kubectl -n monitoring port-forward svc/prometheus 9090:9090 > /tmp/prom-pf.log 2>&1 &
cat /tmp/prom-pf.log     # should say: Forwarding from 127.0.0.1:9090
```

> Wait until you see "Forwarding from…" before running curl, otherwise you get empty output.

### Step 2 — List pods by image version, with created time and owner

Edit the first line to set your version range and time window.

```bash
MIN=0.0.0; MAX=0.0.91; RANGE=48h
Q="max by (namespace,pod,container,image) (max_over_time(kube_pod_container_info{image=~\".*automation-image.*\"}[$RANGE]))
 * on(namespace,pod) group_left max by (namespace,pod) (max_over_time(kube_pod_created[$RANGE]))
 * on(namespace,pod) group_left(owner_kind,owner_name) max by (namespace,pod,owner_kind,owner_name) (max_over_time(kube_pod_owner[$RANGE]))"
{
  printf 'CREATED\tNAMESPACE\tPOD\tCONTAINER\tOWNER\tTAG\tIMAGE\n'
  curl -sG 'http://localhost:9090/api/v1/query' --data-urlencode "query=$Q" \
  | jq -r --arg min "$MIN" --arg max "$MAX" '
    def v: split(".") | map(tonumber);
    .data.result[]
    | (.metric.image | split(":")[-1]) as $tag
    | select($tag | test("^[0-9]+(\\.[0-9]+)*$"))
    | select(($tag|v) >= ($min|v) and ($tag|v) < ($max|v))
    | [(.value[1]|tonumber|todate), .metric.namespace, .metric.pod, .metric.container,
       "\(.metric.owner_kind)/\(.metric.owner_name)", $tag, .metric.image] | @tsv' \
  | sort
} | column -t -s $'\t'
```

**Tips**

- Version filter is `MIN <= tag < MAX`. Compared numerically, so `0.0.100 > 0.0.91`.
- All versions: `MIN=0 MAX=999`.
- Look further back: `RANGE=7d`.
- Non-numeric tags (e.g. `latest`) are skipped.
- `OWNER` = what controller made the pod (`Workflow/...`, `ReplicaSet/...`). Not a human username.

---

## 3. Workflow details from Argo Server archive

The `argo` CLI on the jumpbox talks to Kubernetes directly, so `argo archive ...` fails with:
`this is impossible if you are not using the Argo Server`.
Easiest fix: call the Argo Server REST API with `curl`.

### Step 1 — Port-forward the Argo Server

There are two services in `auth`. Only **`argo-workflows-server`** is live (`argo-server` has no endpoints).

```bash
kubectl -n auth port-forward svc/argo-workflows-server 2746:2746 > /tmp/argo-pf.log 2>&1 &
cat /tmp/argo-pf.log     # should say: Forwarding from 127.0.0.1:2746
```

> Server is plain **HTTP**. Don't hit it with `https://` — that can kill the port-forward.

### Step 2 — Get a token that the cluster accepts

Must use **masterrole** (same as kubectl's kubeconfig). A token from the jumpbox role gets `Unauthorized`.

```bash
export ARGO_TOKEN="Bearer $(aws eks get-token --cluster-name quasar_dataeks_evn_eks_11 \
  --role-arn arn:aws:iam::842602630922:role/syd.quasar.dataeks.evn.139.masterrole \
  --region ap-southeast-2 | jq -r .status.token)"
```

> Token expires in ~15 minutes. Re-run if you start getting `Unauthorized`.

Quick test (should print JSON, not `{"code":16,"message":"Unauthorized"}`):

```bash
curl -s -H "Authorization: $ARGO_TOKEN" "http://localhost:2746/api/v1/archived-workflows?namespace=auth&listOptions.limit=2" | head -c 300; echo
```

### Step 3 — Find an archived workflow by name

Use the `OWNER` workflow name from the Prometheus output.

```bash
WF=testset-runner-regression-ev-complex-igd-ng-6sggc
UID_=$(curl -s -H "Authorization: $ARGO_TOKEN" \
  "http://localhost:2746/api/v1/archived-workflows?namespace=auth&namePrefix=$WF" \
  | jq -r '.items[0].metadata.uid // empty'); echo "UID=$UID_"
```

### Step 4 — Show labels / annotations (who or what triggered it)

```bash
curl -s -H "Authorization: $ARGO_TOKEN" "http://localhost:2746/api/v1/archived-workflows/$UID_" \
| jq '{name: .metadata.name, created: .metadata.creationTimestamp,
       labels: .metadata.labels, annotations: .metadata.annotations,
       serviceAccount: .spec.serviceAccountName, params: .spec.arguments.parameters}'
```

**How to read the labels**

| Label present | Meaning |
|---|---|
| `workflows.argoproj.io/creator-preferred-username` / `creator-email` | A human submitted it via Argo UI/CLI (SSO). This is the user. |
| `workflows.argoproj.io/cron-workflow` | Started by a CronWorkflow (no human). |
| Only `workflows.argoproj.io/workflow-template` | Submitted by a service account / tool (Jenkins, script, sensor). Real user only in EKS audit logs. |

---

## 4. Real username — EKS audit logs (currently blocked)

Audit logging **is enabled** on the cluster, but **neither** role can read it:

- `syd.quasar.dataeks.evn.139.jumpbox` → `AccessDeniedException` on `logs:StartQuery` and `logs:FilterLogEvents`
- `syd.quasar.dataeks.evn.139.masterrole` → `AccessDeniedException` on `logs:FilterLogEvents`

**To unblock**, ask the platform team to add this to one of the roles:

```json
{
  "Effect": "Allow",
  "Action": ["logs:StartQuery", "logs:GetQueryResults", "logs:StopQuery", "logs:FilterLogEvents"],
  "Resource": "arn:aws:logs:ap-southeast-2:842602630922:log-group:/aws/eks/quasar_dataeks_evn_eks_11/cluster:*"
}
```

Once allowed, this shows who created workflows in a 1-minute window (set the times):

```bash
aws logs filter-log-events --region ap-southeast-2 \
  --log-group-name /aws/eks/quasar_dataeks_evn_eks_11/cluster \
  --log-stream-name-prefix kube-apiserver-audit \
  --start-time $(date -d '2026-09-30T19:48:11Z' +%s)000 \
  --end-time   $(date -d '2026-09-30T19:49:11Z' +%s)000 \
  --filter-pattern '{ $.verb = "create" && $.objectRef.resource = "workflows" }' \
  --output json \
| jq -r '.events[].message | fromjson
    | [.requestReceivedTimestamp, .user.username, (.impersonatedUser.username // "-"), .userAgent,
       (.responseObject.metadata.name // .objectRef.name // .requestObject.metadata.generateName // "-")] | @tsv' \
| column -t -s $'\t'
```

Change `"workflows"` to `"pods"` to find who created pods directly.

Or paste this into **CloudWatch → Logs Insights** in the AWS Console (log group `/aws/eks/quasar_dataeks_evn_eks_11/cluster`):

```
filter @logStream like /kube-apiserver-audit/ and verb="create" and objectRef.resource="pods" and @message like /automation-image/
| parse @message /automation-image:(?<tag>[0-9A-Za-z._-]+)/
| fields @timestamp, objectRef.namespace as ns, user.username as user, coalesce(responseObject.metadata.name, objectRef.name, requestObject.metadata.generateName) as pod, tag
| sort @timestamp desc | limit 1000
```

---

## 5. Gotchas we hit

| Problem | Cause | Fix |
|---|---|---|
| `fields: command not found` | Pasted a Logs Insights query into bash | Run it in the AWS Console, or via `aws logs` |
| Empty Prometheus output first time | `curl` ran before port-forward was ready | Wait for "Forwarding from…", re-run |
| `cat: /argo-pf.log: No such file` | `$TMPDIR` is empty on jumpbox | Use `/tmp/...` |
| Port-forward shows `Exit 1` | Bad log path, or an `https://` request to the HTTP port | Fix path, use `http://` only |
| `/api/v1/version` returns 200 but archive returns `Unauthorized` | `/version` doesn't really check the token | Test with the archive endpoint instead |
| `Unauthorized` from Argo archive | Token from jumpbox role, not masterrole | Use `--role-arn ...masterrole` in `aws eks get-token` |
| `/usr/bin/env: 'bash': No such file` | `/bin/aws-iam-authenticator` is a script; PATH issue | Use `aws eks get-token --role-arn ...` instead |
| Pasted command broken | Chat/markdown turned URL into `[http://...](http://...)` and split lines | Copy from a code block exactly |

---

## 6. Cleanup

```bash
jobs                       # list background port-forwards
kill %1 %2                 # stop them (use the numbers from `jobs`)
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN   # if you assumed masterrole via sts
```
