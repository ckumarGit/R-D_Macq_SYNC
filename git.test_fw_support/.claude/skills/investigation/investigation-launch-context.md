# Investigation Skill — Launch Context

## Overview

The investigation skill does not load domain memory itself. It relies entirely on what the
agent already has in context from its activation sequence. The launch location therefore
determines which domain knowledge is available when the skill runs.

**Path A — launched from `df/` (Level 1)**

```mermaid
flowchart LR
    classDef start   fill:#1f6feb,stroke:#1f6feb,color:#fff
    classDef ok      fill:#1a7f37,stroke:#1a7f37,color:#fff
    classDef fail    fill:#cf222e,stroke:#cf222e,color:#fff
    classDef warn    fill:#9a6700,stroke:#9a6700,color:#fff
    classDef sub     fill:#2d333b,stroke:#444c56,color:#cdd9e5
    classDef neutral fill:#373e47,stroke:#444c56,color:#cdd9e5

    A(["Start from df/"]):::start
    B["Load CLAUDE.md\ntest_tools + df"]:::neutral
    C["Load df/memory\nvia MEMORY.md"]:::neutral
    D["Invoke skill"]:::sub
    E["df triage.md\nin context"]:::ok
    F["No child-agent\ndomain memory"]:::fail

    A ==> B ==> C ==> D --> E
    D -.-> F
```

**Path B — launched from `df/snapshot/` (Level 2)**

```mermaid
flowchart LR
    classDef start   fill:#1f6feb,stroke:#1f6feb,color:#fff
    classDef ok      fill:#1a7f37,stroke:#1a7f37,color:#fff
    classDef fail    fill:#cf222e,stroke:#cf222e,color:#fff
    classDef warn    fill:#9a6700,stroke:#9a6700,color:#fff
    classDef sub     fill:#2d333b,stroke:#444c56,color:#cdd9e5
    classDef neutral fill:#373e47,stroke:#444c56,color:#cdd9e5

    A(["Start from\ndf/snapshot/"]):::start
    B["Load CLAUDE.md\n3 levels"]:::neutral
    C["Load df/memory\n+ snapshot/memory"]:::neutral
    D{"Activation\ncomplete?"}:::warn
    E["Invoke skill"]:::sub
    F["df + snapshot\nmemory in context"]:::ok
    G["Snapshot memory\nmissing"]:::fail

    A ==> B ==> C --> D
    D -- yes --> E --> F
    D -- no --> E --> G
```

---

## Scenario A — Launch from `df/`

### What loads

| Source | Files loaded |
|---|---|
| `test_tools/CLAUDE.md` | Level 0 standards |
| `df/CLAUDE.md` | Level 1 instructions, Common Boot Framework |
| `df/memory/MEMORY.md` manifest | Shared common-knowledge files such as Jira guidance, workflow-failure debugging, and DF coding practices |

`df/CLAUDE.md` Knowledge Base Integration states: "Load every linked file listed in
`/workspace/git.test_fw_support/memory/MEMORY.md`. The index is the authoritative manifest."

The manifest (`df/memory/MEMORY.md`) can link both shared source-of-truth documents under
`.github/common-knowledge/` and DF-local files under `df/memory/`. It does not link any
child-agent memory directories.

### Domain context available to the investigation skill

- shared Jira guidance, DF coding practices, and workflow-debug guidance.
- No snapshot-specific `triage.md` or `project_knowledge.md`.
- No cls-specific `triage.md` or `project_knowledge.md`.

### Risk

An investigation into a snapshot or CLS regression failure will proceed without knowledge
of the child-agent's documented failure patterns. The skill will not recognise known issues
such as those indexed in `df/snapshot/memory/triage.md` or `df/cls/memory/triage.md`.

---

## Scenario B — Launch from `df/snapshot/`

### What loads

| Source | Files loaded |
|---|---|
| `test_tools/CLAUDE.md` | Level 0 standards |
| `df/CLAUDE.md` | Level 1 instructions, Common Boot Framework |
| `df/memory/MEMORY.md` manifest | Same shared Jira/common-knowledge files and DF-local files as Scenario A |
| `snapshot/CLAUDE.md` | Level 2 instructions |
| `snapshot/memory/project_knowledge.md` | D3/D4 architecture and reference |
| `snapshot/memory/triage.md` | Historic defects and Jira pointers |

