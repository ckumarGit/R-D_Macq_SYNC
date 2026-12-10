# pack-unpack v3.2 design

**What this is.** The agreed design of the tool and the reasons behind it: what each mode must do, how a replace stays safe, how a crash is repaired, and the rules for any future change. It is a record, not a how-to: for commands and options read [README.md](README.md). The implementation follows this record except where README "Known limits" says otherwise. Unfamiliar word: [Glossary](#glossary).

## Index

| I want to | Go to |
|---|---|
| See the pipeline in one picture | [Overview](#overview) |
| Know which revision added what | [Revisions](#revisions) |
| See the requirements, CLI and what "exact" means | [Requirements and CLI](#requirements-and-cli), [What exact means](#what-exact-means) |
| Understand how packs are built | [Mode A pack](#mode-a-pack), [Mode B pack](#mode-b-pack) |
| Understand the checks before a replace | [Mode B apply: verification](#mode-b-apply-verification) |
| Understand the replace and its crash safety | [Mode B apply: replace](#mode-b-apply-replace), [Crash recovery](#crash-recovery) |
| See why `--exclude` works the way it does | [Exclude patterns (rev 16)](#exclude-patterns-rev-16), [Usage flow and the git gap (rev 15)](#usage-flow-and-the-git-gap-rev-15) |
| See the run log design, or the delta against a full pack | [Run log (rev 13)](#run-log-rev-13), [Delta against a full pack (rev 14)](#delta-against-a-full-pack-rev-14) |
| Change the tool without repeating old mistakes | [Rules for future changes](#rules-for-future-changes) |
| Check how it is tested | [Tests](#tests) |

## Overview

<details open>
<summary>Flow diagram: from folder to text parts and back</summary>

```mermaid
flowchart TD
    S["Scan folder, skip\nunmanaged and excluded"] --> H["Hash files and\nbuild fingerprints"]
    H --> M{"Pack mode?"}
    M -->|A| PA["Write full manifest\nand contents"]
    M -->|B| PB["Write only the difference\nplus fingerprints"]
    PA --> L["Compress, encode,\nsplit into parts"]
    PB --> L
    L --> U["Read parts, verify,\nunpack or apply"]
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class M decision
    class S,H,PA,PB,L,U action
```

</details>

Order of work was: Mode A core and tuning; Mode B delta prototype (gate) then full; unpack, replace and recovery; tests, README, real run.

## Revisions

| Rev | Tool | Added |
|---|---|---|
| 11 | v2 | Mode B replace on Windows, with mode-free fingerprints |
| 12 | v2 | `old_index`, the file-level mismatch report, `--normalize-eol`, `--ignore-empty-dirs` |
| 13 | v3 | [Run log](#run-log-rev-13); names settled as Mode A and Mode B, format id `C` kept inside pack files |
| 14 | v3.1 | [Delta against a full pack](#delta-against-a-full-pack-rev-14) and a mismatch hint; format unchanged (FORMAT 2), so v2, v3 and v3.1 read each other's packs |
| 15 | v3.1 | Documentation only: [Usage flow and the git gap](#usage-flow-and-the-git-gap-rev-15) |
| 16 | v3.2 | [`--exclude PATTERN`](#exclude-patterns-rev-16); format unchanged |

## Requirements and CLI

Existing tool: `/cmd/pack-unpack/pack_unpack.py` (v1): folder to manifest and contents, zlib(9), base32 text split into parts under 200,000 bytes (sized as if CRLF). Python 3.8+ stdlib only. Standards: `/test_tools/CLAUDE.md` (imports at top, no `__init__.py`, no emojis in logs or comments).

Requirements (from the user):
- Mode A: new full pack of one folder, strict 200 KB cap per part, minimum number of parts, text only.
- Mode B: delta pack from OLD and NEW trees (format id C). Unpacked against OLD; OLD is REPLACED so it becomes exactly NEW (modulo documented exclusions). The new tree is not available at unpack time.
- No single-file mode. Chained packs out of scope.
- Dependency preflight: report ALL missing items with install commands at start; never fail midway.
- README next to the tool explaining what is new; tests alongside; v1 packs must still unpack.

| Command | Meaning |
|---|---|
| `pack_unpack.py <folder>` | Mode A: `<name>.pack` or `<name>.pack-1..N` |
| `pack_unpack.py <old> <new>` | Mode B: `<new_basename>.dpack` or `.dpack-1..N` |
| `pack_unpack.py X.pack[-N]` | unpack A into the current dir (as v1) |
| `pack_unpack.py X.dpack[-N] --base <old>` | unpack B: replace old (confirm prompt; `--yes` skips) |

Options: `--out DIR` (build new tree in DIR, leave old alone), `--keep-backup`, `--discard-unmanaged`, `--verify-only`, `--normalize-eol`, `--ignore-empty-dirs` (both off by default), `--dict-mb N`, `--encoding base32|base64`, `--max-unpacked-mb N`, and (rev 16) `--exclude PATTERN` when packing.

- The header records mode, FORMAT 2, and the old and new folder names (shown in the prompt; guards against swapped arguments). A new filename regex covers `.dpack`; the v1 reader is kept for FORMAT 1.
- Only ACTUAL part files are excluded from scans: a file whose name matches the pack-name regex AND whose first 4 KB, run through the same decoder as the part reader (UTF-16/BOM tolerant, as v1 `_decode_text`), contain the `PACK-UNPACK FORMAT` line. Excluded files are always listed in the output (as v1 does); other files named `*.pack*` stay managed. Pack and unpack read all parts fully into memory before any filesystem change. Pack refuses to write output inside the scanned tree(s).

## What exact means

v1 rules plus: a `.git` FILE (worktree or submodule) is unmanaged. Unmanaged = excluded names, symlinks, non-regular files. "Exact" = every managed file's bytes + `mode & 0o777` + empty dirs + path set. Not promised: mtime, ownership, setuid/gid/sticky, xattrs, symlinks, and excluded files that exist in NEW (for example `.DS_Store`) are not reproduced.

## Mode A pack

Streamed, with no whole-repo copies in memory:
1. Scan; dedupe by sha256 (duplicates stored once, referenced by path).
2. Order unique files by content type (sql, yaml, py, md, other) then name.
3. Manifest + contents into one lzma stream (FILTER_LZMA2, PRESET_EXTREME), fed in chunks.
4. base32 text; part bodies spooled to temp files; headers finalised after the total n is known.
5. Part framing: fixed-width header fields (budget measured, about 600 bytes, not 2048); line width 160 with CRLF-safe sizing; a hard assert that every part is under 200,000 bytes even if all line endings become CRLF.

Dictionary: default 256 MiB (`--dict-mb`, max 512 MiB). Measured by a reviewer: pack at 512 MiB peaked at about 3.5 GB RSS (about 7 times the dictionary); unpack needs about the dictionary. The memory preflight is a best-effort WARNING only (sysconf, `/proc/meminfo`, cgroup `memory.max` if readable; the stdlib cannot see all limits). Part count versus dictionary size was measured during the build. `--encoding base64` is case-sensitive: the parser must not uppercase the body for it (v1 uppercases); documented as less tolerant. base85 was dropped (symbols corrupt in chat and mail). Default base32 tolerates case changes. The tool reports part count and ratio. `--optimize` (try sort orders) only if time permits.

## Mode B pack

Manifest model (canonical, sorted): per file (path, mode, size, sha256); directories listed explicitly when empty. Operation classes: keep, delete, add (full), modify (content delta and/or mode change), chmod-only, rename/copy (old hash ref), mkdir/rmdir for empty dirs.

Stored hashes (a full sha256 per file would double the pack, so):
- tree root hash of the OLD manifest (full sha256) + file count
- Merkle: one 8-byte hash per OLD directory (to diagnose which directories differ)
- 16-byte truncated sha256 only for files referenced by delta/rename ops (old side)
- tree root hash of the NEW manifest (full sha256) over every file's (path, mode, size, full sha256), verified after the build
- per-file full sha256 for added and modified NEW files (content correctness)
- rev 12 `old_index`: for every OLD file [mode, size, first 8 hex chars of sha256] keyed by path. It only names differing files in the mismatch error and finds line-ending-only differences; it is never the proof of equality (the full root hash is). Measured cost: +2,093 and +2,106 bytes on two copies of a 72-file tree (about 29 bytes per file). It exposes unchanged file names in the pack. Optional on read: older packs apply, with a directory-level error only.

Delta (pure stdlib): split bytes on `b"\n"` keeping line ends (never `splitlines`); the last unterminated segment is distinct; `difflib.SequenceMatcher(autojunk=False)` over line lists; ops = copy(old_line_start, count) | literal bytes, varint encoded; whole-store if the delta is not smaller (raw size) or the file is over 8 MB, over 200k lines, or binary-looking (NUL). Everything goes into one solid lzma stream. Measurement gate: a reviewer's prototype (difflib on 2,247 modified files + lzma) gave about 1.35 MB of content, about 11 parts BEFORE hashes; the real count was measured by the actual tool and reported before finishing.

## Mode B apply: verification

1. Preflight; read all parts into memory. Resolve the `--base` real path (a symlink base is refused, or its resolved path is used explicitly stated). Refuse if base is a mount point, is or contains cwd, or its parent is not writable. Test that a rename of base within its parent works (same-device check only; the real rename in commit step b is the actual probe and aborts cleanly). Suggest `--out DIR` on failure. No in-place-sync fallback.
2. Verify OLD against the stored tree root hash. Mismatch: abort and report, in this order, differing directories (Merkle); up to 20 differing files from `old_index` (missing, extra, content, permissions when modes are real, line endings only in either direction); folders present on one side only; then hints. The `--normalize-eol` hint appears when a line-endings-only file is listed and the flag is off; the `--ignore-empty-dirs` hint when the flag is off, no file is missing or extra and a folder is listed (even if a content difference makes it insufficient). Touch nothing. Record a stat snapshot (size, mtime_ns) of all managed files and a directory listing.

**Relaxed verification (rev 12).** The default stays byte-exact. Two opt-in flags relax it; each still ends in the full old root hash, so the proof of equality is unchanged and a failure leaves OLD untouched. Limits as a user sees them: README "When the old folder differs".
- `--normalize-eol`: for each OLD file whose 8-char tag does not match, try CRLF to LF, or LF to CRLF after folding; keep the conversion whose tag matches, re-hash it in full and check the root hash on those records. The build reads such files in the pack's flavour, so the new tree equals the packed NEW tree byte for byte. Never converted: identical endings on both sides, a packed copy with mixed endings, a changed lone CR, a size over 8 MiB. Needs `old_index`; without it nothing is converted.
- `--ignore-empty-dirs`: replace the scanned folder list by the pack's `old_dirs` keys before the root-hash check. Extra folders without a managed file are dropped (they stay in the backup); missing empty folders are created. A folder with a managed file fails the root hash.

Conversions and dropped or created folders are reported once, in the confirmation message (or at once for `--verify-only` and `--out`).

## Mode B apply: replace

After verification (step 2 above):
3. Build NEW in a temp dir NEXT TO base, same filesystem: `.<base>.pack-new-<packid>`. Unchanged files are read from OLD (verified in step 2).
4. Verify every added or modified file's sha256, then the NEW tree root hash. Failure: delete temp, old untouched.
5. Re-check the OLD stat snapshot (detects edits since step 2). Changed: abort, delete temp.
6. Pre-commit checks (nothing mutated yet): scan OLD for unmanaged entries. Inside a directory NEW deletes: rebuildable cache and OS-junk names (v1 cache lists, `__pycache__`, `.pyc`, `.DS_Store` ...) are auto-discarded and counted in the prompt; VCS dirs/files, symlinks and unknown entries abort unless `--discard-unmanaged`. A collision (unmanaged old entry where NEW has a managed file or dir) aborts.
7. When euid is 0: chown of the new tree to the owner of the old root and the root-dir mode copy are done on the TEMP tree before the swap (see step c), with a warning. Warn that processes with cwd inside old go stale.

The confirmation prompt shows old and new folder names, counts (added, modified, deleted, renamed, chmod), unmanaged entries carried over, and disk needed. `.git` is MOVED, not copied (instant, no 441 MB copy).

**Commit phase** (POSIX and, since rev 11, Windows; SIGINT/SIGTERM ignored for its duration). Write-ahead rule: every journal or marker entry is written and fsynced BEFORE the action it describes; the parent dir is fsynced around renames. Recovery is idempotent (an entry may be at either its source or destination).

<details open>
<summary>Flow diagram: commit steps a to f</summary>

```mermaid
flowchart TD
    A["Write marker\n(phase begin)"] --> B["Rename base\nto backup"]
    B --> C["Rescan backup,\nmove unmanaged to temp"]
    C --> D["Rename temp\nto base"]
    D --> E{"Swapped base\nverifies?"}
    E -->|yes| F["Mark committed,\ndelete backup and marker"]
    E -->|no| R["Roll back from\nmarker and folders"]
    C -.->|drift found| R
    B -.->|rename fails| Z(["Abort,\nchange nothing"])
    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class Z start
    class E decision
    class A,B,C,D,F,R action
```

</details>

| Step | Action |
|---|---|
| a | Write the marker (phase `begin`, empty journal). |
| b | Rename base to `.<base>.pack-old-<packid>`. This is the real probe: if it fails (EBUSY on a bind mount, EXDEV, permissions) nothing has changed; remove marker and temp, abort, suggest `--out DIR`. |
| c | Rescan the BACKUP (the unmanaged set and the managed stat snapshot may have drifted since the pre-commit scan, for example new `__pycache__` or writes through open handles). Drift in managed files, or an unplanned unmanaged entry that the rules above would abort on: roll back (phase `begin`). Then for each unmanaged entry to keep: journal it, then `os.rename` it into the temp tree at the same relative path (same filesystem; `.git` is moved, never copied). Auto-discard entries stay in the backup. Apply chown (euid 0) and root-dir mode to the temp tree here, before the swap. |
| d | Rename temp to base (no marker change: the observed state R3 identifies it). |
| e | Sanity check of the swapped base: managed file count and the NEW tree root hash (full hash; takes seconds). Failure: roll back as in R3 (rename base to the temp name, then R2). Success: marker phase `committed` (written and fsynced). |
| f | Delete the backup unless `--keep-backup` (read-only dirs handled via chmod-on-error; rmtree problems are warnings, not a swap failure); delete the marker last. |

Marker `.<base>.pack-state-<packid>.json` lives in the parent, outside the tree. Content (written and fsynced before the first mutation): packid, phase (`begin` | `committed`), `keep_backup`, the NEW tree root hash and managed file count (so recovery can verify without the parts), and the write-ahead move journal (entry written before its rename; replay is idempotent: if src exists skip, if only dst exists move back). Only `committed` changes behaviour; everything else is decided from the OBSERVED existence of base, backup and temp, never from the phase alone.

**Windows (rev 11).** The Mode B replace is allowed. Windows reports synthetic modes, so the pack also stores mode-free fingerprints (`old_root_nm`, `new_root_nm`, `old_dirs_nm`; the marker carries `new_root_nm`) and Windows verifies with those; modes are not applied there. Headers also carry `modes` (false when packed on Windows): such packs verify mode-free everywhere and apply default modes. Packs without the `_nm` keys are refused on Windows. Tested with the nt branches forced on Linux, not on real Windows (see README "Known limits"). The geteuid, signal, chmod and dir-fsync calls are guarded.

## Crash recovery

Recovery runs BEFORE the normal preflight and needs only the marker and the filesystem state, not the part files. "temp" below means whichever of `.<base>.pack-new-<packid>` or `.<base>.pack-failed-<packid>` exists (both exist: STOP).

| State | Observed | Action |
|---|---|---|
| R1 | backup absent | Guards first: (a) base absent: STOP and report (never silently remove the marker); (b) any journal entry whose destination exists in temp and whose source does not: STOP and report (temp may hold the only copy of a moved `.git`; the failed dir is checked too). Only when base is present, backup absent and the journal empty or fully replayed: remove the marker, then temp (exact name pattern). After step f this is a harmless cleanup. |
| R2 | base absent, backup present, temp present | Replay unreturned journal moves (temp to backup); on any error STOP and report (never delete temp). Then rename backup to base, remove temp, remove marker. Also the state after a crash in the middle of a rollback, and after a crash during the hash-failure rollback (replay comes from the failed dir; then the failed tree gets its terminal FAILED name and the path is reported). |
| R3 | base present, backup present, temp absent (the swap happened) | If phase `committed`: roll forward (delete backup honoring `keep_backup`, remove marker). Else verify base against the marker's NEW root hash: pass: write phase `committed` and roll forward; fail: roll back (rename base to `.<base>.pack-failed-<packid>` so nothing the user touched is deleted, replay moves from it back into the backup, rename backup to base, move the failed tree to its terminal `.<base>.FAILED-*` name and report that path). A same-run step-e failure (the tree this run just built, unmodified) may delete it. |
| R4 | base absent, backup present, temp absent; or base, backup and temp all present; or anything else | Unexpected: never rename onto an existing base and never delete anything; STOP and print the exact paths and states. |

Rules:
- **FAILED-tree rule** (overrides every "remove temp" step): a `pack-failed-<packid>` directory is never deleted by recovery. While the rollback is incomplete (replay not finished or backup not yet renamed to base) it is only a source for replay. Once complete (base present, backup absent, replay done) recovery moves it to a unique terminal name `.<base>.FAILED-<utc-timestamp>-<n>` (never overwrites an existing path; n increments), THEN removes the marker, and prints the terminal path. A crash between those two steps is R1 with a pack-failed dir present only if it crashed before the rename; it is finished the same way. `*.FAILED-*` directories are outside every recovery pattern, never block a later run on the same base, and are only listed informationally by stale detection; the tool never deletes them.
- An unparseable marker: STOP (print its path).
- Marker writes are atomic (write temp file, fsync, rename, fsync parent), including the `committed` update, and copy the journal. The journal is appended as one line per entry; recovery ignores a trailing partial line (its move was never performed). More than one marker for the same base: STOP.
- Stale cleanup: a `.<base>.pack-new-*` directory with no marker (SIGKILL before commit) is detected by later runs (exact pattern, no marker) and reported; removed only after a prompt or `--yes`. SIGINT/SIGTERM before commit delete the temp tree via a handler.

## Preflight

All problems are collected into one report, with install commands per detected OS. The entry file must parse on old Pythons (`from __future__ import annotations`; no `removeprefix`, no `hashlib.file_digest`, no `X | None` at runtime). Checked: Python 3.8 or newer; guarded imports of lzma, zlib, hashlib, base64, binascii, unicodedata, secrets; free disk (temp tree + backup); write permission; paths exist; all parts present and consistent; a best-effort RAM warning. Install hints: Debian `liblzma-dev` (+ rebuild pyenv/source Python), RHEL `xz-devel`, macOS `brew install xz`, conda `install xz`. Untested on 3.8 and other OSes (only 3.12 here); stated in the README.

## Run log (rev 13)

Requirement (user): every run, Mode A and Mode B, pack and unpack, pass and fail, writes `pack_unpack_<UTC stamp>.log` in the current directory, as evidence of how it succeeded, why it failed, and which files were processed or not and why. Core design, formats, flags, exit codes and stdout stay unchanged. What is recorded: README "Run log".

- **Invariant.** A write-only side channel: no result, exit code, option, format, hash, scan rule or stdout line depends on it. Console additions are only on stderr (the `Log:` line; a note when the log went to the temporary folder or could not be written; skipped when stderr is closed) plus one sentence in `USAGE_TEXT`. No extra file reads or hashing. Resolving folders for the log rule never raises into the tool; argparse errors are recorded through an `error()` override.
- **Mechanism.** Module-level `_RunLog` (None outside `main`). `main()` creates it, runs `_main()` (the former body) and, in `finally`, writes the `result` line and prints `Log:`. Library functions call `_trace(text)` (a no-op without a log), so library calls and unit tests write nothing. Console output goes through `_out(text, err)`; `apply_delta_pack(log=_out)`.
- **Folder.** Lines are buffered until the folders are known (after the mode is decided, before preflight). Current directory, unless it is inside or equal to the source, old, new or base folder: then the temporary folder, announced on the console and in the log. Reason: a log inside a scanned folder would be packed or break the old-folder check. `LOG_DIR` is a test hook like `CRASH_POINT`.
- **Naming and safety.** Opened with `x` (never overwrites; `-2`, `-3`); ASCII only; flushed per line; a failure to write prints one note and the run continues unchanged; unexpected exceptions are recorded with a traceback and re-raised. The tool never deletes logs.
- **Tests.** `RunLogTests` (20); an equivalence check against the pre-change tool (16 scenarios: rc, stdout, stderr, cross-unpack and cross-apply, trees byte-equal); a diff audit (every removed line is a print swapped for `_out`, a text rename, or the usage sentence).

## Delta against a full pack (rev 14)

Problem (from v3 run logs): the old-folder check is exact by design, so a delta made from a copy that is not byte-identical to what the receiver unpacked is refused (19 extra files, 6 CRLF-only files, 62 mode changes in the logged case). The tool was right; the old side was wrong. Requirement: a delta against exactly what the receiver holds, with no weakened check and no format change.

- **CLI.** `<part of a full pack> <new folder>` (two arguments, the first an existing file) is a Mode B pack whose old side is that pack. A delta pack as old side is refused in the preflight.
- **Mechanism.** `pack_delta_from_pack` unpacks the full pack into `tempfile.mkdtemp(prefix="pack_unpack_baseline-")`, calls the unchanged `pack_delta`, and removes the folder in `finally` (`_rmtree_force`). `old_name` in the header is the folder name stored in the pack.
- **Added:** the stdout line "Old side: full pack ..."; a mismatch hint (for missing, extra, content or permission differences only) telling the sender to use what the receiver holds; output problems are checked before unpacking; a failed removal of the temporary folder prints a note. **Unchanged:** format, hashes, the exact check, flags, exit codes.
- **Not done on purpose:** a tolerant old check, adopting extra files (an exclusion list came in [rev 16](#exclude-patterns-rev-16)).
- **Tests.** `BaselinePackTests` (12). Verified on copies of the real trees: the delta from the differing copy is refused with the logged symptoms; the delta from the full pack applies with no flags and equals the new folder byte for byte.

## Usage flow and the git gap (rev 15)

Documentation only, learned from v3 run logs and the user's explanation. The flow (N, A, W, G), its diagram and the table of differences are in README "Git in the middle". `git.test_fw_support` is only the example repo; no name, path or file pattern of it may be hard-coded.

- **Failure.** The delta stores the fingerprint of G, the apply compares it to W, the check is exact, and G is not W. Example numbers: G 365 files, W 384, N 385; 19 files in W that G lacks (18 `*.log`, one `.env`); 6 files CRLF in W and LF in G; every G file mode 644 while N has 64 files that are not (`chmod=62` in the pack log). Causes are inferred from these facts, not read from the receiver's git settings.
- **Diagnosis.** The apply log lists the full `differing file:` lines; the pack log shows `add` entries for files W already holds, and many `chmod` entries.
- **Coverage at rev 15.** Line endings: `--normalize-eol`. Empty folders: `--ignore-empty-dirs`. Modes on Windows: mode-free fingerprints. Extra files in W: refused by the exact check; the escape that always fitted was a delta against the full pack (or a byte-identical copy of W). Rev 16 added `--exclude`.

## Exclude patterns (rev 16)

Agreed answer to "how does the tool know which file is git-ignored and which is really missing": it does not know. It is told, by the person who makes the pack, with `--exclude PATTERN` (repeatable). The tool reads no git ignore file, calls no git command, and does not guess patterns. That keeps the tool one stdlib file and keeps the user in control; the price is that a pattern that also matches a real source file hides it (the run log lists every excluded entry).

| Topic | Design |
|---|---|
| Mechanism | A matching name becomes an unmanaged entry of the new kind `excluded` in `scan_tree` (symlink, special and built-in cache names are still decided first). Unmanaged entries are already never packed, never compared and carried across an in-place replace, so the receiver's matching files are never overwritten or deleted by the apply, and every existing check (old fingerprint, rebuilt tree, final tree, post-rename drift check, recovery) sees the same set without a per-site change. |
| State | One module value `_EXCLUDE` (folded patterns), set only by `_excluding()` (`pack_folder`, `pack_delta`) or by the apply and recovery wrappers, and always restored in `finally`. Library calls without patterns behave as in v3.1. |
| Matching | `_matches_exclude`, defined once: names and patterns are NFC-normalised and casefolded on every platform (paths are NFC already), so a pack means the same on Mac, Linux and Windows. `fnmatch.fnmatchcase`, so `*` also matches `/` in a path pattern. A pattern with `/` is tested against the path inside the folder, without `/` against the name. A matching folder is skipped with its subtree. |
| Validation | `_clean_patterns`: text, no leading or trailing space, no backslash, no NUL, no `/` at either end, at most 256 patterns of 256 characters (a hostile pack header cannot make every scan slow); duplicates dropped. |
| Header | Delta packs get an optional `exclude` list only when patterns were given (fingerprints and `old_index` are then over the non-excluded set); the recovery marker copies it. A pack without patterns is the same as in v3.1. Mode A packs do not record the patterns (nothing reads them) and an unpack scans nothing. The format stays 2. |
| CLI | `--exclude` with an unpack or apply is an error (the pack carries its own patterns), so nobody believes it changes the apply. |
| Folders holding only excluded names | Stay ordinary managed folders with no managed file; `--ignore-empty-dirs` covers the clone-versus-receiver difference. Ignored files in a folder the new version keeps (also when it gains or loses tracked files) are carried across; tested. **Stop case** (nothing changed): the receiver has a folder that neither the old side nor the new folder has, holding only excluded files; the existing unmanaged-entry rule refuses it, and `--discard-unmanaged` would delete it. |
| Older tools | v3.1 and older, given a delta with patterns, do not know them: a receiver holding ignored files is refused (`extra in this folder`, nothing changed; verified); one that holds none applies the pack normally. |

**Tried and reverted in rev 16: hiding such folders.** Treating a folder with no managed file but some excluded names as excluded as a whole (so the receiver-only folder would be carried) makes a folder's visibility depend on what files it holds, so it flips between the clone, the latest source and the receiver. A folder that gains a tracked file could no longer be applied; a folder that loses its last tracked file made the apply stop, or delete the receiver's ignored file with `--discard-unmanaged`. Fixing that needs a carry that creates parent folders, a header record of hidden folders and changes in recovery; it was not worth it for a rare case. Do not re-add it without that design.

Confirmed in use (the user's real run, after one refused apply caused by a git-ignored `.env` that the clone lacked): `python /Users/ckuma2/cmd/pack-unpack-v3.2/pack_unpack.py /Users/ckuma2/GitHubDesk/R-D_Macq_SYNC/git.test_fw_support /Users/ckuma2/SourceTree/git.test_fw_support --exclude .env` on the Mac (old side = fresh clone, new side = latest source), applied on Windows with `--base <folder> --normalize-eol --ignore-empty-dirs`. The tool hard-codes none of it.

Not done (candidates, need approval): `--exclude-from FILE`; reading a git ignore file.

Review: `ExcludeTests` (21); 19 deliberate breaks of the feature, each caught by a test (unreachable checks were removed instead). A cold review of the first version found the receiver-only-folder defect, name normalisation, uncapped patterns, an untested drift check and three wrong doc claims; all but the first were fixed as asked, the first as described above.

## Rules for future changes

1. Do not weaken the exact old-folder check for anything not named, and keep the final root-hash check of the new tree. A relaxation must be opt-in, named in the error hints, shown to the receiver, and logged (what was ignored and why).
2. Name no repo, path or pattern in the tool; the user supplies patterns. Do not guess patterns from one example.
3. Apply-time tolerance (accepting base files that already equal the packed new content) is heavier, changes the apply semantics and loses the "base was exactly old" guarantee: only with explicit approval.
4. Mistakes to avoid: assuming a git clone equals the folder it was pushed from; treating "extra in this folder" as a tool bug (it is a base that differs from the old side); making the delta from a folder chosen for convenience instead of from what the receiver holds; hard-coding the example repo; changing the pack format for a change that does not need it; adding a tolerance without a log line that says what was tolerated; reading or printing `.env` contents.
5. Do not make a folder's visibility depend on what files it holds (see the reverted hiding in rev 16).
6. Keep the process of this tool: design note first, approval, tests that fail when the feature breaks (mutation checks), old-versus-new comparison on a copy of real trees, a cold review, and the run log recording the new behaviour.

## Tests

- Round trips A and C (empty files, unicode names, no trailing newline, CRLF, binary, byte equality); chmod-only, empty-dir and rename ops; corrupt, missing, out-of-order or CRLF-saved parts; base32 case-mangled and base64; v1 packs; the 200,000-byte cap under CRLF; preflight with several problems; memory sanity.
- Wrong base (error lists dirs, then files and folders; hints only when useful); swapped arguments; `.git` dir and file carried by move; unmanaged entries in a deleted dir; collision; edit during the run; crash simulation between renames and recovery; cwd or mount-like refusal; part files inside the tree.
- Rev 12: mismatch kinds, truncation, hostile `old_index`, both flags alone and together (in place, `--out`, `--verify-only`, CLI, forced Windows branch, no-index pack, size cap, reverse direction). Rev 13 to 16: see their sections. 129 tests in total.
- Real run on `/projects/everest-helm-apps` to `/workspace/cgmde.everest-helm-apps` into COPIES (the real trees are never modified): replace works, the result equals new byte for byte, part counts reported.

## Glossary

**General terms**
- **Root hash / fingerprint**: one sha256 value over every managed file's path, mode, size and content hash; equal values mean equal folders.
- **Merkle hash (per directory)**: a short hash per folder built from its contents, used to say which folders differ.
- **sha256**: a function that turns bytes into a 64-character value; any change in the bytes changes the value.
- **Manifest**: the list of paths, modes and sizes stored at the start of a pack.
- **Solid stream**: all contents compressed as one stream so similar files help each other.
- **LZMA / dictionary**: the compression method of the packs; the dictionary caps how far back it looks.
- **Line endings (CRLF, LF)**: CRLF is the two-character line ending of Windows text files, LF the one-character ending on Unix and macOS.
- **chmod / permission bits**: the read, write and execute settings of a file on Unix.
- **Git ignore / clone**: a list of names git leaves out of commits; a clone is a fresh copy holding only what was committed.
- **fsync**: asks the operating system to write data to disk now.
- **Write-ahead journal**: a list written to disk before each action, so a crash can be undone or finished.
- **Mount point / bind mount**: a folder that is the root of another disk, share or mapped folder.
- **Euid 0**: running as the root user.

**Project terms**
- **Mode A / full pack; Mode B / delta pack**: a pack of one whole folder; a pack of only the difference between an old and a new folder. `MODE: C` is the delta's internal format id.
- **OLD, NEW, base**: the folder a delta was made from, the folder it was made to, and the folder it is applied to (`--base`).
- **Managed / unmanaged**: managed files and folders are packed and compared; unmanaged entries (`.git`, caches, symlinks, special files, excluded names, pack parts) are never packed, compared or deleted by name.
- **N, A, W, G**: latest source, its full pack, the receiver's working folder, a fresh git clone; see [Usage flow](#usage-flow-and-the-git-gap-rev-15).
- **`old_index`**: the per-file list stored in a delta pack that names differing files in an error.
- **Marker / journal**: `.<base>.pack-state-<packid>.json` and its move list; they let a crashed replace be finished or undone.
- **R1 to R4**: the four observed folder states recovery distinguishes.
- **Preflight**: the check of Python, modules, folders, parts and disk space before any work.
- **Run log**: the file `pack_unpack_<UTC stamp>.log` written by every run.
