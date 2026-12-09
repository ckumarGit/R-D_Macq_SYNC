#!/usr/bin/env bash

# Backup selected repo files into a timestamped folder under
# /workspace/share-misc/backup-before-reset/, then restore them later by backup
# id. The script records original paths in a manifest so restore moves each file
# back to its source location.
#
# Usage:
## source /cmd/backup-before-reset.sh --backup <file1> <file2> ...
## source /cmd/backup-before-reset.sh --restore <repo-YYYYMMDDHHMMSS>
#
# Multi-file backup example:
## source /cmd/backup-before-reset.sh --backup \
##   /workspace/cgmde.everest-helm-apps/testset/templates/wftemplate/testset_runner/testset-runner-regression-chai-rls.yml \
##   /workspace/cgmde.everest-helm-apps/testset/templates/script/automation-testset/testset_reg_chai_lib.yaml \
##   /workspace/cgmde.everest-helm-apps/testset/templates/script/automation-testset/testset_reg_chai_rls.yaml
#
# Commands used:
#   mkdir -p <backup-dir>                 # create the timestamped backup folder
#   mv <file> <backup-dir>/...            # move files into the backup
#   mv <backup-dir>/... <original-path>   # move files back on restore
#   bash <this-script> ...                # rerun under bash when sourced from another shell

