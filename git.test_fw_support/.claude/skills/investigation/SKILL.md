---
name: investigation
description: Evidence-based root-cause investigation with a persistent adversarial QA sub-agent and verified, file-backed audit trail.
---

# Investigation Skill

Drive a rigorous, evidence-only investigation backed by a persistent QA sub-agent. Each investigation is named, persisted under `.logs/<name>/`, and resumable across sessions. The QA sub-agent lives for the duration of the investigation, accumulates context, and challenges every finding.

---

## STOP CONDITION (read first)

Do NOT produce a final user-facing answer until ALL of the following are true:

- `.logs/<name>/memory/investigation_report.md` exists with all three sections filled
  - `## 1. Context` placeholders replaced with real values
  - `## 2. Evidence Chain` has at least one finding AND at least one `QA verdict (ACCEPT)` line
  - `## 3. Root Cause` has been recorded via `investigation.py rootcause`
- `.logs/<name>/audit/log_NNN.md` exists with entries for every prompt and every tool call
- `python .claude/skills/investigation/investigation.py verify <name>` exits 0 (`OK`)

If any item is missing, the investigation is INCOMPLETE.

- Do NOT summarise findings to the user
- Write the missing pieces, run `verify`, then respond

---

## Core Principles

- **ZERO ASSUMPTIONS**
  - Every claim must be backed by concrete, verifiable evidence
  - "Appears to be", "indicates that", "likely", "probably" are rejected
- **ROOT CAUSE MANDATE**
  - Do not stop at the closest possibility
  - Do not stop at the most likely scenario
  - Drill until the primary trigger is identified
- **EVIDENCE DEPTH**
  - Surface-level evidence is insufficient
  - Dig until the PRIMARY SOURCE of failure is identified
- **REAL EVIDENCE ONLY**
  - Use actual MCP tool calls (Argo, Superset, Atlassian) and direct file/log/Bash reads
  - Placeholders, "would query", or summaries-of-summaries are forbidden
  - The Python helper does NOT fabricate findings; the model and the QA sub-agent perform all reasoning

### Evidence Standards

- **Acceptable evidence**
  - Database query results - exact SQL plus concrete returned values
  - Log file excerpts - timestamp plus source file path
  - Configuration files - specific parameter plus file path
  - Tool outputs - concrete IDs, exit codes, status values
  - Jira / Confluence content - issue or page key cited via Atlassian MCP
- **Unacceptable evidence**
  - "Appears to be" / "indicates that" statements
  - "Likely" or "probably" conclusions
  - Inferences without data backing
  - Summaries of prior summaries with no fresh source
  - Tool calls described but not executed ("would query", "should return")

---

## Parameters

- `target_description` (required)
  - The specific issue, workflow, test case, or system problem to investigate
- `investigation_name` (optional)
  - Slug for the persistence directory; auto-derived if omitted
  - Pass `--name <name>` to force a custom slug

---

## CLI

| Command | Behaviour | First action |
|---|---|---|
| `/investigation --help` | Print help | `investigation.py help` |
| `/investigation --list` | List existing investigations | `investigation.py list` |
| `/investigation <prompt>` | Start a new investigation; auto-derive slug | `investigation.py init "<prompt>"` |
| `/investigation --name <name> <prompt>` | Start with a custom slug | `investigation.py init --name <name> "<prompt>"` |
| `/investigation --cont <name> <prompt>` | Continue an existing investigation | `investigation.py append <name> "<prompt>"` |
| `/investigation --load <name>` | Load report into context for review | `investigation.py load <name>` |

---

## Two-Voice Protocol (Main + QA sub-agent)

The skill operates with two voices for the entire investigation lifecycle.

- **Main agent (you)**
  - Gathers evidence with real tool calls
  - Records findings, Why iterations, and the final root cause
  - Decides what to investigate next based on QA verdicts
- **QA sub-agent (persistent)**
  - Spawned once during Phase 0 via the `Agent` tool
  - Lives for the entire investigation; resumed via `SendMessage` for every finding cycle
  - Default stance: REJECT until evidence is concrete and verifiable
  - Returns a structured verdict per cycle: `ACCEPT`, `REJECT`, or `DRILL` with a reason and demand
