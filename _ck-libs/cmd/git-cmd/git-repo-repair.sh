#!/bin/bash
# Detect and repair local Git repository damage in the repository that contains
# the current directory: stale remote-ref locks (from git-lock-fix), "mmap failed:
# No such device" (from fix-git-mmap.sh), empty or broken objects, packs, and
# remote-tracking refs, and ref names that clash by case (switch to reftable).
# Written for /bin/bash 3.2 (macOS). Run with --help.
#
# Commands used:
#   cp -Rp <git-dir> <backup>                        # back up the Git directory before changes
#   find, mv/rm under .git                           # quarantine broken objects/packs, drop bad remote refs
#   git config, git refs migrate --ref-format=...    # adjust settings, switch ref storage for case clashes
#   git fetch, git ls-remote                         # refetch from the remote
#   git fsck                                         # check the result
#   kill, git clone, mv <repo> <repo>-pre-reclone-*  # mode 2: fresh clone in place of the old folder

set -uo pipefail

REMOTE="origin"
ASSUME_YES=0
DRY_RUN=0
FIX_MMAP=0
GLOBAL_MMAP_CONFIG=0
FORCE_REFTABLE=0
MODE=""
REFTABLE_MIN_GIT="2.46"
REF_FORMAT="files"
MAX_FETCH_ATTEMPTS=5
MAX_FETCH_ROUNDS=3
MAX_FSCK_CYCLES=3
SHOW_LIMIT=20

REPO_ROOT=""
GIT_DIR_PATH=""
GIT_COMMON=""
NEW_REPO=""
WORK=""
BACKUP_DIR=""
QUARANTINE_DIR=""
LOG_DIR=""
GUI_CLIENTS=""
MMAP_DETECTED=0
MMAP_DONE=0
REFETCH_DONE=0
GRAPH_QUARANTINED=0
MIDX_QUARANTINED=0
CASE_SKIP=0
REBUILD_DONE=0
FETCH_FAIL_CLASS=""
FETCH_FAILED=0
FSCK_STATE="not run"
LOCAL_PROBLEMS=0
OPEN_ITEMS=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [--repair | --reclone] [--remote NAME] [--yes] [--dry-run] [--fix-mmap] [--global-mmap-config] [--reftable] [-h|--help]

At the start you choose one of two modes (or pass --repair / --reclone):

1) Repair: finds and repairs local Git repository damage in the repository
   that holds the current directory:
  - stale lock files under refs/remotes/<remote>
  - empty pack files and empty loose objects (moved to a quarantine folder)
  - empty, invalid, all-zero, or dangling remote-tracking refs (removed;
    they are a cache and are fetched again)
  - "mmap failed: No such device" (packed-refs is split into loose refs)
  - stale commit-graph / multi-pack-index files (moved to the quarantine folder)
  - remote branch names that differ only by case (skipped during fetch)
  - branch or folder names that differ only by case, which make every
    fetch --prune delete and re-add the same branches (for example
    Feature/X and feature/X). Fixed by switching this repository's ref
    storage to reftable (Git $REFTABLE_MIN_GIT+, after asking; undo:
    git refs migrate --ref-format=files)
Then it refetches from the remote and checks the result with git fsck.
It never clones. If it cannot fix the repository, run again and choose 2.

Local branches and tags are never changed. Before any change, the whole Git
directory is copied to ../<repo>-git-backup-YYYYMMDD-HHMMSS.

2) Fresh clone: stops Git processes that use this repository, clones the
   remote next to it, copies local branches and settings into the clone,
   deletes linked worktrees (after you type DELETE), then renames this folder
   to ../<repo>-pre-reclone-YYYYMMDD-HHMMSS and puts the clone in its place.
   The main folder is renamed, never deleted. You must type the repository
   name to confirm; --yes does not skip this.

Options:
  --repair               Choose mode 1 without asking
  --reclone              Choose mode 2 without asking
  --remote NAME          Remote to repair and fetch from (default: origin)
  --yes                  Do not ask before each step (mode 1 if no mode given)
  --dry-run              Only report problems or the plan; change nothing
  --fix-mmap             Run the mmap fix even if the error was not seen
  --global-mmap-config   Also set core.packedGitWindowSize 0 in ~/.gitconfig
                         (implies --fix-mmap)
  --reftable             Switch ref storage to reftable even if no case clash
                         was found
  -h, --help             Show this help

Exit codes: 0 repository healthy, 1 not fully repaired, 2 blocked or declined.
EOF
}

say() { printf '%s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
section() { printf '\n== %s ==\n' "$*"; }

count_lines() {
    if [ -s "$1" ]; then awk 'END { print NR }' "$1"; else printf '0\n'; fi
}

# Print up to SHOW_LIMIT lines of a file, showing paths relative to the Git directory.
show_list() {
    local total
    total=$(count_lines "$1")
    awk -v p="$GIT_COMMON/" -v limit="$SHOW_LIMIT" '
        NR > limit { exit }
        {
            line = $0
            i = index(line, p)
            if (i > 0) line = substr(line, 1, i - 1) substr(line, i + length(p))
            print "    " line
        }' "$1"
    if [ "$total" -gt "$SHOW_LIMIT" ]; then
        say "    ... and $((total - SHOW_LIMIT)) more"
    fi
}

note_change() {
    printf '%s\n' "$*" >> "$WORK/changes"
    say "  done: $*"
}

note_manual() { printf '%s\n' "$*" >> "$WORK/manual"; }

g() { git -C "$REPO_ROOT" -c gc.auto=0 -c maintenance.auto=false "$@"; }

gnew() { git -C "$NEW_REPO" -c gc.auto=0 -c maintenance.auto=false "$@"; }

note_reclone() { printf '%s\n' "$*" >> "$WORK/reclone_manual"; }

is_hex_oid() {
    case ${#1} in 40|64) ;; *) return 1 ;; esac
    case "$1" in *[!0-9a-f]*) return 1 ;; esac
    return 0
}

is_zero_oid() {
    case "$1" in *[!0]*) return 1 ;; esac
    return 0
}

git_at_least() {
    git version | awk -v need="$1" '{
        split($3, h, "."); split(need, n, ".")
        exit !(h[1] + 0 > n[1] + 0 || (h[1] + 0 == n[1] + 0 && h[2] + 0 >= n[2] + 0))
    }'
}

# Reads the config file directly: older Git prints "--show-ref-format" back instead of failing.
detect_ref_format() {
    REF_FORMAT=$(git config --file "$GIT_COMMON/config" --get extensions.refStorage 2>/dev/null)
    [ -n "$REF_FORMAT" ] || REF_FORMAT=files
}

confirm() {
    local answer=""
    if [ "$ASSUME_YES" -eq 1 ]; then
        say "$1 [y/N] yes (--yes)"
        return 0
    fi
    printf '%s [y/N] ' "$1"
    read -r answer || answer=""
    case "$answer" in y|Y|yes|YES|Yes) return 0 ;; esac
    return 1
}

require_confirm() {
    confirm "$1" && return 0
    say "Declined. Stopping here."
    finish 2
}

finish() {
    if [ -n "$BACKUP_DIR" ]; then
        final_report
    fi
    exit "$1"
}

parse_args() {
    while [ $# -gt 0 ]; do
        case "$1" in
            --remote)
                if [ $# -lt 2 ]; then
                    printf 'Error: --remote needs a value.\n' >&2
                    exit 2
                fi
                REMOTE=$2
                shift 2
                ;;
            --remote=*) REMOTE=${1#--remote=}; shift ;;
            --yes) ASSUME_YES=1; shift ;;
            --dry-run) DRY_RUN=1; shift ;;
            --fix-mmap) FIX_MMAP=1; shift ;;
            --global-mmap-config) GLOBAL_MMAP_CONFIG=1; FIX_MMAP=1; shift ;;
            --reftable) FORCE_REFTABLE=1; shift ;;
            --repair) MODE=repair; shift ;;
            --reclone) MODE=reclone; shift ;;
            -h|--help) usage; exit 0 ;;
            *)
                printf 'Error: unknown option: %s\n\n' "$1" >&2
                usage >&2
                exit 2
                ;;
        esac
    done
    case "$REMOTE" in
        ""|-*|/*|*/|*..*|*[[:space:]]*)
            printf 'Error: invalid remote name: %s\n' "$REMOTE" >&2
            exit 2
            ;;
    esac
}

