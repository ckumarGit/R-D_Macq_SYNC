#!/usr/bin/env bash
# Install the brainstorm-to-start-project skill into a Claude Code environment.
#
# Usage:
#   ./INSTALL.sh                    # install for current user (~/.claude/skills/)
#   ./INSTALL.sh --project <path>   # install into a project's .claude/skills/
#
# Idempotent: re-running overwrites the existing copy.

set -euo pipefail

SKILL_NAME="brainstorm-to-start-project"
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${1:-}" == "--project" ]]; then
  PROJECT_PATH="${2:?--project requires a path}"
  TARGET_BASE="${PROJECT_PATH%/}/.claude/skills"
  SCOPE="project ($PROJECT_PATH)"
else
  TARGET_BASE="${HOME}/.claude/skills"
  SCOPE="user ($HOME)"
fi

TARGET_DIR="${TARGET_BASE}/${SKILL_NAME}"

mkdir -p "${TARGET_BASE}"

if [[ -d "${TARGET_DIR}" ]]; then
  echo "Replacing existing install at ${TARGET_DIR}"
  rm -rf "${TARGET_DIR}"
fi

mkdir -p "${TARGET_DIR}"

# Copy SKILL.md and README.md only — INSTALL.sh itself doesn't need to live in the installed copy.
cp "${SOURCE_DIR}/SKILL.md" "${TARGET_DIR}/"
[[ -f "${SOURCE_DIR}/README.md" ]] && cp "${SOURCE_DIR}/README.md" "${TARGET_DIR}/"

echo ""
echo "Installed: ${SKILL_NAME}"
echo "Scope:     ${SCOPE}"
echo "Location:  ${TARGET_DIR}"
echo ""
echo "Use it in any new Claude Code session:"
echo "    Skill: ${SKILL_NAME}"
echo "or:"
echo "    Use the ${SKILL_NAME} skill"
