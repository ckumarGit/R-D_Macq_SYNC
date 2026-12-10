# Train agent: store session learnings, with approval

Shared procedure for Claude and GPT (Copilot). Trigger: the user says "train agent" or "train-agent", optionally with "ticket <ID>".

## Rules

- Run only when the user asks. Never at activation, never on your own.
- Every item needs evidence. No evidence, no item.
- Show every item as a numbered diff. Write only the ids the user approves. Silence is not approval.
- Write only through the helper `.github/scripts/apply-approved-knowledge.py`. Do not hand-edit the targets.
- The ticket file is in scope only when the user names the ticket in this request.
- No secret values (keys, tokens, passwords) in any item. The helper also rejects common patterns.
- Never `git commit` or `git push`. The user commits.

## Steps

1. **Harvest.** From this session (conversation, files read or changed, commands run, and `cli.md` if a goal is active), list candidate items of the four kinds below. For each one, note the evidence: commit plus `file:line`, command plus output, or a quote from the user.
2. **Check what is known.** Grep the target files. Already recorded: report "already known at `file:line`" and drop it. Partly recorded: propose a `replace_text` item instead of a new entry.
3. **Suggest a place** for each item with "Placement" below: the option (A to E), the target, and one line on why, plus the next-best option. One item, one target file.
4. **Write the proposal** to `/tmp/train-agent/proposal-<UTC time>.json` (scratch, not kept). Format below.
5. **Dry run:**
   ```bash
   python3 /workspace/git.test_fw_support/.github/scripts/apply-approved-knowledge.py --dry-run /tmp/train-agent/proposal-<UTC time>.json [--ticket <ID>]
   ```
6. **Present** the numbered list with the template below, then stop and wait.
7. **User reply**, for example "approve 1,3; drop 2; change 4: ...". For a change, edit the proposal, dry run again and show the changed items again.
8. **Apply** the approved ids:
   ```bash
   python3 /workspace/git.test_fw_support/.github/scripts/apply-approved-knowledge.py --apply /tmp/train-agent/proposal-<UTC time>.json --ids 1,3 [--ticket <ID>]
   ```
   Exit 2 (stale): a target changed, or an approved item shares a section with an item not approved. Drop the unapproved items from the proposal, dry run again, show the result, and ask again.
9. **Validation** runs inside `--apply`. Exit 1 after "files were written": fix the file with a new proposal item and show it.
10. **Report** the written paths and `git diff --stat`, and remind the user to commit.

If nothing qualifies, say "nothing new to propose" and list what was checked.

## Kinds

| Kind | What it is | Example |
|---|---|---|
| `access_fact` | Who or what can reach what, and what is denied | "jumpbox role is denied `logs:StartQuery`" |
| `system_fact` | How a component behaves, proven by code or output | "ops-api logs `received` before the script runs" |
| `recipe` | A command sequence that answered a question | "count webhook denials from live ops-api logs" |
| `gap_rule` | A working rule from a gap, already approved under `learning-from-gaps.md` R-02 | debugging R-04 |
| `ticket_learning` | A learning for the named ticket file | ticket section "10. Learnings" |
| `index_link` | A link line that makes a new file findable | a line in a group `README.md` or common-knowledge `INDEX.md` |

## Placement (suggest, never decide)

The agent suggests a place for every item. The user approves the place together with the text. Shared knowledge must live under `.github/common-knowledge/` so both Claude and GPT read it.

For each item, check the options in this order and suggest the first that fits:

