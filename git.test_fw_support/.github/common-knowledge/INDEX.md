# Shared Knowledge Index

This is the shared reusable knowledge root for GPT, Copilot, and Claude flows in
the chai workspace.

Use this tree for workspace-wide reusable guidance. Knowledge for one project goes to `project-knowledge/` and DF knowledge is linked from `data-foundation/`; load either only when the task is for that project. Projects in other repos keep deep knowledge in their own `memory/` directory.

## Topics

- `agent-drift-log.md` — cross-session drift log; Claude reads it at session start (`CLAUDE.md`)
- `always-follow-rules/` — shared working style index and migration bridge to detailed rule docs; `learning-from-gaps.md` defines how gaps become approved rules
- `agent-runtime-model.md` — loading, scope, and cross-harness boundaries for GPT, Copilot, and Claude
- `agent-hierarchy.md` — parent and child agent levels in the chai workspace
- `hook-design.md` — event selection, matching limits, fail-open/closed, idempotency, security, testing, and placement for Claude and VS Code hooks
- `coding-practices/` — shared coding rules, broader coding standards, and completion-quality guidance
- `claude-delegation/` — shared GPT-to-Claude delegation rules, launcher guidance, validation rules, and delegation logs
- `goal-work/` — four-phase lifecycle, architecture contracts, test-first delivery, lock evidence, migration, LDA gates, and UAT restart rules for `goal-*` work
- `train-agent/` — user-triggered procedure that turns session learnings into approved, diff-checked updates to shared knowledge
- `linter-check/` — how to run the real everest-helm-apps linter stages on changed files and fix findings; works from Copilot and Claude; `lint-compatible-style.md` lists the code patterns the linter rejects and the fixes
- `project-knowledge/` — one folder per specific project that is neither DF nor core (today the CLS temporary-view report); load a folder only when the task is for that project
- `data-foundation/` — index of the existing DF files (coding practices, regression workflow debugging, Jira DF defaults); load only for DF tasks
- `test-tools-registry/` — reference registry of what `/workspace/cgmalpha.test_tools` provides (path, purpose, sha256, class); the class decides use, `unclassified` is blocked
- `infra/` — verified cluster, cloud role, jumpbox, log shipping and platform service facts (evn access denials and grants, read-only Redshift queries on evn, evt and evp, fluent-bit, ops-api webhook, workstation AWS CLI fixes, Kaniko image builds and package sources, testing new images in evn pods)
- `jira/` — shared Jira story, defect, comment, defaults, and wording guidance
- `working-practices/` — shared implementation practices and migration notes
- `debugging/` — shared debugging entry guidance, including regression workflow-failure debugging process and targeted log download guidance
- `repo-layout/` — shared repository layout facts that apply across projects
- `cli-output-to-markdown/` — guidance for turning CLI output into readable markdown
- `table-alignment/` — table-generation helper guidance
- `git-local-repos/` — learnings on local Git clone health (macOS case clashes, stale commit-graph, repair script, reftable clones that the installed Git cannot read)
- `confluence-editing/` — verified behaviour of the Atlassian MCP when editing a Confluence page with granular edits, dry runs and large pages

## Source of Truth

This common-knowledge tree is the shared source of truth for workspace-wide
reusable guidance used by GPT, Copilot, and Claude.

Rules:

- use this tree as the shared entrypoint for workspace-wide guidance
- do not use top-level `/workspace/git.test_fw_support/memory/` as an agent-facing shared source
- legacy shared-root paths should be treated as migration leftovers unless a file here explicitly points to them