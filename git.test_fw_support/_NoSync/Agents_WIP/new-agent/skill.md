# new-agent - Agent Generator Skill

## Purpose
Generate new agent directory structures under `/test_tools/Agents/` with standardized templates and proper integration with Agent_Common_Boot.md.

## Usage
```bash
/new-agent --name=AgentName
```

## Parameters
- `--name`: Required. Name of the new agent (e.g., "Offline", "DataPipeline", "Security")

## What This Skill Does

1. **Creates Agent Directory**: `/test_tools/Agents/{AgentName}/`
2. **Generates Core Files**:
   - `Bootup.md` - Agent activation template with Agent_Common_Boot.md reference
   - `Project_Knowledge.md` - Empty template for agent-specific knowledge
   - `Triage.md` - Empty template for issue resolution patterns
   - `tools_resources/` - Directory for agent-specific resources
3. **Sets Proper Permissions**: Ensures directories and files have correct permissions
4. **Generic Templates**: No project-specific content, designed for learn-as-you-go training

## Output
- Complete agent directory structure ready for use
- Agent can be activated immediately using standard bootup process
- Files are empty templates ready to be populated during agent development

## Integration
- New agents automatically inherit common functionality from `/test_tools/Agents/Agent_Common_Boot.md`
- Follows established patterns from existing agents like HLBA and Snapshot
- Compatible with existing MCP tool integration and session management

## Example
```bash
# Create new Offline agent
/new-agent --name=Offline

# Creates:
# /test_tools/Agents/Offline/
# ├── Bootup.md
# ├── Project_Knowledge.md
# ├── Triage.md
# └── tools_resources/
```