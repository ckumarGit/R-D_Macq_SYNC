#!/usr/bin/env bash
# Compare the commits on two branches with a chosen git log view.
# Usage:
## ./git-log-branches.sh [branch-a] [branch-b]
## Missing branch names are prompted for. Pick a view from the menu; q quits.
## Run from inside the git repo. Remote refs like origin/main also work.
# Commands used:
#   git log --oneline A..B                    # commits on B that A doesn't have
#   git log --oneline B..A                    # commits on A that B doesn't have
#   git log --oneline --left-right A...B      # both sides: < = A, > = B
#   git rev-list --left-right --count A...B   # just the counts

set -euo pipefail

usage() {
  sed -n '2,11p' "$0" | sed 's/^## \{0,1\}//; s/^# //'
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

run_log() {
  local range="${*: -1}"
  if [ "$(git rev-list --count "$range" --)" -eq 0 ]; then
    echo "No commits."
  else
    git log --oneline "$@" --
  fi
}

show_counts() {
  local left right
  read -r left right < <(git rev-list --left-right --count "$1...$2" --)
  echo "Only on A ($1): $left"
  echo "Only on B ($2): $right"
}

show_menu() {
  cat <<MENU

Compare  A: $1
         B: $2
  1) Commits on B that A doesn't have
  2) Commits on A that B doesn't have
  3) Both sides (< = A, > = B)
  4) Just the counts
  q) Quit
MENU
}

main() {
  case "${1:-}" in
    -h|--help) usage; exit 0 ;;
  esac
  git rev-parse --is-inside-work-tree >/dev/null

  local branch_a branch_b choice
  branch_a="$(read_branch "Branch A" "${1:-}")"
  branch_b="$(read_branch "Branch B" "${2:-}")"

  while true; do
    show_menu "$branch_a" "$branch_b"
    read -r -p "Choice: " choice || exit 0
    case "$choice" in
      1) run_log "$branch_a..$branch_b" ;;
      2) run_log "$branch_b..$branch_a" ;;
      3) run_log --left-right "$branch_a...$branch_b" ;;
      4) show_counts "$branch_a" "$branch_b" ;;
      q|Q) exit 0 ;;
      *) echo "Invalid choice: '$choice'." ;;
    esac
  done
}

main "$@"
