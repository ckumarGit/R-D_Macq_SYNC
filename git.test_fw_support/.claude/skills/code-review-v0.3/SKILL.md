---
name: code-review
description: "[v0.3] Review a diff, file, or change set for bugs, regressions, missing tests, and rule violations. Findings first."
version: 0.3
author: Chai
email: chaithanya.kumar@macquarie.com
status: incubating
---

# Code Review

Review code for bugs, behavior regressions, unsafe patterns, missing tests, and clear rule violations.

## Fast trigger rule

If the user writes `Skill: code-review <path-or-target>`, treat everything after `code-review` as the review anchor.

Default behavior for the shorthand form:

- review bugs, regressions, and rule violations
- check dead code and dead commented-out code
- check dead parameters and unused passed values where the local code path can prove it
- ignore non-code blocks unless the user explicitly asks for them
- return findings in chat first

If the anchor is a YAML or template file with embedded code blocks, review the main embedded code block first unless the user points to a different block.

## Use this skill when

- The user asks for a review, code review, PR review, risk review, or regression review.
- The user asks what is wrong with a change.
- The user asks whether a file, patch, or diff is safe to merge.

## Do not use this skill when

- The user wants the code fixed immediately rather than reviewed.
- The user is asking for a feature design or a refactor plan.
- The user wants a style-only rewrite with no correctness question.

## Inputs

Prefer one of these anchors:

1. A file path.
2. A diff or changed file list.
3. A failing test or command.
4. A symbol or method name.

If the user gives no anchor, find the smallest useful review surface first.

## Rule loading before review

Before reviewing any target, load the shared knowledge tree at:

- `/workspace/git.test_fw_support/.github/common-knowledge/`

Minimum rule files for a normal code review:

- `/workspace/git.test_fw_support/.github/common-knowledge/always-follow-rules/communication.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/INDEX.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/must-follow-rules.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/coding-standards.md`

If the target clearly matches a more specific topic in that tree, load the matching file before reviewing.

After loading the relevant rule files, build one consolidated checklist for the current target and review the code against that checklist.

## Review standard

Focus on defects, not taste.

Do not reduce review coverage just to keep the output short.

When the user asks for a table or compact output, change the presentation only. Do not drop grounded findings that the review would otherwise report.

Check for:

- Wrong behavior.
- Regressions against the earlier flow.
- Hidden failure paths.
- Unsafe SQL, shell, or external-call handling.
- Dead code, unreachable branches, and commented-out dead code.
- Methods, functions, helpers, and code lines that are written but not used.
- Dead parameters, unused arguments, and values passed through but never used in the deciding logic.
- Missing input validation.
- Missing or weak tests for new behavior.
- Rule violations from project instructions when they affect correctness, safety, or maintainability.
- Comments that are stale, misleading, or only restate the next line. This is low priority unless it affects correctness or maintainability.

Do not spend time on low-value formatting comments unless the user explicitly asks for style review.

## Basic checks done by default

Unless the user narrows the scope, do these checks naturally:

- wrong behavior in the local code path
- regression risk in nearby callers or downstream behavior
- hidden failures, swallowed exceptions, and misleading success states
- unsafe SQL, shell, or external-call construction
- weak input validation or unsafe assumptions about data shape
- dead code, unreachable branches, and commented-out dead code
- written-but-unused methods, functions, helpers, locals, and assignments when the local evidence supports it
- dead parameters accepted by a function or dead values passed by a caller
- missing tests for changed behavior
- comments that are stale, misleading, or add no value
- repo-specific rule violations from the loaded common-knowledge files

## Procedure

1. Start from the concrete anchor the user gave.
2. Load the common-knowledge rule files relevant to the target.
3. Build one consolidated checklist for the current review target.
4. Read only enough nearby code to form one local hypothesis about risk.
5. Check the nearest deciding code path, nearby test, or caller.
6. For dead-code checks, do one quick definition-to-usage pass on suspicious methods, helpers, and local assignments.
7. If the anchor is a whole file, do one quick full-file pass for additional concrete rule violations and obvious dead code after the local-path checks.
8. Run the cheapest useful validation when one exists.
9. Produce findings ordered by severity.

If a diff exists, review the changed lines first and only expand outward when needed to confirm impact.

When checking dead parameters, look at both sides when possible:

