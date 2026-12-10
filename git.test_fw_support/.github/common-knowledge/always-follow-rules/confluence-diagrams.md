# Confluence diagram rules — always-follow-rules

Rules for any diagram that will end up on a Confluence page. Read together with `diagrams.md`: every rule there (R-01 to R-11) still applies, and this file only adds what Confluence changes. New rules go at the bottom; deprecated rules move to the `## Deprecated` section.

---

### R-01: Deliver Confluence diagrams as draw.io files, not Mermaid   [CRITICAL]

**Rule:** For a Confluence page, produce one uncompressed `.drawio` file (draw.io XML, `<mxfile>` root) per diagram. Do not hand over Mermaid in a `.md` file or a `.mmd` file as the final artefact.

**Why:** On the Macquarie Confluence site, Mermaid came through as plain text both when imported in a `.md` file and when pasted into a macro (2026-10-02). A `.drawio` file imported through the draw.io app worked. draw.io is installed and widely used (CQL `macro = "drawio"` returned 86,403 pages); Mermaid had 17 pages, and the one checked had an empty macro.

**How to apply:** Any time the user says the diagram is for Confluence, or gives a Confluence URL. Mermaid may still be used as a local draft, but the deliverable is `.drawio`.

**Example:** `option-major-series-control-flow.drawio` (the approved reference).

---

### R-02: Keep page text and diagrams in separate files   [STRONG]

**Rule:** Put the page text in a `.md` file and each diagram in its own `.drawio` file. At each diagram's spot in the `.md`, write one bold placeholder line naming the file to import.

**Why:** Confluence Markdown import keeps text but cannot carry an embedded diagram.

**How to apply:** Every Confluence page that has at least one diagram. Name files `<topic>-<diagram>.drawio` so the placeholder and file match.

**Example:**
```markdown
## 1. Build flow

**[Insert draw.io diagram here: import option-major-series-build-flow.drawio]**
```

---

### R-03: Map `diagrams.md` rules to draw.io styles   [STRONG]

**Rule:** Translate the Mermaid rules into draw.io `style` strings:
- Start / End (R-02): `rounded=1;arcSize=50;whiteSpace=wrap;html=1;`
- Decision (R-02): `rhombus;whiteSpace=wrap;html=1;`
- Action (R-02): `rounded=0;whiteSpace=wrap;html=1;`
- Palette (R-04), set via `fillColor`, `strokeColor` and `fontColor`:
  - start: `#e8f1fb` / `#2f5d8a` / `#102a43`
  - decision and result: `#fff4df` / `#a66a00` / `#4d3100`
  - action: `#eaf7ed` / `#3a7d44` / `#16351b`
  - review: `#f1ecfb` / `#674ea7` / `#24143d`
- Edges (R-05): `edgeStyle=orthogonalEdgeStyle;html=1;endArrow=block;endFill=1;`. Add `dashed=1;` for optional edges and `strokeWidth=3;` for critical ones.
- Groups (R-06): one container level only. Never put a container inside a container.
- Layout (R-07): top to bottom by default.

**Why:** draw.io has no `classDef`. Without a fixed mapping each diagram invents its own colours and shapes.

**How to apply:** Every node and edge in a `.drawio` file. If a colour needs a meaning not covered by the palette, such as "changed step", state that meaning in a legend text node or in the page prose.

**Example:** `style="rhombus;whiteSpace=wrap;html=1;fillColor=#fff4df;strokeColor=#a66a00;fontColor=#4d3100;"`

---

### R-04: One overview diagram plus separate detail diagrams   [CRITICAL]

**Rule:** Apply `diagrams.md` R-08: one overview `.drawio` with 5 to 8 nodes, plus one `.drawio` per detail flow.

**Why:** Large diagrams become unreadable once scaled to Confluence page width.

**How to apply:** Any page where a single flow would go past about 12 nodes.

**Example:** `<topic>-overview.drawio`, `<topic>-build-flow.drawio`, `<topic>-control-flow.drawio`.

---

### R-05: Generate the XML with a script and parse it before handing over   [CRITICAL]

**Rule:** Build `.drawio` XML from a small script that sets node positions and escapes `&`, `<`, `>` and `"` in labels. Parse the result with an XML parser before saving. Never hand-type the XML.

