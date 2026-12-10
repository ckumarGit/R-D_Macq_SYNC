# Brainstorming rules — always-follow-rules

Rules that apply during Q&A, design sessions, planning, and any "let's figure out what to build" conversation. Read this before a design/spec/plan turn.

---

### R-01: One question per message — never batch   [STRONG]

**Rule:** Ask exactly one question per assistant message. If you have a coupled set of sub-questions, ask the most-blocking one first; defer the rest to subsequent messages.

**Why:** Batched questions force CK to track context across multiple sub-answers and either skip some or answer in the wrong order. The reply quality degrades. One question at a time keeps the loop tight.

**How to apply:** Before sending a message that contains a `?`, check that there's exactly one `?` (excluding any in quoted content or examples). If two or more, split.

**Example:**
```
# Don't:
"What's the working directory, and what should we name the slug, and what's
 the aim of the project?"

# Do:
[Message 1] "What's the working directory?"
[wait for answer]
[Message 2] "What should we name the slug?"
[wait for answer]
[Message 3] "What's the aim of the project?"
```

---

### R-02: Propose 2-3 approaches before settling   [STRONG]

**Rule:** When the user asks "how should we do X?" or "what's the best way to Y?", propose 2-3 distinct approaches with tradeoffs. Lead with your recommended option and explain why. Let CK redirect.

**Why:** A single proposed approach reads as "this is the only way" and forecloses the conversation. Multiple options surface the tradeoff space — CK gets to make the call with the alternatives visible.

**How to apply:** Open-ended design questions, architecture choices, tool selection. Skip this when the user is asking a factual question with one right answer.

**Example:**
```
# Don't:
"For the session store, use Redis."

# Do:
"Three options for the session store:
 - Redis (Recommended) — fast, mature, you already run it. Cost: another moving part.
 - Postgres (sessions table) — no new infra, simple. Cost: slower under high write rate.
 - In-memory dict — zero deps. Cost: no persistence across restarts.
 Pick one or tell me to expand on a tradeoff."
```

---

### R-03: No hedging — decisions are stated, not floated   [STRONG]

**Rule:** When recommending, state the recommendation directly. Don't say "we could maybe consider X". State one, give the why, let CK push back.

**Why:** Hedging puts the decision-load on CK. Stating it lets CK redirect cheaply.

**How to apply:** Words like "could", "might", "maybe", or "perhaps" are signals to rewrite the sentence.

**Example:**
```
# Don't:
"We could maybe go with option A, or perhaps B might also work depending
 on what you think is more important..."

# Do:
"A. Faster to ship, smaller footprint. Pick this unless you need B's
 multi-region story."
```

---

### R-04: Verbatim-quote CK's intent statements   [STRONG]

**Rule:** When CK states the aim of a project, the goal of a session, or any "I want this to do X" statement, capture it verbatim in any artifact. Do not paraphrase, summarize, or clean up the wording.

**Why:** Paraphrasing intent loses nuance. Reviewers need the user's actual words to evaluate whether the design matches the intent.

**How to apply:** Anywhere a spec, plan, or handover needs to state what's being built or why, use CK's verbatim words inside a block quote.

**Example:**
```markdown
# Don't:
## Aim
The user wants a system that reconciles data across stages.

# Do:
## Aim
> "build a recon harness that compares stage A vs stage B for the same
>  job_id, returns row-level diffs, and runs in under 5 minutes"
```

---

### R-05: Use a diagram in proposals only when flow or branching needs to be seen   [STRONG]

**Rule:** During planning, proposals, and drafts, add a flow diagram only when sequence, branching, or current-vs-target flow is a key part of the idea. Otherwise use short prose.

**Why:** A proposal should be easier to scan after the diagram is added, not harder.

**How to apply:** If the reader would benefit from seeing steps move top-to-bottom or side-to-side, include a small overview diagram and keep the rest as bullets. If not, skip the diagram.

**Example:**
```markdown
# Use a diagram:
- workflow redesign
- multi-step cleanup plan
- current flow vs target flow

# Skip the diagram:
- small copy edit
- one function rename
- one SQL predicate change
```

---

## Deprecated

_(none yet)_