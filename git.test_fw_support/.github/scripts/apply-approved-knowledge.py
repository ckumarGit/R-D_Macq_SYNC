#!/usr/bin/env python3
"""Preview and apply user-approved knowledge items to shared agent knowledge.

The train-agent skill (Claude and GPT) writes a proposal JSON file. This helper
turns it into exact file changes in two steps:

- ``--dry-run PROPOSAL`` builds every item in memory, prints one unified diff per
  item with its diff hash, and saves ``<proposal>.plan.json`` with the hash of
  each target file and of each item diff. Nothing else is written.
- ``--apply PROPOSAL --ids 1,3`` rebuilds only the approved items, refuses to
  write if a target file or an approved diff changed since the dry run, writes
  each file atomically, then runs ``validate-common-knowledge.py``.

Allowed targets: ``.github/common-knowledge/**.md`` and
``_brain/learnings-from-ticket-n-tasks/**.md`` (``ticket_learning`` items with a
matching ``--ticket`` only).

Exit codes: 0 ok, 1 bad input or validation failure, 2 stale proposal.

Example:
    python3 .github/scripts/apply-approved-knowledge.py --dry-run /tmp/train-agent/proposal.json
    python3 .github/scripts/apply-approved-knowledge.py --apply /tmp/train-agent/proposal.json --ids 1,3
"""

import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
SHARED_PREFIX = ".github/common-knowledge/"
TICKET_PREFIX = "_brain/learnings-from-ticket-n-tasks/"
KINDS = frozenset(
    {"access_fact", "system_fact", "recipe", "gap_rule", "ticket_learning", "index_link"}
)
OPS = frozenset({"create_file", "append_under_heading", "append_line", "replace_text"})
REQUIRED_TEXT_FIELDS = ("kind", "target", "op", "text", "why", "evidence")
SECRET_FIELDS = ("text", "why", "evidence", "heading", "old")
SECRET_PATTERNS = (
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)(password|passwd|secret|token)\s*[=:]\s*\S+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)
HEADING_PATTERN = re.compile(r"^(#{1,6}) \S")
# Escape codes and carriage returns can hide text from the user reading the dry-run diff.
CONTROL_PATTERN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
TICKET_PATTERN = re.compile(r"[A-Z][A-Z0-9]+-[0-9]+")
VALIDATOR_RELATIVE = Path(".github/scripts/validate-common-knowledge.py")
VALIDATOR_TIMEOUT_SECONDS = 30


class KnowledgeError(Exception):
    """Raised for an invalid proposal, a refused target, or a failed check."""


class StaleProposalError(KnowledgeError):
    """Raised when a target file or an approved diff changed since the dry run."""


def _sha(text):
    return "absent" if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()


def _ensure_newline(text):
    return text if text.endswith("\n") else text + "\n"


def _read(root, relative):
    path = root / relative
    return path.read_text(encoding="utf-8") if path.is_file() else None


def _validate_item(item):
    if not isinstance(item, dict) or type(item.get("id")) is not int:
        raise KnowledgeError("every item needs an integer 'id'")
    item_id = item["id"]
    for field in REQUIRED_TEXT_FIELDS:
        if not isinstance(item.get(field), str) or not item[field].strip():
            raise KnowledgeError(f"item {item_id}: missing or empty field '{field}'")
    if item["kind"] not in KINDS:
        raise KnowledgeError(f"item {item_id}: unknown kind '{item['kind']}'")
    if item["op"] not in OPS:
        raise KnowledgeError(f"item {item_id}: unknown op '{item['op']}'")
    heading = item.get("heading")
    if item["op"] == "append_under_heading" and not (
        isinstance(heading, str) and HEADING_PATTERN.match(heading)
    ):
        raise KnowledgeError(f"item {item_id}: append_under_heading needs a Markdown 'heading'")
    old = item.get("old")
    if item["op"] == "replace_text" and not (isinstance(old, str) and old):
        raise KnowledgeError(f"item {item_id}: replace_text needs 'old'")
    for field in SECRET_FIELDS:
        field_text = item.get(field)
        if not isinstance(field_text, str):
            continue
        if any(p.search(field_text) for p in SECRET_PATTERNS):
            raise KnowledgeError(f"item {item_id}: '{field}' matches a secret pattern")
        if CONTROL_PATTERN.search(field_text):
            raise KnowledgeError(f"item {item_id}: '{field}' contains a control character")


