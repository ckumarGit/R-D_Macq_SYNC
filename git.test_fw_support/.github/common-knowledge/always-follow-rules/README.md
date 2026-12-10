# Always Follow Rules

Shared working rules for GPT, Copilot, and Claude flows in the chai workspace.

## When to read this

- Start of a new agentic-coding session when shared working-style rules are needed.
- At a decision point during work, when the next action is debugging, brainstorming, git work, tool choice, diagramming, or skill authoring.
- When feedback indicates a behavior should become a durable shared rule. Follow `learning-from-gaps.md`.

## File manifest

| File | What's in it |
| --- | --- |
| `INDEX.md` | Shared entrypoint listing the local detailed rule files in this folder. |
| `INDEX-of-rules.md` | One-line list of every rule across every file, with severity tag. Read this first to know what exists. |
| `debugging.md` | Rules while diagnosing issues. |
| `brainstorming.md` | Rules during Q&A, design walkthroughs, and planning sessions. |
| `git-and-commits.md` | Rules around git ops, commits, and PR creation. |
| `tool-usage.md` | Rules for file, terminal, and agent tool calls. |
| `skill-development.md` | Rules for building or updating Claude Code skills. |
| `diagrams.md` | Rules for Mermaid flowcharts and other renderable diagrams. |
| `confluence-diagrams.md` | Extra rules when a diagram is for Confluence: `.drawio` delivery, style mapping, import steps. |
| `communication.md` | Rules for how to talk to CK. |
| `learning-from-gaps.md` | How to name a gap, explain the fix, get approval, and store the approved rule. Read at session start. |

Coding-specific guidance now lives under `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/`.

## Rule format

Every rule in every file follows this exact structure:

```markdown
### R-<NN>: <short title>   [CRITICAL | STRONG | NICE]

**Rule:** <one-sentence imperative — what to do or not do>

**Why:** <the reason — usually a past incident, an observed failure mode, or a stated preference.>

**How to apply:** <when or where this kicks in — the trigger condition.>

**Example:** <a concrete code snippet, scenario, or before/after pair.>
```

Severity tags:

- `[CRITICAL]` — never break.
- `[STRONG]` — default behavior unless the user directs otherwise.
- `[NICE]` — preference; deviation is acceptable with a reason.

## How to add a new rule

0. Get CK's explicit approval first (`learning-from-gaps.md` R-02).
1. Pick the right file by activity (`learning-from-gaps.md` R-03).
2. Find the next free `R-<NN>` number in that file.
3. Write the new rule using the 5-field structure above.
4. Add a one-line entry to `INDEX-of-rules.md` under the matching section.

## How to deprecate a rule

Do not delete it. Append `[DEPRECATED <date> — <reason>]` to the title and move the rule to the bottom of its file under a `## Deprecated` heading.

## Source of truth

This folder is the shared source of truth for workspace-wide working-style rules in the chai workspace.