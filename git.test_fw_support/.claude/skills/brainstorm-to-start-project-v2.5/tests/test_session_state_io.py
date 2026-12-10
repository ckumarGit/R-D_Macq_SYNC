"""
Tests for scripts/session_state_io.py.

Covers the four CLI subcommands (write-state, read-state, append-qa,
check-mtime) via subprocess, since the script is consumed by the skill as a
CLI tool. Each test isolates state in a tmp_path so runs are independent.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "session_state_io.py"


def _run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, cwd=cwd, check=False,
    )


class TestWriteState:
    def test_writes_yaml_with_all_field_types(self, tmp_path):
        state_file = tmp_path / "state.yaml"
        payload = {
            "project_slug": "demo",
            "phase": "brainstorming",
            "topic": 3,
            "questions_answered": 7,
            "current_question": None,
            "spec_review_passed": True,
            "last_activity": "2026-06-28T10:00:00+00:00",
            "tags": ["a", "b"],
            "design_walkthrough": {"section_previews": {"1": "section-1-architecture.md"}},
        }
        result = _run("write-state", str(state_file), json.dumps(payload))
        assert result.returncode == 0, result.stderr
        text = state_file.read_text()
        assert 'project_slug: "demo"' in text
        assert "topic: 3" in text
        assert "current_question: null" in text
        assert "spec_review_passed: true" in text
        assert "- a" in text and "- b" in text
        assert 'section_previews:' in text

    def test_atomic_write_via_tmp(self, tmp_path):
        state_file = tmp_path / "state.yaml"
        result = _run("write-state", str(state_file),
                      json.dumps({"project_slug": "demo"}))
        assert result.returncode == 0
        # No leftover .tmp file
        assert not (tmp_path / "state.yaml.tmp").exists()

    def test_invalid_json_payload_errors(self, tmp_path):
        result = _run("write-state", str(tmp_path / "s.yaml"), "{not json")
        assert result.returncode != 0
        assert "Invalid JSON" in result.stderr


class TestReadState:
    def test_read_returns_file_verbatim(self, tmp_path):
        state_file = tmp_path / "state.yaml"
        state_file.write_text('project_slug: "demo"\nphase: "brainstorming"\n')
        result = _run("read-state", str(state_file))
        assert result.returncode == 0
        assert result.stdout == 'project_slug: "demo"\nphase: "brainstorming"\n'

    def test_missing_file_errors(self, tmp_path):
        result = _run("read-state", str(tmp_path / "nope.yaml"))
        assert result.returncode != 0
        assert "not found" in result.stderr.lower()


class TestAppendQa:
    def test_appends_under_existing_heading_chronologically(self, tmp_path):
        transcript = tmp_path / "transcript.md"
        transcript.write_text("# Transcript\n")
        _run("append-qa", str(transcript), "Topic 1", "1", "T1", "Q?", "A!")
        _run("append-qa", str(transcript), "Topic 1", "2", "T2", "Q2?", "A2!")
        content = transcript.read_text()
        # Q1 must come before Q2 (chronological, not reverse order)
        assert content.index("**Q1**") < content.index("**Q2**")
        assert "## Topic 1" in content

    def test_creates_new_heading_when_missing(self, tmp_path):
        transcript = tmp_path / "transcript.md"
        transcript.write_text("# Transcript\n")
        _run("append-qa", str(transcript), "Topic 1", "1", "T1", "Q?", "A!")
        _run("append-qa", str(transcript), "Topic 2", "2", "T2", "Q?", "A!")
        content = transcript.read_text()
        assert "## Topic 1" in content
        assert "## Topic 2" in content
        assert content.index("## Topic 1") < content.index("## Topic 2")

    def test_appends_to_correct_topic_when_multiple_exist(self, tmp_path):
        transcript = tmp_path / "transcript.md"
        transcript.write_text("# Transcript\n")
        _run("append-qa", str(transcript), "Topic 1", "1", "T1", "Q1?", "A1")
        _run("append-qa", str(transcript), "Topic 2", "2", "T2", "Q2?", "A2")
        _run("append-qa", str(transcript), "Topic 1", "3", "T3", "Q3?", "A3")
        content = transcript.read_text()
        topic1_block, topic2_block = content.split("## Topic 2", 1)
        assert "**Q1**" in topic1_block and "**Q3**" in topic1_block
        assert "**Q2**" in topic2_block
        assert "**Q3**" not in topic2_block

    def test_missing_transcript_errors(self, tmp_path):
        result = _run("append-qa", str(tmp_path / "nope.md"),
                      "Topic 1", "1", "T1", "Q?", "A!")
        assert result.returncode != 0


class TestCheckMtime:
    def test_returns_edited_when_transcript_newer(self, tmp_path):
        state = tmp_path / "state.yaml"
        transcript = tmp_path / "transcript.md"
        _run("write-state", str(state),
             json.dumps({"last_activity": "2020-01-01T00:00:00+00:00"}))
        transcript.write_text("hello")
        result = _run("check-mtime", str(transcript), str(state))
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "EDITED"

    def test_returns_unchanged_when_transcript_older(self, tmp_path):
        state = tmp_path / "state.yaml"
        transcript = tmp_path / "transcript.md"
        transcript.write_text("hello")
        # backdate the transcript to 2020
        old = time.mktime((2020, 1, 1, 0, 0, 0, 0, 0, 0))
        os.utime(transcript, (old, old))
        # set last_activity to a far-future date so state > transcript
        _run("write-state", str(state),
             json.dumps({"last_activity": "2099-01-01T00:00:00+00:00"}))
        result = _run("check-mtime", str(transcript), str(state))
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "UNCHANGED"

    def test_handles_quoted_yaml_value(self, tmp_path):
        """Regression: _dict_to_yaml emits strings double-quoted; check-mtime
        must strip surrounding quotes before passing to `date -d`."""
        state = tmp_path / "state.yaml"
        transcript = tmp_path / "transcript.md"
        _run("write-state", str(state),
             json.dumps({"last_activity": "2026-06-28T10:00:00+00:00"}))
        # Sanity-check the on-disk format still has the quotes
        assert '"2026-06-28T10:00:00+00:00"' in state.read_text()
        transcript.write_text("hello")
        result = _run("check-mtime", str(transcript), str(state))
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() in {"EDITED", "UNCHANGED"}


class TestVerifyCycle:
    def _setup(self, tmp_path, qa_n=1, last_activity="2099-01-01T00:00:00+00:00"):
        state = tmp_path / "state.yaml"
        transcript = tmp_path / "transcript.md"
        context = tmp_path / "context.md"
        transcript.write_text("# Transcript\n")
        _run("append-qa", str(transcript), "Topic 1", str(qa_n),
             "T1", "Q?", "A!")
        context.write_text(f"# Context\n\n### Q{qa_n} context (T1)\nblah\n")
        _run("write-state", str(state), json.dumps({
            "total_questions_asked": qa_n,
            "last_activity": last_activity,
        }))
        return state, transcript, context

    def test_ok_when_all_artifacts_present(self, tmp_path):
        state, transcript, context = self._setup(tmp_path, qa_n=3)
        result = _run("verify-cycle", str(state), str(transcript), str(context), "3")
        assert result.returncode == 0, result.stdout
        assert result.stdout.strip() == "OK"

    def test_fails_when_transcript_missing_qa(self, tmp_path):
        state, transcript, context = self._setup(tmp_path, qa_n=1)
        result = _run("verify-cycle", str(state), str(transcript), str(context), "2")
        assert result.returncode == 1
        assert "transcript.md missing **Q2**" in result.stdout

    def test_fails_when_context_missing_qa_block(self, tmp_path):
        state, transcript, context = self._setup(tmp_path, qa_n=1)
        context.write_text("# Context\n")
        result = _run("verify-cycle", str(state), str(transcript), str(context), "1")
        assert result.returncode == 1
        assert "context.md missing '### Q1'" in result.stdout

    def test_fails_when_counter_not_bumped(self, tmp_path):
        state, transcript, context = self._setup(tmp_path, qa_n=1)
        _run("write-state", str(state), json.dumps({
            "total_questions_asked": 0,
            "last_activity": "2099-01-01T00:00:00+00:00",
        }))
        result = _run("verify-cycle", str(state), str(transcript), str(context), "1")
        assert result.returncode == 1
        assert "total_questions_asked=0" in result.stdout

    def test_fails_when_state_older_than_transcript(self, tmp_path):
        # YAML written first (older), then transcript appended after (newer)
        state, transcript, context = self._setup(
            tmp_path, qa_n=1, last_activity="2000-01-01T00:00:00+00:00",
        )
        # bump transcript mtime to now
        now = time.time()
        os.utime(transcript, (now, now))
        os.utime(context, (now, now))
        result = _run("verify-cycle", str(state), str(transcript), str(context), "1")
        assert result.returncode == 1
        assert "last_activity is older than transcript" in result.stdout

    def test_fails_on_missing_files(self, tmp_path):
        result = _run("verify-cycle", str(tmp_path / "nope.yaml"),
                      str(tmp_path / "t.md"), str(tmp_path / "c.md"), "1")
        assert result.returncode == 1
        assert "FAIL" in result.stdout


class TestVerifySectionApproval:
    def _setup(self, tmp_path, section_n=1, title="Architecture"):
        previews = tmp_path / "previews"
        previews.mkdir()
        kebab = title.lower().replace(" ", "-").replace("&", "and")
        preview = previews / f"section-{section_n}-{kebab}.md"
        preview.write_text(
            f"# Section {section_n}: {title}\n\n**Status:** approved\n\nbody\n"
        )
        state = tmp_path / "state.yaml"
        _run("write-state", str(state), json.dumps({
            "design_walkthrough": {
                "approved_sections": [section_n],
                "section_previews": {str(section_n): str(preview)},
            },
            "last_activity": "2099-01-01T00:00:00+00:00",
        }))
        return state, previews, preview

    def test_ok_when_preview_and_state_match(self, tmp_path):
        state, previews, _ = self._setup(tmp_path, section_n=1)
        result = _run("verify-section-approval", str(state), str(previews), "1")
        assert result.returncode == 0, result.stdout
        assert result.stdout.strip() == "OK"

    def test_fails_when_section_not_in_approved_list(self, tmp_path):
        state, previews, _ = self._setup(tmp_path, section_n=1)
        result = _run("verify-section-approval", str(state), str(previews), "2")
        assert result.returncode == 1
        assert "approved_sections does not include section 2" in result.stdout

    def test_fails_when_preview_file_missing(self, tmp_path):
        state, previews, preview = self._setup(tmp_path, section_n=1)
        preview.unlink()
        result = _run("verify-section-approval", str(state), str(previews), "1")
        assert result.returncode == 1
        assert "does not exist on disk" in result.stdout

    def test_fails_when_preview_file_empty(self, tmp_path):
        state, previews, preview = self._setup(tmp_path, section_n=1)
        preview.write_text("")
        result = _run("verify-section-approval", str(state), str(previews), "1")
        assert result.returncode == 1
        assert "preview file is empty" in result.stdout

    def test_fails_when_preview_missing_section_heading(self, tmp_path):
        state, previews, preview = self._setup(tmp_path, section_n=1)
        preview.write_text("some body text without a heading\n")
        result = _run("verify-section-approval", str(state), str(previews), "1")
        assert result.returncode == 1
        assert "missing '# Section 1'" in result.stdout

    def test_fails_when_orphan_draft_exists(self, tmp_path):
        """After approval (rename), no .draft.md may remain for that section."""
        state, previews, preview = self._setup(tmp_path, section_n=1)
        orphan = previews / "section-1-architecture.draft.md"
        orphan.write_text("# Section 1: Architecture\n\nstale draft\n")
        result = _run("verify-section-approval", str(state), str(previews), "1")
        assert result.returncode == 1
        assert "orphan draft" in result.stdout

    def test_ok_when_no_drafts_for_other_sections_exist(self, tmp_path):
        """A draft for a different section must not trip verification."""
        state, previews, _ = self._setup(tmp_path, section_n=1)
        other = previews / "section-3-data-flow.draft.md"
        other.write_text("# Section 3: Data Flow\n\nmid-review\n")
        result = _run("verify-section-approval", str(state), str(previews), "1")
        assert result.returncode == 0, result.stdout
        assert result.stdout.strip() == "OK"

    def test_fails_when_state_has_no_preview_entry(self, tmp_path):
        state = tmp_path / "state.yaml"
        previews = tmp_path / "previews"
        previews.mkdir()
        _run("write-state", str(state), json.dumps({
            "design_walkthrough": {
                "approved_sections": [1],
                "section_previews": {},
            },
            "last_activity": "2099-01-01T00:00:00+00:00",
        }))
        result = _run("verify-section-approval", str(state), str(previews), "1")
        assert result.returncode == 1
        assert "section_previews has no entry" in result.stdout


class TestCliErrors:
    def test_unknown_command_exits_nonzero(self, tmp_path):
        result = _run("nope")
        assert result.returncode != 0

    def test_missing_args_exits_nonzero(self, tmp_path):
        result = _run("write-state")
        assert result.returncode != 0
