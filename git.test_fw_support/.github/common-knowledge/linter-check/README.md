# Linter check (shared by Copilot and Claude)

Run the real `cgmde.everest-helm-apps` linter stages on files you created or changed, then fix and recheck. Do not guess linter results; run the script.

Before writing code, read `lint-compatible-style.md` (rules for Python in a ConfigMap and for WorkflowTemplates that the linter enforces). It saves most fix cycles.

## When to use

- Step 0 in `coding-practices/INDEX.md` puts the work in category 2 or 3 (linter required), and a file was created or changed.
- The change is a ConfigMap with Python in `.data`, or a WorkflowTemplate, destined for `/workspace/cgmde.everest-helm-apps/argo-events/templates/`.
- Run it after each completed task, not only at the end (`always-follow-rules/tool-usage.md` R-06).
- Skip it for category 1 (local script).

The calling agent owns the loop: find the changed files, run the check, fix, rerun. The script only runs and reports.

## Command

```bash
python3 /workspace/git.test_fw_support/.claude/skills/linter-check-v1.1/scripts/run_linter_check.py \
    [--env evn|evt|evp] [--json report.json] [--pr-title "<title>"] FILE [FILE ...]
```

- `FILE` is the path of each changed or new ConfigMap or WorkflowTemplate YAML, as a file on disk (the final repo path is not needed).
- `--linter-repo DIR` overrides the linter repository (default `/workspace/cgmde.everest-helm-apps`, or the environment variable `LINTER_REPO`).
- The first run builds a cached virtual environment under `~/.cache/linter-check/`. It needs `python3`, `yq`, `helm` and network access to a pip index.

## Where the linter comes from

The script never embeds linter rules. Each run it reads `argo-events/release/non/lint_bitbucket.sh` in the linter repository: the tool command lines and flags, the blocking rules and the WorkflowTemplate regular expressions. It reads the tool versions from `cgmde.everest-dockerfiles/lint/Dockerfile`.

- If either file is missing, or a line it needs cannot be found, the script prints `LINTER UNAVAILABLE` and exits with 3. Report that to the user. Do not substitute remembered rules.
- It does not run `git pull`. It uses the working tree as it is on disk.

## Reading the result

| Status | Meaning |
|---|---|
| `FAILED` and `BLOCKING` | The real linter fails on this. Fix it. |
| `FAILED` and `non-blocking` | The linter prints it but does not fail the run. Fix it when it is in code you changed. |
| `UNAVAILABLE` | A tool or check could not run here. It is not a pass. Say so. |
| `NOT_RUN` | The script does not run it (PR-title guard, shellcheck). It is not a pass. |
| `PASSED` | The stage ran and found nothing. It does not cover every real linter check (see "Not verified or not covered"). |

Copilot review comments are not in this table. They are recommendations and rank below every linter finding (`coding-practices/must-follow-rules.md` R-27).

Each finding shows the YAML line and the extracted Python line. The YAML line is the line of the `<key>: |` entry plus the Python line, when the file has no Helm branches. Exit code: 0 no blocking finding, 1 blocking finding or a required stage failed, 2 usage error, 3 linter unavailable.

## Lint-and-fix loop

1. List the files you created or changed. These are the files in scope (`coding-practices/must-follow-rules.md` R-21).
2. Run the command on them. Keep the first report as the baseline.
3. Fix each blocking finding inside the task's scope. Do not change unrelated code and do not overwrite changes you did not make.
4. Rerun the same command. Repeat until nothing is blocking.
5. Report the final result, naming every stage that was `UNAVAILABLE` or `NOT_RUN`. Report findings in files outside your scope separately, with the file and why they were not fixed, and say whether all in-scope errors were resolved (R-21).
6. If a finding needs a file outside the authorized scope (a test file in another repository, a WorkflowTemplate change), stop and ask the user.

### Review pass (after the linter is clean)

