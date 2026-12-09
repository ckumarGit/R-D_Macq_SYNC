# pack-unpack v2

Packs a folder into copy-paste-safe text parts (each under 200,000 bytes), or packs only the
difference between an old and a new folder, and restores them exactly. One Python file, standard
library only (Python 3.8+, the `lzma` module must be present).

```
python3 /cmd/pack-unpack-v2/pack_unpack.py <folder>                  # Mode A: full pack
python3 /cmd/pack-unpack-v2/pack_unpack.py <old> <new>               # Mode C: delta pack
python3 /cmd/pack-unpack-v2/pack_unpack.py <name>.pack-1             # unpack a full pack into ./<name>/
python3 /cmd/pack-unpack-v2/pack_unpack.py <name>.dpack-1 --base <old>   # old becomes exactly new
python3 /cmd/pack-unpack-v2/pack_unpack.py <name>.dpack-1 --base <old> --verify-only   # only check <old> matches
python3 /cmd/pack-unpack-v2/pack_unpack.py <name>.dpack-1 --base <old> --normalize-eol --ignore-empty-dirs
```

The delta mode is called Mode C in this file, in `DESIGN.md` and in the pack header (`MODE: C`); the top comment of
`pack_unpack.py` calls the same mode "Mode B".

## What is new in v2

| | v1 (`/cmd/pack-unpack`) | v2 |
|---|---|---|
| Compression | zlib level 9 (32 KB window) | LZMA2 solid stream, up to 512 MiB dictionary, files grouped by type, identical files stored once |
| Parts | about 320 for the sample repo (estimated from gzip -9, not run) | 99 for the same repo (measured) |
| Whole file held in memory | yes (about 4 copies) | no: streamed while packing and unpacking |
| Size limit on unpack | fixed 2 GiB | configurable `--max-unpacked-mb` (default 64 GiB) |
| Delta between two folders | no | Mode C: only what changed, applied to the old folder |
| Replace an existing folder | no | Mode C builds the new tree beside the old one, verifies it, swaps it in, with crash recovery |
| Missing dependencies | traceback | one preflight report listing every problem with install commands |
| Part framing | line width 76, 2 KB header budget | line width 160, measured header budget (the cap still holds even if every line ending becomes CRLF) |
| Encodings | base32 | base32 (default, tolerant of case/wrapping/CRLF/UTF-16) or `--encoding base64` (case-sensitive, fewer parts) |
| `.git` file (worktrees, submodules) | packed | treated as unmanaged, like a `.git` folder |

Format 1 packs written by v1 still unpack with v2.

## Mode A: full pack

`pack_unpack.py <folder>` writes `<folder>.pack` (one part) or `<folder>.pack-1 … -N` into the current
directory (or `--output-dir`). Keep all parts in one folder; pass any one of them to unpack.
`--dict-mb N` caps the LZMA dictionary (default 256, maximum 512). Packing peaked at about 10 times the
dictionary in RAM (2.7 GB at 256 MiB); unpacking at 357 MB.

Measured on `/workspace/cgmde.everest-helm-apps` (27,553 managed files, 350.7 MB, aarch64, Python 3.12):

| Setting | Parts | Pack time | Pack peak memory | Unpack time | Unpack peak memory |
|---|---|---|---|---|---|
| base32, 256 MiB dictionary (default) | 99 | 73 s | 2.7 GB | 3 s | 357 MB |
| base64, 256 MiB dictionary | 83 | 68 s | 2.7 GB | not run | not run |

One part cannot hold this repo. The data compresses to about 12 MB, and a part holds under 200 KB.

## Mode C: delta pack

`pack_unpack.py <old> <new>` writes `<new>.dpack` / `<new>.dpack-1 … -N`. Per path it records one of:
keep (nothing stored), delete, add, modify (a line delta against the old file, or the whole file if that
is smaller), copy/rename of an existing old file (by content hash), chmod-only, and empty folder add/remove.

