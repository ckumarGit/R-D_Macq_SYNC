# Failure Modes — brainstorm-to-start-project

## FM1 — Preview UX: user expected a file, got chat markdown (RESOLVED 2026-06-28 — see D10)

**Observed (original, multiple sessions):** During the design walkthrough, the section content was presented as markdown in the chat conversation. The user expected to see it rendered as a `.md` file first, then approve. In a CLI, "preview" must mean a real file the user can `cat`, open in an editor, or pipe through `bat`/`less` — the in-conversation markdown does not satisfy that.

**Original take:** Treated as a UX expectation mismatch, not a rule violation. The original design wrote files only on approval to honor FM5 (don't write drafts that could be mistaken for approved).

**Why that take was wrong:** A CLI user has no rendering surface inside the conversation. The original design's "the chat renders markdown" assumption only held for IDE/web UIs. For the most common Claude Code deployment (terminal), the file-on-disk IS the previewable artifact.

**Resolution (D10, 2026-06-28):** Two-file lifecycle. Every section walkthrough writes `previews/section-<N>-<kebab>.draft.md` BEFORE the approval prompt and includes its absolute path in the prompt. On approval, the draft is renamed to `previews/section-<N>-<kebab>.md` and the header `Status` flips from `draft (awaiting approval)` to `approved`. On revision, the same draft is overwritten. `verify-section-approval` now fails if a `.draft.md` for the same section remains after promotion — the rename must complete.

This honors FM5 (no draft ever gets recorded in `section_previews` or treated as approved) while solving the CLI-preview problem.

**Severity:** Was Low. Now resolved.

---

## FM2 — Heredoc YAML write: literal placeholders on disk

**Observed (historical, from STATUS.md iteration rounds):** When using a single-quoted heredoc (`<<'YAML'`), shell variable interpolation is disabled, causing literal `<slug>` or `${PHASE}` strings to be written to `.session-state.yaml` instead of real values.

**Fix:** Use unquoted heredoc (`<<YAML`) with all variables assigned in the same Bash invocation before the `cat` runs. Or use the `Write` tool / `session_state_io.py write-state` instead.

**Severity:** High — corrupt state file causes the session to fail on next resume.

---

## FM3 — Heredoc with backticks: shell expansion breaks context.md writes

**Observed (historical):** Mermaid blocks and code fences contain backtick characters. Using Bash heredocs to append them to `context.md` causes shell expansion of content inside backticks, corrupting the payload.

**Fix:** Use the `Write` tool for context.md appends (SKILL.md recommends this explicitly). `session_state_io.py` is also safe here because Python's file write does not interpret backticks.

**Severity:** High — corrupts the full-content ledger that the spec assembly reads from.

---

## FM4 — Answering a tangential question without repeating the slug gate

**Observed (historical):** When the user's reply to the slug confirmation prompt is a project detail ("actually it does OAuth too"), the agent drifts into discussing it without repeating the gate. The session proceeds with an unconfirmed slug.

**Fix:** The anti-patterns table in SKILL.md addresses this: "briefly acknowledge what they said in one short clause, then repeat the gate." The gate must be repeated until one of the five explicit tokens is received.

**Severity:** Medium — incorrect slug propagates to all filenames and the directory tree for the whole session.

---

## FM5 — Preview file written before section approval (timing inversion)

**Observed (historical):** An agent writes `previews/section-1-architecture.md` while presenting the draft for approval, before the user has said "approved". The next resume reads this file as an approved section and skips re-presenting it.

**Fix:** The write is gated on approval explicitly: "When the user approves a section (and only then — drafts, revisions, and rejected proposals do not trigger a preview write)."

**Severity:** High — skips user approval, potentially finalizing a section the user never agreed to.

---

## FM7 — Duplicate section content in a single walkthrough turn

**Observed (2026-06-28, live session at `/workspace/cgmalpha.test_tools-CGMDATAT-171_branstomtest/docs/ck-brain-test`):** During the design walkthrough, the agent printed "Section 1: Architecture" with the state-list and the start of the Mermaid block, then printed the same heading and content again in the same message before finishing the diagram.

**Root cause:** Agent slip — SKILL.md does not instruct double-rendering. The agent retried mid-render or re-printed the section after a prompt continuation. No state corruption; the duplicate is purely a UX issue.

**Severity:** Low (UX glitch, recoverable by re-rolling the turn) — but it was the first observable slip in section walkthroughs and motivated D9.

**Mitigation:** Added the section-walkthrough pre-send checklist (SKILL.md, before "Per-section preview file"). The first line of that checklist is "Exactly ONE section presented in this message." Walking the checklist before sending catches this slip type.

**Detection:** No deterministic script catches this — it's a content-level slip inside a single message, not a state-level one. The checklist is Tier 1 (LM-policed). If this slip recurs after the checklist lands, escalate to Tier 2 (a regex check on the outgoing message for duplicate `## Section` headings).

---

## FM6 — v2.2 Step 5 background delegation: not yet verified

**Observed:** STATUS.md (2026-06-28 entry) explicitly notes: "NOT yet side-agent verified. Run a fresh verification pass before relying on these for a critical project."

**Details:** The unverified areas are: model-picker timing (must fire before every spawn including resume), journal flush cadence (every green test run, not just task end), allowed-roots enforcement, the verify-first resume protocol, and the "no git commit by agent" rule.

**Severity:** Medium — the feature works conceptually but has not been exercised end-to-end against a real build.
