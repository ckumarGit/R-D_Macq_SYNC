#!/usr/bin/env python3
"""
investigation.py - deterministic scaffold + audit helper for the investigation skill.

This script does ONLY mechanical work (filesystem layout, name handling, audit
appends). Evidence gathering, QA validation, and Why-drilling are performed by
the model per SKILL.md - they are NEVER fabricated here.

Persistence layout (created relative to current working directory):

    .logs/<name>/
    +-- memory/investigation_report.md   (3-section skeleton)
    +-- audit/log_NNN.md                 (per-prompt + per-tool-call entries)

Subcommands:
    suggest "<prompt>"             Print a suggested kebab-case name (no side effects)
    init "<prompt>"                Auto-derive name, scaffold, print resolved name
    init --name <name> "<prompt>"  Use explicit name, scaffold, print resolved name
    append <name> "<prompt>"       Append a new prompt entry to current audit log
    audit  <name> "<note>"         Append a tool-call note to current audit log
    finding <name> "<claim>" "<source>" "<qa_challenge>" "<qa_verdict>"
                                   Append a structured finding to Evidence Chain
    why <name> "<question>" "<answer>"
                                   Append a Why iteration line to Evidence Chain
    rootcause <name> "<trigger>" "<mechanism>" "<why_not_symptom>" "<remediation>"
                                   Replace section 3 of the report with structured root cause
    qa-set <name> <agent_id>       Persist the QA sub-agent's ID for this investigation
    qa-get <name>                  Print the persisted QA sub-agent ID (exit 2 if not set)
    qa-verdict <name> <ACCEPT|REJECT|DRILL> "<reason>" "<demand>"
                                   Record a QA verdict in the Evidence Chain
    verify <name>                  Run all persistence + structure checks; exit 0 = OK, 2 = FAIL
    list                           List existing investigations
    load <name>                    Print investigation_report.md to stdout
    exists <name>                  Exit 0 if exists, 2 otherwise
    help                           Print usage

The script is intentionally simple: deterministic, skip-proof, no side effects
beyond the documented files. It contains NO heuristics that fabricate findings.
"""
from __future__ import annotations

import datetime
import re
import sys
from pathlib import Path

LOGS_ROOT = Path(".logs")
ROTATE_BYTES = 1_000_000
MAX_NAME_LEN = 60
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


# ---------- helpers --------------------------------------------------------

def now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def kebab(s: str, max_len: int = MAX_NAME_LEN) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:max_len] or "investigation"


def validate_name(name: str) -> str | None:
    """Return error message if invalid, else None."""
    if len(name) > MAX_NAME_LEN:
        return f"name too long ({len(name)} > {MAX_NAME_LEN} chars)"
    if not NAME_RE.match(name):
        return "name must be lowercase letters, digits, and hyphens, starting with letter or digit"
    return None


def inv_dir(name: str) -> Path:
    return LOGS_ROOT / name


def report_path(name: str) -> Path:
    return inv_dir(name) / "memory" / "investigation_report.md"


def audit_dir(name: str) -> Path:
    return inv_dir(name) / "audit"


def current_audit_log(name: str) -> Path:
    d = audit_dir(name)
    d.mkdir(parents=True, exist_ok=True)
    existing = sorted(d.glob("log_*.md"))
    if not existing:
        return d / "log_001.md"
    last = existing[-1]
    if last.stat().st_size >= ROTATE_BYTES:
        n = int(last.stem.split("_")[1]) + 1
        return d / f"log_{n:03d}.md"
    return last


def resolve_unique_name(base: str) -> str:
    """If base exists, append -2, -3, ... until unique."""
    if not inv_dir(base).exists():
        return base
    i = 2
    while inv_dir(f"{base}-{i}").exists():
        i += 1
    return f"{base}-{i}"


# ---------- subcommands ----------------------------------------------------

def cmd_suggest(prompt: str) -> int:
    print(kebab(prompt))
    return 0


