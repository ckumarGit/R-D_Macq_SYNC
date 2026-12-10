# Investigation Skill — Flow

The investigation skill drives an evidence-only root-cause analysis backed by a persistent adversarial QA sub-agent. It is invoked when a defect, regression failure, or system anomaly requires verified findings rather than assumptions. It produces a structured report under `.logs/<name>/` — three sections (Context, Evidence Chain, Root Cause) — and a matching audit trail; the report must pass a mechanical verification gate before any result is shown to the user.

---

## Overview

Happy path only. Each box is a phase; the evidence loop iterates until the QA sub-agent accepts findings and the root cause.

```mermaid
flowchart TD
    classDef start   fill:#1f6feb,stroke:#1f6feb,color:#fff
    classDef ok      fill:#1a7f37,stroke:#1a7f37,color:#fff
    classDef fail    fill:#cf222e,stroke:#cf222e,color:#fff
    classDef warn    fill:#9a6700,stroke:#9a6700,color:#fff
    classDef sub     fill:#2d333b,stroke:#444c56,color:#cdd9e5
    classDef neutral fill:#373e47,stroke:#444c56,color:#cdd9e5

    A(["Invoke Skill"]):::start
    B[["Phase 0\nBootstrap"]]:::sub
    C[["Phase 1\nFill Context"]]:::sub
    D[["Phase 2\nEvidence Loop"]]:::neutral
    E[["Phase 3\nRoot Cause"]]:::neutral
    F[["Phase 4\nVerify Gate"]]:::sub
    G(["Respond to User"]):::ok

    A ==> B ==> C ==> D ==> E ==> F ==> G
```

---

## Phase 0 — Bootstrap

Mandatory first actions. Skipping any step is forbidden.

```mermaid
flowchart TD
    classDef start   fill:#1f6feb,stroke:#1f6feb,color:#fff
    classDef ok      fill:#1a7f37,stroke:#1a7f37,color:#fff
    classDef fail    fill:#cf222e,stroke:#cf222e,color:#fff
    classDef warn    fill:#9a6700,stroke:#9a6700,color:#fff
    classDef sub     fill:#2d333b,stroke:#444c56,color:#cdd9e5
    classDef neutral fill:#373e47,stroke:#444c56,color:#cdd9e5

    A(["Invoke Skill"]):::start
    B["investigation.py init\n(derive slug)"]:::neutral
    C{"exists exits 0?"}:::warn
    D[["Spawn QA Sub-Agent\nvia Agent tool"]]:::sub
    E["investigation.py qa-set\n(persist ID)"]:::neutral
    F["Announce to User\n(name + QA ID)"]:::ok
    ERR(["Abort"]):::fail

    A ==> B --> C
    C -- yes --> D --> E --> F
    C -- no --> ERR
```

`investigation.py init` derives a kebab-case slug from the prompt (max 60 chars) and appends `-2`, `-3`, etc. to avoid collisions. It writes the three-section skeleton to `.logs/<name>/memory/investigation_report.md` and creates the first audit log at `.logs/<name>/audit/log_001.md`.

The QA sub-agent is spawned once with a fixed prompt template (see SKILL.md). Its ID is written to `.logs/<name>/qa_agent.txt` and reused for the entire investigation via `SendMessage`. A `--name` flag allows an explicit slug; `--cont` resumes an existing investigation without re-spawning the QA sub-agent.

---

## Phase 1 — Context

Fill the three placeholders in section 1 of the report with real values: `scope`, `environment`, and `related Jira / workflow IDs`. No evidence gathering starts until all three are non-placeholder.

---

## Phase 2 — Evidence Loop

The core investigation cycle. Repeats until the root cause is ready for Phase 3.

```mermaid
flowchart TD
    classDef start   fill:#1f6feb,stroke:#1f6feb,color:#fff
    classDef ok      fill:#1a7f37,stroke:#1a7f37,color:#fff
    classDef fail    fill:#cf222e,stroke:#cf222e,color:#fff
    classDef warn    fill:#9a6700,stroke:#9a6700,color:#fff
    classDef sub     fill:#2d333b,stroke:#444c56,color:#cdd9e5
    classDef neutral fill:#373e47,stroke:#444c56,color:#cdd9e5

    A(["Enter Loop"]):::start
    B[["Gather Evidence\n(MCP/Read/Bash)"]]:::sub
    C["investigation.py audit\n(log tool call)"]:::neutral
    D["investigation.py finding\n(record claim)"]:::neutral
    E[["SendMessage\nto QA Sub-Agent"]]:::sub
    F{"QA Verdict?"}:::warn
    G["investigation.py why\n(add iteration)"]:::neutral
    H{"Why loop\nclosed?"}:::warn
    I(["Proceed to\nPhase 3"]):::ok

    A ==> B --> C --> D --> E --> F
    F -- REJECT --> B
    F -- DRILL --> G --> H
    H -- no --> B
    H -- yes --> I
    F -- ACCEPT --> H
```