# Falls back to reading .git / gitdir / commondir directly when corruption breaks git rev-parse.
find_repo() {
    local dir line path common_rel=""
    if REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null) && [ -n "$REPO_ROOT" ] &&
        GIT_COMMON=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) &&
        GIT_DIR_PATH=$(git rev-parse --path-format=absolute --git-dir 2>/dev/null); then
        return 0
    fi
    say "git rev-parse failed; looking for the repository on disk instead."
    REPO_ROOT=""
    GIT_COMMON=""
    GIT_DIR_PATH=""
    dir=$(pwd -P)
    while :; do
        if [ -d "$dir/.git" ]; then
            REPO_ROOT=$dir
            GIT_DIR_PATH="$dir/.git"
            break
        fi
        if [ -f "$dir/.git" ]; then
            line=""
            IFS= read -r line < "$dir/.git" || true
            case "$line" in
                "gitdir: "*) path=${line#gitdir: } ;;
                *) return 1 ;;
            esac
            case "$path" in /*) ;; *) path="$dir/$path" ;; esac
            REPO_ROOT=$dir
            GIT_DIR_PATH=$path
            break
        fi
        [ "$dir" = "/" ] && return 1
        dir=$(dirname "$dir")
    done
    GIT_COMMON=$GIT_DIR_PATH
    if [ -f "$GIT_DIR_PATH/commondir" ]; then
        IFS= read -r common_rel < "$GIT_DIR_PATH/commondir" || true
        case "$common_rel" in
            "") ;;
            /*) GIT_COMMON=$common_rel ;;
            *) GIT_COMMON="$GIT_DIR_PATH/$common_rel" ;;
        esac
    fi
    [ -d "$GIT_DIR_PATH" ] && [ -d "$GIT_COMMON" ] || return 1
    GIT_DIR_PATH=$(cd "$GIT_DIR_PATH" && pwd -P) && GIT_COMMON=$(cd "$GIT_COMMON" && pwd -P)
}

list_git_processes() {
    local pid cmd
    ps -ax -o pid= -o comm= 2>/dev/null | awk -v self="$$" '
        {
            pid = $1
            $1 = ""
            sub(/^ +/, "")
            name = $0
            sub(/^.*\//, "", name)
            if (pid != self && (name == "git" || name ~ /^git-/)) print pid
        }' |
    while read -r pid; do
        cmd=$(ps -p "$pid" -o command= 2>/dev/null) || continue
        case "$cmd" in
            # Long-lived helpers that never write refs or objects.
            *fsmonitor--daemon*|*credential-cache--daemon*) continue ;;
        esac
        printf '  %s %s\n' "$pid" "$cmd"
    done
}

# Match on the executable path only; full command lines can contain repo paths like ~/SourceTree/.
list_gui_clients() {
    ps -ax -o pid= -o comm= 2>/dev/null | awk -v self="$$" '
        {
            pid = $1
            $1 = ""
            sub(/^ +/, "")
            if (pid != self && tolower($0) ~ /sourcetree|github desktop|fork\.app|gitkraken/) print "  " pid " " $0
        }'
}

check_processes() {
    local procs tries=1
    procs=$(list_git_processes)
    # Editors run short git commands all the time; give them a moment to finish.
    while [ -n "$procs" ] && [ "$1" = "modify" ] && [ "$tries" -lt 3 ]; do
        sleep 2
        tries=$((tries + 1))
        procs=$(list_git_processes)
    done
    if [ -n "$procs" ]; then
        printf '\nAnother Git process is running:\n%s\n' "$procs" >&2
        if [ "$1" = "modify" ]; then
            printf 'Refusing to change the repository while Git is running. Wait for it to finish, then run again.\n' >&2
            finish 2
        fi
        warn "the diagnosis below may be affected by the running Git process."
    fi
    GUI_CLIENTS=$(list_gui_clients)
}

scan_locks() {
    local rdir="$GIT_COMMON/refs/remotes/$REMOTE"
    : > "$WORK/remote_locks"
    if [ -d "$rdir" ]; then
        find "$rdir" -type f -name '*.lock' | sort > "$WORK/remote_locks"
    fi
    if [ -f "$GIT_COMMON/packed-refs.lock" ]; then
        printf '%s\n' "$GIT_COMMON/packed-refs.lock" >> "$WORK/remote_locks"
    fi
    {
        find "$GIT_COMMON/refs" -type f -name '*.lock' | grep -vF "$rdir/"
        find "$GIT_COMMON" -maxdepth 1 -type f -name '*.lock' ! -name 'packed-refs.lock'
        if [ "$GIT_DIR_PATH" != "$GIT_COMMON" ]; then
            find "$GIT_DIR_PATH" -maxdepth 1 -type f -name '*.lock'
        fi
        if [ -d "$GIT_COMMON/reftable" ]; then
            find "$GIT_COMMON/reftable" -maxdepth 1 -type f -name '*.lock'
        fi
    } 2>/dev/null | sort -u > "$WORK/other_locks"
}

scan_empty_files() {
    local pack_dir="$GIT_COMMON/objects/pack" obj="$GIT_COMMON/objects" info="$GIT_COMMON/objects/info" f d
    : > "$WORK/empty_pack"
    : > "$WORK/orphan_idx"
    : > "$WORK/empty_loose"
    : > "$WORK/empty_graph"
    if [ -d "$pack_dir" ]; then
        find "$pack_dir" -maxdepth 1 -type f -size 0 \( -name 'pack-*.pack' -o -name 'pack-*.idx' \
            -o -name 'pack-*.rev' -o -name 'pack-*.bitmap' -o -name 'pack-*.keep' \
            -o -name 'pack-*.promisor' -o -name 'multi-pack-index*' \) | sort > "$WORK/empty_pack"
        find "$pack_dir" -maxdepth 1 -type f -name 'pack-*.idx' | while IFS= read -r f; do
            [ -e "${f%.idx}.pack" ] || printf '%s\n' "$f"
        done > "$WORK/orphan_idx"
    fi
    if [ -d "$obj" ]; then
        find "$obj" -mindepth 2 -maxdepth 2 -type f -size 0 | while IFS= read -r f; do
            d=${f%/*}
            case "${d##*/}" in [0-9a-f][0-9a-f]) printf '%s\n' "$f" ;; esac
        done | sort > "$WORK/empty_loose"
    fi
    if [ -d "$info" ]; then
        find "$info" -type f -size 0 \( -name 'commit-graph' -o -name 'commit-graph-chain' \
            -o -name 'graph-*.graph' \) | sort > "$WORK/empty_graph"
    fi
}

plan_object_quarantine() {
    local plan="$WORK/obj_plan" pack_dir="$GIT_COMMON/objects/pack" info="$GIT_COMMON/objects/info" base f
    : > "$plan"
    : > "$WORK/nonempty_packs"
    scan_empty_files
    grep -E '/pack-[^/]*\.(pack|idx)$' "$WORK/empty_pack" | cat - "$WORK/orphan_idx" |
        sed -E 's/\.(pack|idx)$//' | sort -u > "$WORK/broken_bases"
    while IFS= read -r base; do
        for f in "$base".*; do
            [ -f "$f" ] || continue
            printf '%s\n' "$f" >> "$plan"
            case "$f" in
                *.pack) if [ -s "$f" ]; then printf '%s\n' "$f" >> "$WORK/nonempty_packs"; fi ;;
            esac
        done
    done < "$WORK/broken_bases"
    while IFS= read -r f; do
        case "$f" in
            # Empty .keep/.promisor files next to a healthy pack are normal (manual keeps, partial clones).
            *.keep|*.promisor) continue ;;
        esac
        printf '%s\n' "$f" >> "$plan"
    done < "$WORK/empty_pack"
    cat "$WORK/empty_loose" "$WORK/empty_graph" >> "$plan"
    if [ -s "$WORK/broken_bases" ] && [ -f "$pack_dir/multi-pack-index" ]; then
        while IFS= read -r base; do
            if grep -aqF "${base##*/}" "$pack_dir/multi-pack-index"; then
                printf '%s\n' "$pack_dir/multi-pack-index" >> "$plan"
                find "$pack_dir" -maxdepth 1 -type f -name 'multi-pack-index-*' >> "$plan"
                break
            fi
        done < "$WORK/broken_bases"
    fi
    # A commit-graph lists commit ids, not pack names, so any lost object makes it suspect.
    if [ -s "$WORK/broken_bases" ] || [ -s "$WORK/empty_loose" ]; then
        if [ -f "$info/commit-graph" ]; then printf '%s\n' "$info/commit-graph" >> "$plan"; fi
        if [ -d "$info/commit-graphs" ]; then printf '%s\n' "$info/commit-graphs" >> "$plan"; fi
    fi
    sort -u "$plan" -o "$plan"
    grep -E '\.(keep|promisor)$' "$WORK/empty_pack" | grep -vxF -f "$plan" > "$WORK/lone_keep_promisor"
}

# Writes "status ref oid source" lines; status is ok, symref, empty, invalid, zero, or missing.
scan_refs() {
    local raw="$WORK/refs_raw" ref content sha rest
    : > "$raw"
    : > "$WORK/missing_oids"
    # Reftable keeps refs in binary tables; .git/refs/ is only a stub there.
    if [ "$REF_FORMAT" = "reftable" ]; then
        g for-each-ref --format='%(objectname) %(refname)' 2>/dev/null | while read -r sha ref; do
            classify_ref_value "$ref" "$sha" reftable
        done >> "$raw"
    elif [ -d "$GIT_COMMON/refs" ]; then
        (cd "$GIT_COMMON" && find refs -type f ! -name '*.lock') | sort > "$WORK/loose_ref_names"
    else
        : > "$WORK/loose_ref_names"
    fi
    if [ "$REF_FORMAT" = "files" ]; then
        while IFS= read -r ref; do
            if [ ! -s "$GIT_COMMON/$ref" ]; then
                printf 'empty %s - loose\n' "$ref"
                continue
            fi
            content=""
            IFS= read -r content < "$GIT_COMMON/$ref" || true
            classify_ref_value "$ref" "$content" loose
        done < "$WORK/loose_ref_names" >> "$raw"
    fi
    if [ "$REF_FORMAT" = "files" ] && [ -f "$GIT_COMMON/packed-refs" ]; then
        while read -r sha ref rest; do
            case "$sha" in ""|"#"*|"^"*) continue ;; esac
            [ -n "$ref" ] || continue
            [ -f "$GIT_COMMON/$ref" ] && continue
            classify_ref_value "$ref" "$sha" packed
        done < "$GIT_COMMON/packed-refs" >> "$raw"
    fi
    awk '$1 == "check" { print $3 }' "$raw" | sort -u > "$WORK/oids_to_check"
    if [ -s "$WORK/oids_to_check" ]; then
        if g cat-file --batch-check='%(objectname) %(objecttype)' < "$WORK/oids_to_check" \
            > "$WORK/batch_out" 2> "$WORK/batch_err"; then
            awk '$2 == "missing" { print $1 }' "$WORK/batch_out" > "$WORK/missing_oids"
        else
            while IFS= read -r sha; do
                g cat-file -e "$sha" 2>/dev/null || printf '%s\n' "$sha"
            done < "$WORK/oids_to_check" > "$WORK/missing_oids"
        fi
    fi
    awk -v mf="$WORK/missing_oids" '
        BEGIN { while ((getline l < mf) > 0) miss[l] = 1 }
        $1 == "check" { $1 = ($3 in miss) ? "missing" : "ok" }
        { print }' "$raw" > "$WORK/refs_scan"
    split_ref_problems
}

classify_ref_value() {
    local ref=$1 value=$2 source=$3 oid
    case "$value" in
        "ref: "*) printf 'symref %s - %s\n' "$ref" "$source"; return ;;
    esac
    oid=${value%%[[:space:]]*}
    if ! is_hex_oid "$oid"; then
        printf 'invalid %s - %s\n' "$ref" "$source"
    elif is_zero_oid "$oid"; then
        printf 'zero %s %s %s\n' "$ref" "$oid" "$source"
    else
        printf 'check %s %s %s\n' "$ref" "$oid" "$source"
    fi
}

split_ref_problems() {
    local p="refs/remotes/$REMOTE/"
    awk -v p="$p" '$1 != "ok" && $1 != "symref" && index($2, p) == 1' "$WORK/refs_scan" > "$WORK/bad_remote"
    awk '$1 != "ok" && $1 != "symref" && index($2, "refs/heads/") == 1' "$WORK/refs_scan" > "$WORK/bad_local"
    awk -v p="$p" '$1 != "ok" && $1 != "symref" && index($2, p) != 1 && index($2, "refs/heads/") != 1' \
        "$WORK/refs_scan" > "$WORK/bad_other"
}

pretty_refs() {
    awk '{ printf "%s  (%s, %s)\n", $2, $1, $4 }' "$1"
}

check_head_file() {
    local content=""
    : > "$WORK/bad_head"
    # With reftable, HEAD lives in the tables and the HEAD file is a placeholder.
    [ "$REF_FORMAT" = "files" ] || return 0
    if [ ! -s "$GIT_DIR_PATH/HEAD" ]; then
        printf '%s/HEAD is empty or missing\n' "$GIT_DIR_PATH" > "$WORK/bad_head"
        return
    fi
    IFS= read -r content < "$GIT_DIR_PATH/HEAD" || true
    case "$content" in
        "ref: refs/"*) ;;
        *) is_hex_oid "${content%%[[:space:]]*}" ||
            printf '%s/HEAD has invalid content\n' "$GIT_DIR_PATH" > "$WORK/bad_head" ;;
    esac
}

