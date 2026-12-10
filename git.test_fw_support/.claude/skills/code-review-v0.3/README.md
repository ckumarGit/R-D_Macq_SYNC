# code-review skill

Purpose: review code changes with findings-first output while preserving CLI-driven historic evidence by iteration.

## Chosen install path

- Team-shared live path for this workspace: `/workspace/git.test_fw_support/.claude/skills/code-review-v0.3/`

This is the path to use when you want the skill available across the Chai workspace.

## Where it should live

- Team-shared location for this workspace: `/workspace/git.test_fw_support/.claude/skills/code-review-v0.3/`
- Project-only location for `cgmalpha.test_tools`: `/projects/cgmalpha.test_tools/.claude/skills/code-review-v0.1/`
- Current draft location: `/workspace/test_workdir/chai-session-files/code-review-v0.1/`

Use team-shared placement when the same review workflow should work across multiple projects. Use project-only placement when the skill must load project-specific rules or codebase patterns.

## How to trigger it

Explicit trigger:

- `Skill: code-review`
- `Skill: code-review /path/to/file.yaml`
- `Use the code-review skill`

Natural-language trigger:

- `Review this file for bugs`
- `Review this diff for regressions`
- `What is wrong with this patch?`

The frontmatter description is part of the trigger surface. If those phrases are not in the description, auto-discovery gets weaker.

The preferred short form is:

- `Skill: code-review /path/to/file.yaml`

In that form, everything after `code-review` is treated as the review target.

## How to use it

Give the skill one clear review anchor:

- a file path
- a diff
- a method or symbol name
- a failing test or command

Then ask for a review outcome, not a code fix.

Examples:

- `Skill: code-review /workspace/test_workdir/chai-session-files/Rupesh-Code_Review/testset_reg_lib.yaml`
- `Skill: code-review`
	`Review /workspace/test_workdir/chai-session-files/Rupesh-Code_Review/testset_reg_lib.yaml for bugs and must-follow rule violations in testset_reg_lib_assertion.py only.`
- `Use the code-review skill and review this diff for regressions and missing tests.`
- `Review the AR_RLS_Access_All_Policy method for hidden failure paths.`
- `Check whether this patch is safe to merge.`

What the short form means by default:

- review the target for bugs, regressions, and rule violations
- prefer the main code block if the file embeds code inside YAML or templates
- check dead code and dead parameters when the local code path supports the finding
- check methods, functions, helpers, and code lines that are written but not used when local evidence supports it
- ignore non-code blocks unless you ask for them

## Rule loading before review

Before reviewing code, the skill should read the shared knowledge tree at:

- `/workspace/git.test_fw_support/.github/common-knowledge/`

The minimum rule sources to load for a normal code review are:

- `/workspace/git.test_fw_support/.github/common-knowledge/always-follow-rules/communication.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/INDEX.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/must-follow-rules.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/coding-standards.md`

If the target file or review request clearly matches a more specific topic, the skill should also load the matching file under the same tree before reviewing.

After loading the relevant rule files, the skill should build one consolidated checklist for the current review target, then review the code against that checklist.

Example consolidated checklist groups:

- correctness and behavior
- regression risk
- input validation and failure handling
- SQL, shell, and external-call safety
- dead code and unreachable branches
- written-but-unused methods, functions, helpers, locals, and assignments
- dead parameters and unused inputs
- tests missing for changed behavior
- comments that are misleading, stale, or add no value
- repo-specific coding rules from common knowledge

The checklist should be adjusted to the file type and task. For example, a SQL-heavy file should weight query safety more than comment quality.

Important: compact output changes presentation only. It must not reduce review coverage.

Expected output:

- findings first
- highest severity first
- first item under `Findings` is a compact markdown table
- table columns are `Severity | Problem | Location | Comments`
- `Comments` stays empty unless a very important extra note is needed
- no `Comments` cell should exceed 25 words
- exact file and line references
- short note on residual risk or test gaps only when needed
- the table is a summary, not a cap on the number of findings
- if the file review finds additional grounded issues, add short bullets after the table rather than dropping them

