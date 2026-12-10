# Must-Follow Coding Rules

Rules that apply when writing or editing code. Read this before any code edit. New rules go at the bottom; deprecated rules move to the `## Deprecated` section.

**First, classify the work** (local script, DF or test automation, everest-helm-apps development, or unclear) using Step 0 in `INDEX.md` in this folder. The category decides whether the linter is required and which guidelines and exceptions apply.

---

### R-01: No emojis in code or output   [STRONG]

**Rule:** Do not put emojis in code, comments, file content, commit messages, PR bodies, or chat output. Only use emojis when CK explicitly asks.

**Why:** CK's working style is text-first. Emojis add visual noise, break grep, and look unprofessional in commits. Default-off is the safe stance.

**How to apply:** Every time you're about to type or generate text - chat reply, source file, markdown doc, commit message. Strip emojis from any template or scaffold output before writing.

**Example:**
```python
# Don't:  log.info("Build succeeded") with emojis
# Do:     log.info("Build succeeded")
```

---

### R-02: Default to no comments   [STRONG]

**Rule:** Write no comments by default. Only add a comment when the why is non-obvious. Never explain what the code does.

**Why:** Comments rot. Most code-explanatory comments restate what the next line already says, and once they drift they actively mislead.

**How to apply:** Before adding any comment, ask whether removing it would confuse a future reader. If no, do not add it.

**Example:**
```python
# Don't:
# Loop over users and check status
for user in users:
    if user.status == "active":
        ...

# Do:
for user in users:
    if user.status == "active":
        ...

# Comment only when the why is non-obvious:
# The API returns timestamps in epoch-ms but the column is epoch-s.
ts_seconds = api_response.ts_ms / 1000
```

---

### R-03: Don't expand scope beyond the task   [STRONG]

**Rule:** Solve only what was asked. Do not add features, refactor surrounding code, or introduce abstractions for hypothetical future requirements.

**Why:** Scope creep hides the actual change in the diff, makes review hard, and produces premature abstractions that often turn out wrong.

**How to apply:** Before adding code that is not directly required by the task, ask whether the task would still be complete without it. If yes, leave it out.

**Example:**
```python
# Task: fix the timezone bug in get_user_local_time.

# Don't: extract a TimezoneHelper class and rename unrelated functions.
# Do: change exactly the lines that fix the timezone bug.
```

---

### R-04: No backwards-compat shims for unshipped code   [STRONG]

**Rule:** Do not add fallbacks, deprecation shims, renamed placeholders, or removed-code comments for code that is not in production yet.

**Why:** Compat shims only earn their keep when there are external consumers. For local code being changed in the same session, they are dead weight.

**How to apply:** When removing or renaming, delete the old version cleanly unless an external caller you do not control still depends on it.

**Example:**
```python
# Don't:
def calculate_total(items):
    return sum(item.price for item in items)
old_calculate_total = calculate_total

# Do:
def calculate_total(items):
    return sum(item.price for item in items)
```

---

### R-05: subprocess.Popen, never subprocess.run   [CRITICAL]

**Rule:** Use `subprocess.Popen` with explicit `stdout=subprocess.PIPE, stderr=subprocess.PIPE`. Do not use `subprocess.run`, `subprocess.check_output`, or `os.system`.

**Why:** `subprocess.run` and related helpers include the args in any exception raised, which can leak credentials or sensitive paths.

**How to apply:** Any time Python code shells out.

**Example:**
```python
process = subprocess.Popen(
    ["psql", "-h", host, "-U", user, "-c", sql],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
stdout, stderr = process.communicate()
```

---

### R-06: Imports at the top   [STRONG]

**Rule:** All imports go at the top of the file. Order: standard library, third-party, local. Use absolute imports.

**Why:** Top-level imports make dependencies inspectable, fail fast on missing packages, and work better with linters and static analysis.

**How to apply:** Only allow function-local imports for true lazy-load or circular-import cases, and comment why.

**Example:**
```python
import requests

def fetch_users():
    return requests.get(...)
```

---

### R-07: Prefer `import X` over `from X import Y` for modules mocked in tests   [STRONG]

**Rule:** For local modules whose classes or functions are patched in tests via `patch.object(module, "Name", ...)`, import with `import X` and reference `X.Y(...)`.

**Why:** `from X import Y` creates a local binding that later patching of `X.Y` does not replace.

**How to apply:** Use `import X` for locally-authored modules that are mock targets.

