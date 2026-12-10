# brainstorm-to-start-project

A portable Claude Code **skill** that turns any project idea into a tested product through a structured Q&A workflow:

```
BRAINSTORM  →  SPEC  →  PLAN  →  IMPLEMENT
   (Q&A)      (.md)    (.md)    (tested code)
```

Claude acts as your Technical BA, asks one question at a time, captures every decision in markdown with Mermaid diagrams, and gates implementation on your explicit approval at every step.

## What's in here

| File | Purpose |
|---|---|
| `SKILL.md` | The skill itself. This is what Claude follows. |
| `INSTALL.sh` | One-line installer to copy the skill into any Claude Code setup. |
| `README.md` | This file. |

## Install (one of three ways)

### A. Use the installer (easiest)

Available everywhere for your user:

```bash
./INSTALL.sh
```

For one specific project only:

```bash
./INSTALL.sh --project /path/to/your/project
```

### B. Manual copy — user-level (every project)

```bash
mkdir -p ~/.claude/skills/brainstorm-to-start-project
cp SKILL.md README.md ~/.claude/skills/brainstorm-to-start-project/
```

### C. Manual copy — project-level (one project)

```bash
mkdir -p /path/to/project/.claude/skills/brainstorm-to-start-project
cp SKILL.md README.md /path/to/project/.claude/skills/brainstorm-to-start-project/
```

The skill folder is fully self-contained — copy these two files (or just `SKILL.md`) anywhere Claude Code can see a `.claude/skills/` directory.

## Use it

In any new Claude Code session, after install:

> *"Use the `brainstorm-to-start-project` skill."*

Or simply:

> *"Skill: brainstorm-to-start-project"*

Claude will load the skill and ask its first question. From there you stay in the driver's seat — you answer one question at a time, you approve the spec, you approve the plan, then Claude builds and verifies.

## What you get at the end

```
<your-working-dir>/<your-project>/
└── docs/
    └── superpowers/
        └── specs/
            ├── .session-state.yaml              ← live progress (managed by skill)
            ├── transcript.md                    ← every Q&A, saved as you go (verbatim)
            ├── context.md                       ← full substantive content the agent presented
            │                                       (every approach option, every analysis,
            │                                       every table — saved as you go)
            ├── previews/                        ← one file per approved design section
            │   ├── section-1-<kebab>.md         ← written when Section 1 is approved
            │   ├── section-2-<kebab>.md
            │   └── ...                          (sections 3..6 same pattern)
            ├── YYYY-MM-DD-<project>-design.md   ← assembled from context.md + previews/
            └── YYYY-MM-DD-<project>-plan.md     ← how we built it, step by step
```

…plus the actual built and tested product, rooted at `<your-project>/`.

## Live progress, resume, and edits

Every answer you give is saved immediately. **Four artifacts** are kept in sync, not two:

- **`transcript.md`** — verbatim Q/A log, one `**Q<n>** / **A<n>**` pair per turn. Open it any time to see what you've said. You can hand-edit it between sessions; the skill picks up changes and asks you to confirm them.
- **`context.md`** — the *full substantive content* the agent presents on every turn (proposed approaches with all options and tradeoffs, big mapping tables, analyses, every payload it shows you). Without this, a session that gets compacted or crashed loses the actual content — `transcript.md` only has the short Q/A digest.
- **`previews/section-<N>-<kebab>.md`** — written when you approve a design section, BEFORE the agent moves to the next section. Each file holds the full final approved content of one section (prose, tables, Mermaid diagrams). Open the file any time to review the whole section in one place. If a later edit invalidates a section, the preview is renamed `*.stale-<timestamp>.md` rather than deleted, and a fresh preview is written on re-approval.
- **`.session-state.yaml`** — rewritten atomically after every answer. The skill reads this on next launch to know where you left off.
- **A progress line** appears after every answer: `Topic 3 of 8 in progress · 7 questions answered · phase: brainstorming`.

**Save order is fixed: transcript → context → preview (when approving a section) → YAML.** The YAML's `last_activity` timestamp is the commit marker for the cycle, so if a save crashes mid-cycle the next resume detects the unrecorded content and asks you to confirm it.

The Step 3 spec is **assembled from `context.md` + `previews/`**, not from the live conversation — so the spec captures everything you approved, even if the conversation was compacted in between.

**Resume after a break.** Re-invoke the skill in the same working directory and answer Q1.1–Q1.3 with the same path/slug. The skill auto-detects the in-progress session and asks: `resume` / `review` / `restart`.

- `resume` — continue from the next pending question.
- `review` — print the full transcript first, then re-prompt.
- `restart` — back up the session (auto) and start fresh.

**Change your mind on an earlier answer.** Either:

- Type `edit Q3` (or `change my answer about inputs`) in the conversation. The skill shows the current answer, takes a new one, and appends an edit entry under the original (history is preserved).
- Or hand-edit `transcript.md` and save. On the next turn the skill detects the change and asks you to confirm before updating state.

## How it behaves

- **Self-contained.** Works in any Claude Code environment with no external dependencies.
- **Skill-aware bonus.** If the skills listed below are installed, this skill invokes them as force-multipliers at the matching phase. If they're not, the skill follows its own inline rules — same outcome, no install required.
- **Plain English + Mermaid.** Every artifact is written so a non-technical reader can follow it.
- **Hard gates.** No code is written until you've approved both the spec and the plan in writing.
- **Verifiable build.** Test-first per task; the finished product is run end-to-end before handover.

### Backend skills used per phase

| Phase                       | Skill                                       | What it does                                                                                |
| --------------------------- | ------------------------------------------- | ------------------------------------------------------------------------------------------- |
| Step 2 — Brainstorm Q&A     | `superpowers:brainstorming`                 | Question-at-a-time exploration; proposes 2–3 approaches; drives per-section design approval |
| Step 4 — Plan writing       | `superpowers:writing-plans`                 | Builds the structured implementation plan with task breakdown and TDD-friendly steps        |
| Step 5 — Building           | `superpowers:executing-plans`               | Drives the per-task execution loop                                                          |
| Step 5 — Per task           | `superpowers:test-driven-development`       | Red-green-refactor cycle for each task                                                      |
| Step 5 — Before completion  | `superpowers:verification-before-completion`| Runs the final end-to-end verification gate before declaring done                           |

Each row is optional — when the listed skill is not installed, the matching inline rules inside `SKILL.md` take over.

## Tips

- **Answer one question at a time.** The protocol is built around it.
- **Push back freely.** If Claude proposes something you don't like, say so.
- **The spec is the contract.** Once approved, the plan and the build follow it. To change direction mid-build, edit the spec and restart from there.
- **If anything reads like jargon, ask Claude to rewrite it for a non-technical reader.**

## Updating the skill

`SKILL.md` is the source of truth. Edit it, then re-run `./INSTALL.sh` (or copy the file again) into any installed location. The next session picks up the new version automatically.
