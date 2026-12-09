"""Tests for pack_unpack.py (v2). Run: python3 -m unittest /cmd/pack-unpack-v2/test_pack_unpack.py -v"""

import contextlib
import importlib.util
import io
import os
import random
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_unpack as pu

V1_PATH = Path("/cmd/pack-unpack/pack_unpack.py")
QUIET = lambda *args, **kwargs: None


def build(root, spec):
    """spec: rel -> bytes | (bytes, mode) | None (a directory, rel may end with '/')."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    for rel, value in spec.items():
        path = root.joinpath(*rel.rstrip("/").split("/"))
        if value is None:
            path.mkdir(parents=True, exist_ok=True)
            continue
        data, mode = value if isinstance(value, tuple) else (value, 0o644)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.chmod(path, mode)


def managed(root):
    """Managed view of a tree: ({rel: (bytes, mode)}, {dirs})."""
    scan = pu.scan_tree(Path(root))
    return ({item.rel: (item.full.read_bytes(), item.mode) for item in scan.files}, set(scan.dirs))


def everything(root):
    """Every entry (managed or not) with content and mode, for exact rollback comparisons."""
    snap = {}
    for current, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            full = Path(current) / name
            rel = full.relative_to(root).as_posix()
            if full.is_symlink():
                snap[rel] = ("link", os.readlink(full))
            elif full.is_dir():
                snap[rel + "/"] = None
            else:
                snap[rel] = (full.read_bytes(), stat.S_IMODE(full.stat().st_mode))
    return snap


def leftovers(parent):
    return sorted(p.name for p in Path(parent).iterdir() if ".pack-" in p.name or ".FAILED-" in p.name
                  or ".BACKUP-" in p.name)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pu2test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        pu.CRASH_POINT = None
        self.addCleanup(setattr, pu, "CRASH_POINT", None)

    def pack_a(self, source, **kwargs):
        out = self.tmp / "out"
        out.mkdir(exist_ok=True)
        kwargs.setdefault("dict_mb", 1)
        return pu.pack_folder(Path(source), out, **kwargs)


class ModeATests(Base):
    def test_round_trip_special_names_modes_empty_dirs_and_duplicates(self):
        src = self.tmp / "src"
        build(src, {
            "a.txt": b"hello\n", "empty.bin": b"", "run.sh": (b"#!/bin/sh\n", 0o755), "dup1.txt": b"same",
            "dir/dup2.txt": b"same", "dir/sub/": None, "emptydir/": None, "uni/café 中.txt": b"unicode",
            "bin.dat": bytes(range(256)) * 50, "crlf.txt": b"a\r\nb\r\n", "noeol.txt": b"x",
        })
        result = self.pack_a(src)
        self.assertEqual(result.stats["duplicate_files"], 1)
        dest = self.tmp / "dest"
        dest.mkdir()
        pu.unpack(result.parts[0], dest)
        self.assertEqual(managed(src), managed(dest / "src"))

    def test_exclusions_are_listed_and_not_packed(self):
        src = self.tmp / "src"
        build(src, {"keep.txt": b"k", ".git/HEAD": b"ref", "pkg/__pycache__/m.pyc": b"x", "pkg/m.py": b"p",
                    ".DS_Store": b"junk", "wt/.git": b"gitdir: x"})
        os.symlink("keep.txt", src / "link")
        result = self.pack_a(src)
        text = " ".join(result.excluded)
        for expected in (".git (vcs)", "pkg/__pycache__ (cache)", ".DS_Store (cache)", "wt/.git (vcs)", "link (symlink)"):
            self.assertIn(expected, text)
        dest = self.tmp / "dest"
        dest.mkdir()
        pu.unpack(result.parts[0], dest)
        self.assertEqual(sorted(managed(dest / "src")[0]), ["keep.txt", "pkg/m.py"])

    def test_every_part_stays_under_cap_even_with_crlf_and_multipart_works(self):
        src = self.tmp / "src"
        rng = random.Random(7)
        build(src, {f"f{i}.bin": bytes(rng.getrandbits(8) for _ in range(120_000)) for i in range(4)})
        result = self.pack_a(src)
        self.assertGreater(len(result.parts), 2)
        for part in result.parts:
            raw = part.read_bytes()
            self.assertLess(len(raw.replace(b"\n", b"\r\n")), 200_000, part.name)
        dest = self.tmp / "dest"
        dest.mkdir()
        pu.unpack(result.parts[1], dest)  # any part works
        self.assertEqual(managed(src), managed(dest / "src"))

    def test_crlf_saved_lowercase_wrapped_and_utf16_parts_unpack(self):
        src = self.tmp / "src"
        build(src, {"a.txt": b"hello world\n" * 50})
        result = self.pack_a(src)
        part = result.parts[0]
        original = part.read_text()
        head, _, rest = original.partition("BEGIN DATA\n")
        body, _, tail = rest.partition("END DATA")
        variants = {
            "crlf": original.replace("\n", "\r\n").encode(),
            "lower": (head + "BEGIN DATA\n" + body.lower() + "END DATA" + tail).encode(),
            "indented": (head + "BEGIN DATA\n" + "".join("   " + c + "\n" if c != "\n" else "" for c in body.split("\n"))
                         + "END DATA" + tail).encode(),
            "utf16": original.encode("utf-16"),
            "bom": b"\xef\xbb\xbf" + original.encode(),
        }
        for label, raw in variants.items():
            with self.subTest(label):
                folder = self.tmp / f"v_{label}"
                folder.mkdir()
                shutil.copy(part, folder / "src.pack.orig")
                (folder / "src.pack").write_bytes(raw)
                dest = self.tmp / f"d_{label}"
                dest.mkdir()
                pu.unpack(folder / "src.pack", dest)
                self.assertEqual(managed(src), managed(dest / "src"))

    def test_base64_round_trip_is_case_sensitive(self):
        src = self.tmp / "src"
        build(src, {"a.txt": os.urandom(5000)})
        result = self.pack_a(src, encoding="base64")
        dest = self.tmp / "dest"
        dest.mkdir()
        pu.unpack(result.parts[0], dest)
        self.assertEqual(managed(src), managed(dest / "src"))
        text = result.parts[0].read_text()
        head, _, rest = text.partition("BEGIN DATA\n")
        body, _, tail = rest.partition("END DATA")
        bad = self.tmp / "bad"
        bad.mkdir()
        (bad / "src.pack").write_text(head + "BEGIN DATA\n" + body.swapcase() + "END DATA" + tail)
        with self.assertRaises(pu.PackError):
            pu.unpack(bad / "src.pack", dest)

    def test_base64_uses_fewer_parts_than_base32(self):
        src = self.tmp / "src"
        rng = random.Random(3)
        build(src, {"a.bin": bytes(rng.getrandbits(8) for _ in range(300_000))})
        out32, out64 = self.tmp / "o32", self.tmp / "o64"
        out32.mkdir()
        out64.mkdir()
        parts32 = pu.pack_folder(src, out32, "base32", dict_mb=1).parts
        parts64 = pu.pack_folder(src, out64, "base64", dict_mb=1).parts
        self.assertLess(sum(p.stat().st_size for p in parts64), sum(p.stat().st_size for p in parts32))

    def test_damaged_missing_and_foreign_parts_are_rejected_without_writing(self):
        src = self.tmp / "src"
        rng = random.Random(1)
        build(src, {"a.bin": bytes(rng.getrandbits(8) for _ in range(250_000))})
        result = self.pack_a(src)
        self.assertGreaterEqual(len(result.parts), 2)
        dest = self.tmp / "dest"
        dest.mkdir()
        damaged = result.parts[0].read_text().replace("BEGIN DATA\n", "BEGIN DATA\nAAAA", 1)
        bad_dir = self.tmp / "bad"
        bad_dir.mkdir()
        for part in result.parts:
            shutil.copy(part, bad_dir / part.name)
        (bad_dir / result.parts[0].name).write_text(damaged)
        with self.assertRaises(pu.PackError):
            pu.unpack(bad_dir / result.parts[0].name, dest)
        (bad_dir / result.parts[0].name).write_text(result.parts[0].read_text())
        (bad_dir / result.parts[1].name).unlink()
        with self.assertRaises(pu.PackError) as ctx:
            pu.unpack(bad_dir / result.parts[0].name, dest)
        self.assertIn("Missing part", str(ctx.exception))
        self.assertEqual(list(dest.iterdir()), [])

    def test_refuses_overwrite_unpack_over_existing_and_output_inside_source(self):
        src = self.tmp / "src"
        build(src, {"a.txt": b"x"})
        result = self.pack_a(src)
        with self.assertRaises(pu.PackError):
            self.pack_a(src)
        dest = self.tmp / "dest"
        (dest / "src").mkdir(parents=True)
        with self.assertRaises(pu.PackError):
            pu.unpack(result.parts[0], dest)
        with self.assertRaises(pu.PackError):
            pu.pack_folder(src, src / "inside", dict_mb=1)

    def test_pack_part_files_inside_a_tree_are_not_packed_but_lookalikes_are(self):
        src = self.tmp / "src"
        build(src, {"a.txt": b"x", "notes.pack": b"just a file named pack"})
        first = self.pack_a(src)
        shutil.copy(first.parts[0], src / "old.pack")
        out2 = self.tmp / "out2"
        out2.mkdir()
        second = pu.pack_folder(src, out2, dict_mb=1)
        self.assertIn("old.pack (pack-part)", " ".join(second.excluded))
        dest = self.tmp / "dest"
        dest.mkdir()
        pu.unpack(second.parts[0], dest)
        self.assertEqual(sorted(managed(dest / "src")[0]), ["a.txt", "notes.pack"])

    def test_unsafe_manifest_paths_are_refused(self):
        for bad in ("../evil", "/abs", "a/../../x", "a\\b"):
            with self.subTest(bad):
                header = pu.json.dumps({"format": 2, "mode": "A", "folder": "evil", "dirs": [],
                                        "files": [[bad, 420, 0]], "blobs": [1]}).encode()
                text = pu._stream_text(header, [("bytes", b"x", None)], 1 << 16, "base32")
                out = self.tmp / "unsafe"
                out.mkdir(exist_ok=True)
                pu._write_parts("A", "evil", text, "base32", out)
                dest = self.tmp / "destu"
                dest.mkdir(exist_ok=True)
                with self.assertRaises(pu.PackError):
                    pu.unpack(out / "evil.pack", dest)
                self.assertEqual(list(dest.iterdir()), [])
                shutil.rmtree(out)

    @unittest.skipUnless(V1_PATH.exists(), "v1 tool not present")
    def test_format_1_packs_still_unpack(self):
        spec = importlib.util.spec_from_file_location("pack_unpack_v1", V1_PATH)
        v1 = importlib.util.module_from_spec(spec)
        sys.modules["pack_unpack_v1"] = v1
        self.addCleanup(sys.modules.pop, "pack_unpack_v1", None)
        spec.loader.exec_module(v1)
        src = self.tmp / "src"
        build(src, {"a.txt": b"v1 data\n", "run.sh": (b"#!/bin/sh\n", 0o755), "d/": None})
        out = self.tmp / "v1out"
        out.mkdir()
        v1.pack_folder(src, out)
        dest = self.tmp / "dest"
        dest.mkdir()
        pu.unpack(out / "src.pack", dest)
        self.assertEqual(managed(src), managed(dest / "src"))


class DeltaTests(unittest.TestCase):
    def test_round_trips_for_awkward_inputs(self):
        cases = [
            (b"", b""), (b"", b"new\n"), (b"old\n", b""), (b"a\nb\nc\n", b"a\nb\nc"), (b"a\nb\nc", b"a\nb\nc\n"),
            (b"a\r\nb\r\n", b"a\r\nX\r\nb\r\n"), (b"x\ny", b"x\ny"), (b"one line no eol", b"one line no eol!"),
            (b"\n\n\n", b"\n\n"),
            (b"".join(b"line %d\n" % i for i in range(500)),
             b"".join(b"line %d\n" % i for i in range(500) if i % 7) + b"tail"),
        ]
        for old, new in cases:
            delta = pu.make_delta(old, new)
            if delta is not None:
                self.assertEqual(pu.apply_delta(old, delta), new)

    def test_random_edits_round_trip_and_binary_is_skipped(self):
        rng = random.Random(5)
        for _ in range(50):
            old = [b"line %d\n" % rng.randrange(40) for _ in range(rng.randrange(0, 60))]
            new = list(old)
            for _ in range(rng.randrange(0, 8)):
                kind = rng.choice("ird")
                pos = rng.randrange(0, len(new) + 1)
                if kind == "i":
                    new.insert(pos, b"ins %d\n" % rng.randrange(9))
                elif kind == "d" and new:
                    del new[min(pos, len(new) - 1)]
                elif new:
                    new[min(pos, len(new) - 1)] = b"rep\n"
            old_b, new_b = b"".join(old), b"".join(new)
            delta = pu.make_delta(old_b, new_b)
            if delta is not None:
                self.assertEqual(pu.apply_delta(old_b, delta), new_b)
        self.assertIsNone(pu.make_delta(b"a\0b\n" * 10, b"a\0c\n" * 10))

    def test_malformed_delta_is_rejected(self):
        for bad in (b"\x07", b"\x00\x05", b"\x01\x09ab", b"\x00\x00\x09"):
            with self.assertRaises(pu.PackError):
                pu.apply_delta(b"a\nb\n", bad)


def scenario(case, big=False):
    """Create old/new trees exercising every operation and return (old, new)."""
    old, new = case.tmp / "old", case.tmp / "new"
    body = b"".join(b"line %d\n" % i for i in range(300))
    common = {
        "keep.txt": b"unchanged\n", "mod.txt": body, "modnoeol.txt": b"a\nb\nc", "crlf.txt": b"a\r\nb\r\n",
        "bin.dat": bytes(range(256)) * 20, "chmod.sh": (b"#!/bin/sh\n", 0o644), "sub/inner.txt": b"inner\n",
        "ren_src.txt": b"content that moves\n" * 20, "typechange": b"i am a file\n",
    }
    build(old, dict(common, **{
        "gone.txt": b"bye\n", "gonedir/a.txt": b"a\n", "gonedir/__pycache__/m.pyc": b"cache", "emptyold/": None,
        "tree/inner.txt": b"was a dir\n", ".git/HEAD": b"ref: refs/heads/main\n", "sub/__pycache__/x.pyc": b"c",
    }))
    changed = dict(common)
    changed.update({
        "mod.txt": body.replace(b"line 5\n", b"line FIVE\n") + b"added tail\n",
        "modnoeol.txt": b"a\nB\nc\nd", "crlf.txt": b"a\r\nX\r\nb\r\n", "bin.dat": bytes(range(255, -1, -1)) * 20,
        "chmod.sh": (b"#!/bin/sh\n", 0o755), "ren_dst.txt": b"content that moves\n" * 20,
        "added.txt": b"brand new\n", "newdir/deep/file.txt": b"deep\n", "newempty/": None,
        "tree": b"now a file\n", "typechange/": None, "typechange/child.txt": b"now a dir\n",
    })
    del changed["ren_src.txt"], changed["typechange"]
    changed["typechange/child.txt"] = b"now a dir\n"
    build(new, changed)
    return old, new


class ModeCSupport(Base):
    def make_pack(self, old, new, **kwargs):
        out = self.tmp / "dp"
        out.mkdir(exist_ok=True)
        kwargs.setdefault("dict_mb", 1)
        return pu.pack_delta(old, new, out, **kwargs)

    def prepare(self):
        old, new = scenario(self)
        result = self.make_pack(old, new)
        target = self.tmp / "target"
        shutil.copytree(old, target, symlinks=True)
        return old, new, target, result.parts[0], result

    def apply(self, pack, target, **kwargs):
        kwargs.setdefault("assume_yes", True)
        kwargs.setdefault("log", QUIET)
        return pu.apply_delta_pack(pack, target, **kwargs)



class _NtOs:
    """Stand-in for the os module that reports name == 'nt' (real Windows cannot be run here)."""
    name = "nt"

    def __getattr__(self, attr):
        return getattr(os, attr)


class WindowsBranchTests(ModeCSupport):
    """Exercise the Windows code paths of the in-place replace on any OS (modes are not applied or compared)."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(pu, "os", _NtOs())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_preflight_no_longer_refuses_in_place_replace(self):
        _old, _new, target, pack, _ = self.prepare()
        problems = pu.preflight("apply", {"pack": pack, "base": target, "out_dir": None}, {"out": None})
        self.assertEqual([p.title for p in problems], [])

    def test_in_place_replace_verifies_without_modes(self):
        _old, new, target, pack, _ = self.prepare()
        for path in target.rglob("*"):
            if path.is_file():
                os.chmod(path, 0o666)  # what Windows reports for every file
        self.apply(pack, target)
        self.assertEqual({k: v[0] for k, v in managed(target)[0].items()}, {k: v[0] for k, v in managed(new)[0].items()})
        self.assertTrue((target / ".git" / "HEAD").exists())
        self.assertEqual(leftovers(self.tmp), [])

    def crash_at(self, label):
        old, new, target, pack, _ = self.prepare()
        before = everything(target)
        pu.CRASH_POINT = label
        with self.assertRaises(pu.SimulatedCrash):
            self.apply(pack, target)
        pu.CRASH_POINT = None
        return old, new, target, pack, before

    def test_crash_recovery_works(self):
        for label in ("after_rename_base", "before_swap", "after_swap"):
            with self.subTest(label):
                self.setUp()
                _old, new, target, _pack, before = self.crash_at(label)
                self.assertTrue(pu.recover(target, log=QUIET))
                if label == "after_swap":
                    self.assertEqual({k: v[0] for k, v in managed(target)[0].items()},
                                     {k: v[0] for k, v in managed(new)[0].items()})
                else:
                    self.assertEqual(everything(target), before)
                self.assertEqual(leftovers(self.tmp), [])

    def test_pack_without_mode_free_hashes_gets_a_clear_error(self):
        _old, _new, target, pack, _ = self.prepare()
        real_header = pu._read_header

        def stripped(stream):
            header = real_header(stream)
            for key in ("old_root_nm", "new_root_nm", "old_dirs_nm"):
                header.pop(key)
            return header

        with mock.patch.object(pu, "_read_header", stripped):
            with self.assertRaises(pu.PackError) as ctx:
                self.apply(pack, target)
        self.assertIn("Re-make the pack", str(ctx.exception))


