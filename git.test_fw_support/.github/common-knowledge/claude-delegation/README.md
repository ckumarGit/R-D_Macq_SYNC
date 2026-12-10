# GPT-to-Claude Delegation

Use this topic when GPT is considering delegating part of a task to a local Claude CLI session.

This is the shared source of truth for GPT-to-Claude delegation in the chai workspace.

## Core rule

- Delegate to Claude only when GPT cannot complete the task correctly with the tools and capabilities already available in the current session.
- Keep as much work as possible in the current GPT session. Delegate only the gap that GPT cannot perform directly.
- Long delegation is the only allowed Claude pattern in the chai workspace.
- Do not use any short one-shot Claude path in normal flow.

## Session ownership rule

- Each GPT agent owns at most one Claude long session at a time.
- If the runtime supports an automatic agent-start hook, start or resume that agent-owned Claude session at agent start.
- If no automatic agent-start hook exists, create or resume the agent-owned Claude session on the first Claude-needed step and reuse it for the rest of that agent lifecycle.
- Store the active Claude session id and current budget state in the matching `/oneDriveWorkDir/<agent>-session-files/` area so later turns resume the same session instead of creating a new one.
- Later delegated turns for that agent must use `--resume <same-id>` until the session is closed or stopped by budget.

## Common examples

- Jira write work when the current runtime has Jira read access but not Jira write access.
- Other tool-limited or permission-limited tasks where GPT can prepare the payload and validation, but cannot execute the final step directly.

## Pre-delegation checklist

Before starting or resuming a Claude session, the agent must do all of the following:

1. Verify that direct GPT execution is not sufficient.
2. Complete the discovery, drafting, and payload preparation work in the current session first.
3. Do a short risk analysis for the delegated step.
4. Identify at least one validation check that can prove whether Claude did the job correctly.
5. Read `huddle-lessons.md` before launching Claude so the same known mistake is not repeated.
6. Read `driftcatcher.md` before launching long delegation so prompt drift, review-loop drift, and preventable process mistakes from earlier runs are not repeated.
7. Reuse the agent-owned Claude session id if one already exists.
8. Use the current approved budget cap for that session. Default to `25` USD for one day when no user-approved override exists.

## Canonical launcher

- `/cmd/startclaudelongdelegation`
- Purpose: stable internal entrypoint for Claude work in chai. It preserves one overall Claude session across separate print-mode invocations.
- Budget behavior: injects `--max-budget-usd 25` only when the caller did not already supply a budget flag.
- Mode constraint: this launcher is designed for `--print` / `-p` flows because the long-delegation contract depends on print-mode session continuity and cost capture.
- Session constraint: requires either `--session-id` on the first turn or `--resume` on later turns.
- Any old short-delegation wrapper is deprecated and blocked in normal flow.

Wrapper content:

```bash
#!/usr/bin/env bash
set -euo pipefail

has_budget=false
has_print=false
has_session=false

for arg in "$@"; do
  case "$arg" in
    --max-budget-usd|--max-budget-usd=*)
      has_budget=true
      ;;
    -p|--print)
      has_print=true
      ;;
    --session-id|--session-id=*|--resume|--resume=*)
      has_session=true
      ;;
  esac
done

if ! $has_print; then
  echo "startclaudelongdelegation requires --print or -p because long delegation relies on print-mode session continuity and budget tracking." >&2
  exit 2
fi

if ! $has_session; then
  echo "startclaudelongdelegation requires --session-id on the first turn or --resume on later turns so the same Claude long session is reused." >&2
  exit 2
fi

if $has_budget; then
  exec claude --dangerously-skip-permissions "$@"
else
  exec claude --dangerously-skip-permissions --max-budget-usd 25 "$@"
fi
```

## Launcher precedence

1. Use `/cmd/startclaudelongdelegation` for all Claude work in normal flow.
2. Use `/cmd/startclaudedanger` only as a last-resort compatibility fallback when the long launcher is missing or broken.
3. Use a raw `claude ...` invocation only when the internal launchers are missing or broken, state the reason, and still follow the same long-session contract if the CLI supports it.

## Long delegation mode

Use long delegation for any Claude task.

Typical flow:

1. prepare or edit work locally
2. send that result to Claude for review
3. apply Claude feedback
4. send the revised state back to Claude in the same overall review track
5. repeat until Claude approves or the assigned budget is exhausted

### Proven continuity model

The supported continuity model is session continuity across separate Claude print-mode invocations.

Rules:

1. First turn: launch Claude with `--session-id <uuid>`.
2. Later turns: launch Claude with `--resume <same-uuid>`.
3. Keep each review turn in print mode.
4. Prefer `--output-format json` so cost and result data can be logged reliably.

This mode preserves one overall Claude review track. It does not prove that Claude stays alive as a background daemon between calls.

### Launch contract

`/cmd/startclaudelongdelegation` is intended for print-mode runs.

Expected usage shape:

```bash
/cmd/startclaudelongdelegation --session-id <uuid> -p "<prompt>" --output-format json
/cmd/startclaudelongdelegation --resume <same-uuid> -p "<follow-up>" --output-format json
```

### GPT loop contract

Before launching or resuming long delegation, GPT should:

1. finish discovery and local preparation first
2. identify the specific validation check for the delegated work
3. read both `huddle-lessons.md` and `driftcatcher.md` and incorporate the relevant lessons into the launch prompt and loop plan
4. ask Claude to return only:
  - `APPROVED`, or
  - concrete findings with exact file paths and exact fixes

