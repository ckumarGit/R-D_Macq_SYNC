# Status

Current version: 0.1
State: incubating at `/workspace/git.test_fw_support/.claude/skills/chai-uplift-v0.1/`

## What this version proves

- `scripts/chai-drift-check.py` runs on the real repository and prints a report (run of 2026-12-09, `--no-fetch`; see the task report).
- `.github/scripts/tests/test_chai_drift_check.py` passes with the rest of the suite (`python3 -m unittest discover -s .github/scripts/tests -p 'test_*.py'`).
- The skill appears in the `chai-session-start.py --text` skills list without any edit to `CLAUDE.md`.

## What is still missing

- Audit pass (skill-development R-07): the Critic review of this task is the first pass; its verdict is in the audit-pass log below.
- A first real uplift run using the procedure; the standing defaults are drawn from the agent-chai-rebaseline task only.
- Copilot use is not verified.

## Skipped guidance (skill-development R-05)

`/workspace/cgmalpha.test_tools/README_CLAUDE.md` is `unclassified` in the registry, so it is blocked and was not read. Conformance with it was not measured; the layout follows `linter-check-v1.1` and `train-agent-v1.1`. Reason for no `buildtime-helpers/` (R-10): the skill has no build-time helper; nothing was generated.

## Audit-pass log

- 2026-12-09: Author self-check only (tests green, real run). 
- 2026-12-09: independent Critic pass: APPROVE-WITH-NOTES. Fixed: SKILL.md line 27 vs R-08 conflict (S8/S11 marked rebaseline-only), "five phases" text in architecture.md, playbook rule number in S13, "no second Critic" added to the Critic template.

## Changelog

- v0.1 (2026-12-09): first version. Procedure, standing defaults with sources, Author and Critic brief templates, drift-check script with removed-wording and allowlist data files, unit tests.

## Possible next version

- Add checks when a real uplift finds a drift class the script missed.
- Re-check every standing default against its source before each use.
