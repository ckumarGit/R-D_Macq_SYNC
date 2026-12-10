#!/usr/bin/env python3
"""Read-only drift check for agent Chai, run before an uplift (phase 0).

It writes no file (bytecode writing is switched off; the only write anywhere
is git fetch updating test_tools' own origin/master ref, skipped with
--no-fetch) and prints a concise report. Exit 0 when nothing drifted, 1 when
at least one finding exists, 2 when the script itself cannot run.

Checks:
    (a) links: markdown links in CLAUDE.md, .github/copilot-instructions.md and
        .github/common-knowledge/**/*.md that point to a missing local file.
        Fenced code blocks and inline code are not links and are skipped;
        http(s), mailto and #anchor targets are skipped.
    (b) removed wording: every phrase of scripts/removed-wording.txt must not
        appear in CLAUDE.md, .github/common-knowledge or .claude (text files:
        .md .txt .json .py .sh .yaml .yml; .claude/settings.local.json and
        __pycache__ are skipped). The only exemption is a line of
        scripts/drift-allowlist.txt: "<repo-relative path> | <phrase> |
        <reason>". The reason is required, the path must exist, the phrase
        must be listed in removed-wording.txt, and an entry that matches
        nothing is itself a finding. The two data files are not scanned.
    (c) skills: for each .claude/skills/<dir>/SKILL.md the directory suffix
        -v<MAJOR>.<MINOR>, the version: field and the description tag
        [v<MAJOR>.<MINOR>] must agree (skill-development.md R-01, R-02).
    (d) test_tools: sync state through chai-session-start.py sync_status (any
        state but level, a failed fetch or an unavailable check is a finding)
        and the registry diff through its scan_items, load_registry and
        diff_registry (new, changed and removed are findings). Class counts
        and the unclassified count are information, not findings.
    (e) index coverage: every .md in .github/common-knowledge must be reached
        from INDEX.md. Index files (INDEX*.md, README.md) pass on every .md
        file they link, quote in backticks or name; a folder reference
        reaches that folder's index files. Other files pass on nothing.

Example:
    python3 -I -B chai-drift-check.py --no-fetch --limit 10
"""

import argparse
import importlib.util
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote


sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[3]
SESSION_START_RELATIVE = Path(".github/scripts/chai-session-start.py")
CK_RELATIVE = Path(".github/common-knowledge")
PHRASES_FILE = SCRIPT_DIR / "removed-wording.txt"
ALLOWLIST_FILE = SCRIPT_DIR / "drift-allowlist.txt"
DEFAULT_LIMIT = 15
TEXT_SUFFIXES = {".md", ".txt", ".json", ".py", ".sh", ".yaml", ".yml"}
SKIPPED_DIR_NAMES = {"__pycache__"}
SKIPPED_FILE_NAMES = {"settings.local.json"}
INDEX_FILE_NAMES = ("INDEX.md", "README.md", "INDEX-of-rules.md")
FENCE_PATTERN = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_PATTERN = re.compile(r"`[^`\n]*`")
LINK_PATTERN = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
BACKTICK_PATTERN = re.compile(r"`([^`\n]+)`")
BARE_MARKDOWN_PATTERN = re.compile(r"(?<![\w/.-])[\w./-]+\.md\b")
SCHEME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
LINE_SUFFIX_PATTERN = re.compile(r":\d+(-\d+)?$")
SKILL_DIR_PATTERN = re.compile(r"^(?P<slug>.+)-v(?P<version>\d+\.\d+)$")
DESCRIPTION_TAG_PATTERN = re.compile(r"^\[v(?P<version>\d+\.\d+)\]")


