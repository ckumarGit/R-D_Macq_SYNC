"""
Tests for investigation.py - the deterministic scaffold + audit helper.

Every subcommand and every quality gate in `verify` is exercised. Tests use a
TemporaryDirectory and chdir into it so the helper writes to an isolated
`.logs/` and never touches the real one.

The helper is invoked as a subprocess (the supported entry point is the CLI),
so tests reflect actual user behaviour rather than internal implementation.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent / "investigation.py"


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    """Run the helper as a subprocess from the given working directory."""
    return subprocess.run(
        [sys.executable, str(HELPER), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


class HelperTestBase(unittest.TestCase):
    """Each test runs in its own temp dir to keep `.logs/` isolated."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp()
        self.cwd = Path(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def init(self, prompt: str = "smoke test", name: str | None = None) -> str:
        """Helper: scaffold an investigation and return its resolved name."""
        if name is None:
            r = run("init", prompt, cwd=self.cwd)
        else:
            r = run("init", "--name", name, prompt, cwd=self.cwd)
        self.assertEqual(r.returncode, 0, msg=r.stderr)
        return r.stdout.strip()

    def fill_context(self, name: str) -> None:
        """Helper: replace Context placeholders with real values."""
        rp = self.cwd / ".logs" / name / "memory" / "investigation_report.md"
        text = rp.read_text()
        text = text.replace("_fill in during Phase 1_", "filled")
        rp.write_text(text)

    def add_finding(self, name: str) -> None:
        run(
            "finding", name, "claim", "source", "challenge", "verdict",
            cwd=self.cwd,
        )

    def add_rootcause(self, name: str) -> None:
        run(
            "rootcause", name, "trigger", "mechanism", "not symptom", "fix",
            cwd=self.cwd,
        )

    def add_accept_verdict(self, name: str) -> None:
        run("qa-verdict", name, "ACCEPT", "evidence is concrete", "", cwd=self.cwd)


# ---------------------------------------------------------------------------
# suggest
# ---------------------------------------------------------------------------

class TestSuggest(HelperTestBase):
    def test_basic_kebab(self) -> None:
        r = run("suggest", "Find why TC CGMDE21989 is failing", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "find-why-tc-cgmde21989-is-failing")

    def test_empty_prompt_falls_back(self) -> None:
        r = run("suggest", "   ", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "investigation")

    def test_special_chars_collapsed(self) -> None:
        r = run("suggest", "Workflow!! @ failed (exit=1)", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "workflow-failed-exit-1")

    def test_long_prompt_truncated_to_60(self) -> None:
        long = "word " * 50
        r = run("suggest", long, cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertLessEqual(len(r.stdout.strip()), 60)


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------

class TestInit(HelperTestBase):
    def test_auto_derive_creates_layout(self) -> None:
        name = self.init("smoke test")
        self.assertEqual(name, "smoke-test")
        base = self.cwd / ".logs" / name
        self.assertTrue((base / "memory" / "investigation_report.md").is_file())
        self.assertTrue((base / "audit" / "log_001.md").is_file())

    def test_skeleton_report_has_three_sections(self) -> None:
        name = self.init("any prompt")
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("## 1. Context", text)
        self.assertIn("## 2. Evidence Chain", text)
        self.assertIn("## 3. Root Cause", text)

    def test_first_audit_entry_records_prompt(self) -> None:
        name = self.init("first prompt text")
        log = (self.cwd / ".logs" / name / "audit" / "log_001.md").read_text()
        self.assertIn("first prompt text", log)
        self.assertIn("Scaffold created", log)

    def test_explicit_name_used(self) -> None:
        name = self.init("ignored", name="custom-name")
        self.assertEqual(name, "custom-name")
        self.assertTrue((self.cwd / ".logs" / "custom-name").is_dir())

    def test_invalid_name_rejected(self) -> None:
        r = run("init", "--name", "BadName", "p", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("lowercase", r.stderr)

    def test_too_long_name_rejected(self) -> None:
        r = run("init", "--name", "x" * 70, "p", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("too long", r.stderr)

    def test_explicit_name_collision_errors(self) -> None:
        self.init("first", name="dup")
        r = run("init", "--name", "dup", "second", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("already exists", r.stderr)

    def test_auto_collision_suffixes(self) -> None:
        first = self.init("same prompt")
        second = self.init("same prompt")
        third = self.init("same prompt")
        self.assertEqual(first, "same-prompt")
        self.assertEqual(second, "same-prompt-2")
        self.assertEqual(third, "same-prompt-3")

    def test_init_missing_args(self) -> None:
        r = run("init", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)


# ---------------------------------------------------------------------------
# exists
# ---------------------------------------------------------------------------

class TestExists(HelperTestBase):
    def test_exists_zero_when_present(self) -> None:
        name = self.init("p")
        r = run("exists", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 0)

    def test_exists_two_when_absent(self) -> None:
        r = run("exists", "no-such-thing", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)


# ---------------------------------------------------------------------------
# append
# ---------------------------------------------------------------------------

class TestAppend(HelperTestBase):
    def test_append_writes_new_entry(self) -> None:
        name = self.init("first")
        log_path = self.cwd / ".logs" / name / "audit" / "log_001.md"
        before = log_path.read_text()
        r = run("append", name, "follow-up question", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        after = log_path.read_text()
        self.assertGreater(len(after), len(before))
        self.assertIn("follow-up question", after)

    def test_append_missing_investigation_errors(self) -> None:
        r = run("append", "ghost", "x", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("does not exist", r.stderr)


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------

class TestAudit(HelperTestBase):
    def test_audit_appends_line(self) -> None:
        name = self.init("p")
        r = run("audit", name, "ran SELECT 1", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        log = (self.cwd / ".logs" / name / "audit" / "log_001.md").read_text()
        self.assertIn("ran SELECT 1", log)

    def test_audit_missing_investigation_errors(self) -> None:
        r = run("audit", "ghost", "x", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_audit_log_rotates_at_1mb(self) -> None:
        name = self.init("rot")
        log_001 = self.cwd / ".logs" / name / "audit" / "log_001.md"
        # Inflate log_001.md past 1MB so the next call rotates to log_002.md
        log_001.write_text("x" * 1_000_001)
        r = run("audit", name, "after rotation", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        log_002 = self.cwd / ".logs" / name / "audit" / "log_002.md"
        self.assertTrue(log_002.is_file())
        self.assertIn("after rotation", log_002.read_text())


# ---------------------------------------------------------------------------
# finding
# ---------------------------------------------------------------------------

class TestFinding(HelperTestBase):
    def test_finding_appended_to_evidence_chain(self) -> None:
        name = self.init("p")
        r = run(
            "finding", name, "tc failed", "SELECT ... = FAIL",
            "is it real?", "real - logs confirm",
            cwd=self.cwd,
        )
        self.assertEqual(r.returncode, 0)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("tc failed", text)
        self.assertIn("SELECT ... = FAIL", text)
        self.assertIn("real - logs confirm", text)

    def test_skeleton_removed_after_first_finding(self) -> None:
        name = self.init("p")
        skel = "_Each finding appended via"
        text_before = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn(skel, text_before)
        run("finding", name, "c", "s", "q", "v", cwd=self.cwd)
        text_after = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertNotIn(skel, text_after)

    def test_finding_inserted_before_root_cause(self) -> None:
        name = self.init("p")
        run("finding", name, "c", "s", "q", "v", cwd=self.cwd)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        evidence_idx = text.find("## 2. Evidence Chain")
        rc_idx = text.find("## 3. Root Cause")
        finding_idx = text.find("### Finding")
        self.assertGreater(finding_idx, evidence_idx)
        self.assertLess(finding_idx, rc_idx)

    def test_empty_field_rejected(self) -> None:
        name = self.init("p")
        # args layout: ["finding", name, claim, source, qa_challenge, qa_verdict]
        for empty_field_index in (2, 3, 4, 5):
            args = ["finding", name, "c", "s", "q", "v"]
            args[empty_field_index] = ""
            r = run(*args, cwd=self.cwd)
            self.assertEqual(r.returncode, 2, msg=f"index={empty_field_index}, stderr={r.stderr}")
            self.assertIn("is empty", r.stderr)

    def test_multiple_findings_accumulate(self) -> None:
        name = self.init("p")
        run("finding", name, "first", "src1", "q1", "v1", cwd=self.cwd)
        run("finding", name, "second", "src2", "q2", "v2", cwd=self.cwd)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("first", text)
        self.assertIn("second", text)


# ---------------------------------------------------------------------------
# why
# ---------------------------------------------------------------------------

class TestWhy(HelperTestBase):
    def test_why_appended_to_evidence_chain(self) -> None:
        name = self.init("p")
        r = run("why", name, "Why did it fail?", "Because foo was null", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("Why did it fail?", text)
        self.assertIn("foo was null", text)

    def test_empty_question_rejected(self) -> None:
        name = self.init("p")
        r = run("why", name, "", "answer", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_empty_answer_rejected(self) -> None:
        name = self.init("p")
        r = run("why", name, "question", "  ", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)


# ---------------------------------------------------------------------------
# rootcause
# ---------------------------------------------------------------------------

class TestRootcause(HelperTestBase):
    def test_rootcause_replaces_section_3(self) -> None:
        name = self.init("p")
        r = run(
            "rootcause", name, "trigger-x", "mechanism-y",
            "not symptom because z", "remediation-w",
            cwd=self.cwd,
        )
        self.assertEqual(r.returncode, 0)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("**Primary trigger:** trigger-x", text)
        self.assertIn("**Causal mechanism:** mechanism-y", text)
        self.assertIn("**Why this is not a symptom:** not symptom because z", text)
        self.assertIn("**Actionable remediation:** remediation-w", text)
        self.assertNotIn("_Replaced via", text)

    def test_rootcause_preserves_sections_1_and_2(self) -> None:
        name = self.init("p")
        run("finding", name, "c", "s", "q", "v", cwd=self.cwd)
        run("rootcause", name, "t", "m", "n", "r", cwd=self.cwd)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("## 1. Context", text)
        self.assertIn("## 2. Evidence Chain", text)
        self.assertIn("**Claim:** c", text)


# ---------------------------------------------------------------------------
# verify (the skip-proof gate)
# ---------------------------------------------------------------------------

class TestVerify(HelperTestBase):
    def test_fresh_scaffold_fails_verify(self) -> None:
        name = self.init("p")
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Context placeholders not filled", r.stdout)
        self.assertIn("Evidence Chain has no findings", r.stdout)
        self.assertIn("Root Cause not recorded", r.stdout)

    def test_only_context_filled_still_fails(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Evidence Chain has no findings", r.stdout)
        self.assertIn("Root Cause not recorded", r.stdout)

    def test_finding_without_rootcause_fails(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_finding(name)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Root Cause not recorded", r.stdout)

    def test_rootcause_without_finding_fails(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_rootcause(name)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Evidence Chain has no findings", r.stdout)

    def test_full_lifecycle_passes_verify(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_finding(name)
        self.add_accept_verdict(name)
        self.add_rootcause(name)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 0, msg=r.stdout)
        self.assertEqual(r.stdout.strip(), "OK")

    def test_lifecycle_without_accept_verdict_fails(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_finding(name)
        self.add_rootcause(name)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no ACCEPT verdict from QA agent recorded", r.stdout)

    def test_missing_report_fails(self) -> None:
        name = self.init("p")
        (self.cwd / ".logs" / name / "memory" / "investigation_report.md").unlink()
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("missing or empty report", r.stdout)

    def test_empty_report_fails(self) -> None:
        name = self.init("p")
        (self.cwd / ".logs" / name / "memory" / "investigation_report.md").write_text("")
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("missing or empty report", r.stdout)

    def test_missing_section_header_fails(self) -> None:
        name = self.init("p")
        rp = self.cwd / ".logs" / name / "memory" / "investigation_report.md"
        rp.write_text("# only context\n## 1. Context\nfilled\n")
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("## 2. Evidence Chain", r.stdout)
        self.assertIn("## 3. Root Cause", r.stdout)

    def test_empty_audit_log_fails(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_finding(name)
        self.add_accept_verdict(name)
        self.add_rootcause(name)
        for log in (self.cwd / ".logs" / name / "audit").glob("log_*.md"):
            log.write_text("")
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("audit log files are empty", r.stdout)

    def test_no_audit_log_fails(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_finding(name)
        self.add_accept_verdict(name)
        self.add_rootcause(name)
        for log in (self.cwd / ".logs" / name / "audit").glob("log_*.md"):
            log.unlink()
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no audit log file", r.stdout)


# ---------------------------------------------------------------------------
# list
# ---------------------------------------------------------------------------

class TestList(HelperTestBase):
    def test_list_empty(self) -> None:
        r = run("list", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertIn("No investigations found", r.stdout)

    def test_list_shows_existing(self) -> None:
        self.init("first", name="alpha")
        self.init("second", name="beta")
        r = run("list", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertIn("alpha", r.stdout)
        self.assertIn("beta", r.stdout)


# ---------------------------------------------------------------------------
# load
# ---------------------------------------------------------------------------

class TestLoad(HelperTestBase):
    def test_load_prints_report(self) -> None:
        name = self.init("payload prompt", name="loader")
        r = run("load", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertIn("Investigation Report: loader", r.stdout)
        self.assertIn("payload prompt", r.stdout)

    def test_load_missing_errors(self) -> None:
        r = run("load", "ghost", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr)


# ---------------------------------------------------------------------------
# help & misc
# ---------------------------------------------------------------------------

class TestHelp(HelperTestBase):
    def test_help_lists_subcommands(self) -> None:
        r = run("help", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        for sub in ("init", "append", "audit", "finding", "why", "rootcause", "verify", "list", "load"):
            self.assertIn(sub, r.stdout)

    def test_no_args_prints_help(self) -> None:
        r = run(cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        self.assertIn("init", r.stdout)

    def test_unknown_subcommand_errors(self) -> None:
        r = run("nope", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)


# ---------------------------------------------------------------------------
# skip-proof regression: every old fabricated feature is now mechanically blocked
# ---------------------------------------------------------------------------

class TestSkipProofContract(HelperTestBase):
    """These tests guard the contract that replaces old fabricated features.

    Each test asserts the helper REFUSES to record placeholder/fake content
    that the previous (deleted) Python would have invented automatically.
    """

    def test_cannot_record_finding_with_blank_qa(self) -> None:
        """Old code emitted canned 'QA CHALLENGE' strings. New helper requires real ones."""
        name = self.init("p")
        r = run("finding", name, "claim", "src", "", "verdict", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_cannot_record_why_with_blank_answer(self) -> None:
        """Old code generated a hardcoded 5-Why with fake answers. New helper requires real ones."""
        name = self.init("p")
        r = run("why", name, "real question", "", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_verify_blocks_when_only_skeleton_present(self) -> None:
        """Old code would mark investigations 'complete' with placeholder content. verify must not."""
        name = self.init("p")
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_verify_blocks_after_only_audit_appends(self) -> None:
        """Audit lines alone must not satisfy the gates - report content is also required."""
        name = self.init("p")
        run("audit", name, "did some real work", cwd=self.cwd)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)


# ---------------------------------------------------------------------------
# QA sub-agent persistence + verdicts
# ---------------------------------------------------------------------------

class TestQaAgentId(HelperTestBase):
    def test_qa_get_unset_exits_2(self) -> None:
        name = self.init("p")
        r = run("qa-get", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_qa_set_then_get(self) -> None:
        name = self.init("p")
        r = run("qa-set", name, "abc123", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        r2 = run("qa-get", name, cwd=self.cwd)
        self.assertEqual(r2.returncode, 0)
        self.assertEqual(r2.stdout.strip(), "abc123")

    def test_qa_set_empty_id_rejected(self) -> None:
        name = self.init("p")
        r = run("qa-set", name, "   ", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_qa_set_missing_investigation_errors(self) -> None:
        r = run("qa-set", "ghost", "abc", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_qa_set_overwrites(self) -> None:
        name = self.init("p")
        run("qa-set", name, "first", cwd=self.cwd)
        run("qa-set", name, "second", cwd=self.cwd)
        r = run("qa-get", name, cwd=self.cwd)
        self.assertEqual(r.stdout.strip(), "second")

    def test_qa_id_isolated_per_investigation(self) -> None:
        a = self.init("first", name="alpha")
        b = self.init("second", name="beta")
        run("qa-set", a, "alpha-agent", cwd=self.cwd)
        run("qa-set", b, "beta-agent", cwd=self.cwd)
        self.assertEqual(run("qa-get", a, cwd=self.cwd).stdout.strip(), "alpha-agent")
        self.assertEqual(run("qa-get", b, cwd=self.cwd).stdout.strip(), "beta-agent")


class TestQaVerdict(HelperTestBase):
    def test_accept_verdict_recorded(self) -> None:
        name = self.init("p")
        r = run("qa-verdict", name, "ACCEPT", "evidence is concrete", "", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("**QA verdict (ACCEPT):** evidence is concrete", text)

    def test_reject_verdict_requires_demand(self) -> None:
        name = self.init("p")
        r = run("qa-verdict", name, "REJECT", "weak source", "", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("require a demand", r.stderr)

    def test_drill_verdict_requires_demand(self) -> None:
        name = self.init("p")
        r = run("qa-verdict", name, "DRILL", "deeper needed", "", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_reject_with_demand_recorded(self) -> None:
        name = self.init("p")
        r = run(
            "qa-verdict", name, "REJECT", "source is hearsay",
            "produce the SQL output", cwd=self.cwd,
        )
        self.assertEqual(r.returncode, 0)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        self.assertIn("**QA verdict (REJECT):** source is hearsay", text)
        self.assertIn("**QA demand:** produce the SQL output", text)

    def test_invalid_verdict_rejected(self) -> None:
        name = self.init("p")
        r = run("qa-verdict", name, "MAYBE", "reason", "demand", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("ACCEPT", r.stderr)

    def test_verdict_case_insensitive(self) -> None:
        name = self.init("p")
        r = run("qa-verdict", name, "accept", "ok", "", cwd=self.cwd)
        self.assertEqual(r.returncode, 0)

    def test_empty_reason_rejected(self) -> None:
        name = self.init("p")
        r = run("qa-verdict", name, "ACCEPT", "  ", "", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_verdict_missing_investigation_errors(self) -> None:
        r = run("qa-verdict", "ghost", "ACCEPT", "ok", "", cwd=self.cwd)
        self.assertEqual(r.returncode, 2)

    def test_verdict_appended_in_evidence_chain_section(self) -> None:
        name = self.init("p")
        run("qa-verdict", name, "ACCEPT", "looks good", "", cwd=self.cwd)
        text = (self.cwd / ".logs" / name / "memory" / "investigation_report.md").read_text()
        evidence_idx = text.find("## 2. Evidence Chain")
        rc_idx = text.find("## 3. Root Cause")
        verdict_idx = text.find("QA verdict (ACCEPT)")
        self.assertGreater(verdict_idx, evidence_idx)
        self.assertLess(verdict_idx, rc_idx)


class TestSkipProofContractV2(HelperTestBase):
    """Skip-proof guarantees added with the persistent-QA design."""

    def test_verify_blocks_without_accept_verdict(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_finding(name)
        self.add_rootcause(name)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no ACCEPT verdict", r.stdout)

    def test_reject_only_does_not_satisfy_verify(self) -> None:
        name = self.init("p")
        self.fill_context(name)
        self.add_finding(name)
        run("qa-verdict", name, "REJECT", "weak", "redo", cwd=self.cwd)
        self.add_rootcause(name)
        r = run("verify", name, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no ACCEPT verdict", r.stdout)


if __name__ == "__main__":
    unittest.main()