**Example:**
```python
import jira_client

def build_client():
    return jira_client.JiraClient()
```

---

### R-08: Bind loop-variable closures with `functools.partial`, not mutable defaults   [STRONG]

**Rule:** When a function defined inside a loop closes over the loop variable, bind with `functools.partial`.

**Why:** Mutable-default binding fixes one lint issue and creates another, while `partial` binds by value cleanly.

**How to apply:** Any time an inner function defined inside a loop references the loop variable.

**Example:**
```python
import functools

for operation, query, variables in operations:
    result = self._with_retry(functools.partial(self._graphql, query, variables))
```

---

### R-09: Guard `dict.get(key, [])` list results for pytype   [NICE]

**Rule:** When code reads a list value from a JSON-loaded dict via `dict.get(key, [])` and then mutates it, guard with `isinstance(x, list)` or use `state.get(key) or []`.

**Why:** Pytype can infer a non-list union type and flag list mutation on the result.

**How to apply:** Any time a list-typed field is read from JSON-loaded state and then mutated.

**Example:**
```python
linked = state.get("preconditions_linked") or []
if not isinstance(linked, list):
    linked = []
linked.append(new_key)
```

---

### R-10: Declare globals/constants before use - two accepted layouts   [STRONG]

**Rule:** Either declare all globals immediately after imports, or keep them in a single block just before the `if __name__ == "__main__":` guard.

**Why:** Globals scattered mid-file are easy to miss and hard to audit.

**How to apply:** Pick one layout per file and do not scatter global state.

**Example:**
```python
import os

BASE_URL = os.environ["SERVICE_URL"]
MAX_RETRIES = 3
```

---

### R-11: Group private helpers immediately after constants   [STRONG]

**Rule:** Module-level helpers that are internal-only must start with `_` and be kept together in a single block immediately after the imports and module-level constants. Public functions should come after that private-helper block.

**Why:** This makes the module's public surface obvious, keeps support code easy to find, and avoids scattering internal helpers between user-facing functions.

**How to apply:** If a function is not intended to be called from outside the module, give it a leading underscore and place it in the private-helper section. Keep module layout predictable: docstring, imports, constants, private helpers, then public functions.

**Example:**
```python
import requests

API_TIMEOUT_SECONDS = 30

def _build_headers(token):
    return {"Authorization": f"Bearer {token}"}

def _is_retryable(status_code):
    return status_code >= 500

def fetch_users(token):
    return requests.get(URL, headers=_build_headers(token), timeout=API_TIMEOUT_SECONDS)
```

---

### R-12: Use rich docstrings for modules, classes, and public methods   [STRONG]

**Rule:** Add meaningful docstrings to modules, classes, and public methods when they define reusable behavior, lifecycle, operational side effects, or non-obvious usage. Use short comments sparingly, but use structured docstrings for public surfaces.

**Why:** Public code is read by callers before it is read by maintainers. A good docstring explains intent, runtime behavior, inputs, outputs, examples, and important usage constraints in one place. This reduces misuse and avoids scattering explanation across chat, PRs, and inline comments.

**How to apply:**
- Give every non-trivial module a top-level docstring.
- For the structure of a module's top comment, see R-28.
- Give every reusable class a class docstring.
- Give every public method a docstring that explains behavior, not just the method name.
- For non-trivial public APIs, prefer a richer docstring shape with purpose, key behavior, args, returns, example usage, and important caveats.
- Keep private helpers brief unless their behavior is hard to infer.
- This rule is an explicit exception to the default no-comments rule: use docstrings for public interfaces, not scattered explanatory comments.

**Example:**
```python
class PlatformLogCapture:
    """Capture TC-scoped platform pod logs from TC start until TC completion.

    Spawns a daemon subprocess that polls the Kubernetes API and writes
    deduplicated log lines to a TC-specific file for the duration of the test.

    Args (start_capture):
        testsetrunid: Test-set run identifier.
        tcid: Test case identifier.

    Returns (start_capture):
        CaptureHandle for stopping the daemon and locating the output file.

    Example:
        capture = PlatformLogCapture()
        handle = capture.start_capture(testsetrunid="20260825225507", tcid="CGMDE38981")
        capture.stop_capture(handle)
    """
```

---

### R-13: Use ASCII punctuation in logs and terminal-facing strings   [STRONG]

**Rule:** In log messages, CLI output, errors, and other terminal-facing strings, use plain ASCII punctuation by default. Replace Unicode punctuation such as `—`, `–`, and smart quotes with ASCII forms like `--`, `-`, and `'` unless Unicode is explicitly required.