| Option | When it fits | Target |
|---|---|---|
| A. Existing group | The item matches a topic already listed in common-knowledge `INDEX.md` "Topics" (read the group's `README.md` to confirm) | that group's matching file, or a new file in it (link it from the group's `README.md` or `INDEX.md` as its own item) |
| B. Infra group | Clusters, cloud accounts and roles, permissions, jumpbox, log shipping, platform services, and how they behave | `infra/` under common-knowledge; one file per area (for example `access.md`, `logging.md`), one `##` per environment, role or component |
| C. New group | No existing group fits and it is not infra | a new common-knowledge folder with a `README.md`, plus an `INDEX.md` "Topics" line, each its own item |
| D. Project knowledge | The item applies to one project that is neither DF nor core Chai guidance (for example the CLS temporary-view report) | `project-knowledge/<project>/` under common-knowledge; a new project folder needs its `README.md` and a row in `project-knowledge/INDEX.md`, each its own item |
| E. Specific location | The item only makes sense inside one repo outside this workspace | suggest the path; the helper refuses targets outside its allowlist, so the user writes it or approves a helper change |

Fixed targets:

| Kind | Target | Also update (own item) |
|---|---|---|
| `gap_rule` | target from the `always-follow-rules/learning-from-gaps.md` R-03 table | that table's "also update", plus an `agent-drift-log.md` row |
| `ticket_learning` | `/workspace/git.test_fw_support/_brain/learnings-from-ticket-n-tasks/<id>_<name>/<id>_<name>.md`, in the matching section | never a manifest or index |

- Do not suggest `memory/` or `memory/MEMORY.md`: GPT does not read them, and `memory/MEMORY.md` is only a pointer that takes no writes (retired 2026-12-08).
- Do not use "DF" as a label for this workspace's environments. DF means the data-foundation projects, whose agents live outside this repo.
- A new group or file needs its `README.md` and an `INDEX.md` link; each is its own item.
- Ticket plus shared knowledge is two items, each approved on its own.

## Entry format (facts and recipes)

```markdown
- <one-line fact or the question the recipe answers>
  Evidence: <commit plus file:line, command plus output, or user quote>
  Applies to: <environment, component or version>
  Verified: <YYYY-MM-DD>
```

A recipe adds the commands in a fenced block under the entry.

## Proposal format

```json
{"items": [
  {"id": 1, "kind": "access_fact",
   "target": ".github/common-knowledge/infra/access.md",
   "op": "append_under_heading", "heading": "## evn jumpbox",
   "text": "- ...", "why": "...", "evidence": "..."}
]}
```

| Field | Rule |
|---|---|
| `id` | Whole number, unique |
| `kind` | One of the kinds above |
| `target` | Path relative to `/workspace/git.test_fw_support`, ending in `.md` |
| `op` | `create_file` (target must not exist), `append_under_heading` (end of the section; missing heading is added at the end of the file), `append_line`, `replace_text` (needs `old`, which must match exactly once) |
| `heading` | Needed for `append_under_heading`, for example `## evn jumpbox` |
| `text`, `why`, `evidence` | Not empty |

Allowed targets: `.github/common-knowledge/**.md` and the ticket folder (`ticket_learning` with a matching `--ticket` only).

## Presentation template

```text
Proposed knowledge updates (approve by number, for example "approve 1,3"):

Placement suggestions (approve or change each):
  [1] B. infra group -> infra/access.md; why: <one line>; next best: <option and target>

[1] access_fact -> .github/common-knowledge/infra/access.md (append_under_heading)
    why: <why a future task needs this>
    evidence: <evidence>
    diff_hash: <12 chars>
    <diff from the dry run>

Already known (not proposed): <item> at <file:line>
Not proposed, no evidence: <item>
```

Paste each item block from the helper output unchanged, including `diff_hash`. Do not retype or shorten the diff. The helper rejects control characters, so what the user reads is what gets written.

## Helper exit codes

| Code | Meaning | Next step |
|---|---|---|
| 0 | OK | Report |
| 1 | Bad input, refused target, or validation failure | Read the `error:` line; fix the proposal or the file |
| 2 | Stale: a file or an approved diff changed since the dry run | Dry run again and show it again |

## Not proposed

- Session-only state: work in progress, temporary paths, the current task list.
- Anything already in git history or the code itself.
- Guesses, hypotheses, or facts not re-checked in this session.
- Secret values.
