#!/usr/bin/env bash
# Fetches origin's default branch or a named branch, then confirms before resetting the current branch.
# Usage:
## ./git-reset-to-origin.sh [branch-name]
# Commands used:
#   git rev-parse --is-inside-work-tree                 # confirm the current directory is in a repository
#   git remote get-url origin                           # confirm origin exists
#   git symbolic-ref --quiet --short HEAD               # identify the current branch
#   git ls-remote --symref origin HEAD                  # find origin's default branch
#   awk                                                # read the default branch from ls-remote output
#   git check-ref-format <branch-ref>                   # validate the selected branch name
#   git fetch --no-tags origin <branch-ref>             # fetch only the selected branch into FETCH_HEAD
#   git rev-parse --verify FETCH_HEAD^{commit}          # resolve the fetched commit
#   git reset --hard FETCH_HEAD                         # reset the current branch after confirmation
#   cat                                                # print the usage text
#   basename "$0"                                      # print the script name in usage output

set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") [branch-name]

Without a branch name, uses origin's advertised default branch.
Fetches only the selected branch, then asks before hard-resetting the current branch.
This is a reset, not a rebase. Tracked local changes will be discarded, and local
commits not included in the target will no longer be on the current branch.
EOF
}

if [[ $# -gt 1 ]]; then
    usage >&2
    exit 2
fi

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    usage
    exit 0
fi

if [[ "${1:-}" == -* ]]; then
    printf 'Error: unknown option: %s\n' "$1" >&2
    usage >&2
    exit 2
fi

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    printf 'Error: run this script from inside a Git working tree.\n' >&2
    exit 1
fi

if ! git remote get-url origin >/dev/null 2>&1; then
    printf 'Error: this repository has no origin remote.\n' >&2
    exit 1
fi

if ! current_branch="$(git symbolic-ref --quiet --short HEAD)"; then
    printf 'Error: the current checkout is detached; switch to a branch first.\n' >&2
    exit 1
fi

target_branch="${1:-}"
if [[ -z "$target_branch" ]]; then
    if ! remote_head="$(git ls-remote --symref origin HEAD)"; then
        printf 'Error: could not read origin default branch.\n' >&2
        exit 1
    fi

    default_ref="$(printf '%s\n' "$remote_head" | awk '$1 == "ref:" && $3 == "HEAD" { print $2; exit }')"
    case "$default_ref" in
        refs/heads/*) target_branch="${default_ref#refs/heads/}" ;;
        *)
            printf 'Error: origin did not advertise a default branch.\n' >&2
            exit 1
            ;;
    esac
fi

remote_ref="refs/heads/$target_branch"
if ! git check-ref-format "$remote_ref"; then
    printf 'Error: invalid branch name: %s\n' "$target_branch" >&2
    exit 2
fi

printf 'Fetching origin/%s...\n' "$target_branch"
if ! git fetch --no-tags origin "$remote_ref"; then
    printf 'Error: could not fetch origin/%s.\n' "$target_branch" >&2
    exit 1
fi

if ! target_commit="$(git rev-parse --verify 'FETCH_HEAD^{commit}')"; then
    printf 'Error: FETCH_HEAD does not point to a commit.\n' >&2
    exit 1
fi

printf '\nCurrent branch: %s\n' "$current_branch"
printf 'Target:         origin/%s (%s)\n' "$target_branch" "${target_commit:0:12}"
printf '\nThis will hard-reset the current branch to the target above. This is not a rebase.\n'
printf 'Staged and unstaged tracked changes will be discarded. Local commits not in the\n'
printf 'target will no longer be on this branch. Untracked files will remain.\n'
printf 'Type RESET to continue: '
IFS= read -r confirmation || confirmation=""

if [[ "$confirmation" != "RESET" ]]; then
    printf 'Cancelled. The current branch was not reset.\n'
    exit 0
fi

git reset --hard FETCH_HEAD
printf 'Reset complete: %s now points to origin/%s.\n' "$current_branch" "$target_branch"