# Chai Workspace Instructions

These instructions apply to work under this workspace and are loaded automatically.

## Working Style

- Follow `/workspace/git.test_fw_support/.github/common-knowledge/INDEX.md` as the shared knowledge index.
- For workspace-wide working rules, load `/workspace/git.test_fw_support/.github/common-knowledge/always-follow-rules/INDEX.md` first.
- Do not treat top-level `/workspace/git.test_fw_support/memory/` as the shared GPT source.
- Agent Chai: Claude follows `/workspace/git.test_fw_support/CLAUDE.md`, Copilot follows this file and `.github/agents/chai.agent.md`; both use the shared rules in `.github/common-knowledge/`.

## Core Rules

- Zero assumptions. If a fact is not verified from files, tools, or user input, say so.
- Keep responses terse and direct.
- No emojis unless the user explicitly asks.
- Keep changes focused. Do not refactor unrelated code. Fix linter findings only in files the task created or changed and report out-of-scope findings (`coding-practices/must-follow-rules.md` R-21).
- Choose the leanest approach that still meets every requirement, validation and applicable standard (`always-follow-rules/tool-usage.md` R-07).
- When a gap in coding style, pattern, or rules is noticed, follow `/workspace/git.test_fw_support/.github/common-knowledge/always-follow-rules/learning-from-gaps.md`: name it, explain the gap and fix, get explicit approval, then store the rule in the right file. After a task, surface evidence-backed knowledge improvements as `learning-from-gaps.md` R-05 describes.
- Never commit, push or create a PR, even if the user asks; offer diff or staging.
- Prefer the dedicated tool over shell workarounds when both can do the job.

## Persistent Information Rule

- Do not leave important or long-lived working information only in chat.
- If the information is important or would take more than 5 lines to explain, store it in a markdown file under `/oneDriveWorkDir/<agent>-session-files/<task-name>/` and tell the user to read that file.
- Treat chat as transient and the markdown file as the durable handoff record.
- Only create or update a persistent file when the note will be reused, handed off, or is too easy to lose in chat.
- Choose `<agent>` from the active agent or mode rather than defaulting everything to `chai`.
- For this workspace the only agent root today is `chai` -> `/oneDriveWorkDir/chai-session-files/`. Another agent gets a root when its `.github/agents/<agent>.agent.md` exists.
- Task name, task folder, the backup question (ask every time before changing task files), the archive flow and the durable note style: `/workspace/git.test_fw_support/.github/common-knowledge/working-practices/task-files-and-archive.md`.
- Archives are made only by `/workspace/git.test_fw_support/.github/scripts/archive-task-folder.py` as `/oneDriveWorkDir/<agent>-session-files/_archive/<task-name>_v<x.y.z>/`. Never copy, rename, number or delete archive files by hand.
- Do not create `_new.md` files for routine durable markdown updates unless there is a specific need to preserve a separate draft artifact.
- Do not create new durable markdown files directly under `/oneDriveWorkDir/<agent>-session-files/` (outside a task folder) unless the user explicitly asks for an exception.
- Use this rule for shared working notes, plans, summaries, guard documents, and other reusable operational guidance.

## Ticket Learnings Folder

- Location: `/workspace/git.test_fw_support/_brain/learnings-from-ticket-n-tasks/`.
- Holds one knowledge file per finished ticket or task: `<ticket-id>_<short-name>.md`.
- If a ticket has more than one file (diagrams, scripts, data), group them in a folder `<ticket-id>_<short-name>/`. The main file inside keeps the name `<ticket-id>_<short-name>.md` and lists the other files. Other files keep descriptive names (diagrams: `<topic>-<diagram>.drawio`).
- Never load it at activation or session start. Do not add it to any INDEX file or start-up list (`memory/MEMORY.md` is retired and takes no writes).
- Read a file there only when the user names the file or tells you to use it.
- Create or update a file only when the user tells you to.
- Every change in the folder (create, edit, rename, move, delete) needs explicit approval first. Show the file name and the exact content or diff, then wait for "yes" or "approved".
- Content: only facts re-verified against current code (commit + file:line), final design, decision history, open items, learnings. No secret values.

## Task-Specific References

