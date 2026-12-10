# Chai operating flow

```mermaid
flowchart TD
    Start([Start task]) --> Session[Run session-start script]
    Session --> Shared[Read shared rules]
    Shared --> Checks[Run start checks]
    Checks --> Project{Project task?}
    Project -->|Yes| Index[Load project index]
    Project -.->|No| Decide{Choose capability}
    Index --> Decide
    Decide -->|Yes| Skill[Load matching skill]
    Decide -->|No| Inspect[Inspect nearest files]
    Skill --> Inspect
    Inspect --> Edit[Make focused change]
    Edit --> Check[Run narrow checks]
    Check --> Docs[Update linked docs]
    Docs --> Claude[Review with Claude]
    Claude -->|Findings| Repair[Apply fixes]
    Repair --> Check
    Claude -->|Approved| Brain[Update brain maps]
    Brain --> Done([Report evidence])

    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    classDef review fill:#f1ecfb,stroke:#674ea7,color:#24143d
    class Start,Done start
    class Decide,Project decision
    class Session,Shared,Checks,Index,Skill,Inspect,Edit,Check,Docs,Repair,Brain action
    class Claude review
```

```mermaid
flowchart LR
    Change([Change task files]) --> Ask{Backup wanted?}
    Ask -->|Yes| List[List versions]
    List --> Answers[Get bump and README]
    Answers --> Script[Run archive script]
    Script --> Edit[Edit task files]
    Ask -.->|No| Edit

    classDef source fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class Change source
    class Ask decision
    class List,Answers,Script,Edit action
```

Only the script makes archives (`_archive/<task-name>_v<x.y.z>/`); the flow and command are in [task-files-and-archive.md](../.github/common-knowledge/working-practices/task-files-and-archive.md).

## Learning from gaps

```mermaid
flowchart TD
    Gap([Notice a gap]) --> Name[Name gap in chat]
    Name --> Explain[Explain gap and fix]
    Explain --> Propose[Propose rule and files]
    Propose --> Ask{CK approves?}
    Ask -->|Yes| Store[Write rule to file]
    Ask -->|Changes| Propose
    Ask -.->|No| Fix[Fix current work only]
    Store --> Log[Add drift log row]
    Log --> Apply[Apply rule now]
    Apply --> Done([Report changed files])

    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef decision fill:#fff4df,stroke:#a66a00,color:#4d3100
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class Gap,Done start
    class Ask decision
    class Name,Explain,Propose,Store,Log,Apply,Fix action
```

Rules: [learning-from-gaps.md](../.github/common-knowledge/always-follow-rules/learning-from-gaps.md). Where each kind of rule goes is in R-03 of that file.
