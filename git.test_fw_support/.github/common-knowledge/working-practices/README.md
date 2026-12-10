# Working Practices

Use this topic for shared implementation and migration practices that are not project-specific.

## Current shared practices

- keep shared reusable knowledge under `.github/common-knowledge/`
- keep project-local deep knowledge under each project's `memory/`
- verify facts from live files and tools before making claims
- prefer lean GPT-facing instruction files derived from verified project facts rather than copying Claude boot logic
- keep task files under `/oneDriveWorkDir/<agent>-session-files/<task-name>/` and archive them only with the archive script (`task-files-and-archive.md`)
- uplift agent Chai through the [`chai-uplift` skill](../../../.claude/skills/chai-uplift-v0.1/SKILL.md); run its drift check first
- keep durable session notes short, plain, and easy to scan
- default durable note shape: one-line purpose plus 3 to 6 bullets
- use layman wording and avoid AI-style filler in durable notes

## Files

- Coding guidance was consolidated into `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/`.
- `task-files-and-archive.md`: task name, task folder, backup question, archive script, durable note style.
- `durable-markdown-archival.md`: which script makes archives.

## Syncing agent files into /projects repos

- `/cmd/sync-agents.sh` replaces `.github`, `.claude` and `_brain` in every repo under `/projects` with the workspace copies. Repo-owned files in those folders (workflows) are removed, so run `--dry-run` first and never commit those deletions.
  Evidence: dry run warned 88 tracked files would be removed, 2026-10-15.
  Applies to: evn container.
  Verified: 2026-10-15 (dry run only)

## Commands for CK's Mac terminal

- CK's Mac uses zsh without `interactivecomments`; `#` lines in pasted commands fail. Give Mac commands without comment lines.
  Evidence: `zsh: command not found: #` in user output, 2026-10-15.
  Applies to: macOS zsh.
  Verified: 2026-10-15

## Validating common-knowledge

- `python3 .github/scripts/validate-common-knowledge.py` takes more than 60 seconds here. Run it with `timeout 300`; with `timeout 60` it ends with exit 124 and no verdict.
  Evidence: two runs on 2026-11-16: `timeout 60` gave exit 124, `timeout 300` gave exit 0.
  Applies to: the chai workspace container, tree as of 2026-11-16.
  Verified: 2026-11-16

## Review shorthand

- The user says `qa check`, `red-pen` or `red-pen qa` to ask for the Author and Critic pattern: spawn one Author, then one Critic in the same turn. The Critic checks the six defect classes and verifies numbers against the files; no second Critic is spawned. If the user says `qa agent`, ask whether this pattern or the `investigation` skill's persistent QA sub-agent is meant before acting. Before spawning, state what is reviewed; fixes stay inside that target (`always-follow-rules/communication.md` R-12).
  Evidence: user message 2026-12-09: "let's use, qa check, red-pen, or red-pen qa for the same purpose. If I say qa agent then as you did now ask me for confirmation"; `.claude/hooks/spawn-protocol.txt` lines 3-9; `/oneDriveWorkDir/todo/agent-review-orchestration-playbook.md` "Rule 1" (line 55).
  Applies to: Claude sessions in this workspace (the spawn protocol hook is Claude-only).
  Verified: 2026-12-09
