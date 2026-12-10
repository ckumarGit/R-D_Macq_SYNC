# INDEX of rules — always-follow-rules

One line per rule. Scan this first to know what exists. Severity in brackets. Open the matching file for the full 5-field entry.

## debugging.md

- **R-01** [CRITICAL] Zero assumptions. Work on evidence, not inference.
- **R-02** [STRONG] Root-cause, do not symptom-patch.
- **R-03** [STRONG] When stuck, state what is stuck and what you tried.
- **R-04** [STRONG] Every count states its source and the time window it covers. Never a bare zero.
- **R-05** [STRONG] Reproduce every symptom of a user report before calling a fix done; report each one.

## brainstorming.md

- **R-01** [STRONG] One question per message. Never batch.
- **R-02** [STRONG] Propose 2-3 approaches before settling.
- **R-03** [STRONG] No hedging. Decisions are stated, not floated.
- **R-04** [STRONG] Verbatim-quote CK's intent statements.
- **R-05** [STRONG] Use a diagram in proposals only when flow or branching needs to be seen.

## git-and-commits.md

- **R-01** [CRITICAL] Never commit, push, or open a PR, even if asked; the user commits.
- **R-02** [CRITICAL] Never force-push to main or master.
- **R-03** [CRITICAL] Never use `--no-verify`, bypass hooks, or skip signing.
- **R-04** [STRONG] Prefer new commits over `--amend`.
- **R-05** [STRONG] Stage specific files, never `git add -A` or `git add .`.
- **R-06** [STRONG] Verify with `git diff` before saying a file returns to its committed state.

## tool-usage.md

- **R-01** [CRITICAL] Size-precheck before every Read.
- **R-02** [CRITICAL] Never put multi-KB content in consecutive Bash heredocs.
- **R-03** [STRONG] Skip `*.superseded-*.md` and `*.stale-*.md` by default.
- **R-04** [STRONG] Use the dedicated tool over Bash for the same operation.
- **R-05** [STRONG] On API-error response, do not re-invoke with the same params.
- **R-06** [STRONG] Run the linter after every completed task, not only at the final gate (local scripts exempt).
- **R-07** [STRONG] Choose the leanest approach that still meets every requirement, validation and standard; linter only for categories that require it.
- **R-08** [CRITICAL] Run Redshift SELECT queries on evn, evt and evp only through `local-superset.py`; password from its `.env`; never print it.
- **R-09** [CRITICAL] Every statement sent to a database, probes included, goes through `validate_query` first; test error paths with a failing SELECT, never DML.
- **R-10** [STRONG] Argo calls default to evn and namespace `auth` when the user names none; say so, do not ask; a named value overrides.

## skill-development.md

- **R-01** [CRITICAL] Skill directory name must embed the version; the user decides whether a bump goes in a new directory or the existing one (R-08).
- **R-02** [CRITICAL] Directory version, frontmatter `version:`, and description tag must match.
- **R-03** [CRITICAL] `description:` must be a one-liner that gives the user quick context.
- **R-04** [CRITICAL] Every skill must ship with a `README.md`.
- **R-05** [STRONG] Conform to `/workspace/cgmalpha.test_tools/README_CLAUDE.md` where it adds value.
- **R-06** [STRONG] Keep a `STATUS.md` next to `SKILL.md` for the changelog and audit trail.
- **R-07** [STRONG] On any version bump, run at least one audit pass before declaring ship-ready.
- **R-08** [CRITICAL] When updating an existing skill, ask the user first: new copy or existing copy (state current and proposed version), and which part to uplift (major for a big feature, minor for a fix).

## diagrams.md

- **R-01** [CRITICAL] Node label max 25 chars/line, 2 lines/node.
- **R-02** [STRONG] Use correct node shape per semantic.
- **R-03** [STRONG] Verb-first labels. Never full sentences inside nodes.
- **R-04** [STRONG] Color via `classDef` and fixed semantic palette.
- **R-05** [STRONG] Edges: solid normal, dashed optional, thick critical — 3-word label max.
- **R-06** [STRONG] Subgraphs only for 3+ nodes sharing a lifecycle boundary. Max 1 nesting level.
- **R-07** [STRONG] Default `TD` layout. Use `LR` only for wide state chains.
- **R-08** [CRITICAL] Progressive disclosure: overview plus detail diagrams. Never one giant diagram.
- **R-09** [STRONG] Diagrams show what and sequence; prose explains why and detail.
- **R-10** [CRITICAL] Verify the rendered diagram in preview before saving.
- **R-11** [STRONG] Use diagrams when flow is the point; skip them when prose is clearer.

## confluence-diagrams.md

Applies on top of `diagrams.md` whenever a diagram is for Confluence.

- **R-01** [CRITICAL] Deliver Confluence diagrams as uncompressed `.drawio` files, not Mermaid.
- **R-02** [STRONG] Page text in `.md`, one `.drawio` per diagram, placeholder line at each diagram spot.
- **R-03** [STRONG] Map `diagrams.md` shapes, palette, edges and layout to draw.io styles.
- **R-04** [CRITICAL] One overview `.drawio` (5-8 nodes) plus separate detail diagrams.
- **R-05** [CRITICAL] Generate the XML with a script, escape labels, and parse it before handing over.
- **R-06** [STRONG] No angle-bracket placeholders inside node labels.
- **R-07** [CRITICAL] Say whether the rendered diagram was actually checked; never claim it renders unless seen.
- **R-08** [CRITICAL] The user uploads by default; the agent edits the page only after explicit approval.
- **R-09** [STRONG] Put draw.io diagrams at the top level or in Confluence Cloud containers, never inside older Section, Column, Panel or Expand macros.
- **R-10** [STRONG] No images linked from other websites inside a `.drawio` file.

## communication.md

- **R-01** [STRONG] Terse responses. Short sentences, concrete nouns, no filler.
- **R-02** [STRONG] No emojis anywhere unless CK asks.
- **R-03** [STRONG] No preamble. State the action or result directly.
- **R-04** [STRONG] No trailing summary of what you just did.
- **R-05** [STRONG] Reference code as `file_path:line_number`.
- **R-06** [STRONG] Ask before risky or hard-to-reverse actions.
- **R-07** [STRONG] Use plain English everywhere.
- **R-08** [STRONG] No bare abbreviations or acronyms. Spell out on first use in every piece of content.
- **R-09** [STRONG] Persistent markdown reads like operator notes: short, scannable, layman words.
- **R-10** [STRONG] Each claim in a knowledge entry carries its own evidence; config-only claims are labelled "from config".
- **R-11** [STRONG] Non-Jira markdown notes and Confluence pages end with a short plain-word Glossary (general and project terms); never guess full names. Jira drafts, descriptions, and comments omit glossary sections and links unless explicitly requested; explain necessary terms inline.
- **R-12** [STRONG] State what red-pen reviews before spawning the Critic; fixes stay inside that target (proposal: chat only; design doc: that doc; implementation: approved edit range).

## learning-from-gaps.md

- **R-01** [CRITICAL] Name the gap as soon as it is noticed. Never fix silently.
- **R-02** [CRITICAL] Explain gap, evidence, cause, fix and proposed rule, then wait for explicit approval.
- **R-03** [CRITICAL] After approval, store the rule in the right file, update indexes and the drift log, apply it now.
- **R-04** [STRONG] Read the matching rule before making the same kind of change again.
- **R-05** [STRONG] After a task, surface evidence-backed proposed knowledge improvements; store nothing without approval; no empty lists.
