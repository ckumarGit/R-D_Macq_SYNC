# Local Git Repos

Learnings for diagnosing and fixing local Git clones.

## Case-only branch name clashes (macOS)

- `cannot lock ref ... File exists` together with `You're on a case-insensitive filesystem` means the remote has branch names that differ only by case. It is not damage: lock cleanup, cache rebuilds and a fresh clone do not fix it. Fix by skipping those names with negative refspecs (`^refs/heads/<name>`). Folder names that differ only by case (`Feature/` vs `feature/`) also make `fetch --prune` delete and re-add many branches; that is noise.
  Evidence: cgmde.everest-helm-apps fetch logs and repair runs, 2026-10-15.
  Applies to: macOS clones; Git 2.29+ for negative refspecs.
  Verified: 2026-10-15

## Stale commit-graph

- `failed to parse commit <sha> ... for commit-graph` with clean connectivity means the commit-graph lists commits that are gone. Move `.git/objects/info/commit-graph*` aside; Git works without it.
  Evidence: fsck clean after quarantining commit-graphs, 2026-10-15.
  Applies to: clones that lost pack files.
  Verified: 2026-10-15

## Repair tool

- How do I fix a broken local clone? Run `/cmd/git-cmd/git-repo-repair.sh --dry-run` inside the repo, then run it and choose 1 (repair in place) or 2 (fresh clone; old folder is renamed, not deleted). Classify a fetch failure from its output before repairing; retrying a deterministic error wastes time.
  Evidence: repair and fresh-clone runs on cgmde.everest-helm-apps, 2026-10-15.
  Applies to: bash 3.2+, macOS and Linux.
  Verified: 2026-10-15

## Reftable repositories

- `git status` fails with `fatal: unknown repository extension found: refstorage` in a clone whose `.git/config` has `[extensions] refstorage = reftable`. The installed Git does not know that ref storage format. Use a Git that supports reftable, or read the repository with file tools until then (which Git version supports it was not checked).
  Evidence: `git --version` printed 2.39.5; in `/workspace/cgmde.everest-helm-apps`, `git status --short` printed the error and `.git/config` showed `refstorage = reftable`, 2026-11-16.
  Applies to: the chai workspace container, Git 2.39.5, cgmde.everest-helm-apps.
  Verified: 2026-11-16
