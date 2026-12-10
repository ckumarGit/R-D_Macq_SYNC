#!/bin/bash
# Shared helpers, sourced by other setup.d scripts. Not meant to be run directly.

_is_placeholder() {
    case "$1" in
        ""|"YOUR_USERNAME"|"YOUR_EVEQA_EMAIL" \
        |"YOUR_EMAIL@macquarie.com"|"your_email@macquarie.com" \
        |"changeme"|"REPLACE_ME")
            return 0 ;;
        *) return 1 ;;
    esac
}

# Create a symlink at a root-level path, using sudo if needed. No-op if the
# destination already exists (file, dir, or symlink).
_symlink() {
    local src="$1" dst="$2"
    [ -e "$dst" ] && return 0
    if ln -sfn "$src" "$dst" 2>/dev/null; then
        echo "Symlinked $dst -> $src"
    elif command -v sudo >/dev/null 2>&1 && sudo ln -sfn "$src" "$dst" 2>/dev/null; then
        echo "Symlinked $dst -> $src (via sudo)"
    else
        echo "WARNING: could not create $dst -> $src (no write permission and no sudo)"
    fi
}
