# Regression Stats — Local Testing Bundle

Working snapshot of the regression-stats wftmpl, its cronwf, and the embedded
Python script. Used for local Argo testing against the `chai` variants before
merging the changes back into `everest-helm-apps`.

## Files

| File | Purpose |
|---|---|
| `local_testset_chai_reg_stat_auth_fixed.yaml` | Full local Argo manifest (wftmpl + Workflow + ConfigMap with the embedded `testset_reg_stats.py`) |
| `testset-chai-runner-regression-stat.yml` | Standalone `WorkflowTemplate` (`testset-chai-v2-runner-regression-stat`) |
| `testset-chai-runner-regression-stat-cronwf.yml` | Helm-compiled `CronWorkflow` (`testset-chai-runner-regression-stat`) that schedules the wftmpl |
| `jun.html`, `test3.html` | Sample report outputs |

## What changed in this revision

### 1. S3 destination path is now parameterised

Previously the Python script hard-coded the upload key as
`temp/regression_stats/{report_name}`. It is now a runtime parameter,
threaded all the way from the cronwf down to the script.

**Python** (`local_testset_chai_reg_stat_auth_fixed.yaml`):
- New constant `DEFAULT_S3_REPORT_PATH = 'temp/regression_stats/'`.
- `upload_report_to_s3(report_name, s3_path=None)` — falls back to the
  default when `s3_path` is `None` or empty; trims leading/trailing slashes
  so the final key is always `{prefix}/{report_name}`.
- `_run_report(..., s3_path=None)` passes the value through.
- CLI gained `--s3_path` (no argparse default → `None` flows to the
  function-level default, preserving previous behaviour).

**WorkflowTemplate** (`testset-chai-runner-regression-stat.yml`):
- `s3_path` added to both `arguments.parameters` and template
  `inputs.parameters`, defaulting to `temp/regression_stats/`.
- Shell-metachar guard added (same pattern used for `start_date` /
  `end_date`).
- Python invocation now passes
  `--s3_path "{{inputs.parameters.s3_path}}"`.

**Behaviour:**
- No `s3_path` passed → uploads to `temp/regression_stats/` (unchanged).
- `s3_path` passed → that prefix is used instead.

### 2. Helm-compiled cronwf added

`testset-chai-runner-regression-stat-cronwf.yml` is the rendered form of
`everest-helm-apps/.../cronwf/testset_runner/testset-runner-regression-stat.yml`
with:

- `metadata.name: testset-chai-runner-regression-stat`
- `workflowTemplateRef.name: testset-chai-v2-runner-regression-stat`
  (matches the wftmpl in this directory)
- Schedule kept at `0 5 1 * *` Australia/Sydney
- Passes `s3_path: "test/regression_stats/"` so cron-triggered runs upload
  to the test prefix while ad-hoc submissions of the wftmpl keep the
  production default.

## Local run

```bash
# Apply the wftmpl (and its ConfigMap) into the auth namespace
kubectl apply -f local_testset_chai_reg_stat_auth_fixed.yaml

# Apply the cronwf
kubectl apply -f testset-chai-runner-regression-stat-cronwf.yml

# Ad-hoc submit with a custom S3 prefix
argo submit --from workflowtemplate/testset-chai-v2-runner-regression-stat \
    -p start_date=20260801 \
    -p end_date=20260831 \
    -p s3_path=test/regression_stats/ \
    -n auth
```

```
auto.py argowf submitwf --ns auth --params "Entrypoint=reg-stats" --params "start_date=20260801" --params "end_date=20260831" wftmpl/testset-chai-v2-runner-regression-stat
```

## Promotion back to `everest-helm-apps`

When the local variants are validated, port these changes back:

1. Apply the same `s3_path` plumbing to
   `everest-helm-apps/.../wftemplate/testset_runner/testset-runner-regression-stat.yml`
   and its underlying ConfigMap (Python script).
2. Update the source cronwf
   `everest-helm-apps/.../cronwf/testset_runner/testset-runner-regression-stat.yml`
   to pass `s3_path` (production value, not `test/regression_stats/`).
