# code-review flow

```mermaid
flowchart TD
    A[User asks for review] --> B[Pick smallest anchor]
    B --> C[Load common-knowledge rules]
    C --> D[Build consolidated checklist for this target]
    D --> E[Read local code path]
    E --> F[Run natural review checks]
    F --> G[Do quick definition to usage pass for all file definitions]
    G --> H[Check caller test or validation]
    H --> I{Finding found?}
    I -->|Yes| J[Write findings by severity]
    I -->|No| K[Report no findings and residual risk]
    J --> L[Stop without fixing unless asked]
    K --> L
```

Purpose: keep the skill anchored on local evidence, executable checks, and findings-first output.

## Historic CLI evidence

The findings report is the review result. A durable `cli.md` is the historic evidence ledger. Append one iteration record per material step, with subpoints for the request, query or command structure, outputs, exact errors, recoveries, conclusions, unresolved gaps, and user-facing updates. Archive the current ledger before editing it, retain its iteration format, and append the next record. Never rewrite it into a status-only summary or move its evidence into chat.

## Natural review checks

The skill should naturally check these areas during a normal review:

- correctness of the local logic
- regression risk in nearby callers or downstream behavior
- hidden failures and misleading success paths
- unsafe SQL, shell, or external-call patterns
- dead code and unreachable branches
- written-but-unused methods, helpers, locals, and assignments proven by definition to usage checks
- dead parameters and unused inputs that confuse the interface
- missing tests for changed behavior
- comments that do not help, are stale, or no longer match the code

## Rule-loading step

Before the review starts, load the common knowledge tree at:

- `/workspace/git.test_fw_support/.github/common-knowledge/`

At minimum, use:

- `/workspace/git.test_fw_support/.github/common-knowledge/always-follow-rules/communication.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/INDEX.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/must-follow-rules.md`
- `/workspace/git.test_fw_support/.github/common-knowledge/coding-practices/coding-standards.md`

Then prepare one consolidated checklist for the current review target and judge the code against that list instead of reviewing from memory.