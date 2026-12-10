#!/bin/bash
# Sourced by setup.sh (exports AWS_SHARED_CREDENTIALS_FILE / AWS_CONFIG_FILE
# for later steps' child processes, e.g. dbt/gh). Requires helpers.sh
# (_symlink) to already be sourced.

# ========================================
# TEST_WORKDIR PERMISSIONS
# ========================================
# Named Docker volumes are owned by root. Fix ownership so the container user can read/write.
if [ -n "$TEST_WORKDIR" ] && [ -d "$TEST_WORKDIR" ]; then
    sudo chown -R "$(id -u):$(id -g)" "$TEST_WORKDIR" 2>/dev/null || true
fi

# ========================================
# /test_tools COMPATIBILITY SYMLINK
# ========================================
# Under dexd, $WORKSPACE may be /projects/cgmalpha.test_tools or similar.
# Create /test_tools -> $WORKSPACE so all hardcoded /test_tools paths still work.
if [ "$WORKSPACE" != "/test_tools" ]; then
    _symlink "$WORKSPACE" /test_tools
fi

# ========================================
# DEXD-MANAGED DIRECTORY WIRING
# ========================================
# Under dexd, credentials and configs live under /dexd rather than ~/.
# Only fall back to /dexd/aws when there's no dexd-managed ~/.aws/config —
# mirrors the guard in /dexd/etc/profile.d/dexd.sh. If ~/.aws/config exists,
# it already has working credential_process entries (pull-based, on-demand);
# forcing AWS_CONFIG_FILE/AWS_SHARED_CREDENTIALS_FILE to /dexd/aws/* here
# silently reverts to the legacy push-based sync, which is gated on the dexd
# dashboard being open in a browser tab and fails quietly otherwise.
if [ ! -d "$HOME/.aws" ] || [ -z "$(ls -A "$HOME/.aws" 2>/dev/null)" ]; then
    if [ -d /dexd/aws ]; then
        export AWS_SHARED_CREDENTIALS_FILE=/dexd/aws/credentials
        export AWS_CONFIG_FILE=/dexd/aws/config
        echo "AWS: using dexd-managed credentials from /dexd/aws"
    fi
else
    echo "AWS: using dexd credential_process from ~/.aws/config"
fi

# ========================================
# WORKSPACE SYMLINKS
# ========================================
# Under dexd, additional repos land in /projects/<repo-name>.
# Under docker-compose, siblings sit under /workspace.
for mapping in "cgmde.everest-helm-apps:everest-helm-apps:EVEREST_HELM_APPS_DIR" "cgmde.everest-dockerfiles:everest-dockerfiles:EVEREST_DOCKERFILES_DIR" "cgmde.everest-helm-infra:everest-helm-infra:" "everest_marketplace:everest_marketplace:" "cgmda.data-model-metadata:data-model-metadata:" "dataiku:dataiku:"; do
    repo_dir="${mapping%%:*}"
    rest="${mapping#*:}"
    link_name="${rest%%:*}"
    env_var="${rest##*:}"
    override=""
    [ -n "$env_var" ] && override="${!env_var}"
    if [ -n "$env_var" ] && [ -n "$override" ] && [ -d "/projects/$override" ]; then
        _symlink "/projects/$override" "/$link_name"
        continue
    fi
    for candidate in "/projects/$repo_dir" "/projects/$link_name" "/workspace/$repo_dir" "/workspace/$link_name"; do
        if [ -d "$candidate" ]; then
            _symlink "$candidate" "/$link_name"
            break
        fi
    done
done
unset mapping repo_dir rest link_name env_var override candidate

# dbt profiles
if [ "${ENABLE_DBT:-false}" = "true" ]; then
    if [ -d "$WORKSPACE/dev_env/dbt" ]; then
        mkdir -p ~/dbt 2>/dev/null || true
        cp -r "$WORKSPACE/dev_env/dbt/." ~/dbt/ 2>/dev/null || true
        _symlink ~/dbt /dbt
    fi
fi

# MCP server files
if [ -d "$WORKSPACE/dev_env/mcp-server" ]; then
    mkdir -p ~/mcp 2>/dev/null || true
    cp -r "$WORKSPACE/dev_env/mcp-server/." ~/mcp/ 2>/dev/null || true
    _symlink ~/mcp /mcp
fi

chmod +x "$WORKSPACE/scripts/auto.py" 2>/dev/null || true
_symlink "$WORKSPACE/robots" /robots
