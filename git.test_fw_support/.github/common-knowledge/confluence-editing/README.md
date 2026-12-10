# Confluence page editing (Atlassian MCP)

Verified behaviour of `getConfluenceContent` and `updateConfluenceContent` when editing a published page with `edits`, for Claude and GPT. Every entry has `Evidence:`, `Applies to:` and `Verified:`. Re-check an entry before relying on it for a new page.

## Granular edits

- `edits` address nodes by `data-local-id`. `replaceNode` replaced a paragraph, a heading and a whole `details` expand (with its table); `insertNodeAfter` added a heading, a paragraph and a list in one call (several sibling nodes in one value); `replaceNode` also changed a node of one type into another (a `details` expand into a bullet list).
  Evidence: page 2144802353 went from version 9 to 10 with 32 edits; the re-read body equalled the intended text.
  Applies to: Atlassian MCP, 2026-11-16.
  Verified: 2026-11-16
- New nodes sent without `data-local-id` get server-assigned ids on every element, including table rows and cells, so later edits can address them. Keep the ids of nodes you replace.
  Evidence: the dry run and the re-read of page 2144802353 showed ids on all new rows and cells.
  Applies to: Atlassian MCP, 2026-11-16.
  Verified: 2026-11-16
- `dryRun: true` returns the whole resulting body and writes nothing. The server writes `&quot;` as `"`, so compare after unescaping and after removing the ids.
  Evidence: the dry run body equalled the locally built body only after both steps, 2026-11-16.
  Applies to: Atlassian MCP.
  Verified: 2026-11-16
- Each write needs the `snapshotToken` of the last read (`v:9` for the first edit) and returns the next one (`v:10`). A read with `draft=true` returns the unpublished draft with status `draft` and a token that starts with `d1:`.
  Evidence: the update and the draft read of page 2144802353, 2026-11-16.
  Applies to: Atlassian MCP.
  Verified: 2026-11-16

## Large pages

- A page body of about 587,000 characters is saved to a file by the tool and not returned. Read that file with Python (`json.load`, then `data.body.value`) and print only what you need.
  Evidence: `getConfluenceContent` of page 2144802353 before the update returned the file path instead of the content, 2026-11-16.
  Applies to: Atlassian MCP.
  Verified: 2026-11-16
- An edit is refused with `document exceeds 100000 JSON nodes` (reason `validation_failed`) when the page's document would be too large, and nothing from that call is written. Page 2144802353 was accepted with 7,822 table cells (v:27) and an edit that would have made it 8,482 cells was refused; the limit lies between. How the server counts nodes is not stated, and the number of tags (about 17,900) was far below 100,000, so count table cells, not tags. A table written in chunks can therefore stop part-way and leave a published table half filled: check the projected size before the first chunk, and keep per-row detail out of long tables. Do not retry a refused edit; re-read the page and report its state.
  Evidence: the refused edit (60 rows of 11 cells) on page 2144802353 at v:27, and cell counts of the saved page copies (7,822 accepted; 7,822 + 660 = 8,482 refused), 2026-11-16.
  Applies to: Atlassian MCP `updateConfluenceContent`, Confluence page edits in `macquarie.atlassian.net`.
  Verified: 2026-11-16
