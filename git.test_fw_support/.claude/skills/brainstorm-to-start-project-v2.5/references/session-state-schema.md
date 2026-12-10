# `.session-state.yaml` schema reference

The session state file is rewritten atomically after every user answer. The
schema below documents the fields the skill reads on resume. Pass these as
JSON to `scripts/session_state_io.py write-state` — it serializes to YAML
with the field shape this skill expects.

## Required fields

| Field | Type | Purpose |
|---|---|---|
| `project_slug` | string | URL-safe slug used as the project folder name and in spec filenames |
| `working_directory` | string | Absolute path of the parent directory (answer to Q1.1) |
| `phase` | string | One of: `setup`, `brainstorming`, `spec_review`, `plan_review`, `design_walkthrough`, `building` |
| `last_activity` | string (ISO-8601 with timezone offset) | Commit marker for the persistence cycle |

## Brainstorm-phase fields

| Field | Type | Purpose |
|---|---|---|
| `topic` | int (1..8) | Current Brainstorm topic number |
| `questions_answered` | int | Total Q's answered so far across all topics |
| `current_question` | string or null | The pending question if mid-turn; null between turns |

## Design-walkthrough fields

| Field | Type | Purpose |
|---|---|---|
| `design_walkthrough.current_section` | int (1..6) | Section being walked through |
| `design_walkthrough.section_previews` | map<int, string> | section number → preview filename |
| `design_walkthrough.stale_previews` | list<string> | files renamed `*.stale-<ts>.md` after a cascading edit |

## Build-phase fields (v2.2)

| Field | Type | Purpose |
|---|---|---|
| `building.model` | string | Model picked at Step 5.0.1 (`opus`/`sonnet`/`haiku`/`fable`/`default`) |
| `building.current_task` | int | Index of the task currently in progress |
| `building.tasks_done` | list<int> | Indices completed (pytest-verified, not journal-trusted) |

## Lifecycle gates

The phase transitions are gated. The skill enforces these on resume — it
re-issues the matching gate prompt rather than jumping ahead:

```
setup → brainstorming → spec_review → plan_review → design_walkthrough → building
```

Each `_review` phase is a *hard gate*: no code is written, no plan is finalized
until the user confirms explicitly. See SKILL.md Step 3 and Step 4 for the
gate prompts.

## Post-condition checks (called by the skill at the end of each cycle)

| Subcommand | Args | When the LM runs it | What it verifies |
|---|---|---|---|
| `verify-cycle` | `<state> <transcript> <context> <expected-qa-number>` | After every Live persistence cycle, before sending the next message | Q<n>/A<n> appear in transcript; `### Q<n>` block in context; `total_questions_asked >= n` in state; state's `last_activity` newer than transcript and context mtimes |
| `verify-section-approval` | `<state> <previews-dir> <section-number>` | After a section-approval cycle, before the "next section" message | Section number is in `approved_sections`; entry in `section_previews`; preview file exists, non-empty, has `# Section <N>` heading; **no orphan `.draft.md` for the same section remains** (rename completed) |

Both print `OK` to stdout on success and `FAIL: <reason>` with exit code 1 on the first failure detected. The LM treats anything other than `OK` as a stop condition: repair the missing artifact, re-run, then send.

## On-disk layout owned by this state file

```
<working_directory>/<project_slug>/
└── docs/superpowers/specs/
    ├── .session-state.yaml         ← this file
    ├── transcript.md               ← Q/A log
    ├── context.md                  ← agent's substantive payloads per turn
    ├── previews/
    │   ├── section-1-<kebab>.md
    │   └── section-N-<kebab>.md
    ├── YYYY-MM-DD-<slug>-design.md
    └── YYYY-MM-DD-<slug>-plan.md
```

Plus, when the v2.2 build delegation runs:

```
<working_directory>/<project_slug>/docs/superpowers/specs/development/
├── .implementation-status.md
├── decisions.md
├── bugs.md
└── knowledge.md
```