# Splits fsck errors into remote-ref lines, other ref lines, and object lines. Dangling lines are harmless.
classify_fsck() {
    tr '\r' '\n' < "$1" | awk -v p="refs/remotes/$REMOTE/" \
        -v rf="$WORK/fsck_remote" -v lf="$WORK/fsck_ref" -v of="$WORK/fsck_object" -v gf="$WORK/fsck_graph" '
        BEGIN { printf "" > rf; printf "" > lf; printf "" > of; printf "" > gf }
        /^dangling / || /^notice:/ || /^warning/ || /^Checking/ || /^Verifying/ || /^Sorting/ { next }
        seen[$0]++ { next }
        /commit-graph|multi-pack-index/ {
            print > gf
            for (i = 1; i <= NF; i++) if ((length($i) == 40 || length($i) == 64) && $i ~ /^[0-9a-f]+$/) graph[$i] = 1
            next
        }
        !/missing|broken link|invalid|badRefContent|bad object|error|fatal|corrupt|too small|is empty/ { next }
        index($0, p) > 0 { print > rf; next }
        /refs\// || /HEAD/ { print > lf; next }
        /^error: Could not read [0-9a-f]+$/ { unread[++n] = $0; next }
        { print > of }
        END {
            # "Could not read X" is only a graph problem when a commit-graph line names the same X.
            for (i = 1; i <= n; i++) {
                sha = unread[i]
                sub(/^error: Could not read /, "", sha)
                if (sha in graph) print unread[i] > gf; else print unread[i] > of
            }
        }'
    if [ "$2" -ne 0 ] && [ ! -s "$WORK/fsck_remote" ] && [ ! -s "$WORK/fsck_ref" ] &&
        [ ! -s "$WORK/fsck_object" ] && [ ! -s "$WORK/fsck_graph" ]; then
        printf 'git fsck exited with status %s\n' "$2" > "$WORK/fsck_object"
    fi
}

classify_fetch_log() {
    tr '\r' '\n' < "$1" > "$WORK/fetch_text"
    if grep -q 'mmap failed' "$WORK/fetch_text"; then
        echo mmap
    elif grep -qiE 'bad object|is too small|is empty|did not send all necessary objects|does not point to a valid object|unpack-objects failed|failed to read delta|invalid sha1 pointer|badRefContent|is corrupt|packfile .* cannot be accessed|inflate:|missing (blob|tree|commit|tag|object)' "$WORK/fetch_text"; then
        echo corruption
    elif grep -qiE 'case-insensitive filesystem|only differ in casing' "$WORK/fetch_text"; then
        echo case-collision
    elif grep -qiE 'cannot lock ref|unable to create .*\.lock|is at [0-9a-f]+ but expected' "$WORK/fetch_text"; then
        echo lock
    elif grep -qiE 'could not resolve host|authentication failed|permission denied|could not read from remote repository|unable to access|connection (refused|timed out|reset)|repository not found' "$WORK/fetch_text"; then
        echo network
    else
        echo unknown
    fi
}

summarize_fetch_failure() {
    local deleted
    say ""
    say "Fetch failed. Type of failure: $FETCH_FAIL_CLASS"
    say "Error lines (object ids replaced by <id>, with counts):"
    grep -E '^(error|fatal):' "$WORK/fetch_text" | sed -E 's/[0-9a-f]{40}([0-9a-f]{24})?/<id>/g' |
        sort | uniq -c | sort -rn > "$WORK/fetch_errors"
    show_list "$WORK/fetch_errors"
    deleted=$(grep -c '\[deleted\]' "$WORK/fetch_text")
    if [ "${deleted:-0}" -gt 0 ] && [ "$FETCH_FAIL_CLASS" = "case-collision" ]; then
        say "Note: prune removed $deleted remote branch(es). Many may be re-added at once because folder names differ only by case; that is noise, not damage."
    elif [ "${deleted:-0}" -gt 0 ]; then
        say "Note: prune still removed $deleted deleted remote branch(es). Pruning worked; the failure is something else."
    fi
    say "Full log: $1"
}

quarantine() {
    local src=$1 rel dest n=1
    rel=${src#"$GIT_COMMON"/}
    dest="$QUARANTINE_DIR/$rel"
    while [ -e "$dest" ]; do
        dest="$QUARANTINE_DIR/$rel.$n"
        n=$((n + 1))
    done
    if mkdir -p "$(dirname "$dest")" && mv "$src" "$dest"; then
        case "$rel" in
            objects/info/commit-graph*) GRAPH_QUARANTINED=1 ;;
            objects/pack/multi-pack-index*) MIDX_QUARANTINED=1 ;;
        esac
        note_change "quarantined $rel"
        return 0
    fi
    warn "could not move $src to the quarantine folder."
    return 1
}

# Removes packed-refs lines whose ref is listed in $1 or starts with prefix $2, with their peeled (^) lines.
drop_packed_refs() {
    local packed="$GIT_COMMON/packed-refs" tmp before after
    [ -f "$packed" ] || return 0
    tmp="$packed.repair-tmp"
    if ! awk -v lf="$1" -v pre="$2" '
        BEGIN { while ((getline l < lf) > 0) drop[l] = 1 }
        /^\^/ { if (!skip) print; next }
        /^#/ { skip = 0; print; next }
        {
            if (($2 in drop) || (pre != "" && index($2, pre) == 1)) { skip = 1; next }
            skip = 0
            print
        }' "$packed" > "$tmp"; then
        rm -f -- "$tmp"
        warn "could not rewrite packed-refs."
        return 1
    fi
    if cmp -s "$packed" "$tmp"; then
        rm -f -- "$tmp"
        return 0
    fi
    before=$(count_lines "$packed")
    after=$(count_lines "$tmp")
    mv "$tmp" "$packed" && note_change "removed $((before - after)) line(s) for $REMOTE from packed-refs"
}

remove_remote_refs() {
    local ref prefix="refs/remotes/$REMOTE/"
    while IFS= read -r ref; do
        case "$ref" in "$prefix"*) ;; *) continue ;; esac
        case "$ref" in *..*|*//*) continue ;; esac
        if [ "$REF_FORMAT" = "reftable" ]; then
            if g update-ref --no-deref -d "$ref"; then note_change "deleted $ref"; fi
            continue
        fi
        if [ -f "$GIT_COMMON/$ref" ]; then quarantine "$GIT_COMMON/$ref"; fi
        if [ -f "$GIT_COMMON/logs/$ref" ]; then quarantine "$GIT_COMMON/logs/$ref"; fi
    done < "$1"
    drop_packed_refs "$1" ""
}

diagnose() {
    local rc
    section "Diagnosis (read-only)"
    scan_locks
    plan_object_quarantine
    scan_refs
    check_head_file
    say "Running git fsck --connectivity-only ..."
    g fsck --connectivity-only --no-dangling --no-progress > "$WORK/fsck_quick.log" 2>&1
    rc=$?
    classify_fsck "$WORK/fsck_quick.log" "$rc"
    scan_case_clash
    { g for-each-ref --count=1 > /dev/null; g rev-parse -q --verify HEAD > /dev/null; } 2> "$WORK/probe.log"
    if grep -q 'mmap failed' "$WORK/probe.log" "$WORK/fsck_quick.log" "$WORK/batch_err" 2>/dev/null; then
        MMAP_DETECTED=1
    fi
}

summary_item() {
    local n
    n=$(count_lines "$2")
    printf '  %-48s %s\n' "$1:" "$n"
    if [ "$n" -gt 0 ]; then show_list "$2"; fi
}

print_summary() {
    pretty_refs "$WORK/bad_remote" > "$WORK/bad_remote_pretty"
    pretty_refs "$WORK/bad_local" > "$WORK/bad_local_pretty"
    pretty_refs "$WORK/bad_other" > "$WORK/bad_other_pretty"
    section "Summary"
    say "  Repository:  $REPO_ROOT"
    say "  Git dir:     $GIT_COMMON"
    say "  Remote:      $REMOTE"
    say "  Ref storage: $REF_FORMAT"
    summary_item "Stale lock files for $REMOTE (will be removed)" "$WORK/remote_locks"
    summary_item "Other lock files (left in place)" "$WORK/other_locks"
    summary_item "Empty or broken object files (quarantine)" "$WORK/obj_plan"
    summary_item "Empty .keep/.promisor next to healthy pack (ok)" "$WORK/lone_keep_promisor"
    summary_item "Bad remote-tracking refs for $REMOTE" "$WORK/bad_remote_pretty"
    summary_item "Bad LOCAL branch refs (never auto-fixed)" "$WORK/bad_local_pretty"
    summary_item "Bad other refs (tags, other remotes; not fixed)" "$WORK/bad_other_pretty"
    summary_item "Bad HEAD file (not fixed)" "$WORK/bad_head"
    summary_item "fsck: remote-ref errors" "$WORK/fsck_remote"
    summary_item "fsck: other ref errors" "$WORK/fsck_ref"
    summary_item "fsck: object errors" "$WORK/fsck_object"
    summary_item "fsck: stale commit-graph / multi-pack-index" "$WORK/fsck_graph"
    if [ "$REF_FORMAT" = "files" ]; then
        summary_item "Names that clash by case (fetch loop; reftable)" "$WORK/case_report"
        if [ -f "$GIT_COMMON/packed-refs" ]; then
            say "  packed-refs:                                     present"
        else
            say "  packed-refs:                                     absent"
        fi
    fi
    if [ "$MMAP_DETECTED" -eq 1 ]; then
        say "  mmap error:                                      DETECTED"
    elif [ "$FIX_MMAP" -eq 1 ]; then
        say "  mmap fix:                                        requested by flag"
    fi
    if [ -n "$GUI_CLIENTS" ]; then
        say "  GUI Git clients running:"
        say "$GUI_CLIENTS"
    fi
}

record_manual_items() {
    local f
    OPEN_ITEMS=0
    scan_locks
    check_head_file
    pretty_refs "$WORK/bad_other" > "$WORK/bad_other_pretty"
    if [ -s "$WORK/other_locks" ] || [ -s "$WORK/bad_other" ] || [ -s "$WORK/bad_head" ]; then
        OPEN_ITEMS=1
    fi
    while IFS= read -r f; do
        note_manual "Lock file left in place: $f (remove it only if no Git program is running)"
    done < "$WORK/other_locks"
    while IFS= read -r f; do
        note_manual "Broken ref not changed: $f (tags and other remotes are never changed; for another remote run with --remote NAME)"
    done < "$WORK/bad_other_pretty"
    while IFS= read -r f; do
        note_manual "$f. Fix it by hand, e.g. write 'ref: refs/heads/<branch>' into it."
    done < "$WORK/bad_head"
}

create_backup() {
    local ts
    ts=$(date +%Y%m%d-%H%M%S)
    section "Backup"
    BACKUP_DIR="$(dirname "$REPO_ROOT")/$(basename "$REPO_ROOT")-git-backup-$ts"
    if ! mkdir "$BACKUP_DIR"; then
        warn "could not create $BACKUP_DIR. Nothing was changed."
        BACKUP_DIR=""
        exit 1
    fi
    say "Copying $GIT_COMMON"
    say "     to $BACKUP_DIR/git-common-dir (this can take a while) ..."
    if ! cp -Rp "$GIT_COMMON" "$BACKUP_DIR/git-common-dir"; then
        warn "backup copy failed. Nothing was changed. Partial backup: $BACKUP_DIR"
        BACKUP_DIR=""
        exit 1
    fi
    QUARANTINE_DIR="$BACKUP_DIR/quarantine"
    LOG_DIR="$BACKUP_DIR/logs"
    mkdir -p "$QUARANTINE_DIR" "$LOG_DIR"
    cp "$WORK/fsck_quick.log" "$LOG_DIR/fsck-connectivity-before.log" 2>/dev/null
    say "Backup created: $BACKUP_DIR"
}

