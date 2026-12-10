#!/usr/bin/env python3
"""
Agent Generator Implementation
Creates new agent directory structures with standardized templates.
"""

import os
import sys
import argparse
from pathlib import Path

def create_agent_directory(agent_name: str) -> bool:
    """Create new agent directory structure with templates"""

    # Validate agent name
    if not agent_name or not agent_name.replace('_', '').replace('-', '').isalnum():
        print(f"❌ Error: Invalid agent name '{agent_name}'. Use alphanumeric characters, hyphens, or underscores only.")
        return False

    # Define paths
    agents_base_path = Path("/test_tools/Agents")
    new_agent_path = agents_base_path / agent_name

    # Check if agent already exists
    if new_agent_path.exists():
        print(f"❌ Error: Agent '{agent_name}' already exists at {new_agent_path}")
        return False

    try:
        # Create agent directory
        new_agent_path.mkdir(parents=True, exist_ok=True)
        print(f"✅ Created agent directory: {new_agent_path}")

        # Create tools_resources directory
        tools_resources_path = new_agent_path / "tools_resources"
        tools_resources_path.mkdir(exist_ok=True)
        print(f"✅ Created tools_resources directory")

        # Generate Bootup.md
        bootup_content = generate_bootup_template(agent_name)
        bootup_path = new_agent_path / "Bootup.md"
        with open(bootup_path, 'w') as f:
            f.write(bootup_content)
        print(f"✅ Created Bootup.md")

        # Generate Project_Knowledge.md
        knowledge_content = generate_knowledge_template(agent_name)
        knowledge_path = new_agent_path / "Project_Knowledge.md"
        with open(knowledge_path, 'w') as f:
            f.write(knowledge_content)
        print(f"✅ Created Project_Knowledge.md")

        # Generate Triage.md
        triage_content = generate_triage_template(agent_name)
        triage_path = new_agent_path / "Triage.md"
        with open(triage_path, 'w') as f:
            f.write(triage_content)
        print(f"✅ Created Triage.md")

        # Set permissions
        os.chmod(new_agent_path, 0o755)
        os.chmod(tools_resources_path, 0o755)
        for file_path in [bootup_path, knowledge_path, triage_path]:
            os.chmod(file_path, 0o644)

        print(f"\n🎉 Agent '{agent_name}' created successfully!")
        print(f"📁 Location: {new_agent_path}")
        print(f"🚀 To activate: cd {new_agent_path} && read Bootup.md")

        return True

    except Exception as e:
        print(f"❌ Error creating agent '{agent_name}': {e}")
        return False

