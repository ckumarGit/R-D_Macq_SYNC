# Chai brain map

```mermaid
flowchart TD
    Start([Open chai]) --> Rules[Load shared rules]
    Rules --> Agents[Select agent]
    Agents --> Project[Load project memory]
    Project --> Work[Use skills and scripts]
    Work --> Notes[Store durable notes]
    Notes --> Review[Validate and review]

    classDef entry fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef store fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    classDef action fill:#fff4df,stroke:#a66a00,color:#4d3100
    class Start entry
    class Rules,Agents,Project,Notes store
    class Work,Review action
```

Use the detail maps:

- [Storage map](storage-map.md)
- [Operating flow](operating-flow.md)
- [Learning from gaps](operating-flow.md#learning-from-gaps)