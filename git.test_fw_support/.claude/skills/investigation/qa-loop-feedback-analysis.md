# QA Loop Feedback — Skill Assessment

## Summary verdict

The skill has real strengths in evidence rigour and persistence, but it has meaningful structural gaps on every point the feedback raises about loop bounding. The QA sub-agent is continuous (consulted every finding cycle), has no pass limit, carries no bounded-retry contract, and the QA prompt does not distinguish between the four failure modes the feedback identifies. The RCA package also omits contradictory evidence and confidence level. These are not minor wording gaps; they are the exact conditions the feedback warns produce unbounded token-burning loops.

---

## Point-by-point assessment

### 1. QA loop bounding

**Classification**: GAP

**Evidence from SKILL.md**:

> "REJECT -> gather the demanded evidence in the same response (no stopping)"
> "If REJECT or DRILL, return to Phase 2"

**Gap detail**: There is no cap on REJECT cycles anywhere in the skill. The instruction "gather the demanded evidence in the same response (no stopping)" removes any natural break point. Phase 3 "If REJECT or DRILL, return to Phase 2" is unconditional — no maximum iteration count, no token budget, no escalation path when further evidence is unavailable. The QA prompt says "Default to REJECT unless every claim is backed by concrete, verifiable evidence" with no corresponding instruction to be bounded in how many times it can reject. The feedback's diagnosis applies verbatim: "QA prompt says 'be thorough' but not 'be bounded'."

---

### 2. Definition of "enough evidence"

**Classification**: PARTIAL

**Evidence from SKILL.md**:

> "No fixed iteration count; continue until termination conditions are met:
> (a) a concrete mechanism is identified with verifiable evidence, AND
> (b) the next 'Why' cannot be answered without leaving the system's scope"

