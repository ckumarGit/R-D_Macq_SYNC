# Standing defaults and their sources

Key point: each default below was settled earlier and is not asked again. The source column is the evidence; if a source changes, the default must be re-checked before it is used. Lines were read on 2026-12-09.

| # | Default (not asked again) | Source |
|---|---|---|
| S1 | The agent never commits, pushes or opens a PR, even if asked; the user commits | `CLAUDE.md:9`; `always-follow-rules/git-and-commits.md` R-01; `implementation-brief.md:8` ("Git is the history; the user commits") |
| S2 | Only "yes" or "approved" is approval | `CLAUDE.md:11`; `design.md` D6 (line 45) |
| S3 | Zero assumptions; every claim cites `file:line` or output | `CLAUDE.md:10` |
| S4 | Task files in `/oneDriveWorkDir/<agent>-session-files/<task-name>/`; archive only by the script | `CLAUDE.md:66-67`; `PROMPT.md` R5-R9, R23 |
| S5 | test_tools is `/workspace/cgmalpha.test_tools`, read-only git, call-scoped `PATH`/`PYTHONPATH`; `/projects/cgmalpha.test_tools` is not used; classes are set only by the user | `CLAUDE.md:13`; `PROMPT.md` quick read and R14; `implementation-brief.md:10` |
| S6 | DF-task trigger is the data-foundation projects, their regression workflows, or DF code in `cgmde.everest-helm-apps/testset/`; unclear means ask | `design.md` D2 (line 26); `CLAUDE.md:73` |
| S7 | `linter-check`, `infra` and the CLS tmp-view report are not DF; project knowledge lives in `project-knowledge/`, no new train-agent item type | `design.md` D2 (line 26), D3 (line 31); `CLAUDE.md:74` |
| S8 | Rebaseline D4, that task only: skills were not edited; the bridge rule maps old paths to `/oneDriveWorkDir/<agent>-session-files/` | `design.md` D4 (line 36); `CLAUDE.md:69` |
| S9 | Registry: one entry per file or skill folder, bulk `--classify` | `design.md` D7 (line 49) |
| S10 | Start checks run on evn only, never EVP; Argo defaults to evn and namespace `auth`; a named workflow runs in the background with a 120 s cap | `CLAUDE.md:39-45`; `design.md` D8 (line 53); `always-follow-rules/tool-usage.md` R-10 (line 102) |
| S11 | Locked: `_NoSync/` (all), `/workspace/cgmalpha.test_tools`, `/projects/cgmalpha.test_tools`, `.env`, `.claude/settings.local.json`, `_brain/learnings-from-ticket-n-tasks/`, old archives (skill folders were locked in the rebaseline only) | `implementation-brief.md:21-22`; `CLAUDE.md:12-13`; skill folders: `implementation-brief.md:22` (decision D4 in `design.md:36`) |
| S12 | Every database statement goes through `validate_query` first; SELECT only | `CLAUDE.md:12`; `always-follow-rules/tool-usage.md` R-09 (line 90) |
| S13 | One Author, then one cold-start Critic that enumerates all 6 defect classes; the main agent applies the fixes; no second Critic | `.claude/hooks/spawn-protocol.txt` rules 2, 5; `agent-review-orchestration-playbook.md` Rules 2, 4, 6; `implementation-brief.md` Part B |
| S14 | Design is presented with the key point first, plain English; only non-default decisions are asked, each with a recommendation; reply "accept all" or "accept all except Dn: ..." | `design.md:3` |
| S15 | The commit-and-push hook blocks Bash text containing those words, so such test data goes in files | `design.md:77`; `implementation-brief.md:21` |
| S16 | Fix linter findings only in files the task created or changed; choose the leanest approach that meets every requirement | `coding-practices/must-follow-rules.md` R-21 (line 540); `always-follow-rules/tool-usage.md` R-07 (line 63) |
| S17 | A new rule is stored only after approval, with a drift-log row | `always-follow-rules/learning-from-gaps.md` R-02, R-03; `CLAUDE.md:21` |

## Asked every task (not defaults)

| Question | Why it stays per task | Source |
|---|---|---|
| Task name | Names the task folder | `CLAUDE.md:65` |
| "Do you want a backup before I change them?" | Asked every time; the rebaseline answer ("no backup for this task") applied to that task only | `CLAUDE.md:67`; `implementation-brief.md:8` |
| Copy or in place, major or minor, for any existing skill | R-08 requires the user's answer first; the 2026-11-23 drift row is the incident | `always-follow-rules/skill-development.md` R-08; `agent-drift-log.md` row 2026-11-23 |
| DF, project or core placement when unclear | Never guessed | `CLAUDE.md:73` ("If it is unclear whether a task is DF, ask") |
| Decisions Dn beyond the defaults | They are the task | `design.md:3` |
| Approval to store a new rule; registry update; class changes | Only "yes" or "approved" | `CLAUDE.md:11`; `learning-from-gaps.md` R-02 |
