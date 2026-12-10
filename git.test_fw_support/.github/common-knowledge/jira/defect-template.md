# Jira Defect Template

Use this for DF defects and regression defects.

## Core rules

- Default Jira project: `CGMDATAT` unless the user explicitly says otherwise.
- Default defect parent: `CGMDATAT-88` unless the user explicitly provides an alternative.
- Summary pattern:
  - regular defect: `[Project-Stream]|[Project]|-Short defect summary`
  - regression defect: `[Project-Stream]|[Project]-Regression|-Short defect summary`
- Do not add labels to defects unless the user explicitly overrides that rule.
- Verify each factual point before drafting.
- Show the full draft and get explicit approval before create or update.
- Write the summary and opening explanation in plain English first.
- Lead with the observable failure and business-facing effect before low-level internals.
- Keep wording short, direct, and readable by someone outside the module.
- Do not imply a root cause or fix direction as fact unless it is verified.
- Replace internal framework wording with plain reader-facing wording unless the technical term is required for accuracy.
- Do not use internal shorthand such as `slice`, `path`, `signal`, `boundary`, `flow`, or similar process words when a simpler phrase would be clearer.

## Summary options

- Project streams: `DF`, `E2E`, `Common`
- DF projects: `Snapshot-D3`, `Snapshot-D4`, `Offline`, `HLBA`, `RLS`, `CLS`, `MA`
- If the stream or project is unclear from the evidence, ask the user.

## Body shape

- `**Issue Summary:**`
- `**Expected Result:**`
- `**Fail Evidence:**`
- `**Pass Reference Evidence:**` optional
- `**Technical Details:**` optional

Use bold section headings and normal Jira bullets. Do not add empty spacer lines before bullets.

Write defects in pyramid style:

1. Main problem first in simple language.
2. Expected result next.
3. Failure evidence after that.
4. Technical detail only when it helps explain the issue.

The ticket should be readable by a layman with no project knowledge. Avoid leading with jargon, internal trigger names, table names, or assertion names unless they are needed to explain the defect.

Language rules tightened from recent ticket feedback:

- Prefer plain words like `user can see 0 records` over framework-centric wording when both say the same thing.
- If a technical term is necessary, pair it with the observable effect in the same sentence or bullet.
- Keep `Issue Summary` focused on what failed, where it failed, and the immediate effect. Do not turn it into an investigation memo.
- Rewrite internal test-framework wording into user-facing wording. Describe the failing check, visible result, or missing system outcome rather than the internal mechanism label.
- Good: `the row-level security check failed`
- Avoid: `the Rls slice failed`
- Good: `the policy was visible but the user still saw 0 rows`
- Avoid: `the effective-access path failed after the platform signal appeared`

Recommended fill pattern:

- `Issue Summary`: 2 to 4 short sentences explaining what failed, where it failed, and the immediate result.
- `Fail Evidence`: lead with exact run identifiers and one short proof point, not a raw log dump.
- `Technical Details`: only include low-level internals when they help explain the defect.

The defect should answer these questions in order at first glance:

1. What is broken?
2. What should have happened instead?
3. Where do I look next if I need more detail?

## Default behavior

- Do not add `Steps to Reproduce` by default.
- Do not make `Failed Test` a mandatory top-level field.
- Include `Failed Test` only when it adds diagnostic value for the defect category.
- Keep technical detail short and supportive rather than dominant.
- Do not assume labels. Use no labels unless the user explicitly asks.
- Keep optional fields blank unless the user explicitly confirms content.
- Do not bury the key run identifiers deep in the ticket body.

## Regression-specific requirements

- Components:
  - `Regression`
  - `DF | Automation Test`
- Parent: `CGMDATAT-88` by default unless the user explicitly provides another parent.
- Mandatory fail-evidence fields:
  - environment
  - TC ID
  - workflow ID
  - `test_set_run_id`
- Recommended context anchor when available:
  - reference pass run
- `Failed Test` is optional.

## Required fields and defaults

- Mandatory for all defects:
  - `Issue Summary`
  - `Expected Result`
  - `Fail Evidence`
- Mandatory for regression defects:
  - environment
  - TC ID
  - workflow ID
  - `test_set_run_id`
  - components `Regression` and `DF | Automation Test`
  - parent `CGMDATAT-88` unless the user explicitly provides another parent
- Optional:
  - `Failed Test`
  - `Pass Reference Evidence`
  - `Technical Details`
  - `Workaround`

Recommended evidence order inside `Fail Evidence`:

1. failure observed
2. one direct proof point
3. confirmed root cause if known
4. pass comparison if relevant

If a pass baseline exists for a regression defect, add one short outcome-focused comparison showing what differed in the last known good run.

## Anti-patterns

- Do not lead with table names, trigger names, assertion names, SQL errors, or raw logs unless they are required to identify the defect.
- Do not write the whole ticket as raw evidence without an explanation layer.
- Do not add optional sections with weak content only to fill the template.
- Do not assume readers know the workflow, system boundary, or testcase intent.
- Do not front-load suspected implementation detail when a simpler defect statement would be clearer.
- Do not let technical wording drown out the observable failure.
- Do not use internal RCA or framework shorthand when plain words describe the same failure.

When low-level technical detail is crucial, include it after the plain-English explanation or pair it with a short explanation of why it matters.

## Confirmation Before Creation

- Show the full summary, description, parent, components, and any links before create or update.
- Get explicit user approval before create or update.
- If the user changes any field, re-confirm the updated draft before creating.
- Keep optional fields blank unless the user explicitly confirms values.
- Use `Unassigned` explicitly in drafts when no assignee is wanted.

## Verification Checklist

- Jira project confirmed
- summary pattern confirmed
- layman-first summary used
- expected result included
- fail evidence included and proves the failure
- regression defaults applied when relevant
- final draft approved before create or update

## Source

This file is the shared source of truth for Jira defect drafting in the chai workspace.
Do not use `/workspace/git.test_fw_support/memory/jira_defect_template.md` as the GPT-facing source.