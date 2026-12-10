# Jira Story Template

Use this for DF non-defect stories and tasks.

## Core rules

- Default Jira project: `CGMDATAT` unless the user explicitly says otherwise.
- Default Jira `Team` field: `Everest SQ4` unless the user explicitly says otherwise. It is a ticket field like labels or components, not body text.
- Summary pattern: `[Project-Stream]|[Project]|-Short summary`
- Verify claims before drafting.
- Show the full draft and get explicit approval before create or update.
- Use `Unassigned` explicitly in the confirmed field list when no assignee is wanted.
- Write the summary and first two body sections in plain English that a non-specialist can follow.
- Lead with the user-visible problem or the work objective, not internal function names, assertion names, table names, or implementation detail.
- Keep wording direct and concrete. Prefer short sentences over framework-heavy or design-doc language.
- Do not add prescriptive implementation language unless the user explicitly wants that level of detail.
- Default to the smallest readable story body. Shorter is better when the ticket is clear without extra structure.
- Replace internal framework wording with plain business wording unless the technical term is required for accuracy.
- Do not use internal shorthand such as `slice`, `path`, `signal`, `boundary`, `flow`, or similar process words when a simpler reader-facing phrase would say the same thing.

## Body shape

- `**Objective:**`
- `**Problem Statement:**`
- `**Acceptance Criteria:**` required for Stories and Tasks; use the fewest clear, verifiable bullets needed to confirm completion.
- `**Technical Requirements:**` optional
- `**Dependencies:**` optional
- `**Definition of Done:**` optional

Use normal Jira bullets under section headings. Do not add empty spacer lines before bullets.

Write stories in layman-first order:

1. What needs attention or investigation.
2. What is being observed today in simple terms.
3. Only then the supporting technical context if it is truly needed.

Default short form for simple stories:

1. `Objective`
2. `Problem Statement`

Add `Dependencies` only when another ticket, team, or upstream check genuinely matters to delivery.
Add `Technical Requirements` or `Definition of Done` only when the user explicitly wants that extra control.

The story should be readable by someone who does not know the module already. Avoid opening with jargon, acronyms without context, or low-level system names unless they are required to identify the work.

Plain-language rewrite rule:

- If a sentence uses internal test-framework wording, rewrite it in terms of what the testcase does or what the user sees.
- Good: `the row-level security check failed`
- Avoid: `the Rls slice failed`
- Good: `the policy became visible but the user still saw 0 rows`
- Avoid: `the platform signal was present but the effective-access path failed`

## Section limits

- `Technical Requirements` must be boiled down to 3 bullets or fewer.
- If there is a real need for more than 3 `Technical Requirements` bullets, explain why and get user approval before drafting or updating with more than 3.
- `Definition of Done` must be boiled down to 5 bullets or fewer.
- If there is a real need for more than 5 `Definition of Done` bullets, explain why and get user approval before drafting or updating with more than 5.

`Technical Requirements` and `Definition of Done` are opt-in sections:

- Do not add either section by default.
- Add either section only after explicit user approval.
- If the user asks for a shorter or more layman version, remove these sections unless they are explicitly required.
- If the user has not approved them, stop the draft at `Objective`, `Problem Statement`, and any necessary `Dependencies`.
- If the user asks for a simpler or more layman version, remove technical checklist language before adding more detail.

## Default behavior

- Do not add optional sections unless the user asks or the ticket clearly needs them.
- Do not use `Technical Requirements` or `Definition of Done` as filler sections.
- Default to the shortest body that still explains the work clearly.
- For a straightforward enhancement story, two sections are usually enough: `Objective` and `Problem Statement`.
- Do not assume parent, links, component, priority, labels, or assignee. `Team` defaults to `Everest SQ4` (see Core rules).
- When drafting a Story, Task, or Sub-task for the Basecamp epic `CGMDATAT-3913`, recommend Team `Everest SQ4` and ask the user to confirm or change it before creation. For Stories and Tasks, recommend Parent `CGMDATAT-3913` and ask the user to confirm or change it. For a Sub-task, ask the user to confirm or change its immediate Parent issue.
  Evidence: User request in this session asks to recommend Team Everest SQ4 and Parent CGMDATAT-3913 for tickets added to the epic and later clarifies coverage for Stories, Tasks, and Sub-tasks, then corrects the epic name to Basecamp.
  Applies to: Jira Stories, Tasks, and Sub-tasks associated with Basecamp epic CGMDATAT-3913.
  Verified: 2026-10-21

## Anti-patterns

- Do not write the opening in analyst jargon when plain business language would work.
- Do not make the story sound like the fix is already known if the real task is investigation.
- Do not pad the description with process-heavy checklist sections unless the user explicitly wants them.
- Do not repeat the same point across `Objective`, `Problem Statement`, and optional sections.
- Do not use internal test-framework or RCA jargon when plain words describe the same problem.
- Do not put project-plan identifiers (plan item numbers such as `5.1`, row numbers, predecessor IDs) in the summary, body, or links. Refer to other work by its plain description or Jira key.

## Source

This file is the shared source of truth for Jira story and task drafting in the chai workspace.
Do not use `/workspace/git.test_fw_support/memory/jira_story_template.md` as the GPT-facing source.