After each Claude review turn, GPT should classify feedback as:

1. actionable fix
2. observed drift
3. environment blocker
4. suggestion only

Then GPT should apply the necessary local changes and resume the same Claude session id for the next review turn.

### Budget stop and extension rule

If the approved budget cap is exhausted before approval, GPT must stop the long-delegation loop and present the user with:

1. `Completed work:` what is already done and validated
2. `Remaining work:` what is still unresolved
3. `Unresolved Claude findings:` the exact findings still blocking approval
4. `Drift or blocker summary:` what drift, misunderstanding, or environment issue caused the stop
5. `Prevention plan:` what should change in the next round to avoid repeating the same drift
6. `Next delegation step:` the exact next Claude resume prompt or local change sequence to continue from

After that summary, GPT must get explicit user signoff before any budget extension or fresh Claude run. No auto-extension is allowed.

## Budget rules

- Default budget cap for an agent-owned Claude long session is `25` USD.
- Treat that cap as the one-day default unless the user explicitly approves a different amount.
- Never auto-extend a Claude budget.
- Any increase above the current approved cap requires explicit user approval.
- Prefer `-p` for deterministic delegated steps.
- Pass `--max-budget-usd` on every delegated Claude session when the CLI mode supports it.
- Add a sensible buffer. Avoid budgets that are likely to fail mid-run and force a second attempt.
- There is no separate short-write budget path in normal flow. Jira writes use the same long-session policy.

## Output and cost capture

- When cost tracking is needed, prefer `-p --output-format json` so the session returns structured fields including `total_cost_usd`.
- Verified fact: Claude JSON output in this environment includes `total_cost_usd`.
- Claude also supports `/cost`, but it is only useful when asked inside the same Claude session whose spend you want to inspect.
- Do not launch a separate Claude session just to ask `/cost` for a previous delegated job. That reports the cost of the new `/cost` session, not the earlier delegated work.
- Ask Claude to return only the result needed for the user task.
- If the delegated session completes and returns `total_cost_usd`, record that actual value in the cost log.
- If the delegation pattern keeps the same Claude session alive until the end, ask `/cost` before exit and record that value.
- If the session fails after reaching the assigned budget and no actual spend is available, record the assigned budget as the used cost and treat the stop as budget exhaustion.
- If the session crashes for a known non-budget reason that disproves budget exhaustion, record the used cost as a pro-rata estimate based on elapsed runtime and say clearly that it is an estimate rather than an exact value.
- If the session does not return structured cost data, say so explicitly before claiming that the cost log was updated.

## Validation after delegation

- Run the planned validation immediately after the delegated step.
- Prefer the narrowest check that proves the delegated action actually happened.
- Examples:
  - Jira update: fetch the issue or verify the link after the write.
  - File edit: read the touched file or run a targeted test.
  - Command execution: verify the expected artifact, status, or output.

## Jira-specific guidance

When the task is Jira-related:

1. Use the Atlassian MCP tools first for Jira read operations.
2. If Jira write MCP is available in the current runtime, draft first, get approval, and write directly from GPT.
3. If Jira write MCP is not available but a local Claude launcher is available, keep the read work and drafting in GPT and delegate only the final write step through the same agent-owned Claude long session.
4. Before the delegated write, confirm the final action and payload with the user exactly as you would for a direct Jira write.
5. After success, state that the write was executed through Claude because the current GPT session only had Jira read access.
6. Only say posting is unavailable when both Jira write MCP and a usable local Claude launcher are unavailable.

Jira payload hygiene:

- Reuse an existing confirmed draft when one already exists instead of redrafting.
- Pass only the confirmed Jira payload and the minimum required context.
- If assignee, priority, labels, or similar optional fields are blank, omit them rather than letting defaults be applied accidentally.
- If the confirmed assignee is blank, treat `unassigned` as the required final state and verify it after the write.
- If Jira auto-assigned despite a confirmed blank assignee, report the mismatch and treat clearing the assignee as required follow-up.
- Preserve Jira description structure with bold section headings and normal bullets.
- Do not add empty spacer lines before Jira bullet lists.

## Required logs in this folder

- Read [huddle-lessons.md](./huddle-lessons.md) before launching Claude.
- Read [driftcatcher.md](./driftcatcher.md) before any long-delegation review loop.
- Update [huddle-lessons.md](./huddle-lessons.md) when a delegation session teaches something reusable.
- Update [cost-log.md](./cost-log.md) after every delegated Claude session when cost data is available or inferable from the budget-stop rule.
- Update [driftcatcher.md](./driftcatcher.md) when Claude identifies reusable review drift such as requirement drift, scope drift, prompt drift, or loop inefficiency.

## Known verified facts in this environment

- Claude print mode preserves one overall delegation track across separate invocations when the first run uses `--session-id` and later runs use `--resume <same-id>`.
- `claude -p --output-format json` returns `total_cost_usd` in this environment.
- `claude -p "/cost"` works, but only reports the cost of that current `/cost` session.
- `/cmd/startclaudelongdelegation` now enforces print mode and session continuity arguments before launching Claude.
- A warning was observed during delegated execution: `.claude/settings.json` contains a permission rule using `Glob(**)`, but file permission checks require `Read(**)` style rules.

## Source

Use this file as the shared GPT-facing source of truth for Claude delegation in the chai workspace.