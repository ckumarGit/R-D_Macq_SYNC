# Find Who Triggered an Archived Argo Workflow

Use this in a new EC2 session to find who triggered an archived workflow.


## Set Token
## If you do not have a fresh token

Run this in the docker container bash where `auto.py` is available:

```bash
auto.py argowf refresh-token --force --show-token
```

Copy the token shown under `Token:`.

Then on EC2:

```bash
export ARGO_TOKEN='Bearer <fresh-token>'
```

## Fast path

If you already know:

Run these commands on EC2:

must do ## Set Token
```bash
export ARGO_SERVER='argowf.evn.dataeks.syd.quasar.non.s1.macquarie.com:443'
export ARGO_HTTP1=true
```
Run them one line at a time.

```bash
WF_UID=$(argo archive list -n auth --chunk-size 20 -o json -l 'workflows.argoproj.io/cron-workflow=testset-runner-regression-cls' | jq -r '.[] | select(.metadata.name=="testset-runner-regression-cls-202607250219099n5lv") | .metadata.uid')
argo archive get "$WF_UID" -n auth -o json | jq -r '.metadata.labels["workflows.argoproj.io/creator"]'
```

Expected result:

```bash
ckuma2
```

## Full summary

If you also want workflow details:

```bash
argo archive get "$WF_UID" -n auth -o json | jq '{name: .metadata.name, uid: .metadata.uid, creator: .metadata.labels["workflows.argoproj.io/creator"], cronWorkflow: .metadata.labels["workflows.argoproj.io/cron-workflow"], phase: .status.phase, startedAt: .status.startedAt, finishedAt: .status.finishedAt, scheduledTime: .metadata.annotations["workflows.argoproj.io/scheduled-time"]}'
```

## If you do not know the CronWorkflow name

Find it first:

```bash
kubectl get cronwf -n auth | grep 'testset-runner-regression-cls'
```

## If you do not know the archived workflow UID

Get it directly:

```bash
argo archive list -n auth --chunk-size 20 -o json -l 'workflows.argoproj.io/cron-workflow=testset-runner-regression-cls' | jq -r '.[] | select(.metadata.name=="testset-runner-regression-cls-202607250219099n5lv") | .metadata.uid'
```

Expected result:

```bash
c443554d-c493-400e-a928-37fd0e79370c
```

## Fix common errors

If you see:

```bash
Error: this is impossible if you are not using the Argo Server
```

Run:

```bash
export ARGO_SERVER='argowf.evn.dataeks.syd.quasar.non.s1.macquarie.com:443'
```

If you see:

```bash
FATA[...] could not find a token
```

Run:

```bash
export ARGO_TOKEN='Bearer <fresh-token>'
```

If you see:

```bash
malformed header: missing HTTP content-type
```

Run:

```bash
export ARGO_HTTP1=true
```

If you see:

```bash
jq: Cannot index array with string "items"
```

Use `.[]`, not `.items[]`.

If you see:

```bash
net/http: invalid header field value for "Authorization"
```

Reset the token and paste it again carefully:

```bash
unset ARGO_TOKEN
export ARGO_TOKEN='Bearer <fresh-token>'
```

Make sure:
- it starts with `Bearer ` exactly
- there is no typo like `Beare`
- there are no extra spaces or hidden newlines
- paste the token on one line before the closing `'`

If you see:

```bash
bash: UID: readonly variable
```

Use `WF_UID`, not `UID`.
