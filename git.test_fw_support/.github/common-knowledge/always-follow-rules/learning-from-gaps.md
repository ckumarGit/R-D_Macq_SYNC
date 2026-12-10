# Learning from gaps — always-follow-rules

How an agent learns when it misses a coding style, pattern, or rule. Read at session start. Apply the moment a gap is noticed, in the current session and every new one.

A gap is any place where the agent's output does not match the established style or pattern. Examples: a missing guard that sibling blocks have, a different naming or indent style, a skipped pre-read, or a user correction.

---

### R-01: Name the gap as soon as it is noticed   [CRITICAL]

**Rule:** When a gap is noticed, stop and say so in chat before moving on. Do not fix it silently, and do not hide it inside a larger reply.

**Why:** A silent fix repairs one file but teaches nothing. The same gap comes back in the next task or session.

**How to apply:** Triggers:
- CK corrects or questions the output ("why is this not guarded?").
- The agent sees its change differs from nearby code in the same file or repo.
- A linter, test, review, or validator flags something.
- The agent catches its own mistake.

**Example:** "Gap: `cm.yaml` adds `alv.txt` without the `evn` guard that the other blocks in that file use."

---

### R-02: Explain the gap and the fix, then ask for approval   [CRITICAL]

**Rule:** For every gap, send one short proposal with these six parts and wait for CK's explicit approval before writing any rule or guideline file.

1. **Gap** — what was wrong, in one line.
2. **Evidence** — `file_path:line_number` for the wrong output and for the pattern it should have followed.
3. **Why it happened** — the step that was skipped (for example, did not read sibling blocks, did not load a rule file).
4. **Fix** — the change to the current work.
5. **Proposed rule** — target file, next free `R-NN`, severity, and the 5 fields from `README.md` (Rule, Why, How to apply, Example).
6. **Files to update** — the full list from R-03.

**Why:** Rule files load into every future session. A wrong or overlapping rule spreads the mistake instead of preventing it, so CK decides what becomes a rule.

**How to apply:**
- Fixing the current work follows the normal task rules. Only the write to a rule file waits for approval.
- Approval must be explicit: only "yes" or "approved" count. Silence, or CK moving on to another topic, is not approval.
- If CK changes the proposal, show the changed version again before writing it.
- If an existing rule already covers the gap, propose an edit to that rule, not a new one.

**Example:**
```text
Gap: alv.txt in ops-api/templates/cm.yaml was not guarded for evn.
Evidence: cm.yaml:14 guards argocd_auth.txt with pipelineBranch "evn"; the new block at cm.yaml:210 had no guard.
Why it happened: did not check how sibling blocks in the same file are scoped.
Fix: wrap the block in {{- if eq .Values.cluster_context.pipelineBranch "evn" }}.
Proposed rule: coding-practices/must-follow-rules.md R-18 [STRONG] Match the scope guards of sibling blocks.
Files to update: must-follow-rules.md, agent-drift-log.md.
Approve?
```

---

### R-03: After approval, store the rule where every session loads it   [CRITICAL]

**Rule:** Once CK approves, write the rule to the right file, update its index, log the gap, and apply the rule for the rest of the current session.

**Why:** A rule only works if every agent and every new session reads it. A rule kept in chat, or in a file no manifest points to, is lost.

**How to apply:** Pick the target by topic:

| Gap is about | Write the rule to | Also update |
| --- | --- | --- |
| Coding style or pattern, any repo or language | `coding-practices/must-follow-rules.md` | none |
| DF-only coding practice | `coding-practices/df-coding-practices.md` | none |
| Debugging, brainstorming, git, tools, diagrams, skills, communication | the matching `always-follow-rules/<topic>.md` | `always-follow-rules/INDEX-of-rules.md` |
| This learning process itself | `always-follow-rules/learning-from-gaps.md` | `always-follow-rules/INDEX-of-rules.md` |
| An infra fact (clusters, cloud roles, jumpbox, log shipping, platform services) | a file under `infra/` | `infra/README.md` and common-knowledge `INDEX.md` when a file is new |
| A fact that only applies to one project (neither DF nor core Chai guidance) | `project-knowledge/<project>/` after the user approves the place (`train-agent/README.md` "Placement", option D) | `project-knowledge/INDEX.md` when the project folder is new |

Then, every time:
1. Use the next free `R-NN` in the target file and the 5-field format from `README.md`.
2. Add a row to `agent-drift-log.md` with the date, agent, task, missed topic (or "none, new rule"), the gap, and the new rule id.
3. If a new file was created, link it from its folder's `INDEX.md` and `README.md`. When every session must load it at start, ask the user, then link it from `CLAUDE.md` and `.github/copilot-instructions.md` (`memory/MEMORY.md` is retired and takes no writes).
4. Update `_brain/` only when the flow or the storage layout changes, not for each new rule.
5. Report the files changed, with paths.

**Example:** CK approves the `cm.yaml` guard rule. The agent adds `R-18` to `coding-practices/must-follow-rules.md`, adds a row to `agent-drift-log.md`, reports both paths, and checks sibling-block guards in every later edit in the session.

---

### R-04: Check the rule files before making the same kind of change   [STRONG]

**Rule:** Before a change of a kind that has an approved rule, read that rule and follow it.

**Why:** Writing a rule is only half the loop. A rule that is never re-read before the next similar change prevents nothing.

**How to apply:** Before editing code, scan `coding-practices/INDEX.md` and the coding `R-` titles. Before other work, scan `always-follow-rules/INDEX-of-rules.md`. If the same gap shows up again, say so and treat it as a drift: log it in `agent-drift-log.md` under R-03.

**Example:** Before adding a new block to a Helm template, the agent re-reads the sibling-block guard rule and copies the guard pattern used in the same file.

---

### R-05: Surface proposed knowledge improvements after a task   [STRONG]

**Rule:** Use verified task outcomes to spot gaps in the agent's instructions or knowledge, keep a short list of proposed improvements, and show the relevant ones to the user at a suitable point after the task. Store nothing without approval.

**Why:** R-01 to R-04 handle a gap in the agent's own output. Gaps in the instructions themselves, such as an unclear decision rule, a missing repository convention, avoidable repeated work or thin validation guidance, show up in the same tasks and are lost when nobody lists them.

**How to apply:**
- Each proposal states the gap, the evidence or example that showed it, and the instruction to add. A guess or a one-off assumption is not evidence and is not proposed.
- Persistent knowledge changes only when the user approves (R-02) or the `train-agent/README.md` procedure is run. R-03 says where an approved rule is stored.
- If a rule or fact already covers the gap, propose an edit to it, not a new entry.
- If the task showed no meaningful gap, say nothing. Do not produce an empty list or a boilerplate one.
- Higher-priority instructions and the user's own requirements stay as they are. If a proposal would conflict with them, ask first.

**Example:** "Proposed improvement: coding-practices has no rule for out-of-scope linter findings. Evidence: the repository linter reported errors in files this task did not touch. Suggested rule: fix only in-scope files and report the rest (must-follow-rules R-21). Approve?"
