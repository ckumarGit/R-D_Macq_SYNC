"""Tests for pack_unpack.py. Run: python3 -m unittest /cmd/pack-unpack/test_pack_unpack.py -v"""

import base64
import contextlib
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_unpack


def _tree_snapshot(root):
    snapshot = {}
    for current, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            full = Path(current) / name
            rel = full.relative_to(root).as_posix()
            if full.is_dir():
                snapshot[rel + "/"] = None
            else:
                snapshot[rel] = (full.read_bytes(), os.stat(full).st_mode & 0o777)
    return snapshot


def _encode_pack(manifest, body, folder="evil"):
    manifest_bytes = json.dumps(manifest).encode("ascii")
    payload = struct.pack(">Q", len(manifest_bytes)) + manifest_bytes + body
    text = base64.b32encode(zlib.compress(payload)).decode("ascii").rstrip("=")
    sha = hashlib.sha256(text.encode("ascii")).hexdigest()
    return "\n".join([
        pack_unpack.FORMAT_LINE, f"FOLDER: {folder}", "PACK ID: ABCD1234", "PART: 1 OF 1",
        f"PART SHA256: {sha}", f"TOTAL SHA256: {sha}", "BEGIN DATA", text, "END DATA", "",
    ])


class PackUnpackTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.src_parent = self.base / "src"
        self.out = self.base / "out"
        self.dest = self.base / "dest"
        for path in (self.src_parent, self.out, self.dest):
            path.mkdir()
        self.source = self.src_parent / "git-cmd"
        self.source.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, rel, data, mode=0o644):
        path = self.source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.chmod(path, mode)

    def _build_tricky_tree(self):
        self._write("file1.py", b"  line 1\n  line 2\n     Line 3\n")
        self._write("file2.java", b"line 1\n   line 2\nline 3")
        self._write("tabs_and_trailing.txt", b"\tindented\t\ntrailing   \n\n\n")
        self._write("crlf.bat", b"@echo off\r\nset X=1\r\n")
        self._write("mixed.txt", b"a\r\nb\nc\rd\x0c\x0b" + "\u2028".encode("utf-8"))
        self._write("empty.txt", b"")
        self._write("binary.bin", bytes(range(256)) * 4)
        self._write("run.sh", b"#!/bin/bash\necho hi\n", 0o755)
        self._write(".gitignore", b"*.log\n")
        self._write("sub/deeper/caf\u00e9 menu.md", "caf\u00e9 \u2013 \u00fc\n".encode("utf-8"))
        self._write("looks_like_markers.txt",
                    f"{pack_unpack.FORMAT_LINE}\nBEGIN DATA\nEND DATA\nPART: 1 OF 1\n".encode())
        (self.source / "empty_dir" / "nested_empty").mkdir(parents=True)
        self._write(".git/config", b"[core]\n")
        self._write(".DS_Store", b"\x00\x01")
        self._write("sub/.DS_Store", b"\x00\x01")
        self._write("__pycache__/x.cpython-312.pyc", b"\x00")
        self._write("sub/mod.pyc", b"\x00")
        self._write("._file1.py", b"\x00")
        self._write("Thumbs.db", b"\x00")

    def _expected_snapshot(self):
        snapshot = _tree_snapshot(self.source)
        excluded = (".git/", ".git/config", ".DS_Store", "sub/.DS_Store", "__pycache__/",
                    "__pycache__/x.cpython-312.pyc", "sub/mod.pyc", "._file1.py", "Thumbs.db")
        for key in excluded:
            snapshot.pop(key)
        return snapshot

    def _pack(self):
        return pack_unpack.pack_folder(self.source, self.out)

    def _unpack(self, part):
        return pack_unpack.unpack(part, self.dest)

    def test_round_trip_is_byte_identical_and_excludes_system_entries(self):
        self._build_tricky_tree()
        result = self._pack()
        self.assertEqual([p.name for p in result.parts], ["git-cmd.pack"])
        self._unpack(result.parts[0])
        self.assertEqual(_tree_snapshot(self.dest / "git-cmd"), self._expected_snapshot())
        self.assertIn(".git/", result.excluded)
        self.assertIn("__pycache__/", result.excluded)

    def test_pack_text_is_ascii_base32_only(self):
        self._build_tricky_tree()
        text = self._pack().parts[0].read_text("ascii")
        data = text.split("BEGIN DATA\n", 1)[1].split("END DATA", 1)[0]
        self.assertTrue(set(data) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567\n"))
        self.assertNotIn("line 2", text)

    def test_large_folder_splits_into_parts_under_limit_even_with_crlf(self):
        self._write("random.bin", os.urandom(450_000))
        self._write("small.py", b"print('x')\n")
        result = self._pack()
        self.assertGreaterEqual(len(result.parts), 3)
        self.assertEqual([p.name for p in result.parts],
                         [f"git-cmd.pack-{n}" for n in range(1, len(result.parts) + 1)])
        for part in result.parts:
            raw = part.read_bytes()
            self.assertLess(len(raw.replace(b"\n", b"\r\n")), pack_unpack.MAX_PART_BYTES)
        self._unpack(result.parts[1])
        self.assertEqual(_tree_snapshot(self.dest / "git-cmd"), _tree_snapshot(self.source))

    def test_survives_typical_copy_paste_damage(self):
        self._write("random.bin", os.urandom(300_000))
        self._write("file1.py", b"  line 1\n\tline 2\n")
        result = self._pack()
        transfer = self.base / "transfer"
        transfer.mkdir()
        for index, part in enumerate(result.parts):
            text = part.read_text("ascii")
            head, rest = text.split("BEGIN DATA\n", 1)
            data, tail = rest.split("END DATA", 1)
            data = "".join(data.split())
            rewrapped = "\n".join("    " + data[i:i + 50].lower() + " \u00a0\u200b"
                                  for i in range(0, len(data), 50))
            damaged = ("Here is the pack you asked for:\n\n" + head.replace("PART:", "  part:")
                       + "BEGIN DATA\n" + rewrapped + "\n   END DATA" + tail + "\nThanks!\n")
            damaged = damaged.replace("\n", "\r\n")
            target = transfer / part.name
            if index == 0:
                target.write_bytes(damaged.encode("utf-16"))
            else:
                target.write_bytes(b"\xef\xbb\xbf" + damaged.encode("utf-8"))
        pack_unpack.unpack(transfer / result.parts[-1].name, self.dest)
        self.assertEqual(_tree_snapshot(self.dest / "git-cmd"), _tree_snapshot(self.source))

    def test_damaged_part_is_named_and_nothing_written(self):
        self._write("random.bin", os.urandom(300_000))
        result = self._pack()
        part = result.parts[1]
        text = part.read_text("ascii")
        index = text.index("BEGIN DATA\n") + len("BEGIN DATA\n") + 10
        swapped = "B" if text[index] != "B" else "C"
        part.write_text(text[:index] + swapped + text[index + 1:], "ascii")
        with self.assertRaisesRegex(pack_unpack.PackError, r"Part 2 \(git-cmd\.pack-2\) is damaged"):
            self._unpack(result.parts[0])
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_missing_part_is_reported(self):
        self._write("random.bin", os.urandom(300_000))
        result = self._pack()
        result.parts[1].unlink()
        with self.assertRaisesRegex(pack_unpack.PackError, r"Missing part\(s\) \[2\].*git-cmd\.pack-2"):
            self._unpack(result.parts[0])

    def test_cut_off_part_is_reported(self):
        self._write("a.txt", b"hello\n")
        part = self._pack().parts[0]
        part.write_text(part.read_text("ascii").split("END DATA")[0], "ascii")
        with self.assertRaisesRegex(pack_unpack.PackError, "looks cut off"):
            self._unpack(part)

    def test_stale_part_from_another_pack_is_ignored(self):
        self._write("random.bin", os.urandom(300_000))
        result = self._pack()
        stale = self.out / "git-cmd.pack-9"
        stale.write_text(result.parts[0].read_text("ascii").replace(
            "PACK ID:", "PACK ID: FFFFFFFF\nOLD:"), "ascii")
        self._unpack(result.parts[0])
        self.assertEqual(_tree_snapshot(self.dest / "git-cmd"), _tree_snapshot(self.source))

    def test_refuses_existing_pack_files_and_existing_target_folder(self):
        self._write("a.txt", b"hello\n")
        part = self._pack().parts[0]
        with self.assertRaisesRegex(pack_unpack.PackError, "already exist"):
            self._pack()
        (self.dest / "git-cmd").mkdir()
        with self.assertRaisesRegex(pack_unpack.PackError, "already exists"):
            self._unpack(part)

    def test_refuses_unsafe_paths(self):
        for bad_path in ("../escape.txt", "/etc/passwd", "a/../../b", "C:/x", "a\\b"):
            body = b"x"
            manifest = {"format": 1, "folder": "evil", "dirs": [], "files": [
                {"path": bad_path, "size": 1, "mode": 0o644, "sha256": hashlib.sha256(body).hexdigest()}]}
            pack_file = self.out / "evil.pack"
            pack_file.write_text(_encode_pack(manifest, body), "ascii")
            with self.assertRaisesRegex(pack_unpack.PackError, "Refusing file path"):
                self._unpack(pack_file)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_refuses_unsafe_folder_name(self):
        manifest = {"format": 1, "folder": "..", "dirs": [], "files": []}
        pack_file = self.out / "evil.pack"
        pack_file.write_text(_encode_pack(manifest, b""), "ascii")
        with self.assertRaisesRegex(pack_unpack.PackError, "unsafe folder name"):
            self._unpack(pack_file)

    def test_main_without_argument_prints_usage(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = pack_unpack.main([])
        self.assertEqual(code, 2)
        self.assertIn("python3 /cmd/pack-unpack/pack_unpack.py /cmd/git-cmd", stderr.getvalue())

    def test_main_packs_and_unpacks_in_current_directory(self):
        self._write("file1.py", b"  line 1\n")
        previous = os.getcwd()
        try:
            os.chdir(self.out)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(pack_unpack.main([str(self.source)]), 0)
            os.chdir(self.dest)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(pack_unpack.main([str(self.out / "git-cmd.pack")]), 0)
            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(pack_unpack.main([str(self.out / "git-cmd.pack")]), 1)
            self.assertIn("already exists", stderr.getvalue())
        finally:
            os.chdir(previous)
        self.assertEqual(_tree_snapshot(self.dest / "git-cmd"), _tree_snapshot(self.source))


if __name__ == "__main__":
    unittest.main()
