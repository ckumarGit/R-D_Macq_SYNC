# BYOD linter - test a small change locally before the PR

Purpose: check a small edit (for example a log message) on your machine, with nothing posted to GitHub, before you commit.
Verified 2026-10-27 in the dev container against PR #31149.

## Quick read

- Use the container Python `/opt/venv/bin/python3`; it already has every linter package. Run `deactivate` in every new terminal that shows `(.venv)`, or imports fail with `No module named 'dbt'`.
- Work in a git worktree from `origin/non`, and run from the worktree root like CI does.
- `PR_NUMBER` picks the data: the PR's files are downloaded from GitHub at its head commit. Your local code runs on them.
- `--dry-run` runs every check but skips all GitHub writes and never exits 1 (`byod_linter.py`, `main()`).
- Debug lines never print by default (import sets logging to WARNING before `main()`). For `debug()` text use the forced-logging command below.
- One run against #31149 (90 dbt files) takes about 10 minutes (11 and 9.5 measured).

```mermaid
flowchart TD
  A(["Make worktree\nfrom non"]) --> B["Run baseline\ndry run"]
  B --> C["Edit the text"]
  C --> D["Run pytest"]
  D --> E["Run after\ndry run"]
  E --> F{"Diff shows only\nyour change?"}
  F -->|no| C
  F -->|yes| G(["Commit and\nraise PR"])
  classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
  classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef result fill:#fff4df,stroke:#a66a00,color:#4d3100
  classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
  class A start
  class F decision
  class B,C,D,E action
  class G result
```

## Steps

```sh
# 0. Worktree from non
cd /workspace/cgmde.everest-helm-apps
git fetch origin non
git worktree add "$TEST_WORKDIR/wt/byod-log" -b <feature-branch> origin/non
cd "$TEST_WORKDIR/wt/byod-log"            # repo root, same as CI

# 1. Right Python, no install needed
deactivate 2>/dev/null; command -v python3      # expect /opt/venv/bin/python3
python3 -c "import dbt.version, sqlparse; print('ok')"

# 2. Baseline BEFORE the edit (nothing posted; tee shows it and saves it)
REPO=macquarie-sdlc/cgmde.everest-helm-apps PR_NUMBER=31149 \
  python3 .github/scripts/byod_linter/byod_linter.py --dry-run --skip-jira-checks 2>&1 \
  | tee "$TEST_WORKDIR/byod-31149-before.log"

# 3. Edit the text, then unit tests
(cd .github/scripts/byod_linter && python3 -m pytest tests/ -q)

# 4. AFTER the edit, then compare
REPO=macquarie-sdlc/cgmde.everest-helm-apps PR_NUMBER=31149 \
  python3 .github/scripts/byod_linter/byod_linter.py --dry-run --skip-jira-checks 2>&1 \
  | tee "$TEST_WORKDIR/byod-31149-after.log"
diff "$TEST_WORKDIR/byod-31149-before.log" "$TEST_WORKDIR/byod-31149-after.log"
```

If the text is a `debug(...)` / `logger.debug(...)` line, use this for both runs instead (not yet run end to end):

```sh
REPO=macquarie-sdlc/cgmde.everest-helm-apps PR_NUMBER=31149 python3 -c "
import logging, sys
sys.path.insert(0, '.github/scripts/byod_linter')
import byod_linter
logging.basicConfig(level=logging.DEBUG, stream=sys.stderr, format='%(message)s', force=True)
sys.argv = ['byod_linter.py', '--dry-run', '--skip-jira-checks']
byod_linter.main()
" 2>&1 | tee "$TEST_WORKDIR/byod-31149-after.log"
```

## Where the data comes from

| Item | Source |
|---|---|
| Changed files, diffs, head/base commit, PR comments | GitHub via `gh api`, for `PR_NUMBER` |
| File contents and the whole dbt project | GitHub at the PR head commit (`contents/<path>?ref=<sha>`) |
| Linter code, `checks/blocking_config.yaml` | Local worktree |
| `bypass/exemption_policy.yml` | Local, path relative to the current folder; run from repo root or exemptions are silently dropped |

dbt checks download the project into `/tmp/byod_dbt_<random>/` (Python `tempfile`; uses `$TMPDIR` if set), run `dbt parse` there (`target/`, `logs/`), and delete the folder at exit. To keep it, copy it while the run is going: `cp -r "$(ls -dt /tmp/byod_dbt_* | head -1)" "$TEST_WORKDIR/byod_dbt_copy"`.

## What to expect

- #31149 result: `## BYOD Linter (11/12)`, 1 warning `DBT-2 (non)`, 3 passed, 8 not applicable, 0 `[debug` lines.
- Control run with no edit: `diff` shows only the footer line `_updated <time> AEDT_`.
- A good run with your edit: your text plus the footer time; `11/12` and `DBT-2` unchanged.
- Not verified yet here: the full pytest result.

## Watch out

- Always pass `--dry-run` when `PR_NUMBER` is set; without it the run edits or creates the sticky comment on that PR.
- `> file 2>&1` puts everything in the file and nothing on screen; use `tee`, or `tail` the file afterwards.
- The screen stays quiet for most of the run; the comment text prints at the end.
- Progress check: `pgrep -af '^python3 .*byod_linter.py'` for the pid, then `ps -o lstart,args --ppid <pid>` shows the current `gh api` call. Plain `pgrep -f byod_linter` also matches your own shell command.
- Pick a PR that reaches your code: #31149 only touches dbt files, so Aurora/Redshift check code is not run.
- `/byod-exempt` comments on the target PR change the result (#31149 has none).
- `clients.py` loads a `.env` from the current folder (`python-dotenv`); do not commit it.
- If you change a check title or docstring, run `python3 -Xutf8 gen_checks_readme.py` in `byod_linter/` too.
- After the PR: `byod-linter-tests.yml` runs pytest automatically. The linter itself runs only if the PR title has `[BYOD]`.
- Clean up after commit and push: `git -C /workspace/cgmde.everest-helm-apps worktree remove "$TEST_WORKDIR/wt/byod-log"`.
