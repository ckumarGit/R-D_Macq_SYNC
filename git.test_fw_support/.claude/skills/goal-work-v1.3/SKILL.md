---
name: goal-work
description: "[v1.3] Run versioned goal work through locked requirements, architecture-led design, test-first implementation, and acceptance phases."
version: 1.3
author: Chai
status: incubating
---

# Goal Work v1.3

Use this skill for a long-running goal that needs durable facts, user decisions, CLI history, design review, and controlled handoff to implementation.

Before acting, load `/workspace/git.test_fw_support/.github/common-knowledge/goal-work/README.md`. It is canonical for lifecycle routing, phase outputs, locks, migration, and UAT restart behavior.

## User intent

Preserve the user's aim verbatim in the goal record. For this skill, the initiating intent is:

> "so we need a new skill called 'goal-work' to record the workig model of having the general rule says agent session files belong under `/workspace/test_workdir/<agent>-session-files/` how each file cli, goal and decisions are structured and what are there purpuse and in addition to that what are desing file requriement and when it should be created and when it is too early to create and worth waiting to create and get all requirements and the learnings and decision from user."

Do not silently clean up or reinterpret intent. Clarify ambiguity with one question at a time.

## Scope and relationship to other skills

- Use `goal-work` for durable goal tracking, design readiness, and review coordination.
- Use `investigation` for evidence-based root-cause work that requires its own QA sub-agent and verification gate.
- Use brainstorming rules for open design questions and alternatives.
- Use a code-review skill only for code or design findings review; it does not replace this goal ledger.

## Lifecycle routing

- New goals record lifecycle version `1.3` in `goal.md` and use this skill.
- Existing goals use their recorded supported lifecycle version.
- Existing unmarked goals stay on v1.1 unless `decisions.md` records explicit user approval to migrate to v1.3.
- Closed goals are not migrated retroactively.

## Phase locks

| Phase | Required output | Lock evidence |
| --- | --- | --- |
| 1. Requirements | Verbatim intent, scope, non-goals, requirements, constraints, evidence, open questions, and Definition of Done | Exact LDA `APPROVED`; no user sign-off |
| 2. Design | Approved overview, requirement-to-component coverage matrix, explicit component contracts, and necessary detail files | Exact LDA `APPROVED`, local validation, and explicit user sign-off |
| 3. Implementation and Testing | LDA-approved test-first plan, tested versioned product, and validation evidence | Exact LDA `APPROVED` for the plan before execution, then exact LDA `APPROVED` for the finished product; no user sign-off |
| 4. User Acceptance Testing | User acceptance result against the tested product | Explicit user sign-off |

Never enter a phase until the previous phase is locked. The requesting agent records locks in `goal.md` and evidence in `cli.md`; LDA does not edit or self-record locks.

## Session layout

Use the active agent root:

```text
/workspace/test_workdir/<agent>-session-files/
└── goal-<slug>/
    ├── cli.md
    ├── goal.md
    ├── decisions.md
    ├── archive/
    └── design/
        ├── 00-overview.md
        ├── 01-coverage.md
        ├── 02-<detail>.md
        └── archive/
```

The agent root is selected by the workspace instructions. For example, `chai` uses `/workspace/test_workdir/chai-session-files/`.

Each `goal-*` directory has exactly three canonical tracking files. Design artifacts, coverage matrices, and review-loop records belong in that goal's `design/` directory; do not mix them into the three canonical ledger files or a separate plans tree.

Before updating an existing canonical file:

1. Copy it to that goal directory's `archive/` with the next `_v<number>.md` suffix.
2. Edit the canonical file in place.
3. Preserve prior iterations; never replace history with a summary.

Never use the agent-root archive for a goal-specific file.

## Design directory

Create the design directory only when the design-readiness gate allows a draft. Do not create empty design scaffolding while the goal is still discovering its scope or controlling facts.

The entry point is always:

```text
/workspace/test_workdir/<agent>-session-files/goal-<slug>/design/00-overview.md
```

Users should be able to open that file first and understand the complete top-level flow without reading the detail files.

### Design file sequence

- `00-overview.md`: status, verbatim intent, goal, scope, non-goals, top-down Mermaid flow, major branches, outputs, open conditions, and links to detail files.
- `01-coverage.md`: requirements and decision coverage matrix for non-trivial designs.
- `02-<detail>.md`, `03-<detail>.md`, and so on: one meaningful branch, subsystem, decision, or evidence area per file.
- `design/archive/`: replaced versions of design files, using the next `_v<number>.md` suffix.

Use a detail file when the branch has its own inputs, decisions, failure behavior, evidence, or review findings. Keep a small branch in the overview or in one detail file; do not create files only to satisfy a numbering pattern. A detail file may contain a subdiagram followed by the minimum prose needed to interpret it.

