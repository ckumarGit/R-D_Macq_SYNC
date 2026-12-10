# Tool usage rules — always-follow-rules

Rules for Read / Write / Edit / Bash / Agent / other tool calls. Read this before any non-trivial tool invocation.

---

### R-01: Size-precheck before every Read   [CRITICAL]

**Rule:** Before invoking the Read tool on any file you don't already know the size of, run a size precheck first. Branch on size.

**Why:** A single unbounded read on a medium-or-larger file is a stuck-session pattern.

**How to apply:** Small files can be read in one call. Medium files should be chunked. Large files should be sampled by head, tail, and targeted windows.

---

### R-02: Never put multi-KB content in consecutive Bash heredocs   [CRITICAL]

**Rule:** Do not use `cat <<EOF` style Bash heredocs to embed payloads larger than 2 KB. Do not chain consecutive large heredocs.

**Why:** Bash heredocs embed the payload inside the command string and can trigger API retry loops.

**How to apply:** Use the write tool for the first chunk and the edit tool for subsequent chunks.

---

### R-03: Skip `*.superseded-*.md` and `*.stale-*.md` by default   [STRONG]

**Rule:** Historical archive files matching those patterns are listed for awareness only. Do not read them unless the current step genuinely needs the content.

**Why:** They increase read load and the chance of hitting flaky API behavior.

---

### R-04: Use the dedicated tool over Bash for the same operation   [STRONG]

**Rule:** When a dedicated tool exists, use it instead of Bash.

**Why:** Dedicated tools have better UX, clearer diffs, and fewer shell-quoting problems.

---

### R-05: On API-error response, do NOT re-invoke with the same params   [STRONG]

**Rule:** When a tool returns an API-style error, stop. Do not immediately retry with the same parameters.

**Why:** Re-issuing the same call often repeats the same failure.

**How to apply:** Surface the failure and offer a smaller-chunk fallback or a narrower operation.

---

### R-06: Run the linter after every completed task, not only at the final gate   [STRONG]

**Rule:** For multi-task builds, run the linter after each task's tests go green.

**Why:** End-only lint runs create unnecessary fix cycles and can break earlier-green tests.

**Scope:** Applies when the linter is required by the work category (Step 0 in `coding-practices/INDEX.md`). Local scripts are exempt.

---

### R-07: Choose the leanest approach that still meets every requirement   [STRONG]

**Rule:** For every task, use existing knowledge and the applicable repository guidance to pick an approach that meets the user's requirements with the least work, tool calls, time and cost. Never trade away an explicit requirement, correctness, required validation, security, or the linter and coding standards that apply.

**Why:** Broad searches, repeated reads and checks the task does not need cost time and money. Skipping a required check to save them costs more later.

**How to apply:**
- Before starting, list the requirements and constraints. Then investigate in a focused way, reuse established patterns and verified knowledge, and run only the checks the task's validation requirements call for.
- Apply linter rules only to the code categories that require a linter. Take the category from `coding-practices/INDEX.md` Step 0 and run the linter as `R-06` says. Do not apply linter requirements to a category that is exempt. Every other point of this rule applies to every category.
- Say plainly what could not be verified.
- Instructions of higher priority and the user's specific requirements win. If guidance conflicts or the category is unclear, follow the existing escalation rule (Step 0 category 4) or ask the user before going on.

**Example:** A local one-off script (category 1) is checked by running it once and no linter is run. A ConfigMap change for `cgmde.everest-helm-apps` (category 3) still gets the full linter check, because the requirement beats the saving.


---

### R-08: Run Redshift SELECT queries on evn, evt and evp only through local-superset.py   [CRITICAL]

**Rule:** To run any SELECT on evn, evt or evp, use `/workspace/git.test_fw_support/_NoSync/CK_Tools/local-superset/local-superset.py` (read its `README.md` first). Set the password with `. .../local-superset/.env` once per session, or when `REDSHIFT_PASSWORD` is not set. Never print it. Do not open a Redshift connection any other way.

**Why:** The script checks every statement before connecting and rejects DDL, DML and multiple statements. The connection itself is not read only, so that check is the only protection.

**How to apply:** For one query use `user-query.sql`. For several, load the script with `importlib` and call `validate_query`, then `run_query`. Details, access findings and the guard tests: `common-knowledge/infra/redshift-select-access.md`.

---

### R-09: Probe scripts never send SQL that validate_query rejects   [CRITICAL]

**Rule:** Every statement sent to a database goes through `validate_query` of `local-superset.py` first, including statements in probe, test and one-off scripts. Never send SQL that it rejects. Test error paths with a SELECT that fails, such as an unknown column.

**Why:** On 2026-12-08 a probe script called the Superset API directly, skipped `validate_query`, and sent `INSERT INTO x VALUES (1)` to evn Aurora. It failed only because table `x` did not exist. The Superset database for evn Aurora does not block DML itself, so `validate_query` is the only protection, on both engines.

**How to apply:** Applies to Redshift and PostgreSQL and to every script that talks to a database, even a throwaway probe. Load `local-superset.py` with `importlib` and call `validate_query` before any HTTP or connection call.

**Example:** Wrong: use `INSERT INTO x VALUES (1)` to test an error path. Right: `SELECT no_such_column FROM pg_class LIMIT 1`.

---

### R-10: Argo calls default to evn and namespace auth   [STRONG]

**Rule:** When the user names no environment or no namespace for an Argo call (list, status, logs), use environment `evn` and namespace `auth`, and say in the answer that these defaults were used. Do not ask. A name given by the user overrides the default. EVP stays refused.

**Why:** On 2026-12-09 the user asked to list live workflows and confirmed "evn auth" after being asked; the user wants those two values used without asking. The start-check script already defaults `--env` to evn (`chai-start-checks.py:373`); its namespace is the constant `ARGO_NAMESPACE = "auth"` (`:57`), with no option.

**Servers (built into `chai-start-checks.py` `ARGO_SERVERS`):** evn `https://argowf.evn.dataeks.syd.quasar.non.s1.macquarie.com`; evt `https://argowf.evt.dataeks.syd.quasar.s1.macquarie.com` (verified 2026-12-09: live list in `auth` answered). The evt host with `non.s1` was tried first and failed: no stored token was accepted and `regenerate_token` aborted. Do not ask the user for these URLs. evp URL given by the user on 2026-12-09, not tried: `https://argowf.evp.dataeks.syd.quasar.s1.macquarie.com`; it is not in `ARGO_SERVERS`, and evp stays refused for the start checks and for defaults (`chai-start-checks.py:312`).

**How to apply:** For the default case use `chai-start-checks.py` (`--workflow NAME` for one workflow). For another namespace the script cannot help; use a one-off read-only call through the locked `download_artifacts.py` helper, and keep the throwaway script outside the repo.

---

## Deprecated

_(none yet)_