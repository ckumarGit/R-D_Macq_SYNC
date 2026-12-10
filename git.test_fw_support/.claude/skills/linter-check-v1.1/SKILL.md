---
name: linter-check
description: "[v1.1] Run the real everest-helm-apps linter stages on changed ConfigMap or WorkflowTemplate files and report findings."
version: 1.1
author: Chai
email: chaithanya.kumar@macquarie.com
status: incubating
---

# Linter check

Runs the actual linter code from `/workspace/cgmde.everest-helm-apps` on the files you give it. It reports findings; you fix them and rerun.

The full workflow, how to read results, and the verified facts are in the shared file below. Read it before the first run:

- `/workspace/git.test_fw_support/.github/common-knowledge/linter-check/README.md`

## Use this skill when

- You created or changed a ConfigMap (Python in `.data`) or WorkflowTemplate for `/workspace/cgmde.everest-helm-apps/argo-events/templates/`, and Step 0 in `coding-practices/INDEX.md` says the linter is required (category 2 or 3).
- The user asks whether a file passes the linter, or asks to reproduce a linter failure.

## Do not use this skill when

- The work is a local script (category 1).
- The user wants a code review instead (use `code-review`).

## Run

```bash
python3 /workspace/git.test_fw_support/.claude/skills/linter-check-v1.1/scripts/run_linter_check.py [--env evn|evt|evp] [--json report.json] FILE [FILE ...]
```

Pass every changed or new file. Exit 0 means no blocking finding. Exit 3 means the authoritative linter is unavailable: tell the user, and do not use remembered rules.

## Then

1. Fix each `BLOCKING` finding inside the task scope, then rerun the same command until none is left.
2. Report every `UNAVAILABLE` and `NOT_RUN` stage by name. They are not passes.
3. If the `unit-tests` stage says the test file is missing, create `argo-events/tests/test_<module>.py` with the fewest tests that give real coverage (exactly one if one is enough), after the user approves that path.
4. Stop and ask before changes outside the authorized scope.
