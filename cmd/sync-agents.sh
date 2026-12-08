#!/usr/bin/env bash
# Syncs .github, .claude and _brain from /workspace/git.test_fw_support into the root of every
# git repo under /projects (and ~/projects). Old files go to a backup, never deleted.
# Backup: ~/.sync-agents-backup/<timestamp>/<repo>/
#
# Usage: sync-agents.sh [--dry-run] [--yes] [--mode replace|merge] [repo-name ...]
#   --mode replace  Whole folder moved to backup, fresh copy put in its place.
#                   Repo-only files (e.g. .github/workflows) leave the repo; tracked ones show as deleted.
#   --mode merge    Source files copied into the existing folder. Repo-only files are kept.
#                   Same-path files are backed up, then overwritten; tracked ones show as modified.
#                   New files show as untracked.
#   --yes           Skip the prompt. Without --mode it uses replace.
#   --dry-run       Show the plan only, change nothing. Without --mode it shows both modes.
#   (no --mode)     Prompt asks: [r]eplace folders, [m]erge files, [N]o. Enter = No, nothing changes.
#   (with --mode)   Prompt is a plain [y/N] for that mode.
# Examples:
#   bash /cmd/sync-agents.sh --dry-run --mode merge cgmde.everest-helm-apps
#   bash /cmd/sync-agents.sh cgmde.everest-helm-apps     # asks r/m/N
#   bash /cmd/sync-agents.sh --yes                       # replace, no prompt
#   bash /cmd/sync-agents.sh --yes --mode merge          # merge, no prompt
#
# Commands used:
#   git -C <dir> rev-parse --show-toplevel     # find repo roots under the project folders
#   git -C <repo> ls-files -- <item>           # count tracked files before changing them
#   find <item> ! -type d, comm                # compare source and repo file lists (merge plan)
#   mkdir -p, mv <repo>/<path> <backup>        # move the old folder or file to the backup
#   cp -a <source>/<path> <repo>/<path>        # copy in the fresh folder or file
#   find ... -name __pycache__ -exec rm -rf    # drop copied Python caches

set -euo pipefail

SOURCE_ROOT="/workspace/git.test_fw_support"
PROJECT_ROOTS=("/projects" "$HOME/projects")
ITEMS=(.github .claude _brain)
BACKUP_ROOT="$HOME/.sync-agents-backup/$(date +%Y%m%d-%H%M%S)"
DRY_RUN=0
ASSUME_YES=0
MODE=""
NAMES=()
export LC_ALL=C

usage() {
    sed -n '2,/^# Commands used/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN=1 ;;
        --yes) ASSUME_YES=1 ;;
        --mode)
            MODE="${2:-}"
            [[ "$MODE" == replace || "$MODE" == merge ]] || { printf 'Invalid --mode: %s (use replace or merge)\n' "$MODE" >&2; exit 2; }
            shift ;;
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

src_files() {
    (cd "$SOURCE_ROOT/$1" && find . ! -type d ! -path '*/__pycache__/*' | sed 's|^\./||' | sort)
}

dst_files() {
    (cd "$1/$2" && find . ! -type d | sed 's|^\./||' | sort)
}

tracked_files() {
    git -C "$1" ls-files -- "$2" | sed "s|^$2/||" | sort
}

