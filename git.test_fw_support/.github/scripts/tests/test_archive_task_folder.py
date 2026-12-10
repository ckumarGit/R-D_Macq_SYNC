import contextlib
import hashlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPT_PATH = Path(__file__).parents[1] / "archive-task-folder.py"
SPEC = importlib.util.spec_from_file_location("archive_task_folder", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

TASK = "my-task"
README = "Good: first cut works. Next: add tests."


def _tree_state(path):
    state = {}
    for current, dir_names, file_names in os.walk(path):
        for name in sorted(dir_names + file_names):
            entry = Path(current) / name
            info = os.lstat(entry)
            if entry.is_symlink():
                content = "link:" + os.readlink(entry)
            elif entry.is_dir():
                content = "dir"
            else:
                content = hashlib.sha256(entry.read_bytes()).hexdigest()
            state[entry.relative_to(path).as_posix()] = (content, info.st_mtime_ns, info.st_mode)
    return state


class ArchiveTestBase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.base = Path(self.tempdir.name)
        self.agents_dir = self.base / "agents"
        self.agents_dir.mkdir()
        (self.agents_dir / "chai.agent.md").write_text("---\nname: chai\n---\n", encoding="utf-8")
        self.root = self.base / "chai-session-files"
        self.task_dir = self.root / TASK
        (self.task_dir / "sub").mkdir(parents=True)
        (self.task_dir / "notes.md").write_text("notes\n", encoding="utf-8")
        (self.task_dir / "sub" / "data.txt").write_text("data\n", encoding="utf-8")
        self.archive_root = self.root / "_archive"

    def tearDown(self):
        self.tempdir.cleanup()

    def archive(self, **overrides):
        arguments = {
            "agent": "chai",
            "task": TASK,
            "readme": README,
            "root": self.root,
            "agents_dir": self.agents_dir,
        }
        arguments.update(overrides)
        return MODULE.archive_task(**arguments)

    def make_versions(self, *names):
        self.archive_root.mkdir(exist_ok=True)
        for name in names:
            (self.archive_root / name).mkdir()

    def run_main(self, *argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        code = None
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                code = MODULE.main(list(argv))
            except SystemExit as exit_error:
                code = exit_error.code
        return code, stdout.getvalue(), stderr.getvalue()


class FirstArchiveTests(ArchiveTestBase):
    def test_missing_archive_root_is_created_and_first_version_is_v0_0_1(self):
        lines = self.archive()
        destination = self.archive_root / f"{TASK}_v0.0.1"
        self.assertEqual(lines[0], f"created: {self.archive_root}")
        self.assertEqual(lines[1], f"created: {destination}")
        self.assertIn("  README.md", lines)
        self.assertEqual((destination / "notes.md").read_text(encoding="utf-8"), "notes\n")
        self.assertEqual((destination / "sub" / "data.txt").read_text(encoding="utf-8"), "data\n")
        self.assertEqual((destination / "README.md").read_text(encoding="utf-8"), README + "\n")

    def test_existing_archive_root_is_reused_and_not_reported(self):
        self.archive_root.mkdir()
        lines = self.archive()
        self.assertEqual(lines[0], f"created: {self.archive_root / (TASK + '_v0.0.1')}")
        self.assertFalse(any(line == f"created: {self.archive_root}" for line in lines))

    def test_printed_paths_exist_on_disk(self):
        lines = self.archive()
        created = [line.split(": ", 1)[1] for line in lines if line.startswith("created: ")]
        self.assertEqual(len(created), 2)
        for path in created:
            self.assertTrue(Path(path).exists(), path)
        destination = self.archive_root / f"{TASK}_v0.0.1"
        printed = sorted(line[2:] for line in lines if line.startswith("  "))
        self.assertEqual(printed, ["README.md", "notes.md", "sub", "sub/data.txt"])
        self.assertEqual(printed, MODULE._tree_entries(destination))
        self.assertTrue(lines[-1].startswith("copied: 3 files, 1 folders, 0 symlinks"))

    def test_archive_root_is_never_inside_task_folder(self):
        self.archive()
        self.assertFalse((self.task_dir / "_archive").exists())
        self.assertEqual(self.archive_root.parent, self.task_dir.parent)

    def test_first_version_ignores_bump(self):
        self.archive(bump="major")
        self.assertTrue((self.archive_root / f"{TASK}_v0.0.1").is_dir())


class VersionTests(ArchiveTestBase):
    def test_each_bump(self):
        expected = {"patch": "v1.2.4", "minor": "v1.3.0", "major": "v2.0.0"}
        for bump, version in expected.items():
            with self.subTest(bump=bump):
                self.make_versions(f"{TASK}_v1.2.3")
                self.archive(bump=bump)
                self.assertTrue((self.archive_root / f"{TASK}_{version}").is_dir())
                for entry in self.archive_root.iterdir():
                    if entry.name != f"{TASK}_v1.2.3":
                        MODULE.shutil.rmtree(entry)
                (self.archive_root / f"{TASK}_v1.2.3").rmdir()

    def test_version_gaps_use_highest_by_integer_value(self):
        self.make_versions(f"{TASK}_v0.0.1", f"{TASK}_v0.9.9", f"{TASK}_v0.10.0", f"{TASK}_v0.0.5")
        self.archive(bump="patch")
        self.assertTrue((self.archive_root / f"{TASK}_v0.10.1").is_dir())

    def test_bump_is_required_when_a_version_exists(self):
        self.make_versions(f"{TASK}_v0.0.1")
        with self.assertRaises(MODULE.ArchiveError):
            self.archive()
        self.assertEqual(sorted(p.name for p in self.archive_root.iterdir()), [f"{TASK}_v0.0.1"])

    def test_unknown_bump_is_rejected(self):
        with self.assertRaises(MODULE.ArchiveError):
            MODULE.next_version([(0, 0, 1)], "huge")

    def test_ignored_names_and_old_files_stay_byte_identical(self):
        self.make_versions(
            f"other_v9.0.0",
            f"x{TASK}_v9.0.0",
            f"{TASK}-old_v9.0.0",
            f"{TASK}_v1.0",
            f"{TASK}_v1.0.0.bak",
            f"{TASK}_vA.0.0",
        )
        (self.archive_root / f"{TASK}_v7.0.0").write_text("a file, not a folder\n", encoding="utf-8")
        (self.archive_root / f"{TASK}_v3.md").write_text("old style archive\n", encoding="utf-8")
        (self.root / "archive").mkdir()
        (self.root / "archive" / "note_v2.md").write_text("old\n", encoding="utf-8")
        (self.archive_root / f"{TASK}_v8.0.0").symlink_to(self.task_dir)
        before_archive = _tree_state(self.archive_root)
        before_old = _tree_state(self.root / "archive")

        self.assertEqual(MODULE.find_versions(self.archive_root, TASK), [])
        lines = self.archive()

        self.assertIn(f"created: {self.archive_root / (TASK + '_v0.0.1')}", lines)
        after_archive = _tree_state(self.archive_root)
        for name, state in before_archive.items():
            self.assertEqual(after_archive[name], state, name)
        self.assertEqual(_tree_state(self.root / "archive"), before_old)

    def test_bad_bump_on_command_line_exits_non_zero_without_change(self):
        self.make_versions(f"{TASK}_v0.0.1")
        before = _tree_state(self.root)
        code, stdout, stderr = self.run_main(
            "--agent", "chai", "--task", TASK, "--root", str(self.root),
            "--bump", "huge", "--readme", README,
        )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertEqual(len(stderr.strip().splitlines()), 1)
        self.assertEqual(_tree_state(self.root), before)


class ReadmeTests(ArchiveTestBase):
    def test_99_words_accepted(self):
        text = " ".join(["word"] * 99)
        self.archive(readme=text)
        written = (self.archive_root / f"{TASK}_v0.0.1" / "README.md").read_text(encoding="utf-8")
        self.assertEqual(len(written.split()), 99)

    def test_100_words_rejected_and_nothing_written(self):
        with self.assertRaises(MODULE.ArchiveError) as caught:
            self.archive(readme=" ".join(["word"] * 100))
        self.assertIn("100 words", str(caught.exception))
        self.assertFalse(self.archive_root.exists())

    def test_empty_readme_rejected(self):
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(readme="   \n")

    def test_missing_readme_rejected(self):
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(readme=None)

    def test_readme_file_is_read(self):
        readme_file = self.base / "readme.txt"
        readme_file.write_text("From a file.\n", encoding="utf-8")
        self.archive(readme=None, readme_file=readme_file)
        written = (self.archive_root / f"{TASK}_v0.0.1" / "README.md").read_text(encoding="utf-8")
        self.assertEqual(written, "From a file.\n")

    def test_readme_and_readme_file_together_rejected(self):
        readme_file = self.base / "readme.txt"
        readme_file.write_text("x\n", encoding="utf-8")
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(readme_file=readme_file)

    def test_task_readme_must_be_excluded(self):
        (self.task_dir / "README.md").write_text("task readme\n", encoding="utf-8")
        with self.assertRaises(MODULE.ArchiveError):
            self.archive()
        self.assertFalse(self.archive_root.exists())
        self.archive(excludes=["README.md"])
        written = (self.archive_root / f"{TASK}_v0.0.1" / "README.md").read_text(encoding="utf-8")
        self.assertEqual(written, README + "\n")
        self.assertEqual((self.task_dir / "README.md").read_text(encoding="utf-8"), "task readme\n")


class SafetyTests(ArchiveTestBase):
    def test_existing_destination_is_refused(self):
        self.archive_root.mkdir()
        blocker = self.archive_root / f"{TASK}_v0.0.1"
        blocker.write_text("not a version folder\n", encoding="utf-8")
        with self.assertRaises(MODULE.ArchiveError) as caught:
            self.archive()
        self.assertIn("already exists", str(caught.exception))
        self.assertEqual(blocker.read_text(encoding="utf-8"), "not a version folder\n")

    def test_task_name_traversal_rejected(self):
        for task in ("../x", "a/b", "..", "x..y", "", ".", "_archive"):
            with self.subTest(task=task):
                with self.assertRaises(MODULE.ArchiveError):
                    self.archive(task=task)
        self.assertFalse(self.archive_root.exists())

    def test_agent_without_agent_file_rejected(self):
        for agent in ("rls", "../chai", "Chai", ""):
            with self.subTest(agent=agent):
                with self.assertRaises(MODULE.ArchiveError):
                    self.archive(agent=agent)

    def test_missing_task_folder_rejected(self):
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(task="no-such-task")

    def test_task_folder_symlink_rejected(self):
        (self.root / "linked-task").symlink_to(self.task_dir)
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(task="linked-task")

    def test_archive_root_symlink_rejected(self):
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        self.archive_root.symlink_to(elsewhere)
        with self.assertRaises(MODULE.ArchiveError):
            self.archive()
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_source_unchanged(self):
        (self.task_dir / "skip.log").write_text("log\n", encoding="utf-8")
        before = _tree_state(self.task_dir)
        self.archive(excludes=["*.log"])
        self.assertEqual(_tree_state(self.task_dir), before)

    def test_timestamps_preserved(self):
        os.utime(self.task_dir / "notes.md", (1_000_000_000, 1_000_000_000))
        os.utime(self.task_dir / "sub", (1_100_000_000, 1_100_000_000))
        self.archive()
        destination = self.archive_root / f"{TASK}_v0.0.1"
        self.assertEqual((destination / "notes.md").stat().st_mtime, 1_000_000_000)
        self.assertEqual((destination / "sub").stat().st_mtime, 1_100_000_000)
        # Some mounts (for example the macOS-backed /workspace) keep whole seconds only.
        self.assertEqual(int(destination.stat().st_mtime), int(self.task_dir.stat().st_mtime))

    def test_symlinks_are_copied_as_links_and_not_followed(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "secret.txt").write_text("outside\n", encoding="utf-8")
        (self.task_dir / "link-to-dir").symlink_to(outside)
        (self.task_dir / "link-to-file").symlink_to(outside / "secret.txt")
        (self.task_dir / "dangling").symlink_to(self.base / "missing")
        lines = self.archive()
        destination = self.archive_root / f"{TASK}_v0.0.1"
        for name in ("link-to-dir", "link-to-file", "dangling"):
            self.assertTrue((destination / name).is_symlink(), name)
        self.assertEqual(os.readlink(destination / "link-to-dir"), str(outside))
        self.assertFalse(any(p.name == "secret.txt" for p in destination.rglob("*") if not p.is_symlink()))
        self.assertTrue(lines[-1].endswith("3 symlinks (README.md included)"))

    def test_exclusions_by_name_path_and_folder(self):
        (self.task_dir / "run.log").write_text("x\n", encoding="utf-8")
        (self.task_dir / "sub" / "secret.txt").write_text("x\n", encoding="utf-8")
        (self.task_dir / "keep" / "secret.txt").parent.mkdir()
        (self.task_dir / "keep" / "secret.txt").write_text("x\n", encoding="utf-8")
        (self.task_dir / "tmp" / "deep").mkdir(parents=True)
        (self.task_dir / "tmp" / "deep" / "f.txt").write_text("x\n", encoding="utf-8")
        self.archive(excludes=["*.log", "sub/secret.txt", "tmp"])
        destination = self.archive_root / f"{TASK}_v0.0.1"
        self.assertFalse((destination / "run.log").exists())
        self.assertFalse((destination / "sub" / "secret.txt").exists())
        self.assertTrue((destination / "sub" / "data.txt").exists())
        self.assertTrue((destination / "keep" / "secret.txt").exists())
        self.assertFalse((destination / "tmp").exists())

    def test_failed_copy_removes_partial_destination(self):
        destination = self.archive_root / f"{TASK}_v0.0.1"

        def failing_copytree(source, target, **_):
            (Path(target) / "partial").write_text("x", encoding="utf-8")
            raise OSError("disk full")

        with mock.patch.object(MODULE.shutil, "copytree", side_effect=failing_copytree):
            with self.assertRaises(MODULE.ArchiveError):
                self.archive()
        self.assertFalse(destination.exists())
        self.assertFalse(self.archive_root.exists())


class DryRunAndListTests(ArchiveTestBase):
    def test_dry_run_writes_nothing(self):
        before = _tree_state(self.root)
        lines = self.archive(dry_run=True)
        self.assertEqual(
            lines,
            [
                f"would create: {self.archive_root}",
                f"would create: {self.archive_root / (TASK + '_v0.0.1')}",
                "  README.md",
                "  notes.md",
                "  sub",
                "  sub/data.txt",
            ],
        )
        self.assertEqual(_tree_state(self.root), before)
        self.assertFalse(self.archive_root.exists())

    def test_dry_run_still_validates_readme(self):
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(dry_run=True, readme=" ".join(["w"] * 100))

    def test_list_without_versions(self):
        lines = MODULE.list_versions("chai", TASK, self.root, self.agents_dir)
        self.assertEqual(lines[1:3], ["highest version: none", f"next version: {TASK}_v0.0.1"])
        self.assertEqual(lines[3], f"repo files (--repo-file) are copied first to: {self.task_dir / 'baseline-files'}/<repo path>")
        self.assertFalse(self.archive_root.exists())

    def test_list_with_versions(self):
        self.make_versions(f"{TASK}_v0.2.7")
        lines = MODULE.list_versions("chai", TASK, self.root, self.agents_dir)
        self.assertEqual(
            lines[1:5],
            [
                f"highest version: {TASK}_v0.2.7",
                f"next major: {TASK}_v1.0.0",
                f"next minor: {TASK}_v0.3.0",
                f"next patch: {TASK}_v0.2.8",
            ],
        )


class CommandLineTests(ArchiveTestBase):
    def test_main_success_prints_paths_and_exits_zero(self):
        # Uses the repo's real .github/agents/chai.agent.md.
        code, stdout, stderr = self.run_main(
            "--agent", "chai", "--task", TASK, "--root", str(self.root), "--readme", README,
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn(f"created: {self.archive_root / (TASK + '_v0.0.1')}", stdout)
        self.assertEqual(stderr, "")

    def test_main_error_is_one_line_and_exit_one(self):
        code, stdout, stderr = self.run_main(
            "--agent", "chai", "--task", "../x", "--root", str(self.root), "--readme", README,
        )
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(len(stderr.strip().splitlines()), 1)
        self.assertTrue(stderr.startswith("error: "))

    def test_main_list(self):
        code, stdout, _ = self.run_main("--agent", "chai", "--task", TASK, "--root", str(self.root), "--list")
        self.assertEqual(code, 0)
        self.assertIn("highest version: none", stdout)

    def test_main_reads_no_stdin(self):
        with mock.patch.object(MODULE.sys, "stdin", new=io.StringIO("")) as fake_stdin:
            code, _, _ = self.run_main(
                "--agent", "chai", "--task", TASK, "--root", str(self.root), "--readme", README,
            )
        self.assertEqual(code, 0)
        self.assertEqual(fake_stdin.tell(), 0)

    def test_default_root(self):
        self.assertEqual(MODULE.default_root("chai"), Path("/oneDriveWorkDir/chai-session-files"))



class SymlinkReadmeTests(ArchiveTestBase):
    """Critic finding 1: a README.md symlink must never be followed."""

    def test_dangling_readme_link_to_old_archive_is_refused(self):
        old = self.archive_root / "oldtask_v0.0.1"
        old.mkdir(parents=True)
        (old / "README.md").write_text("old archive readme\n", encoding="utf-8")
        (self.task_dir / "README.md").symlink_to(f"../../_archive/oldtask_v0.0.1/README.md")
        before_archive = _tree_state(self.archive_root)
        before_source = _tree_state(self.task_dir)
        with self.assertRaises(MODULE.ArchiveError):
            self.archive()
        self.assertEqual(_tree_state(self.archive_root), before_archive)
        self.assertEqual(_tree_state(self.task_dir), before_source)

    def test_dangling_readme_link_into_source_is_refused(self):
        (self.task_dir / "README.md").symlink_to(f"../../{TASK}/injected.md")
        before_source = _tree_state(self.task_dir)
        with self.assertRaises(MODULE.ArchiveError):
            self.archive()
        self.assertFalse(os.path.lexists(self.task_dir / "injected.md"))
        self.assertEqual(_tree_state(self.task_dir), before_source)
        self.assertFalse(self.archive_root.exists())

    def test_readme_write_never_follows_a_link_in_the_destination(self):
        old = self.archive_root / "oldtask_v0.0.1"
        old.mkdir(parents=True)
        (old / "README.md").write_text("old archive readme\n", encoding="utf-8")
        before_old = _tree_state(old)
        real_write = MODULE._write_new_file

        def write_after_planting_link(path, data, *rest):
            if Path(path).name == "README.md":
                Path(path).symlink_to(old / "README.md")
            return real_write(path, data, *rest)

        with mock.patch.object(MODULE, "_write_new_file", side_effect=write_after_planting_link):
            with self.assertRaises(MODULE.ArchiveError):
                self.archive()
        self.assertEqual(_tree_state(old), before_old)
        self.assertFalse((self.archive_root / f"{TASK}_v0.0.1").exists())

    def test_write_new_file_refuses_existing_link(self):
        target = self.base / "target.txt"
        target.write_text("keep\n", encoding="utf-8")
        (self.base / "link.txt").symlink_to(target)
        with self.assertRaises(OSError):
            MODULE._write_new_file(self.base / "link.txt", b"x")
        self.assertEqual(target.read_text(encoding="utf-8"), "keep\n")


class RepoFileTests(ArchiveTestBase):
    """Critic finding 2: --repo-file copies repo files to <task>/baseline-files/<path> first."""

    def setUp(self):
        super().setUp()
        self.repo = self.base / "repo"
        _write = lambda relative, text: ((self.repo / relative).parent.mkdir(parents=True, exist_ok=True), (self.repo / relative).write_text(text, encoding="utf-8"))
        _write("a.md", "a\n")
        _write("dir/sub/b.txt", "b\n")
        _write("_NoSync/tool.py", "print(1)\n")
        _write("_NoSync/local/.env", "SECRET=x\n")
        _write(".env", "SECRET=y\n")
        outside = self.base / "outside.txt"
        outside.write_text("outside\n", encoding="utf-8")
        (self.repo / "link.md").symlink_to(outside)
        (self.repo / "linkdir").symlink_to(self.repo / "dir")
        os.chmod(self.repo / "a.md", 0o640)
        os.utime(self.repo / "a.md", (1_200_000_000, 1_200_000_000))

    def archive(self, **overrides):
        overrides.setdefault("repo_root", self.repo)
        return super().archive(**overrides)

    def test_layout_content_mode_and_timestamps(self):
        lines = self.archive(repo_files=["a.md", "dir/sub/b.txt", "_NoSync/tool.py"])
        baseline = self.task_dir / "baseline-files"
        archived = self.archive_root / f"{TASK}_v0.0.1" / "baseline-files"
        for relative in ("a.md", "dir/sub/b.txt", "_NoSync/tool.py"):
            self.assertEqual((baseline / relative).read_bytes(), (self.repo / relative).read_bytes())
            self.assertEqual((archived / relative).read_bytes(), (self.repo / relative).read_bytes())
            self.assertIn(f"created: {baseline / relative}", lines)
        self.assertEqual(int((baseline / "a.md").stat().st_mtime), 1_200_000_000)
        self.assertEqual(int((archived / "a.md").stat().st_mtime), 1_200_000_000)
        self.assertEqual(stat_mode(baseline / "a.md"), 0o640)

    def test_repo_files_stay_byte_identical(self):
        before = _tree_state(self.repo)
        self.archive(repo_files=["a.md", "dir/sub/b.txt"])
        self.assertEqual(_tree_state(self.repo), before)

    def test_absolute_path_inside_repo_is_accepted(self):
        self.archive(repo_files=[str(self.repo / "a.md")])
        self.assertTrue((self.task_dir / "baseline-files" / "a.md").is_file())

    def test_refused_paths_write_nothing(self):
        before = _tree_state(self.root)
        refused = [
            "missing.md", "dir", "../outside.txt", "dir/../a.md", str(self.base / "outside.txt"),
            "link.md", "linkdir/sub/b.txt", ".env", "_NoSync/local/.env", "",
        ]
        for given in refused:
            with self.subTest(given=given):
                with self.assertRaises(MODULE.ArchiveError):
                    self.archive(repo_files=[given])
        self.assertEqual(_tree_state(self.root), before)

    def test_duplicate_repo_file_refused(self):
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(repo_files=["a.md", "a.md"])

    def test_existing_baseline_destination_refused(self):
        (self.task_dir / "baseline-files").mkdir()
        (self.task_dir / "baseline-files" / "a.md").write_text("earlier\n", encoding="utf-8")
        before = _tree_state(self.root)
        with self.assertRaises(MODULE.ArchiveError) as caught:
            self.archive(repo_files=["a.md"])
        self.assertIn("no earlier archive holding it", str(caught.exception))
        self.assertEqual(_tree_state(self.root), before)

    def test_baseline_folder_symlink_refused(self):
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        (self.task_dir / "baseline-files").symlink_to(elsewhere)
        with self.assertRaises(MODULE.ArchiveError):
            self.archive(repo_files=["a.md"])
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_dry_run_lists_baseline_and_writes_nothing(self):
        before = _tree_state(self.root)
        lines = self.archive(repo_files=["dir/sub/b.txt"], dry_run=True)
        self.assertIn(f"would create: {self.task_dir / 'baseline-files' / 'dir/sub/b.txt'}", lines)
        for entry in ("baseline-files", "baseline-files/dir", "baseline-files/dir/sub", "baseline-files/dir/sub/b.txt"):
            self.assertIn(f"  {entry}", lines)
        self.assertEqual(_tree_state(self.root), before)

    def test_dry_run_listing_equals_real_run(self):
        dry = [line for line in self.archive(repo_files=["dir/sub/b.txt"], dry_run=True) if line.startswith("  ")]
        real = [line for line in self.archive(repo_files=["dir/sub/b.txt"]) if line.startswith("  ")]
        self.assertEqual(dry, real)

    def test_failure_after_baseline_removes_what_this_run_created(self):
        def seconds(state):
            # Restored folder times keep whole seconds on the macOS-backed /workspace mount.
            return {path: (content, mtime // 1_000_000_000, mode) for path, (content, mtime, mode) in state.items()}

        before = _tree_state(self.root)
        with mock.patch.object(MODULE.shutil, "copytree", side_effect=OSError("disk full")):
            with self.assertRaises(MODULE.ArchiveError):
                self.archive(repo_files=["dir/sub/b.txt"])
        self.assertEqual(seconds(_tree_state(self.root)), seconds(before))
        self.assertEqual(sorted(_tree_state(self.root)), sorted(before))

    def test_command_line_repo_file_from_real_repo(self):
        real_file = MODULE.REPO_ROOT / ".gitignore"
        before = (real_file.read_bytes(), real_file.stat().st_mtime_ns)
        code, stdout, stderr = self.run_main(
            "--agent", "chai", "--task", TASK, "--root", str(self.root), "--readme", README,
            "--repo-file", ".gitignore",
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn(f"created: {self.task_dir / 'baseline-files' / '.gitignore'}", stdout)
        self.assertEqual((real_file.read_bytes(), real_file.stat().st_mtime_ns), before)


    # Second Critic round, finding 1: repeat backups of the same repo file.
    def first_backup(self):
        self.archive(repo_files=["a.md"])
        return self.archive_root / f"{TASK}_v0.0.1"

    def test_second_backup_with_unchanged_baseline_replaces(self):
        first = self.first_backup()
        before_first = _tree_state(first)
        lines = self.archive(repo_files=["a.md"], bump="patch")
        baseline = self.task_dir / "baseline-files" / "a.md"
        self.assertTrue(any(line.startswith(f"replaced: {baseline} (same bytes kept in ") for line in lines))
        self.assertEqual(baseline.read_text(encoding="utf-8"), "a\n")
        self.assertEqual(int(baseline.stat().st_mtime), 1_200_000_000)
        self.assertEqual(stat_mode(baseline), 0o640)
        self.assertEqual(_tree_state(first), before_first)
        self.assertTrue((self.archive_root / f"{TASK}_v0.0.2" / "baseline-files" / "a.md").is_file())

    def test_second_backup_after_repo_change_replaces_with_new_bytes(self):
        first = self.first_backup()
        (self.repo / "a.md").write_text("a changed\n", encoding="utf-8")
        os.utime(self.repo / "a.md", (1_300_000_000, 1_300_000_000))
        self.archive(repo_files=["a.md"], bump="minor")
        baseline = self.task_dir / "baseline-files" / "a.md"
        self.assertEqual(baseline.read_text(encoding="utf-8"), "a changed\n")
        self.assertEqual(int(baseline.stat().st_mtime), 1_300_000_000)
        self.assertEqual(stat_mode(baseline), 0o640)
        self.assertEqual((first / "baseline-files" / "a.md").read_text(encoding="utf-8"), "a\n")
        self.assertEqual(
            (self.archive_root / f"{TASK}_v0.1.0" / "baseline-files" / "a.md").read_text(encoding="utf-8"), "a changed\n"
        )
        self.assertEqual(sorted(p.name for p in baseline.parent.iterdir()), ["a.md"])

    def test_baseline_edited_since_last_archive_is_refused(self):
        self.first_backup()
        (self.task_dir / "baseline-files" / "a.md").write_text("edited by hand\n", encoding="utf-8")
        before = _tree_state(self.root)
        with self.assertRaises(MODULE.ArchiveError) as caught:
            self.archive(repo_files=["a.md"], bump="patch")
        self.assertIn("changed since the last archive", str(caught.exception))
        self.assertIn("a.md", str(caught.exception))
        self.assertEqual(_tree_state(self.root), before)

    def test_baseline_missing_from_latest_archive_is_refused(self):
        self.first_backup()
        (self.archive_root / f"{TASK}_v0.0.1" / "baseline-files" / "a.md").unlink()
        before = _tree_state(self.root)
        with self.assertRaises(MODULE.ArchiveError) as caught:
            self.archive(repo_files=["a.md"], bump="patch")
        self.assertIn("is missing from", str(caught.exception))
        self.assertNotIn("changed since", str(caught.exception))
        self.assertEqual(_tree_state(self.root), before)

    def test_symlinked_baseline_file_is_refused(self):
        first = self.first_backup()
        baseline = self.task_dir / "baseline-files" / "a.md"
        baseline.unlink()
        baseline.symlink_to(first / "baseline-files" / "a.md")
        before = _tree_state(self.root)
        with self.assertRaises(MODULE.ArchiveError) as caught:
            self.archive(repo_files=["a.md"], bump="patch")
        self.assertIn("not a regular file", str(caught.exception))
        self.assertEqual(_tree_state(self.root), before)

    def test_dry_run_replacement_writes_nothing(self):
        self.first_backup()
        (self.repo / "a.md").write_text("a changed\n", encoding="utf-8")
        before = _tree_state(self.root)
        lines = self.archive(repo_files=["a.md"], bump="patch", dry_run=True)
        self.assertTrue(any(line.startswith("would replace: ") for line in lines))
        self.assertEqual(_tree_state(self.root), before)

    def test_failed_run_restores_replaced_baseline(self):
        self.first_backup()
        (self.repo / "a.md").write_text("a changed\n", encoding="utf-8")
        baseline = self.task_dir / "baseline-files" / "a.md"
        before = (baseline.read_bytes(), int(baseline.stat().st_mtime), stat_mode(baseline))
        with mock.patch.object(MODULE.shutil, "copytree", side_effect=OSError("disk full")):
            with self.assertRaises(MODULE.ArchiveError):
                self.archive(repo_files=["a.md"], bump="patch")
        self.assertEqual((baseline.read_bytes(), int(baseline.stat().st_mtime), stat_mode(baseline)), before)
        self.assertFalse((self.archive_root / f"{TASK}_v0.0.2").exists())
        self.assertEqual(sorted(p.name for p in baseline.parent.iterdir()), ["a.md"])

    # Second Critic round, finding 2: .env* names and .git/ are refused.
    def test_env_prefixed_names_and_git_paths_refused(self):
        for relative in (".env.local", "config/.env.prod", ".git/config", "sub/.git/HEAD"):
            (self.repo / relative).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / relative).write_text("x\n", encoding="utf-8")
        before = _tree_state(self.root)
        for given in (".env.local", "config/.env.prod", ".git/config", "sub/.git/HEAD"):
            with self.subTest(given=given):
                with self.assertRaises(MODULE.ArchiveError) as caught:
                    self.archive(repo_files=[given])
                self.assertIn(".env* files and .git/", str(caught.exception))
        self.assertEqual(_tree_state(self.root), before)
        self.archive(repo_files=["a.md"])
        self.assertTrue((self.task_dir / "baseline-files" / "a.md").is_file())

    # Second Critic round, finding 3: created task-folder folders are printed.
    def test_created_task_folder_paths_are_printed(self):
        before = set(_tree_state(self.task_dir))
        lines = self.archive(repo_files=["dir/sub/b.txt", "a.md"])
        destination = self.archive_root / f"{TASK}_v0.0.1"
        printed = {line.split(": ", 1)[1] for line in lines if line.startswith("created: ")}
        printed -= {str(self.archive_root), str(destination)}
        new_on_disk = {str(self.task_dir / relative) for relative in set(_tree_state(self.task_dir)) - before}
        self.assertEqual(printed, new_on_disk)
        self.assertIn(f"created: {self.task_dir / 'baseline-files'}", lines)
        self.assertIn(f"created: {self.task_dir / 'baseline-files' / 'dir' / 'sub'}", lines)

    def test_only_new_folders_are_printed_on_a_later_run(self):
        self.first_backup()
        lines = self.archive(repo_files=["dir/sub/b.txt"], bump="patch")
        self.assertNotIn(f"created: {self.task_dir / 'baseline-files'}", lines)
        self.assertIn(f"created: {self.task_dir / 'baseline-files' / 'dir'}", lines)

    def test_dry_run_prints_the_same_folders(self):
        dry = [line.replace("would create: ", "created: ") for line in self.archive(repo_files=["dir/sub/b.txt"], dry_run=True)
               if line.startswith("would create: ")]
        real = [line for line in self.archive(repo_files=["dir/sub/b.txt"]) if line.startswith("created: ")]
        self.assertEqual(dry, real)

class PrintedPathTests(ArchiveTestBase):
    """Critic finding 3: every created path is printed."""

    def test_printed_entries_equal_disk(self):
        (self.task_dir / "sub" / "deep").mkdir()
        (self.task_dir / "sub" / "deep" / "x.txt").write_text("x\n", encoding="utf-8")
        (self.task_dir / "link").symlink_to("notes.md")
        lines = self.archive()
        destination = self.archive_root / f"{TASK}_v0.0.1"
        printed = [line[2:] for line in lines if line.startswith("  ")]
        on_disk = sorted(
            (Path(current) / name).relative_to(destination).as_posix()
            for current, dirs, files in os.walk(destination)
            for name in dirs + files
        )
        self.assertEqual(printed, on_disk)
        headers = [line.split(": ", 1)[1] for line in lines if line.startswith("created: ")]
        self.assertEqual(headers, [str(self.archive_root), str(destination)])


class ConcurrentDestinationTests(ArchiveTestBase):
    """Critic finding 7: never delete a destination another run created."""

    def test_destination_created_by_another_run_is_kept(self):
        self.archive_root.mkdir()
        other = self.archive_root / f"{TASK}_v0.0.1"
        other.mkdir()
        (other / "other-run.txt").write_text("theirs\n", encoding="utf-8")
        with mock.patch.object(MODULE, "_destination_taken", return_value=False), \
                mock.patch.object(MODULE, "find_versions", return_value=[]):
            with self.assertRaises(MODULE.ArchiveError) as caught:
                self.archive()
        self.assertIn("already exists", str(caught.exception))
        self.assertEqual(sorted(p.name for p in other.iterdir()), ["other-run.txt"])
        self.assertTrue(self.archive_root.is_dir())


def stat_mode(path):
    return os.stat(path).st_mode & 0o777

if __name__ == "__main__":
    unittest.main()
