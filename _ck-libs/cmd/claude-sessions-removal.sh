#!/usr/bin/env bash
# List local Claude Code sessions by last-used (or created) time, then move the
# inactive sessions you pick into a private trash folder. Nothing is deleted.
# Usage:
## claude-sessions-removal.sh        # list, pick, confirm, move to trash
## claude-sessions-removal.sh -l     # list only, change nothing
#   -c  sort by created time instead of last used
#   -o  oldest first (default: newest first)
# Claude folder: $CLAUDE_CONFIG_DIR, else ~/.claude. Times are UTC, read from the transcripts.
# Restore: move files under <claude folder>/session-trash/<batch>/ back to the same relative paths.
# Protected: sessions whose Claude process is running, or registered from another container.
# Kept bash 3.2 compatible because macOS ships bash 3.2.
# Commands used:
#   ps -p <pid>; ps -U <uid> -o pid=,comm=   # is a Claude process still running
#   readlink /proc/self/ns/pid               # this container's PID namespace (Linux only)
#   grep -o / sort / wc -c                   # timestamps, project and size from each transcript
#   mkdir -m 700; mv                         # private trash folder; move the selected session files

set -u
umask 077

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$SCRIPT_DIR/git-cmd/select-files.lib.sh"

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
UUID_RE='^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$'
TAB="$(printf '\t')"
NL='
'
LIST_ONLY=false
SORT_FIELD=1
SORT_ORDER=r

while getopts "lcoh" opt; do
  case "$opt" in
    l) LIST_ONLY=true ;;
    c) SORT_FIELD=2 ;;
    o) SORT_ORDER= ;;
    h) sed -n '2,17p' "$0"; exit 0 ;;
    *) sed -n '2,17p' "$0" >&2; exit 2 ;;
  esac
done

if [ ! -d "$CLAUDE_DIR/projects" ]; then
  echo "No projects folder under $CLAUDE_DIR." >&2
  exit 1
fi
CLAUDE_DIR="$(cd "$CLAUDE_DIR" && pwd -P)"

# Sets RUNNING_IDS, OTHER_IDS (newline lists) and BLOCKER (empty when removal is safe).
scan_activity() {
  local file pid sid domain own_ns live_pids=" " name
  RUNNING_IDS=""
  OTHER_IDS=""
  BLOCKER=""
  own_ns="$(readlink /proc/self/ns/pid 2>/dev/null || true)"
  for file in "$CLAUDE_DIR"/sessions/*.json; do
    [ -f "$file" ] || continue
    pid="$(grep -o '"pid":[0-9]*' "$file" | head -1 | cut -d: -f2)"
    sid="$(grep -o '"sessionId":"[^"]*"' "$file" | head -1 | cut -d'"' -f4)"
    domain="$(grep -o '"pidDomain":"[^"]*"' "$file" | head -1 | cut -d'"' -f4)"
    if [ -z "$pid" ] || ! [[ "$sid" =~ $UUID_RE ]]; then
      BLOCKER="Cannot read $file; removal is disabled."
      continue
    fi
    if [ -n "$own_ns" ] && [ -n "$domain" ] && [[ "$domain" != *"$own_ns"* ]]; then
      OTHER_IDS="$OTHER_IDS$sid$NL"
    elif ps -p "$pid" >/dev/null 2>&1; then
      RUNNING_IDS="$RUNNING_IDS$sid$NL"
      live_pids="$live_pids$pid "
    fi
  done
  while read -r pid name; do
    [ -n "$pid" ] || continue
    name="${name##*/}"
    case "$name" in
      claude-sess*) ;;
      claude*)
        case "$live_pids" in
          *" $pid "*) ;;
          *) BLOCKER="Claude process $pid is running but not registered in $CLAUDE_DIR/sessions; close it first." ;;
        esac
        ;;
    esac
  done <<EOF
$(ps -U "$(id -u)" -o pid=,comm= 2>/dev/null)
EOF
}

in_list() {
  case "$NL$2" in *"$NL$1$NL"*) return 0 ;; esac
  return 1
}

state_of() {
  if in_list "$1" "$RUNNING_IDS"; then echo RUNNING
  elif in_list "$1" "$OTHER_IDS"; then echo OTHER-CT
  else echo inactive
  fi
}

