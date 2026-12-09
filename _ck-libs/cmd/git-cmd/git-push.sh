#!/usr/bin/env bash
# Force-pushes the currently checked out branch to the same branch name on
# `origin` without pushing tags. Use this after a local hard reset or history
# rewrite when you want the remote branch to match the current local branch.
#
# Commands used:
#   git branch --show-current                                         # current branch name
#   rm -f <hooks>/<hook>                                              # drop stale Git LFS hooks when git-lfs is missing
#   git push --force-with-lease --no-follow-tags -u origin HEAD:<branch>   # force-push without tags

(
set -euo pipefail

branch_name="$(git branch --show-current)"

if [[ -z "$branch_name" ]]; then
    echo "Not on a branch. Aborting."
    return 1 2>/dev/null || exit 1
fi

# Stale Git LFS hooks block the push with "git-lfs not found" when git-lfs
# isn't installed. Nothing in this repo is actually LFS-tracked, so remove
# them if present instead of failing.
if ! command -v git-lfs >/dev/null 2>&1; then
    hooks_dir="$(git rev-parse --git-path hooks)"
    for hook in pre-push post-checkout post-commit post-merge; do
        if [[ -f "$hooks_dir/$hook" ]] && grep -q "git lfs" "$hooks_dir/$hook" 2>/dev/null; then
            rm -f "$hooks_dir/$hook"
        fi
    done
fi

echo "Pushing branch: $branch_name"
git push --force-with-lease --no-follow-tags -u origin "HEAD:$branch_name"
)