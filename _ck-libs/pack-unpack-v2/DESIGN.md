> Design record (rev 12) agreed after independent review. Rev 12 adds the per-file `old_index`, the file-level mismatch report, `--normalize-eol` and `--ignore-empty-dirs` (section "Mode C unpack: file list and relaxed verification"). The top comment of pack_unpack.py names the delta mode "Mode B"; this record, README.md and the pack header (`MODE: C`) call it Mode C. The implementation follows it except where README.md "Known limits" says otherwise.

# pack-unpack v2 design (agreed plan, implemented)

Existing tool: /cmd/pack-unpack/pack_unpack.py (v1): folder -> manifest+contents -> zlib(9) -> base32 text split into
parts < 200,000 bytes (sized as if CRLF). Python 3.8+ stdlib only. Standards: /test_tools/CLAUDE.md (imports at top,
no __init__.py, no emojis in logs/comments).

## Requirements (from user)
- Mode A: new full pack of one folder, strict 200 KB cap PER PART, minimum number of parts, text only.
- Mode C: delta pack from OLD and NEW trees. Unpacked against OLD, OLD is REPLACED so it becomes exactly NEW
  (modulo documented exclusions). New tree is not available at unpack time.
- No single-file mode. Chained packs out of scope.
- Dependency preflight: report ALL missing items + install commands at start; never fail midway.
- README in /cmd/pack-unpack-v2/ explaining what is new; tests alongside; v1 packs must still unpack.

## CLI
- `pack_unpack.py <folder>`                    -> Mode A: `<name>.pack` or `<name>.pack-1..N`
- `pack_unpack.py <old> <new>`                 -> Mode C: `<new_basename>.dpack` or `.dpack-1..N`
- `pack_unpack.py X.pack[-N]`                  -> unpack A into current dir (as v1)
- `pack_unpack.py X.dpack[-N] --base <old>`    -> unpack C: replace old (confirm prompt; --yes skips)
  options: --out DIR (build new tree in DIR, leave old alone), --keep-backup, --discard-unmanaged, --verify-only,
  --normalize-eol, --ignore-empty-dirs (rev 12, both off by default),
  --dict-mb N, --encoding base32|base64, --max-unpacked-mb N
- Header records mode, FORMAT 2, old/new folder names (printed in prompt; guards against swapped args).
- New filename regex for .dpack; v1 reader kept for FORMAT 1.
- Only ACTUAL part files are excluded from scans: a file whose name matches the pack-name regex AND whose first
  4 KB, run through the same decoder as the part reader (UTF-16/BOM tolerant, as v1 _decode_text), contain the
  PACK-UNPACK FORMAT line. Excluded files are always listed in the output (as v1 does); other
  files named *.pack* stay managed. Pack/unpack read all parts fully into memory before any filesystem change.
  Pack refuses to write output inside the scanned tree(s).

## Exclusions / "exact" definition
v1 rules + a `.git` FILE (worktree/submodule) are unmanaged. Unmanaged = excluded names, symlinks, non-regular
files. "Exact" = every managed file's bytes + mode&0o777 + empty dirs + path set. Not promised: mtime, ownership,
setuid/gid/sticky, xattrs, symlinks, excluded files that exist in NEW (e.g. .DS_Store) are not reproduced.

## Mode A
Streamed, no whole-repo copies in memory:
1. scan, dedupe by sha256 (dupes stored once, referenced by path)
2. order unique files by content type (sql,yaml,py,md,other) then name
3. manifest + contents into one lzma stream (FILTER_LZMA2, PRESET_EXTREME), fed in chunks
4. base32 text; part body spooled to temp files; headers finalised after total n known
5. part framing: fixed-width header fields (budget measured, ~600 bytes, not 2048); line width 160 with CRLF-safe
   sizing; hard assert every part < 200,000 bytes even if all line endings become CRLF
Dictionary: default 256 MiB (`--dict-mb` override, max 512 MiB). Measured by reviewer: pack at 512 MiB peaked at
~3.5 GB RSS (~7x dict), unpack needs ~dict. Memory preflight is best-effort WARNING only (sysconf/proc/meminfo,
cgroup memory.max if readable; stdlib cannot see all limits). Part count vs dict size measured during build.
--encoding base64 is case-sensitive: the parser must not uppercase the body for it (v1 uppercases); documented as
less tolerant. base85 dropped (symbols corrupt in chat/mail). Default base32 (tolerant of case changes).
Reports part count and ratio. --optimize (try sort orders) only if time permits.