# One tab-separated row per session: last, created, state, id, size, path, project.
collect_rows() {
  local file sid stamps created last project size seen=""
  for file in "$CLAUDE_DIR"/projects/*/*.jsonl; do
    [ -f "$file" ] && [ ! -L "$file" ] || continue
    sid="$(basename "$file" .jsonl)"
    [[ "$sid" =~ $UUID_RE ]] || continue
    stamps="$(grep -ao '"timestamp":"[^"]*"' "$file" | cut -d'"' -f4 | LC_ALL=C sort)"
    created="$(printf '%s\n' "$stamps" | head -1)"
    last="$(printf '%s\n' "$stamps" | tail -1)"
    project="$(grep -ao '"cwd":"[^"]*"' "$file" | tail -1 | cut -d'"' -f4)"
    [ -n "$project" ] || project="$(basename "$(dirname "$file")")"
    size="$(wc -c < "$file" | tr -d ' ')"
    seen="$seen$sid$NL"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "${last:--}" "${created:--}" "$(state_of "$sid")" "$sid" "$size" "$file" "$project"
  done
  for sid in $RUNNING_IDS $OTHER_IDS; do
    in_list "$sid" "$seen" && continue
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' - - "$(state_of "$sid")" "$sid" 0 - "(no transcript yet)"
  done
}

fmt_time() {
  local t="$1"
  if [ "$t" = "-" ]; then printf 'unknown'; return; fi
  t="${t:0:19}"
  printf '%s' "${t/T/ }"
}

print_header() {
  printf '%4s  %-8s  %-19s  %-19s  %-36s  %s\n' No. State "Created (UTC)" "Last used (UTC)" Session Project
}

print_row() {
  printf '%4s  %-8s  %-19s  %-19s  %-36s  %s\n' "$1" "${STATES[$2]}" \
    "$(fmt_time "${CREATED[$2]}")" "$(fmt_time "${LAST[$2]}")" "${IDS[$2]}" "${PROJECTS[$2]}"
}

scan_activity
LAST=(); CREATED=(); STATES=(); IDS=(); SIZES=(); PATHS=(); PROJECTS=()
while IFS="$TAB" read -r last created state sid size path project; do
  [ -n "$sid" ] || continue
  LAST+=("$last"); CREATED+=("$created"); STATES+=("$state"); IDS+=("$sid")
  SIZES+=("$size"); PATHS+=("$path"); PROJECTS+=("$project")
done <<EOF
$(collect_rows | LC_ALL=C sort -t "$TAB" -k"$SORT_FIELD,$SORT_FIELD$SORT_ORDER")
EOF

COUNT="${#IDS[@]}"
if [ "$COUNT" -eq 0 ]; then
  echo "No Claude sessions found under $CLAUDE_DIR."
  exit 0
fi

print_header
for ((i = 0; i < COUNT; i++)); do print_row "$((i + 1))" "$i"; done
echo "RUNNING = live here; OTHER-CT = registered from another container (cannot verify). Both are protected."
[ -n "$BLOCKER" ] && echo "Safety notice: $BLOCKER"
$LIST_ONLY && exit 0
[ -z "$BLOCKER" ] || exit 1

pick_items "$COUNT" "Sessions to move to trash (e.g. 2, 1 3 5-8, a = all), Enter to quit: " || { echo "Nothing changed."; exit 0; }

CHOSEN=()
for index in "${PICKED[@]}"; do
  if [ "${STATES[$index]}" = inactive ]; then
    CHOSEN+=("$index")
  else
    echo "Skipping protected session ${IDS[$index]} (${STATES[$index]})."
  fi
done
if [ "${#CHOSEN[@]}" -eq 0 ]; then
  echo "No inactive session selected. Nothing changed."
  exit 0
fi

echo "Selected:"
print_header
for index in "${CHOSEN[@]}"; do print_row "$((index + 1))" "$index"; done
echo "Moves each transcript, its subagent folder, file-history and session-env to $CLAUDE_DIR/session-trash."
echo "Shared history (history.jsonl) is not changed and may still mention these sessions."
confirm "Move ${#CHOSEN[@]} session(s) to trash?" || { echo "Nothing changed."; exit 0; }

scan_activity
MOVES=()
for index in "${CHOSEN[@]}"; do
  sid="${IDS[$index]}"
  transcript="${PATHS[$index]}"
  if [ -n "$BLOCKER" ] || [ "$(state_of "$sid")" != inactive ]; then
    echo "Session $sid became active, or activity cannot be checked. Nothing changed." >&2
    exit 1
  fi
  if [ ! -f "$transcript" ] || [ -L "$transcript" ] || [ "$(wc -c < "$transcript" | tr -d ' ')" != "${SIZES[$index]}" ]; then
    echo "Session $sid changed since it was listed. Nothing changed." >&2
    exit 1
  fi
  for candidate in "$transcript" "${transcript%.jsonl}" "$CLAUDE_DIR/file-history/$sid" "$CLAUDE_DIR/session-env/$sid"; do
    [ -e "$candidate" ] || [ -L "$candidate" ] || continue
    if [ -L "$candidate" ]; then
      echo "Refusing symbolic link $candidate. Nothing changed." >&2
      exit 1
    fi
    MOVES+=("$candidate")
  done
done

TRASH="$CLAUDE_DIR/session-trash"
if [ -L "$TRASH" ]; then
  echo "Refusing symbolic link $TRASH. Nothing changed." >&2
  exit 1
fi
mkdir -p -m 700 "$TRASH" || exit 1
BATCH="$TRASH/$(date +%Y%m%d-%H%M%S)-$$"
mkdir -m 700 "$BATCH" || exit 1
for index in "${CHOSEN[@]}"; do echo "session ${IDS[$index]}"; done > "$BATCH/manifest.txt"

for source in "${MOVES[@]}"; do
  relative="${source#"$CLAUDE_DIR"/}"
  if ! { mkdir -p "$BATCH/$(dirname "$relative")" && mv -- "$source" "$BATCH/$relative"; }; then
    echo "Move failed for $source. Files already moved are in $BATCH (see manifest.txt)." >&2
    exit 1
  fi
  echo "moved $relative" >> "$BATCH/manifest.txt"
done
echo "Moved ${#CHOSEN[@]} session(s). Recovery folder: $BATCH"
