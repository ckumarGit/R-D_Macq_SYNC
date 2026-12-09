#!/usr/bin/env bash
# Moves configured local-only paths (for example `chai`) to a temporary backup,
# hard-resets the current local branch to `upstream/<branch>`, removes untracked
# files, then moves the preserved paths back to their original place.
# Only that one upstream branch is fetched (no tags, nothing from `origin`).
# Nothing is committed or pushed; review the result and commit/push yourself.
#
# Usage:
##   ck-tools-reset.sh [--branch <name>] [repo_dir]
#
#   --branch <name>  Upstream branch to reset to. Default: the upstream default
#                    branch (its HEAD), for example `master`.
#                    Example values: `master`, `develop`, `feature/CGMDATAP-1234-fix`
#   repo_dir         Any directory inside the checkout to reset. Default: current
#                    directory. Example values: `/workspace/ck.test-tools`,
#                    `~/SourceTree/ck.test-tools`, `.`
#
# When sourced from a non-bash shell, it delegates the run to `bash` automatically.
# Examples:
## source ~/cmd/git-cmd/ck-tools-reset.sh
## bash ~/cmd/git-cmd/ck-tools-reset.sh /workspace/ck.test-tools
## bash ~/cmd/git-cmd/ck-tools-reset.sh --branch develop
## source ~/cmd/git-cmd/ck-tools-reset.sh --branch develop /workspace/ck.test-tools
#
# Edit the preserve list in the sidecar file that lives next to this script:
# `~/cmd/git-cmd/ck-tools-reset.paths`.
# Prefer repo-relative entries there, for example:
# `chai`
# `scripts/helm_render_cm.sh`
#
# Requires a fetch-only `upstream` remote. If it is missing, the script prints
# setup commands and exits nonzero before fetching or touching the work tree.
#
# Commands used:
#   git remote get-url upstream                         # stop if upstream is not configured
#   git ls-remote --symref upstream HEAD                # find the default branch when --branch is not given
#   git fetch --no-tags upstream <branch>               # fetch only that branch into upstream/<branch>
#   git log upstream/<branch>..HEAD, git status --short # warn about commits or changes the reset will drop
#   mv <path> <backup>, mv <backup> <path>              # preserve and restore local-only paths
#   git reset --hard upstream/<branch>                  # reset the current branch to the upstream branch
#   git clean -ndx, git clean -fdx                      # preview and remove untracked files
_ck_tools_get_script_path() {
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

_ck_tools_is_sourced() {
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

_ck_tools_delegate_to_bash_if_needed() {
    local script_path=""
    local exit_code="0"

    if [[ -n "${BASH_VERSION:-}" ]]; then
        return 1
    fi

    script_path="$(_ck_tools_get_script_path)" || return 2
    bash "$script_path" "$@"
    exit_code="$?"

    if _ck_tools_is_sourced; then
        return "$exit_code"
    fi

    exit "$exit_code"
}

_CK_TOOLS_SCRIPT_DIR="$(cd -- "$(dirname -- "$(_ck_tools_get_script_path)")" && pwd)"
_CK_TOOLS_PRESERVE_LIST_FILE="${_CK_TOOLS_SCRIPT_DIR}/ck-tools-reset.paths"

_ck_tools_confirm() {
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

_ck_tools_resolve_preserve_path() {
    local repo_dir="$1"
    local configured_path="$2"
    local repo_name="${repo_dir##*/}"
    local workspace_prefix="/workspace/${repo_name}"

    if [[ "$configured_path" = /* ]]; then
        if [[ "$configured_path" == "$workspace_prefix" ]]; then
            printf '%s\n' "$repo_dir"
            return 0
        fi

        if [[ "$configured_path" == "$workspace_prefix/"* ]]; then
            printf '%s\n' "$repo_dir/${configured_path#"$workspace_prefix/"}"
            return 0
        fi

        printf '%s\n' "$configured_path"
        return 0
    fi

    printf '%s\n' "$repo_dir/${configured_path#./}"
}

_ck_tools_relative_to_repo() {
    local repo_dir="$1"
    local target_path="$2"

    if [[ "$target_path" == "$repo_dir" ]]; then
        printf '.\n'
        return 0
    fi

    if [[ "$target_path" != "$repo_dir/"* ]]; then
        return 1
    fi

    printf '%s\n' "${target_path#"$repo_dir/"}"
}

_ck_tools_load_preserve_paths() {
    local repo_dir="$1"
    local config_file="$2"
    local line=""
    local resolved_path=""
    local relative_path=""

    if [[ ! -f "$config_file" ]]; then
        echo "Preserve list file not found: $config_file" >&2
        return 1
    fi

    CK_TOOLS_PRESERVE_PATHS=()
    CK_TOOLS_PRESERVE_RELATIVE_PATHS=()

    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line%%#*}"
        line="${line#"${line%%[![:space:]]*}"}"
        line="${line%"${line##*[![:space:]]}"}"

        if [[ -z "$line" ]]; then
            continue
        fi

        resolved_path="$(_ck_tools_resolve_preserve_path "$repo_dir" "$line")"
        if ! relative_path="$(_ck_tools_relative_to_repo "$repo_dir" "$resolved_path")"; then
            echo "Preserve path must stay inside $repo_dir: $line" >&2
            return 1
        fi

        if [[ "$relative_path" == "." || "/$relative_path/" == *"/../"* ]]; then
            echo "Preserve path must be a file or folder inside $repo_dir: $line" >&2
            return 1
        fi

        CK_TOOLS_PRESERVE_PATHS+=("$resolved_path")
        CK_TOOLS_PRESERVE_RELATIVE_PATHS+=("$relative_path")
    done < "$config_file"

    if [[ ${#CK_TOOLS_PRESERVE_PATHS[@]} -eq 0 ]]; then
        echo "No preserve paths configured in $config_file" >&2
        return 1
    fi
}

_ck_tools_backup_preserve_paths() {
    local backup_root="$1"
    local path_index="0"
    local source_path=""
    local relative_path=""
    local backup_path=""

    CK_TOOLS_BACKED_UP_PATHS=()

    for path_index in "${!CK_TOOLS_PRESERVE_PATHS[@]}"; do
        source_path="${CK_TOOLS_PRESERVE_PATHS[$path_index]}"
        relative_path="${CK_TOOLS_PRESERVE_RELATIVE_PATHS[$path_index]}"
        backup_path="$backup_root/$relative_path"

        if [[ ! -e "$source_path" ]]; then
            echo "Preserve path not found, skipping: $source_path"
            continue
        fi

        mkdir -p "$(dirname -- "$backup_path")"
        mv "$source_path" "$backup_path"
        CK_TOOLS_BACKED_UP_PATHS+=("$relative_path")
        echo "Backed up $relative_path"
    done
}

_ck_tools_restore_preserve_paths() {
    local repo_dir="$1"
    local backup_root="$2"
    local relative_path=""
    local backup_path=""
    local restore_path=""
    local restore_status="0"

    for relative_path in "${CK_TOOLS_BACKED_UP_PATHS[@]}"; do
        backup_path="$backup_root/$relative_path"
        restore_path="$repo_dir/$relative_path"

        if [[ ! -e "$backup_path" && ! -L "$backup_path" ]]; then
            continue
        fi

        # The preserved local copy wins over whatever the reset or snapshot wrote here.
        if [[ -e "$restore_path" || -L "$restore_path" ]]; then
            rm -rf -- "$restore_path"
        fi

        if mkdir -p "$(dirname -- "$restore_path")" && mv "$backup_path" "$restore_path"; then
            echo "Restored $relative_path"
        else
            echo "Could not restore $relative_path; it is still at $backup_path" >&2
            restore_status="1"
        fi
    done

    find "$backup_root" -depth -type d -empty -delete 2>/dev/null
    return "$restore_status"
}

_ck_tools_run_git() {
    local repo_dir="$1"
    local backup_root="$2"
    shift 2

    if git "$@"; then
        return 0
    fi

    if [[ -n "$backup_root" && ${#CK_TOOLS_BACKED_UP_PATHS[@]} -gt 0 ]]; then
        _ck_tools_restore_preserve_paths "$repo_dir" "$backup_root" || return 1
    fi

    return 1
}

_ck_tools_reset() {
    local input_dir=""
    local upstream_branch=""
    local upstream_ref=""
    local symref_output=""
    local backup_root="${TMPDIR:-/tmp}"
    local current_branch=""
    local local_only_commits=""
    local uncommitted_changes=""
    local clean_excludes=()
    local status_excludes=()
    local path_index="0"
    local repo_dir=""
    local invoking_dir=""
    local invoking_relative=""

    while [[ $# -gt 0 ]]; do
        case "$1" in
            --branch)
                if [[ $# -lt 2 || -z "$2" ]]; then
                    echo "--branch needs a branch name, for example: --branch develop" >&2
                    return 1
                fi
                upstream_branch="$2"
                shift 2
                ;;
            --branch=*)
                upstream_branch="${1#--branch=}"
                if [[ -z "$upstream_branch" ]]; then
                    echo "--branch needs a branch name, for example: --branch develop" >&2
                    return 1
                fi
                shift
                ;;
            -*)
                echo "Unknown option: $1" >&2
                echo "Usage: ck-tools-reset.sh [--branch <name>] [repo_dir]" >&2
                return 1
                ;;
            *)
                if [[ -n "$input_dir" ]]; then
                    echo "Only one repo_dir is allowed, got: $input_dir and $1" >&2
                    return 1
                fi
                input_dir="$1"
                shift
                ;;
        esac
    done
    input_dir="${input_dir:-$PWD}"

    backup_root="${backup_root%/}/ck-tools-reset-$(date +%Y%m%d%H%M%S)-$$"

    if [[ ! -d "$input_dir" ]]; then
        echo "Repository directory not found: $input_dir" >&2
        return 1
    fi

    cd "$input_dir" || return 1

    if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        echo "Not a git repository: $input_dir" >&2
        return 1
    fi

    # Resolve the actual git top-level directory: git operations like reset
    # and clean act on the whole repo regardless of cwd, so every
    # path (preserve list, excludes, backups) must be anchored there rather
    # than at whatever subdirectory happened to be passed in or current.
    invoking_dir="$(pwd -P)"
    repo_dir="$(git rev-parse --show-toplevel)" || return 1
    cd "$repo_dir" || return 1

    current_branch="$(git branch --show-current)"
    if [[ -z "$current_branch" ]]; then
        echo "Not on a branch. Aborting." >&2
        return 1
    fi

    if ! git remote get-url upstream >/dev/null 2>&1; then
        cat >&2 <<'EOF'
Git remote 'upstream' is not configured. It is required as the source branch
for the reset. Nothing was fetched, moved, or reset.

Configure it as a fetch-only remote, then rerun this script:
  git remote add upstream https://github.com/macquarie-sdlc/cgmalpha.test_tools.git
  git remote set-url --push upstream DISABLED-no-push-to-upstream

The push URL is deliberately invalid so any push to upstream fails.
The 'origin' remote is not changed, and this script never pushes.
EOF
        return 1
    fi

    if [[ -z "$upstream_branch" ]]; then
        if ! symref_output="$(git ls-remote --symref upstream HEAD)"; then
            echo "Could not read the default branch of upstream. Pass --branch <name> instead." >&2
            return 1
        fi
        upstream_branch="$(awk '$1 == "ref:" && $3 == "HEAD" { sub("^refs/heads/", "", $2); print $2 }' <<<"$symref_output")"
        if [[ -z "$upstream_branch" ]]; then
            echo "Could not work out the default branch of upstream. Pass --branch <name> instead." >&2
            return 1
        fi
    fi

    if ! git check-ref-format --branch "$upstream_branch" >/dev/null 2>&1; then
        echo "Not a valid branch name: $upstream_branch" >&2
        return 1
    fi
    upstream_ref="upstream/$upstream_branch"

    _ck_tools_load_preserve_paths "$repo_dir" "$_CK_TOOLS_PRESERVE_LIST_FILE" || return 1

    # Auto-preserve the directory the script was invoked from, in addition to
    # the configured list, so running it from inside a subdirectory never
    # wipes that subdirectory as a side effect.
    if [[ "$invoking_dir" != "$repo_dir" ]]; then
        if invoking_relative="$(_ck_tools_relative_to_repo "$repo_dir" "$invoking_dir")"; then
            local already_present="0"
            for path_index in "${!CK_TOOLS_PRESERVE_RELATIVE_PATHS[@]}"; do
                if [[ "${CK_TOOLS_PRESERVE_RELATIVE_PATHS[$path_index]}" == "$invoking_relative" ]]; then
                    already_present="1"
                    break
                fi
            done
            if [[ "$already_present" -eq 0 ]]; then
                CK_TOOLS_PRESERVE_PATHS+=("$invoking_dir")
                CK_TOOLS_PRESERVE_RELATIVE_PATHS+=("$invoking_relative")
            fi
        fi
    fi

    echo "Current branch: $current_branch"
    echo "Reset target: $upstream_ref"
    echo "Repo root: $repo_dir"
    echo "Configured preserve paths:"
    for path_index in "${!CK_TOOLS_PRESERVE_PATHS[@]}"; do
        echo "- ${CK_TOOLS_PRESERVE_RELATIVE_PATHS[$path_index]}"
        clean_excludes+=("-e" "/${CK_TOOLS_PRESERVE_RELATIVE_PATHS[$path_index]}")
        status_excludes+=(":(exclude)${CK_TOOLS_PRESERVE_RELATIVE_PATHS[$path_index]}")
    done
    echo

    # Fetch before moving anything, so a network or repository error leaves the work tree untouched.
    git fetch --no-tags upstream "+refs/heads/$upstream_branch:refs/remotes/$upstream_ref" || return 1

    if ! git show-ref --verify --quiet "refs/remotes/$upstream_ref"; then
        echo "Remote branch not found: $upstream_ref" >&2
        return 1
    fi

    local_only_commits="$(git log --oneline "$upstream_ref..HEAD")" || return 1
    if [[ -n "$local_only_commits" ]]; then
        echo "WARNING: these commits are not on $upstream_ref; the reset will remove them from $current_branch:"
        printf '%s\n' "$local_only_commits"
        echo
    fi

    uncommitted_changes="$(git status --short -- . "${status_excludes[@]}")" || return 1
    if [[ -n "$uncommitted_changes" ]]; then
        echo "WARNING: these uncommitted changes are outside the preserve paths; the reset will discard them:"
        printf '%s\n' "$uncommitted_changes"
        echo
    fi

    if ! _ck_tools_confirm "Move configured preserve paths to temporary backup at $backup_root?"; then
        echo "Skipped backing up preserve paths."
        return 0
    fi

    mkdir -p "$backup_root" || return 1
    CK_TOOLS_REPO_DIR="$repo_dir"
    CK_TOOLS_BACKUP_ROOT="$backup_root"
    trap '_ck_tools_restore_preserve_paths "$CK_TOOLS_REPO_DIR" "$CK_TOOLS_BACKUP_ROOT"; exit 130' INT TERM HUP
    if ! _ck_tools_backup_preserve_paths "$backup_root"; then
        _ck_tools_restore_preserve_paths "$repo_dir" "$backup_root"
        return 1
    fi

    if ! _ck_tools_confirm "Reset $current_branch hard to $upstream_ref?"; then
        echo "Skipped reset to $upstream_ref."
        _ck_tools_restore_preserve_paths "$repo_dir" "$backup_root"
        return 0
    fi
    _ck_tools_run_git "$repo_dir" "$backup_root" reset --hard "$upstream_ref" || return 1

    echo "Preview of files that would be removed:"
    _ck_tools_run_git "$repo_dir" "$backup_root" clean -ndx "${clean_excludes[@]}" || return 1
    echo
    if ! _ck_tools_confirm "Proceed with removing the files listed above?"; then
        echo "Skipped file removal."
        _ck_tools_restore_preserve_paths "$repo_dir" "$backup_root"
        return 0
    fi
    _ck_tools_run_git "$repo_dir" "$backup_root" clean -fdx "${clean_excludes[@]}" || return 1

    _ck_tools_restore_preserve_paths "$repo_dir" "$backup_root" || return 1
    echo "Done: $current_branch now points to $upstream_ref, with preserve paths restored."
    echo "Nothing was committed or pushed."
}

_ck_tools_delegate_to_bash_if_needed "$@"
delegate_status="$?"
if [[ "$delegate_status" -ne 1 ]]; then
    if _ck_tools_is_sourced; then
        unset -f _ck_tools_delegate_to_bash_if_needed
        unset -f _ck_tools_is_sourced
        unset -f _ck_tools_get_script_path
        return "$delegate_status"
    fi

    exit "$delegate_status"
fi

# Subshell keeps the cd, trap, and arrays out of the caller's shell when sourced.
( _ck_tools_reset "$@" )
delegate_status="$?"
_ck_tools_is_sourced
_ck_tools_sourced="$?"
unset -f _ck_tools_reset
unset -f _ck_tools_run_git
unset -f _ck_tools_restore_preserve_paths
unset -f _ck_tools_backup_preserve_paths
unset -f _ck_tools_load_preserve_paths
unset -f _ck_tools_relative_to_repo
unset -f _ck_tools_resolve_preserve_path
unset -f _ck_tools_confirm
unset -f _ck_tools_delegate_to_bash_if_needed
unset -f _ck_tools_is_sourced
unset -f _ck_tools_get_script_path

if [[ "$_ck_tools_sourced" -eq 0 ]]; then
    unset _ck_tools_sourced
    return "$delegate_status"
fi

exit "$delegate_status"