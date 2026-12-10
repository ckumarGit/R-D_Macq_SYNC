# BYOD - BYOD linter: how it is deployed and how it works

Status: knowledge only, no code change. Verified on HA branch `ck/CGMDATAP-6133_cls-view-optimisation` @ `cd19a80584` (last `.github` change `87a7ffa552`, 2026-08-13).
Repo: HA = `/workspace/cgmde.everest-helm-apps`. Code: `.github/scripts/byod_linter/`. Workflows: `.github/workflows/byod-linter*.yml`.
Testing a small change before a PR: see `byod-linter-local-testing.md` in this folder.

## 1. Quick read

- Not a deployed service. It is 3 GitHub Actions workflows on runner label `standard`; each run checks out the repo and runs Python 3.12.
- Runs only for PRs into `non` whose title contains `[BYOD]` (case-sensitive) (`byod-linter.yml:3-7`, `:29`).
- Posts one sticky PR comment with results; job fails (exit 1) only on an unexempted blocking failure (`byod_linter.py:586`, end of `main()`).
- Today almost everything is advisory: `blocking: []`; only `SQLAUR-1` blocks, for `prod` or unknown env (`checks/blocking_config.yaml:8`, `:30-33`).
- Whether a failed run blocks the merge depends on branch protection for `non`, which is not in the repo (not verified).

## 2. Overview

```mermaid
flowchart TD
  A(["Open or push\nPR to non"]) --> B{"Title has\n[BYOD]?"}
  B -->|no| C(["Skip linter"])
  B -->|yes| D["Run byod_linter.py"]
  D --> E["Post sticky\nPR comment"]
  E --> F{"Blocking\nfailure left?"}
  F -->|yes| G(["Fail job\n(exit 1)"])
  F -->|no| H(["Pass job"])
  classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
  classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef result fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
  class A start
  class B,F decision
  class D,E action
  class C,G,H result
```

## 3. The three workflows

| Workflow | Trigger | Does |
|---|---|---|
| `byod-linter.yml` | `pull_request` to `non`: opened, edited, reopened, synchronize | Title check, then linter + changed-files jobs |
| `byod-linter-bypass.yml` | `issue_comment` created, PR only, body has `/byod-exempt` | Checks approver, re-runs the existing linter run |
| `byod-linter-tests.yml` | `pull_request` to `non` touching `.github/scripts/byod_linter/**` or itself | pytest; guards edits to `exemption_policy.yml` |

- `edited` fires on any title or body edit, so adding `[BYOD]` to an open PR triggers a run.
- Concurrency is per PR number; a new push cancels the older run (`byod-linter.yml:9-11`).
- The workflow always passes `--skip-jira-checks`, so CGMCHANGE (Jira) checks never run in CI (`byod-linter.yml:63`).
- The `changed-files` job outputs `python`, `sql_redshift`, `sql_postgres`, but no job uses them yet.
- `issue_comment` workflows run from the default branch copy (GitHub rule). Default branch of HA not verified.

## 4. Inside one linter run

```mermaid
flowchart TD
  A(["Start run"]) --> B["Fetch PR files\nvia gh api"]
  B --> C["Run all\nregistered checks"]
  C --> D["Tag findings\nby env folder"]
  D --> E["Apply\nblocking_config.yaml"]
  E --> F["Apply /byod-exempt\ncomments"]
  F --> G["Build sticky\ncomment"]
  G --> H{"Dry run?"}
  H -->|yes| I(["Print comment only"])
  H -->|no| J["Post or update\nPR comment"]
  J --> K(["Exit 1 if blocking\nfailure left"])
  classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
  classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef result fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
  class A start
  class H decision
  class B,C,D,E,F,G,J action
  class I,K result
```

- Checks self-register with `@register_check` in `checks/*.py`. ID groups: `ACCESS`, `CGMCHG`, `DBT`, `SQLAUR`, `SQLGEN`, `SQLRED`.
- File contents are read from GitHub at the PR head commit, not from the checked-out tree.
- Env comes from the path (`parsers.py:381-383`): `liquibase/aurora/<env>/*.sql`, `liquibase[-x]/redshift/<env>/*.sql`, `argo-events/dbt/...`.
- Blocking rule: a check in `blocking_by_env` blocks only for the listed envs; a check in `blocking` blocks everywhere; anything else is a warning.
- Only write to GitHub: `clients.post_pr_comment` (`clients.py:344`) and bypass replies. Both are skipped with `--dry-run`.

## 5. Bypass (`/byod-exempt`)

```mermaid
flowchart TD
  A(["Comment\n/byod-exempt"]) --> B{"Author is\napprover?"}
  B -->|no| C(["Reply: not\nauthorised"])
  B -->|yes| D{"Run exists for\nhead commit?"}
  D -->|no| E(["Comment: push\nor reopen"])
  D -->|yes| F["Re-run existing\nlinter run"]
  F --> G["Check rights\nper check ID"]
  G --> H(["Exempt or\nreject in audit"])
  classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
  classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef result fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
  class A start
  class B,D decision
  class F,G action
  class C,E,H result
```

- Syntax: `/byod-exempt <CHECK-ID>[, <CHECK-ID>...] reason: <text>`.
- Two groups in `bypass/exemption_policy.yml`: byod approvers (all checks except platform-only) and platform approvers (all). Platform-only: `DBT-2`, `SQLRED-1`, `SQLRED-4`.
- The gate (`bypass/gate.py`) checks membership only; per-check rights are checked by the main linter.
- Editing `exemption_policy.yml` needs the PR author to be a byod approver at the PR base commit (`byod-linter-tests.yml`, `bypass/check_bypassers_edit.py`).

## 6. Open items

- Confirm branch protection on `non` lists the BYOD linter as a required check.
- Confirm the HA default branch has `byod-linter-bypass.yml`.
- `changed-files` outputs unused; likely groundwork for black or SQL lint jobs.
- `main()` `basicConfig(DEBUG)` is a no-op because import already sets a root handler at WARNING; candidate fix: `force=True`.
- `EXEMPTION_POLICY_PATH` is relative to the current folder (`bypass/bypass.py:37-40`); running from anywhere but repo root silently drops all exemptions.

## 7. Learnings

- To turn on blocking, edit `checks/blocking_config.yaml`; checks start as advisory.
- Adding a check is one decorated function; then run `gen_checks_readme.py` or `tests/test_checks_readme.py` fails.
