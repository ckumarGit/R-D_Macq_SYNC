# train-agent v1.1

Turns key learnings from the current session into updates to shared agent knowledge, after you approve each one.

## Use

| You say | What I may propose |
|---|---|
| `train agent` | Shared knowledge only, under `.github/common-knowledge/` (facts, recipes, approved rules). |
| `train agent, ticket CGMDATAP-2275` | The same shared items, plus ticket learning items for a file under `_brain/learnings-from-ticket-n-tasks/CGMDATAP-2275_<name>/`. |

How it works:

1. Say it when a session has something worth keeping. It never runs on its own.
2. You get a numbered list of exact diffs, each with its place and evidence.
3. Reply "approve 1,3", "drop 2" or "change 4: ...". Nothing is written until you approve. Shared and ticket items are approved separately.
4. The approved items are written and the changed files are listed. You commit.

What goes where:

- **Shared knowledge:** facts any later task can reuse.
- **Ticket file:** that ticket's design, decisions, open items and learnings. It is never loaded at session start; it is read only when you name it.
- **New ticket file:** say so in the prompt, for example "train agent, ticket CGMDATAP-2275. Ticket file only. Create CGMDATAP-2275_<name>/CGMDATAP-2275_<name>.md with Goal, Final design, Decisions, Open items, Learnings."
- The ticket id must look like `ABC-123`. The folder is `<id>_<short-name>`.

## Files

- Procedure (shared with GPT): `.github/common-knowledge/train-agent/README.md`
- Write helper: `.github/scripts/apply-approved-knowledge.py`
- Helper tests: `.github/scripts/tests/test_apply_approved_knowledge.py`
- Design: `docs/architecture.md`
- Changelog and audit: `STATUS.md`
