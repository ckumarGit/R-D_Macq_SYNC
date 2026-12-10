---
name: local-linter
description: Enhanced local linter validation tool with branch analysis - runs comprehensive lint_bitbucket.sh rules locally with git worktree support for branch-level analysis
---

# Local Linter Skill

## Overview

The Local Linter skill provides comprehensive, local linter validation for the `everest-helm-apps` repository. Unlike the main `linter` skill which manages Argo workflows, this skill runs complete linter validation locally with immediate feedback, supporting both individual file analysis and branch-level analysis with git worktrees.

## 🚀 **Enhanced Capabilities**

### 1. **Branch-Level Analysis (NEW)**
- **Git worktree integration**: Creates isolated temporary workspaces for branch comparison
- **Changed files only**: Analyzes only files modified between base and feature branches
- **Complete branch comparison**: Compares any feature branch against configurable base branch
- **Safe isolation**: Never touches host repository - uses temporary `/tmp/` directories

### 2. **Comprehensive Linter Rules**
- **387+ linter rules**: Uses complete `lint_bitbucket.sh` logic (not just basic tests)
- **Dynamic rule updates**: Always fetches latest linter script from remote with host fallback
- **ERRORHERE pattern detection**: Complete error pattern matching from actual CI/CD linter
- **Security scanning**: Detects hardcoded secrets, authentication issues
- **Multi-language support**: YAML, Shell, Python, Dockerfile validation

### 3. **Enhanced File Validation**
- **Individual files**: Single file validation with comprehensive rules
- **Batch processing**: Multiple files and pattern-based validation
- **Immediate results**: Fast local execution without Argo workflow overhead
- **Backward compatible**: All original functionality enhanced with complete rules

## 🎯 **Usage Examples**

### **NEW: Branch Analysis**
```bash
# Basic branch analysis (base branch defaults to "non")
/local-linter --branch "feature/CGMDE-123"

# Explicit base branch comparison
/local-linter --branch "feature/CGMDE-123" --base-branch "non"

# Compare against different base branch with verbose output
/local-linter --branch "feature/CGMDE-123" --base-branch "main" --verbose

# Summary-only output
/local-linter --branch "feature/CGMDE-123" --summary-only
```

### **Enhanced File Validation**
```bash
# Single file (now with comprehensive rules)
/local-linter --file /everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner.yml

# Multiple files
/local-linter --files "file1.yml,file2.yml,file3.yml"

# Pattern-based validation
/local-linter --pattern "/everest-helm-apps/testset/templates/cronwf/testset_runner/*.yml"

# Verbose output with detailed analysis
/local-linter --pattern "*.yml" --verbose
```

### **HLBA Workflow Validation**
```bash
# Test HLBA workflow changes
/local-linter --branch "feature/hlba-enhancement"

# Validate HLBA configuration files
/local-linter --pattern "/everest-helm-apps/testset/templates/**/*hlba*.yml"

# Compare HLBA changes against production
/local-linter --branch "feature/hlba-fix" --base-branch "prod"
```

## 📋 **Input Parameters**

### **Branch Analysis Parameters (NEW)**
- `--branch`: Feature branch to analyze against base branch
- `--base-branch`: Base branch for comparison (default: "non")

### **File Analysis Parameters (Enhanced)**
- `--file`: Single file path to validate
- `--files`: Comma-separated list of file paths to validate
- `--pattern`: Glob pattern for multiple files

### **Output Control Parameters**
- `--verbose`: Show detailed linter output and analysis
- `--summary-only`: Show only summary results without details

## 🔧 **Technical Architecture**

### **Branch Analysis Workflow**
```
1. Create isolated workspace: /tmp/linter-validation-workspace-{timestamp}/
2. Clone base branch: git clone {remote} base-branch-{base}/
3. Clone feature branch: git clone {remote} feature-branch-{feature}/
4. Get latest linter script: cp base-branch/argo-events/release/non/lint_bitbucket.sh
5. Find changed files: git diff --name-only origin/{base}..HEAD
6. Run comprehensive linter: Execute 387+ rules on changed files only
7. Generate report: Detailed analysis with errors/warnings
8. Cleanup: Remove temporary workspace
```

### **Linter Rule Integration**
- **Dynamic fetching**: Always gets latest `lint_bitbucket.sh` from remote repository
- **Fallback strategy**: Option A (remote) → Option B (host copy) → abort with user choice
- **Complete rule set**: All 387+ rules including ERRORHERE patterns, security scans, validation checks
- **Multi-tool integration**: yamllint, shellcheck, pylint, hadolint when available

### **Isolation & Safety**
- **No host repository interference**: Never touches `/everest-helm-apps/` during analysis
- **Temporary workspaces**: All operations in isolated `/tmp/` directories
- **Automatic cleanup**: Removes workspaces after execution
- **System authentication**: Uses existing git credentials without configuration changes