class CrossPlatformTests(ModeCSupport):
    """A pack made on one OS must unpack on the other (Windows packs carry no real permission bits)."""

    def as_windows(self):
        return mock.patch.object(pu, "os", _NtOs())

    def test_mode_a_windows_pack_unpacks_on_posix_with_default_modes(self):
        src = self.tmp / "src"
        build(src, {"a.txt": b"hello\n", "run.sh": (b"#!/bin/sh\n", 0o755), "d/b.txt": b"b"})
        with self.as_windows():
            result = self.pack_a(src)
        dest = self.tmp / "dest"
        dest.mkdir()
        pu.unpack(result.parts[0], dest)
        files, dirs = managed(dest / "src")
        self.assertEqual({k: v[0] for k, v in files.items()}, {k: v[0] for k, v in managed(src)[0].items()})
        self.assertEqual({v[1] for v in files.values()}, {0o644})

    def test_mode_a_posix_pack_unpacks_as_windows(self):
        src = self.tmp / "src"
        build(src, {"a.txt": b"hello\n", "run.sh": (b"#!/bin/sh\n", 0o755)})
        result = self.pack_a(src)
        dest = self.tmp / "dest"
        dest.mkdir()
        with self.as_windows():
            pu.unpack(result.parts[0], dest)
        self.assertEqual({k: v[0] for k, v in managed(dest / "src")[0].items()},
                         {k: v[0] for k, v in managed(src)[0].items()})

    def test_mode_c_windows_pack_applies_on_posix(self):
        old, new = scenario(self)
        with self.as_windows():
            result = self.make_pack(old, new)
        target = self.tmp / "target"
        shutil.copytree(old, target, symlinks=True)
        # the old folder on this machine has real modes that differ from anything the Windows pack could know
        self.apply(result.parts[0], target)
        self.assertEqual({k: v[0] for k, v in managed(target)[0].items()}, {k: v[0] for k, v in managed(new)[0].items()})
        self.assertEqual(managed(target)[1], managed(new)[1])
        self.assertEqual(leftovers(self.tmp), [])


