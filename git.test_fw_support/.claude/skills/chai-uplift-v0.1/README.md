# chai-uplift skill

Purpose: make an uplift of agent Chai repeatable, so the user is not asked the same questions again and the same review steps are followed every time.

## What it does

- Gives the phases and gates of an uplift: drift check, read and analyse, design with a recommended default per decision ("accept all" or "accept all except Dn: ..."), one Author sub-agent, one cold-start Critic sub-agent, fixes and verification by the main agent.
- Lists the questions that are never asked again and the ones asked every task.
- Lists the surfaces an uplift can touch, a verification checklist, and fill-in Author and Critic briefs.
- Ships a read-only script, `scripts/chai-drift-check.py`, that reports broken links, removed wording, skill version mismatches, test_tools sync and registry state, and common-knowledge files not reachable from `INDEX.md`.

## Where it lives

- Skill: `/workspace/git.test_fw_support/.claude/skills/chai-uplift-v0.1/`
- Tests: `/workspace/git.test_fw_support/.github/scripts/tests/test_chai_drift_check.py`
- Architecture: `docs/architecture.md`; defaults with sources: `docs/standing-defaults.md`

## How to trigger it

Claude: `Skill: chai-uplift` or "uplift agent Chai". The drift check alone:

```bash
python3 -I -B .claude/skills/chai-uplift-v0.1/scripts/chai-drift-check.py --limit 0
```

Add `--no-fetch` to skip `git fetch` in test_tools. Exit 0 means no finding, 1 means findings, 2 means the script could not run.

## Exemptions for removed wording

Only through `scripts/drift-allowlist.txt`, one line each: `<repo-relative path> | <phrase> | <reason>`. All three fields are required, the phrase must be in `scripts/removed-wording.txt`, and an entry that matches nothing is reported.

## Limits

- Copilot use is not verified; the skill is written for Claude.
- Index coverage follows links, backtick paths and bare `.md` names inside index files; it does not prove a file is described well.
- No tests exist for the skill text itself; the script has unit tests.
