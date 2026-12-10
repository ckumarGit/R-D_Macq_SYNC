# Goal Work v1.3 Architecture

```mermaid
flowchart TD
    A[Gather requirements] --> B{Approve requirements}
    B -->|Approved| C[Create final design]
    C --> D{Approve design}
    D -->|Approved| E[Build and test]
    E --> F{Approve product}
    F -->|Approved| G[Run user testing]
    G -.->|Feedback| A

    classDef action fill:#e8f1fb,stroke:#315b7d,color:#102a43
    classDef gate fill:#fff4d6,stroke:#8a6414,color:#3d2c00
    class A,C,E,G action
    class B,D,F gate
```

The shared goal-work guidance owns phase routing, architecture requirements, and locks. The skill retains the canonical ledgers and progressive design files. The requesting agent performs deterministic routing, archival, validation, and lock recording; LDA independently reviews Phases 1 and 2 plus both Phase 3 gates; the user signs off Phases 2 and 4.

```mermaid
flowchart LR
    R[Requirements] --> C[Coverage and component map]
    C --> D[Component contracts]
    D --> T[Tests defined first]
    T --> I[Incremental implementation]
    I --> V[Contract and integration validation]

    X[Clock, randomness, network, DB, filesystem, state] --> B[Explicit boundaries]
    B --> T
    B --> I
```

Large products are decomposed into cohesive components only where boundaries improve responsibility, testability, or maintainability. Each component defines inputs, outputs, validation, errors, dependencies, effects, state assumptions, and a stable published contract. Internal changes remain transparent to consumers while that contract is unchanged.

Executable components define unit tests before production code and boundary tests before integration changes. Documentation, configuration, and guidance products define applicable structural and consistency checks before edits. Deterministic core behavior uses explicit inputs and controlled dependency state; external and mutable effects remain behind explicit interfaces.

All LDA gates reuse one agent-owned session. New goals use v1.3, while existing goals keep their recorded supported version and unmarked existing goals remain on v1.1 unless explicitly migrated. UAT feedback preserves the current product and approvals, then opens a new Phase 1 iteration.