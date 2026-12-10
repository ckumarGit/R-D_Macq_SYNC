# Box-Drawing Table Alignment Guide

## When to Use This

If the user shows me a misaligned `┌─┬─┐` ASCII table and points to this file,
**stop hand-padding** and use the companion script `make_table.py` in this same directory.

	┌─────────────────────────┬───────────────────────────────────────────────────┐
	│         Symptom         │                       Cause                       │
	├─────────────────────────┼───────────────────────────────────────────────────┤
	│ Right border drifts out │ Box chars are 3 bytes UTF-8 but 1 char wide       │
	├─────────────────────────┼───────────────────────────────────────────────────┤
	│ Rows uneven             │ Manual padding measured by bytes, not display     │
	├─────────────────────────┼───────────────────────────────────────────────────┤
	│ Header / border drift   │ Header cell width differs from data cell width    │
	├─────────────────────────┼───────────────────────────────────────────────────┤
	│ CJK / emoji content     │ Wide chars take 2 display cols, len() returns 1   │
	└─────────────────────────┴───────────────────────────────────────────────────┘

---

## The Fix — Use the Companion Script

```bash
python3 /workspace/git.test_fw_support/.github/common-knowledge/table-alignment/make_table.py < input.tsv
```

`input.tsv` is tab-separated; first row is the header. The script handles:

- Wide chars (CJK, emoji) via `unicodedata.east_asian_width`
- Combining marks (`Mn`/`Me`/`Mc`) and zero-width chars (counted as 0)
- Embedded ANSI SGR escape codes (stripped before width measurement)
- Duplicate content rows (uses index, not value, to detect last row)
- Header-only tables (no dangling separator)
- Verifies all output lines have equal display width before printing
- Rejects newlines in cells with a clear error (multi-line cells unsupported)

---

## Quick-Use Inline (when no file access)

If I must inline-generate without the script, follow these rules:

1. **Measure with display width**, not `len()` — wide chars count as 2
2. **Track row index**, don't compare values for "is this the last row?"
3. **Skip the trailing separator** when only the header exists
4. **Assert** all output lines have equal display width before emitting

Minimum viable inline version (ASCII content only):

```python
def make_table(rows):
		c1 = max(len(r[0]) for r in rows) + 2
		c2 = max(len(r[1]) for r in rows) + 2
		H, V = '─', '│'
		out = [f'  ┌{H*c1}┬{H*c2}┐']
		out.append(f'  {V}{rows[0][0].center(c1)}{V}{rows[0][1].center(c2)}{V}')
		if len(rows) > 1:
				out.append(f'  ├{H*c1}┼{H*c2}┤')
				for i, (a, b) in enumerate(rows[1:]):
						out.append(f'  {V} {a:<{c1-2}} {V} {b:<{c2-2}} {V}')
						if i < len(rows) - 2:
								out.append(f'  ├{H*c1}┼{H*c2}┤')
		out.append(f'  └{H*c1}┴{H*c2}┘')
		assert len({len(l) for l in out}) == 1
		return '\n'.join(out)
```

For non-ASCII content, use `make_table.py` — the inline version will misalign.

---

## Storage Notes

- This doc now lives in the shared common-knowledge tree.
- The companion `make_table.py` is the single source of truth. Keep doc and script
	together so updates to the script don't make the doc lie.

## Test Coverage

The script has been verified against:

- ASCII-only content (basic case)
- CJK characters (`中文` = display width 4)
- Emoji (`✅`, `❌` = display width 2)
- Combining marks (decomposed `café` normalized via NFC)
- ANSI SGR escapes (`\x1b[31m...\x1b[0m`) — stripped from width, preserved in output
- Header-only tables (no dangling separator)
- Duplicate content rows (no skipped separators)
- 1-column, 2-column, 3-column tables
- Empty cells
- Ragged rows (raises `ValueError`)
- Empty input (exits 1 with stderr message)
- Newlines in cells (raises `ValueError`)