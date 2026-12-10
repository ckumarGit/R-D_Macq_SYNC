import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPTS_DIR = Path(__file__).parents[1]
REPO_ROOT = SCRIPTS_DIR.parents[1]
SCRIPT_PATH = SCRIPTS_DIR / "chai-session-start.py"
SPEC = importlib.util.spec_from_file_location("chai_session_start", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

REAL_AGENT_FILE = REPO_ROOT / ".github" / "agents" / "chai.agent.md"
REAL_REGISTRY = REPO_ROOT / ".github" / "common-knowledge" / "test-tools-registry" / "registry.json"
SECOND_AGENT = "---\nname: rls\ndescription: RLS helper.\ntools: ['x']\n---\n\nBody: do Copilot things.\n"


def _git_env(home):
    return dict(
        os.environ,
        HOME=str(home),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.invalid",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.invalid",
        GIT_TERMINAL_PROMPT="0",
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _run_main(*argv):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            code = MODULE.main(list(argv))
        except SystemExit as exit_error:
            code = exit_error.code
    return code, stdout.getvalue(), stderr.getvalue()


class TempBase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.base = Path(self.tempdir.name)

    def tearDown(self):
        self.tempdir.cleanup()


class AgentTests(TempBase):
    def make_repo(self, agent_files):
        repo = self.base / "repo-copy"
        (repo / ".github" / "agents").mkdir(parents=True)
        for name, content in agent_files.items():
            _write(repo / ".github" / "agents" / name, content)
        return repo

    def test_zero_agent_files(self):
        lines = MODULE.agents_section(MODULE.read_agents(self.make_repo({})))
        self.assertEqual(len(lines), 1)
        self.assertIn("no .github/agents/*.agent.md file found", lines[0])
        self.assertIn("ask which agent", lines[0])

    def test_one_agent_file_is_the_real_chai_copy(self):
        repo = self.make_repo({"chai.agent.md": REAL_AGENT_FILE.read_text(encoding="utf-8")})
        lines = MODULE.agents_section(MODULE.read_agents(repo))
        self.assertEqual(lines, ["Agent: chai (only agent file; load it silently and say this line)"])

    def test_two_agent_files_give_numbered_list(self):
        repo = self.make_repo(
            {"chai.agent.md": REAL_AGENT_FILE.read_text(encoding="utf-8"), "rls.agent.md": SECOND_AGENT}
        )
        lines = MODULE.agents_section(MODULE.read_agents(repo))
        self.assertIn("2 agent files found", lines[0])
        self.assertTrue(lines[1].startswith("  1. chai - "))
        self.assertEqual(lines[2], "  2. rls - RLS helper.")

    def test_only_name_and_description_are_read(self):
        repo = self.make_repo({"rls.agent.md": SECOND_AGENT})
        agents = MODULE.read_agents(repo)
        self.assertEqual(agents, [("rls", "RLS helper.", "rls.agent.md")])
        report = MODULE.agents_section(agents) + MODULE.agents_section(agents + agents)
        self.assertFalse(any("Body" in line or "tools" in line for line in report))

    def test_missing_name_falls_back_to_file_name(self):
        repo = self.make_repo({"snapshot.agent.md": "no frontmatter\n"})
        self.assertEqual(MODULE.read_agents(repo), [("snapshot", "", "snapshot.agent.md")])


class SkillsTests(TempBase):
    def test_skills_from_disk(self):
        _write(self.base / ".claude/skills/b-v1/SKILL.md", "---\nname: b\ndescription: \"[v1] Bee.\"\n---\n")
        _write(self.base / ".claude/skills/a/SKILL.md", "---\nname: a\ndescription: Ay.\n---\n")
        _write(self.base / ".claude/skills/no-skill-file/README.md", "x\n")
        lines = MODULE.skills_section(MODULE.read_skills(self.base))
        self.assertEqual(lines[1:], ["  - a (a): Ay.", "  - b (b-v1): [v1] Bee."])

    def test_real_repo_skills_match_disk(self):
        folders = sorted(path.parent.name for path in (REPO_ROOT / ".claude/skills").glob("*/SKILL.md"))
        self.assertEqual([folder for _, folder, _ in MODULE.read_skills(REPO_ROOT)], folders)

    def test_no_skills(self):
        self.assertEqual(MODULE.skills_section([]), ["Skills: none found in .claude/skills/*/SKILL.md."])


class SyncTests(TempBase):
    """Sync states in throwaway repos built with git plumbing (no porcelain commit or push)."""

    def setUp(self):
        super().setUp()
        self.env = _git_env(self.base)
        self.origin = self.base / "origin.git"
        self.local = self.base / "test_tools"
        self.git(self.base, "init", "--quiet", "--bare", "-b", "master", str(self.origin))
        self.first = self.new_commit(self.origin, None, "one")
        self.git(self.origin, "update-ref", "refs/heads/master", self.first)
        self.git(self.base, "init", "--quiet", "-b", "master", str(self.local))
        self.git(self.local, "remote", "add", "origin", str(self.origin))
        self.git(self.local, "fetch", "--quiet", "origin", "master")
        self.git(self.local, "update-ref", "refs/heads/master", self.first)

    def git(self, repo, *arguments, stdin=b""):
        process = subprocess.Popen(
            ["git", "-C", str(repo)] + list(arguments),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.env,
        )
        stdout, stderr = process.communicate(stdin)
        if process.returncode != 0:
            raise AssertionError(f"git {arguments} failed: {stderr.decode()}")
        return stdout.decode().strip()

    def new_commit(self, repo, parent, message):
        tree = self.git(repo, "mktree")
        arguments = ["commit-tree", tree, "-m", message]
        if parent:
            arguments += ["-p", parent]
        return self.git(repo, *arguments)

    def advance(self, repo, ref, message):
        parent = self.git(repo, "rev-parse", ref)
        commit = self.new_commit(repo, parent, message)
        self.git(repo, "update-ref", ref, commit)
        return commit

    def status(self, fetch=True):
        with mock.patch.dict(os.environ, self.env):
            return MODULE.sync_status(self.local, fetch=fetch)

    def test_level_is_silent(self):
        status = self.status()
        self.assertEqual(status["state"], "level")
        self.assertEqual(MODULE.sync_section(status, self.local), [])

    def test_behind_after_fetch_and_never_pulls(self):
        self.advance(self.origin, "refs/heads/master", "two")
        head_before = self.git(self.local, "rev-parse", "HEAD")
        status = self.status()
        self.assertEqual((status["state"], status["ahead"], status["behind"]), ("behind", 0, 1))
        self.assertEqual(self.git(self.local, "rev-parse", "HEAD"), head_before)
        message = MODULE.sync_section(status, self.local)
        self.assertEqual(len(message), 1)
        self.assertIn("is behind origin/master: branch master", message[0])
        self.assertIn(f"HEAD {head_before[:4]}", message[0])
        self.assertIn("ahead 0, behind 1", message[0])
        self.assertIn("Update it yourself", message[0])

    def test_ahead(self):
        self.advance(self.local, "refs/heads/master", "local")
        status = self.status()
        self.assertEqual((status["state"], status["ahead"], status["behind"]), ("ahead", 1, 0))

    def test_diverged(self):
        self.advance(self.origin, "refs/heads/master", "remote")
        self.advance(self.local, "refs/heads/master", "local")
        status = self.status()
        self.assertEqual((status["state"], status["ahead"], status["behind"]), ("diverged", 1, 1))
        self.assertIn("is diverged from origin/master", MODULE.sync_section(status, self.local)[0])

    def test_no_fetch_compares_with_existing_local_ref(self):
        self.advance(self.origin, "refs/heads/master", "two")
        tracking_before = self.git(self.local, "rev-parse", "refs/remotes/origin/master")
        status = self.status(fetch=False)
        self.assertEqual(status["state"], "level")
        self.assertEqual(status["fetch_error"], "")
        self.assertEqual(self.git(self.local, "rev-parse", "refs/remotes/origin/master"), tracking_before)

    def test_fetch_failure_is_reported_and_check_continues(self):
        self.advance(self.local, "refs/heads/master", "local")
        self.git(self.local, "remote", "set-url", "origin", str(self.base / "missing.git"))
        status = self.status()
        self.assertTrue(status["fetch_error"])
        self.assertEqual(status["state"], "ahead")
        lines = MODULE.sync_section(status, self.local)
        self.assertTrue(lines[0].startswith("test_tools: git fetch failed ("))
        self.assertIn("compared with the last fetched origin/master", lines[0])
        self.assertIn("is ahead of origin/master", lines[1])

    def test_fetch_failure_when_level_still_reports(self):
        self.git(self.local, "remote", "set-url", "origin", str(self.base / "missing.git"))
        lines = MODULE.sync_section(self.status(), self.local)
        self.assertEqual(len(lines), 1)
        self.assertIn("git fetch failed", lines[0])

    def test_missing_upstream_is_unavailable(self):
        self.git(self.local, "update-ref", "-d", "refs/remotes/origin/master")
        status = self.status(fetch=False)
        self.assertEqual(status["state"], "unavailable")
        self.assertTrue(MODULE.sync_section(status, self.local)[0].startswith("test_tools sync check not available: "))

    def test_not_a_git_checkout(self):
        status = MODULE.sync_status(self.base / "plain", fetch=True)
        self.assertEqual(status["state"], "unavailable")
        self.assertIn("is not a git checkout", status["error"])

    def test_fetch_timeout_is_reported(self):
        with mock.patch.object(MODULE, "FETCH_TIMEOUT_SECONDS", 0.000001):
            status = self.status()
        self.assertIn("timed out", status["fetch_error"])
        self.assertEqual(status["state"], "level")

    def test_output_never_names_projects_copy(self):
        self.advance(self.origin, "refs/heads/master", "two")
        text = "\n".join(MODULE.sync_section(self.status(), self.local))
        self.assertNotIn("/projects/", text)


class RegistryFixture(TempBase):
    def setUp(self):
        super().setUp()
        self.tools = self.base / "tools"
        files = {
            "CLAUDE.md": "# Root rules\n",
            "df/cls/CLAUDE.md": "# CLS\n",
            ".git/CLAUDE.md": "# never scanned\n",
            "node_modules/x/CLAUDE.md": "# pruned\n",
            ".claude/CLAUDE.md": "# Team standard\n",
            ".claude/settings.json": json.dumps({"enabledPlugins": {"commit-commands@x": True}}),
            ".claude/foundation.config.json": json.dumps({"_comment": "Config file."}),
            ".claude/agents/planner.md": "---\nname: planner\ndescription: Plans.\n---\n",
            ".claude/hooks/pre-commit-skill-check.sh": "#!/bin/sh\n# checks skills\n",
            ".claude/ops/summarize.py": '#!/usr/bin/env python3\n"""\nsummarize.py -- orient step.\n"""\n',
            ".claude/ops/__pycache__/summarize.cpython-312.pyc": "bytecode",
            ".claude/feedback/inbox/.gitkeep": "",
            ".claude/telemetry/usage/.gitkeep": "",
            ".claude/skills/eve-a/SKILL.md": "---\nname: eve-a\ndescription: Use when A.\n---\n",
            ".claude/skills/eve-a/CLAUDE.md": "# inside a skill folder\n",
            ".claude/skills/eve-ship/SKILL.md": "---\nname: eve-ship\ndescription: Ships.\n---\nRun /ship to finish.\n",
            ".claude/skills/eve-pr/SKILL.md": "---\nname: eve-pr\ndescription: PRs.\n---\ngh pr create --base master\n",
            "SKILLS.md": "# Skills list\n",
            "README_CLAUDE.md": "# Principles\n",
            "skills/README.md": "# Skills dir\n",
            "skills/x.md": "x\n",
            "docs/claude-a.md": "# Doc A\n",
            "docs/claude-b.md": "Allow: git push origin feature/*\n",
            "docs/other.md": "# not included\n",
            "notes/README.md": "# not included\n",
        }
        for relative, content in files.items():
            _write(self.tools / relative, content)
        self.registry_path = self.base / "registry.json"

    def scan(self):
        return MODULE.scan_items(self.tools)


class RegistryScanTests(RegistryFixture):
    def test_include_rules(self):
        self.assertEqual(
            sorted(self.scan()),
            [
                ".claude/CLAUDE.md",
                ".claude/agents/planner.md",
                ".claude/feedback/",
                ".claude/foundation.config.json",
                ".claude/hooks/pre-commit-skill-check.sh",
                ".claude/ops/summarize.py",
                ".claude/settings.json",
                ".claude/skills/eve-a/",
                ".claude/skills/eve-pr/",
                ".claude/skills/eve-ship/",
                ".claude/telemetry/",
                "CLAUDE.md",
                "README_CLAUDE.md",
                "SKILLS.md",
                "df/cls/CLAUDE.md",
                "docs/claude-a.md",
                "docs/claude-b.md",
                "skills/",
            ],
        )

    def test_names_types_and_purposes(self):
        items = self.scan()
        self.assertEqual(items[".claude/skills/eve-a/"]["name"], "eve-a")
        self.assertEqual(items[".claude/skills/eve-a/"]["type"], "folder")
        self.assertEqual(items[".claude/skills/eve-a/"]["purpose"], "Use when A.")
        self.assertEqual(items[".claude/agents/planner.md"]["purpose"], "Plans.")
        self.assertEqual(items["CLAUDE.md"]["purpose"], "Root rules")
        self.assertEqual(items[".claude/foundation.config.json"]["purpose"], "Config file.")
        self.assertEqual(items[".claude/hooks/pre-commit-skill-check.sh"]["purpose"], "checks skills")
        self.assertEqual(items[".claude/ops/summarize.py"]["purpose"], "summarize.py -- orient step.")
        self.assertEqual(items["skills/"]["purpose"], "Skills dir")
        self.assertEqual(items[".claude/telemetry/"]["purpose"], "(folder; no README.md or SKILL.md)")
        self.assertEqual(len(items["CLAUDE.md"]["sha256"]), 64)

    def test_commit_related_items(self):
        items = self.scan()
        related = sorted(path for path, item in items.items() if item["commit_related"])
        self.assertEqual(
            related,
            [
                ".claude/hooks/pre-commit-skill-check.sh",
                ".claude/settings.json",
                ".claude/skills/eve-pr/",
                ".claude/skills/eve-ship/",
                "docs/claude-b.md",
            ],
        )

    def test_ship_marker_needs_command_form(self):
        self.assertTrue(MODULE._is_commit_related("a.md", "run /ship now"))
        self.assertTrue(MODULE._is_commit_related("a.md", "`/ship`"))
        self.assertFalse(MODULE._is_commit_related("a.md", "see /shipping and docs/ship"))
        self.assertFalse(MODULE._is_commit_related("a.md", "never commit or push by hand"))

    def test_folder_hash_skips_pyc_and_tracks_content(self):
        folder = self.tools / ".claude/skills/eve-a"
        first = MODULE._hash_folder(folder)
        _write(folder / "__pycache__/m.cpython-312.pyc", "x")
        _write(folder / "m.pyc", "x")
        self.assertEqual(MODULE._hash_folder(folder), first)
        _write(folder / "extra.md", "new\n")
        self.assertNotEqual(MODULE._hash_folder(folder), first)

    def test_diff_new_changed_removed_and_rerun_identical(self):
        MODULE.update_registry(self.registry_path, self.tools)
        self.assertEqual(MODULE.diff_registry(MODULE.load_registry(self.registry_path), self.scan()), ([], [], []))
        _write(self.tools / "docs/claude-c.md", "# New\n")
        _write(self.tools / "CLAUDE.md", "# Root rules, updated\n")
        (self.tools / "SKILLS.md").unlink()
        registry = MODULE.load_registry(self.registry_path)
        diff = MODULE.diff_registry(registry, self.scan())
        self.assertEqual(diff, (["docs/claude-c.md"], ["CLAUDE.md"], ["SKILLS.md"]))
        first = MODULE.registry_section(registry, self.scan(), "registry.json")
        second = MODULE.registry_section(registry, self.scan(), "registry.json")
        self.assertEqual(first, second)
        self.assertIn("  new: docs/claude-c.md", first)
        self.assertIn("  changed: CLAUDE.md", first)
        self.assertIn("  removed: SKILLS.md", first)

    def test_update_keeps_classes_and_drops_removed(self):
        MODULE.update_registry(self.registry_path, self.tools)
        MODULE.classify(self.registry_path, "CLAUDE.md", "use-freely", self.tools)
        _write(self.tools / "CLAUDE.md", "# changed\n")
        (self.tools / "SKILLS.md").unlink()
        lines = MODULE.update_registry(self.registry_path, self.tools)
        self.assertIn("  changed: CLAUDE.md", lines)
        self.assertIn("  removed: SKILLS.md", lines)
        items = MODULE.load_registry(self.registry_path)["items"]
        self.assertEqual(items["CLAUDE.md"]["class"], "use-freely")
        self.assertEqual(items["CLAUDE.md"]["purpose"], "changed")
        self.assertNotIn("SKILLS.md", items)

    def test_update_without_change_does_not_write(self):
        MODULE.update_registry(self.registry_path, self.tools)
        before = self.registry_path.read_bytes()
        os.utime(self.registry_path, (1_000_000_000, 1_000_000_000))
        self.assertEqual(MODULE.update_registry(self.registry_path, self.tools), [f"Registry unchanged: {self.registry_path}"])
        self.assertEqual(self.registry_path.read_bytes(), before)
        self.assertEqual(self.registry_path.stat().st_mtime, 1_000_000_000)

    def test_new_items_start_unclassified_and_blocked(self):
        MODULE.update_registry(self.registry_path, self.tools)
        registry = MODULE.load_registry(self.registry_path)
        classes = {path: MODULE.effective_class(path, entry) for path, entry in registry["items"].items()}
        self.assertEqual(classes["CLAUDE.md"], "unclassified")
        self.assertEqual(classes["docs/claude-b.md"], "never")
        self.assertTrue(all(entry["class"] == "unclassified" for entry in registry["items"].values()))
        summary = MODULE.registry_section(registry, self.scan(), "r.json")[-1]
        self.assertIn("5 never (incl. commit-related), 13 unclassified (blocked)", summary)

    def test_bulk_classify_and_commit_items_stay_never(self):
        MODULE.update_registry(self.registry_path, self.tools)
        lines = MODULE.classify(self.registry_path, "docs/claude-*", "ask-each-time", self.tools)
        self.assertIn("  ask-each-time: docs/claude-a.md", lines)
        self.assertIn("  skipped (commit-related, forced never): docs/claude-b.md", lines)
        lines = MODULE.classify(self.registry_path, ".claude/skills/*", "use-freely", self.tools)
        self.assertIn("  skipped (commit-related, forced never): .claude/skills/eve-ship/", lines)
        self.assertIn("  skipped (commit-related, forced never): .claude/skills/eve-pr/", lines)
        items = MODULE.load_registry(self.registry_path)["items"]
        self.assertEqual(items["docs/claude-a.md"]["class"], "ask-each-time")
        self.assertEqual(MODULE.effective_class("docs/claude-b.md", items["docs/claude-b.md"]), "never")
        self.assertEqual(MODULE.effective_class(".claude/settings.json", items[".claude/settings.json"]), "never")

    def test_hand_edited_flag_cannot_unblock_commit_path(self):
        entry = {"class": "use-freely", "commit_related": False}
        self.assertEqual(MODULE.effective_class(".claude/hooks/pre-commit-x.sh", entry), "never")
        self.assertEqual(MODULE.effective_class("docs/claude-a.md", entry), "use-freely")
        self.assertEqual(MODULE.effective_class("docs/x.md", {"class": "bogus"}), "unclassified")

    def test_classify_errors(self):
        with self.assertRaises(MODULE.RegistryError):
            MODULE.classify(self.registry_path, "*", "use-freely", self.tools)
        MODULE.update_registry(self.registry_path, self.tools)
        with self.assertRaises(MODULE.RegistryError):
            MODULE.classify(self.registry_path, "*", "sometimes", self.tools)
        with self.assertRaises(MODULE.RegistryError):
            MODULE.classify(self.registry_path, "nothing/*", "never", self.tools)

    def test_classify_command_line_error_is_one_line(self):
        code, stdout, stderr = _run_main("--registry", str(self.registry_path), "--classify", "*", "never")
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(len(stderr.strip().splitlines()), 1)

    def test_corrupt_registry_is_reported(self):
        self.registry_path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(MODULE.RegistryError):
            MODULE.load_registry(self.registry_path)


class ReportAndHookTests(TempBase):
    def setUp(self):
        super().setUp()
        self.repo = self.base / "repo"
        _write(self.repo / ".github/agents/chai.agent.md", REAL_AGENT_FILE.read_text(encoding="utf-8"))
        _write(self.repo / ".claude/skills/s/SKILL.md", "---\nname: s\ndescription: S.\n---\n")
        self.tools = self.base / "tools"
        _write(self.tools / "CLAUDE.md", "# Root\n")
        self.common = ("--repo-root", str(self.repo), "--test-tools", str(self.tools), "--no-fetch")

    def test_hook_json_is_valid_and_equals_text_report(self):
        code, hook_output, stderr = _run_main(*self.common)
        self.assertEqual(code, 0, stderr)
        payload = json.loads(hook_output)
        self.assertEqual(payload["hookSpecificOutput"]["hookEventName"], "SessionStart")
        code, text_output, _ = _run_main(*self.common, "--text")
        self.assertEqual(code, 0)
        self.assertEqual(payload["hookSpecificOutput"]["additionalContext"], text_output)
        self.assertIn("Agent: chai", text_output)
        self.assertIn("test_tools sync check not available", text_output)
        self.assertIn("1 new, 0 changed, 0 removed", text_output)
        self.assertIn("  - s (s): S.", text_output)

    def test_report_mode_writes_nothing_and_reruns_identical(self):
        before = sorted(str(path) for path in self.base.rglob("*"))
        first = _run_main(*self.common, "--text")[1]
        second = _run_main(*self.common, "--text")[1]
        self.assertEqual(first, second)
        self.assertEqual(sorted(str(path) for path in self.base.rglob("*")), before)

    def test_missing_test_tools_still_exits_zero(self):
        code, output, _ = _run_main("--repo-root", str(self.repo), "--test-tools", str(self.base / "none"), "--text")
        self.assertEqual(code, 0)
        self.assertIn("Registry not available", output)
        self.assertIn("Agent: chai", output)

    def test_unexpected_error_fails_open_with_valid_json(self):
        with mock.patch.object(MODULE, "build_report", side_effect=RuntimeError("boom")):
            code, output, _ = _run_main(*self.common)
        self.assertEqual(code, 0)
        context = json.loads(output)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("report failed: RuntimeError: boom", context)

    def test_report_ignores_stdin_payload(self):
        with mock.patch.object(MODULE.sys, "stdin", new=io.StringIO('{"hook_event_name": "SessionStart"}')) as fake:
            code, _, _ = _run_main(*self.common)
        self.assertEqual(code, 0)
        self.assertEqual(fake.tell(), 0)


class RealRegistryFileTests(unittest.TestCase):
    def test_committed_registry_is_valid(self):
        registry = json.loads(REAL_REGISTRY.read_text(encoding="utf-8"))
        self.assertEqual(registry["source"], "/workspace/cgmalpha.test_tools")
        for path, entry in registry["items"].items():
            self.assertIn(entry["class"], MODULE.CLASSES, path)
            self.assertEqual(set(entry), {"class", "commit_related", "name", "purpose", "sha256", "type"}, path)
            self.assertEqual(len(entry["sha256"]), 64, path)
            if MODULE.COMMIT_PATH_PATTERN.search(path):
                self.assertTrue(entry["commit_related"], path)



class HandEditedRegistryTests(RegistryFixture):
    """Critic finding 4: the stored commit_related flag can never lower the check."""

    def hand_edit(self, path, **fields):
        registry = json.loads(self.registry_path.read_text(encoding="utf-8"))
        registry["items"][path].update(fields)
        self.registry_path.write_text(json.dumps(registry), encoding="utf-8")

    def test_classify_recomputes_content_flag_from_disk(self):
        MODULE.update_registry(self.registry_path, self.tools)
        self.hand_edit("docs/claude-b.md", commit_related=False)
        lines = MODULE.classify(self.registry_path, "docs/claude-*", "use-freely", self.tools)
        self.assertIn("  skipped (commit-related, forced never): docs/claude-b.md", lines)
        self.assertIn("  use-freely: docs/claude-a.md", lines)

    def test_report_recomputes_content_flag_from_disk(self):
        MODULE.update_registry(self.registry_path, self.tools)
        self.hand_edit("docs/claude-b.md", commit_related=False, **{"class": "use-freely"})
        registry = MODULE.load_registry(self.registry_path)
        scanned = self.scan()
        self.assertEqual(MODULE.effective_class("docs/claude-b.md", registry["items"]["docs/claude-b.md"]), "use-freely")
        self.assertEqual(
            MODULE.effective_class("docs/claude-b.md", registry["items"]["docs/claude-b.md"], scanned["docs/claude-b.md"]),
            "never",
        )
        summary = MODULE.registry_section(registry, scanned, "r.json")[-1]
        self.assertIn("0 use-freely", summary)
        self.assertIn("5 never", summary)

    def test_stored_true_flag_still_blocks_when_disk_says_false(self):
        entry = {"class": "use-freely", "commit_related": True}
        self.assertEqual(MODULE.effective_class("docs/x.md", entry, {"commit_related": False}), "never")

    def test_classify_needs_test_tools_on_disk(self):
        MODULE.update_registry(self.registry_path, self.tools)
        with self.assertRaises(MODULE.RegistryError):
            MODULE.classify(self.registry_path, "*", "use-freely", self.base / "missing")

    @unittest.skipUnless(Path("/workspace/cgmalpha.test_tools/docs/claude-development-standards.md").is_file(), "test_tools not present")
    def test_critic_reproduction_on_real_test_tools(self):
        copy = self.base / "registry-copy.json"
        shutil.copy(REAL_REGISTRY, copy)
        registry = json.loads(copy.read_text(encoding="utf-8"))
        registry["items"]["docs/claude-development-standards.md"]["commit_related"] = False
        copy.write_text(json.dumps(registry), encoding="utf-8")
        lines = MODULE.classify(copy, "docs/claude-development-standards.md", "use-freely", MODULE.TEST_TOOLS_ROOT)
        self.assertEqual(lines[1], "  skipped (commit-related, forced never): docs/claude-development-standards.md")


class GitBudgetTests(TempBase):
    """Critic finding 5: all git calls together fit well inside the hook timeout."""

    def test_total_git_time_is_capped(self):
        (self.base / ".git").mkdir()
        clock = {"now": 1000.0}
        timeouts = []

        def slow_git(_repo, arguments, timeout):
            timeouts.append(timeout)
            clock["now"] += timeout
            return 124, "", f"timed out after {timeout} s"

        with mock.patch.object(MODULE, "_run_git", side_effect=slow_git), \
                mock.patch.object(MODULE.time, "monotonic", side_effect=lambda: clock["now"]):
            status = MODULE.sync_status(self.base, fetch=True)
        self.assertLessEqual(sum(timeouts), MODULE.GIT_TOTAL_SECONDS)
        self.assertEqual(timeouts[0], MODULE.FETCH_TIMEOUT_SECONDS)
        self.assertEqual(status["state"], "unavailable")
        self.assertTrue(status["fetch_error"])

    def test_calls_after_the_budget_are_not_started(self):
        (self.base / ".git").mkdir()
        clock = {"now": 0.0}
        calls = []

        def git(_repo, arguments, timeout):
            calls.append(arguments[0])
            clock["now"] += MODULE.GIT_TOTAL_SECONDS
            return 1, "", "slow"

        with mock.patch.object(MODULE, "_run_git", side_effect=git), \
                mock.patch.object(MODULE.time, "monotonic", side_effect=lambda: clock["now"]):
            status = MODULE.sync_status(self.base, fetch=True)
        self.assertEqual(calls, ["fetch"])
        self.assertIn("git time budget", status["error"])

    def test_budget_fits_hook_timeout_with_margin(self):
        settings = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        hooks = [hook for group in settings["hooks"]["SessionStart"] for hook in group["hooks"]]
        session_hook = [hook for hook in hooks if "chai-session-start.py" in hook["command"]][0]
        self.assertGreaterEqual(session_hook["timeout"] - MODULE.GIT_TOTAL_SECONDS, 5)


class IsolatedInterpreterTests(TempBase):
    """Critic finding 6: hook and reload run with python3 -I -B, immune to the session PYTHONPATH."""

    def run_script(self, flags):
        shadow = self.base / "shadow"
        shadow.mkdir(exist_ok=True)
        (shadow / "json.py").write_text("raise ImportError('shadowed by PYTHONPATH')\n", encoding="utf-8")
        environment = dict(os.environ, PYTHONPATH=str(shadow))
        environment.pop("PYTHONDONTWRITEBYTECODE", None)
        process = subprocess.Popen(
            [sys.executable] + flags + [str(SCRIPT_PATH), "--no-fetch", "--repo-root", str(self.base), "--test-tools", str(self.base / "none")],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=environment,
        )
        stdout, stderr = process.communicate(timeout=60)
        return process.returncode, stdout.decode(), stderr.decode()

    def test_isolated_run_ignores_shadowing_pythonpath(self):
        code, stdout, stderr = self.run_script(["-I", "-B"])
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout)["hookSpecificOutput"]["hookEventName"], "SessionStart")

    def test_control_without_isolation_is_shadowed(self):
        code, _, stderr = self.run_script(["-B"])
        self.assertNotEqual(code, 0)
        self.assertIn("shadowed by PYTHONPATH", stderr)

    def test_hook_and_reload_command_use_isolated_interpreter(self):
        settings = (REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8")
        self.assertIn('python3 -I -B \\"$CLAUDE_PROJECT_DIR/.github/scripts/chai-session-start.py\\"', settings)
        reload_text = (REPO_ROOT / ".claude" / "commands" / "reload-test-tools.md").read_text(encoding="utf-8")
        self.assertIn("python3 -I -B .github/scripts/chai-session-start.py --text", reload_text)
        self.assertNotIn("python3 -B .github", reload_text)

if __name__ == "__main__":
    unittest.main()
