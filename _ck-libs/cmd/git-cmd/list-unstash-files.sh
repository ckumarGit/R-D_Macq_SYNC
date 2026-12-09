#!/usr/bin/env bash
# Lists changed and untracked files (git status --short) and optionally stashes some.
# Usage:
## ./list-unstash-files.sh
## Pick files by number (2, 1 3 5-8, 1,4), a for all, or Enter/q to quit without stashing.
# Paths are shown relative to the repo root.
# Commands used:
#   git status --porcelain=v1 -z --untracked-files=all    # list changed and untracked files
#   git stash push --include-untracked [-- <paths>]       # stash all or the picked files

set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/select-files.lib.sh"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: not inside a git repository." >&2
    exit 1
fi
cd "$(git rev-parse --show-toplevel)"

labels=()
paths=()
orig_paths=()
while IFS= read -r -d '' record; do
    status="${record:0:2}"
    path="${record:3}"
    orig=""
    if [[ "$status" == R* || "$status" == C* ]]; then
        IFS= read -r -d '' orig
        labels+=("$status $orig -> $path")
    else
        labels+=("$status $path")
    fi
    paths+=("$path")
    orig_paths+=("$orig")
done < <(git status --porcelain=v1 -z --untracked-files=all)

if [[ "${#paths[@]}" -eq 0 ]]; then
    echo "No unstashed files found."
    exit 0
fi

print_numbered "${labels[@]}"
echo
pick_items "${#paths[@]}" "Stash which files? (2, 1 3 5-8, a = all, Enter = quit): " || exit 0

if [[ "${#PICKED[@]}" -eq "${#paths[@]}" ]]; then
    git stash push --include-untracked
else
    pathspecs=()
    for index in "${PICKED[@]}"; do
        pathspecs+=("${paths[$index]}")
        # Renames need both the new and the old path in the pathspec.
        [[ -n "${orig_paths[$index]}" ]] && pathspecs+=("${orig_paths[$index]}")
    done
    git stash push --include-untracked -- "${pathspecs[@]}"
fi
echo "Stashed ${#PICKED[@]} file(s). Restore with: git stash pop"