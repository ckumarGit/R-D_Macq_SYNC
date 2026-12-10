#!/usr/bin/env python3
"""Chai session start report: agents, test_tools sync, registry diff, skills.

One script for the Claude SessionStart hook and for the "reload from
test_tools" trigger (/reload-test-tools). By default it writes no file; the
only write anywhere is git fetch updating test_tools' own origin/master ref
(skip it with --no-fetch). It reports:

    (a) agents from .github/agents/*.agent.md (only name: and description:)
    (b) sync of /workspace/cgmalpha.test_tools against origin/master: a short
        "git fetch" (skipped with --no-fetch), then rev-parse and rev-list.
        A message only when behind, ahead or diverged, or when a check
        fails. It never pulls, rebases, checks out or resets.
    (c) registry diff against .github/common-knowledge/test-tools-registry/
        registry.json: new, changed (sha256 differs) and removed items
    (d) skills from .claude/skills/*/SKILL.md

Output: by default the documented SessionStart JSON
{"hookSpecificOutput": {"hookEventName": "SessionStart",
"additionalContext": "<report>"}}; with --text only the report text, so the
reload trigger shows exactly the hook's report. Exit 0 in report mode, also
when a check fails (fail open).

Writes (only when asked, after the user said yes):
    --update-registry          record new items (class unclassified) and new
                               hashes, drop removed items; classes unchanged
    --classify GLOB CLASS      set the class of registry items whose path
                               matches GLOB (fnmatch); commit-related items
                               stay "never"

Example:
    chai-session-start.py --text --no-fetch
    chai-session-start.py --classify 'docs/claude-*' ask-each-time
"""

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
TEST_TOOLS_ROOT = Path("/workspace/cgmalpha.test_tools")
REGISTRY_RELATIVE = Path(".github/common-knowledge/test-tools-registry/registry.json")
UPSTREAM = "origin/master"
FETCH_TIMEOUT_SECONDS = 10
GIT_TIMEOUT_SECONDS = 5
# All git calls of one report share this budget; the SessionStart hook timeout is 20 s.
GIT_TOTAL_SECONDS = 12
CLASSES = ("use-freely", "ask-each-time", "never", "unclassified")
UNCLASSIFIED = "unclassified"
NEVER = "never"
PURPOSE_MAX_CHARS = 120
NO_PURPOSE = "(no purpose line in file)"
PRUNED_DIR_NAMES = {".git", "__pycache__", "node_modules", ".venv", "venv"}
CLAUDE_RUNTIME_FOLDERS = (".claude/feedback", ".claude/telemetry")
TOP_LEVEL_FILES = ("SKILLS.md", "README_CLAUDE.md")
TOP_LEVEL_FOLDERS = ("skills",)
COMMIT_PATH_PATTERN = re.compile(r"commit|push|git[-_]hooks", re.IGNORECASE)
COMMIT_CONTENT_MARKERS = ("commit-commands", "git push origin feature/", "gh pr create")
SHIP_COMMAND_PATTERN = re.compile(r"(?<![\w/.-])/ship(?![\w-])")
STATE_WORDING = {"behind": "behind", "ahead": "ahead of", "diverged": "diverged from"}
UPDATE_HINT ="Update it yourself (for example rebase to `origin/master`) or reply to use the current version."


class RegistryError(Exception):
    """Raised when the registry cannot be read, classified or written."""


class _OneLineParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, f"error: {message}\n")


def _ascii_line(text, max_chars=PURPOSE_MAX_CHARS):
    flat = " ".join(text.encode("ascii", "ignore").decode("ascii").split())
    return flat[:max_chars] if max_chars else flat


def _read_text(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    fields = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, separator, value = line.partition(":")
        if separator and key.strip() and not key.startswith((" ", "\t")):
            fields[key.strip()] = value.strip().strip("'\"")
    return fields


def _first_heading(text):
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:]
    return ""


def _first_docstring_line(text):
    match = re.search(r'^[ \t]*[rRuU]?("""|\'\'\')\s*(.*?)\s*(?:\1|$)', text, re.MULTILINE | re.DOTALL)
    if not match:
        return ""
    for line in match.group(2).splitlines():
        if line.strip():
            return line.strip()
    return ""


