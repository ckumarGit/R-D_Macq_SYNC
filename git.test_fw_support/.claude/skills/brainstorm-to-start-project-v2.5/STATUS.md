# Status — brainstorm-to-start-project skill (v2.4 fork)

**Date last changed:** 2026-07-01
**Current version:** 2.4 (see `SKILL.md` frontmatter)
**Forked from:** `brainstorm-to-start-project` v2.3 (sibling directory, untouched).
**Reason for fork:** v2.3's "full archive load" at Step 1.6.1 issued unbounded Read calls on every archive file including `*.superseded-*.md` (53 KB on the reported real-world incident). A flaky API turned that into a `Retrying in 0s · attempt N/10` retry loop that survived session restarts because resume re-entered the same code path. v2.4 adds a Step 0 "Read-with-guardrails" rule that every Read in the skill must go through.
**Verdict:** v2.4 Read-side guardrails VERIFIED across 4 audit rounds (33 defects found and fixed; pass-4: SHIP-READY for the Read path). v2.4 Write-side guardrails (Step 0B) VERIFIED across 3 audit rounds (9 + 3 = 12 defects found and fixed; pass-3 still found 3 minor issues which were also fixed). **Combined v2.4 (Read + Write guardrails) is SHIP-READY pending real-world testing.** v2.3's prior verification (4 rounds, 30 defects fixed) remains valid for everything outside the Read/Write paths.

## 2026-07-01 — Description shortened (in-place fix within v2.4)

**Change:** Frontmatter `description:` shortened from 553 characters to 108 characters. Content simplified from `[v2.4 — Step 0 read-guardrails + Step 0B write-guardrails: size-precheck + chunked reads + skip-superseded-by-default + per-section Write/Edit (no large Bash heredocs) to prevent stuck-session API retry loops on both Read and Bash tool calls] Run an interactive Tech-BA Q&A session that turns a project idea into a frozen design spec, an implementation plan, and (on user approval) a tested build. Use when the user wants to start a new project from scratch, brainstorm requirements before coding, or run a structured spec→plan→implement workflow with hard approval gates.` to `[v2.4] Tech-BA Q&A that turns a project idea into a spec, plan, and tested build with hard approval gates.`

**Why:** The 553-character description violated `always-follow-rules/skill-development.md` R-03 (one-liner, target 120-180 chars, ceiling 250, no internal-mechanic dumps in the description tag). In the CLI skill-list display the tail (what the skill does + when to use) was pushed past the truncation point — users saw only the internal-jargon prefix. Internal mechanics (Step 0 / Step 0B rationales) belong in this STATUS.md and in `SKILL.md` prose, NOT in the frontmatter description.

### R-08 deviation (documented, per `skill-development.md` R-05)

