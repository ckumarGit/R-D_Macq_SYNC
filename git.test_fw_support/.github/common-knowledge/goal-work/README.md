# Goal-Work Lifecycle

Use this lifecycle for work under `/oneDriveWorkDir/<agent>-session-files/goal-*/`.

## Route the Goal

- A new goal created after v1.3 activation uses lifecycle version `1.3` and records that version in `goal.md`.
- An existing goal continues on its recorded supported lifecycle version.
- An existing goal without a lifecycle-version marker remains on v1.1 unless `decisions.md` records explicit user approval to migrate it to v1.3.
- A closed goal is never migrated retroactively.

## Core Rule

Never enter a phase until the previous phase is locked. The requesting agent records every lock in `goal.md` and its evidence in `cli.md`. The Long Delegation Agent (LDA) reviews but never edits or self-records a lock.

| Phase | Required output | Lock evidence |
| --- | --- | --- |
| 1. Requirements | Verbatim intent, scope, non-goals, requirements, constraints, evidence, open questions, and Definition of Done | Exact LDA `APPROVED`; no user sign-off |
| 2. Design | Approved overview, requirement-to-component coverage matrix, explicit component contracts, and necessary detail files | Exact LDA `APPROVED`, local validation, and explicit user sign-off |
| 3. Implementation and Testing | LDA-approved test-first plan, tested versioned product, and validation evidence | Exact LDA `APPROVED` for the plan before execution, then exact LDA `APPROVED` for the finished product; no user sign-off |
| 4. User Acceptance Testing | User acceptance result against the tested product | Explicit user sign-off |

## LDA Review Loop

Use `/cmd/startclaudelongdelegation` and the same agent-owned session across Phase 1, Phase 2, and both Phase 3 gates. Replace a session only when the delegation rules permit it and record the replacement before use.

For every review:

1. Give LDA the current phase goal, the overall end goal, governing evidence, and exact review boundary.
2. Require only exact `APPROVED` or numbered findings with severity, file/section, affected requirement or decision, reason, and exact fix or evidence needed.
3. Classify every response as actionable fix, observed drift, environment blocker, or suggestion only.
4. Apply, reject with evidence, or defer as a named blocking precondition every finding.
5. Resume the same session until exact `APPROVED` or the budget-stop rule applies.

Authentication, tool, cancellation, and budget failures never count as approval.

## Sign-Off Recording

For Phase 2 and Phase 4, archive `decisions.md` first, record the user's explicit sign-off there, append supporting evidence to `cli.md`, then update the phase lock in `goal.md`. Phase 1 and Phase 3 do not require user sign-off.

## Architecture and Component Contracts

Phase 2 follows established project and domain architecture standards. For non-trivial products:

- decompose large systems into cohesive logical subsystems, packages, modules, classes, methods, or functions only when the boundary improves responsibility, testability, or maintainability;
- follow existing project patterns and KISS; avoid speculative layers, one-use abstractions, unnecessary classes, and fragmentation;
- extend the existing `design/01-coverage.md` matrix with component/module ownership instead of creating another coverage artifact;
- give every component one responsibility and define its inputs, outputs, validation, errors, dependencies, side effects, state assumptions, published contract, and change boundary;
- add a detail design only when a component has meaningful independent inputs, outputs, state, errors, dependencies, recovery, or review findings.

Consumers depend on published contracts. Internal correction or enhancement within a component must remain transparent to consumers while its contract is unchanged. Contract changes require explicit impact analysis and boundary integration tests.

For the same explicit inputs and controlled dependency state, deterministic core logic must produce consistent outputs. Isolate clocks, randomness, network, database, filesystem, and mutable state behind explicit interfaces and test them with controlled substitutes.

For documentation-, configuration-, or guidance-only products, apply the same cohesion, contract, dependency, and change-isolation analysis to logical files, sections, schemas, links, and routing interfaces where relevant. Define applicable structural or consistency checks before editing instead of inventing non-executable unit tests.

## Test-First Implementation

The Phase 3 implementation/testing plan must define validation before product edits and receive exact LDA `APPROVED` before implementation starts.

- Define unit tests before production implementation for every new or changed executable component.
- Define contract and integration tests before changing component interactions.
- Use controlled substitutes for isolated external and stateful dependencies.
- For documentation, configuration, and guidance products, define discriminating pre-change and expected post-change structural or consistency checks before editing.
- Implement and validate one component at a time; repair a failing component and rerun its focused check before widening scope.
- Record test commands, results, failures, repairs, and limitations in `cli.md`.

## UAT Feedback

If the user provides feedback instead of Phase 4 sign-off:

1. Preserve the current product version, phase approvals, design, decisions, and evidence.
2. Before archiving, show the user the exact canonical files to be copied and each destination archive path, then wait for explicit approval. Do not create the backups or change those files before approval; if approval is declined, leave them unchanged.
3. After approval, archive every canonical file before changing it.
4. Open a new lifecycle iteration at Phase 1 and record the feedback as new requirement evidence.
5. Do not rewrite prior approvals or delete produced versions.

## Retained Goal-Work Rules

Use `goal-work-v1.3` for canonical ledger structure, goal-local archives, design readiness, progressive disclosure, architecture contracts, test-first delivery, determinism, evidence, finding disposition, and phase checklists. Existing goals continue using their recorded supported version until explicitly migrated; unmarked existing goals remain on v1.1.
