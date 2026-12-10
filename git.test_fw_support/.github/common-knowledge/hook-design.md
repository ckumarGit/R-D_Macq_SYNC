# Hook Design

Hooks provide deterministic lifecycle automation. Use them for checks that
must run at a fixed point, not for static project guidance that belongs in
Markdown instructions.

## Choose the event

- `SessionStart`: lightweight setup, context reporting, or environment checks.
- `UserPromptSubmit`: prompt validation or narrowly scoped context injection.
- `PreToolUse`: block, ask about, or validate an operation before it runs.
- `PostToolUse`: report results or run a non-blocking follow-up after success.
- `FileChanged`: react to file changes regardless of which process made them.
- `PreCompact`: save essential state before context compaction.
- `Stop` or `TaskCompleted`: enforce completion checks only when the check is
  fast, deterministic, and unlikely to create a loop.
- `SubagentStart` and `SubagentStop`: observe or initialize child-agent work.

Use the narrowest event that controls the behavior. A post-action hook cannot
prevent the action; a session hook is the wrong place for a per-file check.

## Input and output

- Hooks receive raw JSON on standard input. Read the documented event fields
  instead of parsing transcripts when a direct field exists.
- Claude and VS Code may use different tool names and field casing. Claude may
  report `Write`, `Edit`, and `file_path`; VS Code may report different tool
  names and `filePath`. These VS Code shapes are not yet confirmed in this
  workspace; verify them against the current VS Code Copilot hook reference
  before shipping a cross-harness script. Otherwise, scope the script to one
  harness.
- Command matching is string-based. Do not describe a regular-expression check
  as shell parsing or an AST. Aliases, shell functions, substitutions, and
  command chains can defeat naive matching.
- Keep structured JSON output on stdout. Send diagnostics to stderr.
- Use exit code `2` only when the event is intended to block and the harness
  supports blocking for that event. Otherwise return success and context.
- For non-blocking telemetry or context hooks, exit `0` on the normal path. A
  different non-zero exit may be reported as a hook error even when it does not
  block the event, so use it only when an alert is intended.

## Reliability

- Choose fail-closed for security or data-loss prevention gates.
- Choose fail-open for telemetry and best-effort context enrichment.
- Set a short timeout appropriate to the event. Never make every prompt wait
  on a slow network or full test suite.
- Make hooks idempotent. Repeated execution must not duplicate lines, hooks,
  telemetry records, or generated files.
- Guard against recursion when a hook writes a file or invokes a tool that can
  trigger the same hook again.
- Make shared logs append-safe and use agent-specific files when concurrent
  sessions can write at the same time.
- Never put credentials in hook configuration or log raw tool input when it may
  contain secrets.

## Placement and testing

- Keep Claude runtime hooks in `.claude/hooks/` and Claude hook registration in
  `.claude/settings.json` or `.claude/settings.local.json`.
- Keep Copilot/VS Code hook registration in `.github/hooks/*.json`.
- Keep validation scripts in `.github/scripts/` or a dedicated `tools/`
  directory, not in `common-knowledge/`.
- Test each hook with representative stdin payloads, including malformed input,
  empty fields, command chains, concurrent invocation, timeout, and the intended
  allow/block result.
- Review hook behavior in the harness diagnostics after registration. A typo in
  a hook path or event name can leave enforcement inactive.