_backup_before_reset_get_script_path() {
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

_backup_before_reset_is_sourced() {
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

_backup_before_reset_finish() {
    local exit_code="$1"

    if _backup_before_reset_is_sourced; then
        return "$exit_code"
    fi

    exit "$exit_code"
}

_backup_before_reset_delegate_to_bash_if_needed() {
    local script_path=""
    local exit_code="0"

    if [[ -n "${BASH_VERSION:-}" ]]; then
        return 1
    fi

    script_path="$(_backup_before_reset_get_script_path)" || return 2
    bash "$script_path" "$@"
    exit_code="$?"
    _backup_before_reset_finish "$exit_code"
}

BACKUP_ROOT="/workspace/share-misc/backup-before-reset"
MANIFEST_FILE_NAME=".backup-before-reset-manifest.tsv"

_BACKUP_BEFORE_RESET_MOVED_ORIGINAL_PATHS=()
_BACKUP_BEFORE_RESET_MOVED_BACKUP_PATHS=()

_backup_before_reset_usage() {
    cat <<'EOF'
Usage:
  source /cmd/backup-before-reset.sh --backup <file1> <file2> ...
  source /cmd/backup-before-reset.sh --restore <repo-YYYYMMDDHHMMSS>

Bulk file example:
    source /cmd/backup-before-reset.sh --backup \
        /workspace/cgmde.everest-helm-apps/testset/templates/wftemplate/testset_runner/testset-runner-regression-chai-rls.yml \
        /workspace/cgmde.everest-helm-apps/testset/templates/script/automation-testset/testset_reg_chai_lib.yaml \
        /workspace/cgmde.everest-helm-apps/testset/templates/script/automation-testset/testset_reg_chai_rls.yaml

Examples:
  source /cmd/backup-before-reset.sh --backup \
    /workspace/cgmde.everest-helm-apps/testset/templates/wftemplate/testset_runner/testset-runner-regression-chai-rls.yml \
    /workspace/cgmde.everest-helm-apps/testset/templates/script/automation-testset/testset_reg_chai_lib.yaml \
    /workspace/cgmde.everest-helm-apps/testset/templates/script/automation-testset/testset_reg_chai_rls.yaml

  source /cmd/backup-before-reset.sh --restore everest-helm-apps-20260909105445
EOF
}

_backup_before_reset_resolve_repo_name() {
    local file_path="$1"
    local repo_name=""

    if [[ "$file_path" != /workspace/*/* ]]; then
        echo "Path must be under /workspace/<repo>/: $file_path" >&2
        return 1
    fi

    repo_name="${file_path#/workspace/}"
    repo_name="${repo_name%%/*}"
    printf '%s\n' "$repo_name"
}

_backup_before_reset_relative_path() {
    local repo_name="$1"
    local file_path="$2"
    local prefix="/workspace/${repo_name}/"

    if [[ "$file_path" != "$prefix"* ]]; then
        echo "Path is not inside repo $repo_name: $file_path" >&2
        return 1
    fi

    printf '%s\n' "${file_path#"$prefix"}"
}

_backup_before_reset_rollback_backup() {
    local index="0"
    local original_path=""
    local backup_path=""

    for ((index=${#_BACKUP_BEFORE_RESET_MOVED_ORIGINAL_PATHS[@]}-1; index>=0; index--)); do
        original_path="${_BACKUP_BEFORE_RESET_MOVED_ORIGINAL_PATHS[$index]}"
        backup_path="${_BACKUP_BEFORE_RESET_MOVED_BACKUP_PATHS[$index]}"

        if [[ -e "$backup_path" && ! -e "$original_path" ]]; then
            mkdir -p "$(dirname -- "$original_path")" || return 1
            mv "$backup_path" "$original_path" || return 1
        fi
    done
}

_backup_before_reset_do_backup() {
    local repo_name=""
    local current_repo_name=""
    local backup_id=""
    local backup_dir=""
    local manifest_path=""
    local source_path=""
    local relative_path=""
    local destination_path=""
    local move_completed="0"

    if [[ "$#" -eq 0 ]]; then
        echo "Provide at least one file path for --backup." >&2
        return 1
    fi

    mkdir -p "$BACKUP_ROOT" || return 1

    current_repo_name="$(_backup_before_reset_resolve_repo_name "$1")" || return 1
    repo_name="$current_repo_name"
    repo_name="${repo_name#cgmde.}"
    repo_name="${repo_name#cgmalpha.}"

    for source_path in "$@"; do
        if [[ ! -e "$source_path" ]]; then
            echo "File not found: $source_path" >&2
            return 1
        fi

        if [[ "$(_backup_before_reset_resolve_repo_name "$source_path")" != "$current_repo_name" ]]; then
            echo "All files for one backup must come from the same repo." >&2
            return 1
        fi
    done

    backup_id="${repo_name}-$(date +%Y%m%d%H%M%S)"
    backup_dir="${BACKUP_ROOT}/${backup_id}"
    manifest_path="${backup_dir}/${MANIFEST_FILE_NAME}"
    mkdir -p "$backup_dir" || return 1

    : > "$manifest_path" || return 1
    _BACKUP_BEFORE_RESET_MOVED_ORIGINAL_PATHS=()
    _BACKUP_BEFORE_RESET_MOVED_BACKUP_PATHS=()

    for source_path in "$@"; do
        relative_path="$(_backup_before_reset_relative_path "$current_repo_name" "$source_path")" || return 1
        destination_path="${backup_dir}/${relative_path}"

        mkdir -p "$(dirname -- "$destination_path")" || return 1
        if ! mv "$source_path" "$destination_path"; then
            _backup_before_reset_rollback_backup || return 1
            return 1
        fi
        _BACKUP_BEFORE_RESET_MOVED_ORIGINAL_PATHS+=("$source_path")
        _BACKUP_BEFORE_RESET_MOVED_BACKUP_PATHS+=("$destination_path")
        if ! printf '%s\t%s\n' "$source_path" "$relative_path" >> "$manifest_path"; then
            _backup_before_reset_rollback_backup || return 1
            return 1
        fi
        echo "Moved: $source_path"
        move_completed="1"
    done

    if [[ "$move_completed" != "1" ]]; then
        echo "No files were moved." >&2
        return 1
    fi

    echo "Backup created: $backup_id"
    echo "Backup dir: $backup_dir"
}

_backup_before_reset_do_restore() {
    local backup_id="$1"
    local backup_dir=""
    local manifest_path=""
    local original_path=""
    local relative_path=""
    local backup_path=""

    if [[ -z "$backup_id" ]]; then
        echo "Provide the backup directory name for --restore." >&2
        return 1
    fi

    backup_dir="${BACKUP_ROOT}/${backup_id}"
    manifest_path="${backup_dir}/${MANIFEST_FILE_NAME}"

    if [[ ! -d "$backup_dir" ]]; then
        echo "Backup directory not found: $backup_dir" >&2
        return 1
    fi

    if [[ ! -f "$manifest_path" ]]; then
        echo "Manifest not found: $manifest_path" >&2
        return 1
    fi

    while IFS=$'\t' read -r original_path relative_path || [[ -n "$original_path" ]]; do
        if [[ -z "$original_path" || -z "$relative_path" ]]; then
            continue
        fi

        backup_path="${backup_dir}/${relative_path}"
        if [[ ! -e "$backup_path" ]]; then
            echo "Backup file missing: $backup_path" >&2
            return 1
        fi

        if [[ -e "$original_path" ]]; then
            echo "Cannot restore because target exists: $original_path" >&2
            return 1
        fi

        mkdir -p "$(dirname -- "$original_path")" || return 1
        mv "$backup_path" "$original_path" || return 1
        echo "Restored: $original_path"
    done < "$manifest_path"

    echo "Restore completed: $backup_id"
}

_backup_before_reset_main() {
    local mode="${1:-}"
    shift || true

    if [[ "$mode" == "--help" || "$mode" == "-h" || -z "$mode" ]]; then
        _backup_before_reset_usage
        return 0
    fi

    if [[ "$mode" == "--backup" ]]; then
        _backup_before_reset_do_backup "$@"
        return $?
    fi

    if [[ "$mode" == "--restore" ]]; then
        if [[ "$#" -ne 1 ]]; then
            echo "--restore expects exactly one backup directory name." >&2
            return 1
        fi
        _backup_before_reset_do_restore "$1"
        return $?
    fi

    echo "Unknown option: $mode" >&2
    _backup_before_reset_usage
    return 1
}

_backup_before_reset_delegate_to_bash_if_needed "$@" || true
_backup_before_reset_main "$@"
_backup_before_reset_finish "$?"