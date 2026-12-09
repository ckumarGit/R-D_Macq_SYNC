#!/usr/bin/env bash
# Manage the worktrees of the current repository from a menu.
# Usage:
## ./git-worktree.sh
## Run from anywhere inside the repo. Options: list, add (new or existing branch), remove, prune.
## Only this repository's worktrees are shown, not every repo on the machine.
# Commands used:
#   git worktree list [--porcelain]              # list worktrees
#   git worktree add -b <branch> <path> <base>   # new branch in a new worktree
#   git worktree add <path> <branch>             # existing branch in a new worktree
#   git status --porcelain                       # uncommitted changes before removal
#   git worktree remove [--force] <path>         # remove a worktree
#   git worktree prune [--dry-run] --verbose     # clean up stale worktree records

set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/select-files.lib.sh"

WT_PATHS=()
WT_LABELS=()
WT_LOCKED=()
# First existing base wins; only work-tree/ under it is ever created.
WT_BASE_DIRS=("/Users/ckuma2/SourceTree/test_workdir" "/workspace/test_workdir")

usage() {
  sed -n '2,13p' "$0" | sed 's/^## \{0,1\}//; s/^# //'
}

load_worktrees() {
  local line path="" branch="" flags="" locked=false
  WT_PATHS=()
  WT_LABELS=()
  WT_LOCKED=()
  while IFS= read -r line; do
    case "$line" in
      "worktree "*) path="${line#worktree }" ;;
      "branch "*) branch="${line#branch refs/heads/}" ;;
      detached) branch="(detached)" ;;
      bare) branch="(bare)" ;;
      locked*) flags="$flags locked"; locked=true ;;
      prunable*) flags="$flags prunable" ;;
      "")
        if [ -n "$path" ]; then
          WT_PATHS+=("$path")
          WT_LABELS+=("$path  [$branch]$flags")
          WT_LOCKED+=("$locked")
        fi
        path="" branch="" flags="" locked=false
        ;;
    esac
  done < <(git worktree list --porcelain; echo)
}

ask_path() {
  local main_path parent="" base suggested path
  load_worktrees
  main_path="${WT_PATHS[0]}"
  for base in "${WT_BASE_DIRS[@]}"; do
    if [ -d "$base" ]; then
      parent="$base/work-tree"
      break
    fi
  done
  if [ -z "$parent" ]; then
    parent="$(dirname "$main_path")"
    echo "None of ${WT_BASE_DIRS[*]} exist; defaulting next to the repo." >&2
  fi
  suggested="$parent/$(basename "$main_path")-$(printf '%s' "$1" | tr '/' '-')"
  read -r -p "Worktree path [$suggested]: " path
  path="${path/#\~/$HOME}"
  path="${path:-$suggested}"
  if [ "$path" = "$suggested" ] && [ ! -d "$parent" ]; then
    mkdir "$parent"
  fi
  echo "$path"
}

add_new_branch() {
  local branch base path
  read -r -p "New branch name: " branch
  if ! git check-ref-format --branch "$branch" >/dev/null 2>&1; then
    echo "Invalid branch name: '$branch'."
    return 1
  fi
  if git show-ref --verify --quiet "refs/heads/$branch"; then
    echo "Branch '$branch' already exists. Use the existing-branch option."
    return 1
  fi
  read -r -p "Start from [HEAD]: " base
  base="${base:-HEAD}"
  if ! git rev-parse --verify --quiet "$base^{commit}" >/dev/null; then
    echo "Unknown branch or commit: '$base'."
    return 1
  fi
  path="$(ask_path "$branch")"
  git worktree add -b "$branch" "$path" "$base"
}

add_existing_branch() {
  local branch path
  read -r -p "Existing branch name: " branch
  if [ -z "$branch" ]; then
    echo "No branch given."
    return 1
  fi
  if ! git show-ref --verify --quiet "refs/heads/$branch" \
    && [ -z "$(git for-each-ref --format='%(refname)' "refs/remotes/*/$branch")" ]; then
    echo "Branch '$branch' not found locally or on a remote. Try 'git fetch' first."
    return 1
  fi
  path="$(ask_path "$branch")"
  # A remote-only branch gets a local tracking branch created by git automatically.
  git worktree add "$path" "$branch"
}

remove_worktrees() {
  local current i index path dirty
  local -a paths=() labels=() locked=()
  current="$(git rev-parse --show-toplevel)"
  load_worktrees
  for ((i = 1; i < ${#WT_PATHS[@]}; i++)); do
    [ "${WT_PATHS[$i]}" = "$current" ] && continue
    paths+=("${WT_PATHS[$i]}")
    labels+=("${WT_LABELS[$i]}")
    locked+=("${WT_LOCKED[$i]}")
  done
  if [ "${#paths[@]}" -eq 0 ]; then
    echo "No removable worktrees. The main worktree and the one you are in are not offered."
    return 0
  fi

  print_numbered "${labels[@]}"
  echo
  pick_items "${#paths[@]}" "Remove which worktrees? (2, 1 3 5-8, a = all, Enter = back): " || return 0

  for index in "${PICKED[@]}"; do
    path="${paths[$index]}"
    if ${locked[$index]}; then
      echo "Skipped $path: it is locked. Run: git worktree unlock \"$path\""
      continue
    fi
    dirty=""
    [ -d "$path" ] && dirty="$(git -C "$path" status --porcelain --untracked-files=all)"
    if [ -n "$dirty" ]; then
      echo "Uncommitted changes in $path:"
      echo "$dirty"
      if ! confirm "Force remove and discard these changes?"; then
        echo "Kept $path"
        continue
      fi
      git worktree remove --force "$path" && echo "Removed $path"
    else
      git worktree remove "$path" && echo "Removed $path"
    fi
  done
  echo "Branches are kept. Use git-delete-branch.sh to delete one you no longer need."
}

prune_worktrees() {
  local stale
  stale="$(git worktree prune --dry-run --verbose 2>&1)"
  if [ -z "$stale" ]; then
    echo "Nothing to prune."
    return 0
  fi
  echo "$stale"
  confirm "Prune these stale worktree records?" && git worktree prune --verbose
}

show_menu() {
  cat <<MENU

Worktrees for $(git rev-parse --show-toplevel)
  1) List worktrees
  2) Add worktree with a new branch
  3) Add worktree for an existing branch
  4) Remove worktrees
  5) Prune stale worktree records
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

  local choice
  while true; do
    show_menu
    read -r -p "Choice: " choice || exit 0
    case "$choice" in
      1) git worktree list ;;
      2) add_new_branch || true ;;
      3) add_existing_branch || true ;;
      4) remove_worktrees || true ;;
      5) prune_worktrees || true ;;
      q|Q) exit 0 ;;
      *) echo "Invalid choice: '$choice'." ;;
    esac
  done
}

main "$@"