**Why:** Some log renderers and filesystem-backed tools misread UTF-8 bytes as Latin-1. That turns characters like `—` into mojibake such as `â€"`, which makes logs noisy and harder to grep.

**How to apply:** When writing or editing f-strings, `log.*(...)` calls, `print(...)`, exception messages, and markdown meant to be copied into a terminal, default to ASCII-only punctuation.

**Example:**
```python
# Don't:
log.info(f"Build finished — no retries needed")

# Do:
log.info(f"Build finished -- no retries needed")
```

---

### R-14: Prefer descriptive loop variable names over generic placeholders   [STRONG]

**Rule:** Do not default to generic loop variable names like `row`, `item`, `data`, or `obj` when the value has a clearer role. Use names that describe what the loop value represents, especially in nested loops or when similar loops appear in the same file.

**Why:** Descriptive names make code easier to read, reduce confusion between outer and inner loops, and make later edits safer when the same script handles several similar record shapes.

**How to apply:** When iterating DataFrames, query results, config entries, or parsed objects, name the variable after the business meaning or structure, such as `test_case_row`, `workflow_record`, `config_entry`, or `result_item`. If the loop body makes the type or role obvious, keep the shortest meaningful name rather than the shortest possible name.

**Example:**
```python
# Don't:
for _, row in res.iterrows():
    load_test_case(row)

# Do:
for _, test_case_row in res.iterrows():
    load_test_case(test_case_row)

# Better in nested loops:
for _, test_case_row in res.iterrows():
    for workflow_record in test_case_row["workflows"]:
        sync_workflow(workflow_record)
```

---

### R-15: Initialize try-assigned variables before the `try:` block   [STRONG]

**Rule:** If a variable is first assigned inside a `try:` block but is read in the matching `except:`/`finally:` block, or after the `try/except`, initialize it (e.g. to `None`) immediately before the `try:` block.

**Why:** Static analyzers (pyright `reportPossiblyUnboundVariable`, pytype `name-error`) cannot prove the `try:` body ran to completion before an exception fired, so they flag the variable as possibly unbound wherever it's read outside the assigning line. This passes pylint but fails pyright/pytype in CI even though the runtime behavior is correct.

