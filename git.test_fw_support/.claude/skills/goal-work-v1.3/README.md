# Goal Work v1.3

`goal-work` maintains a durable goal ledger and runs new goals through four locked phases: Requirements, Design, Implementation and Testing, and User Acceptance Testing.

It separates:

- `cli.md`: append-only evidence history;
- `goal.md`: latest validated facts;
- `decisions.md`: explicit user agreements;
- `design/00-overview.md`: top-down design entry point;
- `design/01-coverage.md`: requirements and decision coverage matrix;
- `design/02-*.md` onward: progressive detail files;
- `design/archive/`: replaced design revisions.

Phase 1 locks on LDA approval. Phase 2 locks on LDA approval plus user sign-off. Phase 3 requires LDA approval of both the plan and finished tested product. Phase 4 locks on user sign-off; feedback preserves history and restarts at Phase 1.

For non-trivial products, Phase 2 maps requirements to cohesive components and defines their inputs, outputs, validation, errors, dependencies, side effects, state, and stable change boundaries. Designs follow project architecture and KISS: decomposition must improve responsibility, testability, or maintainability rather than add speculative layers.

Phase 3 defines unit, contract, and integration tests before executable implementation. Documentation, configuration, and guidance products define applicable structural or consistency checks before edits. Deterministic core logic uses explicit inputs and controlled dependencies; clocks, randomness, network, database, filesystem, and mutable state remain behind explicit interfaces.

New goals use v1.3 after activation. Existing goals remain on their recorded supported version; unmarked existing goals remain on v1.1 unless the user explicitly approves migration. The shared source of truth is `.github/common-knowledge/goal-work/README.md`.