def _first_shell_comment(text):
    for line in text.splitlines()[1:]:
        stripped = line.strip()
        if stripped.startswith("#") and stripped.strip("#").strip():
            return stripped.lstrip("#").strip()
        if stripped and not stripped.startswith("#"):
            break
    return ""


def _json_comment(text):
    try:
        loaded = json.loads(text)
    except ValueError:
        return ""
    if isinstance(loaded, dict):
        for key in ("_comment", "description"):
            if isinstance(loaded.get(key), str):
                return loaded[key]
    return ""


def _file_purpose(path):
    text = _read_text(path)
    suffix = path.suffix.lower()
    purpose = ""
    if suffix == ".md":
        purpose = _frontmatter(text).get("description") or _first_heading(text)
    elif suffix == ".py":
        purpose = _first_docstring_line(text)
    elif suffix == ".sh":
        purpose = _first_shell_comment(text)
    elif suffix == ".json":
        purpose = _json_comment(text)
    return _ascii_line(purpose) or NO_PURPOSE


def _folder_files(folder):
    files = []
    for current, dir_names, file_names in os.walk(folder):
        dir_names[:] = sorted(name for name in dir_names if name not in PRUNED_DIR_NAMES)
        for name in sorted(file_names):
            if not name.endswith(".pyc"):
                files.append(Path(current) / name)
    return files


def _entry_bytes(path):
    if path.is_symlink():
        return b"symlink:" + os.readlink(path).encode("utf-8", "surrogateescape")
    return path.read_bytes()


def _hash_file(path):
    return hashlib.sha256(_entry_bytes(path)).hexdigest()


def _hash_folder(folder):
    digest = hashlib.sha256()
    for path in _folder_files(folder):
        relative = path.relative_to(folder).as_posix().encode("utf-8", "surrogateescape")
        digest.update(relative + b"\0" + hashlib.sha256(_entry_bytes(path)).digest())
    return digest.hexdigest()


def _folder_text(folder):
    return "\n".join(_read_text(path) for path in _folder_files(folder) if not path.is_symlink())


def _folder_purpose_and_name(folder):
    skill_file = folder / "SKILL.md"
    if skill_file.is_file():
        fields = _frontmatter(_read_text(skill_file))
        return _ascii_line(fields.get("description", "")) or NO_PURPOSE, fields.get("name", "")
    readme = folder / "README.md"
    if readme.is_file():
        return _ascii_line(_first_heading(_read_text(readme))) or NO_PURPOSE, ""
    return "(folder; no README.md or SKILL.md)", ""


def _is_commit_related(relative_path, text):
    if COMMIT_PATH_PATTERN.search(relative_path):
        return True
    if any(marker in text for marker in COMMIT_CONTENT_MARKERS):
        return True
    return bool(SHIP_COMMAND_PATTERN.search(text))


def _run_git(repo, arguments, timeout):
    environment = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    try:
        process = subprocess.Popen(
            ["git", "-C", str(repo)] + arguments,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
        )
    except OSError as error:
        return 127, "", f"git not runnable: {error.strerror or error}"
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        return 124, "", f"timed out after {timeout} s"
    return process.returncode, stdout.decode("utf-8", "replace").strip(), stderr.decode("utf-8", "replace").strip()


def _first_line(text, default):
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return default


def _registry_path(repo_root):
    return Path(repo_root) / REGISTRY_RELATIVE


def _write_registry(path, registry):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(registry, indent=2, sort_keys=True) + "\n"
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, prefix=".registry.", suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(content)
        os.replace(temporary_path, path)
    except OSError as error:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise RegistryError(f"could not write registry: {error}") from error


def read_agents(repo_root):
    """Return [(name, description, file name)] from .github/agents/*.agent.md.

    Only the name: and description: frontmatter fields are read; the body is
    Copilot-only. A missing name falls back to the file name without
    ".agent.md".
    """
    agents = []
    for path in sorted((Path(repo_root) / ".github" / "agents").glob("*.agent.md")):
        fields = _frontmatter(_read_text(path))
        default_name = path.name[: -len(".agent.md")]
        agents.append((fields.get("name") or default_name, fields.get("description", ""), path.name))
    return agents


