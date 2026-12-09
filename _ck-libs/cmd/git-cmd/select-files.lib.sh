# Shared numbered-list picker sourced by list-untracked-files.sh and list-unstash-files.sh.
# Kept bash 3.2 compatible because macOS ships bash 3.2.
# Commands used:
#   tr ',' ' '   # treat commas in the selection as spaces; everything else is bash builtins

print_numbered() {
  local i=1 item
  for item in "$@"; do
    printf '%4d) %s\n' "$i" "$item"
    i=$((i + 1))
  done
}

confirm() {
  local answer
  read -r -p "$1 [y/N] " answer || return 1
  [[ "$answer" =~ ^[Yy]([Ee][Ss])?$ ]]
}

# Usage: pick_items <count> <prompt>
# Accepts "2", "1 3 5-8", "1,4", "a" (all), or Enter/q (quit).
# Sets PICKED to the chosen 0-based indexes; returns 1 when the user quits.
pick_items() {
  local count="$1" prompt="$2" answer token start end n valid
  local range_re='^([0-9]+)-([0-9]+)$' number_re='^[0-9]+$'
  local -a flags

  while true; do
    PICKED=()
    flags=()
    read -r -p "$prompt" answer || return 1
    answer="$(printf '%s' "$answer" | tr ',' ' ')"

    case "$answer" in
      ""|q|Q) return 1 ;;
      a|A|all|ALL)
        n=0
        while [ "$n" -lt "$count" ]; do PICKED+=("$n"); n=$((n + 1)); done
        return 0
        ;;
    esac

    valid=true
    for token in $answer; do
      if [[ "$token" =~ $range_re ]]; then
        start="${BASH_REMATCH[1]}"
        end="${BASH_REMATCH[2]}"
      elif [[ "$token" =~ $number_re ]]; then
        start="$token"
        end="$token"
      else
        echo "Invalid entry: '$token'." >&2
        valid=false
        break
      fi
      if [ "$start" -lt 1 ] || [ "$end" -gt "$count" ] || [ "$start" -gt "$end" ]; then
        echo "Out of range: '$token' (valid: 1-$count)." >&2
        valid=false
        break
      fi
      for ((n = start; n <= end; n++)); do flags[n]=1; done
    done
    $valid || continue

    for ((n = 1; n <= count; n++)); do
      [ -n "${flags[n]:-}" ] && PICKED+=("$((n - 1))")
    done
    [ "${#PICKED[@]}" -gt 0 ] || return 1
    return 0
  done
}