**Why:** One unescaped character makes the whole file fail to import.

**How to apply:** Every `.drawio` file. Write line breaks in labels as `<br>` with `html=1`. Keep scratch scripts under `/tmp` and delete them afterwards.

**Example:** Python: `xml.sax.saxutils.escape(label.replace("\n", "<br>"), {'"': "&quot;"})`, then `xml.etree.ElementTree.fromstring(xml)`.

---

### R-06: No angle-bracket placeholders inside node labels   [STRONG]

**Rule:** Write placeholders as plain words, such as `file name TBD`, not `<MARKER_FILE>`.

**Why:** With `html=1`, angle-bracket text can be read as HTML and disappear from the rendered diagram.

**How to apply:** Every node and edge label.

**Example:** Use `Marker file says vulnerability fix? (file and field name TBD)`, not `<image>/<MARKER_FILE> has <vuln_fix: true>?`.

---

### R-07: State what was and was not checked for rendering   [CRITICAL]

**Rule:** Apply `diagrams.md` R-10. If the diagram was not opened in a draw.io viewer, say so explicitly when handing it over. Never claim it renders correctly unless it was seen rendering.

**Why:** A file that parses as XML can still have overlapping nodes or clipped labels.

**How to apply:** At handover. For local viewing, suggest the VS Code "Draw.io Integration" extension (hediet). Do not upload content to app.diagrams.net or any other third-party site without asking the user first.

**Example:** "The XML parses. I haven't opened it in draw.io, so check the layout after import."

---

### R-08: The user uploads by default; the agent uploads only after explicit approval   [CRITICAL]

**Rule:** Give the user the manual import steps. Edit the Confluence page through the Atlassian tools only after showing what will change and getting explicit approval.

**Why:** Page edits are visible to others. It has not been verified that the Atlassian MCP tools can create a draw.io macro with its diagram data, so importing in the browser is the proven path.
  Evidence: draw.io for Confluence Cloud 7.x stores a diagram as page attachments (an XML source file plus a PNG preview), keeps the same macro names, and keeps creating and editing the same way (draw.io Desk article 5443059714, "Upgrading draw.io for Confluence Cloud from 2.x to 7.x: FAQ", last updated October 2026). The article does not say that tools can create the macro, so that stays unverified.
  Applies to: Confluence Cloud. The draw.io version on `macquarie.atlassian.net` has not been checked.
  Verified: 2026-12-01 (from the article; no tool test)

**How to apply:** Every Confluence diagram handover.

**Example:**
1. Import the `.md` file into the page.
2. At each placeholder, insert a draw.io diagram.
3. In the draw.io editor, use File, then Import from, then Device, and pick the matching `.drawio` file.
4. Save, then delete the placeholder line.

---

### R-09: Put draw.io diagrams at the top level or in Confluence Cloud containers only   [STRONG]

**Rule:** Place each draw.io diagram at the top level of the page, or inside a Confluence Cloud layout, panel or expand that the editor inserts today. Never inside an older Section, Column, Panel or Expand macro.

**Why:** draw.io 7.x does not render diagrams inside the older container macros (mostly on pages migrated from Data Center or Server). Atlassian tracks it as CONFCLOUD-82469 and CONFCLOUD-83509. Source: draw.io Desk article 5443059714, "Known issues", last updated October 2026.

**How to apply:** When writing the placeholder line of R-02, and when moving diagrams between pages. If a page has an old container macro, move the diagram out of it.

**Example:** The three placeholders on page 2183892443 are at the top level of the page body.

---

### R-10: No images linked from other websites inside a `.drawio` file   [STRONG]

**Rule:** Do not link pictures from other websites in a `.drawio` file. Use only draw.io shapes and icons, or embed the picture in the diagram.

**Why:** draw.io 7.x loads images only from draw.io's own servers and fonts only from Google Fonts. A diagram that links an image from another website shows "Images or fonts from <website> are blocked." instead of the image. Images inserted from the computer, and draw.io's own shapes, are not affected. Source: draw.io Desk article 5443059714, "What actually changes?".

**How to apply:** Every `.drawio` file. If a picture is needed, ask the user to insert it from their computer in the draw.io editor.

**Example:** `tts-objects-overview.drawio` uses only shapes and text.

---

## Deprecated

_(none yet)_