def _resolve_target(root, item, ticket):
    item_id = item["id"]
    requested = Path(item["target"])
    if requested.is_absolute():
        raise KnowledgeError(f"item {item_id}: target must be relative to the workspace root")
    if requested.suffix != ".md":
        raise KnowledgeError(f"item {item_id}: target must be a .md file")
    try:
        relative = (root / requested).resolve().relative_to(root).as_posix()
    except ValueError:
        raise KnowledgeError(f"item {item_id}: target resolves outside the workspace") from None
    if item["kind"] == "ticket_learning":
        if not ticket:
            raise KnowledgeError(f"item {item_id}: ticket_learning needs --ticket")
        folder = relative[len(TICKET_PREFIX):].split("/", 1)[0]
        if not relative.startswith(TICKET_PREFIX) or not folder.startswith(f"{ticket}_"):
            raise KnowledgeError(
                f"item {item_id}: ticket_learning target must be in a "
                f"{TICKET_PREFIX}{ticket}_<name>/ folder"
            )
        return relative
    if relative.startswith(SHARED_PREFIX):
        return relative
    raise KnowledgeError(f"item {item_id}: '{relative}' is not an allowed knowledge file")


def _heading_positions(lines):
    positions = []
    in_fence = False
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence:
            match = HEADING_PATTERN.match(line)
            if match:
                positions.append((index, len(match.group(1)), line.rstrip()))
    return positions


def _append_under_heading(content, item):
    heading = item["heading"].rstrip()
    level = len(heading) - len(heading.lstrip("#"))
    text = _ensure_newline(item["text"])
    lines = content.splitlines(keepends=True)
    positions = _heading_positions(lines)
    starts = [index for index, _, line in positions if line == heading]
    if len(starts) > 1:
        raise KnowledgeError(f"item {item['id']}: heading '{heading}' appears {len(starts)} times")
    if not starts:
        prefix = _ensure_newline(content) + "\n" if content.strip() else ""
        return prefix + heading + "\n\n" + text
    start = starts[0]
    end = next(
        (index for index, heading_level, _ in positions if index > start and heading_level <= level),
        len(lines),
    )
    insert_at = end
    while insert_at > start + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1
    if not lines[insert_at - 1].endswith("\n"):
        lines[insert_at - 1] += "\n"
    if insert_at == start + 1:
        text = "\n" + text
    if insert_at < len(lines) and lines[insert_at].strip():
        text += "\n"
    return "".join(lines[:insert_at] + [text] + lines[insert_at:])


def _apply_op(content, item):
    op = item["op"]
    if op == "create_file":
        if content is not None:
            raise KnowledgeError(f"item {item['id']}: create_file target already exists")
        return _ensure_newline(item["text"])
    if content is None:
        raise KnowledgeError(f"item {item['id']}: target does not exist; use create_file")
    if op == "append_line":
        return (_ensure_newline(content) if content else "") + _ensure_newline(item["text"])
    if op == "replace_text":
        matches = content.count(item["old"])
        if matches != 1:
            raise KnowledgeError(f"item {item['id']}: 'old' matches {matches} times, expected 1")
        return content.replace(item["old"], item["text"], 1)
    return _append_under_heading(content, item)


def _diff(relative, before, after):
    lines = difflib.unified_diff(
        (before or "").splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile="/dev/null" if before is None else f"a/{relative}",
        tofile=f"b/{relative}",
    )
    return "".join(
        line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
        for line in lines
    )


def _plan_path(proposal_path):
    return Path(proposal_path).with_suffix(".plan.json")


