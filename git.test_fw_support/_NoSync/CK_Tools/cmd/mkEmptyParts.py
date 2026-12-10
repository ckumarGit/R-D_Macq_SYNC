#!/usr/bin/env python3
"""mkEmptyParts.py - create EMPTY placeholder files named like pack_unpack.py pack parts.

Usage:  python3 mkEmptyParts.py <dest-dir> <name> <pack|dpack> <count>
  mkEmptyParts.py /tmp/in git-cmd pack 3   -> git-cmd.pack-1 git-cmd.pack-2 git-cmd.pack-3
  mkEmptyParts.py /tmp/in git-cmd dpack 1  -> git-cmd.dpack      (one part has no number)

Paste the real part text into the files; empty files themselves cannot be unpacked.
Nothing is overwritten: if any target exists, nothing is created. Works on Mac and Windows.
"""
import re
import sys
from pathlib import Path

BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))}


def main(argv):
    if len(argv) != 4:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        sys.exit(2)
    dest, name, ext, count = argv
    ext = ext.lower().lstrip(".")
    if ext not in ("pack", "dpack"):
        sys.exit("Extension must be pack or dpack.")
    if not count.isdigit() or not 1 <= int(count) <= 99999:
        sys.exit("Count must be a whole number from 1 to 99999.")
    if (not name or BAD.search(name) or name.endswith((".", " ")) or name.split(".")[0].rstrip(" ").upper() in RESERVED):
        sys.exit(f"Name not allowed on all systems: {name!r}")
    total = int(count)
    names = [f"{name}.{ext}"] if total == 1 else [f"{name}.{ext}-{n}" for n in range(1, total + 1)]
    folder = Path(dest)
    made = []
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for item in names:
            (folder / item).open("x").close()
            made.append(folder / item)
    except OSError as err:
        for path in made:
            path.unlink()
        sys.exit(f"Nothing created: {err.filename or ''} {err.strerror}".strip())
    print("\n".join(names))


if __name__ == "__main__":
    main(sys.argv[1:])
