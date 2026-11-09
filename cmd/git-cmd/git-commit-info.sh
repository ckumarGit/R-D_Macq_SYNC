#!/usr/bin/env bash
# Look up one commit from a menu.
# Usage:
## ./git-commit-info.sh [commit]
## Missing commit is prompted for. Pick a view from the menu; q quits. Run from inside the git repo.
# Commands used:
#   git show <commit>                  # commit details and diff
#   git branch -r --contains <commit>  # remote branches that include it
#   gh browse <commit>                 # opens it on github.com (GitHub CLI)
#   gh browse <commit> --no-browser    # prints the github.com URL instead of opening it

set -euo pipefail

usage() {
  sed -n '2,10p' "$0" | sed 's/^## \{0,1\}//; s/^# //'
}

read_commit() {
  local value="$1" sha
  [ -n "$value" ] || read -r -p "Commit: " value
  if ! sha="$(git rev-parse --verify --quiet "$value^{commit}")"; then
    echo "Error: '$value' is not a known commit. Run 'git fetch' if it is new." >&2
    exit 1
  fi
  echo "$sha"
}

remote_branches_containing() {
  local branches
  branches="$(git branch -r --contains "$1")"
  if [ -z "$branches" ]; then
    echo "No remote branch contains it. Run 'git fetch' if it was pushed recently."
  else
    echo "$branches"
  fi
}

run_gh_browse() {
  if ! command -v gh >/dev/null 2>&1; then
    echo "GitHub CLI (gh) is not installed."
    return 1
  fi
  gh browse "$@"
}

show_menu() {
  cat <<MENU

Commit $(git log -1 --format='%h %s' "$1")
  1) Commit details and diff
  2) Remote branches that include it
  3) Open on github.com
  4) Print the github.com URL
  q) Quit
MENU
}

main() {
  case "${1:-}" in
    -h|--help) usage; exit 0 ;;
  esac
  if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: not inside a git repository." >&2
    exit 1
  fi

  local sha choice
  sha="$(read_commit "${1:-}")"

  while true; do
    show_menu "$sha"
    read -r -p "Choice: " choice || exit 0
    case "$choice" in
      1) git show "$sha" ;;
      2) remote_branches_containing "$sha" ;;
      3) run_gh_browse "$sha" || true ;;
      4) run_gh_browse "$sha" --no-browser || true ;;
      q|Q) exit 0 ;;
      *) echo "Invalid choice: '$choice'." ;;
    esac
  done
}

main "$@"