def cmd_init(prompt: str, explicit_name: str | None = None) -> int:
    if explicit_name is not None:
        err = validate_name(explicit_name)
        if err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 2
        if inv_dir(explicit_name).exists():
            print(f"ERROR: investigation '{explicit_name}' already exists", file=sys.stderr)
            return 2
        name = explicit_name
    else:
        name = resolve_unique_name(kebab(prompt))

    base = inv_dir(name)
    (base / "memory").mkdir(parents=True, exist_ok=True)
    (base / "audit").mkdir(parents=True, exist_ok=True)

    report_path(name).write_text(
        f"""# Investigation Report: {name}

## 1. Context
- **target_description:** {prompt}
- **created:** {now_iso()}
- **scope:** _fill in during Phase 1_
- **environment:** _fill in during Phase 1_
- **related Jira / workflow IDs:** _fill in during Phase 1_

## 2. Evidence Chain
_Each finding appended via `investigation.py finding ...` or `... why ...`._

## 3. Root Cause
_Replaced via `investigation.py rootcause ...` after final QA agreement._
"""
    )

    log = current_audit_log(name)
    log.write_text(
        f"""# Audit Log 001

## Entry {now_iso()}
- **Prompt:** {prompt}
- **Tools called:** (init)
- **Outcomes:** Scaffold created at {base}
- **QA decisions:** -
"""
    )

    print(name)
    return 0


def cmd_append(name: str, prompt: str) -> int:
    if not inv_dir(name).exists():
        print(f"ERROR: investigation '{name}' does not exist", file=sys.stderr)
        return 2
    log = current_audit_log(name)
    with log.open("a") as f:
        f.write(
            f"\n## Entry {now_iso()}\n"
            f"- **Prompt:** {prompt}\n"
            f"- **Tools called:** (in progress)\n"
            f"- **Outcomes:** (in progress)\n"
            f"- **QA decisions:** (in progress)\n"
        )
    print(str(log))
    return 0


def cmd_audit(name: str, note: str) -> int:
    if not inv_dir(name).exists():
        print(f"ERROR: investigation '{name}' does not exist", file=sys.stderr)
        return 2
    log = current_audit_log(name)
    with log.open("a") as f:
        f.write(f"- {now_iso()} - {note}\n")
    return 0


EVIDENCE_SKELETON = "_Each finding appended via `investigation.py finding ...` or `... why ...`._"


def qa_state_path(name: str) -> Path:
    return inv_dir(name) / "qa_agent.txt"


def cmd_qa_set(name: str, agent_id: str) -> int:
    if not inv_dir(name).exists():
        print(f"ERROR: investigation '{name}' does not exist", file=sys.stderr)
        return 2
    if not agent_id.strip():
        print("ERROR: agent_id is empty", file=sys.stderr)
        return 2
    qa_state_path(name).write_text(agent_id.strip() + "\n")
    return 0


def cmd_qa_get(name: str) -> int:
    p = qa_state_path(name)
    if not p.exists():
        return 2
    print(p.read_text().strip())
    return 0


def cmd_qa_verdict(name: str, verdict: str, reason: str, demand: str) -> int:
    if not inv_dir(name).exists():
        print(f"ERROR: investigation '{name}' does not exist", file=sys.stderr)
        return 2
    verdict = verdict.strip().upper()
    if verdict not in ("ACCEPT", "REJECT", "DRILL"):
        print("ERROR: verdict must be ACCEPT | REJECT | DRILL", file=sys.stderr)
        return 2
    if not reason.strip():
        print("ERROR: reason is empty", file=sys.stderr)
        return 2
    if verdict in ("REJECT", "DRILL") and not demand.strip():
        print("ERROR: REJECT and DRILL require a demand", file=sys.stderr)
        return 2
    rp = report_path(name)
    text = rp.read_text().replace(EVIDENCE_SKELETON + "\n", "").replace(EVIDENCE_SKELETON, "")
    block = (
        f"\n- **QA verdict ({verdict}):** {reason}\n"
        + (f"  - **QA demand:** {demand}\n" if demand.strip() else "")
        + f"  - **Recorded:** {now_iso()}\n"
    )
    text = _append_to_section(text, "## 2. Evidence Chain", block)
    rp.write_text(text)
    return 0


