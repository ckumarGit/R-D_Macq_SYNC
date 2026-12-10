# CLI Output To Markdown

Guidelines for converting terminal/CLI investigation output into a `.md` file
that renders well in VS Code or any markdown viewer — without losing the clarity
of the original terminal output.

Applies whenever the agent is asked to save a final CLI response (investigation
summary, query results, code-change analysis, etc.) to a `.md` report file.

---

## File naming

```
cli-report-YYYYMMDD-entry-HH:MM:SS.md
```

- `YYYYMMDD` — date the session ran
- `HH:MM:SS` — timestamp of the matching audit log entry
- Store in the investigation's `.logs/<name>/` directory alongside the audit log

---

## File structure

Every file has two sections only — no preamble, no metadata noise:

```
# CLI Report — audit log_001.md · Entry YYYY-MM-DD HH:MM:SS

---

## Prompt

<exact user input, verbatim>

---

## Output

<formatted output — see rules below>
```

---

## Formatting rules

### Headings
- Use `##` for **Prompt** and **Output** (top-level sections)
- Use `###` for each question or sub-section inside Output
- Never use `#` (H1) inside the content — reserved for the file title only

### Bold
- Use `**bold**` for: root cause labels, key conclusions, and file paths when they are the finding
- Do NOT bold every technical term

### Inline code
- Use inline code for: function names, column names, table names, commit hashes,
	config values, CLI flags, file paths in running text
- Every identifier gets backticks

### SQL and code blocks
- Wrap every SQL query in a fenced code block with language tag
- Wrap shell commands in `bash` fences
- Never bury a query inside a prose paragraph or a flat outer code fence

### Tables
- Use markdown pipe tables for: batch result sets, commit lists, TC pass/fail counts,
	before/after comparisons
- Keep columns narrow
- Prefer a table over a repeated bullet list whenever there are 3 or more items with the
	same structure
- **Never** use ASCII box-drawing tables in `.md` files

### Bullets
- Use bullets for: code path comparisons, ordered before/after sequences,
	multi-item results that don't form a table
- Indent sub-bullets one level when showing a causal chain
- Keep bullet text tight

### What NOT to do
- Do not wrap the entire output in one big code fence
- Do not copy terminal ANSI colour codes or escape sequences into the file
- Do not add metadata sections beyond the file title and audit log reference
- Do not repeat the prompt text inside the Output section
- Do not summarise what the output is about — start directly with the answer

---

## Canonical example

`/workspace/cgmalpha.test_tools-CGMDATAT-171_cls/.logs/testset-rkjone-runner-regression-cls-1782946500/cli-report-20260702-entry-18:39:59.md`