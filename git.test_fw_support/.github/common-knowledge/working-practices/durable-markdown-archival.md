# Durable Markdown archival

Archives are made only by `/workspace/git.test_fw_support/.github/scripts/archive-task-folder.py`. It first copies the repo files given with `--repo-file` to `<task-name>/baseline-files/<repo path>` (an existing copy is replaced only when the latest archive holds the same bytes), then copies the whole task folder to `/oneDriveWorkDir/<agent>-session-files/_archive/<task-name>_v<x.y.z>/` with a `README.md` of fewer than 100 words, and prints every path it creates. The flow (backup question each time, list mode, bump, README) is in `task-files-and-archive.md` in this folder.

The old per-file utility `archive-durable-markdown.py` (`archive/<name>_v<n>.md` copies under `/workspace/test_workdir/`) was removed on 2026-12-08. Existing `archive/` folders and `_v<n>.md` files are left as they are; the new script ignores them.

Run the focused tests with:

```bash
python3 -m unittest discover -s /workspace/git.test_fw_support/.github/scripts/tests -p 'test_*.py'
```
