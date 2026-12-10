---
name: chai-uplift
description: "[v0.1] Run a repeatable uplift of agent Chai: drift check, design with defaults, one Author, one cold Critic, verify."
version: 0.1
author: Chai
status: incubating
---

# Chai uplift v0.1

Procedure for changing how agent Chai itself works (instructions, shared knowledge, hooks, scripts, registry). It holds no repo facts: read the live files and run the drift check. Sources of every standing default are in `docs/standing-defaults.md`; the flow is in `docs/architecture.md`.

## Use this skill when

- The user asks to uplift, rebaseline or restructure agent Chai, or to change several Chai surfaces (list below) in one task.
- Not for a single-file knowledge fix: use `train-agent`.

## Questions: never asked again

These are settled. State them as facts in the design, do not ask:

- No commit, push or PR by the agent, even if asked; the user commits.
- Approval means "yes" or "approved" only.
- Task files live in `/oneDriveWorkDir/<agent>-session-files/<task-name>/`; archives only through `.github/scripts/archive-task-folder.py`.
- test_tools: `/workspace/cgmalpha.test_tools` only, read-only git, classes set only by the user, a call into its code gets `PATH`/`PYTHONPATH` for that call only.
- DF-task trigger, project-knowledge placement, and "linter-check, infra, CLS tmp-view are not DF".
- Existing skills: ask question 3 (R-08) before any edit; the bridge rule in `CLAUDE.md` covers old paths.
- Registry: one entry per file or skill folder, bulk `--classify`.
- Start checks and Argo calls default to evn and namespace `auth`; a named workflow runs in the background, 120 s cap.
- Locked areas stay untouched (see Hard limits). One Author, one cold Critic, no second Critic.

## Questions: asked every task

Ask each as its own message, one question per message (`brainstorming.md` R-01):

1. Task name (lowercase slug, or `<TICKET-ID>_<short-name>`), then "Do you want a backup before I change them?" (`CLAUDE.md`). On "yes" only the archive script archives.
2. Which surfaces are in scope (list below) and the goal in the user's words.
3. For any existing skill the user wants changed: copy or in place, and major or minor, with current and proposed version (`skill-development.md` R-08). Do not edit it before the answer.
4. Where new knowledge goes when DF, project or core is unclear (ask; never guess).
5. Every decision Dn in the design that is not a standing default.
6. Approval before storing any new rule (`learning-from-gaps.md` R-02) and before `--update-registry`; classes only on the user's instruction.

## Phases and gates

Stop at each gate. Zero assumptions: every claim cites `file:line` or command output; re-read a file before citing it.

**Phase 0 - Drift check.** Run `python3 -I -B .claude/skills/chai-uplift-v0.1/scripts/chai-drift-check.py` (add `--limit 0` for all findings). Show the result unchanged. It checks links, removed wording, skill versions, test_tools sync and registry, index coverage. It writes nothing. Findings in files outside the task are reported, not fixed (`must-follow-rules.md` R-21). Ask the task-name and backup questions. Gate 0.

**Phase 1 - Read and analyse.** Read the surfaces in scope and the rules they fall under: `always-follow-rules/INDEX-of-rules.md`, `learning-from-gaps.md` routing, `coding-practices/INDEX.md` Step 0 for any code. Latest drift-log rows. List what exists, what is missing, what conflicts, with `file:line`. Gate 1: questions that block design (one at a time).

**Phase 2 - Design.** Write `design.md` in the task folder: key point first, plain English, short. Present only the decisions that are not standing defaults, as `D1..Dn`, each with options, a recommended default and why. End with: reply "accept all" or "accept all except Dn: <change>". Everything else uses the default and goes to an appendix. Gate 2: the reply. Nothing is edited before it.

**Phase 3 - Implement (ONE Author).** Spawn one Author sub-agent with the Author template below filled in. The Author keeps `implementation-status.md` in the task folder, stops and lists an item when evidence is missing, and reports per item.

**Phase 4 - Review (ONE cold-start Critic).** Spawn one Critic with the Critic template below filled in. It gets the working tree, the approved design and the 6 defect classes, not the Author's narrative, and reads no `project_knowledge/` or memory files.

**Phase 5 - Fix, verify, report.** The main agent applies the Critic's fixes itself, runs the checklist below, and reports. No second Critic (`.claude/hooks/spawn-protocol.txt`, `/oneDriveWorkDir/todo/agent-review-orchestration-playbook.md`). Present the Critic verdict with the result.

## Surfaces an uplift can touch