def _write_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temp_name = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_name, mode)
        os.replace(temp_name, path)
        temp_name = None
    finally:
        if temp_name is not None:
            Path(temp_name).unlink(missing_ok=True)


def _run_validator(root, relative):
    payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(root / relative)}})
    process = subprocess.Popen(
        [sys.executable, str(root / VALIDATOR_RELATIVE)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        stdout, stderr = process.communicate(payload, timeout=VALIDATOR_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        raise KnowledgeError("validator timed out; files were written, re-check them") from None
    if process.returncode != 0:
        raise KnowledgeError(f"validator exited {process.returncode}: {stderr.strip()}")
    if stdout.strip():
        try:
            message = json.loads(stdout).get("systemMessage", stdout.strip())
        except json.JSONDecodeError:
            message = stdout.strip()
        raise KnowledgeError(f"{message}; files were written, fix them and re-check")


def _parse_ids(text):
    try:
        return [int(part) for part in text.split(",") if part.strip()]
    except ValueError:
        raise KnowledgeError(f"--ids must be numbers separated by commas, got '{text}'") from None


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise KnowledgeError(message)


def _build_parser():
    parser = _Parser(description="Preview and apply approved knowledge items.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", metavar="PROPOSAL", help="print diffs and save the plan")
    mode.add_argument("--apply", metavar="PROPOSAL", help="write the approved items")
    parser.add_argument("--ids", help="approved item ids, for example 1,3")
    parser.add_argument("--ticket", help="ticket id, for example CGMDATAP-6131")
    return parser


def load_proposal(proposal_path):
    """Read and check a proposal file.

    Args:
        proposal_path: Path to JSON shaped ``{"items": [item, ...]}``.

    Returns:
        The list of item dicts, in proposal order.

    Raises:
        KnowledgeError: unreadable JSON, empty items, a bad item, or duplicate ids.
    """
    try:
        proposal = json.loads(Path(proposal_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise KnowledgeError(f"cannot read proposal: {error}") from None
    items = proposal.get("items") if isinstance(proposal, dict) else None
    if not isinstance(items, list) or not items:
        raise KnowledgeError("proposal needs a non-empty 'items' list")
    seen = set()
    for item in items:
        _validate_item(item)
        if item["id"] in seen:
            raise KnowledgeError(f"duplicate item id {item['id']}")
        seen.add(item["id"])
    return items


def build_changes(root, items, ticket=None):
    """Apply items in order to in-memory copies of their target files.

    Every item is checked and every target resolved before any op runs, so a bad
    item rejects the whole set. Nothing is written to disk.

    Args:
        root: Workspace root directory.
        items: Item dicts (see ``load_proposal``).
        ticket: Ticket id such as ``CGMDATAP-6131``; required for ticket_learning.

    Returns:
        (changes, base, final): changes is one dict per item with id, kind, op,
        target, why, evidence, diff and diff_hash; base maps each target to the
        sha256 of its disk content (or "absent"); final maps each target to its
        new content.

    Raises:
        KnowledgeError: a bad item, a refused target, or an op that cannot apply.
    """
    root = Path(root).resolve()
    if ticket is not None and not TICKET_PATTERN.fullmatch(ticket):
        raise KnowledgeError(f"--ticket must look like CGMDATAP-6131, got '{ticket}'")
    for item in items:
        _validate_item(item)
    targets = [(item, _resolve_target(root, item, ticket)) for item in items]
    current = {}
    base = {}
    changes = []
    for item, relative in targets:
        if relative not in current:
            current[relative] = _read(root, relative)
            base[relative] = _sha(current[relative])
        before = current[relative]
        after = _apply_op(before, item)
        current[relative] = after
        diff = _diff(relative, before, after)
        changes.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "op": item["op"],
                "target": relative,
                "why": item["why"],
                "evidence": item["evidence"],
                "diff": diff,
                "diff_hash": _sha(diff),
            }
        )
    return changes, base, current


def dry_run(proposal_path, root=WORKSPACE_ROOT, ticket=None):
    """Build every item in memory, save the plan, and return the preview text.

    Args:
        proposal_path: Proposal JSON path.
        root: Workspace root directory.
        ticket: Ticket id for ticket_learning items.

    Returns:
        One block per item (header, why, evidence, diff hash, unified diff),
        ending with the saved plan path. Only ``<proposal>.plan.json`` is written.

    Raises:
        KnowledgeError: see ``load_proposal`` and ``build_changes``.
    """
    items = load_proposal(proposal_path)
    changes, base, _ = build_changes(root, items, ticket)
    plan_path = _plan_path(proposal_path)
    plan = {
        "ticket": ticket,
        "base": base,
        "items": {str(change["id"]): change["diff_hash"] for change in changes},
    }
    plan_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    blocks = []
    for change in changes:
        blocks.append(
            f"[{change['id']}] {change['kind']} -> {change['target']} ({change['op']})\n"
            f"    why: {change['why']}\n"
            f"    evidence: {change['evidence']}\n"
            f"    diff_hash: {change['diff_hash'][:12]}\n"
            f"{change['diff']}"
        )
    blocks.append(f"Plan saved: {plan_path}")
    return "\n".join(blocks)


def apply_approved(proposal_path, ids, root=WORKSPACE_ROOT, ticket=None):
    """Write only the approved items, exactly as shown by the dry run.

    Args:
        proposal_path: Proposal JSON path; its plan file must exist.
        ids: Approved item ids.
        root: Workspace root directory.
        ticket: Must equal the ticket used for the dry run.

    Returns:
        Sorted relative paths that were written.

    Raises:
        StaleProposalError: a target changed since the dry run, or an approved
            diff differs because it shares a file with an item not approved.
        KnowledgeError: no plan, bad ids, ticket mismatch, or validator errors
            (files are already written in that last case).
    """
    root = Path(root).resolve()
    plan_path = _plan_path(proposal_path)
    if not plan_path.is_file():
        raise KnowledgeError(f"no plan at {plan_path}; run --dry-run first")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("ticket") != ticket:
        raise KnowledgeError(f"--ticket {ticket} differs from the dry run ({plan.get('ticket')})")
    if not ids:
        raise KnowledgeError("no approved ids given")
    items = load_proposal(proposal_path)
    plan_ids = {int(key) for key in plan["items"]}
    unknown = sorted(set(ids) - plan_ids)
    if unknown:
        raise KnowledgeError(f"ids not in the dry run: {unknown}")
    if {item["id"] for item in items} != plan_ids:
        raise KnowledgeError("proposal changed since the dry run; run --dry-run again")
    selected = [item for item in items if item["id"] in set(ids)]
    for item in selected:
        relative = _resolve_target(root, item, ticket)
        if _sha(_read(root, relative)) != plan["base"].get(relative):
            raise StaleProposalError(f"{relative} changed since the dry run; run --dry-run again")
    changes, _, final = build_changes(root, selected, ticket)
    for change in changes:
        if change["diff_hash"] != plan["items"][str(change["id"])]:
            raise StaleProposalError(
                f"item {change['id']} differs from the dry run; it shares a file with an item "
                "not approved, so run --dry-run again with only the approved items"
            )
    written = sorted(final)
    for relative in written:
        _write_atomic(root / relative, final[relative])
    for relative in written:
        if relative.startswith(SHARED_PREFIX):
            _run_validator(root, relative)
            break
    return written


def main(argv=None, root=WORKSPACE_ROOT):
    """Command-line entry point. Returns 0 ok, 1 error, 2 stale proposal."""
    try:
        args = _build_parser().parse_args(argv)
        if args.dry_run:
            print(dry_run(args.dry_run, root, args.ticket))
            return 0
        if not args.ids:
            raise KnowledgeError("--apply needs --ids, for example --ids 1,3")
        for relative in apply_approved(args.apply, _parse_ids(args.ids), root, args.ticket):
            print(f"written: {relative}")
        return 0
    except StaleProposalError as error:
        print(f"stale: {error}", file=sys.stderr)
        return 2
    except KnowledgeError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
