# chai-uplift architecture

Key point: six phases (0 to 5), with gates after 0, 1, 2 and 5. The drift script runs first and writes nothing; one Author builds; one cold Critic reviews; the main agent fixes and verifies. No second Critic.

## Overview

```mermaid
flowchart TD
    A[Check drift] --> B[Read and analyse]
    B --> C[Present design]
    C --> D{Accept all?}
    D -->|changes| C
    D -->|accept| E[Run Author]
    E --> F[Run Critic]
    F --> G[Fix and verify]
    G --> H[Report result]
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef review fill:#f1ecfb,stroke:#674ea7,color:#24143d
    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    class A,H start
    class B,C,E,G action
    class D decision
    class F review
```

## Drift check detail

```mermaid
flowchart TD
    S[Load session script] --> A[Check links]
    S --> B[Check removed wording]
    S --> C[Check skill versions]
    S --> D[Check test_tools]
    S --> E[Check index coverage]
    A --> R[Print report]
    B --> R
    C --> R
    D --> R
    E --> R
    R --> X{Any finding?}
    X -->|yes| X1[Exit 1]
    X -->|no| X0[Exit 0]
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    class S start
    class A,B,C,D,E,R,X0,X1 action
    class X decision
```

## Prose

- Phase gates: 0 (drift result and task questions), 1 (blocking questions), 2 (the "accept all" reply), 5 (final report). Phases 3 and 4 run unattended; their results are reviewed in phase 5.
- The drift script reuses `chai-session-start.py` for test_tools sync, registry diff, class counts and skill front matter. It has no git code of its own and runs only the read-only git calls of that script (`rev-parse`, `rev-list`, `fetch`).
- Removed wording and its exemptions are data, not code: `scripts/removed-wording.txt` and `scripts/drift-allowlist.txt` (`<path> | <phrase> | <reason>`). An exemption that matches nothing is a finding, so exemptions cannot rot.
- Standing defaults and their evidence: `standing-defaults.md`. Brief templates: `SKILL.md`.
