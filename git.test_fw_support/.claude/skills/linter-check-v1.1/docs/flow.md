# linter-check flow

```mermaid
flowchart TD
    A[Pick changed files] --> B[Run linter script]
    B --> C{Linter found?}
    C -->|No| D[Report unavailable]
    C -->|Yes| E[Read stage results]
    E --> F{Blocking findings?}
    F -->|Yes| G[Fix and rerun]
    G --> B
    F -->|No| H[Report final result]
    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class A,H start
    class C,F decision
    class B,D,E,G action
```

The script runs and reports. The calling agent owns the fix and rerun. Stages that cannot run are reported as unavailable or not run, never as passed.
