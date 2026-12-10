import contextlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parents[1]
SCRIPT_PATH = SCRIPTS_DIR / "apply-approved-knowledge.py"
VALIDATOR_PATH = SCRIPTS_DIR / "validate-common-knowledge.py"
SPEC = importlib.util.spec_from_file_location("apply_approved_knowledge", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

TOPIC_PATH = ".github/common-knowledge/topic.md"
OTHER_PATH = ".github/common-knowledge/other.md"
TOPIC = "# Topic\n\n## evn\n\n- old fact\n\n## evt\n\n- evt fact\n"
TICKET_FILE = "_brain/learnings-from-ticket-n-tasks/CGMDATAP-6131_alv/CGMDATAP-6131_alv.md"


def _item(item_id, **overrides):
    item = {
        "id": item_id,
        "kind": "access_fact",
        "target": TOPIC_PATH,
        "op": "append_under_heading",
        "heading": "## evn",
        "text": f"- fact {item_id}",
        "why": "reason",
        "evidence": "source",
    }
    item.update(overrides)
    return item


class KnowledgeTestBase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.base = Path(self.tempdir.name)
        self.root = self.base / "workspace"
        (self.root / ".github/scripts").mkdir(parents=True)
        shutil.copy(VALIDATOR_PATH, self.root / ".github/scripts/validate-common-knowledge.py")
        self.write(TOPIC_PATH, TOPIC)
        self.write("memory/MEMORY.md", "# DF Agent Memory\n")
        self.write("CLAUDE.md", "# root\n")
        self.write(TICKET_FILE, "# CGMDATAP-6131\n\n## 10. Learnings\n\n- one\n")
        self.proposal = self.base / "proposal.json"

    def tearDown(self):
        self.tempdir.cleanup()

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def read(self, relative):
        return (self.root / relative).read_text(encoding="utf-8")

    def propose(self, *items):
        self.proposal.write_text(json.dumps({"items": list(items)}), encoding="utf-8")
        return self.proposal

    def final(self, *items, ticket=None):
        _, _, final = MODULE.build_changes(self.root, list(items), ticket)
        return final

    def assert_rejected(self, *items, ticket=None):
        with self.assertRaises(MODULE.KnowledgeError):
            MODULE.build_changes(self.root, list(items), ticket)


class OperationTests(KnowledgeTestBase):
    def test_append_under_heading_adds_at_end_of_section(self):
        final = self.final(_item(1))
        self.assertEqual(
            final[TOPIC_PATH],
            "# Topic\n\n## evn\n\n- old fact\n- fact 1\n\n## evt\n\n- evt fact\n",
        )

    def test_append_under_last_section_appends_at_end(self):
        final = self.final(_item(1, heading="## evt"))
        self.assertEqual(final[TOPIC_PATH], TOPIC + "- fact 1\n")

    def test_missing_heading_is_added_at_end(self):
        final = self.final(_item(1, heading="## evp"))
        self.assertEqual(final[TOPIC_PATH], TOPIC + "\n## evp\n\n- fact 1\n")

    def test_subheading_stays_inside_section(self):
        self.write(TOPIC_PATH, "# T\n\n## evn\n\n- a\n\n### detail\n\n- b\n\n## evt\n")
        final = self.final(_item(1))
        self.assertEqual(
            final[TOPIC_PATH],
            "# T\n\n## evn\n\n- a\n\n### detail\n\n- b\n- fact 1\n\n## evt\n",
        )

    def test_heading_inside_code_fence_is_ignored(self):
        self.write(TOPIC_PATH, "# T\n\n```\n## evn\n```\n")
        final = self.final(_item(1))
        self.assertEqual(final[TOPIC_PATH], "# T\n\n```\n## evn\n```\n\n## evn\n\n- fact 1\n")

    def test_duplicate_heading_is_rejected(self):
        self.write(TOPIC_PATH, "# T\n\n## evn\n\n- a\n\n## evn\n")
        self.assert_rejected(_item(1))

    def test_heading_with_trailing_spaces_matches(self):
        self.write(TOPIC_PATH, "# T\n\n## evn  \n\n- a\n")
        final = self.final(_item(1))
        self.assertEqual(final[TOPIC_PATH], "# T\n\n## evn  \n\n- a\n- fact 1\n")

    def test_target_without_final_newline(self):
        self.write(TOPIC_PATH, "# T\n\n## evn\n\n- a")
        final = self.final(_item(1))
        self.assertEqual(final[TOPIC_PATH], "# T\n\n## evn\n\n- a\n- fact 1\n")

    def test_empty_section_keeps_blank_line_before_next_heading(self):
        self.write(TOPIC_PATH, "# T\n\n## evn\n## evt\n")
        final = self.final(_item(1))
        self.assertEqual(final[TOPIC_PATH], "# T\n\n## evn\n\n- fact 1\n\n## evt\n")

    def test_items_apply_in_order_on_same_file(self):
        final = self.final(_item(1), _item(2))
        self.assertIn("- old fact\n- fact 1\n- fact 2\n\n## evt", final[TOPIC_PATH])

    def test_append_line(self):
        self.write(".github/common-knowledge/log.md", "| a |")
        final = self.final(_item(1, kind="gap_rule", op="append_line",
                                   target=".github/common-knowledge/log.md", text="| b |"))
        self.assertEqual(final[".github/common-knowledge/log.md"], "| a |\n| b |\n")

    def test_replace_text_once(self):
        final = self.final(_item(1, op="replace_text", old="- old fact", text="- new fact"))
        self.assertEqual(final[TOPIC_PATH], TOPIC.replace("- old fact", "- new fact"))

    def test_replace_text_without_match_is_rejected(self):
        self.assert_rejected(_item(1, op="replace_text", old="- missing", text="x"))

    def test_replace_text_with_two_matches_is_rejected(self):
        self.assert_rejected(_item(1, op="replace_text", old="fact", text="x"))

    def test_create_file(self):
        final = self.final(_item(1, op="create_file", target=".github/common-knowledge/new/README.md",
                                   text="# New"))
        self.assertEqual(final[".github/common-knowledge/new/README.md"], "# New\n")

    def test_create_file_on_existing_target_is_rejected(self):
        self.assert_rejected(_item(1, op="create_file", text="# x"))

    def test_edit_on_missing_target_is_rejected(self):
        self.assert_rejected(_item(1, target=".github/common-knowledge/missing.md"))

    def test_base_records_hash_or_absent(self):
        _, base, _ = MODULE.build_changes(
            self.root,
            [_item(1), _item(2, op="create_file", target=".github/common-knowledge/n.md")],
        )
        self.assertEqual(base[TOPIC_PATH], MODULE._sha(TOPIC))
        self.assertEqual(base[".github/common-knowledge/n.md"], "absent")


class GuardTests(KnowledgeTestBase):
    def test_rejects_absolute_target(self):
        self.assert_rejected(_item(1, target=str(self.root / TOPIC_PATH)))

    def test_rejects_escape(self):
        self.assert_rejected(_item(1, target="../outside.md"))

    def test_rejects_non_markdown(self):
        self.assert_rejected(_item(1, target=".github/common-knowledge/x.txt"))

    def test_rejects_targets_outside_allowlist(self):
        self.write("memory/other.md", "# o\n")
        self.assert_rejected(_item(1, target="memory/other.md", op="append_line"))
        self.assert_rejected(_item(1, target="CLAUDE.md", op="append_line"))

    def test_rejects_symlink_out_of_allowlist(self):
        (self.root / ".github/common-knowledge/link.md").symlink_to(self.root / "CLAUDE.md")
        self.assert_rejected(_item(1, target=".github/common-knowledge/link.md", op="append_line"))

    def test_rejects_retired_manifest(self):
        self.assert_rejected(_item(1, kind="index_link", target="memory/MEMORY.md", op="append_line"))

    def test_ticket_item_needs_matching_ticket(self):
        item = _item(1, kind="ticket_learning", target=TICKET_FILE, heading="## 10. Learnings")
        self.assert_rejected(item)
        self.assert_rejected(item, ticket="CGMDATAP-9999")
        self.assert_rejected(item, ticket="6131")
        final = self.final(item, ticket="CGMDATAP-6131")
        self.assertTrue(final[TICKET_FILE].endswith("- one\n- fact 1\n"))

    def test_ticket_path_needs_ticket_kind(self):
        self.assert_rejected(_item(1, target=TICKET_FILE, heading="## 10. Learnings"),
                             ticket="CGMDATAP-6131")

    def test_ticket_kind_needs_ticket_path(self):
        self.assert_rejected(_item(1, kind="ticket_learning"), ticket="CGMDATAP-6131")

    def test_rejects_secret_patterns(self):
        self.assert_rejected(_item(1, text="key AKIAABCDEFGHIJKLMNOP"))
        self.assert_rejected(_item(1, text="password=hunter2"))
        self.assert_rejected(_item(1, evidence="token=abc123"))
        self.assert_rejected(_item(1, text="-----BEGIN RSA PRIVATE KEY-----"))

    def test_ticket_path_must_be_that_tickets_folder(self):
        item = _item(1, kind="ticket_learning", op="append_line",
                     target="_brain/learnings-from-ticket-n-tasks/CGMDATAP-61310_other/notes.md")
        self.write(item["target"], "# other\n")
        self.assert_rejected(item, ticket="CGMDATAP-6131")

    def test_rejects_more_secret_forms(self):
        for text in ("aws_session_token=ABC123", "api_token=xyz", "Password: hunter2",
                     "PASSWORD = hunter2", "token: abc", "client_secret=s3cr3t"):
            with self.subTest(text=text):
                self.assert_rejected(_item(1, text=text))

    def test_rejects_control_characters(self):
        for field in ("text", "why", "evidence", "heading", "old"):
            with self.subTest(field=field):
                value = "## evn\x1b[2K" if field == "heading" else "x\x1b[2K"
                overrides = {"op": "replace_text", "old": "- old fact", field: value}
                self.assert_rejected(_item(1, **overrides))
        self.assert_rejected(_item(1, text="- a\r"))
        final = self.final(_item(1, text="- a\tb"))
        self.assertIn("- a\tb\n", final[TOPIC_PATH])

    def test_diff_marks_missing_final_newline(self):
        self.write(TOPIC_PATH, "# T\n\n## evn\n\n- a")
        changes, _, _ = MODULE.build_changes(self.root, [_item(1)])
        self.assertIn("-- a\n\\ No newline at end of file\n+- a\n+- fact 1\n", changes[0]["diff"])


class ProposalTests(KnowledgeTestBase):
    def assert_bad_proposal(self, *items):
        with self.assertRaises(MODULE.KnowledgeError):
            MODULE.load_proposal(self.propose(*items))

    def test_loads_valid_proposal(self):
        self.assertEqual([item["id"] for item in MODULE.load_proposal(self.propose(_item(1), _item(2)))],
                         [1, 2])

    def test_rejects_bad_items(self):
        self.assert_bad_proposal(_item(1, kind="opinion"))
        self.assert_bad_proposal(_item(1, op="delete"))
        self.assert_bad_proposal(_item(1, why=""))
        self.assert_bad_proposal(_item("1"))
        self.assert_bad_proposal(_item(True))
        self.assert_bad_proposal(_item(1), _item(1))
        self.assert_bad_proposal(_item(1, heading=None))
        self.assert_bad_proposal(_item(1, heading="evn"))
        self.assert_bad_proposal(_item(1, op="replace_text"))

    def test_rejects_empty_or_unreadable_proposal(self):
        self.assert_bad_proposal()
        self.proposal.write_text("{not json", encoding="utf-8")
        with self.assertRaises(MODULE.KnowledgeError):
            MODULE.load_proposal(self.proposal)
        with self.assertRaises(MODULE.KnowledgeError):
            MODULE.load_proposal(self.base / "missing.json")


class DryRunApplyTests(KnowledgeTestBase):
    def dry(self, *items, ticket=None):
        return MODULE.dry_run(self.propose(*items), self.root, ticket)

    def test_dry_run_writes_only_plan(self):
        output = self.dry(_item(1))
        self.assertIn("[1] access_fact -> .github/common-knowledge/topic.md (append_under_heading)", output)
        self.assertIn("+- fact 1", output)
        self.assertEqual(self.read(TOPIC_PATH), TOPIC)
        self.assertEqual(sorted(p.name for p in self.base.iterdir() if p.is_file()),
                         ["proposal.json", "proposal.plan.json"])

    def test_independent_subset_writes_exact_bytes(self):
        self.write(OTHER_PATH, "# Other\n")
        self.dry(_item(1), _item(2, kind="index_link", target=OTHER_PATH, op="append_line"))
        written = MODULE.apply_approved(self.proposal, [2], self.root)
        self.assertEqual(written, [OTHER_PATH])
        self.assertEqual(self.read(OTHER_PATH), "# Other\n- fact 2\n")
        self.assertEqual(self.read(TOPIC_PATH), TOPIC)

    def test_full_set_matches_dry_run(self):
        self.dry(_item(1), _item(2))
        MODULE.apply_approved(self.proposal, [1, 2], self.root)
        self.assertIn("- old fact\n- fact 1\n- fact 2\n\n## evt", self.read(TOPIC_PATH))

    def test_changed_target_is_stale(self):
        self.dry(_item(1))
        self.write(TOPIC_PATH, TOPIC + "- edited\n")
        with self.assertRaises(MODULE.StaleProposalError):
            MODULE.apply_approved(self.proposal, [1], self.root)

    def test_subset_sharing_a_section_is_stale(self):
        self.dry(_item(1), _item(2))
        with self.assertRaises(MODULE.StaleProposalError):
            MODULE.apply_approved(self.proposal, [2], self.root)
        self.assertEqual(self.read(TOPIC_PATH), TOPIC)

    def test_apply_rejects_missing_plan_unknown_id_and_ticket_mismatch(self):
        self.propose(_item(1))
        with self.assertRaises(MODULE.KnowledgeError):
            MODULE.apply_approved(self.proposal, [1], self.root)
        self.dry(_item(1))
        for ids, ticket in (([], None), ([9], None), ([1], "CGMDATAP-6131")):
            with self.assertRaises(MODULE.KnowledgeError):
                MODULE.apply_approved(self.proposal, ids, self.root, ticket)

    def test_create_file_makes_folders_with_mode_644(self):
        target = ".github/common-knowledge/df-environment/README.md"
        self.dry(_item(1, op="create_file", target=target, text="# DF environment"))
        MODULE.apply_approved(self.proposal, [1], self.root)
        self.assertEqual(self.read(target), "# DF environment\n")
        self.assertEqual((self.root / target).stat().st_mode & 0o777, 0o644)

    def test_non_ascii_round_trips(self):
        self.dry(_item(1, text="- box │ line"))
        MODULE.apply_approved(self.proposal, [1], self.root)
        self.assertIn("- old fact\n- box │ line\n", self.read(TOPIC_PATH))

    def test_broken_link_fails_after_write(self):
        self.dry(_item(1, text="- see [x](missing.md)"))
        with self.assertRaises(MODULE.KnowledgeError) as caught:
            MODULE.apply_approved(self.proposal, [1], self.root)
        self.assertIn("broken relative link", str(caught.exception))
        self.assertIn("[x](missing.md)", self.read(TOPIC_PATH))

    def test_ticket_item_is_written(self):
        self.dry(_item(1, kind="ticket_learning", target=TICKET_FILE, heading="## 10. Learnings"),
                 ticket="CGMDATAP-6131")
        MODULE.apply_approved(self.proposal, [1], self.root, "CGMDATAP-6131")
        self.assertTrue(self.read(TICKET_FILE).endswith("- one\n- fact 1\n"))


class CommandLineTests(KnowledgeTestBase):
    def run_main(self, *argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = MODULE.main(list(argv), self.root)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_exit_codes(self):
        proposal = str(self.propose(_item(1)))
        self.assertEqual(self.run_main("--dry-run", proposal)[0], 0)
        self.assertEqual(self.run_main("--dry-run", str(self.base / "missing.json"))[0], 1)
        self.assertEqual(self.run_main("--apply", proposal)[0], 1)
        self.assertEqual(self.run_main("--apply", proposal, "--ids", "1,x")[0], 1)
        self.assertEqual(self.run_main("--dry-run", proposal, "--apply", proposal)[0], 1)
        self.write(TOPIC_PATH, TOPIC + "- edited\n")
        code, _, stderr = self.run_main("--apply", proposal, "--ids", "1")
        self.assertEqual(code, 2)
        self.assertTrue(stderr.startswith("stale: "))

    def test_apply_prints_written_paths(self):
        proposal = str(self.propose(_item(1)))
        self.run_main("--dry-run", proposal)
        code, stdout, _ = self.run_main("--apply", proposal, "--ids", "1")
        self.assertEqual(code, 0)
        self.assertIn(f"written: {TOPIC_PATH}", stdout)


if __name__ == "__main__":
    unittest.main()
