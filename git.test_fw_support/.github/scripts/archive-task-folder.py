#!/usr/bin/env python3
"""Archive one agent task folder as a new versioned copy.

The only supported way to make task-folder archives. The agent runs it after
the user said "yes" to the backup question; it never asks anything itself.

Layout (root defaults to /oneDriveWorkDir/<agent>-session-files):
    <root>/<task>/                              task folder
    <root>/<task>/baseline-files/<repo path>    copies of --repo-file files
    <root>/_archive/<task>_v<x.y.z>/            copy of the task folder + README.md

Steps:
    1. Each --repo-file (repeatable; a regular file inside this repo, given
       relative to the repo root) is copied like "cp -p" (content, mode and
       timestamps) to <task>/baseline-files/<repo-relative path>. Repo files
       are only read. Refused: absolute paths outside the repo, "..", any
       symlink in the path, folders, missing files, names starting with
       ".env", and any path under .git/.
       An existing baseline file is replaced (atomically, never through a
       symlink) only when the latest archive holds byte-identical content at
       baseline-files/<path>, so nothing is lost; otherwise the run is refused
       (baseline edited since that archive, no earlier archive, or not a
       regular file). A failed run puts a replaced baseline file back.
    2. The whole task folder (including baseline-files/) is copied to
       _archive/<task>_v<x.y.z>/, and README.md is written there.
    Nothing else in the task folder is changed; old archives are never changed.

Behaviour:
    - <agent> needs .github/agents/<agent>.agent.md in this repo.
    - <task> is a folder name: no "/", no "..".
    - _archive/ is created when missing; it is a sibling of the task folder.
    - Only folders named exactly <task>_v<int>.<int>.<int> are versions. The
      highest is bumped with --bump major|minor|patch (major resets minor and
      patch, minor resets patch). With no version the first is v0.0.1.
      Any other name (old archive/ folders, <name>_v<n>.md files) is ignored
      and left unchanged.
    - README.md (from --readme or --readme-file) must have fewer than 100
      words (whitespace-separated). A top-level README.md in the task folder
      (file or symlink) must be excluded, so the archive README never
      overwrites a copied entry. The README and the baseline files are
      written with O_EXCL and O_NOFOLLOW: never through a symlink.
    - The destination folder is created atomically; an existing destination
      is refused, and a failed run removes only what it created.
      Timestamps are preserved.
    - Symlinks are copied as symlinks and never followed; a task folder that
      is itself a symlink is refused.
    - --exclude GLOB (repeatable) matches a file or folder name, or its path
      relative to the task folder.
    - --list prints the highest version and the next one per bump; --dry-run
      prints every path it would create. Both write nothing.
    - Every created path is printed: the archive root (when new), each new
      folder in the task folder (baseline-files/ ...), each baseline file
      ("created:" or "replaced:"), the destination, then each entry of the destination
      relative to it, one per line. Errors are one line on stderr, exit 1
      (usage errors exit 2).

Example:
    archive-task-folder.py --agent chai --task agent-chai-rebaseline --list
    archive-task-folder.py --agent chai --task agent-chai-rebaseline \\
        --bump minor --repo-file CLAUDE.md \\
        --readme "Good: design approved. Next: implement step 1."
"""

import argparse
import fnmatch
import os
import re
import shutil
import stat
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
AGENTS_DIR = REPO_ROOT / ".github" / "agents"
SESSION_FILES_PARENT = Path("/oneDriveWorkDir")
ARCHIVE_DIR_NAME = "_archive"
BASELINE_DIR_NAME = "baseline-files"
README_NAME = "README.md"
README_MAX_WORDS = 99
FIRST_VERSION = (0, 0, 1)
BUMPS = ("major", "minor", "patch")
AGENT_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
REFUSED_REPO_FILE_PREFIX = ".env"
NEW_FILE_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW


class ArchiveError(Exception):
    """Raised when an archive cannot be listed or created safely."""


class _OneLineParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, f"error: {message}\n")


def _version_pattern(task):
    return re.compile(rf"^{re.escape(task)}_v([0-9]+)\.([0-9]+)\.([0-9]+)$")


def _format_version(version):
    return "v{}.{}.{}".format(*version)