def agents_section(agents):
    """Return the agent lines for 0, 1 or 2+ agent files."""
    if not agents:
        return [
            "Agents: no .github/agents/*.agent.md file found. Report this to the user and ask which agent to use."
        ]
    if len(agents) == 1:
        return [f"Agent: {agents[0][0]} (only agent file; load it silently and say this line)"]
    lines = [f"Agents: {len(agents)} agent files found. Show this list and wait for the user to choose:"]
    for number, (name, description, _) in enumerate(agents, start=1):
        lines.append(f"  {number}. {name} - {_ascii_line(description, None)}")
    return lines


def read_skills(repo_root):
    """Return [(name, folder, description)] from .claude/skills/*/SKILL.md."""
    skills = []
    for path in sorted((Path(repo_root) / ".claude" / "skills").glob("*/SKILL.md")):
        fields = _frontmatter(_read_text(path))
        skills.append((fields.get("name") or path.parent.name, path.parent.name, fields.get("description", "")))
    return skills


def skills_section(skills):
    """Return the skills lines (generated from disk)."""
    if not skills:
        return ["Skills: none found in .claude/skills/*/SKILL.md."]
    lines = ["Skills (from .claude/skills/*/SKILL.md):"]
    for name, folder, description in skills:
        lines.append(f"  - {name} ({folder}): {_ascii_line(description, None)}")
    return lines


def sync_status(test_tools_root, fetch=True):
    """Compare test_tools HEAD with origin/master using read-only git calls.

    Args:
        test_tools_root: the test_tools checkout.
        fetch: run "git fetch --quiet origin master" first (10 s cap).

    All git calls share GIT_TOTAL_SECONDS (12 s); each call gets at most the
    time left, and a call with no time left is not started.

    Returns:
        dict with "state" (level, behind, ahead, diverged, unavailable),
        "branch", "head", "ahead", "behind", "fetch_error" and "error".
    """
    status = {"state": "unavailable", "branch": "", "head": "", "ahead": 0, "behind": 0, "fetch_error": "", "error": ""}
    root = Path(test_tools_root)
    if not (root / ".git").exists():
        status["error"] = f"{root} is not a git checkout"
        return status
    deadline = time.monotonic() + GIT_TOTAL_SECONDS

    def git(arguments, cap):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return 124, "", f"git time budget of {GIT_TOTAL_SECONDS} s used up"
        return _run_git(root, arguments, min(cap, remaining))

    if fetch:
        code, _, stderr = git(["fetch", "--quiet", "origin", "master"], FETCH_TIMEOUT_SECONDS)
        if code != 0:
            status["fetch_error"] = _first_line(stderr, f"exit {code}")
    code, branch, stderr = git(["rev-parse", "--abbrev-ref", "HEAD"], GIT_TIMEOUT_SECONDS)
    if code != 0:
        status["error"] = _first_line(stderr, f"rev-parse exit {code}")
        return status
    status["branch"] = branch
    _, status["head"], _ = git(["rev-parse", "--short", "HEAD"], GIT_TIMEOUT_SECONDS)
    code, counts, stderr = git(["rev-list", "--left-right", "--count", f"HEAD...{UPSTREAM}"], GIT_TIMEOUT_SECONDS)
    parts = counts.split()
    if code != 0 or len(parts) != 2:
        status["error"] = _first_line(stderr, f"rev-list exit {code}")
        return status
    status["ahead"], status["behind"] = int(parts[0]), int(parts[1])
    if status["ahead"] and status["behind"]:
        status["state"] = "diverged"
    elif status["ahead"]:
        status["state"] = "ahead"
    elif status["behind"]:
        status["state"] = "behind"
    else:
        status["state"] = "level"
    return status