def load_session_module(repo_root):
    """Import chai-session-start.py from the repository and return the module."""
    path = Path(repo_root) / SESSION_START_RELATIVE
    spec = importlib.util.spec_from_file_location("chai_session_start", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_text(path):
    return path.read_text(encoding="utf-8", errors="replace")


def _relative(path, repo_root):
    return path.relative_to(repo_root).as_posix()


def _markdown_link_lines(text):
    """Yield (line number, line) for lines outside fenced code, inline code removed."""
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if FENCE_PATTERN.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield number, INLINE_CODE_PATTERN.sub("", line)


def _link_files(repo_root):
    root = Path(repo_root)
    files = [root / "CLAUDE.md", root / ".github" / "copilot-instructions.md"]
    files.extend(sorted((root / CK_RELATIVE).rglob("*.md")))
    return files


def check_links(repo_root):
    """Return findings for markdown links that point to a missing local file."""
    findings = []
    for path in _link_files(repo_root):
        relative = _relative(path, repo_root)
        if not path.is_file():
            findings.append(f"{relative}: file is missing")
            continue
        for number, line in _markdown_link_lines(_read_text(path)):
            for target in LINK_PATTERN.findall(line):
                target = unquote(target.strip("<>"))
                local = target.split("#", 1)[0].split("?", 1)[0]
                if not local or SCHEME_PATTERN.match(local):
                    continue
                if not (path.parent / local).exists():
                    findings.append(f"{relative}:{number}: broken link -> {target}")
    return findings


def load_phrases(phrases_file):
    """Return the removed phrases, one per non-comment line."""
    lines = _read_text(Path(phrases_file)).splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def load_allowlist(allowlist_file, phrases, repo_root):
    """Return ({(path, phrase): reason}, findings) from the allowlist file."""
    entries = {}
    findings = []
    name = Path(allowlist_file).name
    for number, raw in enumerate(_read_text(Path(allowlist_file)).splitlines(), start=1):
        if not raw.strip() or raw.startswith("#"):
            continue
        fields = [field.strip() for field in raw.split(" | ", 2)]
        where = f"{name}:{number}"
        if len(fields) != 3 or not all(fields):
            findings.append(f"{where}: entry needs '<path> | <phrase> | <reason>' with all three fields")
        elif fields[1] not in phrases:
            findings.append(f"{where}: phrase is not listed in the removed-wording file: {fields[1]}")
        elif not (Path(repo_root) / fields[0]).is_file():
            findings.append(f"{where}: path does not exist: {fields[0]}")
        else:
            entries[(fields[0], fields[1])] = fields[2]
    return entries, findings


def _wording_files(repo_root, skipped_paths):
    root = Path(repo_root)
    candidates = [root / "CLAUDE.md"]
    for folder in (root / CK_RELATIVE, root / ".claude"):
        for current, dir_names, file_names in os.walk(folder):
            dir_names[:] = sorted(name for name in dir_names if name not in SKIPPED_DIR_NAMES)
            candidates.extend(Path(current) / name for name in sorted(file_names))
    for path in candidates:
        if path.suffix in TEXT_SUFFIXES and path.name not in SKIPPED_FILE_NAMES and path.is_file():
            if path.resolve() not in skipped_paths:
                yield path


def check_removed_wording(repo_root, phrases_file=None, allowlist_file=None):
    """Return findings for removed phrases outside the allowlist (defaults: the skill's data files)."""
    phrases_file = phrases_file or PHRASES_FILE
    allowlist_file = allowlist_file or ALLOWLIST_FILE
    phrases = load_phrases(phrases_file)
    entries, findings = load_allowlist(allowlist_file, phrases, repo_root)
    skipped_paths = {Path(phrases_file).resolve(), Path(allowlist_file).resolve()}
    used = set()
    for path in _wording_files(repo_root, skipped_paths):
        relative = _relative(path, repo_root)
        for number, line in enumerate(_read_text(path).splitlines(), start=1):
            for phrase in phrases:
                if phrase not in line:
                    continue
                if (relative, phrase) in entries:
                    used.add((relative, phrase))
                else:
                    findings.append(f"{relative}:{number}: removed wording: {phrase}")
    for relative, phrase in sorted(set(entries) - used):
        findings.append(f"allowlist entry matches nothing: {relative} | {phrase}")
    return findings


def check_skills(repo_root, session):
    """Return findings for skills whose directory, version: and description tag disagree."""
    findings = []
    skills_dir = Path(repo_root) / ".claude" / "skills"
    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):
        folder = skill_file.parent.name
        fields = session._frontmatter(_read_text(skill_file))
        dir_match = SKILL_DIR_PATTERN.match(folder)
        tag_match = DESCRIPTION_TAG_PATTERN.match(fields.get("description", ""))
        found = {
            "dir": dir_match.group("version") if dir_match else None,
            "version": fields.get("version") or None,
            "tag": tag_match.group("version") if tag_match else None,
        }
        if None in found.values() or len(set(found.values())) != 1:
            shown = ", ".join(f"{key}={value or 'missing'}" for key, value in found.items())
            findings.append(f"{folder}: version places disagree (skill-development R-02): {shown}")
    return findings


def check_test_tools(repo_root, test_tools_root, session, fetch):
    """Return (findings, info lines) for test_tools sync and the registry diff."""
    findings = []
    info = []
    status = session.sync_status(test_tools_root, fetch)
    if status["fetch_error"]:
        findings.append(f"test_tools git fetch failed: {status['fetch_error']}")
    if status["state"] == "unavailable":
        findings.append(f"test_tools sync check not available: {status['error']}")
    elif status["state"] != "level":
        findings.append(
            f"test_tools is {status['state']} {session.UPSTREAM}: branch {status['branch']}, "
            f"HEAD {status['head']}, ahead {status['ahead']}, behind {status['behind']}"
        )
    else:
        info.append(f"test_tools level with {session.UPSTREAM} (branch {status['branch']}, HEAD {status['head']})")
    registry_path = Path(repo_root) / session.REGISTRY_RELATIVE
    try:
        if not Path(test_tools_root).is_dir():
            raise session.RegistryError(f"{test_tools_root} not found")
        registry = session.load_registry(registry_path)
        scanned = session.scan_items(test_tools_root)
    except (session.RegistryError, OSError) as error:
        findings.append(f"registry check not available: {error}")
        return findings, info
    new, changed, removed = session.diff_registry(registry, scanned)
    for label, paths in (("new", new), ("changed", changed), ("removed", removed)):
        findings.extend(f"registry {label}: {path}" for path in paths)
    counts = {name: 0 for name in session.CLASSES}
    for path, entry in registry["items"].items():
        counts[session.effective_class(path, entry, scanned.get(path))] += 1
    info.append(
        f"registry: {len(new)} new, {len(changed)} changed, {len(removed)} removed; "
        + ", ".join(f"{counts[name]} {name}" for name in session.CLASSES)
    )
    return findings, info


