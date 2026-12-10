# Git & commits rules — always-follow-rules

Rules for git operations, commits, pushes, and PR creation. Read this before any git action.

---

### R-01: Never commit, push or open a PR, even if asked   [CRITICAL]

**Rule:** Do not run `git commit`, `git push`, `gh pr create`, or any equivalent (aliases, scripts, `bash -c`, chained commands), even when CK asks. The user commits and pushes. Offer a diff or staging instead.

**Why:** Commits are user-visible and shared state. An agent commit at the wrong moment captures half-finished work or garbles history. Claude also blocks these commands with a PreToolUse hook in `.claude/settings.json`.

**How to apply:** When you finish a change, stop. Tell CK what changed, show `git status` or `git diff`, and list the files to commit. If CK asks you to commit or push, refuse, name this rule, and offer the diff or staging.

**Example:**
```
# Don't:
[Finishes editing 3 files]
[Runs git add + git commit + git push]

# Do:
[Finishes editing 3 files]
"Edits done in fileA, fileB, fileC. Files for you to commit: fileA, fileB, fileC."
```

---

### R-02: Never force-push to main / master   [CRITICAL]

**Rule:** Do NOT run `git push --force`, `git push -f`, or `git push --force-with-lease` to `main` or `master`.

**Why:** Force-pushing main rewrites shared history. The cost of a mistake is lost work for the team.

**How to apply:** Hard stop. The agent never pushes (R-01); if CK plans a force-push to `main` or `master`, warn about the risk.

---

### R-03: Never `--no-verify` / bypass hooks / skip signing   [CRITICAL]

**Rule:** Do NOT pass `--no-verify`, `--no-gpg-sign`, or any flag that skips hooks or signing.

**Why:** Hooks and signing exist because the team chose them. The failure is information that points at a real problem.

**How to apply:** Hook failed means read the failure, fix the issue and re-stage; the user commits normally.

---

### R-04: Prefer new commits over `--amend`   [STRONG]

**Rule:** When a change follows a commit, suggest that the user makes a new commit rather than `git commit --amend`. The agent runs neither (R-01).

**Why:** Amending rewrites history. A new commit is safer and leaves a clearer trail.

---

### R-05: Stage specific files, never `git add -A` / `git add .`   [STRONG]

**Rule:** Stage files by name. Do not use broad add commands when you have not first verified what they will sweep up.

**Why:** Bulk-add commands can silently include secrets, build artifacts, binaries, or unrelated config files.

**How to apply:** Run `git status` first, then `git add <specific files>`.

---

### R-06: Verify the committed state before saying a file "returns to committed"   [STRONG]

**Rule:** Before telling CK that an edit returns a tracked file to its committed state, check it with `git diff <file>` or `git show HEAD:<file>`.

**Why:** If the description is wrong, CK approves a change that differs from the one actually made.

**How to apply:** Any proposal that reverts or partly reverts a tracked file. After the edit, run `git diff <file>` and confirm it is empty.

**Example:** Removing the CGMDATAP-6131 index line from `memory/MEMORY.md` also removed the "## DF-Local Knowledge Sources" heading, which was already in the committed file. `git diff` showed the extra deletion, and the heading was restored.

---

## Deprecated

_(none yet)_