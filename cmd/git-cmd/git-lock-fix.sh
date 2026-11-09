#!/usr/bin/env bash

# Removes stale remote-tracking ref lock files from the Git repository that
# contains the current directory, then retries pruning the selected remote.
#
# Commands used:
#   ps -ax                                      # find running git processes and GUI git clients
#   find <refs/remotes/remote> -name '*.lock'   # find stale lock files
#   rm <lock-file>                              # remove stale locks
#   git fetch <remote> --prune                  # retry the prune (up to 5 times)
#   rm -rf <refs/remotes/remote>, git fetch     # optional: rebuild the remote ref cache

(
set -euo pipefail

remote_name="${1:-origin}"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    printf 'Error: the current directory is not inside a Git working tree.\n' >&2
    exit 1
fi

repo_root="$(git rev-parse --show-toplevel)"
git_common_dir="$(git rev-parse --path-format=absolute --git-common-dir)"
remote_refs_dir="${git_common_dir}/refs/remotes/${remote_name}"

printf 'Repository: %s\n' "$repo_root"
printf 'Remote:     %s\n' "$remote_name"

active_git_processes="$(
    ps -ax -o pid= -o command= | awk -v current_pid="$$" '
        {
            pid = $1
            $1 = ""
            command = $0
            sub(/^[[:space:]]+/, "", command)

            if (pid == current_pid) {
                next
            }

            executable = command
            sub(/[[:space:]].*$/, "", executable)
            sub(/^.*\//, "", executable)

            if (executable == "git" || executable ~ /^git-/) {
                print pid " " command
            }
        }
    '
)"

if [[ -n "$active_git_processes" ]]; then
    printf '\nAnother Git process may be running:\n%s\n' "$active_git_processes" >&2
    printf 'Close or wait for it to finish, then run this script again. No files were changed.\n' >&2
    exit 2
fi

# GUI clients (Sourcetree, GitHub Desktop, Fork, ...) usually fetch via an
# embedded git library rather than spawning a "git" subprocess, so the check
# above never sees them. They still show up under their own process name, so
# flag them separately as a likely culprit instead of silently missing them.
gui_git_clients="$(
    ps -ax -o pid= -o command= | awk -v current_pid="$$" '
        {
            pid = $1
            $1 = ""
            command = $0
            sub(/^[[:space:]]+/, "", command)

            if (pid == current_pid) {
                next
            }

            if (tolower(command) ~ /sourcetree|github desktop|fork\.app|gitkraken/) {
                print pid " " command
            }
        }
    '
)"

if [[ -n "$gui_git_clients" ]]; then
    printf '\nWarning: a GUI Git client appears to be running and may be fetching in the background:\n%s\n' "$gui_git_clients" >&2
    printf 'These clients often auto-fetch on a timer and can re-lock refs between your commands.\n' >&2
    printf 'If retries below keep failing, quit the app (or disable its background/auto fetch) and try again.\n' >&2
fi

if [[ ! -d "$remote_refs_dir" ]]; then
    printf '\nNo loose remote-tracking refs directory exists at:\n  %s\n' "$remote_refs_dir"
    printf 'No stale remote-tracking lock files were found.\n'
    exit 0
fi

lock_files=()
while IFS= read -r -d '' lock_file; do
    lock_files+=("$lock_file")
done < <(find "$remote_refs_dir" -type f -name '*.lock' -print0)

if [[ "${#lock_files[@]}" -eq 0 ]]; then
    printf '\nNo stale remote-tracking lock files were found under:\n  %s\n' "$remote_refs_dir"
else
    printf '\nFound %d remote-tracking lock file(s):\n' "${#lock_files[@]}"
    printf '  %s\n' "${lock_files[@]}"
    printf '\nRemove these lock files and run "git fetch %s --prune"? [y/N] ' "$remote_name"
    read -r confirmation

    case "$confirmation" in
        y|Y|yes|YES|Yes)
            ;;
        *)
            printf 'Cancelled. No files were changed.\n'
            exit 0
            ;;
    esac

    for lock_file in "${lock_files[@]}"; do
        rm -- "$lock_file"
        printf 'Removed: %s\n' "$lock_file"
    done
fi

# Even with no lock files on disk right now, a GUI client's background fetch
# can re-create one a moment later, so a single fetch attempt can still lose
# the race. Retry with a short backoff instead of failing on the first hit.
max_attempts=5
attempt=1
printf '\nRetrying prune...\n'
while true; do
    if git fetch "$remote_name" --prune; then
        printf 'Prune completed successfully.\n'
        break
    fi

    if (( attempt >= max_attempts )); then
        printf '\nGave up after %d attempts: still losing the lock race.\n' "$max_attempts" >&2
        if [[ -n "$gui_git_clients" ]]; then
            printf 'A GUI Git client is running and may be the cause; quitting it and re-running may fix it.\n' >&2
        fi

        # Repeated, deterministic failure (not a one-off race) usually means
        # two remote-tracking refs whose names differ only by case collide on
        # a case-insensitive filesystem (e.g. "Feature/x" vs "feature/x" on
        # macOS/APFS) — the second ref's lock file resolves to the same path
        # as the first's, so it fails every time, not just intermittently.
        # Remote-tracking refs are pure cache, so wiping and refetching is
        # safe: it never touches local branches, commits, or uncommitted work.
        printf '\nThis repeated, non-intermittent failure often means two remote-tracking refs\n' >&2
        printf 'differ only by case (e.g. "Feature/x" vs "feature/x") and collide on a\n' >&2
        printf 'case-insensitive filesystem. Wipe and rebuild the local "%s" ref cache\n' "$remote_name" >&2
        printf '(safe: only removes cached remote-tracking refs, not local branches/commits)? [y/N] ' >&2
        read -r rebuild_confirmation

        case "$rebuild_confirmation" in
            y|Y|yes|YES|Yes)
                ;;
            *)
                printf 'Cancelled. No files were changed.\n'
                exit 1
                ;;
        esac

        find "$remote_refs_dir" -type f -name '*.lock' -delete
        rm -rf "$remote_refs_dir"

        packed_refs_file="${git_common_dir}/packed-refs"
        if [[ -f "$packed_refs_file" ]]; then
            grep -v " refs/remotes/${remote_name}/" "$packed_refs_file" > "${packed_refs_file}.tmp" || true
            mv "${packed_refs_file}.tmp" "$packed_refs_file"
        fi

        printf '\nRebuilding "%s" ref cache via fresh fetch...\n' "$remote_name"
        git fetch "$remote_name"
        printf 'Rebuild completed successfully.\n'
        exit 0
    fi

    printf 'Attempt %d/%d failed (ref still locked by another process), retrying in 2s...\n' "$attempt" "$max_attempts" >&2
    sleep 2
    ((attempt++))
done
)