**Gap detail**: Conditions (a) and (b) are termination conditions for the Why-drilling sub-loop only, not for the overall QA accept/reject loop. They describe when to stop asking "Why", not when the QA agent must accept a finding despite remaining uncertainty. There is no confidence rubric (equivalent to the feedback's Level 1 / Level 2 / Level 3 scale), no concept of "best-supported current RCA", and no rule that allows closure when further proof would require disproportionate work. The skill's evidence standards are binary (acceptable / unacceptable) with no middle tier permitting closure at Level 2 when Level 1 proof is unreachable.

---

### 3. QA failure-mode taxonomy

**Classification**: GAP

**Evidence from SKILL.md** — the full QA prompt template:

> "For each finding the Main agent presents, return ONLY this structure:
>   VERDICT: ACCEPT | REJECT | DRILL
>   REASON: <one sentence explaining the verdict>
>   DEMAND: <if REJECT or DRILL, the specific evidence/query/file you require>
>
> Default to REJECT unless every claim is backed by concrete, verifiable evidence
> (SQL + result, log line + path, Jira key, exit code, etc.). Watch for inconsistency
> across findings - you have memory of every prior verdict in this investigation."

**Gap detail**: The three-value verdict (ACCEPT / REJECT / DRILL) does not distinguish between the four failure modes the feedback identifies: insufficient evidence, evidence unavailable, hypothesis falsified, multiple plausible RCAs. All four map to REJECT. This means the main agent cannot tell whether it should keep searching, acknowledge a dead end, invalidate its hypothesis, or document competing explanations. A REJECT demanding impossible evidence loops forever; a REJECT because the hypothesis is falsified should instead trigger a root cause revision. The taxonomy is too coarse to support bounded behaviour.

---

### 4. Continuous vs final-only QA

**Classification**: GAP

**Evidence from SKILL.md**:

> "Send the finding to the QA sub-agent" (Phase 2, every finding cycle)
> "Final QA challenge — Send the proposed root cause to the QA sub-agent for one last verdict" (Phase 3)

**Gap detail**: QA participates in every finding cycle during Phase 2, then again at the final root cause in Phase 3. This is the continuous participation model the feedback explicitly warns against: "Let QA only challenge the final package, not participate continuously during exploration." The skill also adds a Phase 3 final challenge on top of per-finding challenges, so QA has two structural opportunities to force the main agent back into Phase 2 evidence gathering. The feedback's recommended pattern — "Exploration: main agent only / Final challenge: QA once / Optional repair: one bounded retry / Then stop" — is the opposite of what the skill implements.

---

### 5. RCA package completeness (contradictory evidence, confidence, open gaps)

**Classification**: GAP

**Evidence from SKILL.md**:

> "`python .claude/skills/investigation/investigation.py rootcause <name> \"<trigger>\" \"<mechanism>\" \"<why_not_symptom>\" \"<remediation>\"`"

**Gap detail**: The `rootcause` command takes four fields: trigger, mechanism, why_not_symptom, remediation. It does not have a `contradictory_evidence_considered` field, a `confidence_level` field, or an `open_gaps` field. The feedback states a well-formed RCA package must contain all three. Without a confidence level, the QA agent has no basis to apply a tiered acceptance rubric. Without an open_gaps field, residual uncertainty is not surfaced to the user. Without contradictory_evidence_considered, the QA agent cannot verify that alternative hypotheses were addressed — it can only keep demanding them, which feeds the loop.

---

### 6. Single-pass final QA with bounded retry

**Classification**: GAP

**Evidence from SKILL.md**:

> "Final QA challenge — Send the proposed root cause to the QA sub-agent for one last verdict — Persist via qa-verdict — If REJECT or DRILL, return to Phase 2"

**Gap detail**: The Phase 3 instruction says "one last verdict" but then makes the consequence of REJECT unconditional: "return to Phase 2." There is no limit on how many times Phase 3 can be re-entered after a Phase 2 loop. The skill describes the final challenge as "one last verdict" but does not enforce that as a hard stop. The feedback's contract — QA once, then one bounded retry specifying at most 1–3 checks and an explicit acceptance criteria, then stop with confidence + residual uncertainty — has no equivalent in the skill. The Forbidden table entry "Stopping after a QA REJECT verdict" reinforces that REJECT is always acted on with no ceiling.

---

### 7. Guidance on separate QA vs self-QA

**Classification**: GAP

**Evidence from SKILL.md**: Not present.

**Gap detail**: The skill mandates a separate QA sub-agent unconditionally:

> "Skipping the QA sub-agent because 'the question is simple'" is listed in the Forbidden column.

There is no guidance on when a separate QA agent is genuinely warranted (high-risk production incident, security-sensitive, noisy logs prone to false positives) versus when main-agent self-QA would be cheaper and sufficient (repetitive log triage, small investigation surface, known failure classes). The feedback argues this is a situational tradeoff, not a universal rule. The skill's blanket prohibition on skipping QA means it pays the cost of separate-agent independence even in cases where the overhead is not justified.

---

## Recommended changes

- **QA prompt — add a pass limit**: Add a line to the QA prompt template: "You may reject a finding at most 2 times. On the third presentation of the same finding, you must classify it as ACCEPT (with caveats noted in REASON) or FALSIFIED — not REJECT." This sets the bounded-retry contract at the prompt level.

- **QA prompt — add failure-mode taxonomy**: Replace the binary ACCEPT / REJECT / DRILL verdict set with five values: `ACCEPT`, `ACCEPT_WITH_CAVEATS`, `REJECT_RETRY` (more evidence is obtainable), `REJECT_UNAVAILABLE` (further evidence would require disproportionate work — accept at Level 2), `FALSIFIED` (evidence contradicts the hypothesis). Update the DEMAND field to be mandatory only for REJECT_RETRY.

- **QA prompt — add acceptance rubric**: Add the three-level rubric to the QA prompt so the agent knows what "enough" means: Level 1 = proven by direct log/config/code evidence; Level 2 = strongly supported with one documented gap; Level 3 = plausible but competing explanations remain. Instruct QA to accept at Level 2 for operational investigations unless the task is flagged as requiring proof beyond reasonable doubt.

- **`rootcause` command — add three fields**: Extend the command signature to include `contradictory_evidence_considered`, `confidence_level` (L1/L2/L3), and `open_gaps`. Update the verification gate to require these fields to be non-empty.

- **Phase 3 final QA — enforce single-pass with one bounded retry**: Change "If REJECT or DRILL, return to Phase 2" to: "If REJECT_RETRY, perform only the demanded checks (maximum 3, as specified by QA) and resubmit once. If the second verdict is still REJECT_RETRY or REJECT_UNAVAILABLE, record confidence_level and open_gaps and proceed to Phase 4 without further QA cycles." Remove the unconditional loop-back.

- **Phase 2 — move QA to final package only (or at minimum reduce frequency)**: Change per-finding QA to a per-hypothesis checkpoint rather than per-tool-call. The main agent should accumulate evidence for one hypothesis, then send the complete finding set to QA once. This aligns with the feedback's "Exploration: main agent only" pattern and reduces QA round-trips by one order of magnitude.

- **Add situational guidance section**: Add a short section (alongside Forbidden / Required) titled "When to use a separate QA agent" that maps to the feedback's criteria: use separate QA for high-risk production incidents, security/compliance-sensitive findings, noisy logs prone to false positives, or when the main agent already has a strong hypothesis and anchoring risk is high. For repetitive log triage, small investigation surface, or known failure classes, note that main-agent self-QA is acceptable and the QA sub-agent spawn step may be skipped — removing it from the Forbidden list as an unconditional rule.

- **Forbidden table — update the REJECT entry**: Change "Stopping after a QA REJECT verdict" to "Stopping after a QA REJECT_RETRY verdict without performing the demanded checks." This preserves the intent (do not ignore a valid REJECT) while permitting closure under REJECT_UNAVAILABLE after the bounded retry.