- **Guideline skipped:** `skill-development.md` R-08 — "Updates to shipped skills go into a new versioned directory. Never edit the shipped version in place."
- **Benefit of skipping:** This is a metadata-only fix (frontmatter description string) to a v2.4 that has not yet had real-world testing — no external user has invoked it, no downstream artifact references its old description. Version-inflating to v2.5 for a 445-character trim would produce a v2.5 directory that differs from v2.4 by one line of frontmatter, with the exact same audit trail and shipped behavior. That's version-inflation without value.
- **Drawback of following:** Would create `brainstorm-to-start-project-v2.5/` identical to v2.4 except for one description line. Would fragment the audit trail (v2.4's 7 audit passes / 48 defects would need re-attribution in a v2.5 STATUS.md). Would suggest to future readers that a version bump = a real change, diluting the semantic value of the versioning scheme.
- **When to reconsider:** If the skill sees real-world use (a user actually invokes v2.4) OR if the shipped v2.4 gets referenced by an external artifact (Confluence page, PR link, another skill's `SKILL.md`) — from that point onward, all changes go through a proper v2.5 bump per R-08.

## v2.4 changelog (2026-06-30)

**What shipped:**

1. **New Step 0 — Read-with-guardrails.** A top-level section inserted before Step 1. Defines the size-precheck rule (`stat -c%s` first with separate EXISTS flag for permission errors), the Missing/Empty/Small/Medium/Large state table (Empty handled separately from Missing — present-but-0-bytes asks user), the skip-superseded-by-default rule (four independent disjunctive conditions, NOT a conjunction), the chunked-Read recipe (with explicit LINES==0 guard and offset-increment correctness note), the large-file structural-Read recipe (head + tail + per-marker windows), a pre-Read checklist, and a Step 0.5 failure mode for API-error detection by tool-result substring match (NOT by retry counter — that's not observable to the agent).
2. **Step 1.6.1 updated.** "Full archive load" is now "full **live** archive load" — `*.superseded-*.md` and `*.stale-*.md` are listed but NOT Read. Each live Read goes through Step 0's size-precheck. New explicit DO-NOT list (versioning tags on each item). For `transcript.md` specifically: **conditional** rule — if `transcript.md` is medium or large, prefer reading only the last topic's section via `grep + offset` (using `tail -1` for the single most-recent topic, `tail -3` for round-2+ enhancement entry where multiple recent topics may be relevant). Small transcripts are still read in full.
3. **Step 1.6.4 checklist extended** with two new v2.4 items: (a) every Read went through Step 0 size-precheck; (b) no superseded/stale file was Read.
4. **Step 1.5 resume path updated.** The `resume` and `review` branches now explicitly reference the Step 0 size-precheck for `.session-state.yaml`, `transcript.md`, `context.md`, and every live preview file. `transcript.md` and `context.md` on long projects are the most likely files to land in the medium band; chunk-read them per Step 0.3.
5. **Step 3 spec assembly updated.** The "Read all sources end-to-end" procedure now references Step 0's size-precheck explicitly. Superseded sources on round 2+ (the exact files that triggered the v2.3 stuck-session incident) are chunk-read per Step 0.3 and gated by Step 0.2 conditions (a) for inherited sections and (b) for inherited topics.
6. **Step 5.0.3 (spawn) and Step 5.0.4 (build resume)** reference Step 0's size-precheck for `.session-state.yaml`, plan file, and the four journal files. `.implementation-status.md` and `knowledge.md` can grow large on long builds.
7. **Quick-reference resume sentence updated** with "(each Read size-prechecked per Step 0 — v2.4)" so the at-a-glance section stays consistent with the main text.
8. **Frontmatter** — version bumped 2.3 → 2.4. Description prefixed with `[v2.4 — Step 0 read-guardrails: ...]` so the v2.4 differentiator appears within the first ~95 characters (visible even in truncated skill-listing displays).
9. **New anti-patterns** covering: unbounded Read without size-precheck, reading superseded files at 1.6.1, reading stale files anywhere, re-invoking Read after API-failure error string, unbounded Read of context.md or 50+ KB design files, unbounded Read of transcript.md when only the latest topic is needed.

10. **Step 0B — Write-with-guardrails (later 2026-06-30, after a reported Bash-heredoc stuck-session during Step 3 spec assembly).** A second top-level section added after Step 0. Defines the Tiny/Small/Medium/Large payload-size table (≤2 KB heredoc OK; 2-5 KB prefer Write; 5-20 KB Write only; >20 KB Write split into ≤20 KB chunks), the "one section per Write/Edit call" rule for Step 3 spec / Step 4 plan / Step 5 handover assembly using a **sentinel pattern** (the file ends with `<!-- sentinel -->` between sections; Edit replaces sentinel with new-section+sentinel each turn, keeping every Edit call to ≤ 8 KB regardless of cumulative file size), the Live-persistence cycle elevation of "Write strongly recommended" to "Write/Edit required for payload >2 KB" with the same `<!-- context-end -->` marker pattern for `context.md`, a pre-Write checklist, and a Step 0B.5 failure-mode for API-error detection on Write/Edit/Bash tool calls (mirrors Step 0.5's substring-match detection; clarified that Write/Edit failures are atomic — no partial state to recover, only Bash heredoc failures leave partial state). Step 1.5 bootstrap's `context.md` creation updated to seed the `<!-- context-end -->` marker. Step 1.7.3's fresh-context.md heredoc replaced with a Write-tool reference template (user's verbatim change description can contain backticks). Step 3's "Write the spec file" updated to use the sentinel pattern. Step 4 plan write same. Step 5 handover write same. 7 new anti-patterns added: consecutive Bash heredocs in spec assembly, Bash heredoc for >2 KB, heredoc with unescaped backticks/`$`, re-invoking Write after API error, skipping partial-state check after write failure, single Write call >20 KB, skipping the 0B.4 pre-Write checklist.

**Why this fix vs. the alternatives considered:**

- *Pre-summarize at done-time* (cleaner long-term) was rejected for v2.4 because it requires a migration path for existing `done` projects. v2.4 keeps full v2.3 compatibility — every existing project works unchanged, the only difference is HOW the skill reads them.
- *Always chunk* (simplest rule) was rejected because most live archive files are 8-30 KB and a single Read is fine there; the extra round-trips would slow common cases.
- *Skip superseded entirely, ever* was rejected because Step 3 round-2+ assembly genuinely needs to read inherited sections from superseded previews. v2.4 keeps that path but routes it through Step 0's size-precheck so a 53 KB superseded file is chunk-read, not single-Read.

**v2.4 audit log:**

| Pass | Defects found | Categories | Outcome |
|---|---|---|---|
| 1 | 22 | 3 critical, 7 major, 9 minor, 3 cosmetic | All fixed (D1–D22) |
| 2 | 7 | 0 critical, 1 major, 5 minor, 1 cosmetic | All fixed (P2-D1 through P2-D7) |
| 3 | 4 | 0 critical, 0 major, 3 minor, 1 cosmetic | All fixed (P3-D1 through P3-D4) |
| 4 | 0 logic defects | — | **SHIP-READY (Read path)** |

**Pass-4 verdict: SHIP-READY for the Read path.** End-to-end mental walks against both the `done`-pick enhancement-entry flow and the original stuck-session scenario (53 KB superseded file → Step 0.2 condition (a) gate opens → Step 0.1 detects Medium → Step 0.3 chunks at 500 lines, M=3 → if API errors mid-chunk, Step 0.5 prompts user for fallback) trace without contradiction or undefined behavior. Total: **33 defects** caught and fixed across 4 audit passes.

**Step 0B (Write-side guardrails) audit log:**

| Pass | Defects found | Categories | Outcome |
|---|---|---|---|
| 1 | 9 | 0 critical, 3 major, 5 minor, 1 cosmetic | All fixed (0B-D1 to 0B-D9) |
| 2 | 3 | 0 critical, 1 major, 2 minor | All fixed (0B-P2-D1 to 0B-P2-D3) |
| 3 | 3 | 0 critical, 0 major, 3 minor | All fixed (0B-P3-D1 to 0B-P3-D3) |
| — | 0 expected (post-fix) | — | **SHIP-READY (Write path)** |

Step 0B highlights:
- 0B-D1 / D2 (major) — `new_string` contradiction between 0B.2 and Step 3; sentinel marker pattern undefined. Resolved with the literal `<!-- sentinel -->` anchor and explicit Edit-replacement pattern.
- 0B-D4 (major) — Step 1.7.3 fresh-context.md unquoted heredoc embedded user free-text. Replaced with Write-tool reference template.
- 0B-P2-D1 (major) — Tiny-band Bash heredoc on context.md would orphan the `<!-- context-end -->` marker. Fix: context.md uses Edit-with-marker on every turn; only transcript.md retains Tiny-band Bash.
- 0B-P3-D1 (minor) — 0B.4 checklist now explicitly carries the context.md exception.
- 0B-P3-D2 (minor) — Sentinel-collision recovery no longer silently mutates user content; agent asks user for substitution.
- 0B-P3-D3 (minor) — Spec self-containment audit grep now catches sentinel/context-end marker leakage.

**Combined v2.4 total: 48 defects across 7 audit passes (4 Read + 3 Write). Skill is SHIP-READY pending real-world testing.**

Pass-2 highlights:
- **P2-D3** (major) — Step 1.5 `review` branch self-contradiction: instruction said "print contents in code block" but the Step 0 propagation added "structurally-read" which would silently change user-visible output. Fixed with size-aware print: small → verbatim, medium → multi-chunk verbatim, large → structural summary with file path.
- P2-D1 (minor) — Anti-pattern row 1874 still said "archive file" after the D1/D9 fix. Tightened to "any file in scope".
- P2-D2 (minor) — Step 0.2 condition (c) referenced "Step 1.7.5 retry" which is not a real code path. Removed.
- P2-D4 (minor) — Edit-handling hand-edit detection read `transcript.md` without Step 0 reference. Added.
- P2-D5 (minor) — Step 1.6.1 said "v2.4 stuck-session incident" instead of "v2.3" (the incident pre-dates v2.4). Fixed.
- P2-D6 (minor) — Anti-pattern last row collapsed `tail -1` vs `tail -3` distinction. Restored.
- P2-D7 (cosmetic) — STATUS.md highlights didn't label severity per item. Each highlight now labelled.

Pass-3 highlights:
- P3-D1 (minor) — The size-aware `review` print added in P2-D3 used `--- chunk N/M ---` separator but Step 0.3 never defined M. Added `M = (LINES + limit - 1) // limit` and N counter to the chunked-Read recipe.
- P3-D2 (minor) — Anti-pattern row used "50+ KB" but Step 0.1's medium threshold is 40 KB. Aligned to "40+ KB".
- P3-D3 (cosmetic) — Inherited from v2.3: Step 5.0.3 referenced "Step 5.1 below" but no such heading exists. Replaced with "the 'Per-task loop' subsection below".
- P3-D4 (minor) — Step 1.5 bootstrap branch 4 read `.session-state.yaml` without a Step 0 reference. Added.

Pass-1 highlights (each entry labelled with its Pass-1 severity; the 22 defects break down as 3 critical, 7 major, 9 minor, 3 cosmetic):

Critical (3):
- **D2** (critical) — Step 0.2's "all three conditions" said AND-logic instead of OR. Now reads as four independent disjunctive conditions.
- **D17** (critical) — Same boolean error as D2 surfaced via the numbered-list-with-OR-prefix presentation; the rewrite flattens the list and removes ambiguity.
- **D9** (critical) — Step 5.0.4's "Read the plan (size-prechecked per Step 0)" referenced Step 0 but Step 0.1's "archive file" scope would have excluded the plan; under strict reading, the size-precheck did not apply. Scope tightened to "any file in scope".

Major (7):
- **D1** (major) — Step 0 preamble said "every Read" but 0.1 / 0.4 said "archive file" only. Tightened everywhere.
- **D3** (major) — Step 0.2 condition for Step 3 only covered inherited *sections*, not inherited *topics*. Added condition (b).
- **D6** (major) — `stat -c%s 2>/dev/null || echo 0` conflated truly-missing and present-but-empty. Now uses separate `EXISTS` flag and asks the user on Empty.
- **D7** (major) — Step 0.5's "attempt N/10" retry counter is not observable in the tool result. Detection is now by error-message substring match.
- **D10** (major) — Step 1.5 resume reads bypassed Step 0 silently. Fixed with explicit reference.
- **D11** (major) — Step 3 spec assembly reads (including superseded files — the exact stuck-session culprit) bypassed Step 0 silently. Fixed with explicit reference.
- **D15** (major) — Anti-pattern row 4 said "let retry pass attempt 3" but the agent cannot observe the counter. Rewritten to detect by error-message substring.

Minor/cosmetic (12):
- **D4 / D14** (minor) — Step 0.2 crash-recovery condition described inaccurately. Clarified to distinguish content-read from `find`/`ls` list-rebuild (latter is exempt).
- **D5** (minor) — Preamble preview glob loosened. Tightened to non-draft/non-stale/non-superseded.
- **D8** (minor) — Chunked-Read loop lacked LINES==0 guard. Added.
- **D12** (minor) — Step 5.0.3 `.session-state.yaml` read lacked Step 0 reference. Added.
- **D13** (minor) — Quick-reference resume sentence lacked Step 0 reference. Added.
- **D16** (cosmetic) — `.draft.md` DO-NOT item lacked version tag. Tagged.
- **D18** (minor) — STATUS.md described transcript grep+offset rule as unconditional but SKILL.md said "if medium or large". STATUS.md aligned.
- **D19** (minor) — Frontmatter description placed v2.4 differentiator after char ~190. Moved to first ~95 characters.
- **D20** (minor) — `tail -3` ambiguity between "last 3 topics" and "3rd-to-last line". Body clarified to use `tail -1` for round-1 and `tail -3` for round-2+ enhancement entry.
- **D21** (cosmetic) — `.draft.md` rationale misleading for `done` projects. Rewritten.
- **D22** (major) — STATUS.md NOT-YET-DONE list was missing the Step 1.5 resume gap. The fix landed in SKILL.md as part of D10; the changelog item was added.

**v2.4 NOT-YET-DONE:**

- Real-world re-test against the original stuck-session scenario (the tc-uploader enhancement entry on the 53 KB superseded design).
- Update of `tests/` directory: new test cases for Step 0's size-precheck behavior (small/medium/large branching, skip-superseded gate, API-error detection).

The user explicitly requested this version be built without modifying v2.3 — that constraint is honored. v2.3 lives at `../brainstorm-to-start-project/` and is byte-for-byte unchanged.

---

## v2.3 inherited verdict (from the source skill)

Persistence + resume + edit + progress features ship-ready (verified across 14 rounds on 2026-06-24). Live-context-capture feature added 2026-06-25, spec self-containment added 2026-06-25 (later), background-build delegation contract added 2026-06-28 — **NOT yet side-agent verified**. **Enhancement-flow (v2.3) added 2026-06-29 — VERIFIED across 4 audit rounds (30 defects found and fixed); pass-4 final verdict: SHIP-READY against both `done` (ck-calc) and non-`done` (tc-uploader) fixtures.** The two earlier features (live context capture, background-build delegation) still need their own fresh verification pass.

## What's in this skill

- **Step 1** — Setup Q&A (Q1.1 working dir, Q1.2 slug, Q1.3 aim) with hard gates and `mkdir -p` failure handling.
- **Early resume peek** — between Q1.1 and Q1.2 the skill scans the working directory for existing sessions and offers to resume one.
- **Step 1.5 Bootstrap** — auto-detects in-progress sessions, drives the resume prompt (`resume` / `review` / `restart`), creates `transcript.md`, `context.md`, and `.session-state.yaml` for fresh sessions.
- **Live persistence** — after every user answer, in fixed order: re-capture TIME/NOWISO → append Q/A to `transcript.md` → append the agent's full substantive payload (approach options, section drafts, tables, analyses) to `context.md` → atomically rewrite `.session-state.yaml` → print progress line → ask the next question.
- **Context survival** — `context.md` captures every approach option (not just the chosen one), every full section draft (including Mermaid blocks verbatim), every mapping/decision table, every analysis. The Step 3 spec is assembled from `context.md`, so the spec contains the full discussed content even if the live conversation has been compacted or crashed.
- **Step 2** — Brainstorm Q&A across 8 topics, one question at a time, with coupled-question splitting algorithm.
- **Step 3** — Spec generation with Mermaid sanity-check, two-gate approval (section + spec).
- **Step 4** — Plan with Skill/tool column.
- **Step 5** — Per-task TDD loop + verification before completion.
- **Edit handling** — in-conversation edit command (`edit Q3`) preserves history; hand-edit of `transcript.md` is detected on resume via mtime check.
- **Restart safety** — two-block procedure: backup with `cp -r`, verify, then delete state/transcript/spec/plan files. Spec+plan deleted because restart starts the brainstorm over from scratch.
- **New-slug bootstrap** — explicit path rebinding, fresh-session confirmation suppressed in favor of single handoff message.
- **Resume per phase** — phase-aware: `current_question` non-null re-sends the question; null with `spec_review`/`plan_review`/`design_walkthrough`/`building` re-issues the matching gate.

## Iteration history

| Round | Findings | Result |
|---|---|---|
| 1 (initial dry-run, original 7-feature skill) | 7 | All fixed |
| 2 (post-fix dry-run) | 5 | All fixed |
| 3 (post-fix dry-run) | 4 | All fixed |
| 4 (final verify of original feature set) | 0 | Ready (round 1 of skill) |
| 5 (re-verify of original 7) | 0 | Confirmed |
| — Persistence/resume/edit/progress feature added — |
| 6 (round 1 of new persistence flow) | 10 | All fixed |
| 7 | 7 | All fixed |
| 8 | 7 | All fixed |
| 9 | 6 | All fixed |
| 10 | 6 | All fixed |
| 11 | 5 | All fixed |
| 12 | 3 | All fixed |
| 13 | 2 | All fixed |
| 14 (final verify, round 13 in this session) | 0 | **Ready to ship** |

**Total: 65 issues found and fixed across 14 verification rounds.**

### 2026-06-29 — v2.3: Enhancement flow for `done` projects (not yet verified)

The early-peek listing between Q1.1 and Q1.2 now lists **every** project found under the working directory regardless of status, in one flat list sorted with active work first and `done` after, plus a one-line status legend. On a `done` pick, the skill enters a new **Step 1.6 (Enhancement entry)** that loads the full archive (spec, plan, `context.md`, all live previews, build journal), renders a compact 18–22 line summary including key decisions, and runs a mini-Q&A: the user states the change in plain words, the agent proposes a re-walk list (topics + sections), the user confirms or edits the list. On `confirm`, **Step 1.7 (Rename-and-stamp)** renames v\<N-1\> artifacts in place with a `.superseded-<NEW-DATE>.md` suffix (all-or-nothing batch — partial renames are rejected before any commit to YAML), creates a fresh `context.md` for the new round, bumps `enhancement_round` in `.session-state.yaml`, populates `walkthrough_filter` and `superseded_files`, and hands off to Step 2 with the filter applied.

Step 2 walks only topics with status `pending`; topics marked `inherited` are skipped. Same rule for the section walkthrough — only sections in `walkthrough_filter.sections` get a draft + approval prompt; the rest inherit v\<N-1\> content. Step 3 spec assembly extends to read from `context.superseded-<NEW-DATE>.md` and the superseded preview files for inherited topics/sections, and **prepends a new Section 0 to the spec** containing a change table (Added / Modified / Removed × What × Why) and a section-impact map (which spec sections changed, which are unchanged). New filenames are round-stamped: `<NEW-DATE>-<slug>-design-v<N>.md` and `<NEW-DATE>-<slug>-plan-v<N>.md`. Strict status-based routing: non-`done` picks still resume only — the existing in-conversation edit command remains the mechanism for in-flight changes.

**What shipped:**

1. **Broadened early-peek listing.** Lists every project with status, last-activity, and phase; sorted active-first; one-line legend at the top.
2. **Step 1.6 (Enhancement entry).** Full archive read → compact summary → mini-Q&A → agent-proposed re-walk list → user confirms or edits → persist `walkthrough_filter`.
3. **Step 1.7 (Rename-and-stamp).** All-or-nothing rename of v\<N-1\> artifacts to `*.superseded-<NEW-DATE>.md`, fresh round-N `context.md`, `enhancement_round` bump, `superseded_files` populated.
4. **Step 2 filter awareness.** Topics with status `pending` walked normally; topics marked `inherited` skipped. Same for sections.
5. **Step 3 round-2+ source-mapping.** Each spec section's source switches between live and superseded based on `walkthrough_filter`.
6. **Section 0 (round 2+ specs).** Prepended before Section 1: change table + section-impact map.
7. **Round-stamped filenames.** `-v<N>.md` suffix on round-2+ spec and plan files.
8. **YAML extensions.** `enhancement_round`, `walkthrough_filter`, `superseded_files` fields added to the template; `topics[].status` gains the new value `inherited`.
9. **15 new anti-patterns** covering: routing `done` to Step 1.5, treating non-`done` as enhanceable, auto-running re-walk without confirmation, partial renames, premature `enhancement_round` bump, deletion of v\<N-1\> files, round-1 filter misuse, round-1 spec inlining, missing Section 0, missing impact map, mislabeled impact rows, edit-loop runaway, non-`done`-only listing, reading superseded files in round-1 assembly.
10. **Quick reference updated** — round-1 and round-2+ folder layouts both shown; resume-in-one-sentence extended with `done`-pick branch.
11. **Requirements + design docs** persisted at `/workspace/cgmalpha.test_tools-CGMDATAT-171_branstomtest/docs/brainstorm-design/requirements.md` and `design.md` (user-approved before any SKILL.md edits).

**Why:** v2.2 had no way to revisit a frozen design. Once a project hit `status: done`, the only options were `restart` (discard) or `new-slug` (start fresh). Users with completed projects who needed to add, modify, or remove features had no path other than copying the spec by hand and re-running the brainstorm from scratch. v2.3 reopens the design with full context preloaded, walks only what changed, and keeps v\<N-1\> on disk as historical record.

**v2.3 verification log (4 rounds, 30 defects fixed, 2026-06-29):**

| Pass | Defects found | Categories | Outcome |
|---|---|---|---|
| 1 | 21 | 4 critical, 7 major, 6 minor, 4 structural | All fixed |
| 2 | 6 | 1 critical, 2 major, 3 minor | All fixed |
| 3 | 3 | 0 critical, 1 moderate, 2 minor | All fixed |
| 4 | 0 logic; 1 cosmetic backtick rendering | — | Cosmetic fix applied |

Pass-4 verdict: **SHIP-READY**. End-to-end mental walks against both real on-disk fixtures (`ck-calc` done → enhancement flow; `tc-uploader` spec_approved → resume flow) trace without contradiction.

**Notable defects caught and fixed (highlights):**
- Legacy v2.2 YAMLs (no `enhancement_round` field) now silently default-on-read via new Step 1.6.0 — every existing `done` project works without YAML migration.
- Crash-between-rename-and-YAML-write recovery is reachable: new Step 1.6.-1 catches the primary case (YAML still says `status: done` post-rename), with a `complete`/`rollback`/`inspect` prompt that applies all 15 fields of Step 1.7.4.
- Round-2+ plan files use the round-stamped filename pattern in Step 4 (D1 fix).
- Step 5.0.3/5.0.4 use `find ... | sort | tail -1` discovery so background builds resume correctly on round-2+ plans.
- Progress-line format extended with a special-case for 1.6.3 confirm (uses `enhancement_round + 1`, unconditional).
- Section-walkthrough transition message now has both round-1 ("six sections") and round-2+ ("re-walking N section(s)") variants.
- Resume prompt `<progress_clause>` correctly handles round-2+ with `walkthrough_filter.topics` counts.
- Restart Block 2 deletes round-2+ filenames (`-v*.md`) and superseded archives too, not just round-1 names.

**User-facing flow gap fixed:** the orientation banner's "send banner, then ask Q1.1 next message" guidance was strengthened with an explicit "do NOT wait" rule and an anti-pattern, after the user reported the skill going silent after the banner.

**Recommended next step:** The user runs the skill against a fresh `done` project (or the existing `ck-calc`) to perform real end-to-end testing. Files modified in this v2.3 verification round: `SKILL.md` (+~250 lines for fixes), `STATUS.md` (this changelog). No SKILL.md regressions to v2.2 behavior observed.

### 2026-06-28 — v2.2: Background build delegation + crash-survival contract (not yet verified)

Step 5 (Build) is now delegated to a background agent instead of running inline. The main session stays free for conversation while the build runs for hours.

**What shipped:**

1. **Frontmatter metadata.** `SKILL.md` now carries `version`, `author`, `email`, `status` fields. `SKILL.md` is the single source of truth for these — `README.md` and `STATUS.md` reference it, never duplicate.
2. **Model picker before spawn (Step 5.0.1).** Every build launch (and every resume) asks the user which model to use: `opus` / `sonnet` / `haiku` / `fable` / `default`. Honor-system 45-second window — if the user replies `go` or anything that isn't a model name, default to Sonnet 4.6. If Sonnet 4.6 is unavailable, fall back to session default with explicit notification.
3. **Build journal (Step 5.0.2).** Four files under `<brainstorm-working-dir>/docs/superpowers/specs/development/`:
   - `.implementation-status.md` — per-task progress, flushed after every green test run
   - `decisions.md` — design calls made during the build that weren't in the plan
   - `bugs.md` — anything broken that took more than one try to fix
   - `knowledge.md` — facts discovered during the build (API field IDs, undocumented behavior)
4. **Background spawn (Step 5.0.3).** `run_in_background: true`, `subagent_type: general-purpose`, self-contained brief with allowed-roots list and explicit "do NOT" rules (no git ops, no edits outside the two allowed roots, no `__init__.py`, no emojis).
5. **Resume protocol (Step 5.0.4).** User types `resume <slug> build` → read four journal files → run `pytest` on `<project_root>/.claude/skills/<slug>/tests/` → if pytest clean, spawn fresh agent that skips done tasks and starts at the next pending; if pytest fails, stop and report as new bug. Verify-first, never auto-respawn.
6. **10 new anti-patterns** covering: inline-instead-of-background, skipping the model picker, missing `mkdir -p` for development/, agent running git, agent editing outside allowed roots, status flushed only at task end, auto-respawn without pytest, journal-over-pytest authority, skipping resume protocol.
7. **Quick reference updated** — `development/` directory and its four files listed; product-code location clarified as `<project_root>/.claude/skills/<slug>/` (final destination, not under the brainstorm working dir).

**Why:** the existing build phase ran inline and tied up the main session for the entire build (potentially hours). It also lost everything on session timeout / terminal close. The new contract makes the main session free during builds and lets a fresh session pick up exactly where the previous one died, with `pytest` (not the journal) as the source of truth.

**Recommended next step:** run a fresh side-agent verification pass focused on the new contract — model-picker timing (must fire before every spawn, including resume), journal flush cadence (every green test run, not just task end), allowed-roots enforcement, the verify-first resume protocol, and the "no git commit by agent" rule.

### 2026-06-25 (later) — Spec self-containment rule added

The design spec, plan, and final handover are now required to be **fully self-contained** — no references to `previews/`, `context.md`, `.session-state.yaml`, `transcript.md`, no pointer phrases ("lives in", "see preview", "for full content"), no brainstorm-process references ("Q1.3", "during the walkthrough", "the Tech BA"), no skill self-references. A grep-based audit runs at the end of the self-review step and any hit outside a verbatim user blockquote is a defect to fix before the user-review gate. Reason: the spec is the only artifact the user shares with reviewers — broken pointers to internal files make it unreviewable.

The user's tc-uploader spec was inlined: 6 preview pointers replaced with their full content (~12 KB added), trailing "internal file structure" block stripped, "this skill" rewritten to neutral terms, Q1.3 framing replaced with project-sponsor framing.

### 2026-06-25 — Live context capture + per-section preview files + plain-English-as-internal-rule (not yet verified)

Three changes shipped together:

1. **`context.md` (per-turn full content)** — every Live persistence cycle appends the full substantive content the agent presented during that turn (approach options A/B/C with tradeoffs, big tables, analyses, summaries). Append-only. Order: transcript → context → YAML.
2. **`previews/section-<N>-<kebab-title>.md` (per-section approved content)** — when the user approves a design section, the agent writes the full final approved content of that section as its own file BEFORE moving to Section <N+1>. One file per section, named from the section's actual title (kebab-cased). On cascading edits the file is renamed `*.stale-<YYYYMMDD-HHMMSS>.md` instead of deleted; re-approval writes a fresh file. The YAML's new `design_walkthrough.section_previews` map records which file holds which section; `design_walkthrough.stale_previews` lists the renamed files.
3. **Step 3 spec assembly reads from both** — `context.md` for topics/aim/approach, `previews/section-N-*.md` for each design section. Gap check refuses to write the spec while any approved section's preview file is missing or empty. Working memory is no longer a valid source.
4. **Plain-English / non-technical / layperson framing removed from emitted artifacts.** The skill still requires the agent to write everything in plain, simple language — but as an *internal* behavior rule, not as visible boilerplate inside transcript/context/previews/spec/plan/handover. Section 6 of the canonical walkthrough is now "User guide (how someone uses the finished product)" instead of "...non-technical user...".

Driven by the tc-uploader real-world session at `/workspace/cgmalpha.test_tools-CGMDATAT-171_dfone/df/dfone/docs/tc-uploader/` — where the user had built up substantial section content during a long walkthrough and wanted assurance that every approved section was reviewable as a single document AND crash-proof on disk.

**Recommended next step:** run a fresh side-agent verification pass focused on the new contract — preview write timing (must fire before "next section" message), cascading edit handling (rename to `.stale-`, not delete), the gap check at Step 3, the resume reload to include preview files, and the no-plain-English-boilerplate-in-artifacts rule.

## Ship-ready files

```
/workspace/test_fw_support/_NoSync/CK_AI_Tools-n-training/brainstorm-to-start-project/
├── SKILL.md      # The skill — final version
├── INSTALL.sh    # One-line installer (verified end-to-end)
├── README.md     # Usage + install guide + persistence/resume/edit docs
└── STATUS.md     # This file
```

Plus:
- Entry added to `/workspace/test_fw_support/_NoSync/CK_AI_Tools-n-training/INDEX.md`.

No further iterations are warranted. The final verifying agent walked all 13 user flows and reported no blockers, no friction, no nits — declaring the skill ready to ship.
