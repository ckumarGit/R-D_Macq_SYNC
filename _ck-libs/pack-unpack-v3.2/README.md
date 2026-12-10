# pack-unpack v3.2

**What this is.** One Python file (standard library only, Python 3.8+) that packs a folder, or only the difference between an old and a new folder, into copy-paste-safe text parts (each under 200,000 bytes) and restores it exactly on another computer. Nothing is changed unless every check passes, and every run writes a log. Design record: [DESIGN.md](DESIGN.md). Unfamiliar word: [Glossary](#glossary).

## Index

| I want to | Go to |
|---|---|
| See how it works in one picture | [At a glance](#at-a-glance) |
| Copy a command | [Commands and options](#commands-and-options) |
| Send a whole folder | [Mode A: full pack](#mode-a-full-pack) |
| Send only what changed | [Mode B: delta pack](#mode-b-delta-pack) |
| Apply a delta pack, or know what it does to my folder | [Applying a delta pack](#applying-a-delta-pack) |
| Fix "does not match the old folder" | [When the old folder differs](#when-the-old-folder-differs) |
| Use it with git in the middle (`.env`, `*.log`, CRLF) | [Git in the middle](#git-in-the-middle-and-where-it-goes-wrong) |
| Leave names such as `.env` out of a pack | [Exclude: leave names out](#exclude-leave-names-out) |
| Recover after a crash | [Crash recovery](#crash-recovery) |
| Read the log of a run | [Run log](#run-log) |
| Know what is restored exactly | [What exact means](#what-exact-means) |
| Fix a missing Python module | [Preflight](#preflight) |
| Check tests, limits, history | [Tests](#tests), [Known limits](#known-limits), [Version history](#version-history) |

## At a glance

- **Mode A** packs a whole folder. **Mode B** packs only the difference between an old and a new folder; it is applied to an old folder that must match exactly what the pack was made from.
- The parts are plain text, so they survive copy and paste, chat and mail.
- Inside a delta pack file the format is written `MODE: C`. That is only its internal format id; there is no third mode.

<details open>
<summary>Flow diagram: from folder to folder</summary>

```mermaid
flowchart TD
    S(["Have a folder to send"]) --> Q{"Old folder at\nthe other side?"}
    Q -->|no| A["Pack full folder\n(Mode A)"]
    Q -->|yes| B["Pack difference\n(Mode B)"]
    A --> T["Copy the text parts\nto the other computer"]
    B --> T
    T --> U["Unpack or apply\nafter all checks pass"]
    U --> E(["Folder equals source"])
    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class S,E start
    class Q decision
    class A,B,T,U action
```

</details>

## Commands and options

Paths are examples. Use `python` instead of `python3` on Windows.

| What | Command | Result |
|---|---|---|
| Mode A pack | `python3 pack_unpack.py /cmd/git-cmd` | `./git-cmd.pack`, or `.pack-1`, `.pack-2` ... when it does not fit one part |
| Mode A unpack | `python3 pack_unpack.py git-cmd.pack-1` | `./git-cmd/` (all parts in the same folder as the part you name) |
| Mode B pack | `python3 pack_unpack.py /projects/app-old /workspace/app-new` | `./app-new.dpack`, or `.dpack-1` ... Old first, new second. |
| Mode B pack, old side = a full pack | `python3 pack_unpack.py app-old.pack-1 /workspace/app-new` | Same result; see [Mode B](#mode-b-delta-pack) |
| Mode B apply | `python3 pack_unpack.py app-new.dpack-1 --base /projects/app-old` | The old folder becomes exactly the new one, or nothing changes |

Options when applying (after `--base`):

| Option | Effect | Example |
|---|---|---|
| `--verify-only` | Only checks that the old folder matches; changes nothing | `... --base /projects/app-old --verify-only` |
| `--out DIR` | Builds the new folder as `DIR/<new name>`; the old folder stays untouched | `... --base /projects/app-old --out /tmp` |
| `--normalize-eol` | Accepts files that differ only by line endings, either direction | `... --base C:\work\app-old --normalize-eol` |
| `--ignore-empty-dirs` | Accepts folders with no file in them that differ (git keeps no empty folders) | `... --base C:\work\app-old --ignore-empty-dirs` |
| both flags | The usual pair for a Windows git checkout | `python pack_unpack.py _ck-libs.dpack --base C:\...\_ck-libs --normalize-eol --ignore-empty-dirs --verify-only` |
| `--yes` | Does not ask before replacing | `... --base /projects/app-old --yes` |
| `--keep-backup` | Keeps the previous folder next to the new one | `... --base /projects/app-old --keep-backup` |
| `--discard-unmanaged` | Allows dropping VCS or symlink entries inside folders the new version deletes | |

Options when packing:

| Option | Effect | Example |
|---|---|---|
| `--exclude PATTERN` (repeatable) | Leaves matching names out; see [Exclude](#exclude-leave-names-out) | `python3 pack_unpack.py app-old.pack-1 /workspace/app-new --exclude "*.log" --exclude .env` |
| `--encoding base64` | About 20 percent fewer parts; case-sensitive (default base32 tolerates case changes) | `python3 pack_unpack.py /cmd/git-cmd --encoding base64` |
| `--output-dir DIR`, `--dict-mb N`, `--max-unpacked-mb N` | Where parts go; LZMA dictionary cap; unpacked-size safety limit | |

**Worked example (used for real, it worked).** Old side = a fresh git clone, new side = the latest source, and the receiving computer keeps a git-ignored `.env` that the clone lacks:

```
python /Users/ckuma2/cmd/pack-unpack-v3.2/pack_unpack.py /Users/ckuma2/GitHubDesk/R-D_Macq_SYNC/git.test_fw_support /Users/ckuma2/SourceTree/git.test_fw_support --exclude .env
```

Old side first, new side second; the paths are this user's example only. Then on the receiving computer:

```
python pack_unpack.py <name>.dpack-1 --base <the folder there> --normalize-eol --ignore-empty-dirs
```

Before this, the apply was refused with `extra in this folder: '_NoSync/CK_Tools/local-superset/.env'`. `--exclude .env` matches only files named exactly `.env`, so `.env bk1` or `.env.template` stay in the pack.

## Mode A: full pack

`pack_unpack.py <folder>` writes `<folder>.pack` (one part) or `<folder>.pack-1 ... -N` into the current directory (or `--output-dir`). Keep all parts in one folder and pass any one to unpack. `--dict-mb N` caps the LZMA dictionary (default 256, maximum 512); packing peaked at about 10 times the dictionary in RAM (2.7 GB at 256 MiB), unpacking at 357 MB.

Measured on `/workspace/cgmde.everest-helm-apps` (27,553 managed files, 350.7 MB, aarch64, Python 3.12). The data compresses to about 12 MB, so one part cannot hold it:

| Setting | Parts | Pack time | Pack peak memory | Unpack time | Unpack peak memory |
|---|---|---|---|---|---|
| base32, 256 MiB dictionary (default) | 99 | 73 s | 2.7 GB | 3 s | 357 MB |
| base64, 256 MiB dictionary | 83 | 68 s | 2.7 GB | not run | not run |

## Mode B: delta pack

`pack_unpack.py <old> <new>` writes `<new>.dpack` or `<new>.dpack-1 ... -N`. Per path it records one of: keep (nothing stored), delete, add, modify (a line delta against the old file, or the whole file if smaller), copy/rename of an existing old file (by content hash), chmod-only, empty folder add/remove.

Measured for `/projects/everest-helm-apps` to `/workspace/cgmde.everest-helm-apps`: 13 parts, 16 s, 337 MB peak; 23,391 files unchanged, 1,563 added, 2,136 modified (2,135 as line deltas), 463 copied from existing old content, 201 deleted, 182 folders added, 50 removed.

**Old side = a full pack (v3.1).** `pack_unpack.py <full pack part> <new folder>` unpacks that full pack into a temporary folder, packs the difference to the new folder, and removes the temporary folder. Use it when the other computer got its folder by unpacking a full pack: the delta then fits exactly what that unpack gives, wherever it was done.
- The first argument must be a part of a full pack (other parts next to it); a delta pack is refused.
- Needs free disk space for one unpacked copy in the temporary folder (`TMPDIR` on macOS/Linux, `TEMP` on Windows). Output problems are reported before anything is unpacked.
- If the temporary folder cannot be removed (for example a locked file), a note says so; delete `pack_unpack_baseline-*` by hand.
- After a delta is applied, the other computer's folder equals the new folder, so the next delta needs that state as its old side.

## Applying a delta pack

`pack_unpack.py <name>.dpack-1 --base <old>` turns `<old>` into exactly the new tree.

<details open>
<summary>Flow diagram: what apply does</summary>

```mermaid
flowchart TD
    S(["Run apply with --base"]) --> R["Recover any\ninterrupted run"]
    R --> H["Hash old folder,\ncompare fingerprint"]
    H --> Q{"Old folder\nmatches?"}
    Q -->|no| X(["Stop: list differences,\nchange nothing"])
    Q -->|yes| B["Build new tree\nbeside old folder"]
    B --> V["Verify new tree\nfingerprint"]
    V --> C{"Confirm\nreplace?"}
    C -->|no| X
    C -->|yes| M["Swap folders,\nmove unmanaged entries"]
    M --> F["Verify again,\ndelete backup"]
    F --> E(["Old folder is\nnow the new folder"])
    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class S,E,X start
    class Q,C decision
    class R,H,B,V,M,F action
```

</details>

1. Recovery of an interrupted earlier run comes first ([Crash recovery](#crash-recovery)); `--out` skips it.
2. `<old>` is hashed and compared with the fingerprint in the pack. On a difference nothing is touched and the error lists the differing folders, then up to 20 differing files (each named missing, extra, content changed, permissions changed (not on Windows) or line endings only), then folders on one side only. Hints: `--normalize-eol` when a line-endings-only file is listed and the flag is off; `--ignore-empty-dirs` when the flag is off, no file is missing or extra and a folder is listed (it can still appear when a content difference makes the flag insufficient); and, for missing, extra or different files, that the old side must be what the receiver holds (see [Git in the middle](#git-in-the-middle-and-where-it-goes-wrong)).
3. The new tree is built in `.<old>.pack-new-<id>` next to `<old>` (same filesystem) and verified against the new fingerprint.
4. You see a summary and confirm (`--yes` skips the question).
5. Commit: `<old>` is renamed to a backup, unmanaged entries (`.git`, caches, symlinks) are moved (never copied) into the new tree, the new tree is renamed to `<old>`, verified again, and the backup deleted (`--keep-backup` keeps it as `.<old>.BACKUP-<utc>-<n>`).

`--verify-only` stops right after step 2: no temporary folder, no marker, no prompt (the step 1 recovery still runs first and can change leftover folders of an interrupted run; `--out` skips recovery). Cache folders such as `__pycache__` inside deleted folders are dropped automatically and counted in the summary; other unmanaged entries there need `--discard-unmanaged`.

Safety rules before anything changes: `<old>` must match the fingerprint; an unmanaged entry that collides with a managed path of the new tree aborts; the current directory must not be inside `<old>`; `<old>` must not be a mount point or symlink; free disk space for the new tree is checked. Right after `<old>` is renamed aside, every file's size and mtime is re-checked; an edit made in between rolls everything back.

## When the old folder differs

By default the check is byte-exact. Two opt-in flags relax it; both still check the whole old fingerprint with sha256, on the hashes of the files as the pack's old folder had them. Anything else that differs is refused and `<old>` is untouched.

- `--normalize-eol`: a file matches when it differs from the pack's old folder only by line endings, either direction. The rebuilt tree gets exactly the packed endings, so unchanged files are rewritten to them; a file with the same endings on both sides is not touched. Needs a pack with the per-file list (`old_index`, below); an older pack changes nothing and gives the normal error.
  - Limits: accepted only if folding CRLF to LF here (then, for a CRLF pack, back to CRLF) gives exactly the packed bytes. Any other change, including a lone CR added, removed or turned into LF, is a content difference. A packed copy with mixed endings is refused; a mixed file here is accepted when the packed copy has one ending. Files over 8 MiB are not converted (the error says so).
- `--ignore-empty-dirs`: folders that hold no managed file may differ. Folders in `<old>` that the pack lacks are dropped; empty folders the pack has are created. A folder holding a managed file is never ignored.

The confirmation message (or the console at once with `--verify-only` or `--out`) says how many files were converted and which folders were dropped or created.

**The file list (`old_index`).** Each delta pack stores, for every file of the old folder, its path, permission bits, size and the first 8 hex characters of its sha256. It only names differing files in the error and finds line-ending-only differences; the final check always uses the full hashes. Cost: about 29 bytes per file, measured on a 72-file tree (+2,093 and +2,106 bytes in two runs on copies of `/workspace/git.test_fw_support/.github`); not measured on larger trees, where tens of thousands of files may need extra parts. File names and hash prefixes of unchanged files are visible in the pack text. A pack made before this key existed still applies, but its error cannot name files and `--normalize-eol` cannot work.

## Git in the middle, and where it goes wrong

How the tool is really used, learned from run logs. The example repo is `git.test_fw_support`; nothing in the tool depends on a name.

| Name | What it is |
|---|---|
| **N** | The latest source on the sending computer (Mac). Never pushed from there. |
| **A** | A full pack (Mode A) of N, made the first time. |
| **W** | The receiving computer's (Windows) folder: A unpacked there, later updated by deltas. The `--base` of every apply and the folder that is committed and pushed. It stays complete on disk, including files git ignores. |
| **G** | A fresh clone of the repo on the sending computer, in a random place each time. It holds only what git stored, so it is **not** W. |

<details open>
<summary>Flow diagram: the usual flow and where it fails</summary>

```mermaid
flowchart TD
    N(["Edit latest source N\non the sender"]) --> A["Pack N in full\n(Mode A)"]
    A --> W["Unpack on receiver\ngives folder W"]
    W --> P["Push W to git\nignored files stay in W"]
    P --> G["Clone repo on sender\ngives folder G"]
    G --> D["Pack G to N as delta\n(--exclude ignored names)"]
    D --> X["Apply on receiver\nwith --base W"]
    X --> R(["W equals N"])
    G -.->|if they differ| F["Refused: extra files,\nCRLF, empty folders"]
    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef result fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class N start
    class R,F result
    class A,W,P,G,D,X action
```

</details>

**The trap.** The delta records the fingerprint of its old side (G) but is applied to W, and the check is exact. G and W differ in exactly what git changes:

| Difference | Shows as | Typical cause | Handled by |
|---|---|---|---|
| Files in W that G lacks | `extra in this folder: '<file>'` | Git-ignored files (`*.log`, `.env`) stay in W, never reach G | `--exclude PATTERN` when packing |
| Same file, other line endings | `line endings differ only (CRLF here, LF in the pack's old folder)` | Git on Windows turns CRLF into LF on commit | `--normalize-eol` |
| Other permission bits | `permissions differ (...)`; many `chmod` entries in the pack log | Git on Windows keeps no Unix executable bits, so every file in G is 644 | Ignored on Windows (mode-free fingerprints); shows up only on a Unix `--base` |
| Empty folders | `Folder not in the pack's old folder` | Git stores no empty folders | `--ignore-empty-dirs` |

Real case (numbers from the run logs): G had 365 files, all mode 644; N had 385, 64 of them not 644; W had 384, of which 19 G lacked (18 `*.log`, one `.env`) and 6 had CRLF where G had LF. The pack log showed 62 `chmod` and 18 `add '....log'` entries: files added that W already has, and many chmods, is how to recognise the situation from a log.

What to do:
- Make the delta with `--exclude` for the names git ignores, old side = the clone or the full pack.
- If the full pack A (or the pack W was last unpacked from) is still available, use it as the old side; it always fits W.
- Otherwise use a folder byte-identical to W (not a git clone).
- Never assume a clone equals the folder it was pushed from.

## Exclude: leave names out

`--exclude PATTERN` (repeatable; when packing, Mode A or Mode B) leaves out every file or folder whose name matches. A matching name is treated like `.git` or a cache: never packed, never compared, never changed or deleted on the receiving computer. A delta pack stores its patterns, so the receiver needs no option: the apply prints `Names excluded by this pack (...)` and compares the old folder without those names. `--exclude` together with an unpack or an apply is refused.

| Rule | Detail |
|---|---|
| Who decides | **You give the patterns.** The tool reads no git ignore file. A pattern that also matches a real source file hides it, so list only what you mean. The run log names every excluded entry; the pack summary lists the first ten on the console. |
| Matching | Case-insensitive on every system; Unicode-normalised (NFC), so composed and decomposed spellings match; `*`, `?`, `[abc]` as in Python's `fnmatch` |
| By name or path | No `/` in the pattern: tested against each file or folder name. With `/`: tested against the path inside the folder (`build/*.tmp`); `*` also matches `/`, so `a/*.py` matches `a/b/y.py`. |
| Folders | A matching folder is skipped with everything below it |
| Limits | No leading or trailing `/`, no backslash; at most 256 patterns of 256 characters |
| Folders holding only excluded names | Ordinary folders with no managed file. A clone lacks them, so the receiver still adds `--ignore-empty-dirs`. Ignored files in a folder the new version keeps stay untouched, also when tracked files are added or removed there. |
| One case stops the apply | The receiver has a folder that neither the clone nor the latest source has, holding only ignored files (for example `recv_only/run.log`). The apply names it (`... is inside a folder the new version deletes`) and changes nothing. Move or delete that folder by hand, or create it in the latest source; `--discard-unmanaged` would delete the ignored files in it. |
| Without `--exclude` | Same header as v3.1 apart from the creation time (no `exclude` key), same exit codes, same console text except the new usage and `--help` lines and one sentence in the mismatch hint |
| Older tools | The format is unchanged (format 2, `MODE: C`); v2, v3, v3.1 and v3.2 read each other's packs. A v3.1 or older receiver does not know the patterns: if it holds ignored files it refuses with `extra in this folder` (nothing changed), otherwise the pack applies. Use v3.2 on the receiver. |

Tested with a real-data simulation (copies of this repo: clone as old side, latest source as new side, receiver with the 18 logs, a dummy `.env`, CRLF files, all modes 644): without `--exclude` the apply is refused with the 18 logs named; with `--exclude "*.log" --exclude .env` it applies, the receiver's logs and `.env` are byte-identical afterwards, and everything else equals the latest source (content, modes, folders).

## Crash recovery

Before the first change a marker `.<old>.pack-state-<id>.json` is written next to `<old>`, with a write-ahead journal of every moved entry (each line written and fsynced before the move). If the process dies, the next run with the same `--base` repairs the state from the marker and the observed folders, without the pack parts:

| base | backup | temp | Action |
|---|---|---|---|
| present | absent | any | clean up leftovers (stops if the temp still holds moved entries) |
| absent | present | present | move journaled entries back, rename backup to base |
| present | present | absent | verify base against the marker; pass: finish the replace; fail: roll back |
| anything else | | | stop and print the paths; nothing is renamed over an existing folder or deleted |

A tree that fails verification during recovery is never deleted: it is kept as `.<old>.FAILED-<utc>-<n>`. Folders named `*.FAILED-*` and `*.BACKUP-*` are kept forever and never block a later run. A temporary `.<old>.pack-new-*` folder with no marker (a crash before the commit) is reported and removed only after confirmation.

## Run log

Every run (pack or unpack, Mode A or Mode B, `--verify-only`, success, reported error, preflight failure, usage error, Ctrl-C, unexpected crash) writes `pack_unpack_<UTC time>.log`, for example `pack_unpack_20261210T143022Z.log`, in the directory where you started the tool. At the end `Log: <path>` is printed on stderr. Each line starts with a UTC time and a tag: `detail` (what the tool did), `out` and `err` (copies of the console), `result` (`PASS` or `FAIL (exit code N)`).

| Run | Recorded |
|---|---|
| All | command line, options, current folder, Python and OS, run type, preflight outcome, result, duration |
| Every folder scan | each managed file (size, mode, sha256) and folder; each entry not processed with its reason (`cache`, `vcs`, `symlink`, `special`, `pack-part`, `excluded`, name warnings) |
| Pack, Mode A | duplicates stored once, unique byte count, dictionary, each part written with its size |
| Pack, Mode B | the operation for every path with the reason (`keep`, `add`, `modify` as line delta or whole and why, `copy`, `chmod`, `delete`, folders added or removed); old and new fingerprints |
| Unpack, Mode A | parts found, accepted or ignored (and why), every file and folder written, integrity checks |
| Unpack, Mode B | header facts, every file of the old folder as found, expected and found fingerprints (`MATCH` or `DIFFERENT`), on a mismatch the **full** list of differing folders and files (the console shows at most 20), effect of the relaxing flags, every operation applied, unmanaged entries carried, dropped or blocking, disk space, the confirmation, replace steps a to f, any recovery |

Rules:
- A side channel only: it changes no packed content, stdout text, exit code or option. Console additions are on stderr (the `Log:` line, a note when the log went to the temporary folder or could not be written) plus one sentence in the usage text.
- If the current directory is inside a folder the run scans or replaces, the log goes to the temporary folder (a note says so), so it can never end up in a pack or make a check fail.
- A log that cannot be written never stops the run. An existing log is never overwritten (`-2`, `-3` are added to the name). The tool never deletes logs; a later Mode A pack of a folder containing old logs packs them like any file.
- Contents: local paths, file names, sizes, modes and hashes; never file contents or environment variables. A hash of a short secret file can in principle be guessed offline, so treat a shared log accordingly (an excluded name is logged without a hash). Plain ASCII (other characters as `\u` escapes). One line per managed file per scan (about 25,000 files give a few MB). No extra file reads or hashing.

## What exact means

Restored exactly: every managed file's bytes, its permission bits (`mode & 0o777`, except where either side is Windows: see [Known limits](#known-limits)), the set of paths, and empty folders. Not restored: modification times, ownership (unless running as root: then the new tree takes the owner of the old folder), setuid/setgid/sticky bits, extended attributes, folder permissions other than the root folder's, symlinks.

Unmanaged entries are never packed and never reproduced: `.git` and other VCS folders or files, caches (`__pycache__`, `.pyc`, `.DS_Store`, ...), symlinks, special files, excluded names, and the pack part files themselves (recognised by their name plus the `PACK-UNPACK FORMAT` line, so a file merely named `x.pack` is packed normally). After a Mode B replace they stay where they were. An unmanaged file that exists in the new folder but not the old one (for example a `.DS_Store`) is not created.

## Preflight

Every run first collects all problems and prints one report (exit code 3), for example:

```
PREFLIGHT: 2 problem(s) found; nothing was changed.
  1. Python module 'lzma' is missing
     This Python was built without liblzma; v2 packs need it.
     Fix: sudo apt-get install -y liblzma-dev  (then rebuild Python if it is pyenv/source built), or ...
  2. Folder not found: /projects/nope
```

Checked: Python version, `lzma` and `zlib`, input folders and pack files, that all parts of a pack are present and undamaged, output folder writable, disk space, rename prerequisites for a replace, and (as a warning) available memory. Install hints cover Debian/Ubuntu, RHEL/Fedora, macOS and conda; they are looked up from package names and were not run on those systems.

## Tests

```
python3 -m unittest /cmd/pack-unpack-v3.2/test_pack_unpack.py -v
```

129 tests (128 run, 1 skipped when the v1 tool is not installed), about one second. Coverage by area:

| Area | What is tested |
|---|---|
| Both modes | round trips (unicode names, empty files, binary, modes, CRLF and no-final-newline files, duplicates, empty folders, file/folder type changes), the 200,000-byte cap under CRLF, corrupt, missing, foreign, case-mangled, CRLF, UTF-16 or BOM parts, base64, unsafe paths, v1 packs |
| Delta and replace | awkward inputs, the whole replace sequence with a simulated crash at every commit point then recovery, unknown-state refusal, torn journal lines, wrong base, swapped arguments, edit during the run, failing rename, stale temp folders, preflight with several problems, the CLI |
| Mismatch report and relaxing flags | missing, extra, content, permissions, line endings both ways, truncation, hostile `old_index`; `--normalize-eol` and `--ignore-empty-dirs` alone and together (in place, `--out`, `--verify-only`, CLI, forced Windows branch, pack without a file list, size cap); each hint appears only when it helps |
| Run log (20) | a log for every mode, pass and fail; the full list of differing files; usage and argument errors; unexpected error; fallback to the temporary folder; unwritable log folder; two runs in one second; ASCII only; no log from library calls; exact console text; symlink loop or unknown-user path; closed stderr; current folder inside the source; how far a hashing failure got |
| Full pack as old side (12) | fits where a delta from a differing copy does not, no flags needed, header and fingerprint, CLI, no temporary folder left, a delta pack or missing part refused, the mismatch hint |
| `--exclude` (21) | name and path matching, case, Unicode, folder skipping, bad and capped patterns, stored patterns, apply with the receiver's ignored files untouched, a folder that gains or loses tracked files, verify-only and `--out`, a blocked delete, crash recovery, the command line and the log, a malformed header |

## Known limits

- Automated tests run on Linux with Python 3.12 only. Python 3.8 compatibility is checked by static analysis (`ruff --target-version py38`), not by running it. macOS was not run by the tests.
- `--normalize-eol` and `--ignore-empty-dirs` were tested on Linux with simulated Windows trees. Real Windows use is evidenced only by user input, not by recorded tests: run logs of failed applies (Windows 11, Python 3.15.2, the failing one used `--out .`, `--normalize-eol` and `--ignore-empty-dirs`) and the report that the `--exclude .env` delta then worked (the command and log of that run were not shown). An earlier tester report of a working Windows apply did not say whether it was in place or `--verify-only`.
- The per-file tag is 8 hex characters (32 bits); a wrong file that passes it is still caught by the full fingerprint.
- **Windows.** Mode A and unpack work as in v1. The in-place replace (`--base`) is allowed; its tests run on Linux with the Windows code paths forced on (`WindowsBranchTests`), and no real Windows in-place run is evidenced. Windows has no Unix permission bits, so old and new folders are verified with mode-free fingerprints (`old_root_nm`, `new_root_nm`, `old_dirs_nm`) and permissions are not applied. Delta packs made before these fingerprints existed are refused on Windows with "Re-make the pack". Renaming the folder fails if another program holds a file in it open (editor, antivirus, Explorer window); the tool then stops with nothing changed.
- **Names.** Delta packs warn about names Windows cannot hold or that differ only in case, in the new folder and (labelled `old folder:`) in the old folder; applying such a pack on Windows/macOS is refused before anything changes. Old files with decomposed Unicode (NFD) names are read from their real path; unmanaged entries with NFD names are matched by their normalised name.
- **Not handled.** Folders on exFAT/FAT/NTFS mounts seen from macOS/Linux report fake permission bits, so a pack with real modes will not match there; Windows long-path (`\\?\`) names beyond 260 characters; a brief antivirus lock is retried 5 times (0.5 s apart) on the two directory renames only.
- **Cross-platform.** Packs record whether their permission bits are real (`modes`). A pack made on Windows unpacks on macOS/Linux with mode-free verification; new files get 0644; modified, renamed/copied and mode-changed files keep the mode of the old file they came from. A pack made on macOS/Linux unpacks on Windows with permissions skipped. Tested by forcing the Windows branches on Linux (`CrossPlatformTests`).
- Not covered by tests: signal handling during the commit, the root ownership copy, mount points, rename across devices, multi-GB inputs. The memory figures are measurements on one repository.
- Mode B stores added files whole; it does not search for a similar old file as a delta base (the solid LZMA stream still exploits similarity). There is no `--optimize` mode and base85 is not offered. Everything a pack encodes is held in memory as text before the parts are written (about 20 MB for the sample repo); applied delta packs hold the changed content in memory.
- A Mode B pack records why a changed file was stored whole only as far as it can be known without re-reading it (size over the limit, or "binary, too many lines, or not smaller"). In the log, `mode=` of a written file is the mode recorded in the pack; it is not applied on Windows or when the pack has no real modes.
- Full pack as old side: nothing checks that the pack you name is the very pack unpacked on the other computer (a re-made pack with the same folder name is accepted); a wrong choice shows up when the delta is applied, as the usual mismatch.
- Run log: the folder rule compares resolved paths, so unusual mounts or links could in theory hide that the current folder is inside a scanned folder. An interrupted run keeps every line written so far (each is flushed) but lacks the last `result` line.

## Version history

| Version | What changed |
|---|---|
| v3.2 | `--exclude PATTERN` ([Exclude](#exclude-leave-names-out)). Format unchanged. |
| v3.1 | Delta against a full pack; a mismatch hint saying the old side must be what the receiver holds. Format unchanged. It fixed a case that failed in practice: an old folder that is not byte-identical to the receiver's (a clone lacking ignored files, other line endings or modes) is refused because the check is exact; the logs showed 19 extra files on Windows, 6 CRLF files and 62 mode changes. |
| v3 (and v2) | v2 plus the run log and the names Mode A and Mode B. Format unchanged (format 2, `PACK-UNPACK FORMAT 2`, delta format id `MODE: C`), so v2 and v3 read each other's packs. |

v3 against the original v1 (`/cmd/pack-unpack`), which still reads: format 1 packs unpack with v3.

| | v1 | v3 (and v2) |
|---|---|---|
| Compression | zlib level 9 (32 KB window) | LZMA2 solid stream, up to 512 MiB dictionary, files grouped by type, identical files stored once |
| Parts | about 320 for the sample repo (estimated from gzip -9, not run) | 99 for the same repo (measured) |
| Whole file in memory | yes (about 4 copies) | no: streamed while packing and unpacking |
| Size limit on unpack | fixed 2 GiB | `--max-unpacked-mb` (default 64 GiB) |
| Delta between two folders | no | Mode B: only what changed, applied to the old folder |
| Replace an existing folder | no | Mode B builds the new tree beside the old, verifies, swaps in, with crash recovery |
| Missing dependencies | traceback | one preflight report with install commands |
| Part framing | line width 76, 2 KB header budget | line width 160, measured header budget (the cap holds even if every line ending becomes CRLF) |
| Encodings | base32 | base32 (default, tolerant of case, wrapping, CRLF, UTF-16) or `--encoding base64` |
| `.git` file (worktrees, submodules) | packed | unmanaged, like a `.git` folder |
| Run log | none | every run writes `pack_unpack_<UTC time>.log` |

## Glossary

**General terms**
- **Fingerprint**: one sha256 value computed over every managed file's path, mode, size and content hash; two folders with the same fingerprint are the same.
- **sha256**: a function that turns bytes into a 64-character value; any change in the bytes changes the value.
- **Line endings (CRLF, LF)**: how a text line ends. CRLF is the two-character ending of Windows text files, LF the one-character ending on Unix and macOS.
- **Permission bits / chmod**: the read, write and execute settings of a file on Unix; `chmod` changes them.
- **Git ignore**: a list of names that git leaves out of commits. Ignored files stay on disk but are not pushed or cloned.
- **Clone**: a fresh copy of a git repository containing only what was committed.
- **LZMA**: the compression method used for packs; the dictionary size caps how far back it looks.
- **base32 / base64**: ways to write bytes as plain text; base32 survives case changes, base64 gives fewer parts.
- **Mount point**: a folder that is the root of another disk or share.
- **Write-ahead journal**: a list written to disk before each action, so a crash can be undone or finished.

**Project terms**
- **Mode A / full pack**: a pack of one whole folder (`.pack`, `.pack-1` ...).
- **Mode B / delta pack**: a pack of only the difference between an old and a new folder (`.dpack`, `.dpack-1` ...); `MODE: C` is its internal format id.
- **Part**: one text file of a pack, under 200,000 bytes.
- **Old folder / `--base`**: the folder a delta pack is applied to; it must match what the pack was made from.
- **Managed / unmanaged**: managed files and folders are packed and compared; unmanaged entries (`.git`, caches, symlinks, special files, excluded names, pack parts) are never packed, compared or deleted by name.
- **N, A, W, G**: latest source, its full pack, the receiver's working folder, and a fresh git clone; see [Git in the middle](#git-in-the-middle-and-where-it-goes-wrong).
- **`old_index`**: the per-file list stored in a delta pack that names differing files in an error.
- **Marker**: the file `.<old>.pack-state-<id>.json` that lets a crashed replace be finished or undone.
- **Preflight**: the check of Python, modules, folders, parts and disk space that runs before any work.
- **Run log**: the file `pack_unpack_<UTC time>.log` written by every run.