- `CLAUDE.md` (never links Copilot-only text) and `.github/copilot-instructions.md`
- `.github/common-knowledge/` indexes (`INDEX.md`, folder `INDEX.md` or `README.md`, `always-follow-rules/INDEX-of-rules.md`) and rule files
- `.github/common-knowledge/test-tools-registry/` (`registry.json`, `README.md`)
- hooks: `.claude/hooks/*.txt`, `.github/hooks/*.json`, `.claude/commands/`
- `.claude/settings.json` (never `settings.local.json`)
- scripts and tests: `.github/scripts/`, `.github/scripts/tests/`
- `.github/common-knowledge/agent-drift-log.md`
- train-agent routes: `train-agent/README.md` Placement, `apply-approved-knowledge.py` allowed targets
- `_brain/storage-map.md` and `operating-flow.md`, only when the flow or layout changes

## Hard limits

Never change `_NoSync/` (all), `/workspace/cgmalpha.test_tools`, `/projects/cgmalpha.test_tools`, `.env`, `.claude/settings.local.json`, `_brain/learnings-from-ticket-n-tasks/`, other skills, old archives. Never print secrets. A Bash command whose text contains the commit or push words is blocked by the hook, so keep such test data in files.

## Verification checklist (Phase 5)

1. `python3 -m unittest discover -s .github/scripts/tests -p 'test_*.py'` passes; report the count.
2. Drift check rerun: no new findings caused by this task; remaining ones listed as out of scope.
3. Validator with a payload (bare run exits 0 without checking): `printf '{"tool_name":"Write","tool_input":{"file_path":"<changed file under .github/common-knowledge/>"}}' | timeout 300 python3 .github/scripts/validate-common-knowledge.py`.
4. Hooks or `settings.json` touched: valid JSON, exit 0, within the timeout, second run identical (`hook-design.md`).
5. `python3 -I -B .github/scripts/chai-session-start.py --text` lists every skill on disk.
6. Counts, line references and versions stated in changed docs re-derived on disk.
7. `git status` shows only planned files; locked paths byte-identical (sha256 before and after).
8. Critic verdict recorded; the files the user must commit are listed.

## Author brief template

Fill every `{BLANK}`; leave none.

```text
You are the AUTHOR for task `{TASK_NAME}` in /workspace/git.test_fw_support. Task folder: {TASK_FOLDER}.
Goal: {GOAL}. Approved decisions: {DECISIONS_ACCEPTED_AND_CHANGES}. Standing defaults: docs/standing-defaults.md of this skill.
Read first, fully: {APPROVED_DESIGN_AND_INPUT_FILES}. Zero assumptions; re-read before citing file:line.
Surfaces in scope: {SURFACES}. Steps in order, each ends with its tests passing: {STEPS}.
Hard limits: never run the commit or push commands (avoid those words in Bash text); locked: {LOCKED_LIST};
never read or print .env or secrets; Step 0 classification before code; scripts stdlib only with unittest.
Keep {TASK_FOLDER}/implementation-status.md (step, files, tests, open issues). If evidence is missing, stop that item and list it.
Report: per item files, test counts and real output, deviations with reasons, unverified items, files to commit.
```

## Critic brief template

Cold start. Do not pass the Author's narrative.

```text
You are an unbiased CRITIC for task `{TASK_NAME}`. Inputs: git status and git diff of /workspace/git.test_fw_support,
untracked files, {APPROVED_DESIGN}, and on-disk state you verify with real tool calls (grep -c, ls, sha256sum, test runs).
Read no project_knowledge/ or memory files. Do not modify any file. Never run the commit or push commands. Do not read .env. The main agent applies the fixes; no second Critic.
Report in this order:
1. Defect-class coverage, one paragraph per class, citing what was checked, passed, failed:
   (1) arithmetic and count consistency; (2) cross-file and cross-section consistency (claim in one file matches the others);
   (3) diagram and narrative integrity (Mermaid nodes, arrows, labels, stale meaning after edits);
   (4) rule-compliance completeness (every applicable CRITICAL and STRONG rule; locked paths unchanged);
   (5) escape-hatch language ("should", "if any", "best-effort", "except" in rules; scripts swallowing failures);
   (6) trailing-20% coverage of every long changed file.
2. Numeric verification: every number in the report and changed docs re-derived on disk.
3. Rule matrix: requirement -> file or test -> pass or fail.
4. Trailing-20% audit.
5. Verdict APPROVE, APPROVE-WITH-NOTES or REJECT, with at most 3 ordered fixes.
Also check: {EXTRA_CHECKS}.
```

## Report

Per item: files changed, tests with counts, deviations with reasons, unverified items, out-of-scope findings. No file bodies.
