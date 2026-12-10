#!/bin/bash
# Run as its own process by setup.sh (bash eveqa-tools.sh) — nothing later
# needs anything this exports, so isolation doesn't cost anything.
set -e

# Step 1: Install the released wheel to get all transitive deps resolved and
#         `auto` registered as a console-script entry point.
# Step 2: Immediately follow with an editable install of the workspace source
#         so that live edits to scripts/ and testset_lib/ take effect without
#         reinstalling (hot-reload for development).
# The editable install overwrites the wheel's eveqa_tools, scripts, and
# testset_lib packages in-place; PATH/PYTHONPATH no longer need raw directory
# entries for scripts/ or testset_lib/ — pip's site-packages handles it.
# Installs land in the base interpreter's shared site-packages — the same
# root-owned location the eveqa-setup Feature already filled with every pinned
# dependency during the image build (keeps this to ONE environment: resolving
# a second interpreter previously installed the whole dependency tree twice and
# left `auto` in a different bin dir than its own deps). That means these
# installs need root, hence the `sudo` below — safe here because uv's PyPI
# mirror config is passed as explicit CLI flags (not env vars), and GH_TOKEN is
# only needed by the unprivileged `gh`/`git` steps above, never by uv itself.
# uv has no working --user mode (tested: it errors "pip's --user is unsupported"),
# so this is the only way to add packages here without a second venv.
_PY="$(command -v python3)"
_UV="sudo $_PY -m uv pip"
_SCRIPTS_DIR="$($_PY -c 'import sysconfig; print(sysconfig.get_path("scripts"))')"
# That scripts directory is not on PATH (see install.sh's matching symlink step for
# requirements.txt) — mirror the same convention here for auto/configure-bashrc/nimbus,
# which land there on every container start rather than only at image build time.
_link_scripts() {
    for f in "${_SCRIPTS_DIR}"/*; do
        sudo ln -sf "$f" /usr/local/bin/
    done
}

# eveqa_tools[all] resolves its deps from an index, and pypi.org is unreachable on
# the corporate network. Nearly everything is already present in the active venv
# from the image build, but the extras still need an index to check against, so
# point it at the mirror. Must come after the `install` subcommand: --index-url is
# an install option, not a general pip/uv option. uv does not read PIP_CONFIG_FILE
# (verified against uv 0.12.11), and accepts --trusted-host only as a silent
# pip-compat no-op — it does not error, it just has no effect. --allow-insecure-host
# is the flag that actually takes effect, passed explicitly below.
# uv's default --index-strategy is first-index: it resolves a package name against
# the first configured index that has ANY version of it and never checks the others,
# unlike pip which searches all configured indexes for the best version. With 3
# indexes configured below, that can fail to resolve a version pip would have found.
# unsafe-best-match restores pip-equivalent cross-index resolution.
_ARTIFACTORY_PYPI_HOST="artifactory.devtools.syd.c1.macquarie.com"
_UV_MIRROR_ARGS=(
    --allow-insecure-host "${_ARTIFACTORY_PYPI_HOST}"
    --index-strategy unsafe-best-match
    --index-url "https://${_ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/pypi-package-index/simple"
    --extra-index-url "https://${_ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/pypi-remote/simple"
    --extra-index-url "https://${_ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/shared-pypi/simple"
)
_WHEEL_TMP="$(mktemp -d)"
echo "eveqa-tools: downloading latest wheel via gh CLI ..."
# Ensure GH_TOKEN is set so gh works even before the user has run gh auth login.
# On fresh containers ~/.config/gh/hosts.yml doesn't exist yet, but dexd always
# provides a token via its API socket.
if [ -z "${GH_TOKEN:-}" ] && [ -x /opt/dexd/github/token.sh ]; then
    _tok=$(/opt/dexd/github/token.sh 2>/dev/null || true)
    [ -n "$_tok" ] && export GH_TOKEN="$_tok"
    unset _tok
fi
# Download from the latest release by pattern — decouples the tag name from the
# wheel version so manual asset replacements don't require a setup.sh update.
# --reinstall-package: a manual asset replacement under the same version string
# would otherwise be skipped as "already satisfied" — this forces this one
# package to relink from the freshly downloaded wheel every run, without
# reinstalling its unrelated transitive deps.
if command -v gh >/dev/null 2>&1 && gh release download \
        --repo macquarie-sdlc/cgmalpha.test_tools \
        --pattern "eveqa_tools-*.whl" \
        --dir "${_WHEEL_TMP}" 2>/dev/null; then
    EVEQA_WHEEL_FILE=$(ls "${_WHEEL_TMP}"/eveqa_tools-*.whl 2>/dev/null | head -1)
    echo "eveqa-tools: installing $(basename ${EVEQA_WHEEL_FILE}) ..."
    $_UV install --system --quiet "${_UV_MIRROR_ARGS[@]}" --reinstall-package eveqa-tools \
        "${EVEQA_WHEEL_FILE}[all]" || true
else
    echo "WARNING: eveqa-tools wheel download failed (gh not installed or not authenticated)."
    echo "  The 'auto' command will not be available until you fix this and rebuild the container."
    echo "  To authenticate gh: run 'gh auth login' in a terminal, then rebuild the devcontainer."
fi
rm -rf "${_WHEEL_TMP}"
if [ -f "$WORKSPACE/scripts/devops.py" ]; then
    echo "eveqa-tools: applying editable overlay from workspace (enables hot-reload) ..."
    # --reinstall-package: without it, uv's installed-distribution scan can find the
    # workspace's own eveqa_tools.egg-info (a normal build artifact left in $WORKSPACE
    # by this very install) on PYTHONPATH once configure-bashrc has added $WORKSPACE to
    # it, concludes eveqa-tools is already satisfied, and skips reinstalling — silently
    # leaving the shared site-packages without the auto and configure-bashrc
    # console-scripts on a container rebuild reusing ~/.bashrc.
    $_UV install --system --quiet "${_UV_MIRROR_ARGS[@]}" --reinstall-package eveqa-tools \
        -e "$WORKSPACE" || true
else
    echo "eveqa-tools: skipping editable overlay — workspace is a partial worktree, using wheel only."
fi
_link_scripts

# ============================================================
# Nimbus CLI (CGMDATAT-3766) — private repo, no release tags exist. Deliberately unpinned:
# tracks the ref below (normally master) so every rebuild picks up the latest Nimbus CLI.
# Trade-off: a rebuild can pick up an upstream breaking change with no version to roll
# back to (see design.md §3). See _NIMBUS_REF below for the current (temporary) pin.
#
# Editable install from a clone, NOT a `git+https://...#subdirectory=` VCS install: nimbus's
# pyproject.toml declares no package-data for its compiled Go template bindings
# (nimbus/devrunner/apply/templates_engine/gotemplate/bind/*.so), so a regular (non-editable)
# wheel build silently drops them, and `nimbus` fails at import with "cannot open shared
# object file". Editable install points back at the source clone, where the .so files still
# live, matching cgmde.nimbus's own install_nimbus_cli.sh (pip install -e ./nimbus_common,
# pip install -e ./nimbus). Confirmed this is a pip-vs-uv-independent upstream packaging gap.
# ============================================================
_NIMBUS_REPO="macquarie-sdlc/cgmde.nimbus"
# TEMPORARY: pinned to the linux/arm64 native-library fix branch pending
# https://github.com/macquarie-sdlc/cgmde.nimbus/pull/31 merging - master has no
# linux/arm64 build of template_linux.so/helm_render_linux.so, so nimbus import
# crashes on any arm64 devcontainer host (see progress.md). Revert to
# _NIMBUS_REF="master" once PR #31 merges.
_NIMBUS_REF="feature/linux-arm64-native-libs"
if [ -n "${GH_TOKEN:-}" ]; then
    echo "nimbus: installing CLI from ${_NIMBUS_REPO}@${_NIMBUS_REF} ..."
    _NIMBUS_SRC="$HOME/.cache/nimbus-src"
    rm -rf "$_NIMBUS_SRC"
    git clone --quiet --depth 1 --branch "$_NIMBUS_REF" "https://${GH_TOKEN}@github.com/${_NIMBUS_REPO}.git" "$_NIMBUS_SRC" || true
    if [ -d "$_NIMBUS_SRC" ]; then
        # --reinstall-package: nimbus carries no release tags and its version string
        # (0.1.1) never moves even though this clone tracks _NIMBUS_REF's HEAD, so
        # without this a rebuild that lands new upstream commits under the same
        # version would be skipped as "already satisfied" and silently keep the old code.
        $_UV install --system --quiet "${_UV_MIRROR_ARGS[@]}" \
            --reinstall-package nimbus --reinstall-package nimbus_common \
            -e "${_NIMBUS_SRC}/nimbus_common" -e "${_NIMBUS_SRC}/nimbus" || true
        _link_scripts
    fi
    if command -v nimbus >/dev/null 2>&1; then
        nimbus set ssl_cert_path /ca-bundle.crt || true
        if [ -d /everest-helm-apps ]; then
            nimbus set repo_root_folder /everest-helm-apps || true
        else
            echo "WARNING: /everest-helm-apps not present — skipping nimbus repo_root_folder config."
        fi
        echo "nimbus: $(nimbus --version 2>/dev/null || echo 'installed, --version unsupported')"
    else
        echo "WARNING: nimbus CLI install ran but 'nimbus' is not on PATH."
    fi
else
    echo "WARNING: nimbus CLI install skipped (GH_TOKEN unavailable)."
    echo "  Same auth this script uses for the eveqa-tools wheel — see the GH_TOKEN block above."
fi

echo "eveqa-tools: $(auto --version 2>/dev/null || echo 'auto not yet on PATH — will be after shell restart')"
