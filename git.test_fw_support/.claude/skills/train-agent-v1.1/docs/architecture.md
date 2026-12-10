# train-agent skill: design (v1.0, amended in v1.1)

**v1.1 change (2026-10-14, user correction):** U6 and the `df-environment/` routing in section 3 are superseded. "DF" means the data-foundation projects, whose agents live outside this repo. The agent now suggests a place per item (existing group, new `infra/` group, new group, or a specific location) and the user approves it; see the shared guide's "Placement" section. `memory/MEMORY.md` is not a default target.

Status: **approved 2026-10-14**. Built per `/workspace/test_workdir/chai-session-files/train-agent-skill-plan.md`. No commit by the agent.

## Quick Read

- You trigger it ("train agent", optionally "ticket <ID>"). The agent harvests key learnings from the current session, with evidence.
- A helper script prints the exact diff per numbered item. You approve by number. Only approved bytes are written.
- Shared knowledge goes to `.github/common-knowledge/` (DF facts in a new `df-environment/` topic), so Claude and GPT both use it.
- Ticket files in `_brain/learnings-from-ticket-n-tasks/` are written only when you name the ticket.
- One procedure file is shared by both harnesses: a thin Claude skill wrapper plus a GPT routing line.

## User intent (verbatim, 2026-10-14)

> "I want to record the learnings reagarding source 2 (i.e., EKS and S3 Source and fluent-bit, etc.,) to the /workspace/git.test_fw_support/_brain/learnings-from-ticket-n-tasks/CGMDATAP-6131_pod-image-alv-enforcement/CGMDATAP-6131_pod-image-alv-enforcement.md and also to the agent (Chai) memory to leverage the learnings in future tasks or work."

> "as /workspace/git.test_fw_support/_brain/learnings-from-ticket-n-tasks is the user driven knowledge to load and work. I want a skill to be part of both claude and gpt in /workspace/git.test_fw_support which will train the agent with the key knowledge from the current session when user trigge the skill. desing build an independend skill to train agent with current latest knowledge by presenting what will be added to agent knowledge and get approval from user before adding it and then add it to the right files in right sturcture."

## User decisions (2026-10-14, in the brainstorm)

| # | Question | User's answer |
|---|---|---|
| U1 | Where does "agent (Chai) memory" go | Shared workspace knowledge (common-knowledge, both harnesses) |
| U2 | When to write the ticket learnings folder | Only when the user names the ticket file or ticket id |
| U3 | How to approve | Numbered list, approve by number; changed items are shown again |
| U4 | Kinds to harvest | Access and environment facts, system behaviour facts, working rules from gaps, proven recipes |
| U5 | Approach | B: shared guide plus wrappers, plus a write helper script with tests |
| U6 | Where DF-only facts live | A new common-knowledge DF topic `df-environment/`; the learning-from-gaps R-03 row is updated to match (needs separate approval) |
| U7 | Sections 1 to 5 below | Approved one by one in chat |

## Constraints (from files)

- Cross-harness: shared Markdown in `.github/common-knowledge/`, Claude-only files in `.claude/`, Copilot-only files in `.github/` (`agent-runtime-model.md`).
- Skill rules R-01 to R-10 (`always-follow-rules/skill-development.md`).
- Ticket folder: never in a manifest, written only on the user's ask, exact diff approved per change, no secrets (`copilot-instructions.md`, "Ticket Learnings Folder").
- `memory/` is not a GPT source (`copilot-instructions.md`, "Working Style").
- No `git commit` or `git push` by the agent (`CLAUDE.md`).

## 1. Components