def _bump(version, bump):
    major, minor, patch = version
    if bump == "major":
        return (major + 1, 0, 0)
    if bump == "minor":
        return (major, minor + 1, 0)
    if bump == "patch":
        return (major, minor, patch + 1)
    raise ArchiveError(f"unknown bump: {bump}")


def _check_agent(agent, agents_dir):
    if not AGENT_NAME_PATTERN.match(agent or ""):
        raise ArchiveError(f"invalid agent name: {agent!r}")
    agent_file = Path(agents_dir) / f"{agent}.agent.md"
    if not agent_file.is_file():
        raise ArchiveError(f"unknown agent {agent!r}: {agent_file} does not exist")


def _check_task_name(task):
    if not task or "/" in task or ".." in task or task in (".", ARCHIVE_DIR_NAME):
        raise ArchiveError(f"invalid task name: {task!r}")


def _task_folder(root, task):
    folder = root / task
    if folder.is_symlink():
        raise ArchiveError(f"task folder is a symlink, refused: {folder}")
    if not folder.is_dir():
        raise ArchiveError(f"task folder does not exist: {folder}")
    return folder


def _archive_root(root):
    archive_root = root / ARCHIVE_DIR_NAME
    if archive_root.is_symlink() or (archive_root.exists() and not archive_root.is_dir()):
        raise ArchiveError(f"{archive_root} exists but is not a real folder")
    return archive_root


def _word_count(text):
    return len(text.split())


def _read_readme(readme, readme_file):
    if readme is not None and readme_file is not None:
        raise ArchiveError("use only one of --readme and --readme-file")
    if readme_file is not None:
        try:
            readme = Path(readme_file).read_text(encoding="utf-8")
        except OSError as error:
            raise ArchiveError(f"could not read README file: {error}") from error
    if readme is None:
        raise ArchiveError("README text is required (--readme or --readme-file)")
    words = _word_count(readme)
    if words == 0:
        raise ArchiveError("README text is empty")
    if words > README_MAX_WORDS:
        raise ArchiveError(
            f"README has {words} words; it must have fewer than {README_MAX_WORDS + 1}"
        )
    return readme if readme.endswith("\n") else readme + "\n"


def _excluded(relative_path, name, patterns):
    return any(
        fnmatch.fnmatchcase(name, pattern) or fnmatch.fnmatchcase(relative_path, pattern)
        for pattern in patterns
    )


def _ignore_function(source, patterns):
    def ignore(directory, names):
        relative_dir = Path(directory).relative_to(source).as_posix()
        ignored = set()
        for name in names:
            relative_path = name if relative_dir == "." else f"{relative_dir}/{name}"
            if _excluded(relative_path, name, patterns):
                ignored.add(name)
        return ignored

    return ignore


def _tree_entries(path, ignore=None):
    """Sorted relative paths of every entry under path; symlinked folders are not entered."""
    entries = []
    for current, dir_names, file_names in os.walk(path):
        if ignore is not None:
            skipped = ignore(current, dir_names + file_names)
            dir_names[:] = [name for name in dir_names if name not in skipped]
            file_names = [name for name in file_names if name not in skipped]
        for name in dir_names + file_names:
            entries.append((Path(current) / name).relative_to(path).as_posix())
    return sorted(entries)


def _count_tree(path):
    files = folders = links = 0
    for relative in _tree_entries(path):
        entry = path / relative
        if entry.is_symlink():
            links += 1
        elif entry.is_dir():
            folders += 1
        else:
            files += 1
    return files, folders, links


def _write_new_file(path, data, mode=0o644):
    descriptor = os.open(path, NEW_FILE_FLAGS, mode)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)


def _copy_like_cp_p(source_file, target):
    """Write source_file to target atomically, never through a symlink, keeping mode and timestamps.

    The bytes go to a new temp file in the target's folder (O_EXCL, O_NOFOLLOW),
    get the source's mode and timestamps, then replace target with os.replace.
    """
    temporary = target.parent / f".{target.name}.archive-tmp-{os.getpid()}"
    try:
        _write_new_file(temporary, Path(source_file).read_bytes(), stat.S_IMODE(os.stat(source_file).st_mode))
        shutil.copystat(source_file, temporary, follow_symlinks=False)
        os.replace(temporary, target)
    except OSError:
        if os.path.lexists(temporary):
            os.unlink(temporary)
        raise