## 📊 **Output Formats**

### **Branch Analysis Output**
```bash
🚀 Starting enhanced branch analysis: feature/CGMDE-123 vs non
🔄 Cloning base branch 'non'...
🔄 Cloning feature branch 'feature/CGMDE-123'...
🔄 Getting latest linter script...
✅ Using latest linter script from remote repository
🔄 Finding files changed between 'non' and 'feature/CGMDE-123'...
Found 8 changed files:
  - testset/templates/cronwf/testset_runner/new-workflow.yml
  - testset/templates/configmap/testset-lib.yml
Filtered to 6 lintable files from 8 changed files
🔄 Running comprehensive linter analysis...

=== ENHANCED LINTER VALIDATION RESULTS ===
Status: SUCCESS

=== BRANCH ANALYSIS INFO ===
Feature Branch: feature/CGMDE-123
Base Branch: non
Changed Files: 8
Lintable Files: 6

=== SUMMARY ===
Total files analyzed: 6
Passed: 5
Failed: 1
Overall Result: FAIL

=== ERRORS ===
❌ ERROR: exitcode check missing after args
   File: testset/templates/cronwf/testset_runner/new-workflow.yml
❌ ERROR: Tab characters found in YAML file
   File: testset/templates/configmap/testset-lib.yml
```

### **Enhanced File Output**
```bash
=== ENHANCED LINTER VALIDATION RESULTS ===
Status: SUCCESS

=== SUMMARY ===
Total files analyzed: 3
Passed: 2
Failed: 1
Overall Result: FAIL

=== ERRORS ===
❌ ERROR: Hardcoded authentication detected
   File: config/database.yml
❌ ERROR: AWS_REGION conflicts detected
   File: templates/deployment.yml

=== WARNINGS ===
⚠️ WARNING: No resource limits specified
   File: templates/deployment.yml
```

## 🔄 **Integration Points**

### **Comparison with Other Skills**

| Feature | `/local-linter` | `/linter` | Original `/linter-validator` |
|---------|----------------|-----------|---------------------------|
| **Execution** | Local, immediate | Argo workflows | Local, basic |
| **Branch Analysis** | ✅ Full worktree support | ✅ Full workflow integration | ❌ Files only |
| **Linter Rules** | ✅ 387+ complete rules | ✅ Complete via workflows | ❌ 5 basic tests |
| **Speed** | Fast (minutes) | Slower (workflow overhead) | Fast (seconds) |
| **Isolation** | ✅ Temp workspaces | ✅ Git worktrees | ✅ Temp files |
| **Rule Updates** | ✅ Dynamic from remote | ✅ Via workflow updates | ❌ Static |

### **When to Use `/local-linter`**
- **Development workflow**: Quick validation during feature development
- **Pre-commit checks**: Validate changes before pushing to remote
- **Branch comparison**: Understand what linter issues your branch introduces
- **CI/CD integration**: Local validation before triggering full workflows
- **Learning**: Understand linter rules and fix patterns locally

### **When to Use `/linter`**
- **Production workflows**: Full CI/CD integration with Argo workflows
- **Documentation search**: Access to Confluence knowledge base and fix examples
- **Workflow debugging**: Analyze failed linter-man workflow executions
- **PR integration**: Automated PR comments and status updates

## 🎯 **Advanced Use Cases**

### **Development Workflow Integration**
```bash
# Daily development cycle
git checkout -b feature/my-enhancement
# ... make changes ...
/local-linter --branch "feature/my-enhancement"  # Quick validation
# ... fix issues ...
/local-linter --branch "feature/my-enhancement" --verbose  # Detailed check
git push origin feature/my-enhancement
```

### **Pre-Release Validation**
```bash
# Validate release branch against multiple bases
/local-linter --branch "release/v1.2.3" --base-branch "main"
/local-linter --branch "release/v1.2.3" --base-branch "non"
/local-linter --branch "release/v1.2.3" --base-branch "prod"
```

### **Hotfix Analysis**
```bash
# Quick hotfix validation
/local-linter --branch "hotfix/critical-fix" --base-branch "prod" --verbose
```

## 🛠 **Technical Requirements**

### **Dependencies**
- **Git**: System git with access to remote repository
- **Python 3**: For script execution
- **System tools**: yamllint, shellcheck, pylint, hadolint (optional but recommended)

### **Authentication**
- **Git credentials**: Uses existing system git authentication
- **Remote access**: Requires access to `stash.internal.macquarie.com` (or configured remote)

### **Performance**
- **Execution time**: 2-5 minutes for typical branch analysis
- **Disk usage**: Temporary workspaces cleaned automatically
- **Memory usage**: Minimal overhead beyond git operations

The enhanced Local Linter skill provides comprehensive, fast, local linter validation with branch analysis capabilities while maintaining complete isolation from your development environment.