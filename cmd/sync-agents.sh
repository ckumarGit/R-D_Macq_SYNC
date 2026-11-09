#!/usr/bin/env bash
# Replaces .github, .claude and _brain at the root of every git repo under /projects (and ~/projects)
# with the copies from /workspace/git.test_fw_support. Old folders are moved to a backup, not deleted.
#
# Usage: sync-agents.sh [--dry-run] [--yes] [repo-name ...]
# Example:
#           bash /cmd/sync-agents.sh --dry-run cgmde.everest-helm-apps
#           bash /cmd/sync-agents.sh cgmde.everest-helm-apps
#
# Commands used:
#   git -C <dir> rev-parse --show-toplevel     # find repo roots under the project folders
#   git -C <repo> ls-files -- <item>           # count tracked files before replacing
#   mkdir -p, mv <repo>/<item> <backup>        # move the old folder to the backup
#   cp -a <source>/<item> <repo>/<item>        # copy in the fresh folder
#   find ... -name __pycache__ -exec rm -rf    # drop copied Python caches

set -euo pipefail

SOURCE_ROOT="/workspace/git.test_fw_support"
PROJECT_ROOTS=("/projects" "$HOME/projects")
ITEMS=(.github .claude _brain)
BACKUP_ROOT="$HOME/.sync-agents-backup/$(date +%Y%m%d-%H%M%S)"
DRY_RUN=0
ASSUME_YES=0
NAMES=()

usage() {
    sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN=1 ;;
        --yes) ASSUME_YES=1 ;;
        -h|--help) usage; exit 0 ;;
        -*) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
        *) NAMES+=("$1") ;;
    esac
    shift
done

for item in "${ITEMS[@]}"; do
    if [[ ! -d "$SOURCE_ROOT/$item" ]]; then
        printf 'Source folder not found: %s\n' "$SOURCE_ROOT/$item" >&2
        exit 1
    fi
done

wanted() {
    local n
    [[ ${#NAMES[@]} -eq 0 ]] && return 0
    for n in "${NAMES[@]}"; do
        [[ "$n" == "$1" ]] && return 0
    done
    return 1
}

repos=()
seen=" "
for root in "${PROJECT_ROOTS[@]}"; do
    [[ -d "$root" ]] || continue
    for dir in "$root"/*/; do
        [[ -d "$dir" ]] || continue
        dir=$(cd "$dir" && pwd -P)
        [[ "$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null || true)" == "$dir" ]] || continue
        wanted "$(basename "$dir")" || continue
        [[ "$seen" == *" $dir "* ]] && continue
        seen="$seen$dir "
        repos+=("$dir")
    done
done

if [[ ${#repos[@]} -eq 0 ]]; then
    printf 'No matching git repositories found under: %s\n' "${PROJECT_ROOTS[*]}" >&2
    exit 1
fi

printf 'Source: %s (%s)\n\n' "$SOURCE_ROOT" "${ITEMS[*]}"
tracked_total=0
for repo in "${repos[@]}"; do
    printf '%s\n' "$repo"
    for item in "${ITEMS[@]}"; do
        if [[ -e "$repo/$item" ]]; then
            tracked=$(git -C "$repo" ls-files -- "$item" | wc -l | tr -d ' ')
            total=$(find "$repo/$item" -type f | wc -l | tr -d ' ')
            tracked_total=$((tracked_total + tracked))
            printf '  %-8s replace (%s file(s) now, %s tracked by this repo)\n' "$item" "$total" "$tracked"
        else
            printf '  %-8s add\n' "$item"
        fi
    done
done

printf '\nOld folders will be moved to: %s\n' "$BACKUP_ROOT"
if [[ "$tracked_total" -gt 0 ]]; then
    printf 'WARNING: %s file(s) tracked by the repos (for example workflows) will be removed and show as deleted in git status.\n' "$tracked_total"
    printf '         Do not commit those deletions. Restore one with: git -C <repo> checkout HEAD -- <path>\n'
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '\nDry run: nothing was changed.\n'
    exit 0
fi

if [[ "$ASSUME_YES" -ne 1 ]]; then
    read -r -p "Replace these folders in ${#repos[@]} repo(s)? [y/N]: " reply
    case "$reply" in
        y|Y|yes|YES) ;;
        *) printf 'Nothing was changed.\n'; exit 0 ;;
    esac
fi

for repo in "${repos[@]}"; do
    backup="$BACKUP_ROOT/$(basename "$repo")"
    for item in "${ITEMS[@]}"; do
        if [[ -e "$repo/$item" ]]; then
            mkdir -p -- "$backup"
            mv -- "$repo/$item" "$backup/$item"
        fi
        cp -a -- "$SOURCE_ROOT/$item" "$repo/$item"
        find "$repo/$item" -type d -name __pycache__ -prune -exec rm -rf {} +
    done
    printf 'Synced %s\n' "$repo"
done

printf '\nDone. Old folders are in %s\n' "$BACKUP_ROOT"
