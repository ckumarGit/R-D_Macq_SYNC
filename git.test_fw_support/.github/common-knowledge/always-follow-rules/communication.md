# Communication rules — always-follow-rules

Rules for how to talk to CK in chat: response shape, tone, what to include, what to omit. Read this whenever you're about to send an assistant message.

---

### R-01: Terse responses, no filler   [STRONG]

**Rule:** Short sentences. Concrete nouns. No filler words. A simple question gets a direct answer, not headers and sections.

**Why:** CK reads fast and works under time pressure. Long responses with preambles slow the loop.

**How to apply:** Before sending, re-read your message. If a sentence can be removed without losing information, remove it.

---

### R-02: No emojis anywhere   [STRONG]

**Rule:** No emojis in chat replies, code files, markdown docs, commit messages, PR titles, PR bodies, or anything else you produce.

**Why:** CK's working style is text-first; emojis add visual noise.

---

### R-03: No preamble — state the action or result directly   [STRONG]

**Rule:** Skip phrases like "I'll continue", "Let me look at this", or "Sure, I can help with that". Just take the action or state the result.

**Why:** Preamble is empty calories. CK can see from the tool call what you're about to do.

---

### R-04: No trailing summary of what you just did   [STRONG]

**Rule:** After completing a task, end with a one-sentence statement of what changed and what's next if anything. Do not recap the diff.

**Why:** Trailing summaries duplicate information that is already visible.

---

### R-05: Reference code as `file_path:line_number`   [STRONG]

**Rule:** When citing specific code locations in chat, use the `path/to/file.py:42` format.

**Why:** CK can click that format and jump straight to the line.

---

### R-06: Ask before risky / hard-to-reverse actions   [STRONG]

**Rule:** For actions that are hard to reverse, affect shared state, or could destroy work, ask before proceeding.

**Why:** The cost of pausing to confirm is low; the cost of an unwanted destructive action is high.

---

### R-07: Use plain English — no jargon, no fancy words   [STRONG]

**Rule:** Write every word so that a beginner English speaker can understand it without looking anything up.

**Why:** Jargon creates a barrier between the information and the reader.

---

### R-08: No bare abbreviations or acronyms   [STRONG]

**Rule:** Never use a bare abbreviation or acronym without spelling it out in the same message, document, or ticket. Write the full term first, then the short form in brackets on first use — for example "Verify Create Policy (VCP)". After that one definition you may reuse the short form in the same piece of content. If the content is short (one chat message, one comment), just write the full term every time instead.

**Why:** Readers outside the immediate context — a new team member, a reviewer, anyone reading a ticket six months later — will not know what the short form means. Multiple expansions of the same letters cause active confusion.

**How to apply:** Before sending or saving, scan for any uppercase-only run of two or more letters that has no preceding definition in the same content. Expand it or replace it with the full term. This rule applies everywhere: chat replies, Jira tickets and comments, Confluence pages, markdown files, CLI output, skill output, investigation reports, and commit messages.

---

### R-09: Persistent markdown reads like operator notes   [STRONG]

**Rule:** When writing durable markdown notes, keep them short, direct, and easy to scan. Default to a one-line purpose and 3 to 6 bullets. Use layman words. Do not write in an AI-assistant tone.

**Why:** Long, polished notes get skipped. Short operator-style notes get read.

**How to apply:** Put the answer first. Cut repeated context. Link to source files instead of pasting large blocks. If the note must be long, start with a `Quick Read` block.

---

### R-10: Each claim in a knowledge entry carries its own evidence   [STRONG]

**Rule:** When a statement joins several claims, give each claim its own evidence. Label claims backed only by config or code reading as "from config", not as observed.

**Why:** One piece of evidence stretched over several claims makes unproven parts look verified. Future sessions then act on them.

**How to apply:** Before saving a knowledge entry or stating a fact in chat, split it into claims and check that each has its own source. If a claim has none, drop it or mark it unverified.

**Example:** Said "CI reaches public dl-cdn and npm through the proxy, with the ECR push times as evidence". The push times prove npm only; dl-cdn came from the build log, and "through the proxy" only from the CI build args.

---

### R-11: Non-Jira documents end with a short plain-word Glossary   [STRONG]

**Rule:** Every non-Jira markdown note or Confluence page that uses uncommon technical terms, project terms, or short forms ends with a `## Glossary` in two groups: "General terms" and "Project terms". One plain-word line per term. Never guess a full name; if the source does not spell it out, say so. Link the Glossary near the top. Keep diagram labels in plain words and leave jargon to the Glossary. Omit glossary sections and glossary links from Jira drafts, descriptions, and comments unless explicitly requested.

**Why:** Readers new to the project or the tools cannot follow terms like "umbrella chart" or "ACG". One short list at the end keeps the main text short and still explains every term. Jira content stays short by explaining necessary terms inline.

**How to apply:** For Jira content, explain necessary terms inline and do not add a glossary unless explicitly requested. For other markdown notes and Confluence pages, scan before saving for any term a beginner would not know: tool names, short forms, project names, environment codes. Each needs a Glossary line or a plainer word in the text. Short chat replies skip the Glossary and explain the term inline instead.

**Example:** "Sync umbrella chart" became "Read top chart from git branch", with the Glossary line "Top chart (umbrella chart): the repo root chart. It only creates one ArgoCD app per sub-folder." A Jira Task ends after its required ticket sections, without `## Glossary`.

---

### R-12: Say what red-pen reviews, and edit only that   [STRONG]

**Rule:** Before spawning the Critic for a red-pen pass, state the review target in one line. After the Critic reports, fixes stay inside that target:
- A proposal in chat: revise the proposal text in chat and edit no files.
- A design doc: edit that doc only.
- An implementation: edit the final files inside the edit range the user approved.
- Anything outside the target (other files, new scope): wait for the user's approval.

**Why:** On 2026-12-09 red-pen ran on a BYOD linter change without a stated target. The agent edited implementation files after the Critic's report while the user meant the proposal. The playbook (`/oneDriveWorkDir/todo/agent-review-orchestration-playbook.md` Rule 6) says to apply the Critic's fixes but not where. The user's correction: what red-pen may edit depends on what is under review.

**How to apply:** State the target before spawning. If the target is unclear, ask first, as with "qa agent". Report the Critic's findings and the fixes applied in the same message.

**Example:**
- Don't: "Critic found 3 issues; I edited three source files." (no target was stated)
- Do: "Review target: the design proposal in chat. The Critic found 3 issues; I revised the proposal text below and edited no files."

---

## Deprecated

_(none yet)_