repair_locks() {
    local f
    scan_locks
    [ -s "$WORK/remote_locks" ] || return 0
    section "Step 1: stale lock files"
    show_list "$WORK/remote_locks"
    require_confirm "Remove these $(count_lines "$WORK/remote_locks") lock file(s)?"
    while IFS= read -r f; do
        rm -f -- "$f" && note_change "removed lock ${f#"$GIT_COMMON"/}"
    done < "$WORK/remote_locks"
}

repair_objects() {
    local f
    plan_object_quarantine
    [ -s "$WORK/obj_plan" ] || return 0
    section "Step 2: quarantine empty or broken object files"
    show_list "$WORK/obj_plan"
    if [ -s "$WORK/nonempty_packs" ]; then
        say "  Note: some .pack files above are not empty but lost their index. They are kept in the quarantine."
    fi
    require_confirm "Move these $(count_lines "$WORK/obj_plan") item(s) to $QUARANTINE_DIR?"
    while IFS= read -r f; do
        if [ -e "$f" ]; then quarantine "$f"; fi
    done < "$WORK/obj_plan"
    if [ -s "$WORK/nonempty_packs" ]; then
        note_manual "A quarantined non-empty .pack may hold local-only objects. To read it: copy it to a temp folder, run 'git index-pack <copy>.pack', then copy the .pack and .idx into .git/objects/pack/."
    fi
    note_manual "Empty files in .git are often caused by a sync tool (for example Mutagen) or a crash. Exclude .git from file sync."
}

repair_bad_remote_refs() {
    scan_refs
    [ -s "$WORK/bad_remote" ] || return 0
    section "Step 3: remove bad remote-tracking refs for $REMOTE"
    pretty_refs "$WORK/bad_remote" > "$WORK/bad_remote_pretty"
    show_list "$WORK/bad_remote_pretty"
    require_confirm "Remove these $(count_lines "$WORK/bad_remote") remote-tracking ref(s)? They are a cache and are fetched again."
    awk '{ print $2 }' "$WORK/bad_remote" > "$WORK/remote_ref_names"
    remove_remote_refs "$WORK/remote_ref_names"
    if grep -qxF "refs/remotes/$REMOTE/HEAD" "$WORK/remote_ref_names"; then
        note_manual "refs/remotes/$REMOTE/HEAD was removed. Restore it with: git remote set-head $REMOTE --auto"
    fi
}