The linter does not find what the pull-request reviewer finds. On the pull requests to `non`, `preprd` and `prd`, the repository ruleset "Auto copilot PR review" (id 15314725, rule `copilot_code_review`, `review_on_push: true`, `review_draft_pull_requests: true`; read with `gh api repos/macquarie-sdlc/cgmde.everest-helm-apps/rulesets/15314725`, 2026-11-23) runs Copilot on every push. It is a hosted service and cannot be run locally; the repository has no `.github/copilot-instructions.md`. The Copilot CLI (`gh copilot`) was not installed in the session on 2026-11-23, so the local review below is an approximation.

After the linter loop, run a read-only review of the changed files (a fresh agent, or the `code-review` skill) with this checklist and give it the checklist, not your own conclusions:
1. Parameters or untrusted text inside shell source or built SQL (`lint-compatible-style.md`, WorkflowTemplate rules).
2. Sibling gaps: compare with the closest sibling for required environment variables, endpoints and SSL on every driver path (`coding-practices/must-follow-rules.md` R-25).
3. Behaviour of generated SQL: same rows and values proven, checks before output, no override bypass (`coding-practices/must-follow-rules.md` R-26).
4. Anything else a careful reviewer would call a real defect.

Verify each finding in the code before acting. Fix it without changing the business logic's intent; if the fix needs a business decision, ask the user. Then rerun the linter and any local tests on the changed files.

**Precedence:** regular linter errors are blockers; Copilot comments are recommendations. If they conflict, the linter wins and you tell the user which comment was left out (`coding-practices/must-follow-rules.md` R-27, user instruction 2026-11-23). Fix the linter findings first, then this review pass.

### Unit tests: use `venv_linter`

The skill's own environment has no `pandas`, `click` or `sqlalchemy`, so it reports `UNAVAILABLE` for any script that imports them when `venv_linter` is not available (`ModuleNotFoundError: No module named 'click'`, checked 2026-11-23). That is not a pass. Run the tests yourself in `venv_linter`, which has the versions the real linter image pins.

- **Where:** `/workspace/wkspace_workdir/tmp/agent_venv/venv_linter` (Python 3.12.15, SQLAlchemy 1.4.49, pandas 2.1.4, click 8.1.7, pytest 9.0.3 and pytest-cov). The pins are in `/workspace/wkspace_workdir/tmp/agent_venv/requirements-linter.txt`, copied from `cgmde.everest-dockerfiles/lint/Dockerfile:46-48`.
- **When:** after the linter stages are clean, whenever the changed ConfigMap script has a test in `argo-events/tests/test_<module>.py` or a new test was added, and the skill shows the `unit-tests` stage as `UNAVAILABLE`. Also use it to run any fake-connection test of new code under SQLAlchemy 1.4, which the real linter uses.
- **How:** extract the Python from the ConfigMap `.data` key into a clean temporary folder, copy the test next to it, and run from that folder with `PYTHONPATH` unset:
  ```bash
  env -u PYTHONPATH /workspace/wkspace_workdir/tmp/agent_venv/venv_linter/bin/python -W ignore::UserWarning \
      -m pytest -q -p no:cacheprovider --cov=<module> --cov-report=term test_<module>.py
  ```
  The test file must start with `from <module> import ...`, as the linter requires (`lint-compatible-style.md`, "Unit test file").
- **Always unset `PYTHONPATH`.** The session sets it to `/projects/cgmalpha.test_tools`, which makes `test_tools` code importable in the venv. Category 3 work must not use `test_tools` or `testset_lib`.
- **Rebuild** if the folder is missing: `python3 -m venv venv_linter && venv_linter/bin/python -m pip install -r requirements-linter.txt` inside `/workspace/wkspace_workdir/tmp/agent_venv`. If the Dockerfile pins change, update `requirements-linter.txt` and rebuild.
- **Report it:** say that the unit test ran in `venv_linter` and not in the skill, and give the result and the coverage. The real linter also compares coverage with the `non` branch; that is still not run (`NOT_RUN`).
- The skill now does this itself: its `unit-tests` stage runs in `venv_linter` with `PYTHONPATH` removed (option `--test-venv`, or the environment variable `LINTER_TEST_VENV`), and the result line names the environment used. If the folder is missing the stage falls back to the skill's own environment and reports `UNAVAILABLE`; then run the command above by hand.

