"""
Tests for the slugify() function in scripts/slugify.py.

Run with:
    pytest tests/test_slugify.py
"""

import sys
from pathlib import Path

# Allow import without package installation
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from slugify import slugify


class TestSlugify:
    """Tests covering the slug-generation rules defined in SKILL.md Q1.2."""

    def test_basic_lowercase(self):
        assert slugify("Hello") == "hello"

    def test_spaces_become_hyphens(self):
        assert slugify("My Cool Project") == "my-cool-project"

    def test_skill_md_example(self):
        """SKILL.md canonical example: 'My Cool Project' -> 'my-cool-project'."""
        assert slugify("My Cool Project") == "my-cool-project"

    def test_multiple_spaces_collapse(self):
        assert slugify("too  many   spaces") == "too-many-spaces"

    def test_special_characters_removed(self):
        assert slugify("Hello, World!") == "hello-world"

    def test_underscore_becomes_hyphen(self):
        assert slugify("snake_case_name") == "snake-case-name"

    def test_leading_trailing_hyphens_stripped(self):
        assert slugify("-leading-and-trailing-") == "leading-and-trailing"

    def test_numbers_preserved(self):
        assert slugify("Project 42") == "project-42"

    def test_already_valid_slug_unchanged(self):
        assert slugify("already-valid") == "already-valid"

    def test_all_uppercase(self):
        assert slugify("ALL CAPS") == "all-caps"

    def test_mixed_separators(self):
        assert slugify("Mixed/Slash And Underscore_Here") == "mixed-slash-and-underscore-here"

    def test_empty_string(self):
        assert slugify("") == ""

    def test_only_special_chars(self):
        assert slugify("!@#$%") == ""

    def test_unicode_letters_stripped(self):
        # Non-ASCII chars are not in [a-z0-9] so they become hyphens then get collapsed
        result = slugify("Café au lait")
        assert result == "caf-au-lait"

    def test_consecutive_special_chars_single_hyphen(self):
        assert slugify("a---b") == "a-b"

    def test_real_world_project_name(self):
        assert slugify("TC Uploader v2") == "tc-uploader-v2"
