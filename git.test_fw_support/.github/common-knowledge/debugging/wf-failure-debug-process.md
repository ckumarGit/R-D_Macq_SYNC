---
name: debug-wf-failure-process
description: Standardised process for debugging a failing regression workflow - project identification, regression SQL lookup, last-full-pass anchor, targeted log download, workspace structure
metadata:
  type: project
---

# Standardised WF Failure Debug Process

Use this process whenever a user provides a failing workflow ID for any chai sub-project.

## Step 1 - Identify the project from the WF name

Extract the sub-project name from the WF name prefix:

| WF name prefix | Project |
|---|---|
| `testset-runner-regression-cls-*` | CLS |
| `testset-runner-regression-rls-*` | RLS |
| `testset-robot-non-runner-hlba-*` | HLBA |
| `testset-runner-regression-snap-d3-*` or `regression-snapshot-*` | SNAPSHOT D3 |
| `testset-runner-regression-snap-d4-*` or `regression-d4-snapshot-*` | SNAPSHOT D4 |
| DFONE | Unique - ask user |

If the prefix does not match a known project, ask the user to confirm.

## Step 2 - Run the project regression SQL

Each sub-project has its own regression status query (see that project's memory). Run it to get all recent runs and identify:
- The fail TCs from the failing WF (`list_of_fail_tc` field - JSON array of `{"test_case_id": "...", "status": "FAIL"}` objects)
- The `pass_ratio` (for example `13/15`)

**Full-pass detection**: `list_of_fail_tc = '[]'` (empty JSON array - never NULL for a completed run).

## Step 3 - Find the last full-pass WF (reference anchor)

From the same query results, find the most recent run where `list_of_fail_tc = '[]'`. This is the reference pass WF.

SQL pattern to find it:
```sql
SELECT testset_run_id, testset_run_wf
FROM meta.testset_regression_result
WHERE testset_run_wf LIKE '<project-prefix>%'
  AND list_of_fail_tc = '[]'
ORDER BY testset_run_id DESC
LIMIT 1;
```

## Step 4 - Identify fail TCs and their worker pods

### WF structure

Every `testset-runner-regression-<project>` workflow follows this node structure:

```
WF root
|- list-tests pod
|  \- main-logs  ->  shows the full TC list and how TCs are distributed to worker pods
\- process-tests(0:N) pods  [N worker pods, one per batch]
   |- main-logs  ->  combined execution log for all TCs in this pod
   |               delimited by "=== TC N: <TC-ID> ===" blocks
   \- platform-logs/
      \- <timestamp>--<TC-ID>.log  ->  one file per TC, platform service trace
```

**platform-logs** are captured from the external platform service (for example Redshift CLS service) - they record what the platform did in response to the TC's actions, not the test script output.

**main-logs** contains the test script's own execution log - assertion results, query output, pass/fail verdict per TC.

Multiple `process-tests` pods run in parallel. TCs are distributed across them by the workflow scheduler.

### Finding which worker pod ran a fail TC - compute, don't brute-force

TC-to-worker assignment is **deterministic round-robin**: `worker_id = tc_index % PARALLEL_TC_COUNT`.

The efficient path:
1. Download `list-tests` main-logs (always tiny, about 3 KB) to get the ordered TC list.
2. Find each fail TC's index in that list (0-based row number from the query response).
3. Compute `worker_id = index % PARALLEL_TC_COUNT` (CLS uses 5).
4. Map worker_id -> node_id: worker pods appear in `list-artifacts` output in the same order as `withSequence` index. Worker 0 = first node with platform-logs, Worker 1 = second, and so on.
5. Download main-logs **only** for the matched node(s).

**Do NOT download all worker main-logs and grep to find the right one** - that wastes N-1 downloads. The computation from the list-tests log is sufficient and costs one small download.

## Step 4.1 - Download only required logs

Download from **both** the fail WF and the reference pass WF. For each fail TC:

| Artifact | Scope | Download? |
|---|---|---|
| Worker pod `main-logs` (pod that ran the fail TC) | Entire file - one combined log for all TCs in that pod | YES - cannot split; TC section delimited by `=== TC N: <TC-ID> ===` |
| Worker pod `platform-logs/<timestamp>--<TC-ID>.log` | Per-TC file - platform service trace for that TC only | YES - one file per fail TC (see platform-logs note below) |
| Worker pod `platform-logs/<timestamp>--<OTHER-TC-ID>.log` | Platform logs for TCs that passed in the same pod | SKIP |
| Worker pods that ran **no** fail TCs - their `main-logs` | Unrelated TCs | SKIP entirely |
| Worker pods that ran **no** fail TCs - their `platform-logs/` | Unrelated TCs | SKIP entirely |
| `list-tests` pod `main-logs` | TC-to-pod assignment map | YES - always download first (tiny about 3 KB, needed for worker_id computation) |
| `testset-update-regression-results` node | Result writer | SKIP |

**Granularity rule**: `platform-logs` are per-TC files - download only the file matching the fail TC ID. `main-logs` is a combined file per worker pod - download the whole file for any pod that ran at least one fail TC.

### platform-logs download - use curl with Bearer token

`auto.py argowf download-artifact --artifact-name platform-logs` returns **HTTP 501** (directory artifact, unsupported by `/artifacts-by-uid/` endpoint).

Use `curl` directly against `/artifact-files/` with the Bearer token instead - **this works**:

```bash
source ~/.argo/env.sh
WF_UID="<workflow-uid>"   # from get-workflow-status
BASE="https://argowf.evn.dataeks.syd.quasar.non.s1.macquarie.com/artifact-files/auth/archived-workflows"

curl -sk \
  -H "Authorization: $ARGO_TOKEN" \
  -o "/path/to/output/<timestamp>--<TC-ID>.log" \
  -w "HTTP %{http_code}, %{size_download} bytes\n" \
  "$BASE/$WF_UID/<node-id>/outputs/platform-logs/<timestamp>--<TC-ID>.log"
```

**CRITICAL**: use a custom variable name like `WF_UID`, never `UID` - `UID` is a readonly bash variable (current user ID) and silently gives the wrong value, causing HTTP 502.

**Filename pattern**: `<testset_run_id>--<TC-ID>.log` (for example `20260815225507--CGMDE38981.log`). The timestamp matches the `testset_run_id` from the regression SQL.

**If 404**: the platform service may not have written a log for that TC (for example the TC failed before platform service was invoked). List the directory to confirm what files exist:

```bash
curl -sk -H "Authorization: $ARGO_TOKEN" \
  "$BASE/$WF_UID/<node-id>/outputs/platform-logs/"
# Returns HTML directory listing
```

**`argo logs` is not an alternative** - always fails with `Unauthenticated` on archived workflows.

Use `auto.py argowf download-artifact` for `main-logs` (works reliably); use `curl` for `platform-logs`.

### Default download location

If the user does not specify a location, download to:
```
/workspace/git.test_fw_support/.resume/
```

### Naming convention for debug directory

Create a subdirectory under `.resume/` using:
```
Debug-<fail-TC-count>_<fail-WF-ID>_<PROJECT-UPPERCASE>
```

Example: `Debug-2_testset-runner-regression-cls-1786834500_CLS`

### README.md content

Create a `README.md` in the debug directory with:
- Fail WF ID
- Fail TC ID(s) (comma-separated)
- Reference Pass WF ID
- Project name
- Regression SQL query used
- Argo UI links for both fail WF and reference pass WF

## Summary table

| Step | What | How |
|---|---|---|
| 1 | Identify project | Parse WF name prefix |
| 2 | Get fail TCs | Run project regression SQL on `meta.testset_regression_result` |
| 3 | Find reference pass WF | Same query, filter `list_of_fail_tc = '[]'`, most recent |
| 4 | Find worker pods | Download list-tests main-logs (3 KB) -> compute `worker_id = tc_index % PARALLEL_TC_COUNT` -> map to node_id |
| 4.1 | Download targeted logs | `download-artifact` main-logs for fail TC pods only, from both WFs; `platform-logs` via curl |

**Why:** The reference pass WF logs let you compare identical TCs across pass and fail runs to isolate what changed - without them you are debugging blind.