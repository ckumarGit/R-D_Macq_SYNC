#!/usr/bin/env bash
# Lists untracked (not ignored) files under the current directory and optionally deletes some.
# Usage:
## ./list-untracked-files.sh
## Pick files by number (2, 1 3 5-8, 1,4), a for all, or Enter/q to quit without deleting.
# Commands used:
#   git ls-files -z --others --exclude-standard   # list untracked, not-ignored files
#   rm -f -- <files>                              # delete the picked files

set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/select-files.lib.sh"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: not inside a git repository." >&2
    exit 1
fi

files=()
while IFS= read -r -d '' file; do
    files+=("$file")
done < <(git ls-files -z --others --exclude-standard)

if [[ "${#files[@]}" -eq 0 ]]; then
    echo "No untracked files found."
    exit 0
fi

print_numbered "${files[@]}"
echo
pick_items "${#files[@]}" "Delete which files? (2, 1 3 5-8, a = all, Enter = quit): " || exit 0

selected=()
for index in "${PICKED[@]}"; do
    selected+=("${files[$index]}")
done

echo "Files to delete:"
printf '  %s\n' "${selected[@]}"
if ! confirm "Delete ${#selected[@]} file(s)? This cannot be undone."; then
    echo "Nothing deleted."
    exit 0
fi

rm -f -- "${selected[@]}"
echo "Deleted ${#selected[@]} file(s)."