def _refused_repo_name(parts):
    return parts[-1].startswith(REFUSED_REPO_FILE_PREFIX) or ".git" in parts


def _repo_file(repo_root, given):
    """Return (source path, repo-relative path) for a --repo-file, or raise."""
    repo_root = Path(repo_root).resolve()
    requested = Path(given)
    if requested.is_absolute():
        try:
            requested = requested.relative_to(repo_root)
        except ValueError as error:
            raise ArchiveError(f"repo file must be inside {repo_root}: {given}") from error
    parts = requested.parts
    if not parts or ".." in parts or "." in parts:
        raise ArchiveError(f"invalid repo file path: {given!r}")
    if _refused_repo_name(parts):
        raise ArchiveError(f"repo file refused (.env* files and .git/ are never copied): {given}")
    current = repo_root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ArchiveError(f"repo file path contains a symlink, refused: {given}")
    if not current.exists():
        raise ArchiveError(f"repo file not found: {given}")
    if not stat.S_ISREG(os.lstat(current).st_mode):
        raise ArchiveError(f"repo file is not a regular file: {given}")
    return current, requested.as_posix()


def _regular_file(path):
    return os.path.lexists(path) and stat.S_ISREG(os.lstat(path).st_mode)


def _baseline_plan(source, repo_root, repo_files, last_archive):
    """Validate every --repo-file without writing.

    An existing <task>/baseline-files/<path> may be replaced only when the
    latest archive (last_archive) holds a byte-identical regular file at
    baseline-files/<path>, so nothing is lost.

    Returns:
        (plan, new_folders): plan is a list of dicts with "repo", "target" and
        "previous" (the archive copy when an existing baseline is replaced,
        else None); new_folders are the folders the run will create, in order.
    """
    plan = []
    new_folders = []
    seen = set()
    for given in repo_files:
        repo_path, relative = _repo_file(repo_root, given)
        if relative in seen:
            raise ArchiveError(f"repo file given twice: {relative}")
        seen.add(relative)
        target = source / BASELINE_DIR_NAME / relative
        current = source
        for part in Path(BASELINE_DIR_NAME, relative).parts[:-1]:
            current = current / part
            if current.is_symlink() or (current.exists() and not current.is_dir()):
                raise ArchiveError(f"{current} is not a real folder, refused")
            if not os.path.lexists(current) and current not in new_folders:
                new_folders.append(current)
        previous = None
        if os.path.lexists(target):
            if not _regular_file(target):
                raise ArchiveError(f"baseline file {target} is not a regular file (symlink?), refused")
            if last_archive is None:
                raise ArchiveError(f"baseline file {target} exists and there is no earlier archive holding it, refused")
            previous = last_archive / BASELINE_DIR_NAME / relative
            if not _regular_file(previous):
                raise ArchiveError(
                    f"baseline file {target} is missing from {last_archive.name}, refused"
                )
            if previous.read_bytes() != target.read_bytes():
                raise ArchiveError(
                    f"baseline file {target} differs from {last_archive.name} (changed since the last archive), refused"
                )
        plan.append({"repo": repo_path, "target": target, "previous": previous})
    return plan, new_folders


def _write_baseline(source, plan, created, touched, replaced):
    for entry in plan:
        target = entry["target"]
        current = source
        touched.setdefault(current, os.stat(current))
        for part in target.relative_to(source).parts[:-1]:
            current = current / part
            if not os.path.lexists(current):
                current.mkdir()
                created.append(current)
            elif current.is_symlink() or not current.is_dir():
                raise ArchiveError(f"{current} is not a real folder, refused")
            elif current not in created:
                touched.setdefault(current, os.stat(current))
        if entry["previous"] is None:
            _write_new_file(target, entry["repo"].read_bytes(), stat.S_IMODE(os.stat(entry["repo"]).st_mode))
            created.append(target)
            shutil.copystat(entry["repo"], target)
        else:
            _copy_like_cp_p(entry["repo"], target)
            replaced.append(entry)


def _undo(created, touched, replaced):
    for entry in reversed(replaced):
        try:
            _copy_like_cp_p(entry["previous"], entry["target"])
        except OSError:
            pass
    for path in reversed(created):
        try:
            if path.is_dir() and not path.is_symlink():
                path.rmdir()
            else:
                path.unlink()
        except OSError:
            pass
    for folder, folder_stat in touched.items():
        try:
            os.utime(folder, ns=(folder_stat.st_atime_ns, folder_stat.st_mtime_ns))
        except OSError:
            pass


