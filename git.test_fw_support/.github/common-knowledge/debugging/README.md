# Debugging

Use this topic for shared debugging approach across projects.

## Shared debugging stance

- start from evidence, not guesses
- load project-local triage and project knowledge anchors before exploring broadly
- prefer the nearest code or workflow that directly controls the behavior
- separate observed facts from inferred explanation

Detailed debugging rules now live in `/workspace/git.test_fw_support/.github/common-knowledge/always-follow-rules/debugging.md`.

## Files

- `INDEX.md` - local entrypoint for debugging guidance in this folder
- `wf-failure-debug-process.md` - shared regression workflow-failure process, including last-full-pass lookup and targeted artifact download rules