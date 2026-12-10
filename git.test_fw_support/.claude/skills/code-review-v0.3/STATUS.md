# Status

Current version: 0.3
State: installed at /workspace/git.test_fw_support/.claude/skills/code-review-v0.3/

## What this version proves

- The skill boundary is clear: review only, no automatic fixing.
- The trigger phrases are defined.
- The output contract is defined: findings first, severity ordered, exact file lines.
- Rule loading from common-knowledge and consolidated checklist build are specified.
- CLI-driven historic evidence is preserved chronologically and separately from the findings report.
- Each CLI iteration records query or command structure, exact failures, recovery commands, and learned rules as durable subpoints; chat stays minimal.

## What is still missing

- Real review fixtures under `tests/`.
- One audit pass after using the skill on a real diff and its iteration-based CLI history.

## Changelog

- v0.2: added the historic CLI evidence contract and kept the review report separate from `cli.md`.
- v0.3: made CLI history append-only by iteration and moved detailed evidence from chat into durable subpoints.

## Recommended next move

- Add review fixtures under `tests/` and run another review pass against them.