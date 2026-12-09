#!/usr/bin/env bash

# Resets a project checkout to `origin/master`, removes untracked files, and
# prints the final worktree status and commit references.
# It can run directly with Bash or be sourced from Bash/Zsh; sourced non-Bash
# shells delegate the work to Bash and return the resulting exit status.
#
# Usage:
## bash ~/cmd/git-cmd/reset-project-tools.sh
## bash ~/cmd/git-cmd/reset-project-tools.sh /path/to/repository
## source ~/cmd/git-cmd/reset-project-tools.sh
## source ~/cmd/git-cmd/reset-project-tools.sh /path/to/repository
#
# Commands used:
#   git fetch origin -p                 # refresh origin
#   git reset --hard origin/master      # reset the branch to origin/master
#   git clean -nfd, git clean -fd       # preview and remove untracked files
#   git status --short, git rev-parse   # show final status and commit references

_reset_project_tools_get_script_path() {
    if [[ -n "${BASH_SOURCE[0]:-}" ]]; then
        printf '%s\n' "${BASH_SOURCE[0]}"
        return 0
    fi

    if [[ -n "${ZSH_VERSION:-}" ]]; then
        printf '%s\n' "${(%):-%x}"
        return 0
    fi

    return 1
}

_reset_project_tools_is_sourced() {
    if [[ -n "${BASH_SOURCE[0]:-}" ]]; then
        [[ "${BASH_SOURCE[0]}" != "$0" ]]
        return
    fi

    if [[ -n "${ZSH_VERSION:-}" ]]; then
        [[ "${(%):-%x}" != "$0" ]]
        return
    fi

    return 0
}

_reset_project_tools_delegate_to_bash_if_needed() {
    local script_path=""
    local exit_code="0"

    if [[ -n "${BASH_VERSION:-}" ]]; then
        return 1
    fi

    reset_project_tools_delegated=1
    script_path="$(_reset_project_tools_get_script_path)" || return 2
    bash "$script_path" "$@"
    exit_code="$?"

    if _reset_project_tools_is_sourced; then
        return "$exit_code"
    fi

    exit "$exit_code"
}

_reset_project_tools_confirm() {
    local prompt="$1"
    local reply=""

    read -r -p "$prompt [y/N]: " reply
    case "$reply" in
        y|Y|yes|YES)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

_reset_project_tools() {
    local repo_dir="${1:-$PWD}"
    local current_branch=""

    if [[ ! -d "$repo_dir" ]]; then
        echo "Repository directory not found: $repo_dir" >&2
        return 1
    fi

    if ! git -C "$repo_dir" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        echo "Not a git repository: $repo_dir" >&2
        return 1
    fi

    current_branch="$(git -C "$repo_dir" branch --show-current)"
    if [[ -z "$current_branch" ]]; then
        echo "Not on a branch: $repo_dir" >&2
        return 1
    fi

    echo "Repository: $repo_dir"
    echo "Current branch: $current_branch"
    echo

    if ! _reset_project_tools_confirm "Fetch origin and hard-reset to origin/master?"; then
        echo "Skipped fetch and reset."
        return 0
    fi

    git -C "$repo_dir" fetch origin -p || return 1
    git -C "$repo_dir" reset --hard origin/master || return 1

    echo
    echo "Untracked files that would be removed:"
    git -C "$repo_dir" clean -nfd || return 1

    if ! _reset_project_tools_confirm "Remove the untracked files listed above?"; then
        echo "Skipped git clean."
        return 0
    fi

    git -C "$repo_dir" clean -fd || return 1

    echo
    echo "Status:"
    git -C "$repo_dir" status --short || return 1
    echo
    echo "HEAD:"
    git -C "$repo_dir" rev-parse HEAD || return 1
    echo
    echo "HEAD and origin/master:"
    git -C "$repo_dir" rev-parse HEAD origin/master || return 1
}

reset_project_tools_delegated=0
_reset_project_tools_delegate_to_bash_if_needed "$@"
delegate_status="$?"
if [[ "$reset_project_tools_delegated" -eq 1 ]]; then
    if _reset_project_tools_is_sourced; then
        unset -f _reset_project_tools_delegate_to_bash_if_needed
        unset -f _reset_project_tools_is_sourced
        unset -f _reset_project_tools_get_script_path
        return "$delegate_status"
    fi

    exit "$delegate_status"
fi

_reset_project_tools "$@"
reset_project_tools_status="$?"
reset_project_tools_was_sourced=0
if _reset_project_tools_is_sourced; then
    reset_project_tools_was_sourced=1
fi

unset -f _reset_project_tools
unset -f _reset_project_tools_confirm
unset -f _reset_project_tools_delegate_to_bash_if_needed
unset -f _reset_project_tools_is_sourced
unset -f _reset_project_tools_get_script_path

if [[ "$reset_project_tools_was_sourced" -eq 1 ]]; then
    return "$reset_project_tools_status"
fi

exit "$reset_project_tools_status"