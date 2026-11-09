#!/usr/bin/env python3
"""Pack a folder into copy-paste-safe text parts and unpack them again.

Pack (writes into the current directory):
    python3 pack_unpack.py /cmd/git-cmd
    -> git-cmd.pack                      when everything fits in one part
    -> git-cmd.pack-1, git-cmd.pack-2 .. when it does not

Unpack (keep all parts in one folder and pass any one of them):
    python3 pack_unpack.py git-cmd.pack-1
    -> ./git-cmd/

Every file is stored byte for byte (text, .py, binary, dotfiles), except
system and cache entries such as .git, .DS_Store and __pycache__. The folder
is zlib-compressed and written as base32 text (only A-Z and 2-7), split into
parts that stay under 200,000 bytes even if saved with Windows line endings.
Unpacking ignores letter case, spaces, indentation, line wrapping, CRLF, BOMs,
UTF-16 saves, zero-width characters and any text outside BEGIN/END DATA.
Each part, the whole pack and every file carry a sha256; nothing is written
unless every check passes. Needs only the Python 3.8+ standard library.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import dataclasses
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import struct
import sys
import tempfile
import unicodedata
import zlib
from pathlib import Path

FORMAT_VERSION = 1
FORMAT_PREFIX = "PACK-UNPACK FORMAT"
FORMAT_LINE = f"{FORMAT_PREFIX} {FORMAT_VERSION}"
MAX_PART_BYTES = 200_000
LINE_WIDTH = 76
HEADER_BUDGET_BYTES = 2_048
# Sized as if every line ended in CRLF, so a part stays under the cap after a Windows save.
LINES_PER_PART = (MAX_PART_BYTES - HEADER_BUDGET_BYTES) // (LINE_WIDTH + 2)
MAX_UNPACKED_BYTES = 2 * 1024 ** 3
BASE32_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")
INVISIBLE_CHARS = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"))
EXCLUDED_DIR_NAMES = frozenset({
    ".git", ".hg", ".svn", ".bzr", "cvs", "__macosx", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".spotlight-v100", ".trashes",
    ".fseventsd", ".temporaryitems", "$recycle.bin", "system volume information",
})
EXCLUDED_FILE_NAMES = frozenset({".ds_store", "thumbs.db", "ehthumbs.db", "desktop.ini", "icon\r"})
EXCLUDED_FILE_PREFIXES = ("._",)
EXCLUDED_FILE_SUFFIXES = (".pyc", ".pyo")
WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{n}" for n in range(1, 10)}
    | {f"LPT{n}" for n in range(1, 10)}
)
WINDOWS_BAD_CHARS = frozenset('<>:"\\|?*')
PACK_NAME_RE = re.compile(r"^(?P<base>.+)\.pack(?:-(?P<num>[0-9]+))?$")
PART_RE = re.compile(r"^([0-9]+)\s+OF\s+([0-9]+)$", re.IGNORECASE)
USAGE_TEXT = """Pass a folder to pack, or a .pack / .pack-N file to unpack.
Output is written to the current directory. Use "python" instead of "python3" on Windows.

Examples:
  python3 /cmd/pack-unpack/pack_unpack.py /cmd/git-cmd     # writes ./git-cmd.pack (or ./git-cmd.pack-1, -2, ...)
  python3 /cmd/pack-unpack/pack_unpack.py git-cmd.pack     # recreates ./git-cmd/
  python3 /cmd/pack-unpack/pack_unpack.py git-cmd.pack-1   # multi-part: keep every part in the same folder"""


class PackError(Exception):
    """An expected failure with a message meant for the user (no traceback)."""


@dataclasses.dataclass
class PackResult:
    """Outcome of pack_folder: written part files plus what was left out and why."""

    parts: list[Path]
    file_count: int
    dir_count: int
    total_bytes: int
    excluded: list[str]
    skipped: list[str]
    warnings: list[str]


@dataclasses.dataclass
class UnpackResult:
    """Outcome of unpack: the recreated folder and any non-fatal notes."""

    target: Path
    file_count: int
    dir_count: int
    warnings: list[str]


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ascii(text: str) -> str:
    return text.encode("ascii", "replace").decode("ascii")


