#!/usr/bin/env python3
"""Pack a folder into copy-paste-safe text parts, or pack only the difference between two folders.

Two modes. Each has a PACK step (make text parts) and an UNPACK step (rebuild the folder from them).

==========================================================================================
Mode A - full pack of one folder
==========================================================================================

PACK - turn one folder into text parts
    Syntax:   python3 pack_unpack.py <folder>
    Example:  python3 pack_unpack.py /cmd/git-cmd
    Result:   ./git-cmd.pack            when everything fits in one part
              ./git-cmd.pack-1, .pack-2 ..   when it does not (every part is under 200,000 bytes)

UNPACK - recreate the folder from the parts
    Syntax:   python3 pack_unpack.py <any one part>
    Example:  python3 pack_unpack.py git-cmd.pack-1
    Result:   ./git-cmd/  (all parts must sit in the same folder as the part you name)

==========================================================================================
Mode B - delta pack (only what differs between an old folder and a new folder)
==========================================================================================

PACK - compare old and new, keep only the difference
    Syntax:   python3 pack_unpack.py <old folder> <new folder>
    Example:  python3 pack_unpack.py /projects/app-old /workspace/app-new
    Result:   ./app-new.dpack            when everything fits in one part
              ./app-new.dpack-1, .dpack-2 ..   when it does not
    Argument order matters: old first, new second.

UNPACK (apply) - turn your old folder into the new one
    Syntax:   python3 pack_unpack.py <any one part> --base <old folder> [options]
    Example:  python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old
    Result:   the old folder now holds exactly what the new folder held when the pack was made.
              If the old folder is not the one the pack was made from, the error names the differing
              files and nothing is changed.

    Options (add after --base):
      --verify-only   only check that the old folder matches the pack; nothing is changed
          Example:  python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old --verify-only
      --out DIR       build the new folder under DIR and leave the old folder untouched
          Example:  python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old --out /tmp
      --normalize-eol accept an old folder whose files differ only by line endings, in either direction
                      (a Windows git checkout has CRLF, the pack may have LF, or the reverse); the new folder
                      gets exactly the line endings that were packed
          Example:  python3 pack_unpack.py app-new.dpack-1 --base C:\\work\\app-old --normalize-eol
      --ignore-empty-dirs accept an old folder whose folders with no file in them differ from the pack
                      (git does not keep empty folders); the new folder gets the packed folders
          Example:  python3 pack_unpack.py app-new.dpack-1 --base C:\\work\\app-old --ignore-empty-dirs
          Both flags together:  ... --base C:\\work\\app-old --normalize-eol --ignore-empty-dirs
      --yes           do not ask before replacing the old folder
          Example:  python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old --yes
      --keep-backup   keep the previous folder next to the new one after the replace
          Example:  python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old --keep-backup

      --Example: python pack_unpack.py _ck-libs.dpack --base C:\...\_ck-libs --normalize-eol --ignore-empty-dirs --verify-only
==========================================================================================
Good to know (both modes)
==========================================================================================

- Output is plain text that survives copy and paste, chat and mail. Pack for fewer parts with
  --encoding base64 (case-sensitive; the default base32 tolerates case changes).
      Example:  python3 pack_unpack.py /cmd/git-cmd --encoding base64
- Nothing is written to the destination unless every check passes.
- Packs written by the original pack-unpack (format 1) still unpack.
- Needs only the Python 3.8+ standard library (the lzma module must be available).
"""

# Commands used: none. The script runs no external commands (Python standard library only).

from __future__ import annotations

import argparse
import base64
import binascii
import dataclasses
import datetime
import difflib
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import signal
import stat
import struct
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

try:
    import lzma
except ImportError:  # reported by the preflight check with install hints
    lzma = None
try:
    import zlib
except ImportError:  # only needed to read format 1 packs
    zlib = None

FORMAT_VERSION = 2
FORMAT_PREFIX = "PACK-UNPACK FORMAT"
FORMAT_LINE = f"{FORMAT_PREFIX} {FORMAT_VERSION}"
MAX_PART_BYTES = 200_000
LINE_WIDTH = 160
MAX_PARTS = 99_999
DEFAULT_DICT_MB = 256
MAX_DICT_MB = 512
DEFAULT_MAX_UNPACKED_MB = 64 * 1024
CHUNK = 1 << 20
DELTA_MAX_FILE_BYTES = 8 * 1024 * 1024
DELTA_MAX_LINES = 200_000
MIN_PYTHON = (3, 8)
INDEX_HASH_CHARS = 8  # per-file tag in the delta header: names mismatching files and finds line-ending-only ones
DIAG_LIST_LIMIT = 20

BASE32_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")
BASE64_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")
INVISIBLE_CHARS = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"))
VCS_DIR_NAMES = frozenset({".git", ".hg", ".svn", ".bzr", "cvs"})
EXCLUDED_DIR_NAMES = VCS_DIR_NAMES | frozenset({
    "__macosx", "__pycache__", ".pytest_cache", ".mypy_cache", ".spotlight-v100", ".trashes",
    ".fseventsd", ".temporaryitems", "$recycle.bin", "system volume information",
})
EXCLUDED_FILE_NAMES = frozenset({".ds_store", "thumbs.db", "ehthumbs.db", "desktop.ini", "icon\r", ".git"})
EXCLUDED_FILE_PREFIXES = ("._",)
EXCLUDED_FILE_SUFFIXES = (".pyc", ".pyo")
WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{n}" for n in range(1, 10)}
    | {f"LPT{n}" for n in range(1, 10)}
)
WINDOWS_BAD_CHARS = frozenset('<>:"\\|?*')
PACK_NAME_RE = re.compile(r"^(?P<base>.+)\.(?P<kind>pack|dpack)(?:-(?P<num>[0-9]+))?$")
PART_RE = re.compile(r"^([0-9]+)\s+OF\s+([0-9]+)$", re.IGNORECASE)
MARKER_RE = re.compile(r"^\.(?P<base>.+)\.pack-state-(?P<id>[0-9A-F]{8})\.json$")
USAGE_TEXT = """Pass a folder to pack, two folders (old new) to pack the difference, or a pack file to unpack.
Output is written to the current directory (or --output-dir). Use "python" instead of "python3" on Windows.

Examples:
  python3 pack_unpack.py /cmd/git-cmd                          # writes ./git-cmd.pack (or .pack-1, -2, ...)
  python3 pack_unpack.py git-cmd.pack-1                        # recreates ./git-cmd/
  python3 pack_unpack.py /projects/app-old /workspace/app-new  # writes ./app-new.dpack (or .dpack-1, ...)
  python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old   # old folder becomes exactly new
  python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old --out /tmp   # build /tmp/app-new, keep old"""

# Test hook: set to a label to raise SimulatedCrash at that point of the replace sequence.
CRASH_POINT = None


class PackError(Exception):
    """An expected failure with a message meant for the user (no traceback)."""


class SimulatedCrash(BaseException):
    """Raised only by tests (CRASH_POINT) to imitate a process dying mid-operation."""


@dataclasses.dataclass
class PackResult:
    """Outcome of a pack call: written part files plus what was left out and why."""

    parts: list
    file_count: int
    dir_count: int
    total_bytes: int
    excluded: list
    skipped: list
    warnings: list
    stats: dict


@dataclasses.dataclass
class UnpackResult:
    """Outcome of unpack or apply: the recreated folder and any non-fatal notes."""

    target: Path
    file_count: int
    dir_count: int
    warnings: list
    recovered: bool = False


@dataclasses.dataclass
class Unmanaged:
    """An entry the tool never packs or removes: caches, VCS data, symlinks, special files, pack parts."""

    rel: str
    kind: str  # cache | vcs | symlink | special | pack-part


@dataclasses.dataclass
class ScanFile:
    """A managed regular file found by scan_tree."""

    rel: str
    full: Path
    mode: int
    size: int
    mtime_ns: int


@dataclasses.dataclass
class TreeScan:
    """Everything scan_tree found below a root."""

    dirs: list
    files: list
    unmanaged: list


@dataclasses.dataclass
class Problem:
    """One preflight finding: what is wrong and how to fix it."""

    title: str
    detail: str
    fix: str = ""


def _crash(label: str) -> None:
    if CRASH_POINT is not None and CRASH_POINT == label:
        raise SimulatedCrash(label)


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ascii(text: str) -> str:
    return text.encode("ascii", "replace").decode("ascii")


def _utc_stamp() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _is_excluded_dir(name: str) -> bool:
    return name.casefold() in EXCLUDED_DIR_NAMES


def _is_excluded_file(name: str) -> bool:
    folded = name.casefold()
    return (
        folded in EXCLUDED_FILE_NAMES
        or folded.startswith(EXCLUDED_FILE_PREFIXES)
        or folded.endswith(EXCLUDED_FILE_SUFFIXES)
    )