Evidence: on 2026-11-23, `test_cls_mapping_tmp_view_report.py` passed (1 test, 20% coverage of 2,052 statements) in `venv_linter` against the current `cls_mapping_tmp_view_report.py`; the same test failed to collect in the skill's environment. With `PYTHONPATH` set, `pip list` in the venv showed `eveqa-tools`; with it unset, it did not.
Applies to: `/workspace/wkspace_workdir/tmp/agent_venv/venv_linter` on this machine. Verified: 2026-11-23

### Reading the real linter log of a pull request

When the pull request lint fails, read its log instead of guessing. The bot posts `Archive: https://argowf.<env>.dataeks.syd.quasar.non.s1.macquarie.com/archived-workflows/auth?name=lint-pr-workflow-<pr>-<id>...` as a pull request comment; the log is the `main-logs` artifact of that workflow.

- **Use the script:** `/workspace/git.test_fw_support/_NoSync/CK_Tools/scripts/download_artifacts.py`. Run it from a new empty folder, with the URL as an argument and without letting the folder's contents be imported:
  ```bash
  mkdir -p /tmp/lintrun/argo_logs && cd /tmp/lintrun/argo_logs
  python3 -I /workspace/git.test_fw_support/_NoSync/CK_Tools/scripts/download_artifacts.py '<artifact or workflow URL>'
  sed 's/\x1b\[[0-9;]*m//g' main-logs/main.log | grep -n "ERRORHERE"
  ```
- **Tokens:** the script picks the environment from the host name, tries the saved token (`~/.argo/env_tokens.sh`) and `ARGO_TOKEN`, and requests a new one itself when none works (it needs `auto.py` and `EVEQA_USER`/`EVEQA_PASSWORD`; the new token is saved to `~/.argo/env_tokens.sh`). It only sends GET requests. A plain `curl` or `argo` call fails with 401 or "token is expired" because the saved tokens expire; do not stop there.
- **Read:** every real linter error contains `ERRORHERE`; the lines after it name the files. The run ends with "Decline PR" when it failed.
- **Do not paste the log or tokens into outside services.**

Evidence: on 2026-11-23 the run `lint-pr-workflow-34115-0f6twr` (log of 182,356 bytes) was downloaded this way; its only error was `pytz in the evn render of argo-events`, listing 150 lines in 51 files that the pull request had not touched.
Applies to: this machine; the pull request lint on the `non` branch. Verified: 2026-11-23

### Rebase before trusting a clean result

The real linter takes its rules from the `non` branch at run time, and the skill reads `argo-events/release/non/lint_bitbucket.sh` from the local checkout of `cgmde.everest-helm-apps`. A checkout that is behind `non` misses new rules. On 2026-11-23 the local script had 6,230 lines against 6,238 on `non`, and lacked the `pytz` rule (`non` line 854), so the skill said 0 findings while the real linter failed. Before relying on a clean skill result, compare the local script with `non` (`gh api "repos/macquarie-sdlc/cgmde.everest-helm-apps/contents/argo-events/release/non/lint_bitbucket.sh?ref=non" -H "Accept: application/vnd.github.raw" | diff - <local script>`), and check that the pull request branch is not far behind `non` (`gh api repos/macquarie-sdlc/cgmde.everest-helm-apps/compare/non...<head sha> --jq '{ahead_by,behind_by}'`). A rule that scans the whole render (such as the `pytz` rule) fails a pull request for files it did not change when the branch lacks the fix that `non` already has. The fix is to rebase or merge `non` into the branch, which the user does; do not edit unrelated files.

The log says so itself. Near its end the linter prints `WARNINGHERE branch is behind origin/non, <N> files differ from non but are not in your commits. Rebase onto origin/non, push and re-run:` followed by a count by folder (`warn_stale_branch`, `lint_bitbucket.sh` on `non`, line 272). It is only a warning, so it does not fail the run by itself, but it explains failures that name files you did not change. On 2026-11-23 it said 513 files (argo-events 413). When a pull request lint fails on files the pull request did not change, look for this line first.

