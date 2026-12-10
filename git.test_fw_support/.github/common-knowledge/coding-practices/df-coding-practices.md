---
name: coding-practices
description: DF-level coding do's and don'ts that go beyond the test_tools standards. Covers SQLAlchemy 2.0 transaction handling, lib reuse vs reimplementation, Ruff and Pylint rule families that fire on this repo, and patterns specifically learned from production failures.
metadata:
  type: feedback
---

# DF Coding Practices - Do's and Don'ts

**Scope:** applies to DF code files (DF runtime code, including DF Python inside ConfigMaps). See Step 0 in `INDEX.md` for when DF guidelines also apply to other work.

This file captures DF-level coding rules that go beyond the test_tools standards. The test_tools standards (`/workspace/cgmalpha.test_tools/CLAUDE.md`) already cover KISS, DRY, imports at top of file, no emojis in logs/code/commits, `subprocess.Popen` over `subprocess.run`, no `__init__.py` files, and the general no-assumptions rule. Do not duplicate those rules here. Add a rule here only if it is DF-specific or learned from a DF incident.

For each rule: state the rule, then **Why:** (the incident or evidence) and **How to apply:** (when this kicks in).

---

## SQLAlchemy 2.0 transactions

**Rule.** Any DML (INSERT / UPDATE / DELETE) issued via SQLAlchemy must be wrapped in `with engine.begin() as conn: conn.execute(text(query))` or call `conn.commit()` explicitly. Never call `conn = engine.connect(); conn.execute(text(query))` and let `conn` fall out of scope.

**Why.** Under SQLAlchemy 1.4 (pre-`automation-image:0.0.60`) `engine.connect()` followed by a bare `conn.execute()` persisted DML in many configurations. SQLAlchemy 2.0 (shipped in `automation-image >= 0.0.60`, pinned `SQLAlchemy>=2.0,<3.0` in `automation-image/requirements.txt`) rolls back the implicit transaction at connection close. The RLS regression framework's `exec_dml` helper used the legacy pattern; after the `.60` image uplift, every `INSERT INTO meta.rs_rls_policy_master` was silently rolled back, the downstream `validate_mts_mapping_trigger` raised `Policy "%" not found in master table`, and the workflow bricked. See `CGMDATAT-574`.

**How to apply.**
- Search the file for `engine.connect()` before merging any DB-touching change. If it is present, the next line should be `with engine.begin() as conn:` not bare `engine.connect()`.
- The error URL `https://sqlalche.me/e/<major>/<code>` in pod logs identifies the SA major (`/14/` = 1.4, `/20/` = 2.0). If you see `/20/` plus DML that did not persist, suspect this rule.
- For pure reads (`pd.read_sql_query(query, con=engine)`) the helper handles its own connection - no `engine.begin()` needed.

---

## Reuse `testset_lib_aurora_utils` and `testset_lib_redshift_utils` instead of rolling your own

**Rule.** When a CronWorkflow ConfigMap needs to talk to Aurora or Redshift, import `AuroraUtils` / `RedshiftUtils` from the image-baked `/test_tools/testset_lib/` rather than building a SQLAlchemy engine inline via `create_engine(f"postgresql://...")`.

**Why.** The image at `automation-image:0.0.66+` already bakes the libs into `PYTHONPATH` (`Dockerfile` line 49: `ENV PYTHONPATH=/test_tools/testset_lib/:/test_tools/robots/libs:/test_tools/scripts:$PYTHONPATH`). The libs encapsulate two non-obvious things:
1. **Aurora**: `AuroraUtils.execute_query_edit_table` uses `engine.begin()` correctly under SQLAlchemy 2.0.
2. **Redshift**: `RedshiftUtils.execute_query_multi_user` uses `redshift_connector` directly (no SQLAlchemy), which avoids SQLAlchemy 2.0's psycopg2 dialect probing `SHOW standard_conforming_strings` - Redshift rejects that GUC and `pd.to_sql(..., conn)` against a `postgresql://` engine pointed at Redshift fails with `(psycopg2.errors.UndefinedObject)`.

Reinventing either of these in a ConfigMap reproduces a bug we already fixed in the lib.

**How to apply.**
- If the script imports `from sqlalchemy import create_engine` and points it at `os.getenv("REDSHIFT_ENDPOINT")`, that is a smell. Replace with the existing `RedshiftUtils()` instance plus `execute_query_multi_user` for non-SELECT, or `fetch_query` for SELECT.
- Do not add `from testset_lib_redshift_utils import RedshiftUtils` plus a redundant subPath ConfigMap mount of `testset_lib_redshift_utils.py` in the CronWorkflow YAML. The image-baked version is on `PYTHONPATH` and wins resolution.