Measured for `/projects/everest-helm-apps` to `/workspace/cgmde.everest-helm-apps`:
13 parts, 16 s, 337 MB peak. 23,391 files unchanged, 1,563 added, 2,136 modified (2,135 as line deltas),
463 copied from existing old content, 201 deleted, 182 folders added, 50 removed.

### Applying a delta pack

`pack_unpack.py <name>.dpack-1 --base <old>` turns `<old>` into exactly the new tree:

1. Recovery of any interrupted earlier run comes first (see below); `--out` skips it.
2. `<old>` is hashed and compared with the fingerprint in the pack. If it differs, nothing is touched and the error
   lists the folders that differ, then up to 20 differing files, each named as missing, extra, content changed,
   permissions changed (not on Windows), or line endings only (CRLF here and LF in the pack, or the reverse), then
   any folder that exists on only one side. It adds a hint for `--normalize-eol` when a line-endings-only file is
   listed and that flag is off, and a hint for `--ignore-empty-dirs` when that flag is off, no file is listed as
   missing or extra and a folder is listed (that hint can still appear when a content difference makes the flag
   insufficient). `--normalize-eol` and `--ignore-empty-dirs` (below) relax this check.
3. The new tree is built in `.<old>.pack-new-<id>` next to `<old>` (same filesystem) from the old files plus the
   pack, and verified against the new tree's fingerprint.
4. You are shown a summary and asked to confirm (`--yes` skips the question).
5. Commit: `<old>` is renamed to a backup, entries the tool does not manage (`.git`, caches, symlinks) are
   moved (never copied) into the new tree, the new tree is renamed to `<old>`, it is verified again, and the
   backup is deleted (`--keep-backup` keeps it as `.<old>.BACKUP-<utc>-<n>`).

Other options: `--out DIR` builds `DIR/<new name>` and leaves `<old>` untouched; `--verify-only` only checks
that `<old>` matches (it stops right after step 2: no temporary folder, no marker, no prompt; the step 1 recovery still runs first and can change leftover folders of an interrupted run, and `--out` skips recovery); `--discard-unmanaged` allows dropping VCS or symlink entries that sit inside folders the new
version deletes (cache folders such as `__pycache__` are dropped automatically and counted in the summary).

Safety rules enforced before anything is changed: `<old>` must match the fingerprint; an unmanaged entry
that collides with a managed path of the new tree aborts; unmanaged entries inside deleted folders abort unless
they are caches or you pass the flag; the current directory must not be inside `<old>`; `<old>` must not be a
mount point or symlink; free disk space for the new tree is checked. The old tree is re-checked (size and
mtime of every file) right after it is renamed aside; an edit made in between rolls everything back.

### When `<old>` is not byte-identical: `--normalize-eol` and `--ignore-empty-dirs`

Both are off by default, so the default check stays byte-exact. Both still check the whole old fingerprint with
sha256, on the hashes of the files as the pack's old folder had them. Anything else that differs is still refused,
and `<old>` is left untouched.

- `--normalize-eol`: a file counts as matching when it differs from the pack's old folder only by line endings, in
  either direction (a Windows git checkout turns LF into CRLF, or the pack was made from CRLF files and `<old>` has
  LF). The rebuilt tree gets exactly the line endings that were packed, so unchanged files are rewritten to the
  packed endings. A file with the same line endings on both sides is not touched. Needs a pack that carries the
  per-file list (`old_index`, below); with an older pack it changes nothing and the normal error is raised.
  Limits: a file is accepted only if folding CRLF to LF here (then, for a CRLF pack, LF back to CRLF) gives exactly
  the packed bytes. Any other change, including a lone CR that was added, removed or turned into LF, is refused as a
  content difference. A file whose packed copy has mixed endings is refused; a mixed file here is accepted when the
  packed copy has one ending. Files over 8 MiB are not converted (the error says so).
