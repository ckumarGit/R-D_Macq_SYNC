#!/usr/bin/env python3
"""Generate aligned box-drawing tables from TSV on stdin.

Input: tab-separated rows on stdin. First row is the header.
Output: aligned table to stdout.
"""

from __future__ import annotations

import re
import sys
import unicodedata


H, V = '─', '│'
TL, TR, BL, BR = '┌', '┐', '└', '┘'
TM, BM, ML, MR, MM = '┬', '┴', '├', '┤', '┼'

ANSI_SGR_RE = re.compile(r'\x1b\[[0-9;]*m')
ZERO_WIDTH = {'​', '‌', '‍', '﻿'}


def display_width(s: str) -> int:
    s = ANSI_SGR_RE.sub('', s)
    s = unicodedata.normalize('NFC', s)
    width = 0
    for c in s:
        if c in ZERO_WIDTH:
            continue
        if unicodedata.category(c) in ('Mn', 'Me', 'Mc'):
            continue
        if unicodedata.east_asian_width(c) in ('W', 'F'):
            width += 2
        else:
            width += 1
    return width


def pad(s: str, width: int, align: str = 'left') -> str:
    deficit = width - display_width(s)
    if deficit <= 0:
        return s
    if align == 'center':
        left = deficit // 2
        return ' ' * left + s + ' ' * (deficit - left)
    return s + ' ' * deficit


def _validate(rows: list[tuple[str, ...]]) -> None:
    n_cols = len(rows[0])
    for i, r in enumerate(rows):
        if len(r) != n_cols:
            raise ValueError(f'Row {i} has {len(r)} cols, expected {n_cols}')
        for j, cell in enumerate(r):
            if '\n' in cell or '\r' in cell:
                raise ValueError(
                    f'Row {i} col {j} contains a newline; multi-line cells are not supported.'
                )


def make_table(rows: list[tuple[str, ...]], indent: str = '  ') -> str:
    if not rows:
        return ''
    _validate(rows)

    n_cols = len(rows[0])
    col_widths = [max(display_width(r[i]) for r in rows) + 2 for i in range(n_cols)]

    def border(left: str, mid: str, right: str) -> str:
        return indent + left + mid.join(H * w for w in col_widths) + right

    def row_line(values: tuple[str, ...], header: bool = False) -> str:
        cells = []
        for v, w in zip(values, col_widths):
            if header:
                cells.append(pad(v, w, 'center'))
            else:
                cells.append(' ' + pad(v, w - 2, 'left') + ' ')
        return indent + V + V.join(cells) + V

    out = [border(TL, TM, TR), row_line(rows[0], header=True)]
    if len(rows) > 1:
        out.append(border(ML, MM, MR))
        for i, r in enumerate(rows[1:]):
            out.append(row_line(r))
            if i < len(rows) - 2:
                out.append(border(ML, MM, MR))
    out.append(border(BL, BM, BR))

    widths = {display_width(line) for line in out}
    if len(widths) != 1:
        raise AssertionError(f'Misaligned output, widths: {widths}')
    return '\n'.join(out)


def main() -> int:
    rows = [tuple(line.rstrip('\n').split('\t')) for line in sys.stdin if line.strip()]
    if not rows:
        print('Error: no input rows', file=sys.stderr)
        return 1
    try:
        print(make_table(rows))
    except ValueError as e:
        print(f'Error: {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())