def cmd_finding(name: str, claim: str, source: str, qa_challenge: str, qa_verdict: str) -> int:
    if not inv_dir(name).exists():
        print(f"ERROR: investigation '{name}' does not exist", file=sys.stderr)
        return 2
    for label, val in (
        ("claim", claim),
        ("source", source),
        ("qa_challenge", qa_challenge),
        ("qa_verdict", qa_verdict),
    ):
        if not val.strip():
            print(f"ERROR: {label} is empty", file=sys.stderr)
            return 2
    rp = report_path(name)
    text = rp.read_text().replace(EVIDENCE_SKELETON + "\n", "").replace(EVIDENCE_SKELETON, "")
    block = (
        f"\n### Finding {now_iso()}\n"
        f"- **Claim:** {claim}\n"
        f"- **Source:** {source}\n"
        f"- **QA challenge:** {qa_challenge}\n"
        f"- **QA verdict:** {qa_verdict}\n"
    )
    text = _append_to_section(text, "## 2. Evidence Chain", block)
    rp.write_text(text)
    return 0


def cmd_why(name: str, question: str, answer: str) -> int:
    if not inv_dir(name).exists():
        print(f"ERROR: investigation '{name}' does not exist", file=sys.stderr)
        return 2
    if not question.strip() or not answer.strip():
        print("ERROR: question and answer must be non-empty", file=sys.stderr)
        return 2
    rp = report_path(name)
    text = rp.read_text().replace(EVIDENCE_SKELETON + "\n", "").replace(EVIDENCE_SKELETON, "")
    block = f"\n- **Why:** {question}\n  - **Answer:** {answer}\n"
    text = _append_to_section(text, "## 2. Evidence Chain", block)
    rp.write_text(text)
    return 0


def cmd_rootcause(
    name: str, trigger: str, mechanism: str, why_not_symptom: str, remediation: str
) -> int:
    if not inv_dir(name).exists():
        print(f"ERROR: investigation '{name}' does not exist", file=sys.stderr)
        return 2
    rp = report_path(name)
    text = rp.read_text()
    new_section = (
        "## 3. Root Cause\n"
        f"- **Primary trigger:** {trigger}\n"
        f"- **Causal mechanism:** {mechanism}\n"
        f"- **Why this is not a symptom:** {why_not_symptom}\n"
        f"- **Actionable remediation:** {remediation}\n"
        f"- **Recorded:** {now_iso()}\n"
    )
    parts = text.split("## 3. Root Cause", 1)
    if len(parts) != 2:
        print("ERROR: report missing section 3", file=sys.stderr)
        return 2
    rp.write_text(parts[0] + new_section)
    return 0


def cmd_verify(name: str) -> int:
    """Run all skill quality gates; exit 0 = OK, 2 = FAIL with reasons."""
    rp = report_path(name)
    failures: list[str] = []
    if not rp.exists() or rp.stat().st_size == 0:
        failures.append(f"missing or empty report: {rp}")
    else:
        text = rp.read_text()
        for header in ("## 1. Context", "## 2. Evidence Chain", "## 3. Root Cause"):
            if header not in text:
                failures.append(f"report missing section: {header}")
        if "_fill in during Phase 1_" in text:
            failures.append("Context placeholders not filled in (scope/environment/Jira IDs)")
        if "_Each finding appended" in text:
            failures.append("Evidence Chain has no findings")
        if "_Replaced via `investigation.py rootcause" in text:
            failures.append("Root Cause not recorded")
    audit_logs = list(audit_dir(name).glob("log_*.md")) if audit_dir(name).exists() else []
    if not audit_logs:
        failures.append("no audit log file")
    elif all(p.stat().st_size == 0 for p in audit_logs):
        failures.append("audit log files are empty")

    if rp.exists():
        text = rp.read_text()
        if "**QA verdict (ACCEPT)" not in text:
            failures.append("no ACCEPT verdict from QA agent recorded")

    if failures:
        print("FAIL:")
        for f in failures:
            print(f"  - {f}")
        return 2
    print("OK")
    return 0