show_plan() {
    local mode=$1 repo item tracked total new over kept over_tracked tracked_total=0
    printf 'Mode: %s\n' "$mode"
    for repo in "${repos[@]}"; do
        printf '%s\n' "$repo"
        for item in "${ITEMS[@]}"; do
            if [[ ! -e "$repo/$item" ]]; then
                printf '  %-8s add\n' "$item"
            elif [[ "$mode" == merge && -d "$repo/$item" ]]; then
                new=$(comm -23 <(src_files "$item") <(dst_files "$repo" "$item") | wc -l | tr -d ' ')
                over=$(comm -12 <(src_files "$item") <(dst_files "$repo" "$item") | wc -l | tr -d ' ')
                kept=$(comm -13 <(src_files "$item") <(dst_files "$repo" "$item") | wc -l | tr -d ' ')
                over_tracked=$(comm -12 <(comm -12 <(src_files "$item") <(dst_files "$repo" "$item")) \
                    <(tracked_files "$repo" "$item") | wc -l | tr -d ' ')
                tracked_total=$((tracked_total + over_tracked))
                printf '  %-8s merge (%s new, %s overwrite, %s kept, %s overwrite tracked)\n' \
                    "$item" "$new" "$over" "$kept" "$over_tracked"
            else
                tracked=$(git -C "$repo" ls-files -- "$item" | wc -l | tr -d ' ')
                total=$(find "$repo/$item" -type f | wc -l | tr -d ' ')
                tracked_total=$((tracked_total + tracked))
                printf '  %-8s replace (%s file(s) now, %s tracked by this repo)\n' "$item" "$total" "$tracked"
            fi
        done
    done

    if [[ "$mode" == merge ]]; then
        printf '\nOverwritten files will be moved to: %s\n' "$BACKUP_ROOT"
        if [[ "$tracked_total" -gt 0 ]]; then
            printf 'WARNING: %s file(s) tracked by the repos will be overwritten and show as modified in git status.\n' "$tracked_total"
            printf '         Do not commit those changes. Restore one with: git -C <repo> checkout HEAD -- <path>\n'
        fi
    else
        printf '\nOld folders will be moved to: %s\n' "$BACKUP_ROOT"
        if [[ "$tracked_total" -gt 0 ]]; then
            printf 'WARNING: %s file(s) tracked by the repos (for example workflows) will be removed and show as deleted in git status.\n' "$tracked_total"
            printf '         Do not commit those deletions. Restore one with: git -C <repo> checkout HEAD -- <path>\n'
        fi
    fi
}

merge_item() {
    local repo=$1 item=$2 backup=$3 rel
    while IFS= read -r rel; do
        if [[ -e "$repo/$item/$rel" || -L "$repo/$item/$rel" ]]; then
            mkdir -p -- "$(dirname -- "$backup/$item/$rel")"
            mv -- "$repo/$item/$rel" "$backup/$item/$rel"
        fi
        mkdir -p -- "$(dirname -- "$repo/$item/$rel")"
        cp -a -- "$SOURCE_ROOT/$item/$rel" "$repo/$item/$rel"
    done < <(src_files "$item")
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

[[ -z "$MODE" && "$ASSUME_YES" -eq 1 && "$DRY_RUN" -ne 1 ]] && MODE=replace

printf 'Source: %s (%s)\n\n' "$SOURCE_ROOT" "${ITEMS[*]}"
if [[ -n "$MODE" ]]; then
    show_plan "$MODE"
else
    show_plan replace
    printf '\n'
    show_plan merge
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '\nDry run: nothing was changed.\n'
    exit 0
fi

if [[ "$ASSUME_YES" -ne 1 ]]; then
    printf '\n'
    if [[ -z "$MODE" ]]; then
        read -r -p "Sync ${#repos[@]} repo(s): [r]eplace folders, [m]erge files, [N]o: " reply
        case "$reply" in
            r|R|replace) MODE=replace ;;
            m|M|merge) MODE=merge ;;
            *) printf 'Nothing was changed.\n'; exit 0 ;;
        esac
    else
        if [[ "$MODE" == merge ]]; then
            prompt="Merge files into ${#repos[@]} repo(s)? [y/N]: "
        else
            prompt="Replace these folders in ${#repos[@]} repo(s)? [y/N]: "
        fi
        read -r -p "$prompt" reply
        case "$reply" in
            y|Y|yes|YES) ;;
            *) printf 'Nothing was changed.\n'; exit 0 ;;
        esac
    fi
fi

for repo in "${repos[@]}"; do
    backup="$BACKUP_ROOT/$(basename "$repo")"
    for item in "${ITEMS[@]}"; do
        if [[ "$MODE" == merge && -d "$repo/$item" ]]; then
            merge_item "$repo" "$item" "$backup"
            continue
        fi
        if [[ -e "$repo/$item" ]]; then
            mkdir -p -- "$backup"
            mv -- "$repo/$item" "$backup/$item"
        fi
        cp -a -- "$SOURCE_ROOT/$item" "$repo/$item"
        find "$repo/$item" -type d -name __pycache__ -prune -exec rm -rf {} +
    done
    printf 'Synced %s\n' "$repo"
done

printf '\nDone (%s). Old files are in %s\n' "$MODE" "$BACKUP_ROOT"