- `--ignore-empty-dirs`: folders that hold no managed file may differ (git does not keep empty folders). Folders in
  `<old>` that the pack does not have are dropped, and empty folders the pack has are created. A folder that holds a
  managed file is never ignored.

The tool prints how many files were converted and which folders were dropped or created, in the confirmation
message (or at once with `--verify-only` or `--out`).

### The file list in a delta pack (`old_index`)

Each delta pack now stores, for every file of the old folder, its path, permission bits, size and the first 8 hex
characters of its sha256. It is used only to name the differing files in the error above and to find files that
differ by line endings only; the final check always uses the full hashes. Cost: measured on a 72-file tree, the pack
grew by 2,093 and 2,106 bytes in two measurements on copies of `/workspace/git.test_fw_support/.github` (about 29 bytes per file). That rate was not measured on larger trees; a tree of
tens of thousands of files may need extra parts. It also means unchanged file names and hash prefixes are
visible in the pack text. A pack made before this key existed still applies, but its mismatch error cannot name
files and `--normalize-eol` cannot work.

### Crash recovery

Before the first change a marker `.<old>.pack-state-<id>.json` is written next to `<old>`, with a write-ahead
journal of every moved entry (each line is written and fsynced before the move). If the process dies, the next
run with the same `--base` repairs the state from the marker and the observed folders, without needing the
pack parts:

| base | backup | temp | Action |
|---|---|---|---|
| present | absent | any | clean up leftovers (stops if the temp still holds moved entries) |
| absent | present | present | move journaled entries back, rename backup to base |
| present | present | absent | verify base against the marker; pass: finish the replace; fail: roll back |
| anything else | | | stop and print the paths; nothing is renamed over an existing folder or deleted |

A tree that fails verification during recovery is never deleted: it is kept as `.<old>.FAILED-<utc>-<n>`.
Folders named `*.FAILED-*` and `*.BACKUP-*` are kept by the tool forever and never block a later run.
A temporary `.<old>.pack-new-*` folder with no marker (a crash before the commit) is reported and removed only after
confirmation.

## What "exact" means

Restored exactly: every managed file's bytes, its permission bits (`mode & 0o777`, except where either side is Windows: see Known limits), the set of paths, and empty
folders. Not restored: modification times, ownership (unless running as root, then the new tree takes the
owner of the old folder), setuid/setgid/sticky bits, extended attributes, folder permissions other than the
root folder's, and symlinks.

Unmanaged entries are never packed and never reproduced: `.git` and other VCS folders or files, caches
(`__pycache__`, `.pyc`, `.DS_Store`, ...), symlinks, special files, and the pack part files themselves
(recognized by their name plus the `PACK-UNPACK FORMAT` line, so a file that is merely named `x.pack` is packed
normally). After a Mode C replace they stay where they were. An unmanaged file that exists in the new folder
but not the old one (for example a `.DS_Store`) is not created.

## Preflight

Every run first collects all problems and prints them in one report (exit code 3), for example:

```
PREFLIGHT: 2 problem(s) found; nothing was changed.
  1. Python module 'lzma' is missing
     This Python was built without liblzma; v2 packs need it.
     Fix: sudo apt-get install -y liblzma-dev  (then rebuild Python if it is pyenv/source built), or ...
  2. Folder not found: /projects/nope
```

Checked: Python version, `lzma` and `zlib`, input folders and pack files, that all parts of a pack are present
and undamaged, output folder writable, disk space, the rename prerequisites for a replace, and (as a warning)
available memory. Install hints cover Debian/Ubuntu, RHEL/Fedora, macOS and conda; they are looked up from
package names and were not run on those systems.

## Tests

```
python3 -m unittest /cmd/pack-unpack-v2/test_pack_unpack.py -v
```