class ReviewFixTests(ModeCSupport):
    def apply_windows_pack(self, old_spec, new_spec):
        old, new = self.tmp / "old", self.tmp / "new"
        build(old, old_spec)
        build(new, new_spec)
        with mock.patch.object(pu, "os", _NtOs()):
            result = self.make_pack(old, new)
        target = self.tmp / "target"
        shutil.copytree(old, target, symlinks=True)
        self.apply(result.parts[0], target)
        return new, target

    def test_windows_pack_keeps_executable_bits_and_gives_new_files_default_mode(self):
        body = bytes(random.Random(3).randrange(256) for _ in range(3000))
        new, target = self.apply_windows_pack(
            {"mod.sh": (body, 0o755), "ren_old.sh": (b"#!/bin/sh\necho renamed\n" * 20, 0o755), "keep.txt": b"k"},
            {"mod.sh": (body[::-1], 0o755), "ren_new.sh": (b"#!/bin/sh\necho renamed\n" * 20, 0o755),
             "keep.txt": b"k", "brand.txt": (b"fresh", 0o600)})
        modes = {k: v[1] for k, v in managed(target)[0].items()}
        self.assertEqual(modes["mod.sh"], 0o755)
        self.assertEqual(modes["ren_new.sh"], 0o755)  # copied from an old executable
        self.assertEqual(modes["brand.txt"], 0o644)   # the Windows pack's 0600 is not real, so not applied
        self.assertEqual({k: v[0] for k, v in managed(target)[0].items()}, {k: v[0] for k, v in managed(new)[0].items()})

    @unittest.skipUnless(sys.platform.startswith("linux"), "needs a filesystem that keeps NFC and NFD names apart")
    def test_decomposed_unicode_name_in_base_is_applied(self):
        nfd = "cafe\u0301.txt"
        old, new = self.tmp / "old", self.tmp / "new"
        build(old, {nfd: b"one\n"})
        build(new, {nfd: b"two\n"})
        result = self.make_pack(old, new)
        target = self.tmp / "target"
        shutil.copytree(old, target)
        self.apply(result.parts[0], target)
        self.assertEqual(list(managed(target)[0].values())[0][0], b"two\n")

    def test_case_colliding_names_in_new_tree_are_refused_on_case_insensitive_systems(self):
        old, new = self.tmp / "old", self.tmp / "new"
        build(old, {"a.txt": b"a"})
        build(new, {"a.txt": b"a", "A.TXT": b"b"})
        result = self.make_pack(old, new)
        target = self.tmp / "target"
        shutil.copytree(old, target)
        with mock.patch.object(pu, "_case_insensitive_fs", lambda: True):
            with self.assertRaises(pu.PackError) as ctx:
                self.apply(result.parts[0], target)
        self.assertIn("differ only in case", str(ctx.exception))
        self.assertEqual(leftovers(self.tmp), [])

    def test_delta_pack_warns_about_windows_unsafe_names(self):
        old, new = self.tmp / "old", self.tmp / "new"
        build(old, {"a.txt": b"a"})
        build(new, {"a.txt": b"a", "aux.txt": b"x"})
        self.assertTrue(any("aux.txt" in w for w in self.make_pack(old, new).warnings))

    def test_delta_pack_also_warns_about_windows_unsafe_names_in_the_old_folder(self):
        old, new = self.tmp / "old", self.tmp / "new"
        build(old, {"a.txt": b"a", "con.txt": b"x", "both.": b"y"})
        build(new, {"a.txt": b"a", "both.": b"y"})
        warnings = self.make_pack(old, new).warnings
        self.assertTrue(any(w.startswith("old folder: con.txt") for w in warnings))
        self.assertEqual(sum("both." in w for w in warnings), 1)  # present in both trees: warned once, not labelled old

    def test_cli_does_not_crash_on_cp1252_output(self):
        src = self.tmp / "src"
        build(src, {"a.txt": b"a"})
        with contextlib.chdir(self.tmp) if hasattr(contextlib, "chdir") else contextlib.nullcontext():
            fake = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
            with mock.patch.object(sys, "stdout", fake), mock.patch.object(sys, "stderr", io.StringIO()):
                code = pu.main([str(src), "--output-dir", str(self.tmp), "--dict-mb", "1"])
        self.assertEqual(code, 0)

    def test_marker_lookup_ignores_case_on_case_insensitive_systems(self):
        marker = self.tmp / ".App.pack-state-ABCD1234.json"
        marker.write_text("{}")
        with mock.patch.object(pu, "_case_insensitive_fs", lambda: True):
            self.assertEqual(pu._find_markers(self.tmp / "app"), [marker])
        self.assertEqual(pu._find_markers(self.tmp / "app"), [] if sys.platform != "darwin" else [marker])


