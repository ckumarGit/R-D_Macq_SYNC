#!/usr/bin/env python3
"""
session_state_io.py — Deterministic helpers for reading and writing
.session-state.yaml and transcript.md.

These operations are pure file I/O with no judgment required.  The LLM
calls these helpers rather than constructing YAML/markdown by hand, which
eliminates formatting bugs caused by heredoc quoting or variable-escaping
issues inside Claude's Bash blocks.

Exposed entry points (called as CLI subcommands):
    read-state    <state-file>
                  Emit the YAML content to stdout (identity pass; used to
                  load state into the LLM's working memory on resume).

    write-state   <state-file> <json-payload>
                  Write a complete .session-state.yaml atomically (via .tmp
                  then mv).  The JSON payload must supply ALL fields; this
                  script does not merge with existing content.

    append-qa     <transcript-file> <topic-heading> <n> <time> <question> <answer>
                  Append a Q<n>/A<n> pair under the matching ## Topic heading
                  (creates the heading if absent).

    check-mtime   <transcript-file> <state-file>
                  Exit 0 and print "EDITED" if transcript mtime > state
                  last_activity epoch; exit 0 and print "UNCHANGED" otherwise.
                  (Linux only — uses stat -c %Y via subprocess.)

    verify-cycle  <state-file> <transcript-file> <context-file> <expected-qa-number>
                  After a Live persistence cycle, confirm the four-write
                  invariant held: transcript has a Q<n>/A<n> pair for the
                  expected n, context.md has a matching `### Q<n>` block,
                  state's last_activity is newer than both file mtimes, and
                  state's total_questions_asked >= n.  Prints "OK" on
                  success, "FAIL: <reason>" and exits 1 on the first
                  failure detected.

    verify-section-approval  <state-file> <previews-dir> <section-number>
                  After a section-approval cycle, confirm: the preview
                  file recorded in state's design_walkthrough.section_previews[N]
                  exists on disk, is non-empty, contains the section heading,
                  and the section number is in approved_sections.  Prints
                  "OK" on success, "FAIL: <reason>" and exits 1 on first
                  failure.

All operations are deterministic: same inputs produce identical outputs
every run.  No LLM involvement.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# read-state
# ---------------------------------------------------------------------------

def cmd_read_state(args: list) -> None:
    if len(args) != 1:
        _die("read-state requires exactly one argument: <state-file>")
    path = Path(args[0])
    if not path.exists():
        _die(f"State file not found: {path}")
    print(path.read_text(encoding="utf-8"), end="")


# ---------------------------------------------------------------------------
# write-state
# ---------------------------------------------------------------------------

def cmd_write_state(args: list) -> None:
    if len(args) != 2:
        _die("write-state requires: <state-file> <json-payload>")
    state_file = Path(args[0])
    try:
        payload = json.loads(args[1])
    except json.JSONDecodeError as exc:
        _die(f"Invalid JSON payload: {exc}")

    yaml_text = _dict_to_yaml(payload)

    tmp_file = Path(str(state_file) + ".tmp")
    tmp_file.write_text(yaml_text, encoding="utf-8")
    tmp_file.rename(state_file)
    print(f"State written: {state_file}")


# ---------------------------------------------------------------------------
# append-qa
# ---------------------------------------------------------------------------

def cmd_append_qa(args: list) -> None:
    if len(args) != 6:
        _die(
            "append-qa requires: <transcript-file> <topic-heading> "
            "<n> <time> <question> <answer>"
        )
    transcript_file = Path(args[0])
    topic_heading = args[1]
    n = args[2]
    time_val = args[3]
    question = args[4]
    answer = args[5]

    if not transcript_file.exists():
        _die(f"Transcript file not found: {transcript_file}")

    content = transcript_file.read_text(encoding="utf-8")
    heading_line = f"## {topic_heading}"
    qa_block = (
        f"**Q{n}** ({time_val}): {question}\n"
        f"**A{n}** ({time_val}): {answer}\n"
    )

    lines = content.splitlines()
    try:
        heading_idx = lines.index(heading_line)
    except ValueError:
        heading_idx = -1

    if heading_idx >= 0:
        # Find the next ## heading (end of this topic section); append before it.
        insert_idx = len(lines)
        for j in range(heading_idx + 1, len(lines)):
            if lines[j].startswith("## "):
                insert_idx = j
                break
        # Trim trailing blank lines belonging to this section so the new block sits flush.
        while insert_idx > heading_idx + 1 and lines[insert_idx - 1].strip() == "":
            insert_idx -= 1
        block_lines = qa_block.splitlines()
        new_lines = lines[:insert_idx] + [""] + block_lines + lines[insert_idx:]
        new_content = "\n".join(new_lines)
        if not new_content.endswith("\n"):
            new_content += "\n"
    else:
        new_content = content.rstrip("\n") + f"\n\n{heading_line}\n\n{qa_block}"

    transcript_file.write_text(new_content, encoding="utf-8")
    print(f"Appended Q{n}/A{n} to {transcript_file}")


# ---------------------------------------------------------------------------
# check-mtime
# ---------------------------------------------------------------------------

def cmd_check_mtime(args: list) -> None:
    if len(args) != 2:
        _die("check-mtime requires: <transcript-file> <state-file>")
    transcript_file = args[0]
    state_file = args[1]

    # Get transcript mtime via stat (Linux)
    result = subprocess.run(
        ["stat", "-c", "%Y", transcript_file],
        capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        _die(f"stat failed for {transcript_file}: {result.stderr.strip()}")
    transcript_mtime = int(result.stdout.strip())

    # Extract last_activity from state file
    state_path = Path(state_file)
    if not state_path.exists():
        _die(f"State file not found: {state_file}")
    state_text = state_path.read_text(encoding="utf-8")
    match = re.search(r"^last_activity:\s*(.+)$", state_text, re.MULTILINE)
    if not match:
        _die("Could not find last_activity in state file")
    last_activity_ts = match.group(1).strip()
    # _dict_to_yaml always emits string values wrapped in double quotes; strip them.
    if len(last_activity_ts) >= 2 and last_activity_ts[0] == '"' and last_activity_ts[-1] == '"':
        last_activity_ts = last_activity_ts[1:-1]

    # Normalize ISO timestamp: strip trailing timezone offset for date -d portability
    normalized = re.sub(r"[+-]\d{2}:\d{2}$", "", last_activity_ts)
    epoch_result = subprocess.run(
        ["date", "-d", normalized, "+%s"],
        capture_output=True, text=True, check=False
    )
    if epoch_result.returncode != 0:
        _die(f"date -d failed for '{normalized}': {epoch_result.stderr.strip()}")
    last_activity_epoch = int(epoch_result.stdout.strip())

    if transcript_mtime > last_activity_epoch:
        print("EDITED")
    else:
        print("UNCHANGED")


# ---------------------------------------------------------------------------
# verify-cycle
# ---------------------------------------------------------------------------

def cmd_verify_cycle(args: list) -> None:
    if len(args) != 4:
        _die(
            "verify-cycle requires: <state-file> <transcript-file> "
            "<context-file> <expected-qa-number>"
        )
    state_file = Path(args[0])
    transcript_file = Path(args[1])
    context_file = Path(args[2])
    try:
        expected_n = int(args[3])
    except ValueError:
        _fail(f"expected-qa-number must be an integer, got {args[3]!r}")

    for label, path in (
        ("state", state_file),
        ("transcript", transcript_file),
        ("context", context_file),
    ):
        if not path.exists():
            _fail(f"{label} file not found: {path}")

    transcript_text = transcript_file.read_text(encoding="utf-8")
    if not re.search(rf"\*\*Q{expected_n}\*\*", transcript_text):
        _fail(f"transcript.md missing **Q{expected_n}** marker")
    if not re.search(rf"\*\*A{expected_n}\*\*", transcript_text):
        _fail(f"transcript.md missing **A{expected_n}** marker")

    context_text = context_file.read_text(encoding="utf-8")
    if not re.search(rf"^###\s+Q{expected_n}\b", context_text, re.MULTILINE):
        _fail(f"context.md missing '### Q{expected_n}' block")

    state_text = state_file.read_text(encoding="utf-8")
    asked_match = re.search(r"^total_questions_asked:\s*(\d+)$",
                            state_text, re.MULTILINE)
    if not asked_match:
        _fail("state file missing total_questions_asked")
    asked = int(asked_match.group(1))
    if asked < expected_n:
        _fail(
            f"state.total_questions_asked={asked} but expected >= "
            f"{expected_n} (cycle did not bump the counter)"
        )

    last_activity_ts = _read_last_activity(state_file)
    state_epoch = _iso_to_epoch(last_activity_ts)
    t_mtime = _stat_mtime(transcript_file)
    c_mtime = _stat_mtime(context_file)
    if state_epoch < t_mtime:
        _fail(
            "state.last_activity is older than transcript mtime — YAML "
            "rewrite was skipped or fired before transcript append"
        )
    if state_epoch < c_mtime:
        _fail(
            "state.last_activity is older than context.md mtime — YAML "
            "rewrite was skipped or fired before context append"
        )

    print("OK")


# ---------------------------------------------------------------------------
# verify-section-approval
# ---------------------------------------------------------------------------

def cmd_verify_section_approval(args: list) -> None:
    if len(args) != 3:
        _die(
            "verify-section-approval requires: <state-file> <previews-dir> "
            "<section-number>"
        )
    state_file = Path(args[0])
    previews_dir = Path(args[1])
    try:
        section_n = int(args[2])
    except ValueError:
        _fail(f"section-number must be an integer, got {args[2]!r}")

    if not state_file.exists():
        _fail(f"state file not found: {state_file}")
    if not previews_dir.exists():
        _fail(f"previews directory not found: {previews_dir}")

    state_text = state_file.read_text(encoding="utf-8")

    approved_match = re.search(
        r"^design_walkthrough:.*?^\S",
        state_text + "\nEND_OF_FILE",
        re.MULTILINE | re.DOTALL,
    )
    block = approved_match.group(0) if approved_match else state_text

    if not re.search(rf"approved_sections:[^\n]*\b{section_n}\b",
                     block.replace("\n", " ")):
        if not re.search(rf"^\s*-\s*{section_n}\b", block, re.MULTILINE):
            _fail(
                f"state.design_walkthrough.approved_sections does not "
                f"include section {section_n}"
            )

    preview_match = re.search(
        rf"^\s*{section_n}:\s*\"?([^\"\n]+?)\"?\s*$",
        block,
        re.MULTILINE,
    )
    if not preview_match:
        _fail(
            f"state.design_walkthrough.section_previews has no entry "
            f"for section {section_n}"
        )
    preview_path = Path(preview_match.group(1).strip())
    if not preview_path.is_absolute():
        preview_path = previews_dir / preview_path.name
    if not preview_path.exists():
        _fail(f"preview file recorded in state does not exist on disk: {preview_path}")
    if preview_path.stat().st_size == 0:
        _fail(f"preview file is empty: {preview_path}")
    preview_text = preview_path.read_text(encoding="utf-8")
    if not re.search(rf"^#\s+Section\s+{section_n}\b", preview_text, re.MULTILINE):
        _fail(
            f"preview file missing '# Section {section_n}' heading: {preview_path}"
        )

    # An approved file MUST NOT coexist with a .draft.md for the same section
    # — the rename must have completed.
    drafts = sorted(previews_dir.glob(f"section-{section_n}-*.draft.md"))
    if drafts:
        _fail(
            f"orphan draft preview(s) for section {section_n} still on disk "
            f"after promotion: {[str(d) for d in drafts]}"
        )

    print("OK")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _dict_to_yaml(d: dict, indent: int = 0) -> str:
    """
    Minimal YAML serializer for the session-state schema.
    Supports: str, int, None, list, dict, multiline str (block scalar).
    Does NOT handle anchors, aliases, or complex types.
    """
    lines = []
    prefix = "  " * indent
    for key, value in d.items():
        if value is None:
            lines.append(f"{prefix}{key}: null")
        elif isinstance(value, bool):
            lines.append(f"{prefix}{key}: {'true' if value else 'false'}")
        elif isinstance(value, int):
            lines.append(f"{prefix}{key}: {value}")
        elif isinstance(value, str):
            if "\n" in value:
                # Block scalar
                lines.append(f"{prefix}{key}: |")
                for sub_line in value.splitlines():
                    lines.append(f"{prefix}  {sub_line}")
            else:
                escaped = value.replace('"', '\\"')
                lines.append(f'{prefix}{key}: "{escaped}"')
        elif isinstance(value, list):
            if not value:
                lines.append(f"{prefix}{key}: []")
            else:
                lines.append(f"{prefix}{key}:")
                for item in value:
                    if isinstance(item, dict):
                        # First key on the same line as the dash
                        item_lines = _dict_to_yaml(item, indent + 1).splitlines()
                        lines.append(f"{prefix}  - " + item_lines[0].lstrip())
                        for il in item_lines[1:]:
                            lines.append(f"{prefix}  {il.lstrip()}")
                    else:
                        lines.append(f"{prefix}  - {item}")
        elif isinstance(value, dict):
            if not value:
                lines.append(f"{prefix}{key}: {{}}")
            else:
                lines.append(f"{prefix}{key}:")
                lines.append(_dict_to_yaml(value, indent + 1))
        else:
            lines.append(f"{prefix}{key}: {value!r}")
    return "\n".join(lines) + "\n"


def _die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def _fail(reason: str) -> None:
    """Verification failure marker. Printed to stdout (parsed by the LM)
    and exits non-zero so calling Bash can branch on rc."""
    print(f"FAIL: {reason}")
    sys.exit(1)


def _stat_mtime(path: Path) -> int:
    result = subprocess.run(
        ["stat", "-c", "%Y", str(path)],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        _fail(f"stat failed for {path}: {result.stderr.strip()}")
    return int(result.stdout.strip())


def _read_last_activity(state_file: Path) -> str:
    state_text = state_file.read_text(encoding="utf-8")
    match = re.search(r"^last_activity:\s*(.+)$", state_text, re.MULTILINE)
    if not match:
        _fail("state file missing last_activity")
    ts = match.group(1).strip()
    if len(ts) >= 2 and ts[0] == '"' and ts[-1] == '"':
        ts = ts[1:-1]
    return ts


def _iso_to_epoch(ts: str) -> int:
    normalized = re.sub(r"[+-]\d{2}:\d{2}$", "", ts)
    epoch_result = subprocess.run(
        ["date", "-d", normalized, "+%s"],
        capture_output=True, text=True, check=False,
    )
    if epoch_result.returncode != 0:
        _fail(f"date -d failed for '{normalized}': {epoch_result.stderr.strip()}")
    return int(epoch_result.stdout.strip())


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

COMMANDS = {
    "read-state": cmd_read_state,
    "write-state": cmd_write_state,
    "append-qa": cmd_append_qa,
    "check-mtime": cmd_check_mtime,
    "verify-cycle": cmd_verify_cycle,
    "verify-section-approval": cmd_verify_section_approval,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(f"Usage: {sys.argv[0]} <command> [args...]", file=sys.stderr)
        print(f"Commands: {', '.join(COMMANDS)}", file=sys.stderr)
        sys.exit(1)
    COMMANDS[sys.argv[1]](sys.argv[2:])
