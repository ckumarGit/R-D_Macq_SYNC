# Coding Practices Index

Use this folder as the shared coding-guidance entrypoint.

## Files

- `must-follow-rules.md` — compact coding rules for day-to-day edits
- `coding-standards.md` — broader standards for design, testing, security, and completion quality
- `df-coding-practices.md` — DF-specific coding practices for DF code files, beyond shared workspace-wide rules

## Step 0: Classify the work before any code change   [CRITICAL]

Before writing or changing any code, decide which category the work is in, state it, and apply that category's rules.

| # | Category | Linter | Guidelines |
|---|---|---|---|
| 1 | **Local script**: only for the user or the agent | Not required | Shared coding rules only |
| 2 | **DF or test automation** | Required | Existing DF and test automation guidelines (`df-coding-practices.md` for DF code files) |
| 3 | **Development for `/workspace/cgmde.everest-helm-apps`** that is not DF or test automation | Required | DF and test automation guidelines, with the exceptions below |
| 4 | **Unclear or uncategorized** | - | Stop and ask the user which category it is, then follow that category |

Category 3 exceptions (extend this list when the user gives new exceptions or requirements):

- Do not use anything from `test_tools` or `testset_lib`.
- Package all dependent code inside the task's ConfigMap.

Where the linter is required, regular linter errors are blockers and Copilot review comments are recommendations; the linter wins any conflict (`must-follow-rules.md` R-27). Write to `../linter-check/lint-compatible-style.md` and run it with `../linter-check/README.md` (skill `linter-check`) instead of inferring the result.

## Suggested read order

1. Do Step 0 above.
2. Read `must-follow-rules.md` before making code edits.
3. Read `coding-standards.md` before making code edits, in addition to `must-follow-rules.md` — both are mandatory, not either/or.
4. Read `df-coding-practices.md` when working on DF code files: DF runtime code, ConfigMap Python, SQLAlchemy database writes, or workflow-specific lint issues.