def _is_index_file(path):
    return path.name in INDEX_FILE_NAMES or (path.name.startswith("INDEX") and path.suffix == ".md")


def _reference_tokens(text):
    tokens = [target.strip("<>") for target in LINK_PATTERN.findall(text)]
    tokens.extend(BACKTICK_PATTERN.findall(text))
    tokens.extend(BARE_MARKDOWN_PATTERN.findall(text))
    return tokens


def _referenced_documents(path, ck_root, repo_root):
    reached = set()
    for token in _reference_tokens(_read_text(path)):
        cleaned = LINE_SUFFIX_PATTERN.sub("", unquote(token.strip()).split("#", 1)[0])
        if not cleaned or SCHEME_PATTERN.match(cleaned) or re.search(r"[\s*<>]", cleaned):
            continue
        for base in (path.parent, ck_root, repo_root):
            candidate = Path(os.path.normpath(base / cleaned))
            if not candidate.is_relative_to(ck_root):
                continue
            if candidate.is_file() and candidate.suffix == ".md":
                reached.add(candidate)
                break
            if candidate.is_dir():
                reached.update(candidate / name for name in INDEX_FILE_NAMES if (candidate / name).is_file())
                break
    return reached


def check_index_coverage(repo_root):
    """Return findings for common-knowledge .md files not reachable from INDEX.md."""
    repo_root = Path(repo_root)
    ck_root = repo_root / CK_RELATIVE
    start = ck_root / "INDEX.md"
    if not start.is_file():
        return [f"{_relative(start, repo_root)}: file is missing"]
    reached = {start}
    queue = [start]
    while queue:
        current = queue.pop()
        if not _is_index_file(current):
            continue
        for document in _referenced_documents(current, ck_root, repo_root):
            if document not in reached:
                reached.add(document)
                queue.append(document)
    every_file = set(ck_root.rglob("*.md"))
    return [f"{_relative(path, repo_root)}: not reachable from INDEX.md" for path in sorted(every_file - reached)]


def build_report(repo_root, test_tools_root, fetch, limit, phrases_file=None, allowlist_file=None):
    """Run all checks; return (report text, total finding count)."""
    session = load_session_module(repo_root)
    tools_findings, info = check_test_tools(repo_root, test_tools_root, session, fetch)
    results = [
        ("a links", check_links(repo_root)),
        ("b removed wording", check_removed_wording(repo_root, phrases_file, allowlist_file)),
        ("c skills", check_skills(repo_root, session)),
        ("d test_tools", tools_findings),
        ("e index coverage", check_index_coverage(repo_root)),
    ]
    lines = [f"chai-drift-check: {repo_root}"]
    total = 0
    for title, findings in results:
        total += len(findings)
        lines.append(f"[{title}] {len(findings)} finding(s)" if findings else f"[{title}] ok")
        shown = findings if limit == 0 else findings[:limit]
        lines.extend(f"  {finding}" for finding in shown)
        if len(shown) < len(findings):
            lines.append(f"  ... {len(findings) - len(shown)} more (use --limit 0 to show all)")
        if title == "d test_tools":
            lines.extend(f"  info: {line}" for line in info)
    lines.append(f"Result: {'DRIFT, ' + str(total) + ' finding(s)' if total else 'CLEAN'}")
    return "\n".join(lines) + "\n", total


def _parse_args(argv):
    parser = argparse.ArgumentParser(description="Read-only drift check for agent Chai (see module docstring).")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--test-tools", type=Path, default=None, help="test_tools checkout (default: the session start script's)")
    parser.add_argument("--no-fetch", action="store_true", help="skip git fetch; compare with the local origin/master")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="findings shown per check; 0 shows all")
    return parser.parse_args(argv)


def main(argv=None):
    """Run the command line; return the exit code (0 clean, 1 drift, 2 cannot run)."""
    arguments = _parse_args(argv)
    try:
        test_tools_root = arguments.test_tools or load_session_module(arguments.repo_root).TEST_TOOLS_ROOT
        report, total = build_report(arguments.repo_root, test_tools_root, not arguments.no_fetch, arguments.limit)
    except (OSError, ValueError, AttributeError) as error:
        print(f"error: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    print(report, end="")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