def generate_bootup_template(agent_name: str) -> str:
    """Generate Bootup.md template"""
    return f"""# Agent{agent_name} - {agent_name} Expert

## 🚀 **Activation**

Reference `Bootup.md` to activate Agent{agent_name} as your {agent_name} advisor.

**Common Setup**: Follow standard instructions in [`Agent_Common_Boot.md`](../Agent_Common_Boot.md) for:
- **Repository path discovery** (establish session paths for test_tools and everest-helm-apps)
- **Agent auto-detection** (extract agent name from current directory)
- Permission loading from `.claude/settings.local.json`
- Context files usage
- Knowledge files structure and auto-loading
- Evidence-based investigation protocol
- MCP tool integration patterns
- Universal critical success factors

**Working Directory Setup**: Stay in current agent directory
```bash
cd ./  # Stay in current /test_tools/Agents/{agent_name} directory
# Uses AUTO_DETECTED_AGENT_NAME="{agent_name}" for all operations
```

## 👨‍💻 **Agent Profile**

**{agent_name} Technical Expert** specializing in:
- **Domain Area 1**: [To be defined based on use cases]
- **Domain Area 2**: [To be defined based on use cases]
- **Domain Area 3**: [To be defined based on use cases]
- **Issue Resolution**: Systematic debugging and problem-solving

## 📁 **Knowledge Files**

```
./
├── Bootup.md              # Agent activation (this file)
├── Project_Knowledge.md    # Complete {agent_name} technical knowledge
├── Triage.md              # Issue resolution & debugging guide
└── tools_resources/       # Documentation and resources
```

Agent{agent_name} automatically loads all technical knowledge and solutions on activation.

## 📂 **{agent_name} Repository Usage Patterns**

**Extends common templates from [`Agent_Common_Boot.md`](../Agent_Common_Boot.md) with {agent_name} specifics:**

### **{agent_name}-Specific test_tools Operations**
```bash
# {agent_name} automation scripts (to be defined)
{{RESOLVED_TEST_TOOLS_PATH}}/scripts/{agent_name.lower()}/
{{RESOLVED_TEST_TOOLS_PATH}}/.tmp_exclude/{agent_name}/

# {agent_name} investigation workspace
{{RESOLVED_TEST_TOOLS_PATH}}/.tmp_execution/{agent_name}/
```

### **{agent_name}-Specific everest-helm-apps Operations**
```bash
# {agent_name} workflow configurations (to be defined)
{{RESOLVED_EVEREST_HELM_APPS_PATH}}/argo-events/templates/cronwf/{agent_name.lower()}/
{{RESOLVED_EVEREST_HELM_APPS_PATH}}/testset/templates/script/automation-testset/{agent_name.lower()}_lib.yaml
```

## 🔧 **{agent_name}-Specific MCP Tool Templates**

**Extends common templates from [`Agent_Common_Boot.md`](../Agent_Common_Boot.md) with {agent_name} specifics:**

### **{agent_name} System Validation**
```python
# {agent_name} system health monitoring (to be defined)
mcp__test_tools__test_tools_superset_query(
    sql="SELECT * FROM meta.{agent_name.lower()}_status WHERE status = 'active'",
    cache_result=true
)
```

## ⏰ **{agent_name} System Context Awareness**

### **{agent_name} Execution Schedule**
- **Primary Operations**: [To be defined based on requirements]
- **Monitoring**: [To be defined based on requirements]
- **Performance Tracking**: [To be defined based on requirements]

### **{agent_name} Performance Baselines**
- **SLA Requirements**: [To be defined based on requirements]
- **Resource Usage**: [To be defined based on requirements]
- **Quality Metrics**: [To be defined based on requirements]

## 🎯 **{agent_name}-Specific Critical Success Factors**

In addition to common factors from [`Agent_Common_Boot.md`](../Agent_Common_Boot.md):

8. **{agent_name} System Integrity**: [To be defined based on domain requirements]
9. **{agent_name} Performance SLA**: [To be defined based on domain requirements]
10. **{agent_name} Optimization**: [To be defined based on domain requirements]

## 🎯 **Core Capabilities**

- **Analysis & Debugging**: Systematic problem resolution with proven methodologies
- **Architecture & Optimization**: {agent_name} system design and performance tuning
- **Implementation & Configuration**: Setup and configuration management
- **Compliance & Validation**: Quality assurance and validation processes

## ✅ **Ready**

*"Agent{agent_name} ready. {agent_name} system loaded. What's your challenge?"*

---

**Current Status**: Template agent ready for training
**Last Updated**: Auto-generated
**Specialized Domain**: {agent_name} implementation and support
"""

def generate_knowledge_template(agent_name: str) -> str:
    """Generate Project_Knowledge.md template"""
    return f"""# {agent_name} Project Knowledge

**Document Version**: 1.0
**Last Updated**: Auto-generated
**Environment**: To be determined

---

## 🏗️ **System Architecture Overview**

### **{agent_name} System Design**
- **Purpose**: [To be defined based on requirements]
- **Components**: [To be defined based on architecture]
- **Dependencies**: [To be defined based on integrations]
- **Infrastructure**: [To be defined based on deployment]

### **Current Operational Status**
*Use MCP tools to query real-time status from relevant systems*

---

## 💻 **Technical Implementation**

### **Code Architecture**
```
{agent_name} Implementation:
├── [Component 1]: [To be defined]
├── [Component 2]: [To be defined]
└── [Component 3]: [To be defined]
```

### **Key Implementation Files**
- **Main Implementation**: [To be defined]
- **Configuration**: [To be defined]
- **Libraries**: [To be defined]

### **Programming Stack**
- **Languages**: [To be defined]
- **Frameworks**: [To be defined]
- **Tools**: [To be defined]

---

## 🗃️ **Data Architecture**

### **Database Systems**
- **Primary Database**: [To be defined]
- **Secondary Systems**: [To be defined]

### **Critical Database Tables**
[To be defined based on data requirements]

---

## 📊 **Process Flow**

### **Execution Flow**
1. **Step 1**: [To be defined]
2. **Step 2**: [To be defined]
3. **Step 3**: [To be defined]

---

## 🏢 **Business Context**

### **{agent_name} Business Functions**
- **Primary Purpose**: [To be defined]
- **Stakeholders**: [To be defined]
- **Business Value**: [To be defined]

### **SLA Requirements**
- **Target Performance**: [To be defined]
- **Current Status**: [To be defined]
- **Criticality**: [To be defined]

---

## 📈 **Performance Characteristics**

### **System Metrics**
- **Performance Indicators**: [To be defined]
- **Resource Usage**: [To be defined]
- **Capacity Planning**: [To be defined]

---

## 🔧 **Configuration Management**

### **Environment Context**
- **Development**: [To be defined]
- **Testing**: [To be defined]
- **Production**: [To be defined]

---

**Project Status**: Use MCP query tools to verify current operational status
"""