def _destination_taken(destination):
    return os.path.lexists(destination)


def default_root(agent):
    """Return the default session-files root for an agent.

    Args:
        agent: agent name, for example "chai".

    Returns:
        Path /oneDriveWorkDir/<agent>-session-files.
    """
    return SESSION_FILES_PARENT / f"{agent}-session-files"


def find_versions(archive_root, task):
    """Return the sorted (major, minor, patch) versions of a task.

    Only real folders named exactly <task>_v<int>.<int>.<int> count; files,
    symlinks and other names are ignored. A missing archive root gives [].
    """
    if not archive_root.is_dir():
        return []
    pattern = _version_pattern(task)
    versions = []
    for entry in archive_root.iterdir():
        match = pattern.match(entry.name)
        if match and entry.is_dir() and not entry.is_symlink():
            versions.append(tuple(int(part) for part in match.groups()))
    return sorted(versions)


def next_version(versions, bump):
    """Return the next version after the highest one.

    Args:
        versions: list of (major, minor, patch) tuples, possibly empty.
        bump: "major", "minor" or "patch"; may be None only when versions is empty.

    Returns:
        (major, minor, patch). With no versions this is (0, 0, 1).

    Raises:
        ArchiveError: a version exists and bump is missing or unknown.
    """
    if not versions:
        return FIRST_VERSION
    if bump is None:
        raise ArchiveError("--bump major|minor|patch is required when a version exists")
    return _bump(max(versions), bump)


def list_versions(agent, task, root=None, agents_dir=AGENTS_DIR):
    """Return the lines printed by --list (read only).

    Lines: the task folder, the highest version (or "none"), the next
    version for each bump, and where --repo-file copies would go.
    """
    _check_agent(agent, agents_dir)
    _check_task_name(task)
    root = Path(root) if root is not None else default_root(agent)
    folder = _task_folder(root, task)
    archive_root = _archive_root(root)
    versions = find_versions(archive_root, task)
    lines = [f"task folder: {folder}"]
    if not versions:
        lines.append("highest version: none")
        lines.append(f"next version: {task}_{_format_version(FIRST_VERSION)}")
    else:
        lines.append(f"highest version: {task}_{_format_version(max(versions))}")
        for bump in BUMPS:
            lines.append(f"next {bump}: {task}_{_format_version(_bump(max(versions), bump))}")
    lines.append(f"repo files (--repo-file) are copied first to: {folder / BASELINE_DIR_NAME}/<repo path>")
    return lines