def sync_section(status, test_tools_root):
    """Return sync lines; empty when level and the fetch worked."""
    lines = []
    if status["fetch_error"]:
        lines.append(
            f"test_tools: git fetch failed ({status['fetch_error']}); compared with the last fetched {UPSTREAM}."
        )
    if status["state"] == "unavailable":
        lines.append(f"test_tools sync check not available: {status['error']}")
    elif status["state"] != "level":
        lines.append(
            f"test_tools ({test_tools_root}) is {STATE_WORDING[status['state']]} {UPSTREAM}: branch {status['branch']}, "
            f"HEAD {status['head']}, ahead {status['ahead']}, behind {status['behind']}. {UPDATE_HINT}"
        )
    return lines


def scan_items(test_tools_root):
    """Return {relative path: item} for every registry item on disk.

    Include rules (paths relative to the test_tools root):
        1. every file named CLAUDE.md (pruned: .git, __pycache__,
           node_modules, .venv, venv; CLAUDE.md files inside a skill folder
           belong to that folder's entry)
        2. each folder .claude/skills/<name>/ (one folder entry)
        3. every other file under .claude/ except .claude/skills/,
           .claude/feedback/ and .claude/telemetry/
        4. .claude/feedback/ and .claude/telemetry/ (one folder entry each)
        5. SKILLS.md, README_CLAUDE.md (files) and skills/ (folder)
        6. docs/claude-*.md
    Folder hash: sha256 over sorted "<relative path>\\0<sha256 of content>"
    (*.pyc and pruned folders skipped). An item is a dict with name, type,
    purpose, sha256 and commit_related.
    """
    root = Path(test_tools_root)
    items = {}
    skills_dir = root / ".claude" / "skills"

    def add_file(path):
        relative = path.relative_to(root).as_posix()
        text = _read_text(path)
        name = _frontmatter(text).get("name") if path.suffix == ".md" else ""
        items[relative] = {
            "name": name or relative,
            "type": "file",
            "purpose": _file_purpose(path),
            "sha256": _hash_file(path),
            "commit_related": _is_commit_related(relative, text),
        }

    def add_folder(path):
        relative = path.relative_to(root).as_posix() + "/"
        purpose, name = _folder_purpose_and_name(path)
        items[relative] = {
            "name": name or relative,
            "type": "folder",
            "purpose": purpose,
            "sha256": _hash_folder(path),
            "commit_related": _is_commit_related(relative, _folder_text(path)),
        }

    for current, dir_names, file_names in os.walk(root):
        dir_names[:] = sorted(name for name in dir_names if name not in PRUNED_DIR_NAMES)
        current_path = Path(current)
        if current_path.parent == skills_dir:
            dir_names[:] = []
            continue
        if "CLAUDE.md" in file_names:
            add_file(current_path / "CLAUDE.md")

    if skills_dir.is_dir():
        for folder in sorted(skills_dir.iterdir()):
            if folder.is_dir() and not folder.is_symlink() and folder.name not in PRUNED_DIR_NAMES:
                add_folder(folder)

    claude_dir = root / ".claude"
    excluded_roots = [claude_dir / "skills"] + [root / folder for folder in CLAUDE_RUNTIME_FOLDERS]
    if claude_dir.is_dir():
        for path in _folder_files(claude_dir):
            if path.name == "CLAUDE.md" or any(path.is_relative_to(excluded) for excluded in excluded_roots):
                continue
            add_file(path)
    for folder in CLAUDE_RUNTIME_FOLDERS + TOP_LEVEL_FOLDERS:
        if (root / folder).is_dir():
            add_folder(root / folder)
    for name in TOP_LEVEL_FILES:
        if (root / name).is_file():
            add_file(root / name)
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        for path in sorted(docs_dir.glob("claude-*.md")):
            if path.is_file():
                add_file(path)
    return dict(sorted(items.items()))


def load_registry(path):
    """Return the registry dict, or an empty registry when the file is missing."""
    path = Path(path)
    if not path.exists():
        return {"source": str(TEST_TOOLS_ROOT), "items": {}}
    try:
        registry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RegistryError(f"cannot read registry {path}: {error}") from error
    if not isinstance(registry, dict) or not isinstance(registry.get("items"), dict):
        raise RegistryError(f"registry {path} has no 'items' object")
    return registry


