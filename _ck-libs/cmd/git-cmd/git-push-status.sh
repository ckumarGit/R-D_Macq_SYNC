#!/usr/bin/env bash
# Shows the current branch, local HEAD, and remote HEAD, then reports whether
# the current local commit is already contained in `origin/<current-branch>`.
# Use this as a read-only push status check before or after a force-push.
#
# Commands used:
#   git branch --show-current                            # current branch name
#   git log --oneline -1 HEAD, origin/<branch>           # local and remote last commit
#   git show-ref --verify                                # check the remote branch exists
#   git merge-base --is-ancestor HEAD origin/<branch>    # is HEAD already pushed

(
set -euo pipefail

remote_name="origin"
branch_name="$(git branch --show-current)"

if [[ -z "$branch_name" ]]; then
    echo "Not on a branch. Aborting."
    return 1 2>/dev/null || exit 1
fi

echo "Branch: $branch_name"
echo

echo "Local last commit:"
git log --oneline -1 HEAD
echo

if git show-ref --verify --quiet "refs/remotes/$remote_name/$branch_name"; then
    echo "Remote last commit:"
    git log --oneline -1 "$remote_name/$branch_name"
    echo
else
    echo "Remote branch $remote_name/$branch_name does not exist."
    echo
    echo "Result: current branch has not been pushed to that remote branch yet."
    return 0 2>/dev/null || exit 0
fi

if git merge-base --is-ancestor HEAD "$remote_name/$branch_name"; then
    echo "Result: current local HEAD is pushed to $remote_name/$branch_name"
else
    echo "Result: current local HEAD is NOT pushed to $remote_name/$branch_name"
fi
)