- **Continuity rule**
  - The QA sub-agent's ID is persisted in `.logs/<name>/qa_agent.txt` via `investigation.py qa-set`
  - If the skill is re-invoked on the same investigation in the same session, reuse the saved ID via `SendMessage`
  - A fresh `init` always spawns a fresh QA sub-agent (no cross-investigation contamination)
  - If the saved sub-agent has been garbage-collected (rare), spawn a new one and re-record the ID

### QA sub-agent prompt template

When spawning (Phase 0) or resuming the QA sub-agent, brief it with:

```
You are the QA reviewer for an evidence-based root-cause investigation.

Investigation: <name>
Target: <target_description>
Report path: .logs/<name>/memory/investigation_report.md (read it before each verdict)

For each finding the Main agent presents, return ONLY this structure:
  VERDICT: ACCEPT | REJECT | DRILL
  REASON: <one sentence explaining the verdict>
  DEMAND: <if REJECT or DRILL, the specific evidence/query/file you require>

Default to REJECT unless every claim is backed by concrete, verifiable evidence
(SQL + result, log line + path, Jira key, exit code, etc.). Watch for inconsistency
across findings - you have memory of every prior verdict in this investigation.
```

---

## Phase 0 - Mandatory First Actions

Skipping is forbidden. Run in order:

- [ ] **Scaffold persistence**
  - `python .claude/skills/investigation/investigation.py init "<target_description>"` (or with `--name`)
  - Capture the resolved name from stdout
- [ ] **Verify scaffold**
  - `python .claude/skills/investigation/investigation.py exists <name>` (must exit 0)
- [ ] **Spawn the persistent QA sub-agent**
  - Use `Agent` with `subagent_type=general-purpose`, briefed with the prompt template above
  - Capture the sub-agent ID from the Agent tool result
- [ ] **Persist the QA agent ID**
  - `python .claude/skills/investigation/investigation.py qa-set <name> <agent_id>`
- [ ] **Announce to the user**
  - One sentence: investigation name, report path, "QA sub-agent <id> active"

---

## Phase 1 - Setup

- [ ] **Fill the Context section** with real values (Edit `investigation_report.md`)
  - `scope:` what is and isn't in scope
  - `environment:` DEV / TEST / PROD / EVN / EVT
  - `related Jira / workflow IDs:` concrete IDs only

---

## Phase 2 - Evidence Loop with QA Validation

For each finding cycle, in this order:

- [ ] **Gather evidence with real tool calls**
  - MCP (Argo / Superset / Atlassian), Read, Grep, Bash
  - Show the exact SQL / command / path / Jira key in your output
- [ ] **Append to audit log immediately after each tool call**
  - `python .claude/skills/investigation/investigation.py audit <name> "<short summary>"`
- [ ] **Record the finding**
  - `python .claude/skills/investigation/investigation.py finding <name> "<claim>" "<source>" "<qa_challenge>" "<qa_verdict>"`
- [ ] **Send the finding to the QA sub-agent**
  - `SendMessage` to the persisted QA agent ID with the new finding
  - Wait for `VERDICT / REASON / DEMAND` block
- [ ] **Persist the QA verdict**
  - `python .claude/skills/investigation/investigation.py qa-verdict <name> <ACCEPT|REJECT|DRILL> "<reason>" "<demand>"`
- [ ] **Act on the verdict**
  - `ACCEPT` -> proceed to Why-drilling or next finding
  - `REJECT` -> gather the demanded evidence in the same response (no stopping)
  - `DRILL` -> add a Why iteration and return to evidence gathering
- [ ] **Why-drilling**
  - `python .claude/skills/investigation/investigation.py why <name> "<question>" "<answer>"`
  - No fixed iteration count; continue until termination conditions are met:
    - (a) a concrete mechanism is identified with verifiable evidence, AND
    - (b) the next "Why" cannot be answered without leaving the system's scope

---

## Phase 3 - Root Cause Consolidation

- [ ] **Distinguish symptom vs root cause**
  - Symptom = downstream effect, observable manifestation, correlation, intermediate failure in the chain
  - Root cause = primary trigger, necessary condition, sufficient explanation, mechanistic, actionable
