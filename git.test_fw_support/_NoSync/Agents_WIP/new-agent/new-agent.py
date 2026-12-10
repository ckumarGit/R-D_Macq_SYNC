#!/usr/bin/env python3
"""
New Agent Skill - Claude Code Integration
Provides /new-agent command functionality for generating agent directory structures.
"""

import os
import sys
import subprocess
from pathlib import Path

def execute_skill(arguments: str = "") -> str:
    """
    Execute the new-agent skill with provided arguments

    Args:
        arguments: Command arguments (e.g., "--name=Offline")

    Returns:
        Result of the skill execution
    """

    # Path to the implementation script
    script_path = Path(__file__).parent / "implementation.py"

    # Parse arguments
    args = arguments.strip().split() if arguments.strip() else []

    if not args or not any(arg.startswith('--name=') for arg in args):
        return """❌ Usage: /new-agent --name=AgentName

Examples:
  /new-agent --name=Offline
  /new-agent --name=DataPipeline
  /new-agent --name=Security

This skill creates a new agent directory structure under /test_tools/Agents/
with standardized templates ready for customization."""

    try:
        # Execute the implementation script
        cmd = [sys.executable, str(script_path)] + args
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode == 0:
            return result.stdout
        else:
            error_msg = result.stderr if result.stderr else result.stdout
            return f"❌ Error executing new-agent skill:\n{error_msg}"

    except subprocess.TimeoutExpired:
        return "❌ Skill execution timed out after 30 seconds"
    except Exception as e:
        return f"❌ Error executing new-agent skill: {e}"

if __name__ == "__main__":
    # Allow direct execution for testing
    if len(sys.argv) > 1:
        arguments_str = ' '.join(sys.argv[1:])
    else:
        arguments_str = ""

    print(execute_skill(arguments_str))