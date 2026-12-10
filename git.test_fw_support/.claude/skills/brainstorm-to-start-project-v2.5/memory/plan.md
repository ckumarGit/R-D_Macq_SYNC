# Plan — brainstorm-to-start-project

## The specific problem

Teams starting new Claude Code projects waste time in ill-structured brainstorming sessions that either miss critical requirements or jump straight to code without a written spec or plan. There is no repeatable, structured path from "idea" to "reviewed spec" to "tested code".

## Boundary

**In scope:**
- Interactive Tech-BA Q&A session (8 topics, one question at a time)
- Frozen design spec (markdown, Mermaid diagrams, 13 sections)
- Implementation plan with TDD-ordered task breakdown
- Background-agent build with crash-survival journal and verify-first resume
- Full session persistence: transcript, context, session state, per-section preview files
- Resume/restart/edit flows with hard approval gates

**Explicitly out of scope:**
- Project management or Jira integration
- Code review of the built output
- Multi-user collaborative sessions
- Any UI beyond the Claude Code chat interface

## The approach

Pure LLM skill — no external service, no database, no API. The skill encodes a structured BA methodology as a set of LLM instructions. Deterministic sub-operations (slug generation, file I/O, mtime comparison, state serialization) are factored into Python scripts in `scripts/` to reduce LLM hallucination risk on those steps.

## Success signal

A user can go from "here is my idea" to a reviewed spec + implementation plan in a single Claude Code session, with every decision persisted to disk and recoverable after a crash or terminal close. The background build agent can be resumed from a fresh terminal with `resume <slug> build` and picks up exactly where it stopped, verified by pytest.

## Known risks and unknowns

- Mermaid diagram correctness depends on the LLM's Mermaid syntax knowledge; the built-in sanity-check checklist reduces but does not eliminate errors.
- Background agent model availability is honor-system; actual availability depends on Claude Code version.
- The skill is not yet verified for the v2.2 Step 5 background-delegation contract (noted in STATUS.md).
- Context-window compaction can cause a resumed agent to lose working memory between sessions; `context.md` is the designed mitigation, but extremely long sessions may still hit limits.
