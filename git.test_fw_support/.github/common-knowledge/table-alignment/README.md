# Table Alignment

Knowledge and tooling for generating perfectly aligned box-drawing ASCII tables
(the `┌─┬─┐` style) so they don't drift out of alignment when content has wide
chars, emojis, or unusual lengths.

## Files

- **`make_table.py`** — script that takes TSV on stdin and prints an aligned table.
	This is the source of truth; use it directly instead of hand-padding.
- **`box-table-alignment.md`** — deep-dive: why hand-padded tables break,
	what edge cases the script handles, and a minimal inline fallback for ASCII-only
	situations when the script isn't available.

## Quick Use

```bash
printf 'Header1\tHeader2\nrow1\tvalue1\nrow2\tvalue2\n' | python3 /workspace/git.test_fw_support/.github/common-knowledge/table-alignment/make_table.py
```

First row is the header. Columns are tab-separated.

## When to Point the Agent Here

If the agent is hand-generating box-drawing tables and producing misaligned output,
point it at this folder. It should run `make_table.py` instead of guessing column
widths.