def is_commit_related(path, entry, scanned_entry=None):
    """True when the stored flag, the path rule or the flag recomputed from disk says so."""
    from_disk = bool(scanned_entry and scanned_entry.get("commit_related"))
    return bool(entry.get("commit_related") or from_disk or COMMIT_PATH_PATTERN.search(path))


def effective_class(path, entry, scanned_entry=None):
    """Return the class that decides use: "never" for commit-related items.

    An item is commit-related when the stored flag, the path rule, or the
    flag recomputed from disk (scanned_entry, path and content) says so. The
    stored flag can only raise this, so a hand-edited "commit_related": false
    never unblocks an item.
    """
    if is_commit_related(path, entry, scanned_entry):
        return NEVER
    stored = entry.get("class", UNCLASSIFIED)
    return stored if stored in CLASSES else UNCLASSIFIED


def diff_registry(registry, scanned):
    """Return (new, changed, removed) sorted path lists.

    changed means the stored sha256 differs from the one on disk.
    """
    stored = registry["items"]
    new = sorted(set(scanned) - set(stored))
    removed = sorted(set(stored) - set(scanned))
    changed = sorted(path for path in set(scanned) & set(stored) if stored[path].get("sha256") != scanned[path]["sha256"])
    return new, changed, removed


def registry_section(registry, scanned, registry_path):
    """Return the registry lines: diff (or none) and class counts."""
    new, changed, removed = diff_registry(registry, scanned)
    lines = []
    if new or changed or removed:
        lines.append(f"Registry diff ({registry_path}): {len(new)} new, {len(changed)} changed, {len(removed)} removed.")
        for label, paths in (("new", new), ("changed", changed), ("removed", removed)):
            for path in paths:
                lines.append(f"  {label}: {path}")
        lines.append(
            "  Ask the user; after a yes run .github/scripts/chai-session-start.py --update-registry. "
            "New items are unclassified (blocked) until the user classifies them."
        )
    else:
        lines.append(f"Registry ({registry_path}): no new, changed or removed items.")
    counts = {name: 0 for name in CLASSES}
    for path, entry in registry["items"].items():
        counts[effective_class(path, entry, scanned.get(path))] += 1
    lines.append(
        f"  {len(registry['items'])} items: {counts['use-freely']} use-freely, {counts['ask-each-time']} ask-each-time, "
        f"{counts['never']} never (incl. commit-related), {counts['unclassified']} unclassified (blocked)."
    )
    return lines


def update_registry(registry_path, test_tools_root):
    """Record new items and changed hashes, drop removed items; keep classes.

    Returns the output lines. Writes the registry file only when something
    changed.
    """
    registry_path = Path(registry_path)
    registry = load_registry(registry_path)
    scanned = scan_items(test_tools_root)
    new, changed, removed = diff_registry(registry, scanned)
    if not (new or changed or removed):
        return [f"Registry unchanged: {registry_path}"]
    items = registry["items"]
    for path in removed:
        del items[path]
    for path in new + changed:
        entry = dict(scanned[path])
        entry["class"] = items.get(path, {}).get("class", UNCLASSIFIED)
        items[path] = entry
    registry["source"] = str(test_tools_root)
    registry["items"] = dict(sorted(items.items()))
    _write_registry(registry_path, registry)
    lines = [f"Registry updated: {registry_path}"]
    lines += [f"  new: {path}" for path in new]
    lines += [f"  changed: {path}" for path in changed]
    lines += [f"  removed: {path}" for path in removed]
    return lines


