# new-agent Skill

## Overview
The `new-agent` skill creates standardized agent directory structures under `/test_tools/Agents/` with proper templates and integration patterns.

## Usage
```bash
/new-agent --name=AgentName
```

## Features
- ✅ Creates complete agent directory structure
- ✅ Generates standardized Bootup.md with Agent_Common_Boot.md integration
- ✅ Provides empty template files ready for customization
- ✅ Sets proper file permissions
- ✅ Validates agent names
- ✅ Prevents duplicate agent creation

## Generated Structure
```
/test_tools/Agents/{AgentName}/
├── Bootup.md              # Agent activation template
├── Project_Knowledge.md    # Empty knowledge template
├── Triage.md              # Empty triage template
└── tools_resources/       # Resources directory
```

## Templates Generated

### Bootup.md
- References `Agent_Common_Boot.md` for common functionality
- Auto-detects agent name from directory
- Provides placeholder sections for agent-specific content
- Ready for immediate activation

### Project_Knowledge.md
- Structured template for technical knowledge
- Sections for architecture, implementation, and business context
- Empty templates ready to be populated during development

### Triage.md
- Issue resolution framework template
- Diagnostic tools and workflow templates
- Pattern-based troubleshooting structure

## Examples
```bash
# Create Offline agent
/new-agent --name=Offline

# Create DataPipeline agent
/new-agent --name=DataPipeline

# Create Security agent
/new-agent --name=Security
```

## Error Handling
- Validates agent names (alphanumeric, hyphens, underscores only)
- Prevents overwriting existing agents
- Provides clear error messages
- Sets appropriate exit codes

## Integration
- Compatible with existing agent framework
- Inherits common functionality from `Agent_Common_Boot.md`
- Ready for MCP tool integration
- Follows established agent patterns

## File Structure
```
new-agent/
├── skill.md            # Skill documentation
├── implementation.py   # Core agent generation logic
├── new-agent.py       # Claude Code skill integration
└── README.md          # This file
```

## Development
The skill is designed to be:
- **Generic**: No project-specific content in templates
- **Extensible**: Easy to modify templates for new requirements
- **Consistent**: Follows established patterns from existing agents
- **Learn-as-you-go**: Templates filled during actual usage

## Testing
Test the skill by creating a temporary agent:
```bash
python3 /test_tools/.claude/skills/new-agent/new-agent.py --name=TestAgent
```

Clean up after testing:
```bash
rm -rf /test_tools/Agents/TestAgent
```