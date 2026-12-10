# Chai storage map

```mermaid
flowchart TD
    Chai([Open chai]) --> Shared[Load shared guidance]
    Chai --> Runtime[Load runtime config]
    Chai --> Skills[Load Claude skills]
    Chai --> Agents[Load agent definitions]
    Chai --> Projects[Load matching project]
    Chai --> Registry[Check test_tools registry]
    Chai --> Brain[Open quick reference]

    Shared --> Rules[/common-knowledge/]
    Runtime --> Hooks[/hooks/]
    Runtime --> Scripts[/scripts/]
    Skills --> ClaudeSkills[/.claude/skills/]
    Agents --> AgentFiles[/.github/agents/]
    Projects --> ProjectKnowledge[/project-knowledge/]
    Registry --> RegistryFiles[/test-tools-registry/]
    Chai --> SessionNotes[/oneDriveWorkDir/]
    Brain --> BrainFiles[/_brain/]

    classDef root fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef group fill:#f1ecfb,stroke:#674ea7,color:#24143d
    classDef file fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class Chai root
    class Shared,Runtime,Skills,Agents,Projects,Registry,Brain group
    class Rules,Hooks,Scripts,ClaudeSkills,AgentFiles,ProjectKnowledge,RegistryFiles,SessionNotes,BrainFiles file
```

| Area | Location | Role |
| --- | --- | --- |
| Shared rules | [`.github/common-knowledge/`](../.github/common-knowledge/INDEX.md) | Workspace-wide guidance |
| Hooks | [`.github/hooks/`](../.github/hooks/common-knowledge-validation.json) | Registered validation events |
| Scripts | [`.github/scripts/`](../.github/scripts/validate-common-knowledge.py) | Executable helpers |
| Claude skills | [`.claude/skills/`](../.claude/skills/) | Claude-only capabilities |
| Agent definitions | [`.github/agents/`](../.github/agents/) | Agent entry points |
| Project knowledge | [`project-knowledge/`](../.github/common-knowledge/project-knowledge/INDEX.md), [`data-foundation/`](../.github/common-knowledge/data-foundation/INDEX.md) | One project's facts and DF links; loaded only for a matching task (`memory/MEMORY.md` is retired) |
| Task files | `/oneDriveWorkDir/<agent>-session-files/<task-name>/` | Reusable session records; archived only by [`archive-task-folder.py`](../.github/scripts/archive-task-folder.py) |
| Brain maps | [`_brain/`](README.md) | Human quick reference |
| Ticket learnings | [`_brain/learnings-from-ticket-n-tasks/`](learnings-from-ticket-n-tasks/) | Per-ticket knowledge; user-driven, not auto-loaded, approval for every change |