Every tool call must be followed immediately by `investigation.py audit` to append a timestamped note to the current audit log. Audit logs auto-rotate at 1 MB (`log_001.md`, `log_002.md`, …).

`investigation.py finding` requires four arguments: `claim`, `source`, `qa_challenge`, and `qa_verdict`. All must be non-empty. The helper appends a `### Finding` block to section 2 of the report.

The QA sub-agent returns one of three verdicts:

- `ACCEPT` — finding is concrete and verifiable; proceed to Why-drilling or Phase 3.
- `REJECT` — finding lacks evidence; gather the demanded evidence in the same response turn.
- `DRILL` — finding is accepted but shallow; add a Why iteration and re-gather.

Why iterations use `investigation.py why` (question + answer pairs appended to section 2). The loop terminates when a concrete mechanism is identified with verifiable evidence AND the next "Why" cannot be answered without leaving the system's scope.

---

## Phase 3 — Root Cause

```mermaid
flowchart TD
    classDef start   fill:#1f6feb,stroke:#1f6feb,color:#fff
    classDef ok      fill:#1a7f37,stroke:#1a7f37,color:#fff
    classDef fail    fill:#cf222e,stroke:#cf222e,color:#fff
    classDef warn    fill:#9a6700,stroke:#9a6700,color:#fff
    classDef sub     fill:#2d333b,stroke:#444c56,color:#cdd9e5
    classDef neutral fill:#373e47,stroke:#444c56,color:#cdd9e5

    A(["Enter Phase 3"]):::start
    B["Distinguish\nSymptom vs Cause"]:::neutral
    C["investigation.py\nrootcause (4 fields)"]:::neutral
    D[["SendMessage\nFinal QA Challenge"]]:::sub
    E{"QA Verdict?"}:::warn
    F(["Proceed to\nPhase 4"]):::ok

    A ==> B --> C --> D --> E
    E -- ACCEPT --> F
    E -- REJECT --> A
    E -- DRILL --> A
```

`investigation.py rootcause` takes four fields: `trigger`, `mechanism`, `why_not_symptom`, and `remediation`. It replaces the skeleton in section 3 of the report. Vague placeholders cause `verify` to fail. A symptom is a downstream observable effect; the root cause is the primary trigger with a proven causal mechanism.

---

## Phase 4 — Verification Gate

`investigation.py verify <name>` checks all of the following mechanically:

- Report exists and is non-empty.
- All three section headers present (`## 1. Context`, `## 2. Evidence Chain`, `## 3. Root Cause`).
- Context placeholders replaced (scope, environment, Jira IDs).
- Evidence Chain has at least one real finding (skeleton line removed).
- Root Cause recorded (skeleton line removed).
- At least one `QA verdict (ACCEPT)` line present.
- At least one audit log file with content.

If any check fails, `verify` exits 2 and prints the failing items. The model must fix each item and re-run `verify`. Responding to the user before `verify` exits 0 is forbidden.

---

## Persistence Layout

```
.logs/<name>/
├── memory/
│   └── investigation_report.md   # skeleton filled during the investigation
├── audit/
│   ├── log_001.md                 # every prompt + every tool call logged here
│   └── log_002.md                 # auto-created when log_001 exceeds 1 MB
└── qa_agent.txt                   # QA sub-agent ID for SendMessage reuse
```

---

## Entry and Exit Criteria

| Gate | Condition | What happens next |
|---|---|---|
| Entry | `target_description` provided | Phase 0 scaffold begins |
| Scaffold OK | `exists` exits 0 | QA sub-agent spawned |
| QA Active | QA agent ID in `qa_agent.txt` | Phase 1 context fill |
| Context Filled | All Phase 1 placeholders replaced | Phase 2 evidence loop |
| Evidence Accepted | At least one `QA verdict (ACCEPT)` | Why-drilling or Phase 3 |
| Why Loop Closed | Concrete mechanism; next Why leaves scope | Root cause recording |
| Root Cause Recorded | `rootcause` called with concrete values | Final QA challenge |
| Final QA Accept | QA sub-agent returns ACCEPT on root cause | Phase 4 verify gate |
| Verify OK | `verify` exits 0 and prints `OK` | Respond to user |
| Verify Fail | `verify` exits 2 | Fix failing items; re-run verify |
