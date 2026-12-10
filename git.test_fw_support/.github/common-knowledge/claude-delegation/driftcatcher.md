# Claude Delegation Drift Catcher

Process drift observed during delegated Claude review loops. Read before every long delegation so the same drift is not repeated.

Use this log when drift should change how future delegation prompts, loops, or review preparation are done.

| Timestamp | Agent | Delegation Goal | Observed Drift | Prevention Rule |
| --- | --- | --- | --- | --- |
| 2026-08-20T19:56:18+10:00 | chai | Claude review of `/workspace/git.test_fw_support/CLAUDE.md` | GPT used Claude for review but did not fully follow the delegation README on the first pass: it skipped explicit lesson-log accounting in the workflow, did not record the session cost, and confused launcher budget rules. | For future long-delegation reviews, read the lesson log first, use `/cmd/startclaudelongdelegation` in print mode, reuse the same session with `--session-id` and `--resume`, let the launcher default to the current policy budget unless the user approved a different cap, classify Claude feedback after each turn, and update `cost-log.md` plus `driftcatcher.md` before closing the task. |