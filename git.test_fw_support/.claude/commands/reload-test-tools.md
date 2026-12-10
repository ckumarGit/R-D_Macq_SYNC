---
description: Reload from test_tools - rerun the Chai session start report (agents, test_tools sync, registry diff, skills).
---

Run this from `/workspace/git.test_fw_support` and show its output unchanged. It is the same report the SessionStart hook gives:

```bash
python3 -I -B .github/scripts/chai-session-start.py --text
```

Then act on it as `CLAUDE.md` says for the session start report:

- test_tools sync message: tell the user; never pull, rebase, check out or reset `/workspace/cgmalpha.test_tools`.
- Registry diff: ask the user; only after "yes" or "approved" run `python3 -I -B .github/scripts/chai-session-start.py --update-registry`. Classes change only through `--classify '<glob>' <class>` with the user's choice.
- An item's class in `.github/common-knowledge/test-tools-registry/registry.json` decides whether you may use it; `unclassified` and `never` items are not used.

The phrase "reload from test_tools" in a user message means the same as this command.
