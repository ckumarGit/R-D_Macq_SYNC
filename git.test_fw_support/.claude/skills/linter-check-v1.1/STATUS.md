# Status

Current version: 1.1
State: installed at /workspace/git.test_fw_support/.claude/skills/linter-check-v1.1/
## What this version proves

- Baseline on `wf-n-cm/cls_mapping_tmp_view_report.yaml` (2026-11-16) matches the Argo log of run `linter-man-20261113090623sdblt` for Ruff (4), Ruff unused-argument (3), Pylint (17), mypy (21) and WPS (30 of 37 reported).
- The Helm rendering path ran on `argo-events/templates/script/redshift_apply_cls.yaml`.
- A missing linter script or a missing line in it ends the run with exit code 3.
- Agreement with the real linter on new code (2026-11-16): the script reported 0 findings in every Python stage and the WorkflowTemplate checks for the revision 12 files; the user's run of the real linter on them showed only the pull-request-title guard error. The script's baseline run on the revision 11 file had found 37 WPS findings against 30 in the log, so the 7 extra were not disproved, only not seen on the new code.
- The `unit-tests` stage runs in the test virtual environment `/workspace/test_workdir/tmp/agent_venv/venv_linter` (`--test-venv`, or `LINTER_TEST_VENV`) with `PYTHONPATH` removed. Checked 2026-11-23: the stage reported `PASSED`, coverage 43.0%, for the CLS tmp-view report. When that environment is missing the stage falls back to the skill's own environment, which has no `pandas`, `click` or SQLAlchemy, and reports UNAVAILABLE (`lint-compatible-style.md`). Audit pass of 2026-11-23 (scratch copy of the linter repository built from symlinks, so the real repository was not touched): a passing test gave `PASSED` (43.0%, exit 0, venv named); a test forced to fail gave `FAILED` and BLOCKING (exit 1); a missing test file gave `FAILED` "test file missing"; a missing venv fell back to the skill's environment and gave `UNAVAILABLE`; `LINTER_TEST_VENV` selected the venv; a decoy `click.py` placed on `PYTHONPATH` (it raises on import, and does so in the venv when `PYTHONPATH` is kept) did not affect the skill's run, so `PYTHONPATH` is removed.

## What is still missing

- A second reviewer's audit of the test-venv handling in `run_linter_check.py` (`always-follow-rules/skill-development.md` R-07; the audit above was run by the author).
- Tests for `run_linter_check.py` itself.
- Python from WorkflowTemplate `script` or `source` sections, shellcheck and the PR-title guard.
- Verification that Copilot discovers `.claude/skills/` on its own.

## Possible next version

- Keep `/workspace/test_workdir/tmp/agent_venv/requirements-linter.txt` in step with `cgmde.everest-dockerfiles/lint/Dockerfile:46-48` and rebuild the test environment when the pins change.

## Changelog

- v1.1: the `unit-tests` stage runs in the test virtual environment (`--test-venv`, `LINTER_TEST_VENV`, default `/workspace/test_workdir/tmp/agent_venv/venv_linter`) with `PYTHONPATH` removed, and names the environment in its result line. Falls back to the skill's own environment when the venv is missing.
