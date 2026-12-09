#!/usr/bin/env bash

# Stashes tracked and untracked local changes, if any, with an auto-generated
# message and then switches to the requested local branch.
# Use this when you want to change branches without first cleaning the worktree.
#
# Commands used:
#   git status --short --untracked-files=all              # check for local changes
#   git stash push --include-untracked --message <msg>    # stash them with an auto message
#   git switch <branch>                                   # switch to the target branch

set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "Usage: $0 <branch-name>" >&2
    exit 1
fi

target_branch="$1"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: not inside a git repository." >&2
    exit 1
fi

if ! git rev-parse --verify "$target_branch" >/dev/null 2>&1; then
    echo "Error: branch '$target_branch' does not exist locally." >&2
    exit 1
fi

current_branch="$(git branch --show-current)"
status_output="$(git status --short --untracked-files=all)"

if [[ -n "$status_output" ]]; then
    stash_message="auto-stash before switching from ${current_branch:-detached-head} to ${target_branch}"
    git stash push --include-untracked --message "$stash_message" >/dev/null
    echo "Stashed local changes: $stash_message"
else
    echo "No unstashed files found."
fi

git switch "$target_branch"