def _is_excluded_dir(name: str) -> bool:
    return name.casefold() in EXCLUDED_DIR_NAMES


def _is_excluded_file(name: str) -> bool:
    folded = name.casefold()
    return (
        folded in EXCLUDED_FILE_NAMES
        or folded.startswith(EXCLUDED_FILE_PREFIXES)
        or folded.endswith(EXCLUDED_FILE_SUFFIXES)
    )


def _windows_name_problem(rel_path: str) -> str | None:
    for part in rel_path.split("/"):
        if part.split(".")[0].rstrip(" ").upper() in WINDOWS_RESERVED_NAMES:
            return f"reserved Windows name '{part}'"
        if any(char in WINDOWS_BAD_CHARS or ord(char) < 32 for char in part):
            return f"character not allowed on Windows in '{part}'"
        if part.endswith((".", " ")):
            return f"name ends with a dot or space: '{part}'"
    return None


def _case_collisions(paths: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    collisions = []
    for path in paths:
        folded = path.casefold()
        if folded in seen:
            collisions.append(f"{seen[folded]} / {path}")
        else:
            seen[folded] = path
    return collisions


def _relative(root: Path, full: Path) -> str:
    return unicodedata.normalize("NFC", "/".join(full.relative_to(root).parts))


def _raise_walk_error(err: OSError) -> None:
    raise PackError(f"Cannot read folder {err.filename}: {err.strerror}")


def _collect_entries(root: Path) -> tuple[list[str], list[tuple[str, Path, int]], list[str], list[str]]:
    dirs: list[str] = []
    files: list[tuple[str, Path, int]] = []
    excluded: list[str] = []
    skipped: list[str] = []

    for current, dirnames, filenames in os.walk(root, onerror=_raise_walk_error, followlinks=False):
        current_path = Path(current)
        kept = []
        for name in sorted(dirnames):
            full = current_path / name
            rel = _relative(root, full)
            if _is_excluded_dir(name):
                excluded.append(rel + "/")
            elif full.is_symlink():
                skipped.append(f"{rel}/ (symlink)")
            else:
                kept.append(name)
                dirs.append(rel)
        dirnames[:] = kept

        for name in sorted(filenames):
            full = current_path / name
            rel = _relative(root, full)
            if _is_excluded_file(name):
                excluded.append(rel)
                continue
            try:
                mode = full.lstat().st_mode
            except OSError as err:
                raise PackError(f"Cannot read {full}: {err.strerror}") from None
            if stat.S_ISLNK(mode):
                skipped.append(f"{rel} (symlink)")
            elif not stat.S_ISREG(mode):
                skipped.append(f"{rel} (not a regular file)")
            else:
                files.append((rel, full, stat.S_IMODE(mode) & 0o777))

    all_paths = dirs + [rel for rel, _, _ in files]
    if len(set(all_paths)) != len(all_paths):
        raise PackError("Two names become identical after Unicode normalisation; rename one of them.")
    return dirs, files, excluded, skipped


def _existing_outputs(out_dir: Path, folder: str) -> list[Path]:
    found = []
    for candidate in out_dir.iterdir():
        match = PACK_NAME_RE.match(candidate.name)
        if match and match.group("base") == folder:
            found.append(candidate)
    return sorted(found)


def _restore_hint(folder: str, total: int) -> str:
    if total == 1:
        return f"save this text as {folder}.pack, then run: python3 pack_unpack.py {folder}.pack"
    return (
        f"save each of the {total} parts as {folder}.pack-<part number> in one folder, "
        f"then run: python3 pack_unpack.py {folder}.pack-1"
    )


def _render_part(folder: str, pack_id: str, number: int, total: int,
                 chunk_lines: list[str], total_sha: str) -> str:
    header = [
        FORMAT_LINE,
        f"FOLDER: {_ascii(folder)}",
        f"PACK ID: {pack_id}",
        f"PART: {number} OF {total}",
        f"PART SHA256: {_sha256_hex(''.join(chunk_lines).encode('ascii'))}",
        f"TOTAL SHA256: {total_sha}",
        f"RESTORE: {_ascii(_restore_hint(folder, total))}",
        "BEGIN DATA",
    ]
    return "\n".join(header + chunk_lines + ["END DATA", ""])


def _decode_text(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16", errors="replace")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    return text.translate(INVISIBLE_CHARS)


def _parse_part(path: Path) -> dict:
    try:
        raw = path.read_bytes()
    except OSError as err:
        raise PackError(f"Cannot read {path}: {err.strerror}") from None
    lines = [line.strip() for line in _decode_text(raw).splitlines()]

    start = next((i for i, line in enumerate(lines) if line.upper().startswith(FORMAT_PREFIX)), None)
    if start is None:
        raise PackError(f"{path.name} is not a pack part (no '{FORMAT_LINE}' line).")
    if lines[start].upper() != FORMAT_LINE:
        raise PackError(f"{path.name} uses '{lines[start]}', but this script reads '{FORMAT_LINE}'.")

    header: dict[str, str] = {}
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

    data = "".join("".join(data_lines).split()).upper()
    bad_chars = sorted(set(data) - BASE32_CHARS)
    if bad_chars:
        shown = ", ".join(repr(char) for char in bad_chars[:5])
        raise PackError(f"Part {number} ({path.name}) contains characters that are not pack data: {shown}. "
                        f"Copy it again.")
    if _sha256_hex(data.encode("ascii")) != header["PART SHA256"].lower():
        raise PackError(f"Part {number} ({path.name}) is damaged (checksum mismatch); copy it again.")

    return {
        "path": path,
        "pack_id": header["PACK ID"].upper(),
        "part": number,
        "total": total,
        "total_sha": header["TOTAL SHA256"].lower(),
        "data": data,
    }


def _collect_parts(given: Path) -> list[dict]:
    first = _parse_part(given)
    parts = {first["part"]: first}
    problems: list[str] = []

    name_match = PACK_NAME_RE.match(given.name)
    if name_match and first["total"] > 1:
        for sibling in sorted(given.parent.iterdir()):
            sibling_match = PACK_NAME_RE.match(sibling.name)
            if sibling == given or not sibling.is_file() or not sibling_match:
                continue
            if sibling_match.group("base") != name_match.group("base"):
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
            expected = ", ".join(f"{base}.pack-{number}" for number in missing)
            message.append(f"Missing part(s) {missing} of {total}. Expected next to {given.name}: {expected}")
        message.extend(problems)
        raise PackError("\n".join(message))
    return [parts[number] for number in range(1, total + 1)]


def _unsafe_path_reason(rel_path: object) -> str | None:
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


def _decode_payload(parts: list[dict]) -> tuple[dict, bytes]:
    text = "".join(part["data"] for part in parts)
    if _sha256_hex(text.encode("ascii")) != parts[0]["total_sha"]:
        raise PackError("The joined parts do not match the pack checksum; a part may be from another pack.")
    try:
        compressed = base64.b32decode(text + "=" * (-len(text) % 8))
    except (binascii.Error, ValueError):
        raise PackError("Pack data could not be decoded.") from None

    decompressor = zlib.decompressobj()
    try:
        payload = decompressor.decompress(compressed, MAX_UNPACKED_BYTES)
    except zlib.error:
        raise PackError("Pack data could not be decompressed.") from None
    if decompressor.unconsumed_tail or not decompressor.eof:
        raise PackError("Pack data is incomplete or larger than the allowed unpacked size.")

    if len(payload) < 8:
        raise PackError("Pack data is too short.")
    manifest_length = struct.unpack(">Q", payload[:8])[0]
    try:
        manifest = json.loads(payload[8:8 + manifest_length].decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PackError("Pack manifest is unreadable.") from None
    return manifest, payload[8 + manifest_length:]


def _validate_manifest(manifest: object, body: bytes) -> tuple[str, list[str], list[dict]]:
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT_VERSION:
        raise PackError("Pack manifest has an unknown format.")
    folder = manifest.get("folder")
    if not isinstance(folder, str) or _unsafe_path_reason(folder) or "/" in folder:
        raise PackError(f"Pack has an unsafe folder name: {folder!r}")
    dirs = manifest.get("dirs")
    files = manifest.get("files")
    if not isinstance(dirs, list) or not isinstance(files, list):
        raise PackError("Pack manifest is missing its file list.")

    for rel_path in dirs:
        reason = _unsafe_path_reason(rel_path)
        if reason:
            raise PackError(f"Refusing folder path {rel_path!r}: {reason}.")
    for entry in files:
        if not (isinstance(entry, dict) and isinstance(entry.get("size"), int) and entry["size"] >= 0
                and isinstance(entry.get("mode"), int) and isinstance(entry.get("sha256"), str)):
            raise PackError("Pack manifest has a malformed file entry.")
        reason = _unsafe_path_reason(entry.get("path"))
        if reason:
            raise PackError(f"Refusing file path {entry.get('path')!r}: {reason}.")

    file_paths = [entry["path"] for entry in files]
    all_paths = dirs + file_paths
    if len(set(all_paths)) != len(all_paths):
        raise PackError("Pack lists the same path twice.")
    file_set = set(file_paths)
    for rel_path in all_paths:
        parents = rel_path.split("/")[:-1]
        if any("/".join(parents[:i]) in file_set for i in range(1, len(parents) + 1)):
            raise PackError(f"Pack path {rel_path!r} sits inside a file.")
    if (os.name == "nt" or sys.platform == "darwin") and _case_collisions(all_paths):
        raise PackError("Pack has names that differ only in letter case, which this system cannot hold: "
                        + "; ".join(_case_collisions(all_paths)))
    if sum(entry["size"] for entry in files) != len(body):
        raise PackError("Pack data size does not match the file list.")
    return folder, dirs, files


def _default_dir_mode() -> int:
    current_umask = os.umask(0)
    os.umask(current_umask)
    return 0o777 & ~current_umask


def pack_folder(source: Path, out_dir: Path) -> PackResult:
    """Pack every non-system file under ``source`` into text parts in ``out_dir``.

    Args:
        source: Folder to pack. Its name becomes the pack name and the unpacked folder name.
        out_dir: Where ``<name>.pack`` or ``<name>.pack-1..N`` are written.

    Returns:
        PackResult with the written part paths, counts, and excluded/skipped/warning lists.

    Raises:
        PackError: source is not a folder, output files already exist, or a file cannot be read.
            Nothing is written in that case.
    """
    root = source.resolve()
    if not root.is_dir():
        raise PackError(f"Folder not found: {source}")
    folder = unicodedata.normalize("NFC", root.name)
    if not folder:
        raise PackError("Cannot pack the filesystem root; pass a named folder.")
    existing = _existing_outputs(out_dir, folder)
    if existing:
        names = ", ".join(path.name for path in existing)
        raise PackError(f"Pack files already exist in {out_dir}: {names}. Move or delete them first.")

    dirs, files, excluded, skipped = _collect_entries(root)
    warnings = []
    for rel_path in dirs + [rel for rel, _, _ in files]:
        problem = _windows_name_problem(rel_path)
        if problem:
            warnings.append(f"{rel_path}: {problem}; cannot be unpacked on Windows")
    for collision in _case_collisions(dirs + [rel for rel, _, _ in files]):
        warnings.append(f"names differ only in case ({collision}); cannot be unpacked on Windows or macOS")

    entries = []
    contents = []
    for rel_path, full, mode in files:
        try:
            data = full.read_bytes()
        except OSError as err:
            raise PackError(f"Cannot read {full}: {err.strerror}") from None
        entries.append({"path": rel_path, "size": len(data), "mode": mode, "sha256": _sha256_hex(data)})
        contents.append(data)

    manifest = {
        "format": FORMAT_VERSION,
        "folder": folder,
        "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "dirs": dirs,
        "files": entries,
    }
    manifest_bytes = json.dumps(manifest, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    payload = struct.pack(">Q", len(manifest_bytes)) + manifest_bytes + b"".join(contents)
    text = base64.b32encode(zlib.compress(payload, 9)).decode("ascii").rstrip("=")

    lines = [text[i:i + LINE_WIDTH] for i in range(0, len(text), LINE_WIDTH)]
    groups = [lines[i:i + LINES_PER_PART] for i in range(0, len(lines), LINES_PER_PART)]
    total = len(groups)
    total_sha = _sha256_hex(text.encode("ascii"))
    pack_id = secrets.token_hex(4).upper()

    rendered = []
    for number, group in enumerate(groups, start=1):
        part_text = _render_part(folder, pack_id, number, total, group, total_sha)
        if len(part_text.encode("ascii")) + part_text.count("\n") >= MAX_PART_BYTES:
            raise PackError("Internal error: a part would exceed the size limit.")
        name = f"{folder}.pack" if total == 1 else f"{folder}.pack-{number}"
        rendered.append((out_dir / name, part_text))

    written: list[Path] = []
    try:
        for path, part_text in rendered:
            with open(path, "x", encoding="ascii", newline="\n") as handle:
                handle.write(part_text)
            written.append(path)
    except OSError as err:
        for path in written:
            path.unlink()
        raise PackError(f"Cannot write pack file: {err.strerror}") from None

    return PackResult(
        parts=written,
        file_count=len(entries),
        dir_count=len(dirs),
        total_bytes=sum(entry["size"] for entry in entries),
        excluded=excluded,
        skipped=skipped,
        warnings=warnings,
    )


def unpack(pack_path: Path, out_dir: Path) -> UnpackResult:
    """Recreate the packed folder inside ``out_dir`` from one pack part and its sibling parts.

    Args:
        pack_path: Any part (``<name>.pack`` or ``<name>.pack-N``); other parts are found next to it.
        out_dir: Parent directory; the folder is created as ``out_dir/<packed folder name>``.

    Returns:
        UnpackResult with the created folder and counts.

    Raises:
        PackError: a part is missing or damaged, a path is unsafe, a file checksum fails,
            or the target folder already exists. Nothing is left behind in that case.
    """
    parts = _collect_parts(pack_path)
    manifest, body = _decode_payload(parts)
    folder, dirs, files = _validate_manifest(manifest, body)

    contents = []
    offset = 0
    for entry in files:
        data = body[offset:offset + entry["size"]]
        offset += entry["size"]
        if _sha256_hex(data) != entry["sha256"].lower():
            raise PackError(f"File {entry['path']} failed its checksum; the pack is damaged.")
        contents.append(data)

    target = out_dir / folder
    if target.exists() or target.is_symlink():
        raise PackError(f"{target} already exists. Move or delete it first.")

    warnings = []
    if os.name == "nt":
        warnings.append("File permissions (such as executable) are not applied on Windows.")
    temp_dir = Path(tempfile.mkdtemp(prefix=f".{folder}.unpacking-", dir=out_dir))
    try:
        for rel_path in dirs:
            temp_dir.joinpath(*rel_path.split("/")).mkdir(parents=True, exist_ok=True)
        for entry, data in zip(files, contents):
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

    return UnpackResult(target=target, file_count=len(files), dir_count=len(dirs), warnings=warnings)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point: pack a folder or unpack a pack file into the current directory.

    Returns:
        0 on success, 1 on a reported error, 2 when no argument is given.
    """
    parser = argparse.ArgumentParser(
        prog="pack_unpack.py",
        description="Pack a folder into copy-paste-safe text parts, or unpack them.",
        epilog=USAGE_TEXT,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("path", nargs="?", help="folder to pack, or a .pack / .pack-N file to unpack")
    args = parser.parse_args(argv)
    if not args.path:
        print(USAGE_TEXT, file=sys.stderr)
        return 2

    target = Path(args.path).expanduser()
    out_dir = Path.cwd()
    try:
        if target.is_dir():
            result = pack_folder(target, out_dir)
            print(f"Packed {result.file_count} file(s) and {result.dir_count} folder(s), "
                  f"{result.total_bytes} bytes, into {len(result.parts)} part(s):")
            for part in result.parts:
                print(f"  {part}  ({part.stat().st_size} bytes)")
            for label, items in (("Excluded (system/cache)", result.excluded),
                                 ("Skipped", result.skipped), ("WARNING", result.warnings)):
                for item in items:
                    print(f"{label}: {item}")
            print(f"To restore: {_restore_hint(result.parts[0].name.split('.pack')[0], len(result.parts))}")
        elif target.is_file():
            result = unpack(target, out_dir)
            print(f"Unpacked {result.file_count} file(s) and {result.dir_count} folder(s) into {result.target}")
            for warning in result.warnings:
                print(f"Note: {warning}")
        else:
            raise PackError(f"Not found: {target}\n\n{USAGE_TEXT}")
    except PackError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
