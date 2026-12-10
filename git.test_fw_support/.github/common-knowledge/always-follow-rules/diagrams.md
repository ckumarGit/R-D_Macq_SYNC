# Diagram rules — always-follow-rules

Rules for writing Mermaid flowcharts and any renderable diagram. Applies whenever producing a diagram in a markdown file. If the diagram is for Confluence, also follow `confluence-diagrams.md`. New rules go at the bottom; deprecated rules move to the `## Deprecated` section.

---

### R-01: Node label length — 25 chars per line, 2 lines max   [CRITICAL]

**Rule:** Split long labels with `\n` at a natural word boundary. If a third line is needed, move the extra detail to prose outside the diagram.

**Why:** Long labels overflow and become invisible in renderers.

---

### R-02: Node shapes carry semantic meaning — use them consistently   [STRONG]

**Rule:** Each node shape has a fixed semantic. Use rounded rectangles such as `([Start])` and `([End])` for start and end nodes, diamonds such as `{Decision}` for decisions, and rectangles such as `[Action]` for actions and other process steps. Do not use shapes interchangeably for visual variety.

**Why:** Consistent semantics let readers understand the diagram at a glance.

---

### R-03: Text inside nodes — verb-first, abbreviate, never full sentences   [STRONG]

**Rule:** Lead every node label with a verb. Never put full sentences, SQL fragments, or conjunction-heavy text inside a node.

**Why:** Full sentences overflow the shape and hide the flow.

---

### R-04: Color coding via classDef — semantic, not decorative   [STRONG]

**Rule:** Apply color only through the named `classDef` classes. Use this canonical palette: `start` uses `fill:#e8f1fb,stroke:#2f5d8a,color:#102a43`; `decision` and `result` use `fill:#fff4df,stroke:#a66a00,color:#4d3100`; `action` uses `fill:#eaf7ed,stroke:#3a7d44,color:#16351b`; and `review` uses `fill:#f1ecfb,stroke:#674ea7,color:#24143d`. Do not use ad-hoc fill or stroke values.

**Why:** A fixed semantic palette improves accessibility and keeps diagrams consistent.

---

### R-05: Edges — solid normal, dashed optional, thick critical — 3-word label max   [STRONG]

**Rule:** Use exactly three edge styles and keep edge labels to three words or fewer.

**Why:** Unruled edge styles create ambiguity.

---

### R-06: Subgraphs — group 3+ nodes with a shared lifecycle, 1 nesting level max   [STRONG]

**Rule:** Only add a subgraph when three or more nodes share a clear lifecycle boundary. Never nest subgraphs inside subgraphs.

**Why:** Nested or tiny subgraphs add visual weight without adding meaning.

---

### R-07: Layout direction — TD default, LR for wide state chains   [STRONG]

**Rule:** Default to `flowchart TD`. Use `flowchart LR` only when the chain is wider than it is deep.

**Why:** The wrong direction produces clipped or awkward layouts.

---

### R-08: Progressive disclosure — overview plus detail diagrams, never one giant diagram   [CRITICAL]

**Rule:** Every documented system gets an overview diagram of 5-8 nodes for the happy path only, plus separate detail diagrams below.

**Why:** One giant diagram becomes unreadable.

---

### R-09: What belongs in the diagram vs. prose   [STRONG]

**Rule:** Diagrams show what and sequence. Prose explains why and detail.

**Why:** Each medium should carry the kind of information it is best at.

---

### R-10: Pre-commit checklist — verify in preview before saving   [CRITICAL]

**Rule:** Verify the diagram in a rendered preview before saving or committing.

**Why:** Source inspection does not catch render-time clipping or hidden text.

---

### R-11: Use diagrams when flow is the point, skip them when prose is clearer   [STRONG]

**Rule:** In proposals, drafts, and design notes, use a flow diagram when the main value is sequence, branching, current-vs-target behavior, or step handoff. Skip the diagram for small single-step changes, simple edits, or cases where 3-5 bullets explain the idea more clearly.

**Why:** Diagrams help when the reader needs to see flow. They hurt when there is no real flow and the picture just repeats short prose.

**How to apply:** Start with one overview diagram when the proposal has moving parts. Then keep the prose short: facts, risks, and next steps. Do not force a diagram into every draft.

**Example:**
```markdown
# Use a diagram:
- workflow redesign
- multi-step cleanup plan
- current flow vs target flow

# Skip the diagram:
- one-line config edit
- one function rename
- one SQL predicate change
```

---

## Deprecated

_(none yet)_