- a function parameter accepted but never used
- a caller passing a value that the callee ignores

Only report dead-parameter findings when the local code path supports the claim.

When checking written-but-unused code, prefer grounded local proof such as:

- a method or helper defined in the file with no local callers and no nearby external usage signal
- a local variable or assignment written and never read before the scope ends
- a branch or line that cannot affect output, state, or control flow

For whole-file reviews, do not limit this to a few suspicious names. Do one quick pass over all method and function definitions in the file and compare each definition to same-file call sites or other usage signals.

If a method or function appears only at its own definition inside the reviewed file, report it as likely written-but-unused unless there is a clear nearby reason to treat it as a public external interface.

Do not guess on repo-wide dead code from one file alone. Report written-but-unused code when the local file, nearby caller, or available usage search supports it.

## Output format

Return findings first.

Keep the report short. Follow KISS.

Default durable report path when the review anchor is a file path and a markdown file is requested, or when the review is long enough to preserve, is:

- `<same-directory-as-input-file>/<date>-<HHMMSS>-<target-name>-review.md`

Example:

- `/workspace/test_workdir/chai-session-files/Rupesh-Code_Review/2026-09-17-154210-testset_reg_lib-review.md`

If the review target is not a concrete file path, use this fallback location:

- `/workspace/test_workdir/chai-session-files/code-review-output/<date>-<HHMMSS>-<target-name>-review.md`

If no file is requested, chat output alone is acceptable.

Create that markdown report only when the user asks for a file or the review is long enough that it should be preserved.

Inside the `Findings` section, the first thing must be one markdown table sorted from High to Low severity.

Use exactly these columns:

- `Severity`
- `Problem`
- `Location`
- `Comments`

Rules for that table:

- one row per finding
- sort all High findings first, then Medium, then Low
- use `High`, `Medium`, or `Low` in the `Severity` column
- keep `Problem` short and concrete
- keep `Location` short, using exact file and line references
- keep `Comments` empty unless one very important extra note is needed
- never put more than 25 words in any `Comments` cell

After the table, keep any extra text minimal.

## CLI history and historic evidence

When the review is driven by CLI commands or a durable goal ledger, preserve a chronological history of the investigation. The history is evidence, not a status summary.

Write one append-only iteration record for each material investigation step. Each iteration must use subpoints for:

- request or question
- commands or tool actions, including query structure
- result, relevant output, and exact errors
- recovery or retry pattern and exact commands
- learned rule, validated finding, rejected hypothesis, or unresolved gap
- user-facing update, if one was needed

Keep the subpoints in the order they occurred. Store the record in the durable `cli.md` rather than expanding the chat response. Chat may contain only a brief acknowledgment and a link or path to the updated ledger when the durable record is the useful outcome.

Do not replace earlier iterations with a condensed summary. Keep failures, unsupported assumptions, authentication problems, and recovery steps because they explain how the conclusion was reached. When updating an existing durable `cli.md`, archive the current file first using the workspace archival rule, then edit the canonical file in place. Preserve the existing iteration format and append the next iteration.

The review report and the historic CLI ledger are different artifacts: the report presents findings; `cli.md` preserves the evidence trail that produced them.

The table is a summary view, not a limit on review depth.

Do not collapse multiple distinct findings into one row just to stay short.

If the review finds more issues than fit comfortably in the table alone, keep the table first and then add short grouped bullets below it for the remaining grounded findings.

For each finding, only add short follow-up text when the table alone is not enough. If needed, keep it to:

- Severity.
- Why it matters.
- The condition or input that triggers it.

Then include, if needed:

- Open questions.
- Residual risk.
- Very short change summary.

If there are no findings, say that clearly and mention any test gap or coverage limit.

If there are findings outside the top severity items, still include them. Shorter format must not mean fewer checks.

## Behavior rules

- Do not fix code unless the user asks for a fix.
- Do not invent context that was not verified from files, tools, or user input.
- Use exact file and line references for findings.
- Prefer executable checks over pure opinion when a check is available.
- Keep the response short and direct.

## Example triggers

- "Use the code-review skill on this file."
- "Skill: code-review"
- "Skill: code-review /workspace/test_workdir/chai-session-files/Rupesh-Code_Review/testset_reg_lib.yaml"
- "Review this diff for bugs and missing tests."
- "Check whether this patch is safe to merge."