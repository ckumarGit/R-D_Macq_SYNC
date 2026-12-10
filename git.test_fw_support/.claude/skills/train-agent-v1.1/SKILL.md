---
name: train-agent
description: "[v1.1] Turn key learnings from this session into approved updates to shared agent knowledge."
version: 1.1
author: Chai
status: incubating
---

# Train Agent v1.1

Before acting, load `/workspace/git.test_fw_support/.github/common-knowledge/train-agent/README.md`. It is the single procedure for Claude and GPT. This file only adds Claude notes.

## User intent

> "I want a skill to be part of both claude and gpt in /workspace/git.test_fw_support which will train the agent with the key knowledge from the current session when user trigge the skill. desing build an independend skill to train agent with current latest knowledge by presenting what will be added to agent knowledge and get approval from user before adding it and then add it to the right files in right sturcture."

## Claude notes

- Run the helper with Bash: `python3 /workspace/git.test_fw_support/.github/scripts/apply-approved-knowledge.py`.
- Use Write only for the scratch proposal under `/tmp/train-agent/`. Never use Write or Edit on the target knowledge files.
- After the dry run, show the numbered list and end the turn. Apply only after an explicit "approve <ids>".
- A `gap_rule` item must already be approved under `learning-from-gaps.md` R-02.
- Never run `git commit` or `git push` (CLAUDE.md absolute prohibition).
