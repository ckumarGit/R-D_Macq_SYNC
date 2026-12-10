# Task files and archive

Key point: task files live in `/oneDriveWorkDir/<agent>-session-files/<task-name>/`. Before changing them, ask every time "Do you want a backup before I change them?". Archives are made only by `.github/scripts/archive-task-folder.py`, never by hand.

## Task name

- A lowercase hyphenated slug, for example `agent-chai-rebaseline`.
- Jira work: `<TICKET-ID>_<short-name>`, for example `CGMDATAP-6133_data-share`.
- Confirm the name with the user before creating any file.
- test_tools' `$TEST_WORKDIR/<JIRA-ID>/` is a separate convention; do not mix the two.

## Where task files go

- `/oneDriveWorkDir/<agent>-session-files/<task-name>/`. `<agent>` is the active agent, chosen from `.github/agents/<agent>.agent.md`.
- Today only `chai` exists: `/oneDriveWorkDir/chai-session-files/`. Another agent gets a root when its `.agent.md` file exists.
- Archives go to the sibling folder `/oneDriveWorkDir/<agent>-session-files/_archive/<task-name>_v<x.y.z>/`, never inside the task folder.
- Existing notes stay where they are; they are archived the next time they are edited.

## Backup question and archive flow

1. Before changing task files, ask: "Do you want a backup before I change them?" Ask every time. "No" means no archive.
2. On "yes", show the versions (read only):
   `python3 /workspace/git.test_fw_support/.github/scripts/archive-task-folder.py --agent <agent> --task <task-name> --list`
3. Ask the user for the bump (`major`, `minor` or `patch`; not needed for the first archive, which is `v0.0.1`), the repo files to keep as a baseline (the files this task is about to change), any exclusions, and the README text: fewer than 100 words, what is good in this version and the target of the next.
4. Run the script with those answers, for example:
   `python3 /workspace/git.test_fw_support/.github/scripts/archive-task-folder.py --agent <agent> --task <task-name> --bump minor --repo-file CLAUDE.md --repo-file .github/copilot-instructions.md --readme "<text>" --exclude '*.log'`
   The script first copies each `--repo-file` (path relative to the repo root; content, mode and timestamps kept) to `<task-name>/baseline-files/<repo path>`, then copies the whole task folder to `_archive/<task-name>_v<x.y.z>/`. Repo files are only read; files whose name starts with `.env`, paths under `.git/`, folders, symlinks and paths outside the repo are refused. A later backup of the same file replaces `<task-name>/baseline-files/<repo path>` only when the latest archive holds the same bytes (nothing is lost); if the baseline copy was edited since that archive, or no archive holds it, the script refuses and names the file. Never delete or edit baseline files by hand to get past this; ask the user.
   Add `--dry-run` first when the user wants to see the paths. The script prints every path it creates or replaces (new folders and files under `baseline-files/`, the archive folder, then every entry inside it); show them to the user.
5. Never copy, rename, number or delete archives by hand. If the script fails, report its one-line error and stop; do not work around it.

The script's docstring lists its exact behaviour (version rules, README limit, baseline files, exclusions, symlinks, refusals). A top-level `README.md` in the task folder (file or symlink) must be excluded, so the archive README never overwrites it; the README and baseline files are never written through a symlink. Old `archive/` folders and `<name>_v<n>.md` files are ignored and left unchanged.

Tests: `python3 -m unittest discover -s /workspace/git.test_fw_support/.github/scripts/tests -p 'test_*.py'`

## Durable note style

Moved unchanged from `.github/copilot-instructions.md` (Persistent Information Rule):

- Keep persistent files short by default. Target 5 to 12 lines total when possible.
- Default format: short title, one-line purpose, then 3 to 6 bullets. Add extra sections only when the task truly needs them.
- Put the key point first so the note works from the first screen.
- Write in plain English with layman wording. Avoid jargon unless the term is required.
- Avoid AI-style writing. No long preambles, no padded summaries, no repeated context, no generic advice tone.
- Prefer links to source files or commands over copying large chunks into the note.
- If a note must be longer, start with a `Quick Read` section of 3 to 5 bullets and put detail below it.
