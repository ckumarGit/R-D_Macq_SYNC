#!/bin/bash
# Run backgrounded by setup.sh (bash claude-prewarm.sh &).
# Trigger Claude install (if needed) and reload-plugins in the background so
# Claude is ready when the user opens their first terminal.
#
# Uses /dexd/usr/local/bin/claude — the dexd auto-installer+executor script
# that restores from /vscode/claude-versions cache or downloads via dexdapi.
# This is the correct path for dexd containers; our devcontainer feature
# install.sh is a fallback for non-dexd environments.
DEXD_CLAUDE="/dexd/usr/local/bin/claude"
if [ -x "$DEXD_CLAUDE" ]; then
    _CLAUDE="$DEXD_CLAUDE"
elif command -v claude >/dev/null 2>&1; then
    _CLAUDE="$(command -v claude)"
else
    _CLAUDE=""
fi
if [ -n "$_CLAUDE" ]; then
    # Install the everest-skills and everest-ops plugins so skills are available immediately.
    # Marketplace registration happens earlier in the claude-code feature install.sh.
    "$_CLAUDE" --dangerously-skip-permissions plugin install everest-skills@everest >/dev/null 2>&1 || true
    "$_CLAUDE" --dangerously-skip-permissions plugin install everest-ops@everest >/dev/null 2>&1 || true
    "$_CLAUDE" --dangerously-skip-permissions /reload-plugins >/dev/null 2>&1 || true
fi
