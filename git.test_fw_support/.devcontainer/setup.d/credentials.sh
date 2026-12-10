#!/bin/bash
# Sourced by setup.sh (must export into the parent shell — later steps like
# git-config.sh read EVEQA_USER/EVEQA_EMAIL from the inherited environment).
# Requires helpers.sh (_is_placeholder) to already be sourced.
#
# Priority for each credential:
#   EVEQA_USER / EVEQA_PASSWORD: dexd-user / dexd-password are authoritative at shell startup.
#     They override any value set in the dexd KV store, ensuring the password is always
#     current (dexd-password reads the live OS keyring, not a cached env var).
#   EVEQA_EMAIL: resolved from /dexd/email if not already set.
#   Fallback: warn — nothing worked, user must act.

# EVEQA_USER: needed now for git config (user.name, user.email) in git-config.sh.
if _is_placeholder "$EVEQA_USER" && command -v dexd-user >/dev/null 2>&1; then
    _val=$(dexd-user 2>/dev/null || true)
    [ -n "$_val" ] && export EVEQA_USER="$_val" && echo "Credentials: EVEQA_USER resolved via dexd-user"
fi

# EVEQA_PASSWORD: not needed during setup — resolved at shell startup via .bashrc dexd block.

if _is_placeholder "$EVEQA_EMAIL" && [ -f /dexd/email ]; then
    _val=$(cat /dexd/email 2>/dev/null || true)
    [ -n "$_val" ] && export EVEQA_EMAIL="$_val" && echo "Credentials: EVEQA_EMAIL resolved via /dexd/email"
fi
unset _val

_is_placeholder "$EVEQA_USER"  && echo "WARNING: EVEQA_USER not resolved. Set in dexd Account Settings > Dev Container Environment Variables"
_is_placeholder "$EVEQA_EMAIL" && echo "WARNING: EVEQA_EMAIL not set. Set it once in dexd Account Settings > Dev Container Environment Variables (e.g. firstname.lastname@macquarie.com)"
