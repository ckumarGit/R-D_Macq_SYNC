# Level 1 — System Context

```mermaid
flowchart TD
    User([User]) -->|"/brainstorm-to-start-project-v2.5"| Skill[brainstorm-to-start-project-v2.5]

    Skill -->|reads/writes| State[".session-state.yaml"]
    Skill -->|appends| Transcript["transcript.md"]
    Skill -->|appends| Context["context.md"]
    Skill -->|reads/writes| Previews["previews/section-N-slug.md"]
    Skill -->|writes on gate| Spec["DATE-slug-design.md"]
    Skill -->|writes on gate| Plan["DATE-slug-plan.md"]
    Skill -->|spawns background| Builder["Build agent (Agent tool)"]
    Skill -->|reads on resume| Devlog["specs/development/*.md"]
```

# Level 3 — End-to-End Execution Sequence

```mermaid
sequenceDiagram
    actor User
    participant Claude
    participant Disk as Disk (specs/ dir)
    participant Builder as Build agent

    User->>Claude: invoke skill

    Note over Claude,Disk: Step 1 — Setup (Q1.1 Q1.2 Q1.3)
    Claude->>User: Q1.1 working directory
    User->>Claude: absolute path

    Note over Claude,Disk: Step 1.1 — Early-peek existing-project scan
    Claude->>Disk: find working-dir for existing sessions
    alt projects found
        Claude->>User: listing plus routing prompt
        User->>Claude: number or new
    else no projects
        Note over Claude: skip listing, continue to Q1.2
    end

    Claude->>User: Q1.2 project name
    User->>Claude: name
    Claude->>User: Q1.3 aim
    User->>Claude: aim
    Claude->>Disk: create transcript context state files

    Note over Claude,Disk: Step 2 — Brainstorm (8 topics)
    loop per topic
        Claude->>User: one question
        User->>Claude: answer
        Claude->>Disk: append transcript, append context, rewrite state
    end

    Note over Claude,Disk: Step 2 — Section walkthrough (6 sections)
    loop per section
        Claude->>Disk: write draft preview
        Claude->>User: approve
        User->>Claude: yes or edits
        Claude->>Disk: promote draft to approved preview
    end

    Note over Claude,Disk: Step 3 — Spec assembly and review gate
    Claude->>Disk: assemble DATE-slug-design.md
    Claude->>User: review spec
    User->>Claude: approved

    Note over Claude,Disk: Step 4 — Plan authoring and review gate
    Claude->>Disk: write DATE-slug-plan.md
    Claude->>User: review plan
    User->>Claude: approved

    Note over Claude,Builder: Step 5 — Build (background)
    Claude->>Builder: spawn Opus background agent
    Builder->>Disk: write development journal
    Builder-->>Claude: pause at final gate
    Claude->>User: final-gate protocol
    User->>Claude: pass fail or partial
    Claude->>Builder: promote or retry
    Builder->>Disk: rename candidate to final
    Claude-->>User: handover
```

# Level 4a — Step 1.1 Early-peek Routing

```mermaid
flowchart TD
    Q1_1[Q1.1 answered - path verified] --> Scan[Step 1.1 - run find scan]
    Scan --> Any{projects found?}
    Any -->|No| Q1_2[Q1.2 project name]
    Any -->|Yes| Extract[grep four required fields per state file]
    Extract --> Sort[sort non-done first then last_activity desc]
    Sort --> Show[display numbered listing]
    Show --> Pick{user reply}
    Pick -->|number, status not done| Step1_5[Step 1.5 resume]
    Pick -->|number, status done| Step1_6[Step 1.6 enhancement entry]
    Pick -->|new| Q1_2
    Pick -->|invalid| Show
```

# Level 4b — Session State Lifecycle

```mermaid
stateDiagram-v2
    [*] --> absent

    absent --> in_progress : Q1.3 answered, files initialised

    in_progress --> in_progress : per-answer save, topic then section walkthrough

    in_progress --> spec_drafted : Step 3 spec written

    spec_drafted --> spec_approved : user approves spec

    spec_approved --> plan_approved : user approves plan

    plan_approved --> building : Step 5 background agent spawned

    building --> building : iteration loop, awaiting final gate

    building --> done : final gate pass, candidate promoted to final

    in_progress --> in_progress : hand-edit detected, user confirms

    done --> in_progress : enhancement round, files renamed superseded

    in_progress --> absent : restart, prior state backed up and cleared
```