## Mode C pack
Manifest model (canonical, sorted): per file (path, mode, size, sha256); directories listed explicitly when empty.
Classes: keep, delete, add (full), modify (content delta and/or mode change), chmod-only, rename/copy (old hash ref),
mkdir/rmdir for empty dirs.
Stored hashes (keep size small - full sha256 per file would double the pack):
- tree root hash of OLD manifest (full sha256) + file count
- Merkle: one 8-byte hash per OLD directory (for diagnosing which directories differ)
- 16-byte truncated sha256 only for files referenced by delta/rename ops (old side)
- tree root hash of NEW manifest (full sha256) over every file's (path,mode,size,full sha256) - verified after build
- per-file full sha256 for added/modified NEW files (content correctness)
- rev 12 `old_index`: for every OLD file [mode, size, first 8 hex chars of sha256] keyed by path. It exists only to name
  differing files in the mismatch error and to find line-ending-only differences; it is never the proof of equality (the
  full root hash is). Measured cost: +2,093 and +2,106 bytes on two copies of a 72-file tree (about 29 bytes per file). It also exposes
  unchanged file names in the pack. Optional on read: older packs apply, with a directory-level error only.
Delta (pure stdlib): split bytes on b"\n" keeping line ends (never splitlines); last unterminated segment distinct;
difflib.SequenceMatcher(autojunk=False) over line lists; ops = copy(old_line_start,count) | literal bytes, varint
encoded; whole-store if delta not smaller (raw size) or if file > 8 MB / > 200k lines / binary-looking (NUL) guard.
Everything into one solid lzma stream.
Measurement gate: reviewer's prototype (difflib on 2,247 modified files + lzma) gave ~1.35 MB content ~11 parts
BEFORE hashes; real count measured by the actual tool and reported before finishing.

## Mode C unpack: file list and relaxed verification (rev 12)
Default verification stays byte-exact. Two opt-in flags relax it; each still ends in the full old root hash, so the
proof of equality is unchanged and a failure leaves OLD untouched.
- `--normalize-eol`: for each OLD file whose 8-char tag does not match, convert its bytes (CRLF -> LF, or LF -> CRLF
  after first folding CRLF to LF) and keep the conversion whose tag matches; re-hash the converted bytes in full and
  check the old root hash on those records. The build then reads such files in the pack's flavour (kept, copied and
  patched files), so the new tree equals the packed NEW tree byte for byte. A file with identical endings on both
  sides, a packed copy with mixed endings, a changed lone CR or size over 8 MiB is never converted; a mixed file
  in OLD is converted when the packed copy has a single ending. Needs `old_index`; without it nothing is
  converted and the normal error is raised.
- `--ignore-empty-dirs`: replace the scanned folder list by the pack's own old folder list (`old_dirs` keys) before
  the root-hash check. Extra folders in OLD that hold no managed file are dropped (they stay in the backup, which is deleted unless --keep-backup), missing
  empty folders are created. A folder with a managed file changes the file set and fails the root hash.
Notes about conversions and dropped or created folders go into the confirmation message (or are logged at once for
`--verify-only` and `--out`), once.

## Mode C unpack = replace old with new
0. Preflight (below). Read all parts into memory. Resolve --base real path (symlink base: refuse or use resolved path
   explicitly stated). Refuse if base is a mount point, is/contains cwd, or parent not writable. Test that a rename of
   base within its parent works (same-device check only; the real rename in commit step b is the actual probe and
   aborts cleanly if it fails). Suggest --out DIR on failure. No in-place-sync fallback.
1. Verify OLD against the stored tree root hash. Mismatch -> abort, report differing directories (Merkle), then (rev 12)
   up to 20 differing files from `old_index` (missing, extra, content, permissions when modes are real, line endings
   only in either direction), then folders present on one side only, then a hint for `--normalize-eol` /
   `--ignore-empty-dirs` (the first when a line-endings-only file is listed and the flag is off; the second when the flag
   is off, no file is missing/extra and a folder is listed, even if a content difference makes it insufficient); touch nothing. Record a stat snapshot (size, mtime_ns) of all managed files
   and a directory listing.
2. Build NEW in temp dir NEXT TO base, same filesystem: `.<base>.pack-new-<packid>`. Unchanged files are read from
   OLD (verified in step 1).