class ModeCTests(ModeCSupport):
    def test_operation_classification(self):
        _, _, _, _, result = self.prepare()
        stats = result.stats
        self.assertEqual((stats["delete"], stats["copy"], stats["chmod"]), (5, 1, 1))
        self.assertGreaterEqual(stats["modify"], 4)
        self.assertGreaterEqual(stats["add"], 3)
        self.assertEqual((stats["mk_dirs"] > 0, stats["rm_dirs"] > 0), (True, True))

    def test_out_dir_builds_exact_new_and_leaves_old_untouched(self):
        _old, new, target, pack, _ = self.prepare()
        before = everything(target)
        out = self.tmp / "buildout"
        out.mkdir()
        result = self.apply(pack, target, out_dir=out)
        self.assertEqual(managed(result.target), managed(new))
        self.assertEqual(everything(target), before)
        self.assertEqual(leftovers(self.tmp), [])

    def test_in_place_replace_gives_exact_new_and_carries_unmanaged(self):
        _old, new, target, pack, _ = self.prepare()
        self.apply(pack, target)
        self.assertEqual(managed(target), managed(new))
        self.assertEqual((target / ".git" / "HEAD").read_bytes(), b"ref: refs/heads/main\n")
        self.assertTrue((target / "sub" / "__pycache__" / "x.pyc").exists())
        self.assertFalse((target / "gonedir").exists())
        self.assertEqual(leftovers(self.tmp), [])
        self.assertEqual(stat.S_IMODE(os.stat(target / "chmod.sh").st_mode), 0o755)

    def test_keep_backup_keeps_previous_folder(self):
        old, _new, target, pack, _ = self.prepare()
        self.apply(pack, target, keep_backup=True)
        backups = [p for p in self.tmp.iterdir() if ".BACKUP-" in p.name]
        self.assertEqual(len(backups), 1)
        self.assertEqual(managed(backups[0]), managed(old))
        self.assertEqual([n for n in leftovers(self.tmp) if ".BACKUP-" not in n], [])

    def test_wrong_base_is_rejected_and_untouched_with_differing_folders_listed(self):
        _old, _new, target, pack, _ = self.prepare()
        (target / "sub" / "inner.txt").write_bytes(b"locally edited\n")
        before = everything(target)
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target)
        self.assertIn("'sub'", str(ctx.exception))
        self.assertEqual(everything(target), before)
        self.assertEqual(leftovers(self.tmp), [])

    def mismatch_message(self, pack, target):
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target, verify_only=True)
        return str(ctx.exception)

    def test_mismatch_names_each_kind_of_differing_file(self):
        _old, _new, target, pack, _ = self.prepare()
        (target / "mod.txt").write_bytes((target / "mod.txt").read_bytes().replace(b"\n", b"\r\n"))
        (target / "modnoeol.txt").write_bytes(b"something else entirely\n")
        (target / "gone.txt").unlink()
        (target / "sub" / "extra.txt").write_bytes(b"not in the pack\n")
        os.chmod(target / "keep.txt", 0o755)
        message = self.mismatch_message(pack, target)
        self.assertIn("line endings differ only (CRLF here, LF in the pack's old folder): 'mod.txt'", message)
        self.assertIn("content differs", message)
        self.assertIn(": 'modnoeol.txt'", message)
        self.assertIn("missing in this folder: 'gone.txt'", message)
        self.assertIn("extra in this folder: 'sub/extra.txt'", message)
        self.assertIn("permissions differ (755 here, 644 in the pack's old folder): 'keep.txt'", message)

    def test_mismatch_on_windows_branch_ignores_permissions_but_names_content(self):
        _old, _new, target, pack, _ = self.prepare()
        os.chmod(target / "keep.txt", 0o755)
        (target / "sub" / "inner.txt").write_bytes(b"edited\n")
        self.assertIn("permissions differ", self.mismatch_message(pack, target))
        with mock.patch.object(pu, "_has_real_modes", return_value=False):
            message = self.mismatch_message(pack, target)
        self.assertIn("'sub/inner.txt'", message)
        self.assertNotIn("keep.txt", message)

    def test_long_lists_are_truncated_and_hostile_index_entries_are_safe(self):
        _old, _new, target, pack, _ = self.prepare()
        parsed = pu._read_delta_pack(pack, 1024)[1]
        for number in range(30):
            (target / f"extra{number}.txt").write_bytes(b"x\n")
        message = self.mismatch_message(pack, target)
        self.assertIn("... and ", message)
        parsed["old_index"]["keep.txt"] = ["x", None, "aaaa"]
        parsed["old_index"]["mod.txt"] = [420, 1, ""]
        parsed["old_index"]["evil\n\x1b[31m"] = [420, 1, "aaaa"]
        with mock.patch.object(pu, "_read_delta_pack", return_value=("AAAAAAAA", parsed, [])):
            message = self.mismatch_message(pack, target)
        self.assertNotIn("\x1b", message)
        self.assertIn("'evil\\n\\x1b[31m'", message)

    def test_mismatch_with_a_pack_that_has_no_file_list_says_so(self):
        _old, _new, target, pack, _ = self.prepare()
        (target / "mod.txt").write_bytes(b"edited\n")
        parsed = pu._read_delta_pack(pack, 1024)[1]
        parsed.pop("old_index")
        with mock.patch.object(pu, "_read_delta_pack", return_value=("AAAAAAAA", parsed, [])):
            message = self.mismatch_message(pack, target)
        self.assertIn("no file list", message)
        self.assertIn("'.'", message)

    def test_mismatch_reports_folder_count_when_an_empty_folder_is_missing(self):
        _old, _new, target, pack, _ = self.prepare()
        (target / "emptyold").rmdir()
        message = self.mismatch_message(pack, target)
        self.assertIn("'emptyold'", message)
        self.assertIn("Folder missing here", message)

    def crlf_copy_of_old(self, old):
        target = self.tmp / "crlf_target"
        shutil.copytree(old, target, symlinks=True)
        for item in pu.scan_tree(target).files:
            data = item.full.read_bytes()
            if b"\0" not in data:
                item.full.write_bytes(data.replace(b"\n", b"\r\n"))
        return target

    def test_normalize_eol_applies_to_a_crlf_converted_base_and_default_refuses(self):
        old, new, _target, pack, _ = self.prepare()
        target = self.crlf_copy_of_old(old)
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target)
        self.assertIn("line endings differ only", str(ctx.exception))
        logged = []
        self.apply(pack, target, normalize_eol=True, log=logged.append)
        self.assertEqual(sum("11 file(s) differ" in note for note in logged), 1)  # every text file; bin.dat has NULs
        self.assertEqual(managed(target), managed(new))

    def test_normalize_eol_out_dir_and_verify_only_and_leaves_real_crlf_files_alone(self):
        old, new, _target, pack, _ = self.prepare()
        target = self.crlf_copy_of_old(old)
        before = everything(target)
        self.apply(pack, target, verify_only=True, normalize_eol=True)
        self.assertEqual(everything(target), before)
        out = self.tmp / "outdir"
        out.mkdir()
        self.apply(pack, target, out_dir=out, normalize_eol=True)
        self.assertEqual(managed(out / "new"), managed(new))
        self.assertEqual(everything(target), before)
        self.assertEqual((out / "new" / "crlf.txt").read_bytes(), b"a\r\nX\r\nb\r\n")

    def test_normalize_eol_still_refuses_other_differences_and_old_packs(self):
        old, _new, _target, pack, _ = self.prepare()
        target = self.crlf_copy_of_old(old)
        (target / "keep.txt").write_bytes(b"really edited\r\n")
        before = everything(target)
        with self.assertRaises(pu.PackError):
            self.apply(pack, target, normalize_eol=True)
        self.assertEqual(everything(target), before)
        parsed = pu._read_delta_pack(pack, 1024)[1]
        parsed.pop("old_index")
        with mock.patch.object(pu, "_read_delta_pack", return_value=("AAAAAAAA", parsed, [])):
            with self.assertRaises(pu.PackError) as ctx:
                self.apply(pack, target, normalize_eol=True)
        self.assertIn("re-make the pack", str(ctx.exception))

    def test_mismatch_names_extra_and_missing_folders(self):
        _old, _new, target, pack, _ = self.prepare()
        (target / "brand_new_dir").mkdir()
        message = self.mismatch_message(pack, target)
        self.assertIn("Folder not in the pack's old folder", message)
        self.assertIn("'brand_new_dir'", message)

    def test_users_real_case_crlf_files_plus_an_extra_empty_folder_needs_both_flags(self):
        old, new, _target, pack, _ = self.prepare()
        target = self.crlf_copy_of_old(old)
        (target / "pack-unpack-v2").mkdir()
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target, normalize_eol=True)
        self.assertIn("'pack-unpack-v2'", str(ctx.exception))
        self.assertIn("--ignore-empty-dirs", str(ctx.exception))
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target, ignore_empty_dirs=True)
        self.assertIn("--normalize-eol", str(ctx.exception))
        self.assertTrue((target / "pack-unpack-v2").is_dir())
        self.apply(pack, target, normalize_eol=True, ignore_empty_dirs=True)
        self.assertEqual(managed(target), managed(new))
        self.assertFalse((target / "pack-unpack-v2").exists())

    def test_ignore_empty_dirs_alone_creates_missing_and_drops_extra_empty_folders(self):
        old, new, _target, pack, _ = self.prepare()
        target = self.tmp / "copy2"
        shutil.copytree(old, target, symlinks=True)
        (target / "emptyold").rmdir()
        (target / "stray").mkdir()
        with self.assertRaises(pu.PackError):
            self.apply(pack, target)
        self.apply(pack, target, ignore_empty_dirs=True)
        self.assertEqual(managed(target), managed(new))

    def test_ignore_empty_dirs_still_refuses_an_extra_folder_with_a_file(self):
        old, _new, _target, pack, _ = self.prepare()
        target = self.tmp / "copy3"
        shutil.copytree(old, target, symlinks=True)
        (target / "stray").mkdir()
        (target / "stray" / "f.txt").write_bytes(b"x\n")
        before = everything(target)
        with self.assertRaises(pu.PackError):
            self.apply(pack, target, ignore_empty_dirs=True, normalize_eol=True)
        self.assertEqual(everything(target), before)

    def test_reverse_direction_pack_has_crlf_and_base_has_lf(self):
        old, new, _target, pack_lf, _ = self.prepare()
        crlf_old, crlf_new = self.tmp / "c_old", self.tmp / "c_new"
        for src, dst in ((old, crlf_old), (new, crlf_new)):
            shutil.copytree(src, dst, symlinks=True)
            for item in pu.scan_tree(dst).files:
                data = item.full.read_bytes()
                if b"\0" not in data:
                    item.full.write_bytes(data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        out = self.tmp / "cdp"
        out.mkdir()
        pack = pu.pack_delta(crlf_old, crlf_new, out, dict_mb=1).parts[0]
        target = self.tmp / "lf_base"
        shutil.copytree(old, target, symlinks=True)
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target)
        self.assertIn("LF here, CRLF in the pack", str(ctx.exception))
        self.apply(pack, target, normalize_eol=True, ignore_empty_dirs=True)
        self.assertEqual(managed(target), managed(crlf_new))

    def test_windows_branch_pack_made_without_modes_applies_with_both_flags(self):
        old, new, _target, _pack, _ = self.prepare()
        with mock.patch.object(pu, "_has_real_modes", return_value=False):
            out = self.tmp / "dpw"
            out.mkdir()
            pack = pu.pack_delta(old, new, out, dict_mb=1).parts[0]
        target = self.crlf_copy_of_old(old)
        (target / "stray").mkdir()
        with mock.patch.object(pu, "_has_real_modes", return_value=False):
            self.apply(pack, target, normalize_eol=True, ignore_empty_dirs=True)
        self.assertEqual({k: v[0] for k, v in managed(target)[0].items()},
                         {k: v[0] for k, v in managed(new)[0].items()})

    def test_hints_only_appear_when_the_flag_would_help(self):
        old, _new, _target, pack, _ = self.prepare()
        target = self.crlf_copy_of_old(old)
        (target / "stray").mkdir()
        message = self.mismatch_message(pack, target)
        self.assertIn("Hint: add --normalize-eol", message)
        self.assertIn("Hint: add --ignore-empty-dirs", message)
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target, verify_only=True, normalize_eol=True)
        self.assertNotIn("Hint: add --normalize-eol", str(ctx.exception))
        self.assertIn("Hint: add --ignore-empty-dirs", str(ctx.exception))
        (target / "stray" / "f.txt").write_bytes(b"x\n")
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target, verify_only=True, normalize_eol=True)
        self.assertNotIn("Hint: add --ignore-empty-dirs", str(ctx.exception))

    def test_pack_without_file_list_still_accepts_empty_folder_difference_with_both_flags(self):
        old, new, _target, pack, _ = self.prepare()
        target = self.tmp / "nolist"
        shutil.copytree(old, target, symlinks=True)
        (target / "stray").mkdir()
        parsed = pu._read_delta_pack(pack, 1024)
        parsed[1].pop("old_index")
        with mock.patch.object(pu, "_read_delta_pack", return_value=parsed):
            self.apply(pack, target, normalize_eol=True, ignore_empty_dirs=True)
        self.assertEqual(managed(target), managed(new))

    def test_files_over_the_size_cap_are_not_converted_and_say_so(self):
        old, _new, _target, pack, _ = self.prepare()
        target = self.crlf_copy_of_old(old)
        with mock.patch.object(pu, "DELTA_MAX_FILE_BYTES", 40):
            with self.assertRaises(pu.PackError) as ctx:
                self.apply(pack, target, verify_only=True, normalize_eol=True)
        self.assertIn("are not checked for line endings", str(ctx.exception))

    def test_command_line_flags_reach_apply(self):
        old, new, _target, pack, _ = self.prepare()
        target = self.crlf_copy_of_old(old)
        (target / "stray").mkdir()
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            self.assertEqual(pu.main([str(pack), "--base", str(target), "--yes"]), 1)
            self.assertEqual(pu.main([str(pack), "--base", str(target), "--yes", "--normalize-eol"]), 1)
            self.assertEqual(pu.main([str(pack), "--base", str(target), "--yes", "--ignore-empty-dirs"]), 1)
            self.assertEqual(pu.main([str(pack), "--base", str(target), "--yes", "--normalize-eol",
                                      "--ignore-empty-dirs"]), 0)
        self.assertEqual(managed(target), managed(new))

    def test_swapped_arguments_do_not_apply_to_the_wrong_folder(self):
        old, new, target, _, _ = self.prepare()
        rev_out = self.tmp / "rev_out"
        rev_out.mkdir()
        reverse = pu.pack_delta(new, old, rev_out, dict_mb=1)
        with self.assertRaises(pu.PackError):
            self.apply(reverse.parts[0], target)

    def test_verify_only_changes_nothing(self):
        _old, _new, target, pack, _ = self.prepare()
        before = everything(target)
        self.apply(pack, target, verify_only=True)
        self.assertEqual(everything(target), before)

    def test_unmanaged_vcs_in_deleted_dir_blocks_unless_discard_flag(self):
        old, new, target, pack, _ = self.prepare()
        build(target, {"gonedir/.git/HEAD": b"nested repo"})
        build(old, {"gonedir/.git/HEAD": b"nested repo"})
        out2 = self.tmp / "dp2"
        out2.mkdir()
        pack = pu.pack_delta(old, new, out2, dict_mb=1).parts[0]
        before = everything(target)
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target)
        self.assertIn("--discard-unmanaged", str(ctx.exception))
        self.assertEqual(everything(target), before)
        self.apply(pack, target, discard_unmanaged=True)
        self.assertEqual(managed(target), managed(new))

    def test_unmanaged_entry_colliding_with_new_managed_path_blocks(self):
        old, new, target, pack, _ = self.prepare()
        build(old, {"newdir/deep": None})
        shutil.rmtree(old / "newdir")
        os.symlink("keep.txt", old / "added.txt")
        shutil.rmtree(target)
        shutil.copytree(old, target, symlinks=True)
        out2 = self.tmp / "dp2"
        out2.mkdir()
        pack = pu.pack_delta(old, new, out2, dict_mb=1).parts[0]
        before = everything(target)
        with self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target)
        self.assertIn("added.txt", str(ctx.exception))
        self.assertEqual(everything(target), before)

    def test_edit_after_verification_is_detected_and_rolled_back(self):
        _old, _new, target, pack, _ = self.prepare()

        def edit_then_yes(message, assume_yes):
            (target / "keep.txt").write_bytes(b"edited meanwhile!!\n")
            return True

        with mock.patch.object(pu, "_confirm", edit_then_yes), self.assertRaises(pu.PackError):
            self.apply(pack, target)
        self.assertEqual((target / "keep.txt").read_bytes(), b"edited meanwhile!!\n")
        self.assertTrue((target / ".git" / "HEAD").exists())
        self.assertEqual(leftovers(self.tmp), [])

    def test_stale_temp_without_marker_is_reported_and_removed_only_when_confirmed(self):
        _old, new, target, pack, _ = self.prepare()
        stale = self.tmp / ".target.pack-new-ABCD1234"
        build(stale, {"junk.txt": b"half built"})
        before = everything(target)
        with mock.patch.object(pu, "_confirm", lambda message, assume_yes: False), \
                self.assertRaises(pu.PackError):
            self.apply(pack, target)
        self.assertTrue(stale.exists())
        self.assertEqual(everything(target), before)
        self.apply(pack, target)  # assume_yes removes it
        self.assertFalse(stale.exists())
        self.assertEqual(managed(target), managed(new))

    def test_terminal_failed_and_backup_folders_never_block_or_get_deleted(self):
        _old, new, target, pack, _ = self.prepare()
        keep = [self.tmp / ".target.FAILED-20240101T000000Z-1", self.tmp / ".target.BACKUP-20240101T000000Z-1"]
        for path in keep:
            build(path, {"x.txt": b"keep me"})
        self.apply(pack, target)
        self.assertEqual(managed(target), managed(new))
        self.assertTrue(all(path.exists() for path in keep))

    def test_declined_confirmation_changes_nothing(self):
        _old, _new, target, pack, _ = self.prepare()
        before = everything(target)
        with mock.patch.object(pu, "_confirm", lambda message, assume_yes: False), \
                self.assertRaises(pu.PackError):
            self.apply(pack, target)
        self.assertEqual(everything(target), before)
        self.assertEqual(leftovers(self.tmp), [])

    def test_rename_of_base_failing_aborts_cleanly(self):
        _old, _new, target, pack, _ = self.prepare()
        before = everything(target)
        real = os.rename

        def failing(src, dst, *args, **kwargs):
            if Path(src) == target:
                raise OSError(16, "Device or resource busy")
            return real(src, dst, *args, **kwargs)

        with mock.patch.object(os, "rename", failing), self.assertRaises(pu.PackError) as ctx:
            self.apply(pack, target)
        self.assertIn("--out", str(ctx.exception))
        self.assertEqual(everything(target), before)
        self.assertEqual(leftovers(self.tmp), [])

    def test_same_run_final_verification_failure_rolls_back_fully(self):
        _old, _new, target, pack, _ = self.prepare()
        before = everything(target)
        real = pu.root_hash
        calls = {"n": 0}

        def flaky(dirs, records):
            calls["n"] += 1
            return "bad" if calls["n"] == 3 else real(dirs, records)

        with mock.patch.object(pu, "root_hash", flaky), self.assertRaises(pu.PackError):
            self.apply(pack, target)
        self.assertEqual(everything(target), before)
        self.assertEqual(leftovers(self.tmp), [])

    def test_corrupt_delta_pack_leaves_base_untouched(self):
        _old, _new, target, pack, _result = self.prepare()
        text = pack.read_text()
        head, _, rest = text.partition("BEGIN DATA\n")
        broken = head + "BEGIN DATA\n" + rest.replace("A", "B", 3)
        bad = self.tmp / "badpack"
        bad.mkdir()
        (bad / pack.name).write_text(broken)
        before = everything(target)
        with self.assertRaises(pu.PackError):
            self.apply(bad / pack.name, target)
        self.assertEqual(everything(target), before)

    def test_delta_pack_is_much_smaller_than_full_pack(self):
        old, new = scenario(self)
        rng = random.Random(9)
        filler = {f"big{i}.sql": b"".join(f"row {j} {rng.randrange(10**6)}\n".encode() for j in range(4000))
                  for i in range(5)}
        build(old, filler)
        build(new, filler)
        (new / "big0.sql").write_bytes(filler["big0.sql"] + b"one more row\n")
        full = self.pack_a(new)
        delta = self.make_pack(old, new)
        size = lambda res: sum(p.stat().st_size for p in res.parts)
        self.assertLess(size(delta) * 3, size(full))


