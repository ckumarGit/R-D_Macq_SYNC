#!/usr/bin/env bash
# Create or activate a Python venv named venv_<name>, in the current directory or the shared folder.
# Source it from bash or zsh, so the activation stays in your shell:
## source /cmd/venv-create-activate.sh
# Shared folder: $LOCAL_VENV_DIR, else /Users/ckuma2/local_venv.
# Has its own picker: git-cmd/select-files.lib.sh is bash-only and this file must also run in zsh.
# Commands used:
#   python3 -m venv <dir>      # create the venv
#   . <dir>/bin/activate       # activate it in the current shell
#   mkdir -p <shared folder>   # create the shared folder on first use

if [ -n "${ZSH_VERSION:-}" ]; then
  case "$ZSH_EVAL_CONTEXT" in
    *:file*) ;;
    *) echo "Activation only works when sourced. Run: source $0" >&2; exit 1 ;;
  esac
elif [ -n "${BASH_VERSION:-}" ]; then
  if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    echo "Activation only works when sourced. Run: source ${BASH_SOURCE[0]}" >&2
    exit 1
  fi
else
  echo "Source this file from bash or zsh." >&2
  return 1 2>/dev/null || exit 1
fi

_venv_list() {
  local number=1 item
  for item in "$@"; do
    printf '%4d) %s\n' "$number" "$item"
    number=$((number + 1))
  done
}

# Usage: _venv_pick <count> <question>; sets VENV_PICK to the 0-based choice.
_venv_pick() {
  local answer
  while true; do
    printf '%s' "$2"
    read -r answer || return 1
    case "$answer" in
      ""|q|Q) return 1 ;;
      *[!0-9]*) ;;
      *)
        if [ "$((10#$answer))" -ge 1 ] && [ "$((10#$answer))" -le "$1" ]; then
          VENV_PICK=$((10#$answer - 1))
          return 0
        fi
        ;;
    esac
    echo "Enter one number from 1 to $1, or press Enter to quit." >&2
  done
}

_venv_main() {
  # zsh: 0-based arrays like bash, and an empty list when no venv_* matches.
  [ -n "${ZSH_VERSION:-}" ] && setopt local_options ksh_arrays null_glob
  local shared="${LOCAL_VENV_DIR:-/Users/ckuma2/local_venv}" dir name target candidate answer
  local -a found
  _venv_list "Activate from $shared" "Activate from current directory ($PWD)" "Create new"
  _venv_pick 3 "Choose 1-3 (Enter to quit): " || { echo "Nothing changed."; return 0; }

  if [ "$VENV_PICK" -eq 2 ]; then
    _venv_list "Current directory ($PWD)" "$shared"
    _venv_pick 2 "Create where? 1-2 (Enter to quit): " || { echo "Nothing changed."; return 0; }
    if [ "$VENV_PICK" -eq 0 ]; then dir="$PWD"; else dir="$shared"; fi
    printf 'Name (creates venv_<name>): '
    read -r name || return 1
    case "$name" in
      ""|*[!A-Za-z0-9._-]*)
        echo "Use letters, digits, '.', '_' or '-' only. Nothing changed." >&2
        return 1
        ;;
    esac
    target="$dir/venv_$name"
    if [ -e "$target" ]; then
      echo "$target already exists. Nothing changed." >&2
      return 1
    fi
    mkdir -p "$dir" && python3 -m venv "$target" || { echo "Could not create $target." >&2; return 1; }
    echo "Created $target"
    printf 'Activate it now? [y/N] '
    read -r answer || answer=""
    case "$answer" in
      y|Y|yes|Yes|YES) . "$target/bin/activate" && echo "Active: $VIRTUAL_ENV" ;;
    esac
    return 0
  fi

  if [ "$VENV_PICK" -eq 0 ]; then dir="$shared"; else dir="$PWD"; fi
  found=()
  for candidate in "$dir"/venv_*; do
    [ -f "$candidate/bin/activate" ] && found+=("$candidate")
  done
  if [ "${#found[@]}" -eq 0 ]; then
    echo "No venv_* found in $dir."
    return 0
  fi
  _venv_list "${found[@]##*/}"
  _venv_pick "${#found[@]}" "Activate which? (Enter to quit): " || { echo "Nothing changed."; return 0; }
  . "${found[$VENV_PICK]}/bin/activate" && echo "Active: $VIRTUAL_ENV"
}

_venv_main
_venv_rc=$?
# Sourced: remove the helpers so they do not stay in the user's shell.
unset -f _venv_main _venv_pick _venv_list
unset VENV_PICK
eval "unset _venv_rc; return $_venv_rc"