| # | Component | Path | Purpose |
|---|---|---|---|
| 1 | Shared guide | `.github/common-knowledge/train-agent/README.md` | The single procedure for both harnesses |
| 2 | Routing table | inside 1 | Kind to target file; rules from gaps link to `learning-from-gaps.md` R-03 |
| 3 | Write helper | `.github/scripts/apply-approved-knowledge.py` | `--dry-run` prints the exact diffs; `--apply --ids` writes the approved items only |
| 4 | Helper tests | `.github/scripts/tests/test_apply_approved_knowledge.py` | unittest, temp workspace root |
| 5 | Claude skill | `.claude/skills/train-agent-v1.0/` (SKILL.md, README.md, STATUS.md, `docs/architecture.md`) | Thin wrapper: "load 1 first" |
| 6 | GPT routing | `.github/copilot-instructions.md`: a Task-Specific References line and a Mandatory Pre-Read row | "train agent" sends GPT to 1 |
| 7 | Index links | common-knowledge `INDEX.md`; `CLAUDE.md` "Available DF Skills" | Discoverability |

- The helper is a runtime script shared by both harnesses, so it lives in `.github/scripts/` beside the existing ones. R-10 covers build-time helpers only.
- All targets are tracked by git. `git diff` is the review and the rollback; no `_vN` archive copies are needed.

## 2. Flow

```mermaid
flowchart TD
  T([User: train agent]) --> H[Harvest with evidence]
  H --> K[Check known items]
  K --> R[Route each item]
  R --> D[Helper dry-run diffs]
  D --> A{User approves ids?}
  A -->|change| D
  A -->|approve ids| W[Helper apply ids]
  A -->|none| X([Stop, nothing written])
  W --> V[Run validator]
  V --> P([Report paths, diff stat])
```

1. Trigger by the user only. Add "ticket <ID>" to include the ticket file.
2. Harvest the four kinds (U4) from the conversation, files read or changed, and `cli.md` if a goal is active. Each item needs evidence: commit plus `file:line`, command plus output, or a user quote. Items with no evidence are listed as "not proposed: no evidence".
3. Grep the targets. Already recorded: report "already known at file:line". Partial overlap: propose a `replace_text` edit.
4. Route with the table in section 3.
5. Write the proposal to `/tmp/train-agent/proposal-<UTC time>.json` (scratch, not durable).
6. `--dry-run`, then show a numbered list: id, kind, target, why, evidence, diff.
7. User reply, for example "approve 1,3; drop 2; change 4: ...". Silence is not approval. Changed items are shown again.
8. `--apply --ids`. A drift-log row is added only for rules from gaps.
9. Run the validator.
10. Report the changed paths and `git diff --stat`, and remind the user to commit.

If nothing qualifies, say "nothing new to propose" and list what was checked.

## 3. Routing table

Paths are relative to `.github/common-knowledge/` unless shown in full.

| Kind | Applies to | Target | Also update |
|---|---|---|---|
| Rule from a gap | any | target from the `learning-from-gaps.md` R-03 table | that table's "Also update", plus an `agent-drift-log.md` row |
| Access or environment fact | DF environments (clusters, AWS roles, jumpbox) | `df-environment/access.md`, one `##` per environment | none |
| System behaviour fact | DF components (ops-api, webhook, fluent-bit, Argo) | `df-environment/components.md`, one `##` per component | none |
| Proven recipe | DF | `df-environment/recipes.md`, one `##` per question | none |
| Rule, fact or recipe, not DF-specific | general | the matching topic folder; a new topic folder is its own item | that folder's INDEX.md and README.md |
| Ticket learning | ticket named by the user | `_brain/learnings-from-ticket-n-tasks/<id>_<name>/<id>_<name>.md`, in the matching section | never a manifest or INDEX |

- One item, one target. Ticket plus shared knowledge means two items, each approved on its own.
- Entry format for facts and recipes: a one-line fact, then `Evidence:`, `Applies to:` and `Verified: <date>`.
- On first use, create `df-environment/README.md` and `INDEX.md`, and add links in common-knowledge `INDEX.md` and MEMORY.md "Shared Knowledge Sources". Each link is its own item.
- R-03 row change: "A fact that only applies to DF" now points to `df-environment/` instead of `memory/`, with a drift-log row. Approved separately during the build.

## 4. Helper contract

