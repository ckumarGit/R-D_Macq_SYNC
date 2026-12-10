# Skill development rules — always-follow-rules

Rules for building new Claude Code skills OR modifying existing ones. Read this before creating a skill directory, writing a `SKILL.md`, or bumping a skill's version.

---

### R-01: Skill directory name MUST embed the version   [CRITICAL]

**Rule:** Every skill directory carries the version in its name, in the pattern `<skill-slug>-v<MAJOR>.<MINOR>`. When a version bumps, the user decides whether it goes into a new directory beside the old one or into the existing one (R-08).

**Why:** A version-embedded directory name gives quick discovery, and a new directory beside the old one keeps the old version byte-for-byte as a rollback point.

---

### R-02: Directory version, frontmatter `version:`, and description tag MUST match   [CRITICAL]

**Rule:** Three places carry the version and all three must agree: the directory name, the `version:` field, and the description tag.

**Why:** Different consumers rely on each of those fields.

---

### R-03: `description:` MUST be a one-liner that gives the user quick context   [CRITICAL]

**Rule:** The `description:` field is a single-sentence summary the user sees in the skill list. Keep it short enough that it will not be truncated.

**Why:** Long descriptions turn the skill list into an internal-jargon dump instead of a quick decision aid.

---

### R-04: Every skill MUST ship with a `README.md`   [CRITICAL]

**Rule:** Every skill directory must contain a `README.md` alongside `SKILL.md`. The README is for humans; `SKILL.md` is for Claude.

**Why:** A human deciding whether to use a skill needs a different document than the agent does.

---

### R-05: Conform to `/workspace/cgmalpha.test_tools/README_CLAUDE.md` — value over box-ticking   [STRONG]

**Rule:** Measure every skill against the team standard. Follow it where it adds value. If a guideline would be box-ticking, skip it but document the skip and why.

**Why:** Blind conformance produces empty scaffolding. Blind non-conformance loses team learning.

---

### R-06: Keep a `STATUS.md` next to `SKILL.md` for the changelog and audit trail   [STRONG]

**Rule:** Every non-trivial skill has a `STATUS.md` file that records current verdict, audit-pass log, changelog, and deferred work.

**Why:** `SKILL.md` is the current state. `STATUS.md` is the history of how it got there.

---

### R-07: On any version bump, run at least one audit pass before declaring ship-ready   [STRONG]

**Rule:** After every meaningful change to `SKILL.md`, run at least one audit pass before declaring ship-ready.

**Why:** Self-review is not a substitute for an audit pass.

---

### R-08: When updating an existing skill, ask the user how to version it before changing anything   [CRITICAL]

**Rule:** Before changing an existing skill, ask the user two questions and wait for the answers. Do not edit any file of the skill first.
1. **Copy or in place?** State the current version and the proposed version (for example "now v1.0, proposed v1.1") and ask whether to (a) create a new `<slug>-v<X.Y>/` directory with the uplifted version and leave the old one untouched, or (b) change the existing copy and uplift its version with the agreed changes.
2. **Which part of the version?** Ask whether to uplift the major part or the minor part of `v<x>.<y>`, where `v` is for version, `x` is major and `y` is minor. Generally a major feature uplift or addition raises the major part, and a bug fix raises the minor part. Give your suggestion and the reason, but the user decides.

**Why:** A new copy keeps a rollback point and a diff baseline for an audit, but it is not always wanted: it leaves two skills with the same name, and a small fix may not justify one. Whether to keep the old version, and how big the change is, are the user's decisions. Incident: 2026-11-23, `linter-check-v1.0` was edited in place without asking; the user wanted the version bumped to v1.1.

**How to apply:**
- Option (a), new copy: copy the directory, change the version in the three places of R-02, add the `STATUS.md` changelog entry, update every path that names the skill, and leave the old directory unchanged (restore it from git if it was touched).
- Option (b), same copy: change the files, then bring the version to the agreed new value in the three places of R-02. Because the directory name carries the version (R-01), rename the directory (use `git mv` when it is tracked) and update every path that names the skill. Add the `STATUS.md` changelog entry.
- Either way, run the audit pass of R-07 before declaring the new version ship-ready.
- If the user has not answered, do not guess: the skill stays as it is.

---

### R-09: Keep Mermaid-first architecture docs for non-trivial skills   [STRONG]

**Rule:** Every non-trivial skill should include a `docs/` directory with architecture documentation. Use Mermaid diagrams first when the design has meaningful flow, branching, or component relationships, and keep supporting prose beside the diagrams.

**Why:** Architecture decisions are easier to review and maintain when the skill's structure and flow are visible in one predictable location.

---

### R-10: Keep build-time helpers inside the skill directory   [CRITICAL]

**Rule:** Build-time scripts and helper assets used only to create or package a skill must live under that skill's own `buildtime-helpers/` directory. Do not scatter them in a shared tools directory or leave them beside the skill without a clear ownership boundary.

**Why:** Keeping helper ownership local makes the skill portable, discoverable, and less likely to break when another skill changes a shared helper.

---

## Deprecated

_(none yet)_