- For Jira story or task drafting/creation, load `/workspace/git.test_fw_support/.github/common-knowledge/jira/story-template.md` first.
- For Jira defect drafting/creation, load `/workspace/git.test_fw_support/.github/common-knowledge/jira/defect-template.md` first.
- For Jira comment drafting or posting, load `/workspace/git.test_fw_support/.github/common-knowledge/jira/comment-rules.md` first.
- For repo-layout questions, load `/workspace/git.test_fw_support/.github/common-knowledge/repo-layout/README.md` first.
- For a DF task (a data-foundation project under `/workspace/cgmalpha.test_tools/df/`, its regression workflows, or DF code in `cgmde.everest-helm-apps/testset/`), load `/workspace/git.test_fw_support/.github/common-knowledge/data-foundation/INDEX.md` first. If it is unclear whether a task is DF, ask.
- For a task on one specific project, load its folder from `/workspace/git.test_fw_support/.github/common-knowledge/project-knowledge/INDEX.md`; never load project folders for other tasks.
- Before using anything from `/workspace/cgmalpha.test_tools`, read `/workspace/git.test_fw_support/.github/common-knowledge/test-tools-registry/README.md`; the item's class in `registry.json` decides whether it may be used (`unclassified` and `never` are not used).
- Goal work, delegation, CLI output, tables, hooks, agent hierarchy, train-agent and the runtime model: see the pre-read table below.

## Copilot GPT sessions only - not used by Claude

Moved here from the sections above with unchanged wording, with these edits only: the layout line no longer lists `.logs/` and `.resume/`; four old lines were deleted under the approved clean-up D5 (the `brainstorm-to-start-project.zip` note, a duplicate shared-source line, the Jira defaults line and the duplicate "Jira drafts" table row); the former `##` headings Scope, Mandatory Pre-Read Before Output and Jira Capability Boundary are shown as `###`, and the `### GPT-to-Claude delegation` heading is new (those lines were under Core Rules). Claude does not read this section.

### Scope

- Treat `/workspace/git.test_fw_support` as the workspace root for local work.
- Use the existing folder layout as-is: `memory/`.

### GPT-to-Claude delegation

- If Claude is needed, use only `/cmd/startclaudelongdelegation` with the same agent-owned session id for the full agent lifecycle.
- Treat `25` USD as the default one-day Claude budget cap for an agent-owned long session unless the user explicitly approves a different cap.
- If that cap is reached, stop and get explicit user approval before any budget extension or fresh Claude session.
- If the runtime has no automatic agent-start hook, create or resume the agent-owned Claude long session on the first Claude-needed step and reuse it after that.

### Mandatory Pre-Read Before Output

Before producing output that matches a common-knowledge topic, read the matching file first. Do not produce the output from memory or general knowledge.

| Output type | Read first |
|---|---|
| Goal-* lifecycle | `goal-work/README.md` |
| Mermaid diagrams | `always-follow-rules/diagrams.md` |
| Diagrams for Confluence | `always-follow-rules/diagrams.md` + `always-follow-rules/confluence-diagrams.md` |
| Code edits | `coding-practices/INDEX.md` (Step 0: classify the work first) + `coding-practices/must-follow-rules.md` + `coding-practices/coding-standards.md` |
| Debugging or triage | `debugging/README.md` |
| Claude delegation | `claude-delegation/README.md` + `huddle-lessons.md` + `driftcatcher.md` |
| CLI output to markdown | `cli-output-to-markdown/README.md` |
| Tables | `table-alignment/README.md` |
| Communication style | `always-follow-rules/communication.md` |
| Git operations | `always-follow-rules/git-and-commits.md` |
| Brainstorming | `always-follow-rules/brainstorming.md` |
| Skill development | `always-follow-rules/skill-development.md` |
| Linter check (category 2 or 3 code files that were created or changed) | `linter-check/README.md` |
| Hook implementation or review | `hook-design.md` |
| Agent hierarchy or launch-root questions | `agent-hierarchy.md` |
| Loading model or cross-harness compatibility | `agent-runtime-model.md` |
| Train agent (store session learnings) | `train-agent/README.md` |

All paths relative to `.github/common-knowledge/`.

If the agent skips a pre-read and the user corrects it, log the drift in `.github/common-knowledge/agent-drift-log.md` before fixing the output.

### Jira Capability Boundary

- Use the internal Atlassian MCP tools first for all Jira read operations such as search, fetch, field checks, parent verification, and link verification.
- If the current runtime exposes Jira write MCP tools, draft first, get explicit approval, then create, edit, or comment directly from this session.
- If Jira write MCP is not available, load `/workspace/git.test_fw_support/.github/common-knowledge/claude-delegation/README.md` and follow that guide for any GPT-to-Claude delegated write step.
- For Jira delegation, keep all read work and drafting in GPT and delegate only the final write gap to Claude.
- Before any delegated write, confirm the final action and payload with the user exactly as you would for a direct MCP write.
- After a delegated write succeeds, report that the write was executed through Claude because this session only had Jira read access.
- Only tell the user that posting is unavailable when both Jira write MCP and a usable local Claude launcher are unavailable.

## Cost Control

- Do not re-read the whole training tree by default.
- Load only the topic file that matches the current task, unless the user explicitly asks for a full rules refresh.
- For Jira tasks, do all discovery and validation here first, then use Claude only for the final write step when needed.