3. Verify: every added/modified file sha256, then the NEW tree root hash. Failure -> delete temp, old untouched.
4. Re-check OLD stat snapshot (detect edits since step 1). Changed -> abort, delete temp.
5. Pre-commit checks (nothing mutated yet): scan OLD for unmanaged entries. Abort unless handled:
   - unmanaged entry inside a directory NEW deletes: rebuildable cache/OS-junk names (v1 cache lists, __pycache__,
     .pyc, .DS_Store ...) are auto-discarded and counted in the prompt; VCS dirs/files, symlinks, unknown entries
     abort unless --discard-unmanaged.
   - collision (unmanaged old entry at a path where NEW has a managed file/dir): abort.
   Commit phase (POSIX and, since rev 11, Windows - see the Windows paragraph below; SIGINT/SIGTERM ignored for its duration). Write-ahead rule: every journal/marker entry
   is written and fsynced BEFORE the action it describes; the parent dir is fsynced around renames. Recovery is
   idempotent (an entry may be at either its source or destination). Marker `.<base>.pack-state-<packid>.json` lives
   in the parent, outside the tree. Order:
   Marker content (written + fsynced before the first mutation): packid, phase (`begin` | `committed`), keep_backup,
   NEW tree root hash + managed file count (so recovery can verify without the parts), and the
   write-ahead move journal (entry written before its rename; replay is idempotent: if src exists skip, if only
   dst exists move back). Only `committed` is a phase that changes behaviour; everything else is decided from the
   OBSERVED existence of (base, backup, temp), never from the phase alone. Recovery table:
     R1 backup absent. Guards first: (a) base absent -> STOP and report (never silently remove the marker);
        (b) any journal entry whose destination exists in temp and whose source does not exist -> STOP and report
        (temp may hold the only copy of a moved `.git`). Only when base is present, backup absent and the journal is
        empty or fully replayed: remove marker; remove temp (exact name pattern). (After f, with backup already
        deleted, this is a harmless cleanup.)
     R2 base absent, backup present, temp present: replay unreturned journal moves (temp -> backup); if any replay
        step errors, STOP and report (never delete temp); then rename backup -> base, remove temp, remove marker.
        (Also the state after a crash in the middle of a rollback.)
     R3 base present, backup present, temp absent: the swap happened. If phase=committed: roll forward (delete
        backup honoring keep_backup, remove marker). Else verify base against the marker's NEW root hash: pass ->
        write phase=committed and roll forward; fail -> rollback: rename base -> `.<base>.pack-failed-<packid>`
        (NOT deleted: during recovery base may hold content the user touched), replay moves from it back into the
        backup, rename backup -> base, move the failed tree to its terminal `.<base>.FAILED-*` name (see FAILED-TREE RULE) and report that path. Same-run e-failure (the
        tree this run just built, unmodified) may delete it.
     FAILED-TREE RULE (overrides every "remove temp" step above): a `pack-failed-<packid>` directory is never
        deleted by recovery. While the rollback is incomplete (replay not finished or backup not yet renamed to
        base) it is only a source for replay. Once the rollback is complete (base present, backup absent, replay
        done), recovery moves it to a unique terminal name `.<base>.FAILED-<utc-timestamp>-<n>` (never overwrites an
        existing path; n increments), THEN removes the marker, and prints the terminal path. A crash between those
        two steps is R1 (base present, backup absent), with a pack-failed dir present only if it crashed before the rename; it is finished the same way (rename if present, then
        remove marker). `*.FAILED-*` directories are outside every recovery pattern, never block a later run on the
        same base, and are only listed as an informational line by stale detection; the tool never deletes them.
     "temp" in every row above means whichever of `.<base>.pack-new-<packid>` or `.<base>.pack-failed-<packid>`
        exists (both exist -> STOP). So a crash during the hash-failure rollback (base absent, backup present,
        failed dir present, new temp absent) is handled by R2: replay unreturned moves from the failed dir into
        the backup (STOP on error), rename backup -> base, then move the failed tree to its terminal FAILED name and report that path (recovery never deletes a failed tree;
        only a same-run e-failure on the unmodified tree may). R1
        guard (b) also looks in the failed dir. An unparseable marker -> STOP (print its path).
     Marker handling: every write, including the phase=committed update, is atomic and copies the journal. Created atomically (write temp file, fsync, rename, fsync parent); journal appended as one
        line per entry, recovery ignores a trailing partial line (its move was never performed); more than one
        marker for the same base -> STOP.
     R4 base absent, backup present, temp absent; or base+backup+temp all present; or anything else: unexpected.
        Never rename onto an existing base and never delete anything; STOP and print the exact paths and states.
   Recovery runs BEFORE the normal preflight and needs only the marker and filesystem state, not the part files.
   Stale cleanup: a `.<base>.pack-new-*` directory with no marker (SIGKILL before commit) is detected by later runs
   (exact pattern, no marker) and reported; removed only after a prompt or --yes. SIGINT/SIGTERM before commit
   delete the temp tree via a handler.
   a) write marker (phase=begin, empty journal)
   b) rename base -> `.<base>.pack-old-<packid>`. This is the real probe: if it fails (EBUSY on bind mount, EXDEV,
      permissions) nothing has changed -> remove marker and temp, abort, suggest --out DIR.
   c) rescan the BACKUP (the unmanaged set and the managed stat snapshot may have drifted since the pre-commit
      scan, e.g. new __pycache__ or writes through open handles). Drift in managed files, or an unplanned
      unmanaged entry that the rules above would abort on -> roll back (phase begin). Then for each unmanaged entry
      to keep: journal, then os.rename into temp tree at same relative path (same filesystem; `.git` is moved,
      never copied). Auto-discard entries stay in the backup. Apply chown (euid 0) and root-dir mode to the temp
      tree here, before the swap.
   d) rename temp -> base (no marker change: the observed state R3 identifies it)
   e) sanity check of the swapped base: managed file count and NEW tree root hash (full hash; takes seconds).
      Failure -> rollback as in R3 (rename base -> temp name, then R2). Success -> marker phase=committed
      (written + fsynced).
   f) delete backup unless --keep-backup (read-only dirs handled via chmod-on-error; rmtree problems reported as
      warnings, not as swap failure); delete marker last.
   Crash recovery: rerun with --base (parts not needed) acts by marker phase + filesystem state as listed above.
   Windows (rev 11): Mode C replace is allowed. Windows reports synthetic modes, so the pack also stores mode-free
   fingerprints (old_root_nm, new_root_nm, old_dirs_nm; marker carries new_root_nm) and Windows verifies with those;
   modes are not applied there. Headers also carry `modes` (false when packed on Windows): such packs verify mode-free everywhere and apply default modes. Packs without the _nm keys are refused on Windows. Tested only with the nt branches forced
   on Linux, not on real Windows (apart from an unrecorded tester report, see README Known limits). geteuid/signal/chmod/dir-fsync calls are guarded.
