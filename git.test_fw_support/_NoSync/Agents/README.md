# test_tools AI Agents Framework

## What are test_tools Agents?

Specialized AI assistants that help with Macquarie's data engineering operations. Think of them as expert consultants who know specific systems inside and out - they can help you debug problems, understand complex systems, and implement solutions based on proven patterns.

## Quick Start Guide

### Step 1: Launch Claude Code from test_tools Root
Navigate to your test_tools directory and start Claude Code to ensure all MCP integrations load properly:

```bash
# Mac/Linux
cd /test_tools
claude code

# Windows
cd %USERPROFILE%\SourceTree\test_tools
claude code
```

### Step 2: Activate Your Chosen Agent
Once Claude Code is running with MCP connections established, simply ask Claude to activate the agent you need:

**Example:**
```
Ask Claude: "read and follow /test_tools/Agents/Snapshot/Bootup.md"
```

Claude will automatically:
- Load the agent's specialized knowledge
- Set up the proper investigation protocols
- Become your expert assistant for that domain

## When to Use Agents

### ✅ **Perfect for:**
- **Investigating System Issues**: "Why is my D4 test failing?"
- **Understanding Complex Systems**: "How do snapshot workflows work?"
- **Debugging Problems**: "My Argo workflow is stuck - what's wrong?"
- **Implementation Planning**: "How should I add a new test case?"
- **Pattern-Based Solutions**: "I've seen this error before - how was it fixed?"

### ✅ **Agent Strengths:**
- **Real-Time Analysis**: Query live databases and systems
- **Historic Knowledge**: Remember solutions to past problems
- **Evidence-Based**: Never guess - always verify with data
- **Cross-System Expertise**: Work across multiple repositories and tools
- **Best Practice Guidance**: Apply proven enterprise patterns

## When NOT to Use Agents

### ❌ **Not Ideal for:**
- **Simple Documentation Questions**: "What does this config file do?"
- **Basic How-To Requests**: "How do I run a test?"
- **General Information**: "Tell me about Kubernetes"
- **Quick One-Line Fixes**: Trivial changes you can make yourself

### ❌ **Agent Limitations:**
- Cannot make assumptions - need concrete evidence
- Cannot modify production without explicit approval
- Work best with specific problems rather than general questions
- Require access to relevant systems and data

## How Agents Work

### **Investigation Process:**
1. **Load Specialized Knowledge**: Agent becomes domain expert
2. **Gather Evidence**: Query databases, read logs, check configurations
3. **Pattern Analysis**: Compare against known issues and solutions
4. **Root Cause Discovery**: Build evidence-based conclusions
5. **Solution Implementation**: Apply proven fixes or develop new ones
6. **Knowledge Evolution**: Document findings for future reference

### **Zero Assumptions Principle:**
Agents work purely on:
- **Facts**: Information directly observed or queried
- **Evidence**: Data retrieved from actual systems
- **Documented Patterns**: Proven solutions from past experience
- **Verified Results**: Outcomes confirmed through testing

## Agent Directory Structure

Each agent lives in its own directory under `Agents/` with:
- **Bootup.md**: Activation instructions and agent profile
- **Project_Knowledge.md**: Complete technical knowledge base
- **Triage.md**: Historic issues and proven solutions
- **Investigation workspace**: Temporary files during active work

## Prerequisites

### **Required Setup:**
- Access to test_tools and everest-helm-apps repositories
- Claude Code launched from test_tools root directory
- MCP server connections (automatically handled)
- Appropriate database access permissions

### **Recommended Environment:**
- Docker container access for automation tools
- Familiarity with your specific system domain
- Specific problem or investigation goal in mind

## Getting the Most from Agents

### **Best Practices:**
1. **Be Specific**: "D4 test CGMDE27382 is failing" vs "tests aren't working"
2. **Provide Context**: Share error messages, timestamps, or system names
3. **State Your Goal**: "I want to understand why" vs "I want to fix it"
4. **Trust the Process**: Agents follow systematic investigation protocols

### **Typical Session Flow:**
1. Launch Claude Code from test_tools root
2. Request agent activation via Bootup.md
3. Present your specific challenge or question
4. Let the agent guide systematic investigation
5. Review findings and implement recommended solutions

## Need Help?

- **Technical Issues**: Contact the test_tools team
- **Agent Improvements**: Agents learn and evolve from each investigation
- **New Agent Requests**: Additional domain experts can be developed

---

**Framework Philosophy**: Evidence-based problem solving with specialized domain expertise
**Getting Started**: Launch Claude Code from test_tools root, then activate your chosen agent