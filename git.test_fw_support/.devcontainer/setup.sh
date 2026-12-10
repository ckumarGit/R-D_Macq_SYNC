#!/bin/bash
# postCreateCommand for the dexd devcontainer. Idempotent — safe to re-run.
# All installation (certs, packages, CLI tools, Python, Playwright, Claude Code)
# is handled by devcontainer features. This script wires up runtime config
# that depends on the mounted workspace volumes.
#
# Self-contained: unlike dev_env/setup.sh (docker-compose's copy, which shells
# out to dev_env/entrypoint.sh), each concern here lives in its own script
# under setup.d/, run either sourced (needs to export into this shell) or as
# its own process (isolated — a failure there can't abort this orchestrator).
set -e

D="$(cd "$(dirname "${BASH_SOURCE[0]}")/setup.d" && pwd)"

# These are wiring scripts: they warn but never signal a fatal condition, and
# they guard every real operation with `|| true`. `source` returns the status of
# the file's LAST command, so a trailing `test && echo` that evaluates false —
# e.g. credentials.sh's "no warning needed" path — makes source return 1 and
# aborts this whole orchestrator under `set -e`. `|| true` also suppresses
# errexit inside the sourced file, which is the isolation the header promises.
source "$D/helpers.sh" || true
source "$D/credentials.sh" || true
source "$D/workspace-symlinks.sh" || true

bash "$D/eveqa-tools.sh"

# configure-bashrc is a console-script eveqa-tools.sh just installed (via sudo)
# into the base interpreter's shared site-packages, whose bin dir is on PATH by
# default, so a plain PATH lookup finds it. Guarded because eveqa-tools.sh can
# skip the install (e.g. gh not authenticated), and a bare missing command
# would exit 127 under `set -e`.
if command -v configure-bashrc >/dev/null 2>&1; then
    configure-bashrc
else
    echo "WARNING: configure-bashrc not on PATH — eveqa-tools install was skipped"
fi

bash "$D/runtime-config.sh" || echo "WARNING: runtime-config.sh had a failure — see output above"
bash "$D/claude-prewarm.sh" &

bash "${WORKSPACE}/.claude/hooks/install-git-hooks.sh" 2>/dev/null || true

echo "setup.sh complete"