6. When euid==0: chown of the new tree to the owner of the old root and root-dir mode copy are done on the TEMP tree
   before the swap (see 5c), with a warning. Warn that processes with cwd inside old go stale.
Confirmation prompt shows old/new folder names, counts (added/modified/deleted/renamed/chmod), unmanaged entries
carried over, disk needed. `.git` is MOVED not copied (instant, no 441 MB copy).

## Preflight (all problems collected, one report, install commands per detected OS)
Entry file must parse on old Pythons (from __future__ import annotations; no removeprefix, no
hashlib.file_digest, no X|None at runtime). Check Python >= 3.8; guarded imports of lzma, zlib, hashlib, base64,
binascii, unicodedata, secrets; free disk (temp tree + backup), write permission, paths exist, all parts present and
consistent, best-effort RAM warning. Install hints: Debian liblzma-dev (+rebuild pyenv/source Python), RHEL xz-devel,
macOS brew install xz, conda install xz. Untested on 3.8/other OS (only 3.12 here) - stated in README.

## Tests
Round trips A and C (empty files, unicode names, no trailing newline, CRLF files, NUL/binary file, byte equality);
chmod-only change; empty-dir add/remove; rename; corrupt/missing/out-of-order part; CRLF-saved part; wrong base
(error lists differing dirs, then files and folders by name; hints only when useful); swapped old/new args; .git dir and .git file carried over by move; unmanaged in deleted
dir (abort / --discard-unmanaged); collision; edit-during-run abort; crash simulation between renames and recovery;
base is cwd/mount-like refusal; part files inside tree; base32 case-mangled part; base64 mode; v1 pack still
unpacks; preflight reports multiple missing items at once (simulated); 200,000-byte cap under CRLF for every part;
memory sanity on synthetic input. Rev 12 tests: file-level mismatch kinds, truncation, hostile `old_index`, both flags alone and together (in place,
--out, --verify-only, CLI, forced Windows branch, no-index pack, size cap, reverse direction). Real run on /projects/everest-helm-apps -> /workspace/cgmde.everest-helm-apps
into COPIES (never modify the real trees): replace works and the result equals new byte-for-byte; part counts reported.

## Order of work
1 Mode A core + tune; 2 Mode C delta prototype (gate) then full; 3 unpack/replace/recovery; 4 tests, README, real run.
