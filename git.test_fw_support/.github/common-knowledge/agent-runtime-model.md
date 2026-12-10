# Agent Runtime Model

This document explains which files guide the GPT, Copilot, and Claude flows in
the chai workspace. It describes loading behavior; it does not replace any
harness-specific configuration.

## Loading model

- Claude Code automatically loads `CLAUDE.md` files from the repository root
  down to the launch directory. More general parent files are loaded first; the
  most specific file at the launch directory is loaded last.
- Claude Code does not automatically load arbitrary files under
  `.github/common-knowledge/`. A `CLAUDE.md`, skill, or explicit task must tell
  Claude to read the relevant file.
- VS Code Copilot automatically applies `.github/copilot-instructions.md` to
  workspace chat requests.
- VS Code Copilot can apply `.github/instructions/*.instructions.md` files by
  `applyTo` patterns or task relevance.
- `.github/agents/*.agent.md` files define Copilot/VS Code custom agents. They
  are not Claude `CLAUDE.md` files. Claude's session start report
  (`.github/scripts/chai-session-start.py`) reads only their `name:` and
  `description:` to choose the agent; the body stays Copilot-only.
- `.github/hooks/*.json` files define VS Code agent hooks. Claude settings hooks
  live in `.claude/settings.json` or `.claude/settings.local.json`.

## Guidance versus enforcement

- Markdown instructions guide model behavior but cannot guarantee compliance.
- Hooks and permission rules are the enforcement layer for actions that must be
  blocked, logged, or checked at a lifecycle point.
- Skills package reusable workflows and load on demand.
- Memory files hold project or session knowledge and should be loaded through
  the owning agent's documented index or task-specific trigger (for Chai:
  `data-foundation/INDEX.md` and `project-knowledge/INDEX.md`, only for a
  matching task).
- `common-knowledge` is a shared reference tree. It is not a runtime loader,
  plugin directory, or hook directory.

## Cross-harness rule

Keep shared guidance in plain Markdown. Keep Claude-specific frontmatter and
settings in `.claude/`, and keep Copilot-specific frontmatter and hook files in
`.github/`. Reference the shared Markdown from both harnesses instead of
duplicating the same rule in two formats.

## Scope and precedence

Parent and child `CLAUDE.md` files form an additive instruction chain. Child
instructions should add or narrow project behavior without copying parent
content. Settings files are scoped configuration; do not assume a child
directory inherits a parent settings file unless the active harness documents
that behavior. In this workspace, shared deny rules and session hooks are
defined at the chai level, while some child directories have their own settings
files. Verify the active child settings and hook enforcement directly instead
of assuming that parent settings were inherited or duplicated.