Evidence: PR 34115 was 155 commits behind `non`; `non` commit `c0cc7b38` (CGMDATAP-6723, 2026-11-23) wraps every `pytz` use in `{{- if eq .Values.cluster_context.pipelineBranch "evn" }} ZoneInfo ... {{- else }} pytz ... {{- end }}` and is not in the branch.
Applies to: pull requests to `non`. Verified: 2026-11-23

### Missing unit-test file

The `unit-tests` stage fails when `argo-events/tests/test_<module>.py` does not exist, where `<module>` is the ConfigMap key without `.py`. After the user approves the path, create that file with the fewest tests that give real coverage of the module. If one test covers it, add exactly one. Do not add tests that execute nothing meaningful. The real linter also compares coverage with the `non` branch; the script reports only the coverage of the test it ran.

## Verified facts

Each fact below was checked on 2026-11-16 against the working tree named in it.

- `lint_bitbucket.sh` extracts Python from a ConfigMap's `.data` with `yq`, one file per `*.py` key, and runs Ruff, Pylint, flake8 with the WPS plugin, mypy and pyright on them. The script also reads the same command lines.
- Ruff, Pylint, flake8 and mypy findings set a failure flag. The "unused" Ruff check prints an error but its `FOLDERFAIL=1` line is commented out (`lint_bitbucket.sh:1967-1970`), so it does not fail the run. Pyright prints `WARNINGHERE` only (`lint_bitbucket.sh:2146`).
- The script reports a missing test with `ERRORHERE unit tests in ... must be added` (`lint_bitbucket.sh:2476`, `:2478`).
- The linter takes its Helm arguments from the live ArgoCD application (`lint_bitbucket.sh:414`), which is not available locally. This script renders with the chart values files and `--set cluster_context.*`, so renders can differ.
- Baseline on `cls_mapping_tmp_view_report.yaml` (Argo run `linter-man-20261113090623sdblt`): the script matched the Argo log finding for finding: Ruff 4, Ruff unused-argument 3, Pylint 17, mypy 21, WPS 30. It reported 7 more WPS findings (`WPS352`, `WPS361`) that are not in the log; the cause is not determined. Treat them as must-fix.
- Check on real files, 2026-11-16: for the revision 12 files `wf-n-cm/cls_mapping_tmp_view_report.yaml` and its WorkflowTemplate, this script reported 0 findings in every Python stage and in the WorkflowTemplate checks. The user then ran the real linter workflow on them, and the only error was the pull-request-title guard ("Unguarding requires CGMCHANGE or Rebase ...", `[PRD]` and `[PREPRD]`), which is expected without a `CGMCHANGE-` or `DLT-` id in the title. Source: the user's report in the session; the run id was not given.
- The log also showed these non-Python failures: no `onExit: exit-handler`, no argument validation line, no unit test file, and the "Unguarding requires CGMCHANGE or DLT" guard. The script reproduces the first three. It cannot run the guard check.

## Not verified or not covered

- The skill does not run the linter's "misc greps" part, so it can say `PASSED` for a file that the real linter rejects. Known case: "global env name redefined in wftemplate" (`lint_bitbucket.sh:5305`, `:5312`) and "hardcoded env" (`:5295`-`:5300`), which fail a WorkflowTemplate or cron workflow that sets a name from, or hard-codes a value of, `argo-workflows/values.yaml` `.controller.*commonenv`. Replay them by hand on each changed file: list the names (command in `coding-practices/must-follow-rules.md` R-25), then `grep -nE "name: <NAME>\b" <file>` for each. Evidence: the user's real linter run, 2026-11-23, failed on `REDSHIFT_ENDPOINT` after the skill reported 0 findings.

- Shellcheck, the PR-title guard, the pull-request diff checks and the coverage comparison with the `non` branch are not run (`NOT_RUN`).
- Python in WorkflowTemplate `script` or `source` sections is not extracted. Only ConfigMap `.data` entries are.
- Prod and preprod renders are not run separately; mypy is warn-only there in the linter.
- The mypy version is not pinned in the lint Dockerfile; the script installs the latest.
- Files in other repositories (for example `testset`) are not covered.
