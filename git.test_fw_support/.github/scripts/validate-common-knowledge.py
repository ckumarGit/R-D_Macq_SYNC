#!/usr/bin/env python3
"""Validate shared Markdown guidance after an agent file edit."""

import json
import re
import sys
from pathlib import Path


RELEVANT_TOOLS = {
    "Edit",
    "Write",
    "create_file",
    "replace_string_in_file",
}


def _changed_paths(payload):
    tool_name = payload.get("tool_name", "")
    if tool_name not in RELEVANT_TOOLS:
        return []

    tool_input = payload.get("tool_input") or {}
    paths = [tool_input.get("file_path"), tool_input.get("filePath")]
    response = payload.get("tool_response") or {}
    if isinstance(response, dict):
        paths.extend([response.get("filePath"), response.get("file_path")])
    return [Path(path) for path in paths if path]


def _validate(root):
    errors = []
    for path in root.rglob("*.md"):
        text = path.read_text()
        relative = path.relative_to(root)
        if text.count("```") % 2:
            errors.append(f"unbalanced Markdown fences: {relative}")
        for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", text):
            if target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            local_target = target.split("#", 1)[0]
            if local_target and not (path.parent / local_target).exists():
                errors.append(f"broken relative link: {relative} -> {target}")
    return errors


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        return 0

    changed_paths = _changed_paths(payload)
    if not any("/.github/common-knowledge/" in str(path) for path in changed_paths):
        return 0

    root = Path(__file__).resolve().parents[1] / "common-knowledge"
    errors = _validate(root)
    if not errors:
        return 0

    message = "common-knowledge validation failed: " + "; ".join(errors[:5])
    print(json.dumps({"systemMessage": message}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
