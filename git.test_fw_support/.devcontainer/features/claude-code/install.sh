#!/bin/bash
set -e

# Ensure the standard user-local binary path is discoverable in non-login shells.
export PATH="$HOME/.local/bin:$PATH"

ensure_claude_in_usr_local_bin() {
    local detected_path
    detected_path="$(command -v claude 2>/dev/null || true)"

    if [ -x "$HOME/.local/bin/claude" ]; then
        install -m 0755 "$HOME/.local/bin/claude" /usr/local/bin/claude
    elif [ -n "$detected_path" ] && [ -x "$detected_path" ]; then
        install -m 0755 "$detected_path" /usr/local/bin/claude
    fi
}

if command -v claude &>/dev/null; then
    ensure_claude_in_usr_local_bin
    if [ -x "/usr/local/bin/claude" ]; then
        echo "Claude CLI already installed: /usr/local/bin/claude"
        exit 0
    fi

    echo "Claude CLI already installed, but could not place binary at /usr/local/bin/claude"
    exit 1
fi

CA_BUNDLE_PATH=""

for candidate in \
    "/internet_bundle.pem" \
    "/ca-bundle.crt" \
    "/ca_bundle.crt" \
    "/ca_bundle" \
    "/test_tools/.devcontainer/assets/internet_bundle.pem" \
    "/test_tools/.devcontainer/assets/ca-bundle.crt"; do
    if [ -r "$candidate" ]; then
        CA_BUNDLE_PATH="$candidate"
        break
    fi
done

if [ -n "$CA_BUNDLE_PATH" ]; then
    if [ "$CA_BUNDLE_PATH" != "/internet_bundle.pem" ]; then
        cp "$CA_BUNDLE_PATH" /internet_bundle.pem
        CA_BUNDLE_PATH="/internet_bundle.pem"
    fi
    export CURL_CA_BUNDLE="$CA_BUNDLE_PATH"
    export SSL_CERT_FILE="$CA_BUNDLE_PATH"
    echo "Using CA bundle: $CA_BUNDLE_PATH"
else
    echo "WARNING: No CA bundle found at expected locations. Installing Claude without custom CA bundle."
fi

curl -fsSL https://claude.ai/install.sh | bash -s stable

ensure_claude_in_usr_local_bin

if [ ! -x "/usr/local/bin/claude" ]; then
    echo "ERROR: Claude CLI installation finished but '/usr/local/bin/claude' was not found."
    echo "Checked PATH: $PATH"
    echo "Detected command path: $(command -v claude 2>/dev/null || echo 'not found')"
    echo "Checked candidate: $HOME/.local/bin/claude"
    exit 1
fi

echo "Claude CLI installed successfully: /usr/local/bin/claude"

# Register everest_marketplace so Claude knows about it and can resolve plugin
# descriptions and install commands. Runs at feature-install time so the
# marketplace is available on first container start without a postCreate step.
echo "Registering everest_marketplace ..."
/usr/local/bin/claude --dangerously-skip-permissions plugin marketplace add macquarie-sdlc/everest_marketplace >/dev/null 2>&1 && \
    echo "everest_marketplace registered." || \
    echo "WARNING: everest_marketplace registration failed (network issue?). Will retry in setup.sh."