def classify(registry_path, pattern, new_class, test_tools_root=TEST_TOOLS_ROOT):
    """Set the class of items whose path matches pattern (fnmatch).

    Commit-related items cannot leave "never"; they are listed as skipped.
    The commit-related check is recomputed from test_tools on disk (path and
    content), so a hand-edited registry flag cannot unblock an item.

    Raises:
        RegistryError: unknown class, no registry, no matching item, or
        test_tools missing (the check cannot be recomputed).
    """
    if new_class not in CLASSES:
        raise RegistryError(f"unknown class {new_class!r}; use one of {', '.join(CLASSES)}")
    registry_path = Path(registry_path)
    if not registry_path.exists():
        raise RegistryError(f"registry not found: {registry_path}")
    registry = load_registry(registry_path)
    matched = [path for path in registry["items"] if fnmatch.fnmatchcase(path, pattern)]
    if not matched:
        raise RegistryError(f"no registry item matches {pattern!r}")
    if not Path(test_tools_root).is_dir():
        raise RegistryError(f"{test_tools_root} not found; cannot recheck commit-related items")
    scanned = scan_items(test_tools_root)
    lines = []
    for path in matched:
        entry = registry["items"][path]
        if new_class != NEVER and is_commit_related(path, entry, scanned.get(path)):
            lines.append(f"  skipped (commit-related, forced never): {path}")
            continue
        entry["class"] = new_class
        lines.append(f"  {new_class}: {path}")
    _write_registry(registry_path, registry)
    return [f"Registry classified: {registry_path}"] + lines


def build_report(repo_root, test_tools_root, registry_path, fetch=True):
    """Return the full report text (sections a-d). Never raises."""
    sections = []
    try:
        sections.append(agents_section(read_agents(repo_root)))
    except OSError as error:
        sections.append([f"Agents not available: {error}"])
    try:
        sync_lines = sync_section(sync_status(test_tools_root, fetch), test_tools_root)
    except (OSError, ValueError) as error:
        sync_lines = [f"test_tools sync check not available: {error}"]
    if sync_lines:
        sections.append(sync_lines)
    try:
        if not Path(test_tools_root).is_dir():
            raise RegistryError(f"{test_tools_root} not found")
        display_path = Path(registry_path)
        if display_path.is_relative_to(repo_root):
            display_path = display_path.relative_to(repo_root)
        sections.append(registry_section(load_registry(registry_path), scan_items(test_tools_root), display_path))
    except (RegistryError, OSError) as error:
        sections.append([f"Registry not available: {error}"])
    try:
        sections.append(skills_section(read_skills(repo_root)))
    except OSError as error:
        sections.append([f"Skills not available: {error}"])
    header = "Chai session start report (.github/scripts/chai-session-start.py)"
    return "\n\n".join([header] + ["\n".join(lines) for lines in sections]) + "\n"


def hook_json(report):
    """Return the SessionStart hook JSON for a report."""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": report}})


def _parse_args(argv):
    parser = _OneLineParser(description="Chai session start report (see module docstring).")
    parser.add_argument("--text", action="store_true", help="print the report text instead of hook JSON")
    parser.add_argument("--no-fetch", action="store_true", help="skip git fetch; compare with the local origin/master")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--test-tools", type=Path, default=TEST_TOOLS_ROOT)
    parser.add_argument("--registry", type=Path, help="registry.json (default: under --repo-root)")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--update-registry", action="store_true")
    action.add_argument("--classify", nargs=2, metavar=("GLOB", "CLASS"))
    return parser.parse_args(argv)


def main(argv=None):
    """Run the command line; return the exit code."""
    arguments = _parse_args(argv)
    registry_path = arguments.registry or _registry_path(arguments.repo_root)
    if arguments.update_registry or arguments.classify:
        try:
            if arguments.update_registry:
                lines = update_registry(registry_path, arguments.test_tools)
            else:
                lines = classify(registry_path, *arguments.classify, test_tools_root=arguments.test_tools)
        except (RegistryError, OSError) as error:
            print(f"error: {_first_line(str(error), type(error).__name__)}", file=sys.stderr)
            return 1
        print("\n".join(lines))
        return 0
    try:
        report = build_report(arguments.repo_root, arguments.test_tools, registry_path, fetch=not arguments.no_fetch)
    except Exception as error:  # fail open: the session must start even if the report breaks
        report = f"Chai session start report failed: {type(error).__name__}: {_first_line(str(error), '')}\n"
    print(report if arguments.text else hook_json(report), end="" if arguments.text else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