repair_mmap() {
    local packed="$GIT_COMMON/packed-refs" sha ref rest path written=0 existing=0 skipped=0 kept=0 failed=0
    section "Step 4: mmap fix"
    require_confirm "Split packed-refs into loose refs and set core.packedGitWindowSize 0 for this repository?"
    MMAP_DONE=1
    if [ -f "$packed" ]; then
        if ! cp -p "$packed" "$BACKUP_DIR/packed-refs.before-mmap-fix"; then
            warn "could not back up packed-refs; skipping the mmap fix."
            return 1
        fi
        while read -r sha ref rest; do
            case "$sha" in ""|"#"*|"^"*) continue ;; esac
            case "$ref" in refs/*) ;; *) continue ;; esac
            case "$ref" in *..*|*//*|*/) continue ;; esac
            if ! is_hex_oid "$sha" || is_zero_oid "$sha"; then
                skipped=$((skipped + 1))
                case "$ref" in
                    refs/heads/*|refs/tags/*)
                        kept=$((kept + 1))
                        warn "packed-refs has an invalid id for $ref; packed-refs will be kept."
                        ;;
                esac
                continue
            fi
            path="$GIT_COMMON/$ref"
            if [ -e "$path" ]; then
                existing=$((existing + 1))
                continue
            fi
            if mkdir -p "$(dirname "$path")" 2>/dev/null && printf '%s\n' "$sha" > "$path"; then
                written=$((written + 1))
            else
                failed=$((failed + 1))
            fi
        done < "$packed"
        note_change "wrote $written loose ref(s) from packed-refs ($existing already existed, $skipped invalid skipped)"
        if [ "$failed" -gt 0 ] || [ "$kept" -gt 0 ]; then
            warn "packed-refs left in place ($failed write failure(s), $kept invalid local ref(s))."
            note_manual "packed-refs was not removed during the mmap fix; check the warnings above."
        else
            rm -f -- "$packed"
            note_change "removed packed-refs (copy saved as $BACKUP_DIR/packed-refs.before-mmap-fix)"
        fi
    else
        say "  No packed-refs file; only the config setting is needed."
    fi
    if git config --file "$GIT_COMMON/config" core.packedGitWindowSize 0; then
        note_change "set core.packedGitWindowSize 0 in $GIT_COMMON/config"
    fi
    if [ "$GLOBAL_MMAP_CONFIG" -eq 1 ] && git config --global core.packedGitWindowSize 0; then
        note_change "set core.packedGitWindowSize 0 in ~/.gitconfig (global)"
    fi
}

# Reftable stores ref names exactly as written, not as folders, so names that differ only by case stop sharing a folder.
migrate_reftable() {
    local log="$LOG_DIR/refs-migrate.log" fmt
    section "Step 4b: switch ref storage to reftable"
    say "  Moves every ref (branch, remote-branch and tag pointers) and its reflog from .git/refs/"
    say "  and packed-refs into binary tables under .git/reftable/. Commits, files and history are not touched."
    say "  Ref names keep their exact case, so Feature/X and feature/X are always separate; the fetch loop stops."
    say "  Only this repository changes. Every tool that reads it needs Git $REFTABLE_MIN_GIT+:"
    say "  switch Sourcetree to the system Git first; tools that read .git/refs/ directly will see no branches."
    say "  Undo: git refs migrate --ref-format=files"
    if ! git_at_least "$REFTABLE_MIN_GIT"; then
        warn "$(git version) is older than $REFTABLE_MIN_GIT; skipping the reftable switch."
        note_manual "Names that differ only by case make every fetch --prune delete and re-add branches. Install Git $REFTABLE_MIN_GIT+ and run: git refs migrate --ref-format=reftable"
        return 1
    fi
    GUI_CLIENTS=$(list_gui_clients)
    if [ -n "$GUI_CLIENTS" ]; then
        say "  Quit these GUI Git clients first:"
        say "$GUI_CLIENTS"
    fi
    if ! confirm "Switch this repository's ref storage to reftable?"; then
        note_manual "Reftable switch declined; fetch --prune will keep deleting and re-adding branches that differ only by case. Later: git refs migrate --ref-format=reftable"
        return 1
    fi
    check_processes modify
    say "Running: git refs migrate --ref-format=reftable"
    if ! g refs migrate --ref-format=reftable > "$log" 2>&1; then
        warn "git refs migrate failed (log: $log):"
        show_list "$log"
        note_manual "The reftable switch failed; read $log. The backup is in $BACKUP_DIR."
        return 1
    fi
    fmt=$(g rev-parse --show-ref-format 2>/dev/null)
    if [ "$fmt" != "reftable" ]; then
        warn "after the migration git rev-parse --show-ref-format printed '$fmt', not 'reftable'."
        note_manual "Check the ref format with: git rev-parse --show-ref-format (log: $log)"
        return 1
    fi
    REF_FORMAT=reftable
    CASE_SKIP=0
    note_change "switched ref storage to reftable (undo: git refs migrate --ref-format=files)"
    note_manual "Refs now use reftable. Use Git $REFTABLE_MIN_GIT+ in every tool for this repository (switch Sourcetree to the system Git). Check: git rev-parse --show-ref-format. Undo: git refs migrate --ref-format=files"
    note_manual "The first fetch after the switch may still delete and re-add the clashing branches once; later fetches should not."
}

rebuild_remote_cache() {
    local rdir="$GIT_COMMON/refs/remotes/$REMOTE" head_content=""
    say ""
    say "The fetch keeps failing on the same ref lock. A damaged remote-tracking ref file may be blocking it."
    say "Rebuilding the '$REMOTE' remote-tracking refs only touches cached remote refs, not local branches."
    require_confirm "Rebuild the '$REMOTE' remote-tracking ref cache?"
    REBUILD_DONE=1
    if [ "$REF_FORMAT" = "reftable" ]; then
        g for-each-ref --format='delete %(refname)' "refs/remotes/$REMOTE/" |
            awk -v h="delete refs/remotes/$REMOTE/HEAD" '$0 != h' | g update-ref --no-deref --stdin &&
            note_change "deleted the '$REMOTE' remote-tracking refs (kept $REMOTE/HEAD)"
        return 0
    fi
    if [ -f "$rdir/HEAD" ]; then
        IFS= read -r head_content < "$rdir/HEAD" || true
    fi
    if [ -d "$rdir" ]; then quarantine "$rdir"; fi
    if [ -d "$GIT_COMMON/logs/refs/remotes/$REMOTE" ]; then
        quarantine "$GIT_COMMON/logs/refs/remotes/$REMOTE"
    fi
    drop_packed_refs /dev/null "refs/remotes/$REMOTE/"
    case "$head_content" in
        "ref: refs/remotes/$REMOTE/"*)
            mkdir -p "$rdir" && printf '%s\n' "$head_content" > "$rdir/HEAD" &&
                note_change "restored refs/remotes/$REMOTE/HEAD"
            ;;
    esac
}

run_fetch() {
    local mode=$1 attempt=1 delay=2 rc log spec skip_note=""
    local -a args
    if [ "$mode" = "refetch" ]; then
        args=(fetch --refetch --no-auto-maintenance --prune --progress "$REMOTE")
    else
        args=(fetch --no-auto-maintenance --prune --progress "$REMOTE")
    fi
    if [ "$CASE_SKIP" -eq 1 ]; then
        while IFS= read -r spec; do args+=("$spec"); done < "$WORK/fetch_specs"
        skip_note=" (skipping $(count_lines "$WORK/case_names") clashing branch name(s))"
    fi
    while :; do
        log="$LOG_DIR/fetch-$mode-$(date +%H%M%S)-$attempt.log"
        if [ "$mode" = "refetch" ]; then
            say "Running: git -c gc.auto=0 fetch --refetch --no-auto-maintenance --prune $REMOTE$skip_note"
        else
            say "Running: git -c gc.auto=0 fetch --no-auto-maintenance --prune $REMOTE$skip_note"
        fi
        g "${args[@]}" 2>&1 | tee "$log"
        rc=${PIPESTATUS[0]}
        if [ "$rc" -eq 0 ]; then
            note_change "fetched $REMOTE ($mode)"
            if [ "$mode" = "refetch" ]; then REFETCH_DONE=1; fi
            return 0
        fi
        FETCH_FAIL_CLASS=$(classify_fetch_log "$log")
        summarize_fetch_failure "$log"
        if [ "$FETCH_FAIL_CLASS" = "lock" ] && [ "$attempt" -lt "$MAX_FETCH_ATTEMPTS" ]; then
            say "Attempt $attempt/$MAX_FETCH_ATTEMPTS lost a ref lock race; retrying in ${delay}s ..."
            sleep "$delay"
            attempt=$((attempt + 1))
            delay=$((delay * 2))
            continue
        fi
        if [ "$FETCH_FAIL_CLASS" = "lock" ]; then FETCH_FAIL_CLASS="lock-persistent"; fi
        return 1
    done
}

fetch_and_recover() {
    local mode=$1 rounds=0 before
    section "Step 5: fetch from $REMOTE"
    if [ "$mode" = "refetch" ]; then
        require_confirm "Refetch all objects from $REMOTE? This can download a lot of data."
    fi
    while :; do
        if run_fetch "$mode"; then
            FETCH_FAILED=0
            return 0
        fi
        FETCH_FAILED=1
        rounds=$((rounds + 1))
        if [ "$rounds" -ge "$MAX_FETCH_ROUNDS" ]; then
            say "Giving up after $rounds failed fetch rounds."
            return 1
        fi
        case "$FETCH_FAIL_CLASS" in
            case-collision)
                if [ "$CASE_SKIP" -eq 1 ]; then
                    say "Branch names still clash after skipping them; stopping."
                    return 1
                fi
                enable_case_skip || return 1
                ;;
            lock-persistent)
                # Older Git does not print the case-insensitive hint, so check the remote names first.
                if [ "$REF_FORMAT" = "files" ] && [ "$CASE_SKIP" -eq 0 ] && find_case_collisions && [ -s "$WORK/case_names" ]; then
                    enable_case_skip || return 1
                elif [ "$REBUILD_DONE" -eq 1 ]; then
                    say "Ref locks still fail after rebuilding the remote ref cache; stopping."
                    return 1
                else
                    if [ -n "$GUI_CLIENTS" ]; then
                        say "A GUI Git client is running and may be causing this; quitting it may be enough."
                    fi
                    rebuild_remote_cache
                    mode=plain
                fi
                ;;
            corruption)
                say "The fetch output shows repository corruption, not a lock problem."
                before=$(count_lines "$WORK/changes")
                repair_objects
                repair_bad_remote_refs
                if [ "$(count_lines "$WORK/changes")" -eq "$before" ] && [ "$REFETCH_DONE" -eq 1 ]; then
                    say "No more damaged files found to repair; stopping."
                    return 1
                fi
                mode=refetch
                ;;
            mmap)
                if [ "$MMAP_DONE" -eq 1 ]; then
                    say "The mmap error remains after the mmap fix; stopping."
                    return 1
                fi
                repair_mmap
                ;;
            network)
                note_manual "Fetch failed with a network or login problem; fix access to $REMOTE and run this script again."
                return 1
                ;;
            *)
                note_manual "Fetch failed for an unknown reason; read the fetch log in $LOG_DIR."
                return 1
                ;;
        esac
    done
}

fsck_loop() {
    local cycle=1 rc log
    while [ "$cycle" -le "$MAX_FSCK_CYCLES" ]; do
        section "Step 6: git fsck --full (cycle $cycle of $MAX_FSCK_CYCLES)"
        log="$LOG_DIR/fsck-full-$cycle.log"
        g fsck --full --no-dangling --no-progress > "$log" 2>&1
        rc=$?
        classify_fsck "$log" "$rc"
        if [ ! -s "$WORK/fsck_remote" ] && [ ! -s "$WORK/fsck_ref" ] && [ ! -s "$WORK/fsck_object" ] &&
            [ ! -s "$WORK/fsck_graph" ]; then
            FSCK_STATE="clean (no missing objects, broken links, or bad refs)"
            say "fsck is clean."
            return 0
        fi
        summary_item "Remote-ref errors" "$WORK/fsck_remote"
        summary_item "Other ref errors" "$WORK/fsck_ref"
        summary_item "Object errors" "$WORK/fsck_object"
        summary_item "Commit-graph / multi-pack-index errors" "$WORK/fsck_graph"
        FSCK_STATE="errors remain (see $log)"
        [ "$cycle" -lt "$MAX_FSCK_CYCLES" ] || break
        if [ -s "$WORK/fsck_graph" ] && repair_graphs; then
            :
        elif [ -s "$WORK/fsck_object" ]; then
            [ "$REFETCH_DONE" -eq 0 ] || break
            say "Object errors remain and no full refetch was done yet."
            repair_objects
            repair_bad_remote_refs
            fetch_and_recover refetch || break
        elif [ -s "$WORK/fsck_remote" ]; then
            grep -oE 'refs/remotes/[^: '"'"'!]+' "$WORK/fsck_remote" | sort -u > "$WORK/fsck_remote_names"
            scan_refs
            awk '{ print $2 }' "$WORK/bad_remote" >> "$WORK/fsck_remote_names"
            sort -u "$WORK/fsck_remote_names" -o "$WORK/fsck_remote_names"
            say "Remote-tracking refs to remove:"
            show_list "$WORK/fsck_remote_names"
            require_confirm "Remove these remote-tracking ref(s) and fetch again?"
            remove_remote_refs "$WORK/fsck_remote_names"
            fetch_and_recover plain || break
        else
            break
        fi
        cycle=$((cycle + 1))
    done
    return 1
}

# Quarantines commit-graph / multi-pack-index files that fsck says list objects no longer present.
repair_graphs() {
    local info="$GIT_COMMON/objects/info" pack_dir="$GIT_COMMON/objects/pack" plan="$WORK/graph_plan" f
    : > "$plan"
    [ -s "$WORK/fsck_graph" ] || return 1
    if grep -q 'commit-graph' "$WORK/fsck_graph"; then
        for f in "$info/commit-graph" "$info/commit-graphs"; do
            if [ -e "$f" ]; then printf '%s\n' "$f" >> "$plan"; fi
        done
    fi
    if grep -q 'multi-pack-index' "$WORK/fsck_graph" && [ -d "$pack_dir" ]; then
        find "$pack_dir" -maxdepth 1 -type f -name 'multi-pack-index*' >> "$plan"
    fi
    [ -s "$plan" ] || return 1
    section "Step 2b: quarantine stale commit-graph / multi-pack-index"
    say "  These index files list objects that are no longer in the repository. Git works without them."
    show_list "$plan"
    require_confirm "Move these $(count_lines "$plan") item(s) to $QUARANTINE_DIR?"
    while IFS= read -r f; do
        if [ -e "$f" ]; then quarantine "$f"; fi
    done < "$plan"
    return 0
}

# Writes remote branch names that cannot be stored together on a case-insensitive disk.
find_case_collisions() {
    : > "$WORK/case_names"
    : > "$WORK/case_dirs"
    if ! g ls-remote --heads "$REMOTE" > "$WORK/ls_remote" 2> "$WORK/ls_remote_err"; then
        warn "git ls-remote $REMOTE failed; cannot list clashing branch names."
        return 1
    fi
    awk '{ n = $2; sub(/^refs\/heads\//, "", n); print n }' "$WORK/ls_remote" | sort -u |
    awk -v nf="$WORK/case_names" -v df="$WORK/case_dirs" '
        { name[NR] = $0; low[NR] = tolower($0); cnt[low[NR]]++; isname[low[NR]] = 1 }
        END {
            for (i = 1; i <= NR; i++) {
                k = split(name[i], part, "/")
                p = ""
                for (j = 1; j < k; j++) {
                    p = (j == 1) ? part[j] : p "/" part[j]
                    lp = tolower(p)
                    # A branch named like a folder of another branch (file vs folder clash).
                    if (lp in isname) { dfbad[lp] = 1; bad[i] = 1 }
                    if (!((lp, p) in dirseen)) { dirseen[lp, p] = 1; dircnt[lp]++; dirvar[lp] = dirvar[lp] " " p }
                }
            }
            for (i = 1; i <= NR; i++)
                if (cnt[low[i]] > 1 || bad[i] || (low[i] in dfbad)) print name[i] > nf
            for (lp in dircnt) if (dircnt[lp] > 1) print substr(dirvar[lp], 2) > df
        }'
    sort -u "$WORK/case_names" -o "$WORK/case_names"
    sort -u "$WORK/case_dirs" -o "$WORK/case_dirs"
    # A local folder like Feature/ holding remote feature/X branches: fetch --prune deletes and re-adds them every time.
    g for-each-ref --format='%(refname)' "refs/remotes/$REMOTE/" 2>/dev/null |
    awk -v p="refs/remotes/$REMOTE/" -v rf="$WORK/ls_remote" '
        BEGIN {
            while ((getline l < rf) > 0) {
                split(l, f, " ")
                n = f[2]
                sub(/^refs\/heads\//, "", n)
                exact[n] = 1
                low[tolower(n)] = 1
            }
        }
        {
            n = substr($0, length(p) + 1)
            if (n != "HEAD" && !(n in exact) && (tolower(n) in low)) print n
        }' | sort -u > "$WORK/case_mismatch"
    return 0
}

# Only the files ref format is affected; it stores each ref as a file on a case-insensitive disk.
scan_case_clash() {
    : > "$WORK/case_report"
    [ "$REF_FORMAT" = "files" ] || return 0
    [ "$(git config --file "$GIT_COMMON/config" --bool --get core.ignorecase 2>/dev/null)" = "true" ] || return 0
    say "Running git ls-remote --heads $REMOTE to look for names that differ only by case ..."
    if ! find_case_collisions; then
        warn "could not check $REMOTE for names that differ only by case."
        return 0
    fi
    {
        sed 's/^/branch: /' "$WORK/case_names"
        sed 's/^/folders: /' "$WORK/case_dirs"
        awk -v r="$REMOTE" '{ print "local " r "/" $0 " (case differs from " r ")" }' "$WORK/case_mismatch"
    } > "$WORK/case_report"
}

# Adds negative refspecs for this script's fetches only; .git/config is not changed.
enable_case_skip() {
    local n list
    if [ ! -s "$WORK/case_names" ]; then
        find_case_collisions || {
            note_manual "Fetch failed because remote branch names differ only by case, and git ls-remote failed; read the fetch log in $LOG_DIR."
            return 1
        }
    fi
    if [ ! -s "$WORK/case_names" ]; then
        note_manual "Git reported branch names that differ only by case, but git ls-remote showed none; read the fetch log in $LOG_DIR."
        return 1
    fi
    n=$(count_lines "$WORK/case_names")
    list="$LOG_DIR/case-clash-branches.txt"
    cp "$WORK/case_names" "$list"
    say ""
    say "$REMOTE has $n branch name(s) that clash on this case-insensitive disk (full list: $list):"
    show_list "$WORK/case_names"
    say "This is not damage. Git cannot store both names of each pair as separate files."
    require_confirm "Skip these $n branch(es) in this script's fetches? (.git/config is not changed)"
    if ! g config --get-all "remote.$REMOTE.fetch" > "$WORK/fetch_specs"; then
        printf '+refs/heads/*:refs/remotes/%s/*\n' "$REMOTE" > "$WORK/fetch_specs"
    fi
    sed 's#^#^refs/heads/#' "$WORK/case_names" >> "$WORK/fetch_specs"
    CASE_SKIP=1
    note_change "skipped $n remote branch name(s) that differ only by case (list: $list)"
    note_manual "$REMOTE has branch names that differ only by case (list: $list). This is not damage, but plain git fetch will keep reporting them, and their $REMOTE/<name> refs may point at either branch of the pair. $(case_skip_hint "$list")"
    if [ -s "$WORK/case_dirs" ]; then
        cp "$WORK/case_dirs" "$LOG_DIR/case-clash-folders.txt"
        note_manual "$REMOTE also uses folder names that differ only by case (list: $LOG_DIR/case-clash-folders.txt). Each fetch --prune may delete and re-add branches under them; that is noise, not damage. Full fix: run this script again with --reftable, or git refs migrate --ref-format=reftable (Git $REFTABLE_MIN_GIT+; every tool must support it)."
    fi
    return 0
}

regenerate_graphs() {
    case "$FSCK_STATE" in clean*) ;; *) return 0 ;; esac
    if [ "$GRAPH_QUARANTINED" -eq 1 ]; then
        note_manual "commit-graph was quarantined; Git works without it. Optional rebuild: git commit-graph write --reachable"
    fi
    if [ "$MIDX_QUARANTINED" -eq 1 ]; then
        if g multi-pack-index write; then
            note_change "rebuilt multi-pack-index"
        else
            note_manual "Rebuild the multi-pack-index later with: git multi-pack-index write"
        fi
    fi
}

# Git refuses to update a broken ref file, so the broken file must be moved aside first.
suggest_local_fix() {
    local ref=$1 reflog="$GIT_COMMON/logs/$1" sha="" aside cmd
    aside="${BACKUP_DIR:-$(dirname "$REPO_ROOT")}/broken-$(printf '%s' "$ref" | tr '/' '_')"
    say "    $ref"
    if [ -s "$reflog" ]; then
        sha=$(awk '{ s[NR] = $2 } END { for (i = NR; i > 0; i--) print s[i] }' "$reflog" |
            while read -r c; do
                if is_hex_oid "$c" && ! is_zero_oid "$c" && g cat-file -e "$c^{commit}" 2>/dev/null; then
                    printf '%s\n' "$c"
                    break
                fi
            done)
    fi
    if [ -z "$sha" ]; then
        say "      No readable commit found in its reflog. Look in the backup before changing anything."
        note_manual "$ref is broken and its reflog has no readable commit; inspect the backup copy."
        return
    fi
    say "      Last readable commit in its reflog: $sha"
    say "      To restore it, run:"
    if [ -f "$GIT_COMMON/$ref" ]; then
        cmd="mv $(printf '%q' "$GIT_COMMON/$ref") $(printf '%q' "$aside")"
        say "        $cmd"
        note_manual "$cmd"
    fi
    cmd="git update-ref $ref $sha"
    say "        $cmd"
    note_manual "$cmd"
}

verify_local() {
    local state ref sha rest heads=0 total
    LOCAL_PROBLEMS=0
    section "Local branches"
    scan_refs
    : > "$WORK/unreadable_heads"
    while read -r state ref sha rest; do
        [ "$state" = "ok" ] || continue
        case "$ref" in refs/heads/*) ;; *) continue ;; esac
        heads=$((heads + 1))
        g cat-file -e "$sha" 2>/dev/null || printf '%s\n' "$ref" >> "$WORK/unreadable_heads"
    done < "$WORK/refs_scan"
    say "  Readable branch tips: $heads"
    awk '{ print $2 }' "$WORK/bad_local" | cat - "$WORK/unreadable_heads" | sort -u > "$WORK/local_fix"
    if [ -s "$WORK/local_fix" ]; then
        LOCAL_PROBLEMS=1
        say "  BROKEN local branch refs (this script never changes them):"
        while IFS= read -r ref; do
            suggest_local_fix "$ref"
        done < "$WORK/local_fix"
    fi

    section "Local commits not on any remote"
    if g log --oneline --branches --not --remotes > "$WORK/local_only" 2> "$WORK/local_only_err"; then
        total=$(count_lines "$WORK/local_only")
        if [ "$total" -eq 0 ]; then
            say "  none"
        else
            say "  $total commit(s):"
            show_list "$WORK/local_only"
            if ! g rev-list --objects --branches --not --remotes > /dev/null 2> "$WORK/local_only_objects_err"; then
                LOCAL_PROBLEMS=1
                warn "some local-only commits have UNREADABLE objects. They are not on the remote and cannot be fetched again. Look in the backup and quarantine folders."
                show_list "$WORK/local_only_objects_err"
            fi
        fi
        if [ -s "$WORK/local_only_err" ]; then
            say "  Git warnings:"
            show_list "$WORK/local_only_err"
        fi
        if ! awk -v p="refs/remotes/$REMOTE/" 'index($2, p) == 1 { found = 1 } END { exit !found }' "$WORK/refs_scan"; then
            say "  Note: there are no remote-tracking refs for $REMOTE, so this list may include commits that are already on the remote."
        fi
    else
        LOCAL_PROBLEMS=1
        warn "could not list local-only commits. Some may be UNREADABLE, and they cannot be recovered from the remote."
        show_list "$WORK/local_only_err"
    fi
}

final_report() {
    section "Final report"
    say "  Repository: $REPO_ROOT"
    say "  Backup:     ${BACKUP_DIR:-none (nothing was changed)}"
    say "  Changes:"
    if [ -s "$WORK/changes" ]; then show_list "$WORK/changes"; else say "    none"; fi
    say "  fsck:       $FSCK_STATE"
    verify_local
    record_manual_items
    if [ -n "$GUI_CLIENTS" ]; then
        note_manual "GUI Git clients were running. Keep them closed (or turn off auto-fetch) until you have checked the repository."
    fi
    section "Things to do by hand"
    if [ -s "$WORK/manual" ]; then
        awk '!seen[$0]++ { print "  - " $0 }' "$WORK/manual"
    else
        say "  none"
    fi
}

choose_mode() {
    local answer=""
    [ -n "$MODE" ] && return 0
    if [ "$ASSUME_YES" -eq 1 ]; then
        MODE=repair
        return 0
    fi
    say ""
    say "What do you want to do?"
    say "  1) Repair this repository in place (never clones)"
    say "  2) Fresh clone: stop Git processes for this repository, move this folder aside, clone again"
    printf 'Choose 1 or 2 [1]: '
    read -r answer || answer=""
    case "$answer" in
        ""|1) MODE=repair ;;
        2) MODE=reclone ;;
        *) say "Unknown choice: $answer. Nothing was changed."; exit 2 ;;
    esac
}

case_skip_hint() {
    printf '%s' "To stop it on this machine (needs Git 2.29+ in every tool, including GUI clients): while read -r b; do git config --add remote.$REMOTE.fetch \"^refs/heads/\$b\"; done < $(printf '%q' "$1")  (undo: git config --unset-all remote.$REMOTE.fetch '^\^')"
}

# This script and its parents, so they are never stopped.
self_pids() {
    local p=$$
    while [ -n "$p" ] && [ "$p" -gt 1 ] 2>/dev/null; do
        printf '%s\n' "$p"
        p=$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')
    done
}

proc_cwd() {
    readlink "/proc/$1/cwd" 2>/dev/null && return 0
    lsof -a -p "$1" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -n 1
}

# Lists "pid command" for Git processes working in this repository; Git in other repositories is left alone.
list_repo_git_pids() {
    local pid cmd cwd
    self_pids > "$WORK/self_pids"
    ps -ax -o pid= -o comm= 2>/dev/null | awk -v sf="$WORK/self_pids" '
        BEGIN { while ((getline l < sf) > 0) self[l] = 1 }
        {
            pid = $1
            $1 = ""
            sub(/^ +/, "")
            name = $0
            sub(/^.*\//, "", name)
            if (!(pid in self) && (name == "git" || name ~ /^git-/)) print pid
        }' |
    while read -r pid; do
        cmd=$(ps -p "$pid" -o command= 2>/dev/null) || continue
        cwd=$(proc_cwd "$pid")
        case "$cwd/" in "$REPO_ROOT"/*) printf '%s %s\n' "$pid" "$cmd"; continue ;; esac
        if [ -s "$WORK/wt_paths" ] && awk -v c="$cwd/" 'index(c, $0 "/") == 1 { f = 1 } END { exit !f }' "$WORK/wt_paths"; then
            printf '%s %s\n' "$pid" "$cmd"
            continue
        fi
        case "$cmd" in *"$REPO_ROOT"/*|*"$REPO_ROOT"|*"$REPO_ROOT "*|*"$GIT_COMMON"*) printf '%s %s\n' "$pid" "$cmd" ;; esac
    done
}

kill_repo_git_processes() {
    local pid tries=0
    list_repo_git_pids > "$WORK/repo_pids"
    [ -s "$WORK/repo_pids" ] || return 0
    say "Stopping Git processes that use this repository:"
    show_list "$WORK/repo_pids"
    while read -r pid _; do kill "$pid" 2>/dev/null; done < "$WORK/repo_pids"
    while [ "$tries" -lt 5 ]; do
        sleep 1
        tries=$((tries + 1))
        list_repo_git_pids > "$WORK/repo_pids"
        if [ ! -s "$WORK/repo_pids" ]; then
            note_change "stopped Git processes that used this repository"
            return 0
        fi
    done
    while read -r pid _; do kill -9 "$pid" 2>/dev/null; done < "$WORK/repo_pids"
    sleep 1
    list_repo_git_pids > "$WORK/repo_pids"
    if [ -s "$WORK/repo_pids" ]; then
        warn "could not stop these Git processes; stop them yourself and run again:"
        show_list "$WORK/repo_pids"
        return 1
    fi
    note_change "stopped Git processes that used this repository (some forcefully)"
    return 0
}

# Writes "name<TAB>path<TAB>state<TAB>changes" for each linked worktree, read from disk.
list_worktrees() {
    local d name gd wt head state changes out
    : > "$WORK/worktrees"
    : > "$WORK/wt_paths"
    [ -d "$GIT_COMMON/worktrees" ] || return 0
    for d in "$GIT_COMMON"/worktrees/*/; do
        [ -d "$d" ] || continue
        d=${d%/}
        name=${d##*/}
        gd=""
        if [ -f "$d/gitdir" ]; then IFS= read -r gd < "$d/gitdir" || true; fi
        case "$gd" in /*|"") ;; *) gd="$d/$gd" ;; esac
        wt=""
        if [ -n "$gd" ]; then wt=$(cd "$(dirname "$gd")" 2>/dev/null && pwd -P) || wt=${gd%/.git}; fi
        head=""
        if [ -f "$d/HEAD" ]; then IFS= read -r head < "$d/HEAD" || true; fi
        case "$head" in
            "ref: refs/heads/"*) state="branch ${head#ref: refs/heads/}" ;;
            *)
                state="detached at $head"
                if is_hex_oid "$head" && [ -z "$(g for-each-ref --count=1 --contains "$head" refs/heads refs/remotes 2>/dev/null)" ]; then
                    state="$state (NOT on any branch)"
                fi
                ;;
        esac
        if [ -n "$wt" ] && [ -d "$wt" ]; then
            if out=$(git -C "$wt" status --porcelain --untracked-files=all 2>/dev/null); then
                changes="$(printf '%s' "$out" | awk 'NF { n++ } END { print n + 0 }') uncommitted or untracked file(s)"
            else
                changes="changes unknown (git status failed)"
            fi
            printf '%s\n' "$wt" >> "$WORK/wt_paths"
        else
            changes="folder missing"
        fi
        if [ -f "$d/locked" ]; then changes="$changes, locked"; fi
        printf '%s\t%s\t%s\t%s\n' "$name" "${wt:-?}" "$state" "$changes" >> "$WORK/worktrees"
    done
}

# Deletes the listed worktrees, but only folders whose .git file points back to this repository.
remove_worktrees() {
    local name wt link target meta failed=0
    while IFS=$'\t' read -r name wt _ <&3; do
        meta="$GIT_COMMON/worktrees/$name"
        [ -d "$wt" ] || continue
        link=""
        if [ -f "$wt/.git" ]; then IFS= read -r link < "$wt/.git" || true; fi
        target=${link#gitdir: }
        case "$target" in /*) ;; *) target="$wt/$target" ;; esac
        if [ "${link#gitdir: }" = "$link" ] ||
            [ "$(cd "$target" 2>/dev/null && pwd -P)" != "$(cd "$meta" 2>/dev/null && pwd -P)" ]; then
            warn "$wt does not point back to this repository; not deleting it."
            failed=$((failed + 1))
            continue
        fi
        if g worktree remove --force --force "$wt" >> "$LOG_DIR/worktree-remove.log" 2>&1 ||
            { rm -rf -- "$wt" && rm -rf -- "$meta"; }; then
            note_change "deleted linked worktree $wt"
        else
            warn "could not delete worktree $wt."
            failed=$((failed + 1))
        fi
    done 3< "$WORK/worktrees"
    [ "$failed" -eq 0 ]
}

# Clone next to the repo, copy local state into it, then swap folders. Nothing is deleted.
reclone_repo() {
    local parent name url ts old_moved gsize free answer old_head="" content="" b sha key value rname rurl f rc
    local n_ok=0 n_fail=0 n_status n_stash fmt_opt=""
    if [ "$REF_FORMAT" = "reftable" ]; then fmt_opt="--ref-format=reftable"; fi
    parent=$(dirname "$REPO_ROOT")
    name=$(basename "$REPO_ROOT")
    ts=$(date +%Y%m%d-%H%M%S)
    NEW_REPO="$parent/.$name-reclone-$ts"
    old_moved="$parent/$name-pre-reclone-$ts"
    : > "$WORK/reclone_manual"
    : > "$WORK/reclone_failed"
    : > "$WORK/reclone_recovered"
    section "Fresh clone"

    if [ "$GIT_DIR_PATH" != "$GIT_COMMON" ]; then
        say "  You are inside a linked worktree. Run this from the main folder: ${GIT_COMMON%/.git}"
        return 1
    fi
    list_worktrees
    url=$(git config --file "$GIT_COMMON/config" --get "remote.$REMOTE.url")
    if [ -z "$url" ] || ! (cd "$REPO_ROOT" && git ls-remote --heads "$url" > /dev/null 2>&1); then
        say "  Cannot reach $REMOTE ($url). Fix the network or login first. Not recloning."
        return 1
    fi
    gsize=$(du -sk "$GIT_COMMON" 2>/dev/null | awk '{ print $1 }')
    free=$(df -Pk "$parent" 2>/dev/null | awk 'NR == 2 { print $4 }')
    if [ -n "$gsize" ] && [ -n "$free" ] && [ "$free" -lt $((gsize * 2)) ]; then
        say "  Not enough free disk space in $parent (need about $((gsize * 2 / 1024)) MB, have $((free / 1024)) MB). Not recloning."
        return 1
    fi

    scan_refs
    awk '$1 == "ok" && index($2, "refs/heads/") == 1 { print substr($2, 12), $3 }' "$WORK/refs_scan" > "$WORK/old_heads"
    if [ -f "$GIT_DIR_PATH/HEAD" ]; then IFS= read -r content < "$GIT_DIR_PATH/HEAD" || true; fi
    case "$content" in "ref: refs/heads/"*) old_head=${content#ref: refs/heads/} ;; esac
    if ! g status --porcelain --untracked-files=all > "$WORK/old_status" 2>&1; then
        printf '(git status failed; compare the folders by hand)\n' >> "$WORK/old_status"
    fi
    g stash list > "$WORK/old_stash" 2>/dev/null
    n_status=$(count_lines "$WORK/old_status")
    n_stash=$(count_lines "$WORK/old_stash")
    list_repo_git_pids > "$WORK/repo_pids"

    say ""
    say "WARNING: this replaces the folder $REPO_ROOT with a fresh clone."
    say "  1. Stop $(count_lines "$WORK/repo_pids") Git process(es) that use this repository"
    if [ -s "$WORK/repo_pids" ]; then show_list "$WORK/repo_pids"; fi
    say "  2. Clone $url"
    say "     into $NEW_REPO (ref storage: $REF_FORMAT)"
    say "  3. Copy $(count_lines "$WORK/old_heads") local branch(es), their upstream settings, other remotes,"
    say "     user.* settings, hooks, and info/exclude into the new clone"
    if [ -s "$WORK/worktrees" ]; then
        say "  4. DELETE $(count_lines "$WORK/worktrees") linked worktree folder(s), including any uncommitted, untracked,"
        say "     or ignored files in them (their branches are copied in step 3):"
        awk -F'\t' '{ printf "       %s\n         %s; %s\n", $2, $3, $4 }' "$WORK/worktrees"
    else
        say "  4. No linked worktrees to delete"
    fi
    say "  5. Rename $REPO_ROOT"
    say "        to $old_moved   (nothing is deleted)"
    say "  6. Rename the new clone to $REPO_ROOT"
    say "  Uncommitted or untracked files: $n_status. They stay in the old folder."
    if [ "$n_status" -gt 0 ]; then show_list "$WORK/old_status"; fi
    say "  Stashes: $n_stash. They stay in the old folder."
    if [ -n "$GUI_CLIENTS" ]; then
        say "  Quit these GUI Git clients first; they can start Git again while this runs:"
        say "$GUI_CLIENTS"
    fi
    if [ "$DRY_RUN" -eq 1 ]; then
        say ""
        say "Dry run: nothing was changed."
        return 1
    fi
    printf 'Type the repository name (%s) to continue, anything else to stop: ' "$name"
    read -r answer || answer=""
    if [ "$answer" != "$name" ]; then
        say "Not confirmed. Nothing was changed."
        return 2
    fi
    if [ -s "$WORK/worktrees" ]; then
        printf 'Type DELETE to delete the %s linked worktree(s) listed above, anything else to stop: ' "$(count_lines "$WORK/worktrees")"
        read -r answer || answer=""
        if [ "$answer" != "DELETE" ]; then
            say "Not confirmed. Nothing was changed."
            return 2
        fi
    fi
    LOG_DIR="$parent/$name-reclone-logs-$ts"
    if ! mkdir -p "$LOG_DIR"; then
        warn "could not create $LOG_DIR. Nothing was changed."
        return 1
    fi
    cp "$WORK/old_status" "$LOG_DIR/old-status.txt"
    cp "$WORK/old_stash" "$LOG_DIR/old-stash.txt"
    kill_repo_git_processes || return 1

    say "Cloning (this can take a while) ..."
    (cd "$REPO_ROOT" && git -c gc.auto=0 clone --no-checkout --progress ${fmt_opt:+"$fmt_opt"} -o "$REMOTE" "$url" "$NEW_REPO") 2>&1 |
        tee "$LOG_DIR/reclone-clone.log"
    rc=${PIPESTATUS[0]}
    if [ "$rc" -ne 0 ]; then
        warn "clone failed (log: $LOG_DIR/reclone-clone.log). The current repository was not touched."
        if [ -d "$NEW_REPO" ]; then note_reclone "Partial clone left at $NEW_REPO; delete it when you no longer need it."; fi
        return 1
    fi
    note_change "cloned $REMOTE into $NEW_REPO"

    # Reads from fd 3 so git commands in the loop cannot consume the list.
    while read -r b sha <&3; do
        if gnew cat-file -e "$sha^{commit}" 2>/dev/null && gnew show-ref --verify -q "refs/heads/$b" &&
            gnew merge-base --is-ancestor "$sha" "refs/heads/$b" 2>/dev/null; then
            n_ok=$((n_ok + 1))
        elif gnew fetch -q --no-tags --update-head-ok "$REPO_ROOT" "refs/heads/$b:refs/heads/$b" \
            >> "$LOG_DIR/reclone-branches.log" 2>&1; then
            n_ok=$((n_ok + 1))
        elif gnew fetch -q --no-tags "$REPO_ROOT" "refs/heads/$b:refs/heads/recovered/$b" \
            >> "$LOG_DIR/reclone-branches.log" 2>&1; then
            printf '%s\n' "$b" >> "$WORK/reclone_recovered"
            continue
        else
            n_fail=$((n_fail + 1))
            printf '%s\n' "$b" >> "$WORK/reclone_failed"
            continue
        fi
        for key in remote merge rebase; do
            if value=$(git config --file "$GIT_COMMON/config" --get "branch.$b.$key"); then
                gnew config "branch.$b.$key" "$value"
            fi
        done
    done 3< "$WORK/old_heads"
    note_change "copied $n_ok local branch(es) into the new clone"

    git config --file "$GIT_COMMON/config" --get-regexp '^remote\..*\.url$' > "$WORK/old_remotes" 2>/dev/null
    while read -r key rurl <&3; do
        rname=${key#remote.}
        rname=${rname%.url}
        [ "$rname" = "$REMOTE" ] && continue
        if gnew remote add "$rname" "$rurl"; then note_change "added remote $rname to the new clone"; fi
    done 3< "$WORK/old_remotes"
    git config --file "$GIT_COMMON/config" --get-regexp '^user\.' > "$WORK/old_user" 2>/dev/null
    while read -r key value <&3; do
        gnew config "$key" "$value"
    done 3< "$WORK/old_user"
    if [ -d "$GIT_COMMON/hooks" ]; then
        find "$GIT_COMMON/hooks" -maxdepth 1 -type f ! -name '*.sample' > "$WORK/old_hooks"
        while IFS= read -r f <&3; do
            if cp -p "$f" "$NEW_REPO/.git/hooks/"; then note_change "copied hook ${f##*/}"; fi
        done 3< "$WORK/old_hooks"
    fi
    if [ -s "$GIT_COMMON/info/exclude" ]; then cp -p "$GIT_COMMON/info/exclude" "$NEW_REPO/.git/info/exclude"; fi

    if [ -n "$old_head" ] && gnew show-ref --verify -q "refs/heads/$old_head"; then
        gnew symbolic-ref HEAD "refs/heads/$old_head"
    elif [ -n "$old_head" ]; then
        note_reclone "The old repository was on branch $old_head, which could not be copied; the new clone is on its default branch."
    fi
    # Fills the empty working tree of the new clone only; the old folder is not touched.
    if ! gnew read-tree --reset -u HEAD; then
        warn "could not fill the working tree of the new clone. The current repository was not touched."
        note_reclone "New clone left at $NEW_REPO; delete it when you no longer need it."
        return 1
    fi
    if ! gnew fsck --connectivity-only --no-dangling --no-progress > "$LOG_DIR/reclone-fsck.log" 2>&1; then
        warn "the new clone failed git fsck (log: $LOG_DIR/reclone-fsck.log). The current repository was not touched."
        note_reclone "New clone left at $NEW_REPO; delete it when you no longer need it."
        return 1
    fi

    if [ "$n_fail" -gt 0 ]; then
        say "These local branch(es) could not be copied (unreadable objects); they stay in the old folder:"
        show_list "$WORK/reclone_failed"
        if ! confirm "Swap the folders anyway?"; then
            note_reclone "Swap not done. New clone: $NEW_REPO. Current repository unchanged."
            return 2
        fi
    fi
    if ! kill_repo_git_processes; then
        note_reclone "Swap not done. New clone: $NEW_REPO. Current repository unchanged."
        return 1
    fi
    if [ -s "$WORK/worktrees" ] && ! remove_worktrees; then
        note_reclone "Swap not done because some worktrees could not be deleted (see warnings). New clone: $NEW_REPO."
        return 1
    fi
    if ! mv "$REPO_ROOT" "$old_moved"; then
        warn "could not rename $REPO_ROOT. The new clone is at $NEW_REPO."
        note_reclone "Swap not done. New clone: $NEW_REPO. Current repository unchanged."
        return 1
    fi
    if ! mv "$NEW_REPO" "$REPO_ROOT"; then
        warn "could not move the new clone into place; putting the old folder back."
        mv "$old_moved" "$REPO_ROOT" || warn "could not put it back: old repository at $old_moved, new clone at $NEW_REPO."
        return 1
    fi
    NEW_REPO=$REPO_ROOT
    note_change "renamed the old repository to $old_moved"
    note_change "moved the new clone to $REPO_ROOT"

    note_reclone "Your shell may still be in the old folder. Run: cd $(printf '%q' "$REPO_ROOT")"
    if [ "$n_status" -gt 0 ]; then
        note_reclone "Uncommitted or untracked files are still in $old_moved (list: $LOG_DIR/old-status.txt). Copy what you need into $REPO_ROOT."
    fi
    if [ "$n_stash" -gt 0 ]; then
        note_reclone "$n_stash stash(es) are in the old folder. To copy the latest one: git fetch $(printf '%q' "$old_moved") refs/stash:refs/heads/recovered/stash"
    fi
    while IFS= read -r b; do
        note_reclone "Local branch $b differs from $REMOTE; your version is in recovered/$b. Compare before merging."
    done < "$WORK/reclone_recovered"
    if [ -s "$WORK/reclone_failed" ]; then
        note_reclone "Branches not copied (unreadable): $(tr '\n' ' ' < "$WORK/reclone_failed")- still in $old_moved."
    fi
    awk -F'\t' 'index($3, "NOT on any branch") { s = $3; sub(/^detached at /, "", s); sub(/ .*/, "", s); print $1, s }' \
        "$WORK/worktrees" > "$WORK/wt_orphans"
    while read -r b sha; do
        note_reclone "Deleted worktree $b was on commit $sha, which is on no branch. The commit is still in the old folder. To keep it: git -C $(printf '%q' "$old_moved") branch recovered/worktree-$b $sha && git fetch $(printf '%q' "$old_moved") recovered/worktree-$b:recovered/worktree-$b"
    done < "$WORK/wt_orphans"
    if [ -f "$REPO_ROOT/.gitmodules" ]; then
        note_reclone "This repository has submodules. Run: git submodule update --init --recursive"
    fi
    if [ "$REF_FORMAT" = "files" ] && find_case_collisions; then
        if [ -s "$WORK/case_names" ]; then
            cp "$WORK/case_names" "$LOG_DIR/case-clash-branches.txt"
            note_reclone "$REMOTE has $(count_lines "$WORK/case_names") branch names that differ only by case (list: $LOG_DIR/case-clash-branches.txt). A fresh clone does not change this; git fetch will keep reporting them. $(case_skip_hint "$LOG_DIR/case-clash-branches.txt")"
        fi
        if [ -s "$WORK/case_names" ] || [ -s "$WORK/case_dirs" ]; then
            note_reclone "Names that differ only by case can make fetch --prune delete and re-add branches again. Full fix: run this script with --repair --reftable (Git $REFTABLE_MIN_GIT+)."
        fi
    fi
    note_reclone "Logs: $LOG_DIR"
    note_reclone "Other settings are still in $old_moved/.git/config if you need them."
    note_reclone "When you are sure nothing is missing, delete the old folder yourself: rm -rf $(printf '%q' "$old_moved")"
    return 0
}