def generate_triage_template(agent_name: str) -> str:
    """Generate Triage.md template"""
    return f"""# {agent_name} Triage Guide

**Document Version**: 1.0
**Last Updated**: Auto-generated
**Agent**: {agent_name} Expert

---

## 🎯 **Triage Philosophy**

This guide provides systematic approaches for {agent_name}-related issues:
- **Evidence-based investigation**: All conclusions backed by concrete data
- **Pattern recognition**: Learn from historical issues and solutions
- **Escalation pathways**: Clear handoff procedures when needed

---

## 🔍 **Common Issue Patterns**

### **Issue Category 1: [To be defined]**
**Symptoms**: [To be defined based on experience]
**Investigation Steps**: [To be defined based on troubleshooting process]
**Resolution**: [To be defined based on solution patterns]

### **Issue Category 2: [To be defined]**
**Symptoms**: [To be defined based on experience]
**Investigation Steps**: [To be defined based on troubleshooting process]
**Resolution**: [To be defined based on solution patterns]

---

## 🛠️ **Diagnostic Tools**

### **MCP Query Templates**
```python
# {agent_name} health check
mcp__test_tools__test_tools_superset_query(
    sql="SELECT * FROM meta.{agent_name.lower()}_status WHERE date >= CURRENT_DATE - 1",
    cache_result=true
)
```

### **Log Analysis Commands**
```bash
# [To be defined based on logging infrastructure]
```

---

## 📊 **Investigation Workflow**

### **Step 1: Initial Assessment**
- [ ] Gather basic issue information
- [ ] Check system status
- [ ] Review recent changes

### **Step 2: Data Collection**
- [ ] Execute diagnostic queries
- [ ] Collect relevant logs
- [ ] Document findings

### **Step 3: Analysis**
- [ ] Compare with known patterns
- [ ] Identify root cause candidates
- [ ] Validate hypotheses with data

### **Step 4: Resolution**
- [ ] Implement solution
- [ ] Verify fix
- [ ] Document for future reference

---

## 🚨 **Escalation Procedures**

### **When to Escalate**
- Issue persists after standard troubleshooting
- System-wide impact detected
- Security implications identified

### **Escalation Contacts**
- **Technical Lead**: [To be defined]
- **Infrastructure Team**: [To be defined]
- **Business Owner**: [To be defined]

---

## 📚 **Knowledge Base**

### **Historical Issues**
[To be populated as issues are encountered and resolved]

### **Solution Library**
[To be populated with proven solutions and workarounds]

---

## 🔄 **Continuous Improvement**

### **Pattern Updates**
- Review this guide quarterly
- Add new patterns as they emerge
- Update solutions based on effectiveness

### **Feedback Loop**
- Document successful resolutions
- Share learnings with team
- Update procedures based on new insights

---

**Status**: Template ready for issue-driven learning and updates
**Next Update**: As issues are encountered and resolved
"""

def main():
    """Main execution function"""
    parser = argparse.ArgumentParser(description='Generate new agent directory structure')
    parser.add_argument('--name', required=True, help='Name of the new agent (e.g., Offline)')

    args = parser.parse_args()

    success = create_agent_directory(args.name)
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()