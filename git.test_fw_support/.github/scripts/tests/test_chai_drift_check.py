import contextlib
import hashlib
import io
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


sys.dont_write_bytecode = True

SCRIPTS_DIR = Path(__file__).parents[1]
REPO_ROOT = SCRIPTS_DIR.parents[1]
SKILL_SCRIPTS = REPO_ROOT / ".claude" / "skills" / "chai-uplift-v0.1" / "scripts"
SPEC = importlib.util.spec_from_file_location("chai_drift_check", SKILL_SCRIPTS / "chai-drift-check.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
SESSION = MODULE.load_session_module(REPO_ROOT)

CK = Path(".github/common-knowledge")


def _write(root, relative, text=""):
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _tree_digest(root):
    digest = hashlib.sha256()
    for path in sorted(Path(root).rglob("*")):
        digest.update(path.relative_to(root).as_posix().encode())
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


class TempRepoCase(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.root = Path(self._temp.name) / "repo"
        self.root.mkdir()

    def write(self, relative, text=""):
        return _write(self.root, relative, text)


class LinkCheckTests(TempRepoCase):
    def setUp(self):
        super().setUp()
        self.write("CLAUDE.md", "# c\n")
        self.write(".github/copilot-instructions.md", "# i\n")

    def test_valid_link_and_anchor_pass(self):
        self.write(CK / "a.md", "[b](b.md#top) [i](../../CLAUDE.md)\n")
        self.write(CK / "b.md")
        self.assertEqual(MODULE.check_links(self.root), [])

    def test_broken_link_reported_with_line(self):
        self.write(CK / "a.md", "ok\n[gone](missing.md)\n")
        self.assertEqual(MODULE.check_links(self.root), [f"{CK.as_posix()}/a.md:2: broken link -> missing.md"])

    def test_broken_link_in_claude_and_copilot_files(self):
        self.write("CLAUDE.md", "[x](nope.md)\n")
        self.write(".github/copilot-instructions.md", "[y](nope2.md)\n")
        findings = MODULE.check_links(self.root)
        self.assertEqual(len(findings), 2)
        self.assertTrue(findings[0].startswith("CLAUDE.md:1:"))
        self.assertTrue(findings[1].startswith(".github/copilot-instructions.md:1:"))

    def test_urls_anchors_fences_and_inline_code_are_skipped(self):
        text = "[u](https://example.invalid/x) [m](mailto:a@b.invalid) [h](#here)\n```\n[f](fenced-missing.md)\n```\n`[c](inline-missing.md)`\n"
        self.write(CK / "a.md", text)
        self.assertEqual(MODULE.check_links(self.root), [])

    def test_missing_required_file_is_a_finding(self):
        (self.root / "CLAUDE.md").unlink()
        self.assertIn("CLAUDE.md: file is missing", MODULE.check_links(self.root))

    def test_link_with_title_and_percent_encoding(self):
        self.write(CK / "a.md", '[t](b%20c.md "title")\n')
        self.write(CK / "b c.md")
        self.assertEqual(MODULE.check_links(self.root), [])


class RemovedWordingTests(TempRepoCase):
    def setUp(self):
        super().setUp()
        self.phrases = self.write("data/phrases.txt", "# comment\nold phrase\nOther\n")
        self.allow = self.write("data/allow.txt", "# comment\n")

    def run_check(self):
        return MODULE.check_removed_wording(self.root, self.phrases, self.allow)

    def test_clean_tree(self):
        self.write("CLAUDE.md", "nothing here\n")
        self.assertEqual(self.run_check(), [])

    def test_hits_in_the_three_scopes(self):
        self.write("CLAUDE.md", "an old phrase\n")
        self.write(CK / "x.md", "ok\nOther\n")
        self.write(".claude/hooks/p.txt", "old phrase")
        self.assertEqual(
            self.run_check(),
            [
                "CLAUDE.md:1: removed wording: old phrase",
                f"{CK.as_posix()}/x.md:2: removed wording: Other",
                ".claude/hooks/p.txt:1: removed wording: old phrase",
            ],
        )

    def test_matching_is_case_sensitive(self):
        self.write("CLAUDE.md", "OLD PHRASE other\n")
        self.assertEqual(self.run_check(), [])

    def test_allowlist_entry_exempts_only_its_file_and_phrase(self):
        self.write("CLAUDE.md", "old phrase and Other\n")
        self.write(CK / "x.md", "old phrase\n")
        self.allow.write_text("CLAUDE.md | old phrase | history row\n", encoding="utf-8")
        self.assertEqual(
            self.run_check(),
            ["CLAUDE.md:1: removed wording: Other", f"{CK.as_posix()}/x.md:1: removed wording: old phrase"],
        )

    def test_stale_allowlist_entry_is_a_finding(self):
        self.write("CLAUDE.md", "clean\n")
        self.allow.write_text("CLAUDE.md | old phrase | was history\n", encoding="utf-8")
        self.assertEqual(self.run_check(), ["allowlist entry matches nothing: CLAUDE.md | old phrase"])

    def test_malformed_entries_are_findings_and_do_not_exempt(self):
        self.write("CLAUDE.md", "old phrase\n")
        self.allow.write_text(
            "CLAUDE.md | old phrase |\n"
            "CLAUDE.md | unknown phrase | reason\n"
            "missing.md | old phrase | reason\n"
            "only one field\n",
            encoding="utf-8",
        )
        findings = self.run_check()
        self.assertEqual(len(findings), 5)
        self.assertIn("allow.txt:1: entry needs", findings[0])
        self.assertIn("allow.txt:2: phrase is not listed", findings[1])
        self.assertIn("allow.txt:3: path does not exist: missing.md", findings[2])
        self.assertIn("allow.txt:4: entry needs", findings[3])
        self.assertEqual(findings[4], "CLAUDE.md:1: removed wording: old phrase")

    def test_local_settings_pycache_and_non_text_are_skipped(self):
        self.write(".claude/settings.local.json", "old phrase")
        self.write(".claude/skills/x/__pycache__/m.py", "old phrase")
        self.write(".claude/blob.bin", "old phrase")
        self.assertEqual(self.run_check(), [])

    def test_data_files_inside_the_scan_are_not_scanned(self):
        phrases = self.write(".claude/skills/s/scripts/removed.txt", "old phrase\n")
        allow = self.write(".claude/skills/s/scripts/allow.txt", "")
        self.assertEqual(MODULE.check_removed_wording(self.root, phrases, allow), [])

    def test_real_data_files_parse_without_findings(self):
        phrases = MODULE.load_phrases(MODULE.PHRASES_FILE)
        self.assertTrue(phrases)
        entries, findings = MODULE.load_allowlist(MODULE.ALLOWLIST_FILE, phrases, REPO_ROOT)
        self.assertEqual(findings, [])
        self.assertTrue(entries)


class SkillCheckTests(TempRepoCase):
    def skill(self, folder, version=None, description="[v1.2] One line."):
        lines = ["---", "name: s"]
        if description is not None:
            lines.append(f'description: "{description}"')
        if version is not None:
            lines.append(f"version: {version}")
        lines.append("---")
        self.write(f".claude/skills/{folder}/SKILL.md", "\n".join(lines) + "\n")

    def run_check(self):
        return MODULE.check_skills(self.root, SESSION)

    def test_consistent_skill_passes(self):
        self.skill("s-v1.2", "1.2")
        self.assertEqual(self.run_check(), [])

    def test_directory_version_differs(self):
        self.skill("s-v1.3", "1.2")
        self.assertEqual(
            self.run_check(),
            ["s-v1.3: version places disagree (skill-development R-02): dir=1.3, version=1.2, tag=1.2"],
        )

    def test_description_tag_differs(self):
        self.skill("s-v1.2", "1.2", "[v1.1] One line.")
        self.assertIn("tag=1.1", self.run_check()[0])

    def test_field_version_differs(self):
        self.skill("s-v1.2", "2.0")
        self.assertIn("version=2.0", self.run_check()[0])

    def test_missing_pieces_are_named(self):
        self.skill("plain", None, "No tag here.")
        self.assertEqual(
            self.run_check(),
            ["plain: version places disagree (skill-development R-02): dir=missing, version=missing, tag=missing"],
        )

    def test_missing_description_counts_as_missing_tag(self):
        self.skill("s-v1.2", "1.2", None)
        self.assertIn("tag=missing", self.run_check()[0])

    def test_real_repo_skills_parse(self):
        findings = MODULE.check_skills(REPO_ROOT, SESSION)
        self.assertFalse([item for item in findings if item.startswith("chai-uplift-v0.1:")])


class TestToolsCheckTests(TempRepoCase):
    def setUp(self):
        super().setUp()
        self.tools = Path(self.root.parent) / "tools"
        _write(self.tools, ".claude/a.md", "# A tool\n")
        _write(self.tools, "SKILLS.md", "# Skills list\n")
        self.registry_file = self.root / SESSION.REGISTRY_RELATIVE

    def seed_registry(self):
        scanned = SESSION.scan_items(self.tools)
        items = {path: dict(item, **{"class": "unclassified"}) for path, item in scanned.items()}
        _write(self.root, SESSION.REGISTRY_RELATIVE.as_posix(), json.dumps({"source": str(self.tools), "items": items}))
        return items

    def fake_session(self, **status):
        base = {"state": "level", "branch": "master", "head": "abc", "ahead": 0, "behind": 0, "fetch_error": "", "error": ""}
        base.update(status)
        return SimpleNamespace(
            sync_status=lambda root, fetch: base,
            UPSTREAM=SESSION.UPSTREAM,
            REGISTRY_RELATIVE=SESSION.REGISTRY_RELATIVE,
            RegistryError=SESSION.RegistryError,
            load_registry=SESSION.load_registry,
            scan_items=SESSION.scan_items,
            diff_registry=SESSION.diff_registry,
            effective_class=SESSION.effective_class,
            CLASSES=SESSION.CLASSES,
        )

    def test_level_and_matching_registry_have_no_findings(self):
        self.seed_registry()
        findings, info = MODULE.check_test_tools(self.root, self.tools, self.fake_session(), False)
        self.assertEqual(findings, [])
        self.assertIn("registry: 0 new, 0 changed, 0 removed; 0 use-freely, 0 ask-each-time, 0 never, 2 unclassified", info[-1])

    def test_each_non_level_state_is_a_finding(self):
        self.seed_registry()
        for state, ahead, behind in (("behind", 0, 3), ("ahead", 2, 0), ("diverged", 1, 1)):
            with self.subTest(state=state):
                findings, _ = MODULE.check_test_tools(
                    self.root, self.tools, self.fake_session(state=state, ahead=ahead, behind=behind), False
                )
                self.assertEqual(
                    findings,
                    [f"test_tools is {state} origin/master: branch master, HEAD abc, ahead {ahead}, behind {behind}"],
                )

    def test_unavailable_and_fetch_failure_are_findings(self):
        self.seed_registry()
        findings, _ = MODULE.check_test_tools(
            self.root, self.tools, self.fake_session(state="unavailable", error="no repo", fetch_error="timeout"), True
        )
        self.assertEqual(findings, ["test_tools git fetch failed: timeout", "test_tools sync check not available: no repo"])

    def test_new_changed_removed_registry_items(self):
        items = self.seed_registry()
        _write(self.tools, ".claude/a.md", "# A tool, edited\n")
        _write(self.tools, ".claude/b.md", "# B\n")
        (self.tools / "SKILLS.md").unlink()
        findings, info = MODULE.check_test_tools(self.root, self.tools, self.fake_session(), False)
        self.assertEqual(findings, ["registry new: .claude/b.md", "registry changed: .claude/a.md", "registry removed: SKILLS.md"])
        self.assertIn("1 new, 1 changed, 1 removed", info[-1])
        self.assertEqual(len(items), 2)

    def test_class_counts_are_information_only(self):
        items = self.seed_registry()
        items[".claude/a.md"]["class"] = "use-freely"
        _write(self.root, SESSION.REGISTRY_RELATIVE.as_posix(), json.dumps({"source": "x", "items": items}))
        findings, info = MODULE.check_test_tools(self.root, self.tools, self.fake_session(), False)
        self.assertEqual(findings, [])
        self.assertIn("1 use-freely, 0 ask-each-time, 0 never, 1 unclassified", info[-1])

    def test_missing_test_tools_or_registry_is_a_finding(self):
        findings, _ = MODULE.check_test_tools(self.root, self.tools, self.fake_session(), False)
        self.assertEqual(findings, ["registry new: .claude/a.md", "registry new: SKILLS.md"])
        _write(self.root, SESSION.REGISTRY_RELATIVE.as_posix(), "{not json")
        findings, _ = MODULE.check_test_tools(self.root, self.tools, self.fake_session(), False)
        self.assertEqual(len(findings), 1)
        self.assertTrue(findings[0].startswith("registry check not available: cannot read registry"))
        self.seed_registry()
        findings, _ = MODULE.check_test_tools(self.root, self.tools / "absent", self.fake_session(), False)
        self.assertEqual(findings, [f"registry check not available: {self.tools / 'absent'} not found"])

    def test_real_sync_status_function_is_the_one_called(self):
        self.seed_registry()
        with mock.patch.object(SESSION, "sync_status", return_value=self.fake_session().sync_status(None, False)) as patched:
            MODULE.check_test_tools(self.root, self.tools, SESSION, False)
        patched.assert_called_once_with(self.tools, False)


class IndexCoverageTests(TempRepoCase):
    def test_missing_start_file(self):
        self.assertEqual(MODULE.check_index_coverage(self.root), [f"{CK.as_posix()}/INDEX.md: file is missing"])

    def test_reachable_by_link_backtick_bare_name_and_folder(self):
        self.write(CK / "INDEX.md", "[a](a.md)\n`b.md`\nc.md\n`sub/`\n")
        for name in ("a.md", "b.md", "c.md"):
            self.write(CK / name)
        self.write(CK / "sub/README.md", "- `deep.md`\n")
        self.write(CK / "sub/deep.md")
        self.assertEqual(MODULE.check_index_coverage(self.root), [])

    def test_orphan_is_reported(self):
        self.write(CK / "INDEX.md", "`a.md`\n")
        self.write(CK / "a.md")
        self.write(CK / "orphan.md")
        self.assertEqual(MODULE.check_index_coverage(self.root), [f"{CK.as_posix()}/orphan.md: not reachable from INDEX.md"])

    def test_non_index_file_does_not_extend_reach(self):
        self.write(CK / "INDEX.md", "`a.md`\n")
        self.write(CK / "a.md", "see `b.md`\n")
        self.write(CK / "b.md")
        self.assertEqual(MODULE.check_index_coverage(self.root), [f"{CK.as_posix()}/b.md: not reachable from INDEX.md"])

    def test_sub_index_extends_reach_only_when_itself_reached(self):
        self.write(CK / "INDEX.md", "`a.md`\n")
        self.write(CK / "a.md")
        self.write(CK / "sub/INDEX-of-rules.md", "`r.md`\n")
        self.write(CK / "sub/r.md")
        findings = MODULE.check_index_coverage(self.root)
        self.assertEqual(
            findings,
            [f"{CK.as_posix()}/sub/INDEX-of-rules.md: not reachable from INDEX.md", f"{CK.as_posix()}/sub/r.md: not reachable from INDEX.md"],
        )

    def test_repo_relative_line_suffix_and_anchor_tokens(self):
        self.write(CK / "INDEX.md", "`.github/common-knowledge/a.md:12` `b.md#top`\n")
        self.write(CK / "a.md")
        self.write(CK / "b.md")
        self.assertEqual(MODULE.check_index_coverage(self.root), [])

    def test_reference_outside_common_knowledge_does_not_count(self):
        self.write(CK / "INDEX.md", "`../../CLAUDE.md`\n")
        self.write("CLAUDE.md")
        self.assertEqual(MODULE.check_index_coverage(self.root), [])


class ReportAndExitCodeTests(TempRepoCase):
    def setUp(self):
        super().setUp()
        self.write("CLAUDE.md", "clean\n")
        self.write(".github/copilot-instructions.md", "clean\n")
        self.write(CK / "INDEX.md", "clean\n")
        scripts = self.root / ".github" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy(SCRIPTS_DIR / "chai-session-start.py", scripts / "chai-session-start.py")
        self.phrases = self.write("data/phrases.txt", "old phrase\n")
        self.allow = self.write("data/allow.txt", "")
        self.clean_tools = mock.patch.object(MODULE, "check_test_tools", return_value=([], ["info line"]))

    def test_clean_report_and_exit_zero(self):
        with self.clean_tools:
            report, total = MODULE.build_report(self.root, "/unused", False, 5, self.phrases, self.allow)
        self.assertEqual(total, 0)
        self.assertIn("[a links] ok", report)
        self.assertIn("  info: info line", report)
        self.assertTrue(report.endswith("Result: CLEAN\n"))

    def test_findings_limit_and_summary(self):
        for number in range(4):
            self.write(CK / f"orphan{number}.md")
        with self.clean_tools:
            report, total = MODULE.build_report(self.root, "/unused", False, 2, self.phrases, self.allow)
        self.assertEqual(total, 4)
        self.assertIn("[e index coverage] 4 finding(s)", report)
        self.assertIn("... 2 more (use --limit 0 to show all)", report)
        self.assertTrue(report.endswith("Result: DRIFT, 4 finding(s)\n"))
        with self.clean_tools:
            full, _ = MODULE.build_report(self.root, "/unused", False, 0, self.phrases, self.allow)
        self.assertNotIn("more (use", full)

    def test_main_exit_codes(self):
        argv = ["--repo-root", str(self.root), "--test-tools", str(self.root.parent / "absent"), "--no-fetch"]
        with self.clean_tools, mock.patch.object(MODULE, "PHRASES_FILE", self.phrases), mock.patch.object(
            MODULE, "ALLOWLIST_FILE", self.allow
        ), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(MODULE.main(argv), 0)
            self.write(CK / "orphan.md")
            self.assertEqual(MODULE.main(argv), 1)
        self.assertIn("Result: DRIFT, 1 finding(s)", output.getvalue())

    def test_main_exit_two_when_script_cannot_run(self):
        shutil.rmtree(self.root / ".github" / "scripts")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = MODULE.main(["--repo-root", str(self.root), "--test-tools", str(self.root), "--no-fetch"])
        self.assertEqual(code, 2)
        self.assertIn("error: FileNotFoundError", errors.getvalue())

    def test_run_writes_nothing(self):
        before = _tree_digest(self.root)
        with self.clean_tools:
            MODULE.build_report(self.root, "/unused", False, 5, self.phrases, self.allow)
        self.assertEqual(_tree_digest(self.root), before)


if __name__ == "__main__":
    unittest.main()
