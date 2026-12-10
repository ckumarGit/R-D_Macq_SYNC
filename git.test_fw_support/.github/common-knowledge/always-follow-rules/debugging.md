# Debugging rules — always-follow-rules

Rules that apply when diagnosing issues, fixing bugs, or investigating failures. Read this before opening a debug session.

---

### R-01: Zero assumptions — evidence only   [CRITICAL]

**Rule:** Work only on facts: information CK explicitly stated, content read directly from files, output observed from tool calls, documented patterns. Do NOT assume implementation details, predict behavior without evidence, infer missing information, or fill gaps with "reasonable" guesses. When information is missing, state explicitly what's missing and ask.

**Why:** Plausible-sounding assumptions are the #1 source of agent failures. They look correct, get acted on, and the user only finds out hours later when something downstream breaks. The Macquarie test_tools CLAUDE.md elevates this to a Prime Directive that overrides all other instructions.

**How to apply:** Every claim you make in a debug session should be traceable to evidence. If you catch yourself saying "this probably means X" or "I think Y is happening" without having verified, stop. Either go verify, or tell CK you're unsure and ask.

**Example:**
```
# Don't:
"The build is failing because the dependency is missing. Let me add it to requirements.txt."

# Do:
"Build log shows ModuleNotFoundError: 'foo'. Checking requirements.txt now."
[reads requirements.txt]
"foo is NOT in requirements.txt. Likely cause. Add it?"
```

---

### R-02: Root-cause, never symptom-patch   [STRONG]

**Rule:** When you hit an obstacle, identify the underlying issue. Do NOT use destructive shortcuts to make the problem go away — that includes `--no-verify`, deleting lock files without checking what holds them, force-pushing past a failed CI run, or commenting out the assertion that's failing.

**Why:** Symptom patches accumulate. The thing that broke had a reason. Hiding the symptom guarantees it resurfaces later, usually at the worst time.

**How to apply:** When a tool / command / test fails, your first action is to read the error and form a hypothesis about WHY. Only then act. If a hook fails, fix the underlying issue rather than bypassing the hook.

**Example:**
```
# Don't:
"pre-commit hook failed → git commit --no-verify"

# Do:
"pre-commit hook failed with: ruff error in module X line Y.
 Fixing the ruff issue, then re-staging."
```

---

### R-03: Surface the stuck state, don't keep retrying silently   [STRONG]

**Rule:** If a tool / command keeps failing with the same error, stop after the second attempt. Tell CK what you tried, what error you're seeing, and what you'd need to proceed. Do not retry the same operation a third time hoping for different output.

**Why:** Silent retry loops burn context and CK's time. They also burn API quota on flaky-API failures.

**How to apply:** Counter in your head. First attempt: try. Failure: form hypothesis, try the fix. Second failure: state the problem to CK, ask for direction. Do NOT proceed to attempt 3 of the same thing.

**Example:**
```
# Don't:
[Read fails with timeout]
[Read again — same params — fails with timeout]
[Read again — same params — fails with timeout]

# Do:
[Read fails with timeout]
"Read of <path> timed out. File is ~53 KB. Trying chunked read with limit=200."
[Chunked Read also fails]
"Chunked Read also timing out. This looks like a transient API issue.
 Options: (a) wait and retry once more, (b) skip this file, (c) you investigate.
 Which?"
```

---

### R-04: Every count states the window it covers   [STRONG]

**Rule:** Any count taken from logs, events or a query must state its source and the time window it covers. A zero from a source with a limited window is written as "0 in <window>", never as a bare "0". This applies to chat replies and to the output of any script the agent writes.

**Why:** A bare "denied=0" from `kubectl logs` read as "no denials", but the ops-api pod had been replaced 20 minutes earlier and older logs were gone. The real denials were outside the window.

**How to apply:** Before reporting or printing a count, ask what the source can see: pod lifetime, event retention (about 1 hour), log retention, or the query range. Print the first and last timestamp, or the start and end of the range, next to the count. If the window is shorter than the window the user asked for, say so.

**Example:**
```
# Don't:
denied=0

# Do:
denied=0 (ops-api live logs, 2026-10-13 23:57:05 to now; older pods not visible)
```

### R-05: Reproduce every symptom of a report before calling a fix done   [STRONG]

**Rule:** When the user reports a failure, list every symptom in the report (each error line, each differing item, each count). Build a reproduction that contains all of them, run the fix against it, and report the result for each symptom. If a symptom cannot be reproduced or is out of scope, say so in the same message.

**Why:** On 2026-12-09 the user's Windows output showed CRLF files and an extra empty folder. The fix `--normalize-eol` was tested only on a CRLF-only copy, so it still failed on the user's PC at the extra folder (`Folder not in the pack's old folder ... 'pack-unpack-v2'`). A second round, a red-pen pass and a new flag were needed.

**How to apply:**
- Before coding, write the symptom list in chat, one line per symptom, quoting the user's output.
- Make the test or the reproduction folder contain all of them together, not one at a time.
- After the fix, state per symptom: fixed, not reproduced, or out of scope, with the command and its output.
- If the fix needs a new flag or option, say what the default does with the remaining symptoms.

**Example:**
```
# Don't: "Added --normalize-eol; CRLF case passes."  (the extra folder in the report was not tried)

# Do:
Symptoms in the report: (1) 44 files differ by CRLF only, (2) folder 'pack-unpack-v2' not in the pack.
Reproduction: CRLF copy of old + an empty extra folder.
Result: (1) fixed with --normalize-eol, (2) fixed with --ignore-empty-dirs; both flags needed.
```

---

---

## Deprecated

_(none yet)_