`snapshot/CLAUDE.md` Inheritance Implementation step 5 states: "Loads domain knowledge:
Reads `memory/project_knowledge.md` and `memory/triage.md`."

The ready-state criteria in `snapshot/CLAUDE.md` Usage section require:
"`memory/project_knowledge.md` and `memory/triage.md` are loaded" before the agent
is considered ready.

`snapshot/memory/` has no `MEMORY.md` index file. The snapshot memory files are declared
directly in `snapshot/CLAUDE.md`, not via a manifest.

### Domain context available to the investigation skill

If activation phases 1–4 completed before the skill is invoked:

- All df-level memory from Scenario A.
- Snapshot D3/D4 architecture: `snapshot/memory/project_knowledge.md`.
- Snapshot historic failure patterns and Jira pointers: `snapshot/memory/triage.md`.

---

## The Gap: Domain Memory in the Investigation Skill

### What the skill scaffolds vs what it reads

The skill creates its own persistence at `.logs/<name>/memory/investigation_report.md`.
This is investigation-run storage, not domain knowledge ingestion.

`SKILL.md` Phase 0 mandatory actions are:

1. `investigation.py init`
2. `investigation.py exists`
3. Spawn QA sub-agent
4. `investigation.py qa-set`
5. Announce to user

None of these steps read `memory/triage.md` or `memory/project_knowledge.md` from the
agent's working directory. The skill's tool list (`SKILL.md` Tools section) names:
"Argo MCP, Superset MCP, Atlassian MCP, Read / Grep / Bash, Agent + SendMessage."
There is no instruction to read domain memory files before beginning.

### The dependency on activation order

The skill relies entirely on context the agent accumulated before the skill was invoked.
If the activation sequence (phases 1–4) completed, snapshot memory files are in context
when the skill runs. If the skill is invoked before or without activation completing —
for example, a user types `Skill: investigation` in a fresh session before the agent
finishes phase 1 — the snapshot `triage.md` and `project_knowledge.md` may not be
present in context.

```mermaid
flowchart TD
    classDef start   fill:#1f6feb,stroke:#1f6feb,color:#fff
    classDef ok      fill:#1a7f37,stroke:#1a7f37,color:#fff
    classDef fail    fill:#cf222e,stroke:#cf222e,color:#fff
    classDef warn    fill:#9a6700,stroke:#9a6700,color:#fff
    classDef sub     fill:#2d333b,stroke:#444c56,color:#cdd9e5
    classDef neutral fill:#373e47,stroke:#444c56,color:#cdd9e5

    A(["New session\ndf/snapshot/"]):::start
    B{"Activation\nphases 1-4\ncomplete?"}:::warn
    C["skill has snapshot\ndomain context"]:::ok
    D["skill missing\ndomain context"]:::fail
    E[["Investigation\nphase 0-4"]]:::sub

    A --> B
    B -- yes --> C --> E
    B -- no --> D --> E
```

There is no gate inside the investigation skill that checks whether `memory/triage.md`
exists and has been read. A fast-triggered invocation bypasses the protection that the
activation sequence was designed to provide.

---

## Recommendation

**For launching from `df/snapshot/` (or any Level 2 child agent)**

Confirm activation ready-state before invoking the skill. The ready-state criteria from
`snapshot/CLAUDE.md` are the check:

- Activation phases 1–4 completed (agent has reported phase 3 documentation).
- `memory/project_knowledge.md` confirmed loaded (phase 3 reports this explicitly).
- `memory/triage.md` confirmed loaded (phase 3 reports this explicitly).
- MCP validation queries succeeded.

Only invoke `Skill: investigation` after all four criteria are met.

**Suggested improvement to the skill or child CLAUDE.md**

Consider adding an explicit step to the investigation skill's Phase 0 — or to
`df/snapshot/CLAUDE.md` and `df/cls/CLAUDE.md` as a pre-skill gate — that checks
whether `memory/triage.md` exists in cwd and, if it does, confirms it has been read
before proceeding to scaffold the investigation. This would close the gap for
fast-triggered invocations where activation has not yet completed. This is a
recommendation only; no change has been made here.
