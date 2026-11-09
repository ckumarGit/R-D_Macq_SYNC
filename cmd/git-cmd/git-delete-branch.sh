#!/usr/bin/env bash
# Delete branches from the local repo and from their remote.
# Usage:
## ./git-delete-branch.sh            # pick from a numbered list of local branches
## ./git-delete-branch.sh <branch>   # delete one branch, also works for remote-only branches
## Shows uncommitted files and unpushed commits and asks before a force delete.
# Commands used:
#   git fetch --prune <remote>                        # refresh remote-tracking refs
#   git for-each-ref refs/heads, git worktree list    # build the branch list
#   git status --porcelain                            # uncommitted files on the current branch
#   git log --oneline <branch> --not --remotes        # commits not pushed to any remote
#   git switch [--discard-changes] <default-branch>   # leave the branch before deleting it
#   git branch -D <branch>                            # delete the local branch
#   git push <remote> --delete <branch>               # delete the remote branch

set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/select-files.lib.sh"

FETCHED_REMOTES=""
SELECTED_BRANCHES=()

usage() {
  sed -n '2,14p' "$0" | sed 's/^## \{0,1\}//; s/^# //'
}

# Prints the path of another worktree that has branch $1 checked out, if any.
other_worktree_of() {
  local branch="$1" current line path=""
  current="$(git rev-parse --show-toplevel)"
  while IFS= read -r line; do
    case "$line" in
      "worktree "*) path="${line#worktree }" ;;
      "branch refs/heads/$branch")
        if [ "$path" != "$current" ]; then
          echo "$path"
          return 0
        fi
        ;;
    esac
  done < <(git worktree list --porcelain)
}

pick_branches() {
  local name current marker upstream
  local -a names=() labels=()
  current="$(git branch --show-current)"
  while IFS= read -r name; do
    marker="  "
    if [ "$name" = "$current" ]; then
      marker="* "
    elif [ -n "$(other_worktree_of "$name")" ]; then
      marker="+ "
    fi
    upstream="$(git rev-parse --abbrev-ref --symbolic-full-name "$name@{upstream}" 2>/dev/null || echo "no upstream")"
    names+=("$name")
    labels+=("$marker$name  [$upstream]")
  done < <(git for-each-ref --format='%(refname:short)' refs/heads)

  if [ "${#names[@]}" -eq 0 ]; then
    echo "No local branches found."
    exit 0
  fi

  print_numbered "${labels[@]}"
  echo "  (* = current branch, + = checked out in another worktree)"
  echo
  pick_items "${#names[@]}" "Delete which branches? (2, 1 3 5-8, a = all, Enter = quit): " || exit 0

  local index
  for index in "${PICKED[@]}"; do
    SELECTED_BRANCHES+=("${names[$index]}")
  done
}

delete_branch() {
  local branch="$1"
  echo
  echo "== $branch"
  if ! git check-ref-format --branch "$branch" >/dev/null 2>&1; then
    echo "Error: '$branch' is not a valid branch name." >&2
    return 1
  fi

  local remote
  remote="$(git config --get "branch.$branch.remote" || echo origin)"
  if [[ " $FETCHED_REMOTES " != *" $remote "* ]]; then
    echo "Fetching $remote..."
    git fetch --prune "$remote" || return 1
    FETCHED_REMOTES="$FETCHED_REMOTES $remote"
  fi

  local has_local=false has_remote=false
  git show-ref --verify --quiet "refs/heads/$branch" && has_local=true
  git show-ref --verify --quiet "refs/remotes/$remote/$branch" && has_remote=true
  if ! $has_local && ! $has_remote; then
    echo "Error: branch '$branch' not found locally or on $remote." >&2
    return 1
  fi

  local wt_path
  wt_path="$(other_worktree_of "$branch")"
  if $has_local && [ -n "$wt_path" ]; then
    echo "Skipped: '$branch' is checked out in worktree $wt_path. Remove that worktree first (git-worktree.sh)." >&2
    return 1
  fi

  local current is_current=false dirty="" unpushed=""
  current="$(git branch --show-current)"
  [ "$current" = "$branch" ] && is_current=true

  if $is_current; then
    dirty="$(git status --porcelain)"
  fi
  if $has_local; then
    local other
    local -a excludes=()
    # Remote copies of other branches deleted in this run will not keep these commits.
    for other in "${SELECTED_BRANCHES[@]}"; do
      [ "$other" = "$branch" ] || excludes+=("--exclude=$remote/$other")
    done
    unpushed="$(git log --oneline "refs/heads/$branch" --not ${excludes[@]+"${excludes[@]}"} --remotes)"
  fi

  local force=false
  if [ -n "$dirty" ] || [ -n "$unpushed" ]; then
    if [ -n "$dirty" ]; then
      echo "Uncommitted files on '$branch':"
      echo "$dirty"
      echo
    fi
    if [ -n "$unpushed" ]; then
      echo "Commits on '$branch' not pushed to any remote:"
      echo "$unpushed"
      echo
    fi
    if ! confirm "These changes will be lost. Force delete '$branch'?"; then
      echo "Skipped. Nothing deleted for '$branch'."
      return 1
    fi
    force=true
  fi

  if $is_current; then
    local default_branch
    default_branch="$(git symbolic-ref --quiet --short "refs/remotes/$remote/HEAD" 2>/dev/null || true)"
    default_branch="${default_branch#"$remote"/}"
    if [ -z "$default_branch" ] || [ "$default_branch" = "$branch" ]; then
      echo "Error: '$branch' is checked out and no other default branch was found. Switch branches first." >&2
      return 1
    fi
    echo "Switching to '$default_branch'..."
    if $force; then
      # Untracked files are kept; only tracked changes are discarded.
      git switch --discard-changes "$default_branch" || return 1
    else
      git switch "$default_branch" || return 1
    fi
  fi

  if $has_local; then
    git branch -D "$branch" || return 1
  fi
  if $has_remote; then
    git push "$remote" --delete "$branch" || return 1
  fi
  echo "Branch '$branch' deleted."
}

main() {
  case "${1:-}" in
    -h|--help) usage; exit 0 ;;
  esac
  if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: not inside a git repository." >&2
    exit 1
  fi

  local branch
  local -a failed=()
  if [ -n "${1:-}" ]; then
    SELECTED_BRANCHES=("$1")
  else
    pick_branches
  fi

  for branch in "${SELECTED_BRANCHES[@]}"; do
    delete_branch "$branch" || failed+=("$branch")
  done

  if [ "${#failed[@]}" -gt 0 ]; then
    echo
    echo "Not deleted: ${failed[*]}"
    exit 1
  fi
}

main "$@"
