# linter-check skill

Purpose: run the real `cgmde.everest-helm-apps` linter stages on changed files so the agent does not guess linter results.

## What it does

`scripts/run_linter_check.py` reads the tool commands, flags, blocking rules and WorkflowTemplate patterns from `argo-events/release/non/lint_bitbucket.sh`, and the tool versions from `cgmde.everest-dockerfiles/lint/Dockerfile`. It extracts the Python from each ConfigMap with `yq`, runs Ruff, Pylint, flake8 (WPS), mypy and pyright, checks WorkflowTemplates for an exit handler and argument validation, and checks that a unit-test file exists. Nothing from the linter is copied into this skill.

## Where it lives

- Skill (Claude): `/workspace/git.test_fw_support/.claude/skills/linter-check-v1.1/`
- Shared workflow for Copilot and Claude: `/workspace/git.test_fw_support/.github/common-knowledge/linter-check/README.md`

## How to trigger it

- Claude: `Skill: linter-check <file>` or "check this file against the linter".
- Copilot: the `chai` agent and `.github/copilot-instructions.md` point to the shared README, which names the same script. Whether Copilot also finds the skill folder by itself is not verified.

## Needs

`python3`, `yq`, `helm`, and network access to a pip index for the first run. The tool environment is cached in `~/.cache/linter-check/`; delete the folder to rebuild it.

## Limits

See "Not verified or not covered" in the shared README. Shellcheck and the PR-title guard are reported as `NOT_RUN`.