- [ ] **Record the root cause**
  - `python .claude/skills/investigation/investigation.py rootcause <name> "<trigger>" "<mechanism>" "<why_not_symptom>" "<remediation>"`
- [ ] **Final QA challenge**
  - Send the proposed root cause to the QA sub-agent for one last verdict
  - Persist via `qa-verdict`
  - If REJECT or DRILL, return to Phase 2

---

## Phase 4 - Verification & Close-out (BLOCKING)

- [ ] **Run the verification gate**
  - `python .claude/skills/investigation/investigation.py verify <name>`
  - Must print `OK` and exit 0
- [ ] **`verify` checks**
  - Report exists and is non-empty
  - All three section headers present
  - Context placeholders replaced
  - Evidence Chain has at least one finding (skeleton removed)
  - Root Cause recorded (skeleton removed)
  - At least one `QA verdict (ACCEPT)` line present
  - At least one audit log file with content
- [ ] **Only after `OK`** -> respond to the user with the report path and a 1-3 line summary

### Quality Gates (mapping verify checks to named gates)

When `verify` exits non-zero, the failure maps to one of these gates. Use the names when reporting status to the user.

1. **No Assumption Gate** - every claim has concrete evidence (Core Principles)
2. **Source Verification Gate** - sources accessible and validated (Phase 2)
3. **Logic Chain Gate** - evidence supports conclusion (QA verdict)
4. **Completeness Gate** - all aspects covered (Phase 1 Context filled)
5. **Root Cause Depth Gate** - primary cause identified (Phase 3 rootcause)
6. **Why-Loop Gate** - terminated only on documented conditions (Phase 2)
7. **Causal Mechanism Gate** - mechanism proven, not just correlation (Phase 3)
8. **Persistence Gate** - report + audit log written (`verify`)
9. **Verification Gate** - `investigation.py verify <name>` exits 0 (`verify`)
10. **QA Acceptance Gate** - at least one ACCEPT verdict from the QA sub-agent (`verify`)

Gates 8, 9, and 10 are mechanically enforced. Gates 1-7 are enforced by the model + QA sub-agent and recorded but not judged by the helper.

---

## Forbidden / Required

| Forbidden | Required |
|---|---|
| Producing a final answer before `verify` prints `OK` | Run `verify` and act on its output |
| Treating persistence as post-hoc cleanup | Append to audit + report inside the same cycle as the tool call |
| Skipping the QA sub-agent because "the question is simple" | Spawn QA in Phase 0 and consult it on every finding |
| "Investigation must continue" without continuing | Execute the demanded tool call in the same response |
| Storing reports outside `.logs/<name>/` | All artefacts live under `.logs/<name>/` |
| Calling `rootcause` with vague placeholders to satisfy `verify` | Concrete trigger, mechanism, remediation only |
| Stopping after a QA REJECT verdict | Address the demand and re-submit the finding |
| Editing the report only at the end of the session | Append findings, audit lines, and Why iterations inside the same cycle they happen |

---

## Persistence Layout

```
.logs/<name>/
├── memory/
│   └── investigation_report.md   # 3 sections: Context / Evidence Chain / Root Cause
├── audit/
│   ├── log_001.md                # appended on every prompt + every tool call
│   └── log_002.md                # auto-rotated when log_001 exceeds ~1MB
└── qa_agent.txt                  # ID of the persistent QA sub-agent for this investigation
```

The Python helper writes the skeleton; the model and the QA sub-agent fill in real content via `finding`, `why`, `rootcause`, `qa-verdict`.

---

## Tools

Inherited from the `df` and `test_tools` agents. Pick by domain:

- **Argo MCP** (`mcp__test_tools__test_tools_argo_*`) - workflow status, logs, node graph
- **Superset MCP** (`mcp__test_tools__test_tools_superset_query`) - Aurora and Redshift queries
- **Atlassian MCP** (`mcp__atlassian-rovo__*`) - Jira issues, Confluence pages
- **Read / Grep / Glob / Bash** - source code, config files, system inspection
- **Agent + SendMessage** - spawn and resume the persistent QA sub-agent