The overview must link down to each detail file, and each detail file must link back to the overview. Use progressive disclosure: one readable overview, then focused details. Do not create one giant diagram or duplicate the same flow in every file.

Before replacing a design file, copy it to `design/archive/`. Keep the design status explicit in every current file: `draft`, `under review`, `approved`, or `blocked`.

## Canonical files

### `cli.md`: evidence history

`cli.md` is append-only chronological history. It records how the work was learned, not just the current status.

Each iteration records, in order:

- request or question;
- exact commands, tool calls, query structure, and file paths;
- result, relevant output, and exact errors;
- recovery or retry pattern and exact recovery command;
- learned fact, rejected hypothesis, unsupported assumption, or unresolved gap;
- user-facing update when one was needed.

Keep failed commands, authentication failures, missing data, and tool limitations. They explain why later decisions are trustworthy. Do not rewrite earlier iterations.

### `goal.md`: current validated state

`goal.md` contains only the latest validated, fact-checked outcome:

- the user's verbatim intent;
- scope and non-goals;
- validated facts and evidence references;
- current requirements and unresolved learning gaps;
- current readiness state.

Do not use it as a chronological journal. Remove or revise stale claims when new evidence changes them. Never promote an assumption, hypothesis, or unverified agent suggestion to a validated fact.

Before removing or revising any claim, copy the current file to `archive/` with the next `_v<number>.md` suffix.

### `decisions.md`: explicit agreements

`decisions.md` contains explicit user agreements and their effective rules:

- record the user's decision, not an inferred preference;
- state which older decision it supersedes when applicable;
- keep unresolved questions out of the decisions list;
- do not change it merely because Claude, the agent, or a tool suggested something;
- update shared operational guidance only after long-agent review and explicit user approval.

## Design readiness

Do not create a final design file merely because a goal exists. First collect the user's intent, requirements, validated facts, relevant learnings, and explicit decisions.

### Too early to create a design

Wait when any of these is true:

- the user has not yet stated the desired behavior or scope;
- the controlling workflow, data source, or existing implementation is unknown;
- a requirement is still being discovered and would change the architecture;
- a proposed behavior is based on an unverified assumption;
- the user has not made a decision where alternatives materially change the design.

Use `cli.md` and `goal.md` to capture learning first. Ask one blocking question at a time.

### Design draft may be created

Create a clearly marked draft when:

- the user explicitly asks for a design or says a first KISS draft is useful;
- the goal and scope are concrete enough to draw the main flow;
- known facts and unknowns can be separated;
- the draft can name its preconditions and unresolved gaps without inventing behavior.

A draft is a review artifact, not an implementation authorization.

### Design file requirements

Every non-trivial `design/00-overview.md` must include:

- status: `draft`, `under review`, `approved`, or `blocked`;
- the user's verbatim intent;
- goal, scope, and non-goals;
- validated inputs, outputs, states, errors, recovery, and evidence references;
- deterministic versus LLM ownership;
- approval gates; security gates where applicable;
- a small Mermaid overview when sequence or branching matters;
- unresolved conditions and what evidence or decision closes each one;
- review rounds, finding dispositions, and approval record.

Every non-trivial design must include `design/01-coverage.md`. Every detail design file must include its scope, the requirement or decision it explains, evidence references, and a link to its parent overview. If a detail is not needed yet, record the gap in `goal.md` or `cli.md` instead of creating a speculative file.

### Architecture and component contracts

Follow established project and domain architecture standards. Decompose a large product into cohesive logical subsystems, packages, modules, classes, methods, or functions only where doing so improves responsibility boundaries, testability, or maintainability.

Keep the design simple:

- follow existing project patterns;
- avoid speculative layers, one-use abstractions, unnecessary classes, and fragmentation;
- give each component one clear responsibility;
- extend `design/01-coverage.md` with component/module ownership instead of creating a separate coverage artifact;
- create a detail file only when a component has meaningful independent inputs, outputs, state, errors, dependencies, recovery, or review findings.

For each designed component, define:

- inputs and outputs;
- validation and error behavior;
- dependencies and side effects;
- state assumptions;
- published contract and change boundary.

Consumers depend on published contracts. Internal corrections or enhancements must not require consumer changes while that contract remains stable. A contract change requires explicit impact analysis and boundary integration tests.

For the same explicit inputs and controlled dependency state, deterministic core logic must produce consistent outputs. Isolate clocks, randomness, network, database, filesystem, and mutable state behind explicit interfaces and test them with controlled substitutes.

For documentation-, configuration-, or guidance-only products, apply the same cohesion, contract, dependency, and change-isolation analysis to logical files, sections, schemas, links, and routing interfaces where relevant. Define applicable structural or consistency checks before editing rather than inventing non-executable unit tests.

Do not begin implementation from `draft` or `under review`. A design becomes `approved` only after the long-agent review loop reaches approval and the user explicitly signs off.

## LDA review loop