76 tests (75 run, 1 skipped when the v1 tool is not installed), about one second. They cover: both modes round-tripping (unicode names, empty files, binary, modes,
CRLF and no-final-newline files, duplicate files, empty folders, file/folder type changes), the 200,000-byte cap
under CRLF, corrupt/missing/foreign parts, case-mangled/CRLF/UTF-16/BOM parts, base64, unsafe paths, v1 packs,
the delta format on awkward inputs, the whole replace sequence including a simulated crash at every commit point
followed by recovery, unknown-state refusal, torn journal lines, a wrong base, swapped arguments, an edit during
the run, a failing rename, stale temp folders, preflight reporting several problems at once, and the CLI. They also
cover the file-level mismatch report (missing, extra, content, permissions, line endings in both directions,
truncation, malformed or hostile `old_index` entries), `--normalize-eol` and `--ignore-empty-dirs` alone and
together (in place, with `--out`, with `--verify-only`, through the command line, on the forced Windows branch, on
a pack without a file list, and with the size cap), and that each hint appears only when it would help.

## Known limits

- Tested on Python 3.12 only. Python 3.8 compatibility is checked by static analysis (`ruff --target-version py38`),
  not by running it.
- `--normalize-eol` and `--ignore-empty-dirs` were tested on Linux with simulated Windows trees. After they were
  added, a tester reported that a delta pack worked against a Windows git checkout (CRLF files, an extra empty
  folder). That is a report, not a recorded test: the command and output were not kept, and it is not known whether
  it was an in-place apply or `--verify-only`.
- The per-file tag is 8 hex characters (32 bits); a wrong file that passes it is still caught by the full
  fingerprint.
- Windows: Mode A and unpack work as in v1. The in-place replace (`--base`) is allowed on Windows but has only been
  exercised on Linux with the Windows code paths forced on (tests in `WindowsBranchTests`); it has not run on real
  Windows (see the tester report above, which is not a recorded test). Windows has no Unix permission bits, so there the old and new folders are verified with mode-free
  fingerprints (`old_root_nm`, `new_root_nm`, `old_dirs_nm`) and permissions are not applied. Delta packs made before
  these fingerprints existed are refused on Windows with "Re-make the pack"; make them again with the current tool.
  Renaming the folder fails if another program holds a file in it open (editor, antivirus, Explorer window); the
  tool then stops with nothing changed.
- Names: delta packs warn about names Windows cannot hold or that differ only in case, in the new folder and (labelled `old folder:`) in the old folder, which a Windows apply has to read; applying such a pack on
  Windows/macOS is refused before anything changes. Old files whose names are stored in decomposed Unicode (NFD) are
  read from their real path. Unmanaged entries with NFD names are still matched by their normalised name.
- Not handled: folders on exFAT/FAT/NTFS mounts seen from macOS/Linux report fake permission bits, so a pack with
  real modes will not match there; Windows long-path (`\\?\`) names beyond 260 characters; a brief antivirus lock is
  retried 5 times (0.5 s apart) on the two directory renames only.
- Cross-platform: packs record whether their permission bits are real (`modes`). A pack made on Windows unpacks on
  macOS/Linux with mode-free verification; new files get 0644; modified, renamed/copied and mode-changed files keep the mode
  of the old file they came from. A pack made on macOS/Linux unpacks on Windows with permissions skipped. Tested by forcing the Windows branches
  on Linux (`CrossPlatformTests`), not on a recorded real Windows run.
- Not covered by tests: signal handling during the commit, the root ownership copy, mount points, rename across
  devices, and multi-GB inputs. The unpack and pack memory figures above are measurements on one repository.
- Mode C stores added files whole. It does not search for a similar old file as a delta base for a new path
  (the solid LZMA stream still exploits the similarity).
- There is no `--optimize` mode that tries several sort orders; base85 is not offered.
- Everything the pack encodes is held in memory as text before the parts are written (about 20 MB for the sample
  repo). Delta packs also hold the changed content in memory when applied.
- `DESIGN.md` records the agreed design and its independent review history.
