#!/bin/bash
# Run as its own process by setup.sh (bash runtime-config.sh || true).
# Deliberately no `set -e`: this combines several independent, unrelated
# steps (git config, legacy skills symlinks, dbt deps, Jupyter) and one
# failing shouldn't skip the rest — same fault-tolerance the old
# dev_env/entrypoint.sh had (it had no set -e either, and always exited 0).

# ========================================
# GIT GLOBAL CONFIGURATION
# ========================================
echo "Setting up Git global configuration..."

if [ -n "$EVEQA_USER" ]; then
    git config --global user.name "$EVEQA_USER"
    echo "✓ Git user.name set to: $EVEQA_USER"
fi

if [ -n "$EVEQA_EMAIL" ]; then
    git config --global user.email "$EVEQA_EMAIL"
    echo "✓ Git user.email set to: $EVEQA_EMAIL"
elif [ -n "$CONFLUENCE_USERNAME" ] && [[ "$CONFLUENCE_USERNAME" == *"@macquarie.com" ]]; then
    git config --global user.email "$CONFLUENCE_USERNAME"
    echo "✓ Git user.email set from confluence_username: $CONFLUENCE_USERNAME"
elif [ -n "$EVEQA_USER" ]; then
    git config --global user.email "${EVEQA_USER}@macquarie.com"
    echo "✓ Git user.email derived from EVEQA_USER: ${EVEQA_USER}@macquarie.com"
fi

git config --global init.defaultBranch master
git config --global pull.rebase false
git config --global core.autocrlf input
git config --global http.sslCAInfo /internet_bundle.pem
git config --global http.sslverify true
echo "✓ Git global configuration completed"

# ========================================
# DBT SETUP
# ========================================
if [ "${ENABLE_DBT:-false}" = "true" ]; then
    if [ -d "$WORKSPACE/robots/dbt_test_macros" ]; then
        echo "copying test macro files to dbt"
        mkdir -p /dbt/redshift_dbt/tests/generic
        cp "$WORKSPACE/robots/dbt_test_macros/"* /dbt/redshift_dbt/tests/generic/
    fi
    echo "Installing dbt dependencies..."
    if [ -f "/dbt/profiles.yml" ]; then
        # append_to_bashrc is not defined anywhere in this repo (pre-existing
        # latent bug carried over as-is) — guarded so it can't block dbt deps.
        append_to_bashrc "export DBT_PROFILES_DIR=/dbt" "# DBT_PROFILES_DIR" 2>/dev/null || true
        echo "DBT_PROFILES_DIR set to /dbt"
    else
        echo "WARNING: dbt profiles.yml not found at /dbt/profiles.yml"
    fi
    if dbt deps --project-dir /dbt/redshift_dbt 2>&1; then
        echo "dbt dependencies installed successfully."
    else
        echo "WARNING: dbt deps command failed with exit code $?. Continuing anyway..."
    fi
else
    echo "dbt setup skipped (ENABLE_DBT not set to true)"
fi

# ========================================
# JUPYTER
# ========================================
mkdir -p ~/.jupyter
cat <<'JUPYTERCONFIG' > ~/.jupyter/jupyter_lab_config.py
c.ServerApp.terminado_settings = {'shell_command': ['/bin/bash']}
JUPYTERCONFIG

# Runtime-aware:
#   dexd:          managed by customizations.dexd.services, skip nohup launch here
#   docker-compose: launch via nohup with user-writable log path
# Set ENABLE_JUPYTER=false to disable in either runtime.
ENABLE_JUPYTER="${ENABLE_JUPYTER:-false}"
if [ "$ENABLE_JUPYTER" = "true" ] || [ "$ENABLE_JUPYTER" = "1" ]; then
    if [ -d /dexd ]; then
        echo "JupyterLab: managed by dexd services (http://localhost:8888)"
    else
        JUPYTER_LOG="${TEST_WORKDIR:-$HOME}/jupyter.log"
        echo "Starting JupyterLab..."
        nohup jupyter lab \
            --ip=0.0.0.0 \
            --port=8888 \
            --no-browser \
            --ServerApp.token='' \
            --ServerApp.password='' \
            --ServerApp.terminado_settings="{'shell_command':['/bin/bash']}" \
            --notebook-dir="$WORKSPACE" \
            > "$JUPYTER_LOG" 2>&1 &
        JUPYTER_PID=$!
        sleep 3
        if ps -p $JUPYTER_PID > /dev/null; then
            echo "JupyterLab is running at http://localhost:8888"
            echo "Logs: $JUPYTER_LOG"
        else
            echo "WARNING: JupyterLab may have failed to start. Check: cat $JUPYTER_LOG"
        fi
    fi
else
    echo "JupyterLab: disabled (ENABLE_JUPYTER=$ENABLE_JUPYTER)"
fi