Use `/cmd/startclaudelongdelegation` and the same agent-owned session id for Phase 1, Phase 2, and both Phase 3 gates. Replace it only when active delegation rules permit and record the replacement before use.

### Prepare

1. Read `design/00-overview.md`, its linked detail files, `goal.md`, `decisions.md`, and the relevant `cli.md` history.
2. Build a matrix with one row per requirement and decision: `covered`, `partial`, `missing`, or `contradicted`.
3. Record concrete evidence, assumptions, open questions, and the proposed revision.
4. Read [huddle-lessons.md](/workspace/git.test_fw_support/.github/common-knowledge/claude-delegation/huddle-lessons.md) and [driftcatcher.md](/workspace/git.test_fw_support/.github/common-knowledge/claude-delegation/driftcatcher.md) before launching or resuming Claude.

### Ask Claude

Ask Claude to return only `APPROVED` or concrete findings. Require every finding to include:

- severity;
- exact design section or matrix row;
- requirement or decision affected;
- why the design is unsafe or incomplete;
- an exact proposed fix or evidence needed.

Tell Claude not to invent missing evidence and to classify evidence gaps as preconditions when that is the correct result.

### Process every finding

After each round, classify each comment as:

- `actionable fix`;
- `observed drift`;
- `environment blocker`;
- `suggestion only`.

Then do one of the following for every comment:

- apply the fix to the design and record the change;
- reject it with concrete evidence and a reason;
- defer it as a named precondition with an owner and validation step;
- record it as suggestion-only with the reason it does not affect correctness.

Never silently ignore, drop, or merge away a finding. For every rejected or deferred finding, send Claude the exact comment, the evidence-based reason, and ask whether that reason is valid. Resume the same session with the revised design and all dispositions.

### Approval gate

Do not update `decisions.md`, shared guidance, or implementation files while any actionable finding is unresolved. Continue the loop until Claude returns `APPROVED` or the budget-stop rule applies.

If the budget is exhausted, stop and report completed work, unresolved findings, drift or blockers, and the exact resume prompt. Never start a fresh session or extend the budget automatically.

After Claude approval, apply the current phase's lock contract:

1. Run the required local validation and record it in `cli.md`.
2. For Phase 1, record the lock; no user sign-off is required.
3. For Phase 2, present the approved design and remaining preconditions, then archive and update `decisions.md` only after explicit user sign-off.
4. For the first Phase 3 gate, record plan approval before implementation starts.
5. For the second Phase 3 gate, record finished-product approval and lock Phase 3; no user sign-off is required.

Phase 4 has no LDA gate. Archive and update `decisions.md` after explicit user sign-off, or preserve the current version and restart at Phase 1 when feedback is received.

## Determinism and evidence

- Prefer existing scripts, CLI commands, structured parsers, and verified queries over user-written Python or free-form LLM reasoning.
- Keep authentication, retries, token refresh, parsing, selection, and evidence references in deterministic code.
- Use the LLM to interpret or rank evidence only where deterministic rules cannot decide.
- Preserve exact inputs, outputs, errors, and recovery actions in `cli.md`.
- Never claim a hypothesis is confirmed without direct evidence.

## Test-first implementation

The Phase 3 implementation/testing plan must be written and receive exact LDA `APPROVED` before product edits begin.

- For each new or changed executable component, define unit tests before production implementation.
- Define contract and integration tests before changing interactions between components.
- Isolate external and stateful dependencies behind explicit interfaces and use controlled substitutes for deterministic tests.
- For documentation, configuration, and guidance products, define discriminating structural or consistency checks before edits and record the expected pre-change and post-change outcomes.
- Implement one component at a time, run its focused check immediately, and repair that component before widening scope.
- Preserve all test commands, results, failures, repairs, and limitations in `cli.md`.

## Completion checklist

- [ ] Lifecycle version and routing are explicit.
- [ ] User intent is recorded verbatim.
- [ ] Goal, decisions, and CLI history are current and archived correctly.
- [ ] Every requirement and decision has a coverage status.
- [ ] Every non-trivial requirement has a component/module owner in `design/01-coverage.md`.
- [ ] Each designed component has explicit inputs, outputs, validation, errors, dependencies, side effects, state assumptions, and a change boundary.
- [ ] Design status is explicit.
- [ ] All Claude findings have a recorded disposition and follow-up.
- [ ] Claude returned `APPROVED`, or the work is explicitly blocked by budget or evidence (see the Approval gate stop-and-report format).
- [ ] Local validation passed.
- [ ] Phase 2 user sign-off exists before implementation starts.
- [ ] Tests or applicable structural checks were defined before product implementation.
- [ ] Component and boundary checks cover deterministic behavior and contract interactions.
- [ ] Phase 3 plan and finished product each received exact LDA `APPROVED`.
- [ ] Phase 4 user sign-off exists, or feedback opened a preserved new Phase 1 iteration.