def archive_task(
    agent,
    task,
    readme=None,
    readme_file=None,
    bump=None,
    excludes=(),
    root=None,
    dry_run=False,
    agents_dir=AGENTS_DIR,
    repo_files=(),
    repo_root=REPO_ROOT,
):
    """Copy repo files into <task>/baseline-files/, then the task folder to the archive.

    Args:
        agent: agent name; .github/agents/<agent>.agent.md must exist.
        task: task folder name under root (no "/" or "..").
        readme: README text (fewer than 100 words).
        readme_file: path of a file holding the README text instead.
        bump: "major", "minor" or "patch"; required when a version exists.
        excludes: glob patterns left out of the copy.
        root: session-files root; defaults to /oneDriveWorkDir/<agent>-session-files.
        dry_run: when True, nothing is written.
        agents_dir: folder holding the <agent>.agent.md files.
        repo_files: repo-relative paths of files copied to baseline-files/.
        repo_root: the repository the repo files come from.

    Returns:
        Output lines: "created: <path>" (or "would create: <path>") for the
        archive root (only when new), each baseline file and the destination;
        then "  <relative path>" for each entry of the destination; then a
        copy summary (not in a dry run).

    Raises:
        ArchiveError: invalid input, unsafe layout, existing destination or
        a failed copy. Everything this run created is removed on failure.
    """
    _check_agent(agent, agents_dir)
    _check_task_name(task)
    patterns = list(excludes)
    readme_text = _read_readme(readme, readme_file)
    root = Path(root) if root is not None else default_root(agent)
    source = _task_folder(root, task)
    archive_root = _archive_root(root)
    if os.path.lexists(source / README_NAME) and not _excluded(README_NAME, README_NAME, patterns):
        raise ArchiveError(
            f"{source / README_NAME} exists; add --exclude {README_NAME} or rename it"
        )
    versions = find_versions(archive_root, task)
    last_archive = archive_root / f"{task}_{_format_version(max(versions))}" if versions else None
    plan, new_folders = _baseline_plan(source, repo_root, repo_files, last_archive)

    version = next_version(versions, bump)
    destination = archive_root / f"{task}_{_format_version(version)}"
    if _destination_taken(destination):
        raise ArchiveError(f"destination already exists: {destination}")

    verb = "would create" if dry_run else "created"
    replace_verb = "would replace" if dry_run else "replaced"
    lines = []
    if not archive_root.exists():
        lines.append(f"{verb}: {archive_root}")
    lines += [f"{verb}: {folder}" for folder in new_folders]
    for entry in plan:
        if entry["previous"] is None:
            lines.append(f"{verb}: {entry['target']}")
        else:
            lines.append(f"{replace_verb}: {entry['target']} (same bytes kept in {entry['previous']})")
    lines.append(f"{verb}: {destination}")
    if dry_run:
        planned = set(_tree_entries(source, _ignore_function(source, patterns)))
        for entry in plan:
            relative = entry["target"].relative_to(source)
            for depth in range(1, len(relative.parts) + 1):
                planned.add(Path(*relative.parts[:depth]).as_posix())
        planned.add(README_NAME)
        return lines + [f"  {entry}" for entry in sorted(planned)]

    created = []
    touched = {}
    replaced = []
    try:
        try:
            archive_root.mkdir()
            created.append(archive_root)
        except FileExistsError:
            _archive_root(root)
        try:
            destination.mkdir()
        except FileExistsError as error:
            raise ArchiveError(f"destination already exists: {destination}") from error
        created.append(destination)
        _write_baseline(source, plan, created, touched, replaced)
        shutil.copytree(
            source,
            destination,
            symlinks=True,
            ignore=_ignore_function(source, patterns),
            dirs_exist_ok=True,
        )
        _write_new_file(destination / README_NAME, readme_text.encode("utf-8"))
        source_stat = source.stat()
        os.utime(destination, ns=(source_stat.st_atime_ns, source_stat.st_mtime_ns))
    except (OSError, ArchiveError) as error:
        if destination in created:
            shutil.rmtree(destination, ignore_errors=True)
            created.remove(destination)
        _undo(created, touched, replaced)
        if isinstance(error, ArchiveError):
            raise
        raise ArchiveError(f"copy failed: {error}") from error

    lines += [f"  {entry}" for entry in _tree_entries(destination)]
    files, folders, links = _count_tree(destination)
    lines.append(f"copied: {files} files, {folders} folders, {links} symlinks (README.md included)")
    return lines


def _parse_args(argv):
    parser = _OneLineParser(
        description="Copy --repo-file files to <task>/baseline-files/, then archive the task folder "
        "as _archive/<task>_v<x.y.z>/ (see module docstring)."
    )
    parser.add_argument("--agent", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--root", type=Path, help="session-files root (default /oneDriveWorkDir/<agent>-session-files)")
    parser.add_argument("--list", action="store_true", help="show versions and exit")
    parser.add_argument("--bump", choices=BUMPS)
    parser.add_argument("--readme")
    parser.add_argument("--readme-file", type=Path)
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    parser.add_argument(
        "--repo-file", action="append", default=[], metavar="PATH",
        help="repo file (relative to the repo root) copied to <task>/baseline-files/<PATH> first; repeatable",
    )
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv=None):
    """Run the command line; return the exit code."""
    arguments = _parse_args(argv)
    try:
        if arguments.list:
            lines = list_versions(arguments.agent, arguments.task, arguments.root)
        else:
            lines = archive_task(
                arguments.agent,
                arguments.task,
                readme=arguments.readme,
                readme_file=arguments.readme_file,
                bump=arguments.bump,
                excludes=arguments.exclude,
                root=arguments.root,
                dry_run=arguments.dry_run,
                repo_files=arguments.repo_file,
            )
    except (ArchiveError, OSError) as error:
        print(f"error: {str(error).splitlines()[0] if str(error) else type(error).__name__}", file=sys.stderr)
        return 1
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