---

## CronWorkflow `PYTHONPATH` must extend, not override, the image default

**Rule.** When setting `PYTHONPATH` in a CronWorkflow container env, include `/test_tools/testset_lib:/test_tools/scripts` in addition to any pod-specific paths. Never set `PYTHONPATH=/scripts` alone - that wipes out the image's lib path.

**Why.** Kubernetes env vars do not shell-expand `$PYTHONPATH`, so `value: /scripts` literally replaces the image's `PYTHONPATH`. Imports like `from testset_lib_redshift_utils import RedshiftUtils` then fail because the lib lives at `/test_tools/testset_lib/`, which is no longer searched. This was the second-tier issue under `CGMDATAT-574`.

**How to apply.**
- Default safe value when a pod-specific path is needed: `PYTHONPATH=/scripts:/test_tools/testset_lib:/test_tools/scripts`.
- If the pod does not need any extra path, omit the `PYTHONPATH` env entirely so the image default applies. The `run-main` step in `testset-runner-regression-rls.yaml` does exactly this.

---

## Ruff rule families that fire on this repo (pre-merge gate)

**Rule.** Before pushing a Python change inside a ConfigMap (`testset/templates/script/automation-testset/*.yaml`), check for the following Ruff rules that the PR linter enforces:

| Rule | Meaning | Example |
|---|---|---|
| `UP038` | Use `X | Y` (PEP 604) in `isinstance` instead of `(X, Y)` | `isinstance(v, (int, float))` -> `isinstance(v, int | float)` |

The full list is broader, but `UP038` is the one we tripped on `CGMDATAT-574` (commit `9ba6537ea0`, lint workflow `lint-pr-workflow-25660-0xqvwd`).

**Why.** The PR linter (`linter-man` workflow on `cgmde.everest-helm-apps`) extracts Python bodies from ConfigMap YAMLs and runs Ruff against them. A single rule violation fails the entire workflow, blocking the PR. The `_format_sql_value` helper added during the SQLAlchemy 2.0 fix used `isinstance(value, (int, float))` - clean Python but not PEP 604 - and lint failed.

**How to apply.**
- Use `int | float`, `str | bytes`, and similar forms in `isinstance` calls inside ConfigMap Python.
- If `linter.sh testset_lib` runs locally, run it on the changed ConfigMap before pushing. The image-side Ruff config is the same.
- If the linter logs reference an `ERRORHERE python specific lint fail for argo-events` line, look upward in the log for the file name and rule code - Ruff prints them just before the marker.

---

## Do not shadow image-baked libs with subPath ConfigMap mounts

**Rule.** If the goal is to use `testset_lib_*` modules inside a CronWorkflow pod, rely on the image-baked `/test_tools/testset_lib/` and do not add `volumeMounts` like `mountPath: /testset_lib_redshift_utils.py` with `subPath: testset_lib_redshift_utils.py`.

**Why.** `PYTHONPATH=/test_tools/testset_lib/:...` always finds the image-baked file first. A subPath mount at root (`/testset_lib_*.py`) would only win if `/` were on `PYTHONPATH` ahead of the image directory, which it usually is not. The mount is then dead weight - and worse, it creates the false impression that the ConfigMap is the source of truth, so people patch the ConfigMap and do not see the runtime change because the image version is still served.

**How to apply.**
- The CronWorkflow should mount only the script files that do not exist in the image (for example the regression `testset_reg_*_main.py` body itself) and the scripts directory `testset-common-util` if that is the source of `testset_common_util` imports.
- If you genuinely want to override an image lib for a hotfix, dir-mount the ConfigMap at a path and put it first on `PYTHONPATH`. This is rare and should be called out in a comment.

---

## Update memory after every "I caused this" incident

**Rule.** When a fix lands because of a mistake (linter failure, wrong API, broken contract), add a short rule here citing the specific commit or workflow ID. Do not generalize prematurely - a concrete rule with a concrete pointer is more useful than a vague principle.

**Why.** This file exists because a single SQLAlchemy 2.0 incident took two PR rounds to fully fix (`CGMDATAT-574`). The first round fixed `exec_dml` but missed `pd.to_sql` to Redshift and the linter `UP038`. Each round would have been caught earlier if the rule had already been recorded.

**How to apply.**
- Add the rule under the closest existing heading (transactions, lib reuse, lint rules) or create a new one.
- Cite the commit hash and the Jira or workflow ID so future-you can verify the rule is still load-bearing.