def cmd_list() -> int:
    if not LOGS_ROOT.exists():
        print("No investigations found.")
        return 0
    rows: list[str] = []
    for d in sorted(LOGS_ROOT.iterdir()):
        if d.is_dir():
            mtime = datetime.datetime.fromtimestamp(d.stat().st_mtime).strftime(
                "%Y-%m-%d %H:%M"
            )
            rows.append(f"{mtime}  {d.name}")
    print("\n".join(rows) if rows else "No investigations found.")
    return 0


def cmd_load(name: str) -> int:
    p = report_path(name)
    if not p.exists():
        print(f"ERROR: report not found at {p}", file=sys.stderr)
        return 2
    print(p.read_text())
    return 0


def cmd_exists(name: str) -> int:
    return 0 if inv_dir(name).exists() else 2


def cmd_help() -> int:
    print(__doc__ or "")
    return 0


# ---------- internal -------------------------------------------------------

def _append_to_section(text: str, section_header: str, block: str) -> str:
    """Append block at the end of the named section (before the next ## header)."""
    idx = text.find(section_header)
    if idx == -1:
        return text + "\n" + section_header + "\n" + block
    after_header = idx + len(section_header)
    next_section = text.find("\n## ", after_header)
    if next_section == -1:
        return text.rstrip() + "\n" + block
    return text[:next_section].rstrip() + "\n" + block + text[next_section:]


# ---------- entrypoint -----------------------------------------------------

def main(argv: list[str]) -> int:
    if len(argv) < 2:
        return cmd_help()
    sub = argv[1]
    if sub in ("help", "--help", "-h"):
        return cmd_help()
    if sub == "list":
        return cmd_list()
    if sub == "suggest" and len(argv) >= 3:
        return cmd_suggest(argv[2])
    if sub == "init":
        if len(argv) >= 5 and argv[2] == "--name":
            return cmd_init(argv[4], explicit_name=argv[3])
        if len(argv) >= 3:
            return cmd_init(argv[2])
        print("Usage: investigation.py init [--name <name>] \"<prompt>\"", file=sys.stderr)
        return 2
    if sub == "append" and len(argv) >= 4:
        return cmd_append(argv[2], argv[3])
    if sub == "audit" and len(argv) >= 4:
        return cmd_audit(argv[2], argv[3])
    if sub == "finding" and len(argv) >= 7:
        return cmd_finding(argv[2], argv[3], argv[4], argv[5], argv[6])
    if sub == "why" and len(argv) >= 5:
        return cmd_why(argv[2], argv[3], argv[4])
    if sub == "rootcause" and len(argv) >= 7:
        return cmd_rootcause(argv[2], argv[3], argv[4], argv[5], argv[6])
    if sub == "verify" and len(argv) >= 3:
        return cmd_verify(argv[2])
    if sub == "qa-set" and len(argv) >= 4:
        return cmd_qa_set(argv[2], argv[3])
    if sub == "qa-get" and len(argv) >= 3:
        return cmd_qa_get(argv[2])
    if sub == "qa-verdict" and len(argv) >= 6:
        return cmd_qa_verdict(argv[2], argv[3], argv[4], argv[5])
    if sub == "load" and len(argv) >= 3:
        return cmd_load(argv[2])
    if sub == "exists" and len(argv) >= 3:
        return cmd_exists(argv[2])
    print(
        "Usage: investigation.py {suggest|init|append|audit|finding|why|rootcause|"
        "qa-set|qa-get|qa-verdict|verify|list|load|exists|help} ...",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
