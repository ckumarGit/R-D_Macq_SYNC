# test_tools Reference Registry

Key point: `registry.json` lists what `/workspace/cgmalpha.test_tools` provides for Claude (paths, names, one-line purpose, sha256, class). It holds no file bodies. The class decides whether an agent may use an item; an `unclassified` item is blocked.

## Classes

| Class | Meaning for the agent |
|---|---|
| `use-freely` | May read and follow the item without asking. |
| `ask-each-time` | Ask the user every time before using it. |
| `never` | Do not use it. |
| `unclassified` | Blocked until the user classifies it (every new item starts here). |

Only the user sets classes. Commit-related items are always `never`, whatever is stored: the script checks the path (`commit`, `push`, `git-hooks`/`git_hooks`) and the content (`commit-commands`, `git push origin feature/`, `gh pr create`, `/ship` as a command). `--classify` skips them.

## What is included

One entry per file or per skill folder, paths relative to `/workspace/cgmalpha.test_tools`:

1. every `CLAUDE.md` (except under `.git`, `__pycache__`, `node_modules`, `.venv`, `venv`, and inside a skill folder, which its folder entry covers)
2. each `.claude/skills/<name>/` folder
3. every other file under `.claude/` except `skills/`, `feedback/` and `telemetry/`
4. `.claude/feedback/` and `.claude/telemetry/` (one folder entry each)
5. `SKILLS.md`, `README_CLAUDE.md` and the `skills/` folder
6. `docs/claude-*.md`

Hash: sha256 of a file; for a folder, sha256 over the sorted `<relative path>\0<sha256 of content>` list (`*.pyc` and the pruned folders skipped). "Changed" means the stored hash differs from the one on disk.

## Commands

All from `/workspace/git.test_fw_support`. The report is read only; the two write commands run only after the user says "yes" or "approved".

| Command | Effect |
|---|---|
| `python3 -I -B .github/scripts/chai-session-start.py --text` | Report: agents, test_tools sync, registry diff (new, changed, removed), skills. Same text as the SessionStart hook. |
| `python3 -I -B .github/scripts/chai-session-start.py --update-registry` | Record new items (`unclassified`) and new hashes, drop removed items. Classes are kept. |
| `python3 -I -B .github/scripts/chai-session-start.py --classify '<glob>' <class>` | Set the class of every item whose path matches the glob, for example `--classify 'docs/claude-*' ask-each-time`. |

The registry was created on 2026-12-08 from test_tools `master` at `2ef4bd9e` (72 items, all `unclassified`, 10 of them commit-related).