class RecoveryTests(ModeCSupport):
    """Crash at each commit point, then recover from the marker and filesystem state only."""

    def crash_at(self, label):
        old, new, target, pack, _ = self.prepare()
        before = everything(target)
        pu.CRASH_POINT = label
        with self.assertRaises(pu.SimulatedCrash):
            self.apply(pack, target)
        pu.CRASH_POINT = None
        return old, new, target, pack, before

    def test_crash_before_swap_rolls_back_to_original(self):
        for label in ("after_marker", "after_rename_base", "after_move_1", "before_swap"):
            with self.subTest(label):
                self.setUp()
                _old, new, target, pack, before = self.crash_at(label)
                self.assertTrue(pu.recover(target, log=QUIET))
                self.assertEqual(everything(target), before)
                self.assertEqual(leftovers(self.tmp), [])
                self.apply(pack, target)  # a later run still works
                self.assertEqual(managed(target), managed(new))

    def test_crash_after_swap_or_commit_rolls_forward(self):
        for label in ("after_swap", "after_committed"):
            with self.subTest(label):
                self.setUp()
                _old, new, target, _pack, _before = self.crash_at(label)
                self.assertTrue(pu.recover(target, log=QUIET))
                self.assertEqual(managed(target), managed(new))
                self.assertTrue((target / ".git" / "HEAD").exists())
                self.assertEqual(leftovers(self.tmp), [])

    def test_apply_runs_recovery_first_and_then_stops(self):
        _old, _new, target, pack, before = self.crash_at("after_rename_base")
        result = self.apply(pack, target)
        self.assertTrue(result.recovered)
        self.assertEqual(everything(target), before)

    def test_recovery_time_verification_failure_keeps_failed_tree_under_terminal_name(self):
        _old, new, target, pack, before = self.crash_at("after_swap")
        with mock.patch.object(pu, "root_hash", lambda dirs, records: "bad"):
            pu.recover(target, log=QUIET)
        self.assertEqual(everything(target), before)
        failed = [n for n in leftovers(self.tmp) if ".FAILED-" in n]
        self.assertEqual(len(failed), 1)
        self.assertEqual([n for n in leftovers(self.tmp) if ".FAILED-" not in n], [])
        self.apply(pack, target)  # a terminal FAILED directory never blocks a new run
        self.assertEqual(managed(target), managed(new))

    def test_unknown_state_stops_and_deletes_nothing(self):
        _old, _new, target, _pack, _before = self.crash_at("after_rename_base")
        temp = next(p for p in self.tmp.iterdir() if ".pack-new-" in p.name)
        shutil.rmtree(temp)
        names = sorted(p.name for p in self.tmp.iterdir())
        with self.assertRaises(pu.PackError):
            pu.recover(target, log=QUIET)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), names)

    def test_two_markers_and_unreadable_marker_stop(self):
        _old, _new, target, _pack, _before = self.crash_at("after_rename_base")
        marker = next(p for p in self.tmp.iterdir() if ".pack-state-" in p.name)
        names = sorted(p.name for p in self.tmp.iterdir())
        marker.write_text("{not json")
        with self.assertRaises(pu.PackError):
            pu.recover(target, log=QUIET)
        second_name = marker.name.replace(marker.name.split("pack-state-")[1][:8], "FFFFFFFF")
        shutil.copy(marker, self.tmp / second_name)
        with self.assertRaises(pu.PackError):
            pu.recover(target, log=QUIET)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir() if ".pack-state-" not in p.name),
                         [n for n in names if ".pack-state-" not in n])

    def test_torn_final_journal_line_is_ignored(self):
        _old, _new, target, _pack, before = self.crash_at("after_move_1")
        marker = next(p for p in self.tmp.iterdir() if p.name.endswith(".json") and ".pack-state-" in p.name)
        with open(marker, "a") as handle:
            handle.write('{"rel": "tru')
        self.assertTrue(pu.recover(target, log=QUIET))
        self.assertEqual(everything(target), before)