main() {
    local need_refetch=0 need_mmap=0 need_reftable=0 repairable=0 manual=0 rc
    parse_args "$@"
    if ! find_repo; then
        printf 'Error: the current directory is not inside a Git working tree.\n' >&2
        exit 2
    fi
    detect_ref_format
    if [ "$REF_FORMAT" = "reftable" ] && ! git_at_least "$REFTABLE_MIN_GIT"; then
        printf 'Error: this repository uses reftable ref storage, which needs Git %s or newer (%s).\n' \
            "$REFTABLE_MIN_GIT" "$(git version)" >&2
        exit 2
    fi
    WORK=$(mktemp -d "${TMPDIR:-/tmp}/git-repo-repair.XXXXXX") || exit 2
    trap 'rm -rf "$WORK"' EXIT
    trap 'printf "\nInterrupted.\n" >&2; if [ -n "$BACKUP_DIR" ]; then printf "Backup: %s\n" "$BACKUP_DIR" >&2; fi; exit 2' INT TERM
    : > "$WORK/changes"
    : > "$WORK/manual"
    LOG_DIR=$WORK

    say "Repository: $REPO_ROOT"
    say "Git dir:    $GIT_COMMON"
    if ! git config --file "$GIT_COMMON/config" --get "remote.$REMOTE.url" > /dev/null; then
        printf 'Error: remote "%s" is not configured in this repository.\n' "$REMOTE" >&2
        exit 2
    fi

    choose_mode
    if [ "$MODE" = "reclone" ]; then
        GUI_CLIENTS=$(list_gui_clients)
        reclone_repo
        rc=$?
        section "Fresh clone: things to do by hand"
        if [ -s "$WORK/reclone_manual" ]; then awk '!seen[$0]++ { print "  - " $0 }' "$WORK/reclone_manual"; else say "  none"; fi
        exit "$rc"
    fi

    if [ "$DRY_RUN" -eq 1 ]; then check_processes diagnose; else check_processes modify; fi
    diagnose
    print_summary

    if [ -s "$WORK/obj_plan" ] || [ -s "$WORK/fsck_object" ]; then need_refetch=1; fi
    if [ "$FIX_MMAP" -eq 1 ] || [ "$MMAP_DETECTED" -eq 1 ]; then need_mmap=1; fi
    if [ "$FORCE_REFTABLE" -eq 1 ] && [ "$REF_FORMAT" = "reftable" ]; then
        say "  Ref storage is already reftable; --reftable has nothing to do."
    elif [ "$FORCE_REFTABLE" -eq 1 ] || [ -s "$WORK/case_report" ]; then
        need_reftable=1
    fi
    if [ -s "$WORK/remote_locks" ] || [ -s "$WORK/bad_remote" ] || [ -s "$WORK/fsck_remote" ] ||
        [ -s "$WORK/fsck_graph" ] || [ "$need_refetch" -eq 1 ] || [ "$need_mmap" -eq 1 ] ||
        [ "$need_reftable" -eq 1 ]; then
        repairable=1
    fi
    if [ -s "$WORK/bad_local" ] || [ -s "$WORK/bad_other" ] || [ -s "$WORK/bad_head" ] ||
        [ -s "$WORK/fsck_ref" ] || [ -s "$WORK/other_locks" ]; then
        manual=1
    fi

    if [ "$repairable" -eq 0 ]; then
        verify_local
        record_manual_items
        if [ "$manual" -eq 0 ] && [ "$LOCAL_PROBLEMS" -eq 0 ]; then
            section "Result"
            say "  The repository looks healthy. Nothing was changed."
            exit 0
        fi
        section "Things to do by hand"
        if [ -s "$WORK/manual" ]; then awk '!seen[$0]++ { print "  - " $0 }' "$WORK/manual"; else say "  see the local branch section above"; fi
        say "Nothing was changed. No automatic repair applies to these problems."
        say "To start over with a fresh clone, run the script again and choose 2 (or pass --reclone)."
        exit 1
    fi

    if [ "$DRY_RUN" -eq 1 ]; then
        section "Planned repairs (dry run: nothing will be changed)"
        say "  0. Back up $GIT_COMMON next to the working tree"
        if [ -s "$WORK/remote_locks" ]; then say "  1. Remove stale lock files"; fi
        if [ -s "$WORK/obj_plan" ]; then say "  2. Quarantine empty or broken object files"; fi
        if [ -s "$WORK/fsck_graph" ]; then say "  2b. Quarantine stale commit-graph / multi-pack-index"; fi
        if [ -s "$WORK/bad_remote" ]; then say "  3. Remove bad remote-tracking refs for $REMOTE"; fi
        if [ "$need_mmap" -eq 1 ]; then say "  4. mmap fix (split packed-refs, set core.packedGitWindowSize 0)"; fi
        if [ "$need_reftable" -eq 1 ]; then
            say "  4b. git refs migrate --ref-format=reftable (asks first; needs Git $REFTABLE_MIN_GIT+, undo: --ref-format=files)"
        fi
        if [ "$need_refetch" -eq 1 ]; then
            say "  5. git -c gc.auto=0 fetch --refetch --no-auto-maintenance --prune $REMOTE"
        else
            say "  5. git -c gc.auto=0 fetch --no-auto-maintenance --prune $REMOTE"
        fi
        say "     If $REMOTE has branch names that differ only by case, they are skipped for this fetch (after asking)."
        say "  6. git fsck --full, then clean remaining bad remote refs and fetch again (max $MAX_FSCK_CYCLES cycles)"
        verify_local
        record_manual_items
        if [ -s "$WORK/manual" ]; then
            section "Things to do by hand"
            awk '!seen[$0]++ { print "  - " $0 }' "$WORK/manual"
        fi
        exit 1
    fi

    if [ -n "$GUI_CLIENTS" ]; then
        say ""
        say "Quit these GUI Git clients (or turn off their auto-fetch) before continuing."
        say "They can lock refs or write files while the repair runs."
        require_confirm "Have you quit them?"
    fi
    require_confirm "Create a backup and start the repairs listed above?"
    check_processes modify
    create_backup

    repair_locks
    repair_objects
    repair_graphs
    repair_bad_remote_refs
    if [ "$need_mmap" -eq 1 ]; then repair_mmap; fi
    if [ "$need_reftable" -eq 1 ]; then migrate_reftable; fi
    if [ "$need_refetch" -eq 1 ]; then
        fetch_and_recover refetch
    else
        fetch_and_recover plain
    fi
    if [ "$FETCH_FAILED" -eq 0 ]; then
        fsck_loop
        regenerate_graphs
    else
        FSCK_STATE="not run (fetch failed)"
    fi
    final_report
    case "$FSCK_STATE" in
        clean*)
            if [ "$LOCAL_PROBLEMS" -eq 0 ] && [ "$FETCH_FAILED" -eq 0 ] && [ "$OPEN_ITEMS" -eq 0 ]; then exit 0; fi
            ;;
    esac
    section "Outcome"
    say "  The repair did not fully succeed. This run does not clone."
    if [ "$FETCH_FAILED" -eq 1 ] && [ "$FETCH_FAIL_CLASS" = "network" ]; then
        say "  Fix the network or login problem first; a fresh clone needs it too."
    elif [ "$FETCH_FAILED" -eq 1 ] && [ "$FETCH_FAIL_CLASS" = "case-collision" ]; then
        say "  Remote branch names clash by case; a fresh clone does not change that (see the items above)."
    else
        say "  To start over with a fresh clone, run the script again and choose 2 (or pass --reclone)."
    fi
    exit 1
}

main "$@"
