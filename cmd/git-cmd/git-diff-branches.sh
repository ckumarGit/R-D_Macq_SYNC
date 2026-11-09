#!/usr/bin/env bash
# Compare two branches with a chosen git diff view.
# Usage:
## ./git-diff-branches.sh [branch-a] [branch-b]
## Missing branch names are prompted for. Pick a view from the menu; q quits.
## Run from inside the git repo. Remote refs like origin/main also work.
# Commands used:
#   git diff A B                 # full code diff between the two branch tips
#   git diff --stat A B          # files changed, with +/- line counts
#   git diff --name-status A B   # file list with A/M/D/R status
#   git diff A...B               # only what B changed since it split from A
#   git diff A B -- <path>       # one file only

set -euo pipefail

usage() {
  sed -n '2,12p' "$0" | sed 's/^## \{0,1\}//; s/^# //'
}

read_branch() {
  local label="$1" value="$2"
  [ -n "$value" ] || read -r -p "$label: " value
  if ! git rev-parse --verify --quiet "$value^{commit}" >/dev/null; then
    echo "Error: '$value' is not a known branch or commit." >&2
    exit 1
  fi
  echo "$value"
}

run_diff() {
  if git diff --quiet "$@"; then
    echo "No differences."
  else
    git diff "$@"
  fi
}

show_menu() {
  cat <<MENU

Compare  A: $1
         B: $2
  1) Full code diff between the two branch tips
  2) Files changed, with +/- line counts
  3) File list with A/M/D/R status
  4) Only what B changed since it split from A
  5) One file only
  q) Quit
MENU
}

main() {
  case "${1:-}" in
    -h|--help) usage; exit 0 ;;
  esac
  git rev-parse --is-inside-work-tree >/dev/null

  local branch_a branch_b choice path
  branch_a="$(read_branch "Branch A" "${1:-}")"
  branch_b="$(read_branch "Branch B" "${2:-}")"

  while true; do
    show_menu "$branch_a" "$branch_b"
    read -r -p "Choice: " choice || exit 0
    case "$choice" in
      1) run_diff "$branch_a" "$branch_b" -- ;;
      2) run_diff --stat "$branch_a" "$branch_b" -- ;;
      3) run_diff --name-status "$branch_a" "$branch_b" -- ;;
      4) run_diff "$branch_a...$branch_b" -- ;;
      5)
        read -r -p "File path: " path
        if [ -z "$path" ]; then
          echo "No path given."
        else
          run_diff "$branch_a" "$branch_b" -- "$path"
        fi
        ;;
      q|Q) exit 0 ;;
      *) echo "Invalid choice: '$choice'." ;;
    esac
  done
}

main "$@"