Input proposal:

```json
{"items": [{"id": 1, "kind": "access_fact", "target": ".github/common-knowledge/df-environment/access.md",
  "op": "append_under_heading", "heading": "## evn jumpbox role", "text": "- ...",
  "why": "...", "evidence": "..."}]}
```

- `kind`: `access_fact`, `system_fact`, `recipe`, `gap_rule`, `ticket_learning` or `index_link`.
- `op`:
  - `create_file`: the target must not exist;
  - `append_under_heading`: adds to the end of the section; if the heading is missing, heading and text go at the end of the file;
  - `append_line`;
  - `replace_text`: `old` must match exactly once.
- `--dry-run PROPOSAL`: builds the items in order, in memory. Prints `[id] kind -> target (op)`, why, evidence, the unified diff and the diff hash. Writes only `PROPOSAL.plan.json` (target base hashes and item diff hashes).
- `--apply PROPOSAL --ids 1,3 [--ticket ID]`:
  - exit 2 if any target changed since the dry run;
  - rebuilds the approved ids only, and exits 2 if any diff hash differs from the one shown;
  - writes each file atomically (temp file, then `os.replace`);
  - runs `validate-common-knowledge.py` with a synthetic payload and exits 1 on any `systemMessage`;
  - prints the changed paths.
- Guards reject the whole proposal before any write:
  - not a relative `.md` path inside the workspace;
  - not under `.github/common-knowledge/`, `memory/MEMORY.md`, or `_brain/learnings-from-ticket-n-tasks/` (the last only for `ticket_learning` with a matching `--ticket`);
  - secret patterns (`AKIA...`, `password=`, `token=`, private-key headers);
  - unknown `kind` or `op`, duplicate ids, or a missing `heading` or `old`.
- Exit codes: 0 ok, 1 bad input or validation failure, 2 stale proposal.
- Python standard library only.

## 5. Testing, versioning, first use

- Tests are written before the script. They cover:
  - each op, plus the missing-heading, `replace_text` with 0 or 2 matches, and `create_file`-exists errors;
  - path escapes, absolute paths, non-`.md` files and outside-allowlist paths;
  - ticket guards;
  - secret patterns;
  - dry run writes only the plan file;
  - stale base gives exit 2; changed subset diff gives exit 2; independent subset bytes equal the dry run;
  - a broken link gives exit 1.
- Guidance checks:
  - the validator is clean;
  - folder, `version:` and `[v1.0]` tag match (R-01, R-02);
  - every new path is linked from its INDEX file.
- `train-agent-v1.0`, status `incubating`. STATUS.md holds the changelog and audit. There is one audit pass by a fresh review agent before ship-ready (R-07).
- GPT limitation: the agent cannot run GPT here. It checks that the routing line and paths exist; the user tests the GPT trigger.
- First use: "train agent, ticket CGMDATAP-6131" on the current session (source 2 learnings: CloudWatch and S3 denials, fluent-bit Splunk and S3 outputs, node coverage, Splunk as the history source).

## Options register

| Id | Option | Trade-off |
|---|---|---|
| O1-A | Shared guide + thin wrappers; agent writes by hand | Little to build; write quality depends on procedure discipline |
| O1-B | O1-A + write helper with tests | Repeatable, approved bytes = written bytes; one more component to maintain |
| O1-C | Claude skill + procedure pasted into copilot-instructions | Fastest; duplicates guidance, breaks the `agent-runtime-model.md` no-duplication rule |
| O2-A | DF facts in `common-knowledge/df-environment/` | Both harnesses see them; R-03 row must change |
| O2-B | DF facts in `memory/` per R-03 | No rule change; GPT does not see them |
| O2-C | `memory/` + GPT pointer line | Both see them; changes the "memory/ is not a GPT source" rule |
| O3-A | Approve by number | One message, fine-grained |
| O3-B | One item at a time | Less to read per message; slow |
| O3-C | All or nothing | Simple; no partial approval |
