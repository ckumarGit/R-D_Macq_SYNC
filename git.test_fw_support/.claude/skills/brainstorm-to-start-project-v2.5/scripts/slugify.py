#!/usr/bin/env python3
"""
slugify.py — Convert a project name string to a URL-safe slug.

Usage:
    python3 slugify.py "My Cool Project"
    # Output: my-cool-project

Rules (matching SKILL.md Q1.2 spec):
- Lowercase
- Replace spaces and any run of non-alphanumeric characters with a single hyphen
- Strip leading/trailing hyphens
"""

import re
import sys


def slugify(text: str) -> str:
    """Convert text to a URL-safe slug."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = text.strip("-")
    return text


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <project-name>", file=sys.stderr)
        sys.exit(1)
    print(slugify(sys.argv[1]))