class PreflightAndCliTests(Base):
    def test_all_problems_are_reported_together_with_install_commands(self):
        with mock.patch.object(pu, "lzma", None):
            problems = pu.preflight("pack-c", {"old": self.tmp / "nope1", "new": self.tmp / "nope2",
                                               "out_dir": self.tmp / "nope3"}, {"dict_mb": 1})
        titles = " | ".join(p.title for p in problems)
        for expected in ("lzma", "nope1", "nope2", "nope3"):
            self.assertIn(expected, titles)
        text = pu._format_problems(problems)
        self.assertIn("Fix:", text)
        self.assertGreaterEqual(len(problems), 4)

    def test_main_returns_3_with_one_report_when_dependencies_are_missing(self):
        src = self.tmp / "src"
        build(src, {"a": b"x"})
        buffer = io.StringIO()
        with mock.patch.object(pu, "lzma", None), contextlib.redirect_stderr(buffer):
            code = pu.main([str(src), "--output-dir", str(self.tmp)])
        self.assertEqual(code, 3)
        self.assertIn("PREFLIGHT", buffer.getvalue())
        self.assertIn("Fix:", buffer.getvalue())

    def test_main_no_args_pack_unpack_and_apply_end_to_end(self):
        quiet = io.StringIO()
        with contextlib.redirect_stderr(quiet):
            self.assertEqual(pu.main([]), 2)
        old, new = scenario(self)
        out = self.tmp / "cli_out"
        out.mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pu.main([str(old), str(new), "--output-dir", str(out), "--dict-mb", "1"]), 0)
            self.assertEqual(pu.main([str(new), "--output-dir", str(out), "--dict-mb", "1"]), 0)
            target = self.tmp / "target"
            shutil.copytree(old, target, symlinks=True)
            self.assertEqual(pu.main([str(out / "new.dpack"), "--base", str(target), "--yes"]), 0)
        self.assertEqual(managed(target), managed(new))
        dest = self.tmp / "cli_dest"
        dest.mkdir()
        cwd = os.getcwd()
        os.chdir(dest)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(pu.main([str(out / "new.pack")]), 0)
        finally:
            os.chdir(cwd)
        self.assertEqual(managed(dest / "new"), managed(new))

    def test_preflight_reports_missing_part_together_with_other_problems(self):
        src = self.tmp / "src"
        rng = random.Random(2)
        build(src, {"a.bin": bytes(rng.getrandbits(8) for _ in range(250_000))})
        out = self.tmp / "o"
        out.mkdir()
        parts = pu.pack_folder(src, out, dict_mb=1).parts
        parts[1].unlink()
        problems = pu.preflight("unpack", {"pack": parts[0], "out_dir": self.tmp / "no-such-dir"}, {})
        titles = " | ".join(p.title for p in problems)
        self.assertIn("missing or damaged", titles)
        self.assertIn("no-such-dir", titles)

    def test_unpack_refuses_when_free_space_is_insufficient_without_writing(self):
        src = self.tmp / "src"
        build(src, {"a.txt": b"x" * 1000})
        out = self.tmp / "o"
        out.mkdir()
        part = pu.pack_folder(src, out, dict_mb=1).parts[0]
        dest = self.tmp / "dest"
        dest.mkdir()
        usage = shutil.disk_usage(dest)
        with mock.patch.object(shutil, "disk_usage", lambda path: usage._replace(free=1024)), \
                self.assertRaises(pu.PackError) as ctx:
            pu.unpack(part, dest)
        self.assertIn("free space", str(ctx.exception))
        self.assertEqual(list(dest.iterdir()), [])

    def test_replace_refused_when_cwd_is_inside_base(self):
        old, _new = scenario(self)
        problems = None
        cwd = os.getcwd()
        os.chdir(old / "sub")
        try:
            problems = pu.preflight("apply", {"pack": __file__, "base": old, "out_dir": None}, {"out": None})
        finally:
            os.chdir(cwd)
        self.assertTrue(any("current directory" in p.title for p in problems))


if __name__ == "__main__":
    unittest.main()