def _decode_text(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16", errors="replace")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    return text.translate(INVISIBLE_CHARS)


def _is_pack_part_file(path: Path) -> bool:
    """True for an actual pack part: pack-style name AND a FORMAT line near the top (UTF-16 tolerant)."""
    if not PACK_NAME_RE.match(path.name):
        return False
    try:
        with open(path, "rb") as handle:
            head = handle.read(4096)
    except OSError:
        return False
    return any(line.strip().upper().startswith(FORMAT_PREFIX) for line in _decode_text(head).splitlines())


def _windows_name_problem(rel_path: str):
    for part in rel_path.split("/"):
        if part.split(".")[0].rstrip(" ").upper() in WINDOWS_RESERVED_NAMES:
            return f"reserved Windows name '{part}'"
        if any(char in WINDOWS_BAD_CHARS or ord(char) < 32 for char in part):
            return f"character not allowed on Windows in '{part}'"
        if part.endswith((".", " ")):
            return f"name ends with a dot or space: '{part}'"
    return None


def _name_warnings(scan) -> list:
    """Names that cannot be unpacked on Windows or a case-insensitive filesystem."""
    warnings = []
    for rel in [item.rel for item in scan.files] + scan.dirs:
        problem = _windows_name_problem(rel)
        if problem:
            warnings.append(f"{rel}: {problem}; cannot be unpacked on Windows")
    for collision in _case_collisions(scan.dirs + [item.rel for item in scan.files]):
        warnings.append(f"names differ only in case ({collision}); cannot be unpacked on Windows or macOS")
    return warnings


def _pack_name_warnings(old_scan, new_scan) -> list:
    """Name warnings for a delta pack: the new folder, plus the old folder (a Windows apply must read it)."""
    warnings = _name_warnings(new_scan)
    seen = set(warnings)
    warnings.extend(f"old folder: {text}" for text in _name_warnings(old_scan) if text not in seen)
    return warnings


def _case_collisions(paths: list) -> list:
    seen: dict = {}
    collisions = []
    for path in paths:
        folded = path.casefold()
        if folded in seen:
            collisions.append(f"{seen[folded]} / {path}")
        else:
            seen[folded] = path
    return collisions


def _unsafe_path_reason(rel_path: object):
    if not isinstance(rel_path, str) or not rel_path:
        return "empty or not text"
    if "\x00" in rel_path or "\\" in rel_path:
        return "contains a NUL or backslash"
    if rel_path.startswith("/") or re.match(r"^[A-Za-z]:", rel_path):
        return "is absolute"
    if any(part in ("", ".", "..") for part in rel_path.split("/")):
        return "contains an empty, '.' or '..' component"
    if os.name == "nt":
        return _windows_name_problem(rel_path)
    return None


def _relative(root: Path, full: Path) -> str:
    return unicodedata.normalize("NFC", "/".join(full.relative_to(root).parts))


def _raise_walk_error(err: OSError) -> None:
    raise PackError(f"Cannot read folder {err.filename}: {err.strerror}")


def _default_dir_mode() -> int:
    current_umask = os.umask(0)
    os.umask(current_umask)
    return 0o777 & ~current_umask


# ----------------------------------------------------------------------------------------------
# Scanning and fingerprints
# ----------------------------------------------------------------------------------------------

def scan_tree(root: Path) -> TreeScan:
    """Walk ``root`` and split it into managed dirs/files and unmanaged entries (never followed)."""
    if not root.is_dir():
        raise PackError(f"Not a folder: {root}")
    dirs: list = []
    files: list = []
    unmanaged: list = []
    for current, dirnames, filenames in os.walk(root, onerror=_raise_walk_error, followlinks=False):
        current_path = Path(current)
        kept = []
        for name in sorted(dirnames):
            full = current_path / name
            rel = _relative(root, full)
            if full.is_symlink():
                unmanaged.append(Unmanaged(rel, "symlink"))
            elif _is_excluded_dir(name):
                kind = "vcs" if name.casefold() in VCS_DIR_NAMES else "cache"
                unmanaged.append(Unmanaged(rel, kind))
            else:
                kept.append(name)
                dirs.append(rel)
        dirnames[:] = kept
        for name in sorted(filenames):
            full = current_path / name
            rel = _relative(root, full)
            try:
                info = full.lstat()
            except OSError as err:
                raise PackError(f"Cannot read {full}: {err.strerror}") from None
            if stat.S_ISLNK(info.st_mode):
                unmanaged.append(Unmanaged(rel, "symlink"))
            elif not stat.S_ISREG(info.st_mode):
                unmanaged.append(Unmanaged(rel, "special"))
            elif _is_excluded_file(name):
                unmanaged.append(Unmanaged(rel, "vcs" if name.casefold() == ".git" else "cache"))
            elif _is_pack_part_file(full):
                unmanaged.append(Unmanaged(rel, "pack-part"))
            else:
                files.append(ScanFile(rel, full, stat.S_IMODE(info.st_mode) & 0o777, info.st_size, info.st_mtime_ns))
    all_paths = dirs + [item.rel for item in files]
    if len(set(all_paths)) != len(all_paths):
        raise PackError("Two names become identical after Unicode normalisation; rename one of them.")
    return TreeScan(dirs, files, unmanaged)


def _hash_file(path: Path, expected_size: int) -> str:
    digest = hashlib.sha256()
    total = 0
    try:
        with open(path, "rb") as handle:
            while True:
                block = handle.read(CHUNK)
                if not block:
                    break
                total += len(block)
                digest.update(block)
    except OSError as err:
        raise PackError(f"Cannot read {path}: {err.strerror}") from None
    if total != expected_size:
        raise PackError(f"{path} changed while it was being read; run again when nothing writes to it.")
    return digest.hexdigest()


def hash_scan(scan: TreeScan) -> list:
    """Return sorted (rel, mode, size, sha256) records for every managed file of a scan."""
    records = [(item.rel, item.mode, item.size, _hash_file(item.full, item.size)) for item in scan.files]
    records.sort(key=lambda rec: rec[0])
    return records


def _record_bytes(record: tuple, with_mode: bool = True) -> bytes:
    rel, mode, size, sha = record
    if not with_mode:
        mode = 0
    return b"F\0" + rel.encode("utf-8", "surrogatepass") + b"\0" + f"{mode}\0{size}\0{sha}\n".encode("ascii")


def _dir_record_bytes(rel: str) -> bytes:
    return b"D\0" + rel.encode("utf-8", "surrogatepass") + b"\n"


def _has_real_modes() -> bool:
    """True where file permission bits are real (not Windows); packs record this so any OS can read them."""
    return os.name != "nt"


def _file_mode(modes_real: bool, stored: int, fallback: int = 0o644) -> int:
    """Mode to apply: the stored one when the pack's modes are real, else ``fallback``."""
    return stored & 0o777 if modes_real else fallback


def root_hash(dirs: list, records: list, with_mode: bool = True) -> str:
    """sha256 over the canonical, sorted listing of every managed dir and file (path, mode, size, sha256).

    ``with_mode=False`` hashes every mode as 0: Windows cannot report real permission bits, so it verifies with this.
    """
    items = [_dir_record_bytes(rel) for rel in dirs] + [_record_bytes(rec, with_mode) for rec in records]
    items.sort()
    digest = hashlib.sha256()
    for item in items:
        digest.update(item)
    return digest.hexdigest()


def dir_hashes(dirs: list, records: list, with_mode: bool = True) -> dict:
    """Per-directory 8-byte (16 hex) hash of the files and sub-directory names directly inside it."""
    groups: dict = {"": []}
    for rel in dirs:
        groups.setdefault(rel, [])
    for rel in dirs:
        groups[rel.rpartition("/")[0]].append(_dir_record_bytes(rel.rpartition("/")[2]))
    for rec in records:
        groups[rec[0].rpartition("/")[0]].append(_record_bytes((rec[0].rpartition("/")[2],) + rec[1:], with_mode))
    return {rel: _sha256_hex(b"".join(sorted(items)))[:16] for rel, items in groups.items()}


def _total_size(records: list) -> int:
    return sum(rec[2] for rec in records)


# ----------------------------------------------------------------------------------------------
# Text encoding, framing and parts
# ----------------------------------------------------------------------------------------------

class _TextEncoder:
    """Incremental base32/base64 encoder; ``feed`` returns text for whole input groups only."""

    def __init__(self, encoding: str):
        self._encode = base64.b32encode if encoding == "base32" else base64.b64encode
        self._unit = 5 if encoding == "base32" else 3
        self._buffer = b""

    def feed(self, data: bytes) -> str:
        self._buffer += data
        usable = len(self._buffer) // self._unit * self._unit
        chunk, self._buffer = self._buffer[:usable], self._buffer[usable:]
        return self._encode(chunk).decode("ascii") if chunk else ""

    def finish(self) -> str:
        tail = self._encode(self._buffer).decode("ascii").rstrip("=") if self._buffer else ""
        self._buffer = b""
        return tail


def _iter_decoded(text: str, encoding: str):
    step = (CHUNK // 8) * 8
    for start in range(0, len(text), step):
        piece = text[start:start + step]
        if start + step >= len(text):
            piece += "=" * (-len(piece) % (8 if encoding == "base32" else 4))
        try:
            yield (base64.b32decode(piece) if encoding == "base32" else base64.b64decode(piece, validate=True))
        except (binascii.Error, ValueError):
            raise PackError("Pack data could not be decoded.") from None


def _restore_hint(kind: str, folder: str, total: int) -> str:
    if kind == "A":
        if total == 1:
            return f"save this text as {folder}.pack, then run: python3 pack_unpack.py {folder}.pack"
        return (f"save each of the {total} parts as {folder}.pack-<part number> in one folder, "
                f"then run: python3 pack_unpack.py {folder}.pack-1")
    if total == 1:
        return f"save this text as {folder}.dpack, then run: python3 pack_unpack.py {folder}.dpack --base <old folder>"
    return (f"save each of the {total} parts as {folder}.dpack-<part number> in one folder, "
            f"then run: python3 pack_unpack.py {folder}.dpack-1 --base <old folder>")


def _render_part(kind: str, folder: str, pack_id: str, number: int, total: int, chunk_lines: list,
                 total_sha: str, encoding: str) -> str:
    header = [
        FORMAT_LINE,
        f"MODE: {kind}",
        f"ENCODING: {encoding.upper()}",
        f"FOLDER: {_ascii(folder)}",
        f"PACK ID: {pack_id}",
        f"PART: {number} OF {total}",
        f"PART SHA256: {_sha256_hex(''.join(chunk_lines).encode('ascii'))}",
        f"TOTAL SHA256: {total_sha}",
        f"RESTORE: {_ascii(_restore_hint(kind, folder, total))}",
        "BEGIN DATA",
    ]
    return "\n".join(header + chunk_lines + ["END DATA", ""])


def _lines_per_part(kind: str, folder: str, encoding: str) -> int:
    """Data lines per part so that a part stays under the cap even if every newline becomes CRLF."""
    worst = 0
    for total in (1, MAX_PARTS):
        header = _render_part(kind, folder, "0" * 8, total, total, [], "0" * 64, encoding)
        worst = max(worst, len(header.encode("ascii")) + header.count("\n"))
    lines = (MAX_PART_BYTES - 1 - worst) // (LINE_WIDTH + 2)
    if lines < 1:
        raise PackError("Folder name is too long to build a pack part.")
    return lines


def _write_parts(kind: str, folder: str, text: str, encoding: str, out_dir: Path) -> list:
    lines = [text[i:i + LINE_WIDTH] for i in range(0, len(text), LINE_WIDTH)] or [""]
    per_part = _lines_per_part(kind, folder, encoding)
    groups = [lines[i:i + per_part] for i in range(0, len(lines), per_part)]
    total = len(groups)
    if total > MAX_PARTS:
        raise PackError(f"The pack would need {total} parts; the limit is {MAX_PARTS}.")
    total_sha = _sha256_hex(text.encode("ascii"))
    pack_id = secrets.token_hex(4).upper()
    suffix = "pack" if kind == "A" else "dpack"
    rendered = []
    for number, group in enumerate(groups, start=1):
        part_text = _render_part(kind, folder, pack_id, number, total, group, total_sha, encoding)
        if len(part_text.encode("ascii")) + part_text.count("\n") >= MAX_PART_BYTES:
            raise PackError("Internal error: a part would exceed the size limit.")
        name = f"{folder}.{suffix}" if total == 1 else f"{folder}.{suffix}-{number}"
        rendered.append((out_dir / name, part_text))
    existing = [path.name for path, _ in rendered if path.exists()]
    if existing:
        raise PackError("Refusing to overwrite existing file(s): " + ", ".join(existing))
    written: list = []
    try:
        for path, part_text in rendered:
            with open(path, "x", encoding="ascii", newline="\n") as handle:
                handle.write(part_text)
            written.append(path)
    except OSError as err:
        for path in written:
            path.unlink()
        raise PackError(f"Cannot write pack file: {err.strerror}") from None
    return written


def _existing_outputs(out_dir: Path, folder: str, suffix: str) -> list:
    found = []
    for candidate in out_dir.iterdir():
        match = PACK_NAME_RE.match(candidate.name)
        if match and match.group("base") == folder and match.group("kind") == suffix:
            found.append(candidate)
    return sorted(found)


def _dict_size(unique_bytes: int, dict_mb) -> int:
    cap = min(MAX_DICT_MB, dict_mb if dict_mb else DEFAULT_DICT_MB) * (1 << 20)
    size = 1 << 16
    while size < unique_bytes and size < cap:
        size <<= 1
    return min(size, cap)


def _compressor(dict_bytes: int):
    return lzma.LZMACompressor(
        format=lzma.FORMAT_XZ,
        check=lzma.CHECK_SHA256,
        filters=[{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": dict_bytes}],
    )


def _check_output_dir(out_dir: Path, roots: list) -> None:
    resolved = out_dir.resolve()
    for root in roots:
        base = root.resolve()
        if resolved == base or base in resolved.parents:
            raise PackError(f"The output folder {out_dir} is inside {root}; choose another --output-dir.")


def _blob_sort_key(rel: str):
    return (os.path.splitext(rel)[1].lower(), rel)


def _stream_text(header_bytes: bytes, blob_sources: list, dict_bytes: int, encoding: str) -> str:
    """Compress header + blobs as one solid LZMA stream and return the base-N text.

    blob_sources holds (kind, payload, expected_sha) where kind 'file' payload is a path and
    kind 'bytes' payload is the content itself.
    """
    compressor = _compressor(dict_bytes)
    encoder = _TextEncoder(encoding)
    pieces: list = []

    def push(data: bytes) -> None:
        out = compressor.compress(data)
        if out:
            pieces.append(encoder.feed(out))

    push(struct.pack(">Q", len(header_bytes)) + header_bytes)
    for kind, payload, expected_sha in blob_sources:
        if kind == "bytes":
            push(payload)
            continue
        digest = hashlib.sha256()
        try:
            with open(payload, "rb") as handle:
                while True:
                    block = handle.read(CHUNK)
                    if not block:
                        break
                    digest.update(block)
                    push(block)
        except OSError as err:
            raise PackError(f"Cannot read {payload}: {err.strerror}") from None
        if digest.hexdigest() != expected_sha:
            raise PackError(f"{payload} changed while it was being packed; run again when nothing writes to it.")
    pieces.append(encoder.feed(compressor.flush()))
    pieces.append(encoder.finish())
    return "".join(pieces)


# ----------------------------------------------------------------------------------------------
# Mode A: full pack
# ----------------------------------------------------------------------------------------------

def pack_folder(source: Path, out_dir: Path, encoding: str = "base32", dict_mb=None) -> PackResult:
    """Pack one folder into the fewest parts (each under 200,000 bytes) as a solid LZMA stream.

    Args:
        source: Folder to pack.
        out_dir: Directory the part files are written to (must not be inside ``source``).
        encoding: ``base32`` (case-tolerant, default) or ``base64`` (about 20 percent fewer parts, case-sensitive).
        dict_mb: LZMA dictionary size cap in MiB (default 256, maximum 512); unpacking needs about that much RAM.

    Returns:
        PackResult with the written parts and statistics.

    Raises:
        PackError: unreadable input, a file changing while packed, output inside the source, or existing outputs.
    """
    if lzma is None:
        raise PackError("The Python lzma module is missing; run the preflight check for install commands.")
    source = Path(source)
    out_dir = Path(out_dir)
    folder = source.resolve().name
    _check_output_dir(out_dir, [source])
    existing = _existing_outputs(out_dir, folder, "pack")
    if existing:
        raise PackError("Pack file(s) for this folder already exist here: " + ", ".join(p.name for p in existing))

    scan = scan_tree(source)
    warnings = []
    for rel in [item.rel for item in scan.files] + scan.dirs:
        problem = _windows_name_problem(rel)
        if problem:
            warnings.append(f"{rel}: {problem}; cannot be unpacked on Windows")
    for collision in _case_collisions(scan.dirs + [item.rel for item in scan.files]):
        warnings.append(f"names differ only in case ({collision}); cannot be unpacked on Windows or macOS")

    sha_by_rel = {item.rel: _hash_file(item.full, item.size) for item in scan.files}
    first_by_sha: dict = {}
    for item in sorted(scan.files, key=lambda it: _blob_sort_key(it.rel)):
        first_by_sha.setdefault(sha_by_rel[item.rel], item)
    ordered = list(first_by_sha.items())  # (sha, ScanFile) in solid-stream order
    blob_index = {sha: idx for idx, (sha, _) in enumerate(ordered)}
    unique_bytes = sum(item.size for _, item in ordered)

    manifest = {
        "format": FORMAT_VERSION,
        "mode": "A",
        "modes": _has_real_modes(),
        "folder": folder,
        "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "dirs": scan.dirs,
        "files": [[item.rel, item.mode, blob_index[sha_by_rel[item.rel]]]
                  for item in sorted(scan.files, key=lambda it: it.rel)],
        "blobs": [item.size for _, item in ordered],
    }
    header_bytes = json.dumps(manifest, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    sources = [("file", item.full, sha) for sha, item in ordered]
    dict_bytes = _dict_size(unique_bytes, dict_mb)
    text = _stream_text(header_bytes, sources, dict_bytes, encoding)
    parts = _write_parts("A", folder, text, encoding, out_dir)

    total_bytes = sum(item.size for item in scan.files)
    stats = {
        "unique_bytes": unique_bytes,
        "duplicate_files": len(scan.files) - len(ordered),
        "dict_bytes": dict_bytes,
        "encoded_bytes": len(text),
        "encoding": encoding,
    }
    return PackResult(
        parts=parts,
        file_count=len(scan.files),
        dir_count=len(scan.dirs),
        total_bytes=total_bytes,
        excluded=[f"{u.rel} ({u.kind})" for u in scan.unmanaged],
        skipped=[],
        warnings=warnings,
        stats=stats,
    )


# ----------------------------------------------------------------------------------------------
# Line delta (pure standard library)
# ----------------------------------------------------------------------------------------------

def _split_lines(data: bytes) -> list:
    """Split on b'\\n' only, keeping line ends; a final unterminated segment stays its own distinct line."""
    pieces = data.split(b"\n")
    lines = [piece + b"\n" for piece in pieces[:-1]]
    if pieces[-1]:
        lines.append(pieces[-1])
    return lines


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _read_varint(data: bytes, pos: int) -> tuple:
    result = 0
    shift = 0
    while True:
        if pos >= len(data):
            raise PackError("Delta data is truncated.")
        byte = data[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, pos
        shift += 7
        if shift > 63:
            raise PackError("Delta data is malformed.")


def make_delta(old: bytes, new: bytes):
    """Return a line-copy/literal delta turning ``old`` into ``new``, or None when it is not worth it."""
    if (len(old) > DELTA_MAX_FILE_BYTES or len(new) > DELTA_MAX_FILE_BYTES or b"\0" in old[:8192]
            or b"\0" in new[:8192]):
        return None
    old_lines = _split_lines(old)
    new_lines = _split_lines(new)
    if len(old_lines) > DELTA_MAX_LINES or len(new_lines) > DELTA_MAX_LINES:
        return None
    out = bytearray()
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            out += b"\x00" + _varint(i1) + _varint(i2 - i1)
        elif tag in ("replace", "insert"):
            literal = b"".join(new_lines[j1:j2])
            out += b"\x01" + _varint(len(literal)) + literal
    result = bytes(out)
    return result if len(result) < len(new) else None


def apply_delta(old: bytes, delta: bytes) -> bytes:
    """Rebuild the new bytes from ``old`` and a delta made by make_delta."""
    old_lines = _split_lines(old)
    out = []
    pos = 0
    while pos < len(delta):
        tag = delta[pos]
        pos += 1
        if tag == 0:
            start, pos = _read_varint(delta, pos)
            count, pos = _read_varint(delta, pos)
            if start + count > len(old_lines):
                raise PackError("Delta refers past the end of the old file.")
            out.extend(old_lines[start:start + count])
        elif tag == 1:
            size, pos = _read_varint(delta, pos)
            if pos + size > len(delta):
                raise PackError("Delta data is truncated.")
            out.append(delta[pos:pos + size])
            pos += size
        else:
            raise PackError("Delta data is malformed.")
    return b"".join(out)


# ----------------------------------------------------------------------------------------------
# Mode C: delta pack
# ----------------------------------------------------------------------------------------------

def pack_delta(old_dir: Path, new_dir: Path, out_dir: Path, encoding: str = "base32", dict_mb=None) -> PackResult:
    """Pack only the difference between ``old_dir`` and ``new_dir`` (applied later with ``--base old_dir``).

    Operations: keep (nothing stored), delete, add or modify (whole content or a line delta against the old
    file), copy/rename of an existing old file by content hash, chmod-only, and empty-directory add/remove.

    Raises:
        PackError: unreadable input, output inside either tree, or existing outputs.
    """
    if lzma is None:
        raise PackError("The Python lzma module is missing; run the preflight check for install commands.")
    old_dir, new_dir, out_dir = Path(old_dir), Path(new_dir), Path(out_dir)
    if old_dir.resolve() == new_dir.resolve():
        raise PackError("Old and new are the same folder.")
    _check_output_dir(out_dir, [old_dir, new_dir])
    new_name = new_dir.resolve().name
    existing = _existing_outputs(out_dir, new_name, "dpack")
    if existing:
        raise PackError("Delta pack file(s) already exist here: " + ", ".join(p.name for p in existing))

    old_scan, new_scan = scan_tree(old_dir), scan_tree(new_dir)
    old_recs, new_recs = hash_scan(old_scan), hash_scan(new_scan)
    old_by_path = {rec[0]: rec for rec in old_recs}
    new_by_path = {rec[0]: rec for rec in new_recs}
    old_by_sha: dict = {}
    for rec in old_recs:
        old_by_sha.setdefault(rec[3], rec[0])
    new_full = {item.rel: item.full for item in new_scan.files}
    old_full = {item.rel: item.full for item in old_scan.files}

    ops: list = []
    blobs: list = []  # (sort_key, kind, payload, sha_for_check)
    whole_index: dict = {}
    counts = {"keep": 0, "delete": 0, "add": 0, "modify": 0, "copy": 0, "chmod": 0, "delta": 0}

    def whole_blob(rel: str, sha: str, size: int) -> int:
        if sha not in whole_index:
            whole_index[sha] = len(blobs)
            blobs.append((_blob_sort_key(rel), "file", new_full[rel], sha, size))
        return whole_index[sha]

    for rel in sorted(old_by_path):
        if rel not in new_by_path:
            ops.append(["d", rel])
            counts["delete"] += 1
    for rel in sorted(new_by_path):
        _, mode, size, sha = new_by_path[rel]
        old = old_by_path.get(rel)
        if old is not None and old[3] == sha:
            if old[1] == mode:
                counts["keep"] += 1
            else:
                ops.append(["c", rel, mode])
                counts["chmod"] += 1
            continue
        if sha in old_by_sha:
            ops.append(["x", rel, mode, size, sha, sha[:32]])
            counts["copy"] += 1
            continue
        if old is not None:
            counts["modify"] += 1
            delta = None
            try:
                delta = make_delta(old_full[rel].read_bytes(), new_full[rel].read_bytes())
            except OSError as err:
                raise PackError(f"Cannot read {rel}: {err.strerror}") from None
            if delta is not None:
                counts["delta"] += 1
                ops.append(["p", rel, mode, size, sha, rel, len(blobs)])
                blobs.append((_blob_sort_key(rel), "bytes", delta, None, len(delta)))
                continue
        else:
            counts["add"] += 1
        ops.append(["w", rel, mode, size, sha, whole_blob(rel, sha, size)])

    # Reorder blobs by sort key (similar content together) and remap op indexes.
    order = sorted(range(len(blobs)), key=lambda idx: blobs[idx][0])
    remap = {old_idx: new_idx for new_idx, old_idx in enumerate(order)}
    for op in ops:
        if op[0] == "w":
            op[5] = remap[op[5]]
        elif op[0] == "p":
            op[6] = remap[op[6]]
    sorted_blobs = [blobs[idx] for idx in order]

    old_dirs_set, new_dirs_set = set(old_scan.dirs), set(new_scan.dirs)
    header = {
        "format": FORMAT_VERSION,
        "mode": "C",
        "modes": _has_real_modes(),
        "old_name": old_dir.resolve().name,
        "new_name": new_name,
        "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "old_root": root_hash(old_scan.dirs, old_recs),
        "new_root": root_hash(new_scan.dirs, new_recs),
        "old_root_nm": root_hash(old_scan.dirs, old_recs, False),
        "new_root_nm": root_hash(new_scan.dirs, new_recs, False),
        "old_files": len(old_recs),
        "new_files": len(new_recs),
        "new_bytes": _total_size(new_recs),
        "old_dirs": dir_hashes(old_scan.dirs, old_recs),
        "old_dirs_nm": dir_hashes(old_scan.dirs, old_recs, False),
        "old_index": {rec[0]: [rec[1], rec[2], rec[3][:INDEX_HASH_CHARS]] for rec in old_recs},
        "mk": sorted(new_dirs_set - old_dirs_set),
        "rm": sorted(old_dirs_set - new_dirs_set),
        "ops": ops,
        "blobs": [blob[4] for blob in sorted_blobs],
    }
    header_bytes = json.dumps(header, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    sources = [(blob[1], blob[2], blob[3]) for blob in sorted_blobs]
    unique_bytes = sum(blob[4] for blob in sorted_blobs)
    dict_bytes = _dict_size(unique_bytes + len(header_bytes), dict_mb)
    text = _stream_text(header_bytes, sources, dict_bytes, encoding)
    parts = _write_parts("C", new_name, text, encoding, out_dir)
    stats = dict(counts)
    stats.update({
        "unique_bytes": unique_bytes, "dict_bytes": dict_bytes, "encoded_bytes": len(text), "encoding": encoding,
        "mk_dirs": len(header["mk"]), "rm_dirs": len(header["rm"]),
    })
    return PackResult(
        parts=parts, file_count=len(new_recs), dir_count=len(new_scan.dirs), total_bytes=_total_size(new_recs),
        excluded=[f"old/{u.rel} ({u.kind})" for u in old_scan.unmanaged]
        + [f"new/{u.rel} ({u.kind})" for u in new_scan.unmanaged],
        skipped=[], warnings=_pack_name_warnings(old_scan, new_scan), stats=stats,
    )


# ----------------------------------------------------------------------------------------------
# Reading parts
# ----------------------------------------------------------------------------------------------

def _parse_part(path: Path) -> dict:
    try:
        raw = path.read_bytes()
    except OSError as err:
        raise PackError(f"Cannot read {path}: {err.strerror}") from None
    lines = [line.strip() for line in _decode_text(raw).splitlines()]

    start = next((i for i, line in enumerate(lines) if line.upper().startswith(FORMAT_PREFIX)), None)
    if start is None:
        raise PackError(f"{path.name} is not a pack part (no '{FORMAT_PREFIX}' line).")
    format_line = lines[start].upper()
    if format_line == f"{FORMAT_PREFIX} 1":
        version = 1
    elif format_line == FORMAT_LINE:
        version = 2
    else:
        raise PackError(f"{path.name} uses '{lines[start]}', but this script reads format 1 and 2.")

    header: dict = {}
    index = start + 1
    while index < len(lines) and lines[index].upper() != "BEGIN DATA":
        key, sep, value = lines[index].partition(":")
        if sep:
            header[key.strip().upper()] = value.strip()
        index += 1
    if index == len(lines):
        raise PackError(f"{path.name} has no 'BEGIN DATA' line; copy the whole part again.")
    data_lines = []
    index += 1
    while index < len(lines) and lines[index].upper() != "END DATA":
        data_lines.append(lines[index])
        index += 1
    if index == len(lines):
        raise PackError(f"{path.name} looks cut off (no 'END DATA' line); copy the whole part again.")

    for key in ("PACK ID", "PART", "PART SHA256", "TOTAL SHA256"):
        if key not in header:
            raise PackError(f"{path.name} is missing the '{key}:' header line.")
    part_match = PART_RE.match(header["PART"])
    if not part_match:
        raise PackError(f"{path.name} has an unreadable 'PART:' line: {header['PART']}")
    number, total = int(part_match.group(1)), int(part_match.group(2))
    if not 1 <= number <= total:
        raise PackError(f"{path.name} has an invalid part number: {header['PART']}")
    encoding = header.get("ENCODING", "BASE32").lower() if version == 2 else "base32"
    if encoding not in ("base32", "base64"):
        raise PackError(f"{path.name} uses an unknown encoding: {encoding}")

    data = "".join("".join(data_lines).split())
    if encoding == "base32":
        data = data.upper()
    allowed = BASE32_CHARS if encoding == "base32" else BASE64_CHARS
    bad_chars = sorted(set(data) - allowed)
    if bad_chars:
        shown = ", ".join(repr(char) for char in bad_chars[:5])
        raise PackError(f"Part {number} ({path.name}) contains characters that are not pack data: {shown}. "
                        f"Copy it again.")
    if _sha256_hex(data.encode("ascii")) != header["PART SHA256"].lower():
        raise PackError(f"Part {number} ({path.name}) is damaged (checksum mismatch); copy it again.")
    return {
        "path": path, "pack_id": header["PACK ID"].upper(), "part": number, "total": total,
        "total_sha": header["TOTAL SHA256"].lower(), "data": data, "version": version,
        "mode": header.get("MODE", "A").upper() if version == 2 else "A", "encoding": encoding,
        "folder": header.get("FOLDER", ""),
    }


def _collect_parts(given: Path) -> list:
    first = _parse_part(given)
    parts = {first["part"]: first}
    problems: list = []
    name_match = PACK_NAME_RE.match(given.name)
    if name_match and first["total"] > 1:
        for sibling in sorted(given.parent.iterdir()):
            sibling_match = PACK_NAME_RE.match(sibling.name)
            if sibling == given or not sibling.is_file() or not sibling_match:
                continue
            if sibling_match.group("base") != name_match.group("base") or sibling_match.group("kind") != name_match.group("kind"):
                continue
            try:
                part = _parse_part(sibling)
            except PackError as err:
                problems.append(str(err))
                continue
            if part["pack_id"] != first["pack_id"]:
                continue
            if part["total"] != first["total"] or part["total_sha"] != first["total_sha"]:
                problems.append(f"{sibling.name} has the same pack id but a different header; copy it again.")
                continue
            existing = parts.get(part["part"])
            if existing and existing["data"] != part["data"]:
                problems.append(f"{existing['path'].name} and {sibling.name} both claim part {part['part']}.")
                continue
            parts.setdefault(part["part"], part)
    total = first["total"]
    missing = [number for number in range(1, total + 1) if number not in parts]
    if missing or problems:
        message = []
        if missing:
            base = name_match.group("base") if name_match else "<folder>"
            kind = name_match.group("kind") if name_match else "pack"
            expected = ", ".join(f"{base}.{kind}-{number}" for number in missing)
            message.append(f"Missing part(s) {missing} of {total}. Expected next to {given.name}: {expected}")
        message.extend(problems)
        raise PackError("\n".join(message))
    return [parts[number] for number in range(1, total + 1)]


class _XzStream:
    """Incremental reader over a decompressed xz stream with a total-size cap."""

    def __init__(self, chunks, limit: int):
        self._decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
        self._chunks = chunks
        self._buffer = bytearray()
        self._total = 0
        self._limit = limit

    def _fill(self, want: int) -> None:
        while len(self._buffer) < want and not self._decoder.eof:
            if self._decoder.needs_input:
                try:
                    data = next(self._chunks)
                except StopIteration:
                    raise PackError("Pack data is incomplete.") from None
            else:
                data = b""
            try:
                out = self._decoder.decompress(data, max_length=CHUNK)
            except lzma.LZMAError:
                raise PackError("Pack data could not be decompressed or failed its integrity check.") from None
            self._total += len(out)
            if self._total > self._limit:
                raise PackError("Pack data is larger than the allowed unpacked size (raise --max-unpacked-mb).")
            self._buffer += out

    def read(self, count: int) -> bytes:
        self._fill(count)
        if len(self._buffer) < count:
            raise PackError("Pack data is shorter than its manifest says.")
        out = bytes(self._buffer[:count])
        del self._buffer[:count]
        return out

    def finish(self) -> None:
        self._fill(1)
        if self._buffer or self._decoder.unused_data or not self._decoder.eof:
            raise PackError("Pack data is longer than its manifest says.")


def _open_stream(parts: list, max_unpacked_mb: int) -> _XzStream:
    if lzma is None:
        raise PackError("The Python lzma module is missing; run the preflight check for install commands.")
    text = "".join(part["data"] for part in parts)
    if _sha256_hex(text.encode("ascii")) != parts[0]["total_sha"]:
        raise PackError("The joined parts do not match the pack checksum; a part may be from another pack.")
    return _XzStream(_iter_decoded(text, parts[0]["encoding"]), max_unpacked_mb * (1 << 20))


def _read_header(stream: _XzStream) -> dict:
    length = struct.unpack(">Q", stream.read(8))[0]
    if length > 1 << 31:
        raise PackError("Pack manifest is unreasonably large.")
    try:
        return json.loads(stream.read(length).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PackError("Pack manifest is unreadable.") from None


def _check_header_paths(paths: list, label: str) -> None:
    for rel in paths:
        reason = _unsafe_path_reason(rel)
        if reason:
            raise PackError(f"Refusing {label} path {rel!r}: {reason}.")


# ----------------------------------------------------------------------------------------------
# Unpack: format 1 and Mode A
# ----------------------------------------------------------------------------------------------

def _unpack_v1(parts: list, out_dir: Path) -> UnpackResult:
    if zlib is None:
        raise PackError("The Python zlib module is missing; it is needed to read format 1 packs.")
    text = "".join(part["data"] for part in parts)
    if _sha256_hex(text.encode("ascii")) != parts[0]["total_sha"]:
        raise PackError("The joined parts do not match the pack checksum; a part may be from another pack.")
    try:
        compressed = base64.b32decode(text + "=" * (-len(text) % 8))
        decompressor = zlib.decompressobj()
        payload = decompressor.decompress(compressed, DEFAULT_MAX_UNPACKED_MB * (1 << 20))
    except (binascii.Error, ValueError, zlib.error):
        raise PackError("Pack data could not be decoded or decompressed.") from None
    if not decompressor.eof or len(payload) < 8:
        raise PackError("Pack data is incomplete.")
    length = struct.unpack(">Q", payload[:8])[0]
    try:
        manifest = json.loads(payload[8:8 + length].decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PackError("Pack manifest is unreadable.") from None
    body = payload[8 + length:]
    folder, dirs, files = manifest.get("folder"), manifest.get("dirs"), manifest.get("files")
    if manifest.get("format") != 1 or not isinstance(dirs, list) or not isinstance(files, list):
        raise PackError("Pack manifest has an unknown format.")
    if not isinstance(folder, str) or _unsafe_path_reason(folder) or "/" in folder:
        raise PackError(f"Pack has an unsafe folder name: {folder!r}")
    _check_header_paths(dirs, "folder")
    for entry in files:
        if not (isinstance(entry, dict) and isinstance(entry.get("size"), int) and entry["size"] >= 0
                and isinstance(entry.get("mode"), int) and isinstance(entry.get("sha256"), str)):
            raise PackError("Pack manifest has a malformed file entry.")
    _check_header_paths([entry.get("path") for entry in files], "file")
    if sum(entry["size"] for entry in files) != len(body):
        raise PackError("Pack data size does not match the file list.")
    target = out_dir / folder
    if target.exists() or target.is_symlink():
        raise PackError(f"{target} already exists. Move or delete it first.")
    temp_dir = Path(tempfile.mkdtemp(prefix=f".{folder}.unpacking-", dir=out_dir))
    try:
        for rel_path in dirs:
            temp_dir.joinpath(*rel_path.split("/")).mkdir(parents=True, exist_ok=True)
        offset = 0
        for entry in files:
            data = body[offset:offset + entry["size"]]
            offset += entry["size"]
            if _sha256_hex(data) != entry["sha256"].lower():
                raise PackError(f"File {entry['path']} failed its checksum; the pack is damaged.")
            destination = temp_dir.joinpath(*entry["path"].split("/"))
            destination.parent.mkdir(parents=True, exist_ok=True)
            with open(destination, "xb") as handle:
                handle.write(data)
            if os.name != "nt":
                os.chmod(destination, entry["mode"] & 0o777)
        os.chmod(temp_dir, _default_dir_mode())
        os.rename(temp_dir, target)
    except OSError as err:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise PackError(f"Cannot write {target}: {err.strerror}") from None
    except BaseException:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    return UnpackResult(target, len(files), len(dirs), ["Read a format 1 pack."])


def _unpack_mode_a(parts: list, out_dir: Path, max_unpacked_mb: int) -> UnpackResult:
    stream = _open_stream(parts, max_unpacked_mb)
    manifest = _read_header(stream)
    folder = manifest.get("folder")
    dirs, files, blobs = manifest.get("dirs"), manifest.get("files"), manifest.get("blobs")
    if manifest.get("format") != FORMAT_VERSION or manifest.get("mode") != "A":
        raise PackError("Pack manifest has an unknown format.")
    if not isinstance(folder, str) or _unsafe_path_reason(folder) or "/" in folder:
        raise PackError(f"Pack has an unsafe folder name: {folder!r}")
    if not (isinstance(dirs, list) and isinstance(files, list) and isinstance(blobs, list)
            and all(isinstance(size, int) and size >= 0 for size in blobs)):
        raise PackError("Pack manifest is missing its file list.")
    _check_header_paths(dirs, "folder")
    paths_by_blob: dict = {}
    for entry in files:
        if not (isinstance(entry, list) and len(entry) == 3 and isinstance(entry[1], int)
                and isinstance(entry[2], int) and 0 <= entry[2] < len(blobs)):
            raise PackError("Pack manifest has a malformed file entry.")
        paths_by_blob.setdefault(entry[2], []).append(entry)
    _check_header_paths([entry[0] for entry in files], "file")
    all_paths = dirs + [entry[0] for entry in files]
    if len(set(all_paths)) != len(all_paths):
        raise PackError("Pack lists the same path twice.")
    file_set = {entry[0] for entry in files}
    for rel_path in all_paths:
        parents = rel_path.split("/")[:-1]
        if any("/".join(parents[:i]) in file_set for i in range(1, len(parents) + 1)):
            raise PackError(f"Pack path {rel_path!r} sits inside a file.")
    if (os.name == "nt" or sys.platform == "darwin") and _case_collisions(all_paths):
        raise PackError("Pack has names that differ only in letter case, which this system cannot hold: "
                        + "; ".join(_case_collisions(all_paths)))
    target = out_dir / folder
    if target.exists() or target.is_symlink():
        raise PackError(f"{target} already exists. Move or delete it first.")
    needed = sum(size * len(paths_by_blob.get(index, [])) for index, size in enumerate(blobs))
    if needed > max_unpacked_mb * (1 << 20):
        raise PackError("Pack data is larger than the allowed unpacked size (raise --max-unpacked-mb).")
    free = shutil.disk_usage(out_dir).free
    if free < needed * 1.02 + (16 << 20):
        raise PackError(f"Not enough free space in {out_dir}: need about {needed // (1 << 20)} MiB, "
                        f"have {free // (1 << 20)} MiB. Nothing was written.")

    warnings = []
    if os.name == "nt":
        warnings.append("File permissions (such as executable) are not applied on Windows.")
    temp_dir = Path(tempfile.mkdtemp(prefix=f".{folder}.unpacking-", dir=out_dir))
    try:
        for rel_path in dirs:
            temp_dir.joinpath(*rel_path.split("/")).mkdir(parents=True, exist_ok=True)
        for index, size in enumerate(blobs):
            entries = paths_by_blob.get(index, [])
            if not entries:
                raise PackError("Pack manifest has a data block that no file uses.")
            first = temp_dir.joinpath(*entries[0][0].split("/"))
            first.parent.mkdir(parents=True, exist_ok=True)
            remaining = size
            with open(first, "xb") as handle:
                while remaining:
                    block = stream.read(min(CHUNK, remaining))
                    handle.write(block)
                    remaining -= len(block)
            for entry in entries[1:]:
                copy_target = temp_dir.joinpath(*entry[0].split("/"))
                copy_target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(first, copy_target)
            if os.name != "nt":
                for entry in entries:
                    os.chmod(temp_dir.joinpath(*entry[0].split("/")),
                             _file_mode(manifest.get("modes", True), entry[1]))
        stream.finish()
        os.chmod(temp_dir, _default_dir_mode())
        os.rename(temp_dir, target)
    except OSError as err:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise PackError(f"Cannot write {target}: {err.strerror}") from None
    except BaseException:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    return UnpackResult(target, len(files), len(dirs), warnings)


def unpack(pack_path: Path, out_dir: Path, max_unpacked_mb: int = DEFAULT_MAX_UNPACKED_MB) -> UnpackResult:
    """Recreate a Mode A (or format 1) pack inside ``out_dir`` from one part and its sibling parts.

    Raises:
        PackError: a part is missing or damaged, a path is unsafe, a checksum fails, or the target exists.
            Nothing is left behind in that case.
    """
    parts = _collect_parts(Path(pack_path))
    if parts[0]["mode"] == "C":
        raise PackError("This is a delta pack; apply it with: pack_unpack.py <part> --base <old folder>")
    if parts[0]["version"] == 1:
        return _unpack_v1(parts, Path(out_dir))
    return _unpack_mode_a(parts, Path(out_dir), max_unpacked_mb)


# ----------------------------------------------------------------------------------------------
# Mode C: apply (verify old, build new in a temp folder, swap)
# ----------------------------------------------------------------------------------------------

def _validate_ops(header: dict) -> None:
    """Reject malformed delta operations early, with a clear message instead of a traceback."""
    shapes = {"d": 2, "c": 3, "w": 6, "x": 6, "p": 7}
    blob_count = len(header["blobs"])
    for op in header["ops"]:
        if not (isinstance(op, list) and op and op[0] in shapes and len(op) == shapes[op[0]]
                and all(isinstance(item, str) for item in op[1:2])):
            raise PackError("Pack has a malformed operation.")
        kind = op[0]
        ok = True
        if kind in ("c", "w", "x", "p"):
            ok = isinstance(op[2], int)
        if kind in ("w", "x", "p"):
            ok = ok and isinstance(op[3], int) and isinstance(op[4], str) and len(op[4]) in (64,)
        if kind == "w":
            ok = ok and isinstance(op[5], int) and 0 <= op[5] < blob_count
        if kind == "x":
            ok = ok and isinstance(op[5], str)
        if kind == "p":
            ok = ok and isinstance(op[5], str) and isinstance(op[6], int) and 0 <= op[6] < blob_count
        if not ok:
            raise PackError("Pack has a malformed operation.")
    if not (isinstance(header["mk"], list) and isinstance(header["rm"], list)
            and isinstance(header["old_dirs"], dict)):
        raise PackError("Pack manifest is malformed.")


def _read_delta_pack(pack_path: Path, max_unpacked_mb: int) -> tuple:
    parts = _collect_parts(Path(pack_path))
    if parts[0]["mode"] != "C" or parts[0]["version"] != 2:
        raise PackError("This is not a delta pack; unpack it without --base.")
    stream = _open_stream(parts, max_unpacked_mb)
    header = _read_header(stream)
    if header.get("format") != FORMAT_VERSION or header.get("mode") != "C":
        raise PackError("Pack manifest has an unknown format.")
    for key in ("old_root", "new_root", "old_dirs", "ops", "mk", "rm", "blobs", "new_name", "old_name",
                "old_files", "new_files", "new_bytes"):
        if key not in header:
            raise PackError(f"Pack manifest is missing '{key}'.")
    blobs = header["blobs"]
    if not (isinstance(blobs, list) and all(isinstance(size, int) and size >= 0 for size in blobs)):
        raise PackError("Pack manifest has a malformed data list.")
    _validate_ops(header)
    data = [stream.read(size) for size in blobs]
    stream.finish()
    new_name = header["new_name"]
    if not isinstance(new_name, str) or _unsafe_path_reason(new_name) or "/" in new_name:
        raise PackError(f"Pack has an unsafe folder name: {new_name!r}")
    paths = list(header["mk"]) + list(header["rm"]) + [op[1] for op in header["ops"]]
    _check_header_paths(paths, "pack")
    return parts[0]["pack_id"], header, data


def _hash_key(header: dict, name: str) -> tuple:
    """(header key, with_mode) for a fingerprint. Windows reports no real permission bits, so it uses the *_nm key."""
    if _has_real_modes() and header.get("modes", True):
        return name, True
    key = name + "_nm"
    if key not in header:
        raise PackError("This pack fingerprints file permissions, which Windows does not have, so it cannot be "
                        "verified here. Re-make the pack with the current pack_unpack.py.")
    return key, False


def _tree_matches(dirs: list, records: list, header: dict, side: str) -> bool:
    """True when the scanned tree has the fingerprint stored for ``side`` ('old' or 'new')."""
    key, with_mode = _hash_key(header, side + "_root")
    actual = root_hash(dirs, records) if with_mode else root_hash(dirs, records, False)
    return actual == header[key] and len(records) == header[side + "_files"]


def _eol_flavour(data: bytes, tag: str):
    """'lf' when the data matches the stored tag once every CRLF is an LF, 'crlf' when it matches once every LF is
    a CRLF, else None (git autocrlf on Windows, editors, and the reverse direction)."""
    plain = data.replace(b"\r\n", b"\n")
    if hashlib.sha256(plain).hexdigest()[:len(tag)] == tag:
        return "lf"
    if hashlib.sha256(plain.replace(b"\n", b"\r\n")).hexdigest()[:len(tag)] == tag:
        return "crlf"
    return None


def _eol_only_difference(path: Path, expected_tag: str):
    """_eol_flavour of a file on disk; None when it is too large, unreadable or differs in more than line ends."""
    try:
        if path.stat().st_size > DELTA_MAX_FILE_BYTES:
            return None
        return _eol_flavour(path.read_bytes(), expected_tag)
    except OSError:
        return None


def _apply_flavour(data: bytes, flavour: str) -> bytes:
    plain = data.replace(b"\r\n", b"\n")
    return plain if flavour == "lf" else plain.replace(b"\n", b"\r\n")


def _file_differences(scan: TreeScan, records: list, header: dict, with_mode: bool) -> list:
    """Name the files that differ from the old folder the pack was made from (empty when the pack has no index).

    Each line is one short sentence: missing, extra, content changed (CRLF-only is called out), or mode changed.
    """
    index = header.get("old_index")
    if not isinstance(index, dict):
        return []
    real_path = {item.rel: item.full for item in scan.files}
    mine = {rec[0]: rec for rec in records}
    lines: list = []
    for rel in sorted(index):
        entry = index[rel]
        if not (isinstance(rel, str) and isinstance(entry, list) and len(entry) == 3
                and isinstance(entry[0], int) and isinstance(entry[1], int)
                and isinstance(entry[2], str) and entry[2]):
            continue
        rec = mine.get(rel)
        if rec is None:
            lines.append(f"missing in this folder: {_ascii(repr(rel))}")
            continue
        mode, size, tag = entry
        if rec[3][:len(tag)] != tag:
            flavour = _eol_only_difference(real_path[rel], tag)
            if flavour == "lf":
                lines.append(f"line endings differ only (CRLF here, LF in the pack's old folder): {_ascii(repr(rel))}")
            elif flavour == "crlf":
                lines.append(f"line endings differ only (LF here, CRLF in the pack's old folder): {_ascii(repr(rel))}")
            else:
                limit = (f"; files over {DELTA_MAX_FILE_BYTES >> 20} MiB are not checked for line endings"
                         if rec[2] > DELTA_MAX_FILE_BYTES else "")
                lines.append(f"content differs (size {rec[2]}, pack's old folder {size}{limit}): "
                             f"{_ascii(repr(rel))}")
        elif with_mode and rec[1] != mode:
            lines.append(f"permissions differ ({rec[1]:o} here, {mode:o} in the pack's old folder): {_ascii(repr(rel))}")
    lines.extend(f"extra in this folder: {_ascii(repr(rel))}" for rel in sorted(set(mine) - set(index)))
    return lines


def _eol_normalised_records(scan: TreeScan, records: list, header: dict) -> tuple:
    """Re-hash the files that differ from the pack's old folder only by line endings, as the pack's old had them.

    Returns (records, flavours) where flavours maps a file to 'lf' (CRLF here, LF in the pack) or 'crlf' (the
    reverse). Only a file whose stored tag matches after the conversion is changed; every other file keeps its real
    hash, so a file with the same line endings on both sides is never touched.
    """
    index = header.get("old_index")
    if not isinstance(index, dict):
        return records, {}
    real_path = {item.rel: item.full for item in scan.files}
    fixed: list = []
    flavours: dict = {}
    for rec in records:
        entry = index.get(rec[0])
        if (isinstance(entry, list) and len(entry) == 3 and isinstance(entry[2], str) and entry[2]
                and rec[3][:len(entry[2])] != entry[2] and rec[2] <= DELTA_MAX_FILE_BYTES):
            data = _read_bytes(real_path[rec[0]])
            flavour = _eol_flavour(data, entry[2])
            if flavour:
                converted = _apply_flavour(data, flavour)
                fixed.append((rec[0], rec[1], len(converted), hashlib.sha256(converted).hexdigest()))
                flavours[rec[0]] = flavour
                continue
        fixed.append(rec)
    return fixed, flavours


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as err:
        raise PackError(f"Cannot read {path}: {err.strerror}") from None


def _verify_old(base: Path, header: dict, normalize_eol: bool = False, ignore_empty_dirs: bool = False) -> tuple:
    """Check ``base`` against the pack; returns (scan, records, flavours, notes).

    Strict by default. With ``normalize_eol`` files that differ only by line endings are accepted (``flavours``
    says which way); with ``ignore_empty_dirs`` folders that hold no managed file may differ. In both cases the
    full old fingerprint is still checked, on the hashes of the files as the pack's old folder had them.
    """
    scan = scan_tree(base)
    records = hash_scan(scan)
    if _tree_matches(scan.dirs, records, header, "old"):
        return scan, records, {}, []
    if normalize_eol or ignore_empty_dirs:
        fixed, flavours = _eol_normalised_records(scan, records, header) if normalize_eol else (records, {})
        dirs, notes = scan.dirs, []
        if ignore_empty_dirs:
            pack_dirs = sorted(set(header[_hash_key(header, "old_dirs")[0]]) - {""})
            extra, missing = sorted(set(scan.dirs) - set(pack_dirs)), sorted(set(pack_dirs) - set(scan.dirs))
            if extra:
                notes.append(f"{len(extra)} folder(s) with no managed file are not in the pack and are dropped: "
                             + ", ".join(_ascii(repr(name)) for name in extra[:5]))
            if missing:
                notes.append(f"{len(missing)} empty folder(s) from the pack are created: "
                             + ", ".join(_ascii(repr(name)) for name in missing[:5]))
            dirs = pack_dirs
        if (flavours or dirs is not scan.dirs) and _tree_matches(dirs, fixed, header, "old"):
            if flavours:
                notes.insert(0, f"{len(flavours)} file(s) differ from the pack's old folder only by line endings; "
                                f"they are read as the pack had them and the new folder gets the packed endings.")
            return TreeScan(dirs, scan.files, scan.unmanaged), fixed, flavours, notes
    dirs_key, with_mode = _hash_key(header, "old_dirs")
    mine = dir_hashes(scan.dirs, records, with_mode)
    expected = header[dirs_key]
    differing = sorted(key for key in set(mine) | set(expected) if mine.get(key) != expected.get(key))
    shown = ", ".join(repr(key or ".") for key in differing[:DIAG_LIST_LIMIT])
    more = f" (and {len(differing) - DIAG_LIST_LIMIT} more)" if len(differing) > DIAG_LIST_LIMIT else ""
    files = _file_differences(scan, records, header, with_mode)
    file_text = ""
    if files:
        file_text = "\nDiffering files:\n  " + "\n  ".join(files[:DIAG_LIST_LIMIT])
        if len(files) > DIAG_LIST_LIMIT:
            file_text += f"\n  ... and {len(files) - DIAG_LIST_LIMIT} more"
    elif not isinstance(header.get("old_index"), dict):
        file_text = "\nThis pack has no file list, so single files cannot be named"
        file_text += (" and --normalize-eol cannot work; re-make the pack to get one." if normalize_eol
                      else "; re-make the pack to get one.")
    pack_dirs = set(expected) - {""}
    here_dirs = set(scan.dirs)
    for label, names in (("Folder not in the pack's old folder", sorted(here_dirs - pack_dirs)),
                         ("Folder missing here", sorted(pack_dirs - here_dirs))):
        if names:
            file_text += f"\n{label} (empty folders are part of the fingerprint): " + ", ".join(
                _ascii(repr(name)) for name in names[:DIAG_LIST_LIMIT])
    if not normalize_eol and any("line endings differ only" in line for line in files):
        file_text += "\nHint: add --normalize-eol to accept files that differ only by line endings."
    only_folders = not any(line.startswith(("missing in this folder", "extra in this folder")) for line in files)
    if (not ignore_empty_dirs and only_folders
            and any(line.startswith("Folder ") for line in file_text.split("\n"))):
        file_text += "\nHint: add --ignore-empty-dirs to accept folders that hold no managed file."
    raise PackError(
        f"{base} does not match the old folder this delta pack was made from "
        f"({header['old_name']}); nothing was changed.\n"
        f"Differing or missing folders: {shown or 'none found at folder level'}{more}{file_text}")


def _build_new_tree(temp: Path, header: dict, data: list, base: Path, scan: TreeScan, records: list,
                    eol_flavours: dict = None) -> None:
    """Create the new tree inside ``temp`` from the verified old tree plus the pack.

    Files in ``eol_flavours`` are read with the line endings the pack's old folder had ('lf' or 'crlf').
    """
    old_dirs = set(scan.dirs)
    new_dirs = (old_dirs - set(header["rm"])) | set(header["mk"])
    if _case_insensitive_fs():
        new_files = ({item.rel for item in scan.files} - {op[1] for op in header["ops"] if op[0] == "d"}
                     | {op[1] for op in header["ops"] if op[0] != "d"})
        clashes = _case_collisions(sorted(new_dirs) + sorted(new_files))
        if clashes:
            raise PackError("The new folder has names that differ only in case, which this system cannot hold: "
                            + "; ".join(clashes[:5]))
    for rel in sorted(new_dirs):
        temp.joinpath(*rel.split("/")).mkdir(parents=True, exist_ok=True)
    by_path = {rec[0]: rec for rec in records}
    real_path = {item.rel: item.full for item in scan.files}  # names are NFC-normalised; read the real on-disk path
    by_short: dict = {}
    for rec in records:
        by_short.setdefault(rec[3][:32], rec[0])

    flavours = eol_flavours or {}

    def old_bytes_of(rel: str) -> bytes:
        raw = _read_bytes(real_path[rel])
        return _apply_flavour(raw, flavours[rel]) if rel in flavours else raw

    def copy_old(rel: str, destination: Path) -> None:
        if rel in flavours:
            destination.write_bytes(old_bytes_of(rel))
        else:
            shutil.copyfile(real_path[rel], destination)

    deleted = {op[1] for op in header["ops"] if op[0] == "d"}
    touched = {op[1] for op in header["ops"] if op[0] != "d"}

    pack_modes = header.get("modes", True)

    def place(rel: str, content: bytes, mode: int, sha: str, fallback: int = 0o644) -> None:
        if hashlib.sha256(content).hexdigest() != sha:
            raise PackError(f"File {rel} failed its checksum after rebuilding; the pack is damaged.")
        destination = temp.joinpath(*rel.split("/"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with open(destination, "xb") as handle:
            handle.write(content)
        if os.name != "nt":
            os.chmod(destination, _file_mode(pack_modes, mode, fallback))

    for rec in records:
        if rec[0] in deleted or rec[0] in touched:
            continue
        destination = temp.joinpath(*rec[0].split("/"))
        copy_old(rec[0], destination)
        if os.name != "nt":
            os.chmod(destination, rec[1] & 0o777)
    for op in header["ops"]:
        kind, rel = op[0], op[1]
        if kind == "d":
            if rel not in by_path:
                raise PackError(f"Pack deletes {rel}, which the old folder does not have.")
        elif kind == "c":
            if rel not in by_path:
                raise PackError(f"Pack changes the mode of {rel}, which the old folder does not have.")
            destination = temp.joinpath(*rel.split("/"))
            copy_old(rel, destination)
            if os.name != "nt":
                os.chmod(destination, _file_mode(pack_modes, op[2], by_path[rel][1]))
        elif kind == "w":
            place(rel, data[op[5]], op[2], op[4], by_path[rel][1] & 0o777 if rel in by_path else 0o644)
        elif kind == "x":
            source = by_short.get(op[5])
            if source is None:
                raise PackError(f"Pack copies content for {rel} that the old folder does not have.")
            place(rel, old_bytes_of(source), op[2], op[4], by_path[source][1] & 0o777)
        elif kind == "p":
            if op[5] not in by_path:
                raise PackError(f"Pack patches {op[5]}, which the old folder does not have.")
            place(rel, apply_delta(old_bytes_of(op[5]), data[op[6]]), op[2], op[4], by_path[op[5]][1] & 0o777)
        else:
            raise PackError(f"Pack has an unknown operation {kind!r}.")


def _confirm(message: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    try:
        answer = input("Proceed? [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def _fsync_dir(path: Path) -> None:
    if os.name == "nt":
        return
    descriptor = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_atomic(path: Path, text: str) -> None:
    temp = path.with_name(path.name + ".tmp")
    with open(temp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)
    _fsync_dir(path.parent)


def _marker_text(header: dict, journal: list) -> str:
    return "\n".join([json.dumps(header, sort_keys=True)] + [json.dumps(entry) for entry in journal]) + "\n"


def _read_marker(path: Path) -> tuple:
    try:
        lines = path.read_text(encoding="utf-8").split("\n")
    except OSError as err:
        raise PackError(f"Cannot read the recovery marker {path}: {err.strerror}") from None
    if lines and lines[-1] == "":
        lines.pop()
    try:
        header = json.loads(lines[0])
        if not isinstance(header, dict) or "packid" not in header:
            raise ValueError("no packid")
    except (ValueError, IndexError):
        raise PackError(f"The recovery marker {path} is unreadable; inspect it by hand. Nothing was changed.") from None
    journal = []
    for position, line in enumerate(lines[1:], start=1):
        try:
            journal.append(json.loads(line))
        except ValueError:
            if position == len(lines) - 1:
                break  # torn final line: that move was never performed
            raise PackError(f"The recovery marker {path} is damaged; inspect it by hand.") from None
    return header, journal


def _journal_append(path: Path, entry: dict) -> None:
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(entry) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _rename_retry(source: Path, destination: Path) -> None:
    """os.rename; on Windows retry briefly, because antivirus/indexers can hold a just-written file for a moment."""
    for attempt in range(5):
        try:
            os.rename(source, destination)
            return
        except PermissionError:
            if os.name != "nt" or attempt == 4:
                raise
            time.sleep(0.5)


def _unique_name(parent: Path, base_name: str, label: str) -> Path:
    stamp = _utc_stamp()
    number = 1
    while True:
        candidate = parent / f".{base_name}.{label}-{stamp}-{number}"
        if not os.path.lexists(candidate):
            return candidate
        number += 1


def _case_insensitive_fs() -> bool:
    return os.name == "nt" or sys.platform == "darwin"


def _name_case_flag() -> int:
    return re.IGNORECASE if _case_insensitive_fs() else 0


def _same_name(left: str, right: str) -> bool:
    return left.casefold() == right.casefold() if _case_insensitive_fs() else left == right


def _stale_temps(base: Path) -> list:
    """Temporary build folders of an interrupted run that left no marker (for example after SIGKILL)."""
    pattern = re.compile(r"^\." + re.escape(base.name) + r"\.pack-new-[0-9A-F]{8}$", _name_case_flag())
    return [entry for entry in sorted(base.parent.iterdir()) if pattern.match(entry.name)]


def _find_markers(base: Path) -> list:
    found = []
    if not base.parent.is_dir():
        return found
    for entry in sorted(base.parent.iterdir()):
        match = MARKER_RE.match(entry.name)
        if match and _same_name(match.group("base"), base.name):
            found.append(entry)
    return found


def _replay_back(journal: list, backup: Path, holder: Path) -> None:
    """Move journaled unmanaged entries from ``holder`` (temp/failed tree) back into the backup (idempotent)."""
    for entry in reversed(journal):
        source = backup.joinpath(*entry["rel"].split("/"))
        current = holder.joinpath(*entry["rel"].split("/"))
        if os.path.lexists(source):
            if os.path.lexists(current):
                raise PackError(f"Both {source} and {current} exist; resolve by hand. Nothing was deleted.")
            continue
        if os.path.lexists(current):
            os.rename(current, source)


def _unreturned(journal: list, backup: Path, holder: Path) -> bool:
    return any(
        os.path.lexists(holder.joinpath(*e["rel"].split("/"))) and not os.path.lexists(backup.joinpath(*e["rel"].split("/")))
        for e in journal)


def recover(base: Path, same_run: bool = False, log=print) -> bool:
    """Finish or roll back an interrupted replace of ``base`` using only the marker and the filesystem state.

    Decides from the observed existence of base, backup and temp (never from the phase alone), and refuses
    (PackError) in any state it does not know. Returns True when a marker was processed.
    """
    markers = _find_markers(base)
    if not markers:
        return False
    if len(markers) > 1:
        raise PackError("More than one recovery marker exists for " + str(base) + ": "
                        + ", ".join(m.name for m in markers) + ". Resolve by hand.")
    marker = markers[0]
    header, journal = _read_marker(marker)
    pack_id = header["packid"]
    parent, name = base.parent, base.name
    backup = parent / f".{name}.pack-old-{pack_id}"
    temp = parent / f".{name}.pack-new-{pack_id}"
    failed = parent / f".{name}.pack-failed-{pack_id}"
    has_new, has_failed = os.path.lexists(temp), os.path.lexists(failed)
    if has_new and has_failed:
        raise PackError(f"Both {temp} and {failed} exist; resolve by hand. Nothing was deleted.")
    holder = temp if has_new else (failed if has_failed else None)
    have_base, have_backup = os.path.lexists(base), os.path.lexists(backup)

    def finish_holder() -> None:
        if holder is None:
            return
        if holder == failed and not same_run:
            terminal = _unique_name(parent, name, "FAILED")
            os.rename(holder, terminal)
            log(f"The unusable new tree was kept at {terminal} (the tool never deletes it).")
        else:
            shutil.rmtree(holder, ignore_errors=True)

    def roll_forward() -> None:
        if header.get("keep_backup"):
            terminal = _unique_name(parent, name, "BACKUP")
            os.rename(backup, terminal)
            log(f"The previous folder was kept at {terminal}.")
        else:
            problems = _rmtree_force(backup)
            if problems:
                log("Could not delete part of the old backup (the replace itself succeeded): " + "; ".join(problems[:3])
                    + f". The recovery marker {marker.name} was kept; remove {backup.name} by hand, then the marker.")
                return
        marker.unlink()
        _fsync_dir(parent)

    if not have_backup:  # R1
        if not have_base:
            raise PackError(f"{base} does not exist and no backup was found for marker {marker.name}; "
                            f"inspect {parent} by hand. Nothing was changed.")
        if holder is not None and _unreturned(journal, backup, holder):
            raise PackError(f"{holder} still holds moved entries (for example .git) that are not returned; "
                            f"inspect by hand. Nothing was deleted.")
        finish_holder()
        marker.unlink()
        _fsync_dir(parent)
        log(f"Recovery: cleaned up leftovers of an earlier run for {base}.")
        return True
    if not have_base and holder is not None:  # R2
        _replay_back(journal, backup, holder)
        os.rename(backup, base)
        finish_holder()
        marker.unlink()
        _fsync_dir(parent)
        log(f"Recovery: rolled back; {base} is the original folder again.")
        return True
    if have_base and holder is None:  # R3
        if header.get("phase") == "committed":
            roll_forward()
            log(f"Recovery: finished cleaning up after the completed replace of {base}.")
            return True
        verified = False
        if not same_run:  # a failure in this very run always rolls back; a later recovery re-verifies
            scan = scan_tree(base)
            records = hash_scan(scan)
            verified = _tree_matches(scan.dirs, records, header, "new")
        if verified:
            header["phase"] = "committed"
            _write_atomic(marker, _marker_text(header, journal))
            roll_forward()
            log(f"Recovery: the replace of {base} had completed and verified; cleaned up.")
            return True
        os.rename(base, failed)
        holder = failed
        _replay_back(journal, backup, holder)
        os.rename(backup, base)
        finish_holder()
        marker.unlink()
        _fsync_dir(parent)
        log(f"Recovery: the swapped folder failed verification; {base} is the original folder again.")
        return True
    raise PackError(f"Unexpected state for {base}: base {'present' if have_base else 'missing'}, "
                    f"backup {'present' if have_backup else 'missing'}, temp {'present' if holder else 'missing'}. "
                    f"Nothing was changed; inspect {parent} (marker {marker.name}) by hand.")


def _rmtree_force(path: Path) -> list:
    problems: list = []

    def onerror(func, target, exc_info):
        try:
            os.chmod(os.path.dirname(target), 0o700)
            os.chmod(target, 0o700)
            func(target)
        except OSError as err:
            problems.append(f"{target}: {err.strerror}")

    shutil.rmtree(path, onerror=onerror)
    return problems


def _plan_unmanaged(scan: TreeScan, new_dirs: set, new_files: set, discard: bool) -> tuple:
    carry, dropped, problems = [], [], []
    for item in scan.unmanaged:
        if item.rel in new_files or item.rel in new_dirs:
            problems.append(f"{item.rel} ({item.kind}) sits where the new folder has a managed path")
            continue
        parent = item.rel.rpartition("/")[0]
        if parent == "" or parent in new_dirs:
            carry.append(item.rel)
        elif item.kind == "cache" or discard:
            dropped.append(item.rel)
        else:
            problems.append(f"{item.rel} ({item.kind}) is inside a folder the new version deletes; "
                            f"re-run with --discard-unmanaged to drop it")
    return carry, dropped, problems


def _stat_snapshot(scan: TreeScan, base: Path) -> dict:
    """rel -> (size, mtime_ns, real on-disk path parts); the real parts matter when a name is not NFC on disk."""
    return {item.rel: (item.size, item.mtime_ns, item.full.relative_to(base).parts) for item in scan.files}


def _check_backup(backup: Path, snapshot: dict, carry: list, dropped: list) -> None:
    """After the base was renamed away: confirm nothing drifted since verification."""
    for rel, (size, mtime_ns, parts) in snapshot.items():
        try:
            info = os.lstat(backup.joinpath(*parts))
        except OSError:
            raise PackError(f"{rel} disappeared while the replace was starting") from None
        if (info.st_size, info.st_mtime_ns) != (size, mtime_ns):
            raise PackError(f"{rel} changed while the replace was starting")
    now = {item.rel for item in scan_tree(backup).unmanaged}
    unexpected = now - set(carry) - set(dropped)
    if unexpected:
        raise PackError("New unmanaged entries appeared while the replace was starting: "
                        + ", ".join(sorted(unexpected)[:5]))


def _block_signals():
    saved = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            saved[sig] = signal.signal(sig, signal.SIG_IGN)
        except ValueError:  # not the main thread
            pass
    return saved


def _restore_signals(saved: dict) -> None:
    for sig, handler in saved.items():
        signal.signal(sig, handler)


def _raise_interrupt(signum, frame):
    raise KeyboardInterrupt


def _commit_replace(base: Path, temp: Path, pack_id: str, header: dict, scan: TreeScan, carry: list,
                    dropped: list, keep_backup: bool, log) -> None:
    parent, name = base.parent, base.name
    backup = parent / f".{name}.pack-old-{pack_id}"
    marker = parent / f".{name}.pack-state-{pack_id}.json"
    if os.path.lexists(backup) or marker.exists():
        raise PackError(f"Leftovers of an earlier run exist ({backup.name} / {marker.name}); run recovery first.")
    marker_header = {"packid": pack_id, "phase": "begin", "keep_backup": bool(keep_backup),
                     "new_root": header["new_root"], "new_files": header["new_files"], "base": name}
    for key in ("new_root_nm", "modes"):
        if key in header:
            marker_header[key] = header[key]
    journal: list = []
    snapshot = _stat_snapshot(scan, base)
    _write_atomic(marker, _marker_text(marker_header, journal))
    saved = _block_signals()
    try:
        _crash("after_marker")
        try:
            _rename_retry(base, backup)
        except OSError as err:
            marker.unlink()
            raise PackError(f"Cannot move {base} aside ({err.strerror}); it may be a mount point or busy. "
                            f"Nothing was changed. Use --out DIR to build the new folder elsewhere.") from None
        _crash("after_rename_base")
        _check_backup(backup, snapshot, carry, dropped)
        for number, rel in enumerate(carry, start=1):
            _journal_append(marker, {"rel": rel})
            journal.append({"rel": rel})
            os.rename(backup.joinpath(*rel.split("/")), temp.joinpath(*rel.split("/")))
            _crash(f"after_move_{number}")
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            info = os.stat(backup)
            for current, dirnames, filenames in os.walk(temp):
                for item in [current] + [os.path.join(current, n) for n in dirnames + filenames]:
                    os.lchown(item, info.st_uid, info.st_gid)
            log("Running as root: the new tree was given the owner of the old folder.")
        if os.name != "nt":
            os.chmod(temp, stat.S_IMODE(os.stat(backup).st_mode))
        _crash("before_swap")
        _rename_retry(temp, base)
        _crash("after_swap")
        _fsync_dir(parent)
        final = scan_tree(base)
        final_records = hash_scan(final)
        if not _tree_matches(final.dirs, final_records, header, "new"):
            raise PackError("The swapped folder failed its final verification.")
        marker_header["phase"] = "committed"
        _write_atomic(marker, _marker_text(marker_header, journal))
        _crash("after_committed")
    except SimulatedCrash:
        raise
    except BaseException:
        try:
            recover(base, same_run=True, log=log)
        except PackError as err:
            log(f"Rollback needs attention: {err}")
        raise
    finally:
        _restore_signals(saved)
    problems = []
    if keep_backup:
        terminal = _unique_name(parent, name, "BACKUP")
        os.rename(backup, terminal)
        log(f"The previous folder was kept at {terminal}.")
    else:
        problems = _rmtree_force(backup)
    if problems:
        log("Could not delete part of the old backup (the replace itself succeeded): " + "; ".join(problems[:3]))
    else:
        marker.unlink()
        _fsync_dir(parent)


def apply_delta_pack(pack_path: Path, base: Path, out_dir=None, assume_yes: bool = False, keep_backup: bool = False,
                     discard_unmanaged: bool = False, verify_only: bool = False,
                     max_unpacked_mb: int = DEFAULT_MAX_UNPACKED_MB, log=print,
                     normalize_eol: bool = False, ignore_empty_dirs: bool = False) -> UnpackResult:
    """Verify ``base`` against a delta pack, build the new tree, and replace ``base`` (or build under ``out_dir``).

    Raises:
        PackError: base does not match the pack, an unmanaged entry blocks the replace, or any check fails.
            In every failure case ``base`` is left exactly as it was.
    """
    base = Path(os.path.abspath(base))
    if out_dir is None and recover(base, log=log):
        return UnpackResult(base, 0, 0, ["Recovery finished; run the command again to apply the pack."], True)
    pack_id, header, data = _read_delta_pack(Path(pack_path), max_unpacked_mb)
    if base.is_symlink() or getattr(os.path, "isjunction", lambda _p: False)(base):
        raise PackError(f"{base} is a symlink; pass the real folder path.")
    scan, records, eol_flavours, notes = _verify_old(base, header, normalize_eol, ignore_empty_dirs)
    log(f"Old folder {base} matches {header['old_name']} ({len(records)} files).")
    if verify_only or out_dir is not None:
        for note in notes:
            log(note)
    if verify_only:
        return UnpackResult(base, len(records), len(scan.dirs), ["Verified only; nothing was changed."])

    counts: dict = {}
    for op in header["ops"]:
        counts[op[0]] = counts.get(op[0], 0) + 1
    summary = (f"{header['old_name']} -> {header['new_name']}: {counts.get('w', 0)} added/replaced, "
               f"{counts.get('p', 0)} patched, {counts.get('x', 0)} copied, {counts.get('c', 0)} mode changes, "
               f"{counts.get('d', 0)} deleted, {len(header['mk'])} folders added, {len(header['rm'])} removed")

    if out_dir is not None:
        out_dir = Path(out_dir)
        target = out_dir / header["new_name"]
        if os.path.lexists(target):
            raise PackError(f"{target} already exists. Move or delete it first.")
        temp = Path(tempfile.mkdtemp(prefix=f".{header['new_name']}.unpacking-", dir=out_dir))
        try:
            _build_new_tree(temp, header, data, base, scan, records, eol_flavours)
            built = scan_tree(temp)
            built_records = hash_scan(built)
            if not _tree_matches(built.dirs, built_records, header, "new"):
                raise PackError("The rebuilt folder failed its final verification; nothing was written.")
            os.chmod(temp, _default_dir_mode())
            os.rename(temp, target)
        except BaseException:
            shutil.rmtree(temp, ignore_errors=True)
            raise
        return UnpackResult(target, len(built_records), len(built.dirs), [summary])

    parent = base.parent
    temp = parent / f".{base.name}.pack-new-{pack_id}"
    for entry in sorted(parent.iterdir()):
        if re.match(r"^\." + re.escape(base.name) + r"\.(FAILED|BACKUP)-", entry.name):
            log(f"Note: {entry} is a folder kept by an earlier run; this tool never deletes it.")
    stale = _stale_temps(base)
    if stale:
        names = ", ".join(str(entry) for entry in stale)
        if not _confirm(f"Leftover temporary folder(s) of an interrupted run: {names}. They hold no marker, so "
                        f"nothing depends on them. Remove them?", assume_yes):
            raise PackError("Leftover temporary folder(s) found; remove them by hand or re-run with --yes.")
        for entry in stale:
            shutil.rmtree(entry, ignore_errors=True)
    old_dirs = set(scan.dirs)
    new_dirs = (old_dirs - set(header["rm"])) | set(header["mk"])
    new_files_guess = {op[1] for op in header["ops"] if op[0] in ("w", "x", "p", "c")}
    new_files_guess |= {rec[0] for rec in records} - {op[1] for op in header["ops"] if op[0] == "d"}
    carry, dropped, problems = _plan_unmanaged(scan, new_dirs, new_files_guess, discard_unmanaged)
    if problems:
        raise PackError("Cannot replace safely; nothing was changed:\n  " + "\n  ".join(problems))
    free = shutil.disk_usage(parent).free
    if free < header["new_bytes"] * 1.05 + (64 << 20):
        raise PackError(f"Not enough free space next to {base}: need about {header['new_bytes'] // (1 << 20)} MiB, "
                        f"have {free // (1 << 20)} MiB.")

    previous = signal.getsignal(signal.SIGTERM)
    try:
        signal.signal(signal.SIGTERM, _raise_interrupt)
    except ValueError:
        previous = None
    os.mkdir(temp)
    try:
        _build_new_tree(temp, header, data, base, scan, records, eol_flavours)
        built = scan_tree(temp)
        built_records = hash_scan(built)
        if not _tree_matches(built.dirs, built_records, header, "new"):
            raise PackError("The rebuilt folder failed its final verification; the old folder was not touched.")
        message = (f"{summary}\n" + "".join(f"  {note}\n" for note in notes) + f"  {len(carry)} unmanaged entr{'y' if len(carry) == 1 else 'ies'} "
                   f"(such as .git) will be moved across, {len(dropped)} cache entr"
                   f"{'y' if len(dropped) == 1 else 'ies'} dropped.\n  {base} will be REPLACED by the new version.")
        log(message)
        if not _confirm(message, assume_yes):
            raise PackError("Cancelled; the old folder was not touched.")
        _commit_replace(base, temp, pack_id, header, scan, carry, dropped, keep_backup, log)
    except SimulatedCrash:
        raise
    except BaseException:
        if os.path.lexists(temp) and not _find_markers(base):
            shutil.rmtree(temp, ignore_errors=True)
        raise
    finally:
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)
    return UnpackResult(base, len(built_records), len(built.dirs), [summary])


# ----------------------------------------------------------------------------------------------
# Preflight
# ----------------------------------------------------------------------------------------------

def _os_install_hint() -> str:
    system = platform.system()
    if system == "Darwin":
        return "brew install xz  (then reinstall Python, e.g. brew reinstall python)"
    if system == "Linux":
        release = ""
        try:
            release = Path("/etc/os-release").read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            pass
        if any(word in release for word in ("debian", "ubuntu")):
            return ("sudo apt-get install -y liblzma-dev  (then rebuild Python if it is pyenv/source built), "
                    "or install the distro package: sudo apt-get install -y python3")
        if any(word in release for word in ("rhel", "fedora", "centos", "rocky", "alma")):
            return "sudo dnf install -y xz-devel  (then rebuild Python if it is pyenv/source built)"
        return "install the xz/liblzma development package for your distribution, then rebuild Python"
    return "install a Python build that includes the lzma module (python.org installers do); conda: conda install xz"


def _available_memory_mb():
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError):
        pass
    return None


def preflight(mode: str, paths: dict, options: dict) -> list:
    """Collect every problem before any work starts; returns a list of Problem (empty when all is well).

    Args:
        mode: 'pack-a', 'pack-c', 'unpack' or 'apply'.
        paths: the folders/files involved (keys: source, old, new, pack, base, out_dir).
        options: parsed options (dict_mb, out).
    """
    problems: list = []
    if sys.version_info < MIN_PYTHON:
        problems.append(Problem("Python is too old", f"Found {platform.python_version()}, need 3.8 or newer.",
                                "install Python 3.8+"))
    if lzma is None:
        problems.append(Problem("Python module 'lzma' is missing",
                                "This Python was built without liblzma; v2 packs need it.", _os_install_hint()))
    if zlib is None:
        problems.append(Problem("Python module 'zlib' is missing", "Needed to read format 1 packs.",
                                "install zlib development files and rebuild Python (Debian: zlib1g-dev)"))
    for key in ("source", "old", "new", "base"):
        path = paths.get(key)
        if path is not None and not Path(path).is_dir():
            problems.append(Problem(f"Folder not found: {path}", f"The {key} folder must exist."))
    pack = paths.get("pack")
    if pack is not None and not Path(pack).is_file():
        problems.append(Problem(f"Pack file not found: {pack}", "Pass any one part of the pack."))
    elif pack is not None:
        try:
            _collect_parts(Path(pack))
        except PackError as err:
            problems.append(Problem("Pack parts are missing or damaged", str(err), "copy every part again"))
    out_dir = paths.get("out_dir")
    if out_dir is not None:
        if not Path(out_dir).is_dir():
            problems.append(Problem(f"Output folder not found: {out_dir}", "Create it or choose another."))
        elif not os.access(out_dir, os.W_OK):
            problems.append(Problem(f"Cannot write to {out_dir}", "Choose a writable output folder."))
    if mode == "apply":
        base = paths.get("base")
        if base is not None and Path(base).is_dir():
            real = Path(os.path.abspath(base))
            if not os.access(real.parent, os.W_OK):
                problems.append(Problem(f"Cannot write next to {real}", "The new tree is built beside the old one."))
            if os.path.ismount(real):
                problems.append(Problem(f"{real} is a mount point", "It cannot be renamed.", "use --out DIR"))
            try:
                cwd = Path.cwd().resolve()
                if cwd == real.resolve() or real.resolve() in cwd.parents:
                    problems.append(Problem("The current directory is inside the folder to replace",
                                            "Your shell would be left in a deleted folder.",
                                            f"cd elsewhere first, e.g. cd {real.parent}"))
            except OSError:
                pass
    if mode in ("pack-a", "pack-c"):
        free_mb = _available_memory_mb()
        need = min(MAX_DICT_MB, options.get("dict_mb") or DEFAULT_DICT_MB) * 7
        if free_mb is not None and free_mb < need:
            problems.append(Problem("Low memory warning (not blocking)",
                                    f"Packing with this dictionary can use about {need} MiB; about {free_mb} MiB "
                                    f"is available.", "pass a smaller --dict-mb"))
    return problems


def _format_problems(problems: list) -> str:
    lines = [f"PREFLIGHT: {len(problems)} problem(s) found; nothing was changed."]
    for number, problem in enumerate(problems, start=1):
        lines.append(f"  {number}. {problem.title}")
        if problem.detail:
            lines.append(f"     {problem.detail}")
        if problem.fix:
            lines.append(f"     Fix: {problem.fix}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------------------------------

def _print_pack_result(result: PackResult, kind: str) -> None:
    stats = result.stats
    print(f"Packed {result.file_count} file(s) and {result.dir_count} folder(s), {result.total_bytes} bytes, "
          f"into {len(result.parts)} part(s) ({stats['encoding']}, dictionary {stats['dict_bytes'] >> 20} MiB):")
    for part in result.parts[:5]:
        print(f"  {part}  ({part.stat().st_size} bytes)")
    if len(result.parts) > 5:
        print(f"  ... {len(result.parts) - 5} more part(s), the last is {result.parts[-1].name}")
    if kind == "C":
        shown = ", ".join(f"{key}={stats[key]}" for key in ("keep", "add", "modify", "delta", "copy", "chmod", "delete",
                                                            "mk_dirs", "rm_dirs"))
        print(f"Operations: {shown}")
    for label, items in (("Excluded/unmanaged", result.excluded[:10]), ("Skipped", result.skipped),
                         ("WARNING", result.warnings)):
        for item in items:
            print(f"{label}: {item}")
    if len(result.excluded) > 10:
        print(f"Excluded/unmanaged: ... and {len(result.excluded) - 10} more")


def main(argv=None) -> int:
    """Command-line entry point.

    Returns:
        0 on success, 1 on a reported error, 2 when no argument is given, 3 when the preflight finds problems.
    """
    parser = argparse.ArgumentParser(
        prog="pack_unpack.py",
        description="Pack a folder (or the difference between two folders) into copy-paste-safe text parts.",
        epilog=USAGE_TEXT, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", help="folder | old-folder new-folder | pack part file")
    parser.add_argument("--base", help="old folder a delta pack (.dpack) is applied to")
    parser.add_argument("--out", help="build the new folder under this directory instead of replacing --base")
    parser.add_argument("--output-dir", help="directory for written pack parts (default: current directory)")
    parser.add_argument("--encoding", choices=("base32", "base64"), default="base32",
                        help="text encoding of new packs (base32 is case-tolerant; base64 gives fewer parts)")
    parser.add_argument("--dict-mb", type=int, help=f"LZMA dictionary cap in MiB (default {DEFAULT_DICT_MB}, "
                        f"max {MAX_DICT_MB}); unpacking needs about this much RAM")
    parser.add_argument("--max-unpacked-mb", type=int, default=DEFAULT_MAX_UNPACKED_MB, help="unpacked size safety limit")
    parser.add_argument("--yes", action="store_true", help="do not ask before replacing --base")
    parser.add_argument("--keep-backup", action="store_true", help="keep the previous folder after a replace")
    parser.add_argument("--discard-unmanaged", action="store_true",
                        help="allow dropping VCS/symlink entries that sit in folders the new version deletes")
    parser.add_argument("--normalize-eol", action="store_true",
                        help="accept a --base whose files differ from the pack's old folder only by line endings "
                             "(CRLF vs LF, either way); the new folder gets the packed endings")
    parser.add_argument("--ignore-empty-dirs", action="store_true",
                        help="accept a --base whose folders that hold no file differ from the pack's old folder "
                             "(git does not keep empty folders); the new folder gets the packed folders")
    parser.add_argument("--verify-only", action="store_true", help="only check that --base matches the delta pack")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # a redirected Windows stream may be cp1252; never crash on a name
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    if sys.version_info < MIN_PYTHON:
        print(f"ERROR: Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required, found {platform.python_version()}.",
              file=sys.stderr)
        return 3
    if not args.paths:
        print(USAGE_TEXT, file=sys.stderr)
        return 2

    out_dir = Path(args.output_dir) if args.output_dir else Path.cwd()
    targets = [Path(p).expanduser() for p in args.paths]
    try:
        if len(targets) == 2:
            mode, paths = "pack-c", {"old": targets[0], "new": targets[1], "out_dir": out_dir}
        elif len(targets) == 1 and targets[0].is_dir():
            mode, paths = "pack-a", {"source": targets[0], "out_dir": out_dir}
        elif len(targets) == 1 and (targets[0].is_file() or args.base):
            if args.base or (targets[0].is_file() and targets[0].suffix == ".dpack") or ".dpack-" in targets[0].name:
                mode, paths = "apply", {"pack": targets[0], "base": Path(args.base) if args.base else None,
                                        "out_dir": Path(args.out) if args.out else None}
            else:
                mode, paths = "unpack", {"pack": targets[0], "out_dir": out_dir}
        elif len(targets) == 1:
            raise PackError(f"Not found: {targets[0]}\n\n{USAGE_TEXT}")
        else:
            raise PackError("Pass one folder, two folders (old new), or one pack part.\n\n" + USAGE_TEXT)
        if mode == "apply" and paths["base"] is None:
            raise PackError("A delta pack needs --base <old folder>.")
        problems = preflight(mode, paths, {"dict_mb": args.dict_mb, "out": args.out})
        blocking = [p for p in problems if "not blocking" not in p.title]
        for problem in problems:
            if problem not in blocking:
                print(f"Note: {problem.title}: {problem.detail}", file=sys.stderr)
        if blocking:
            print(_format_problems(blocking), file=sys.stderr)
            return 3
        if mode == "pack-a":
            _print_pack_result(pack_folder(paths["source"], out_dir, args.encoding, args.dict_mb), "A")
        elif mode == "pack-c":
            _print_pack_result(pack_delta(paths["old"], paths["new"], out_dir, args.encoding, args.dict_mb), "C")
        elif mode == "unpack":
            result = unpack(paths["pack"], out_dir, args.max_unpacked_mb)
            print(f"Unpacked {result.file_count} file(s) and {result.dir_count} folder(s) into {result.target}")
            for warning in result.warnings:
                print(f"Note: {warning}")
        else:
            result = apply_delta_pack(paths["pack"], paths["base"], paths["out_dir"], args.yes, args.keep_backup,
                                      args.discard_unmanaged, args.verify_only, args.max_unpacked_mb,
                                      normalize_eol=args.normalize_eol, ignore_empty_dirs=args.ignore_empty_dirs)
            print(f"Done: {result.target} ({result.file_count} file(s), {result.dir_count} folder(s)).")
            for warning in result.warnings:
                print(f"Note: {warning}")
    except PackError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    except OSError as err:
        print(f"ERROR: {err.strerror or err}: {err.filename or ''}".rstrip(": "), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted; any temporary folder was removed and the old folder was not touched.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