Preferred findings shape:

| Severity | Problem | Location | Comments |
| --- | --- | --- | --- |
| High | Wrong success path on assertion failure | `path/to/file.py:42` | Returns success even when no result row is written. |
| Low | Dead parameter in helper | `path/to/file.py:88` | |

Keep the rest of the note short. The table should carry most of the review.

Do not trade away review coverage for brevity. If the older full review would have surfaced more concrete issues, the compact format should still surface them.

## Where the output file goes

By default, the skill can answer in chat only.

When a readable markdown report is requested, or when the review is long enough that it should be preserved, write the report in the same directory as the input file:

- `<same-directory-as-input-file>/<date>-<HHMMSS>-<target-name>-review.md`

Example:

- `/workspace/test_workdir/chai-session-files/Rupesh-Code_Review/2026-09-17-154210-testset_reg_lib-review.md`

If the review target is not a concrete file path, use this fallback location:

- `/workspace/test_workdir/chai-session-files/code-review-output/<date>-<HHMMSS>-<target-name>-review.md`

## What it does

- Starts from the smallest anchor: file, diff, test, command, or symbol.
- Loads the shared common-knowledge rules first and builds a consolidated review checklist for the specific target.
- Reads only enough local context to understand the real risk.
- Checks behavior, regressions, hidden failures, unsafe query building, dead code, dead parameters, and missing tests.
- Checks whether methods, functions, helpers, or lines are written but not used, using local usage evidence when available.
- Produces findings first, ordered by severity.
- Can flag comments that are stale, misleading, or low value, but this stays low priority unless the comments affect correctness or maintenance.
- Does not fix code unless the user asks for fixes after the review.

## Basic checks done by default

These are the natural first-pass checks the skill should do unless the user narrows the scope:

- wrong behavior in the local code path
- behavior regressions against nearby callers or earlier flow
- hidden failure paths, swallowed exceptions, or misleading success states
- unsafe SQL or command construction
- weak input validation or unsafe assumptions about data shape
- dead code, unreachable branches, and code that can no longer affect results
- written-but-unused methods, helpers, local assignments, and lines that never affect behavior
- dead parameters passed into methods or accepted by methods but not meaningfully used
- missing tests for new or changed behavior
- comments that are inaccurate, stale, or just repeat the next line
- rule violations from the shared common-knowledge files when they matter to safety, correctness, or maintainability

For whole-file reviews, do not stop after the first few high-severity items. After checking the main deciding paths, make one quick full-file pass for additional concrete violations.

For written-but-unused code, do one quick definition-to-usage pass on suspicious helpers, methods, and locals before reporting the finding.

For whole-file reviews, widen that pass to all function and method definitions in the file. If a definition appears only once in the file and there is no nearby usage signal, report it as likely written-but-unused unless it is clearly an external interface.

## What I would add before enabling it live

1. A small `tests/` folder with review fixtures.
2. A few repo-specific rule references for Python, SQL, and test expectations.
3. A short `STATUS.md` audit trail after real use.

## Historic CLI evidence

The review report and the durable `cli.md` ledger serve different purposes. The report contains the findings-first result. The ledger keeps one append-only record per iteration, with subpoints for the request, query or command structure, exact output and errors, recovery steps, validated conclusions, rejected assumptions, unresolved gaps, and user-facing updates.

When a canonical `cli.md` already exists, archive it before editing and append the next iteration in the existing format. Do not replace historic entries with a topical status summary. Keep chat minimal when the durable ledger contains the useful result.

## Live enable path

1. Use `/workspace/git.test_fw_support/.claude/skills/code-review-v0.3/`.
2. Keep the folder name and frontmatter version aligned.
3. Start a new chat session or reload the tool environment if needed.
4. Invoke it with `Skill: code-review`.