**How to apply:** Before adding a `try:` block, check every variable it assigns for later reads in `except:`, `finally:`, or code after the block. Add a default assignment (`None`, `''`, `[]`, etc., matching the variable's use) directly above `try:`.

**Example:**
```python
# Don't:
try:
    policy_name = row.loc[0, 'policy_name']
    ...
except SQLAlchemyError as exc:
    status_comment = f"...{policy_name}..."  # pyright/pytype: possibly unbound

# Do:
policy_name = None
try:
    policy_name = row.loc[0, 'policy_name']
    ...
except SQLAlchemyError as exc:
    status_comment = f"...{policy_name}..."
```

---

### R-16: Use block comments for multi-line context and focus key commands   [STRONG]

**Rule:** Follow R-02 and keep multi-line comments rare and purposeful. When the language provides a native block-comment form, use it for a coherent multi-line explanation or usage example. Keep lines that contain important commands, decisions, warnings, or entry points outside the block as single-line comments for quick scanning. In languages that only support single-line comments, use the normal comment marker for the block and double it (`##`, `// //`, or the language equivalent) only on lines that need special focus.

**Why:** A large run of identical line comments hides the commands and decisions a reader needs first. Block comments preserve the surrounding context while a deliberate focus marker keeps operationally important lines visible.

**How to apply:**
- Use the language's actual block-comment syntax, such as `/* ... */` or `<!-- ... -->`, when it supports one. Do not assume a line-comment marker nested inside a block is meaningful to that language.
- Do not use an unassigned multi-line string as a substitute for a comment. In Python, use a docstring for a module, class, or function interface; otherwise use consecutive `#` comments.
- Keep the focused lines short and command-oriented. Use the normal single-line marker for those lines when the block-comment syntax cannot highlight them.
- Do not turn every line into a focused line. The marker is a visual aid, not a second comment style for routine prose.

**Example:**
```text
/*
Preserves configured local-only paths, resets the current branch to
origin/<branch>, replaces the tree with upstream/master, and restores paths.

Edit the preserve list in the sidecar file next to this script.
*/

// Run from the target checkout:
// source ~/cmd/git-cmd/ck-tools-reset.sh
// bash ~/cmd/git-cmd/ck-tools-reset.sh /path/to/repo
```

**Hash-only example:**
```sh
## Run from the target checkout:
# source ~/cmd/git-cmd/ck-tools-reset.sh
# bash ~/cmd/git-cmd/ck-tools-reset.sh /path/to/repo
#
# Edit the preserve list in the sidecar file next to this script.
```

---

### R-17: Check comment consistency along the affected control path   [STRONG]

**Rule:** Before writing or changing code, review comments, docstrings, and
usage examples in the changed file, its containing function or method, parent
class, parent module, and any higher enclosing scope, then follow the affected
ownership or call path up to the triggering module or entry-point file. Update
comments that are made stale, misleading, or incomplete by the change. Do not
rewrite unrelated comments or inspect every parent directory without an
evidence-based link to the behavior being changed.

**Why:** Code changes often invalidate nearby explanations, caller contracts,
examples, or entry-point notes even when the edited function is correct. A
comment that contradicts the control path is worse than no comment because it
misdirects the next investigation.

**How to apply:**
- Start with comments in the code unit being edited: function or method,
    containing class, module, and any relevant enclosing scope.
- Follow the nearest caller, owner, registration point, or triggering module
    until the behavior's entry point is covered.
- Check comments at each relevant lexical and behavioral level for the same
    assumption, path, command, or contract.
- Update only comments whose facts changed; leave unrelated comments alone.
- If the path cannot be verified, state the missing link rather than guessing
    which parent comment should change.

**Example:**
```text
Changed method: handler.py:Handler.process()
Lexical check: Handler.process() -> Handler -> handler.py -> module scope
Behavioral check: handler.py -> service.py -> cli.py
Update: the cli.py usage comment if the command, argument, or behavior changed.
Skip: unrelated comments in sibling modules that do not call or register it.
```

---

### R-18: Match the existing environment guards; ask when the target environment is unknown   [CRITICAL]

**Rule:** When adding code to a file that already scopes blocks by environment
(`evn`, `evt`, `evp`), guard the new code at the same level as its sibling
blocks. When it is not confirmed which environments the new code is for, ask
the user before writing the guard. For a new design or a new deployment file
(for example a Helm or Kubernetes YAML file for AWS), get the target
environments from the user's explanation, or ask, then guard the code to match.

**Why:** An unguarded block renders and deploys in every environment, including
ones it was never meant for (for example a non-only webhook reaching preprod or
prod). Guessing the environment breaks the zero-assumptions rule. Incident:
2026-10-08, `alv.txt` was added to `ops-api/templates/cm.yaml` without the
`evn` guard used by the other blocks in that file.

**How to apply:**
- Before adding a block, read how the existing blocks in the same file are
    guarded (for example `{{- if eq .Values.cluster_context.pipelineBranch "evn" }}`
    or `environment "non"`), and how the code that uses the new block is guarded
    (mounts, env vars, references in other templates).
- If the user stated the environments ("non only", "evn only"), use the
    matching existing guard style.
- If the environments are not stated, or the existing guards disagree, ask:
    "Which environments is this for: evn, evt, evp?" Write the guard only
    after the answer.
- New file or new design with no existing guards: ask the same question and
    get confirmation before writing the file.
- In the change summary, state which environments the new code renders in.

**Example:**
```yaml
# Existing sibling block in cm.yaml is evn-only:
{{- if eq .Values.cluster_context.pipelineBranch "evn" }}
  argocd_auth.txt: |
    ...
{{- end }}

# Don't: add a new key with no guard, so it renders in evn, evt and evp.
  alv.txt: |
    ...

# Do: user confirmed "non (evn) only", so use the same guard.
{{- if eq .Values.cluster_context.pipelineBranch "evn" }}
  alv.txt: |
    ...
{{- end }}
```

---

### R-19: Scripts under `/cmd/` list the commands they use in the header   [STRONG]

**Rule:** Every script under `/cmd/` (including sub-folders such as
`/cmd/git-cmd/`) has a `# Commands used:` block in its top comments. Each line
shows one main command the script runs and a short `# purpose`. This applies
only to scripts under `/cmd/`, not to other repos or folders.

**Why:** CK can see what a helper script will run (for example whether it
deletes files, force-pushes, or calls AWS) without reading the code.

**How to apply:**
- Add the block when creating a script under `/cmd/`, and update it whenever
    the script's commands change.
- List the real tool calls (`git`, `gh`, `aws`, `find`, `rm`, `curl`,
    `claude`, ...). Skip shell basics such as `echo`, `printf`, `read`, `sed`.
- Put the block after the existing purpose and usage comments, before the code.
- If the script prints its header for `-h`, extend the printed line range so
    the block is shown too.
- This is a deliberate exception to R-02 (default to no comments) for `/cmd/`
    scripts only.
- Do not apply to data or config files (`.json`, `.paths`, `config`).

**Example:**
```bash
#!/usr/bin/env bash
# Look up one commit from a menu.
# Usage:
## ./git-commit-info.sh [commit]
# Commands used:
#   git show <commit>                  # commit details and diff
#   git branch -r --contains <commit>  # remote branches that include it
#   gh browse <commit>                 # opens it on github.com (GitHub CLI)
```

---

### R-20: Re-read before citing `file:line`   [STRONG]

**Rule:** Every `file:line` or line range cited in a design, report, review
reply, or chat answer must come from a read (Read, grep -n, sed -n) made in the
same turn as the citation. Do not cite line numbers from memory, from an
earlier turn, or after editing the file without reading it again.

**Why:** Line numbers drift after edits, and ranges recalled from memory are
often off by a few lines or point at the wrong branch of a template. A wrong
citation sends the reviewer to the wrong code and breaks the evidence-only
rule. Incident: 2026-11-06, CLS mapping tmp view report design v4 cited
`rendered_redshift_view_update_reg.py:112` (actual `:114`),
`everest_events_completeness_checks.yml:68-77` (actual `:65-76`), and
`psql_object_events.yml:104-118` for an `EHELP1` formula that actually matches
`everest-mts-permissions-sync-deployment.yaml:66`; an independent review caught
all three.

**How to apply:**
- Before finalizing a document or reply that cites code, run one batch read
  (for example `grep -n` per cited fact) and take every line number from that
  output.
- When a cited file has been edited since the last read, read it again before
  citing it.
- If a line cannot be re-read in this turn, cite the file without a line
  number and say so.
- Cite the exact branch or block the fact comes from, not the surrounding range.

**Example:**
```text
# Don't (from memory, after edits):
Secrets used at everest_events_completeness_checks.yml:68-77

# Do (from grep -n in the same turn):
grep -n "redshift-user\|argo-postgres-config" everest_events_completeness_checks.yml
  65: name: redshift-user   71: name: redshift-user   76: name: argo-postgres-config
Secrets used at everest_events_completeness_checks.yml:65-76
```

---

### R-21: Fix linter findings only in files this task created or changed   [STRONG]

**Rule:** When a linter has to be run, fix only the findings in files created or modified as part of the current task. Leave every other file unchanged, even when the linter reports errors there.

**Why:** A linter that runs across a repository also reports errors from unrelated work or another user's commit. Fixing them hides the task's own change in the diff (R-03), can overwrite changes the user made, and is outside what was asked.

**How to apply:**
- This is a general coding practice. It applies whether or not the task needs a linter. Run a linter only when the work category requires it (`INDEX.md` Step 0, `always-follow-rules/tool-usage.md` R-06); when one runs, follow the steps below.
- Before fixing anything, list the files in scope: the files this task created or changed.
- Fix findings in those files. For findings in any other file, change nothing, including errors caused by unrelated work or by another user's commit. Do not revert or overwrite user changes to make a linter pass.
- At the end of the task, report the linter errors that remain out of scope. For each one give the affected file and why it was not fixed (the file is unrelated to the task, or the finding comes from other work).
- Show these separately from the in-scope errors, and state whether all in-scope errors were resolved. If none remain out of scope, do not add an empty list.

**Example:**
```text
In scope (created or changed): cls_mapping_tmp_view_report.yaml
In-scope errors: all resolved (ruff 0, pylint 0).
Out of scope, not fixed:
- argo-events/templates/wftemplate/other.yml: ruff E501; file not touched by this task, finding comes from another commit.
```

---

### R-22: Match the target folder's script language and reuse its helpers   [STRONG]

**Rule:** Before creating a new script, use the language most scripts in the target folder use, and reuse its existing helper files (`*.lib.sh`, shared modules) instead of writing new ones.

**Why:** A different language breaks the folder's habits and duplicates helpers that already exist. Incident: 2026-11-17, the Claude session cleanup script for `/cmd/` was first written in Python, although `/cmd/` is bash-first and `git-cmd/select-files.lib.sh` already provides `pick_items` and `confirm`.

**How to apply:**
- Before writing, list the target folder and check each script's first line (`#!`) and its helper files.
- Use the folder's main language and source or import its helpers.
- Use another language only when the task truly needs it (for example, complex parsing the folder's language cannot do simply). Say why, and ask before writing it.

**Example:**
```text
Target: /cmd/ (bash scripts, helper git-cmd/select-files.lib.sh)
Do: write a bash script that sources select-files.lib.sh for the numbered picker.
Don't: write a Python script with its own picker.
```

---

### R-23: SQLAlchemy 2.x to Redshift must check for sqlalchemy-redshift first   [STRONG]

**Rule:** A script that connects to Redshift through SQLAlchemy 2.x must check that `sqlalchemy_redshift` is importable before connecting, and exit with a clear message if it is not. Never fall back silently to the generic `postgresql` dialect.

**Why:** The generic dialect sends `show standard_conforming_strings`, which Redshift rejects with `UndefinedObject`; the error reads like a database fault. Incident: 2026-11-17, `redshift_validated_late_binding_views.py` failed in the `automation-image` pod (apparently no `sqlalchemy-redshift`, not confirmed in the pod) and worked in the `redshiftloader:0.0.127` pod. See also `df-coding-practices.md` item 2 under Redshift.

**How to apply:**
- Import `sqlalchemy_redshift` in a try/except and record whether it is available.
- On SQLAlchemy 2.x without it, log or raise "install sqlalchemy-redshift or use the redshiftloader image" and exit nonzero.
- Prefer the `redshift+psycopg2` dialect when it is available.

**Example:**
```python
# Don't: pick "postgresql" when sqlalchemy_redshift is missing on SQLAlchemy 2.x.
# Do:    raise RuntimeError("SQLAlchemy 2.x needs sqlalchemy-redshift ...")
```

---

### R-24: A script that loops over many items must bound each item, survive a dead connection, and keep partial results   [STRONG]

**Rule:** A script that runs one query or call per item (views, files, tables) over hundreds of items must:
1. bound each item with its own limit, separate from the socket or connection timeout, and set the connection timeout well above it;
2. catch a dead connection, reconnect, record that item as an error, and carry on;
3. write each result as it is produced and offer a resume option that skips finished items.

**Why:** A socket timeout is not a per-query limit. When one item outlives it, the connection is dead, a rollback in the error handler fails too, and the exception ends the run. If results are written only at the end, all earlier work is lost. Incident: 2026-11-20, `local-py_tmp-view-bus-ctrl-stats.py` (`run_counts`, lines 155-172, `write_outputs` called at line 260 after the loop) stopped with `OSError: cannot read from timed out object` after 150 of 725 views, about 6 minutes of work, with no output.

**How to apply:**
- Redshift: after connecting, run `SET statement_timeout = <ms>` (a session setting, not DDL) so the server cancels a slow query and the connection stays usable. Pass a larger `timeout` to `redshift_connector.connect`.
- Set `connection.autocommit = True` before the `SET`. `redshift_connector` opens a transaction by default, and the next `rollback()` undoes the `SET`, so the limit silently never applies. Incident: 2026-11-20, `local-py_tmp-view-bus-ctrl-stats.py` set a 120 s limit, but 7 EVN views failed with `The read operation timed out` (the socket limit) and the run took 5,422 s. A test with a fake connection cannot show this; check that a deliberately slow query is cancelled at the limit on the real database.
- In the per-item `except`, do not assume the connection works: wrap the rollback, reconnect on failure, then continue.
- Open the output CSV first and write and flush one row per item. Add `--resume <folder>` to skip items already in it.
- When the question is only "does any item have a value", offer an existence query (`SELECT 1 ... WHERE <col> IS NOT NULL LIMIT 1`) as a faster mode next to the full count, and say that it gives no counts.
- Test with a small `--max_views` style option and a `--dry_run` before the full run.

**Example:**
```python
# Don't: collect every row in a list and write the CSV after the loop.
# Do:    write and flush one CSV row per item; reconnect when the connection is dead; --resume skips done items.
```

---

### R-25: Compare a new ConfigMap or WorkflowTemplate with its closest sibling before finishing   [STRONG]

**Rule:** Before a new or changed ConfigMap or WorkflowTemplate that connects to a database or service is finished, open the closest existing sibling in `argo-events/templates/` and compare: (1) every environment variable the script requires and where its value comes from, **except the global env names** (below); (2) the SSL setting, for every driver path; (3) how parameters reach the shell (see the WorkflowTemplate rules in `linter-check/lint-compatible-style.md`: never inside the shell text).

**Global env names are never redefined.** The linter fails a WorkflowTemplate or cron workflow that sets one of the names in `argo-workflows/values.yaml` (`.controller.{non,nonqsr,preprd,preprdqsr,prd,prdqsr}commonenv[].name`): `AURORA_ENDPOINT`, `AURORA_RO_ENDPOINT`, `AWS_REGION`, `DTS_API_ENDPOINT`, `INGESTION_API_ENDPOINT`, `LOOPENVNAME`, `PRESTO_ENDPOINT`, `REDSHIFT_ENDPOINT`, `S3_BUC`, `STS_TOKEN_DURATION` (read 2026-11-23). It also fails a hard-coded copy of their values. The pod already receives them.

**Why:** The linter passes SSL and parameter handling, but Copilot's pull-request review flags them: `sslmode=require` was set on one driver path only (4640314702); parameters were put inside `bash -c` text (4640314760). Copilot's `REDSHIFT_ENDPOINT` comment (4661131336) was wrong for this repo: following it, and the sibling `cronwf/generic/everest-apply-column-level-security.yaml:74-75`, added the variable and the real linter failed with "global env name redefined in wftemplate REDSHIFT_ENDPOINT ... (fix: remove it, the global env already defines this name)" (`lint_bitbucket.sh:5312`; the user's linter run, 2026-11-23). The skill's `wftemplate-checks` said PASSED, because this check is in the linter's "misc greps" part, which the skill does not run.

**How to apply:**
- List the variables from the script (for Redshift: `REQUIRED_ENV_VARS`). Each must come from the global env, the container `env:` or an `envFrom` ConfigMap; a name in the global list above must not be set again. Check a name before adding it: `yq -r '.controller.noncommonenv[].name, .controller.nonqsrcommonenv[].name, .controller.preprdcommonenv[].name, .controller.preprdqsrcommonenv[].name, .controller.prdcommonenv[].name, .controller.prdqsrcommonenv[].name' argo-workflows/values.yaml`.
- A sibling that sets a global name may be on the linter's exclusion list; do not copy that line.
- Apply to the `-rom-` or other variants of the same template as well.

**Example:**
```yaml
# Don't: add `- name: REDSHIFT_ENDPOINT` to a WorkflowTemplate; the global env sets it and the linter fails the pull request.
# Do:    set REDSHIFT_USERNAME, REDSHIFT_PASSWORD, REDSHIFT_PORT and REDSHIFT_DBNAME only.
```

---

### R-26: A generated SQL rewrite must prove it returns the same rows and values, or the view is excluded   [STRONG]

**Rule:** Code that proposes a rewritten view must show, before it writes any proposal, that the new view returns the same rows and the same values as the current one: (1) join cardinality for the exact join predicate that is removed or changed; (2) every replaced, `COALESCE`d or NULL-substituted column is equal under the actual join, compared NULL-safely; (3) every check runs before the output is written and cannot be skipped by a user override. If a check cannot run or fails, exclude the view (fail closed). Never weaken a check to pass review.

**Why:** Column-shape and `LIMIT 0` checks pass while rows or values change. PR 34115 comments: a multi-row `_tts` match reduces row count (4640314583); replacing `COALESCE(tts.plat_batch_id, src.plat_batch_id)` changes the batch when IDs differ or the source is NULL (4661131237); NULL business-control columns lose populated values, and the scan that looks for them runs after the files are written (4661131271); an `include_views` override of `JOIN_CONDITION` bypasses a uniqueness check that covers only `plat_id` (4661131308). The first fix (`R6`, 2026-11-23) checked `plat_id` uniqueness only, which the last comment showed is not enough.

**How to apply:**
- Make the override codes of a safety check non-overridable, or mark the view unverified, when the check does not cover the actual predicate.
- Compare original and replacement expressions under the real join with `IS NOT DISTINCT FROM`, and count mismatches; zero is required.
- Move any "is the value populated" scan before file generation and make it mandatory.
- If proving equivalence needs a business decision (which rows may be dropped), ask the user.

**Example:**
```sql
-- Do: the replacement is proven equal under the actual join before the view is proposed.
SELECT COUNT(*) FROM src s LEFT JOIN tts t ON s.plat_lineageid::text = t.plat_id::text
WHERE COALESCE(t.plat_batch_id, s.plat_batch_id) IS DISTINCT FROM s.plat_batch_id;   -- must be 0
```

---

### R-27: The regular linter outranks Copilot review comments   [CRITICAL]

**Rule:** A regular linter error (the `everest-bot-lint` run of `lint_bitbucket.sh`, or the skill's blocking findings) is a blocker and must be fixed. A Copilot pull-request review comment is a recommendation, not a blocker. When a Copilot suggestion would cause or keep a regular linter error, do not apply it: the linter wins. Tell the user which comment was left out and the linter message that decided it.

**Why:** The two checks are independent, and Copilot does not know the repository's linter rules. PR 34115, 2026-11-23: Copilot asked for `REDSHIFT_ENDPOINT` in the WorkflowTemplate (comment 4661131336); the real linter then failed with "global env name redefined in wftemplate REDSHIFT_ENDPOINT ... (fix: remove it, the global env already defines this name)". The user's instruction: "Copilot suggestions are not blockers... if Copilot and Regular linter has conflict regular linter shall win."

**How to apply:**
- Order of work: make the regular linter clean first (R-21 scope, `linter-check/README.md` loop), then work through Copilot comments and apply those that do not conflict.
- Before applying a Copilot suggestion that adds or changes an environment variable, an image, a template name or a value, check it against the linter's rules (for global env names, R-25). The skill does not run every real linter check (`linter-check/README.md`, "Not verified or not covered"), so a skill `PASSED` does not prove the suggestion is safe.
- A Copilot comment that is not a linter conflict is still worth applying when it is a real defect (rows or values lost, injection, missing SSL). Do not drop it only because it is "not a blocker"; drop it only for a linter conflict or a reason you give the user.
- Never weaken a safety check to satisfy either checker (R-26).
- If the real linter and a Copilot comment disagree and you cannot tell which is right, ask the user.

**Example:**
```text
Copilot: "Inject REDSHIFT_ENDPOINT from .Values.endpoint.redshift."
Linter:  ERRORHERE global env name redefined in wftemplate REDSHIFT_ENDPOINT
Action:  remove the variable; report "Copilot 4661131336 not applied: the linter rejects a redefined global env."
```

---

### R-28: Structure the top comment of a script or code file by mode, with syntax and an example   [STRONG]

**Rule:** For a non-trivial script or code file with more than one mode or command, the top comment (Python module docstring, or the language's block comment) starts with a one-line purpose. It then has one clearly headed section per mode or command. Inside a section, each step (for example PACK and UNPACK, or INPUT and OUTPUT) has `Syntax:`, `Example:` and `Result:` lines. Like R-12 and R-19, this is an exception to R-02 (default no comments). Follow R-12 for what a module docstring must cover and R-16 for the comment form. A single-purpose script needs only the purpose line and one example.

**Why:** A reader opens the top comment before anything else. When two actions share one paragraph, they cannot tell which command does what, and options that appear only in `--help` are missed. On 2026-12-09 the `pack_unpack.py` docstring mixed pack and apply lines and had no `--verify-only` example until the user asked for the rewrite.

**How to apply:**
- Order: purpose line, one section per mode, then a final "Good to know" section for facts that hold in every mode (encoding, checks, requirements).
- Name each mode with a stable label and use the same label in the code, README and tests (search the code, README and tests for the old label before renaming it).
- Give every option an `Example:` in the top comment, or leave it out of the top comment. Put argument-order warnings next to the syntax they apply to.
- Keep the examples in step with the usage text the script prints for `-h` or `--help`; change both together.
- Real paths and real commands in examples; plain ASCII, no emojis (R-01).
- For a script under `/cmd/`, the R-19 `# Commands used:` block goes after these sections, before the code.
- Do not describe internals here; a reader who wants them reads the code or the design doc.

**Example:**
```text
Do:
    """One-line purpose.

    Mode A - full pack of one folder
    PACK
        Syntax:   python3 tool.py <folder>
        Example:  python3 tool.py /cmd/git-cmd
        Result:   ./git-cmd.pack
    UNPACK
        Syntax:   python3 tool.py <part>
        Example:  python3 tool.py git-cmd.pack-1
        Result:   ./git-cmd/
    """
Don't: one paragraph that mixes pack and apply commands, with options such as --verify-only
       described only in --help.
```

---

## Deprecated

_(none yet)_