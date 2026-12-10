---
name: linter-validator
description: Direct linter validation tool for everest-helm-apps files - runs linter-man script logic internally against specified file paths to check for linter compliance
---

# Linter Validator Skill

## Overview

This skill provides direct linter validation for specific files in the `everest-helm-apps` repository. Unlike the main `linter` skill which manages Argo workflows and provides comprehensive error analysis, this skill runs the linter validation logic internally against specified file paths for immediate feedback.

## Core Capabilities

### 1. Direct File Validation
- **Internal linter execution**: Runs the actual linter-man script logic internally
- **Immediate results**: Provides instant validation without triggering Argo workflows
- **File-specific testing**: Validates individual files or file patterns
- **Isolated testing environment**: Creates temporary environments to avoid affecting the main repository

### 2. Comprehensive Linter Checks
- **exitcode check missing after args**: The main issue we've been fixing
- **AWS_REGION conflicts**: Detects conflicting AWS region configurations
- **Underscore in resource names**: Validates Kubernetes resource naming conventions
- **Hardcoded authentication**: Detects hardcoded credentials in scripts
- **File size limits**: Ensures workflow files are under 12KB limit
- **Tab characters**: Detects and reports tab usage (spaces preferred)
- **YAML structure validation**: Basic YAML syntax and structure checks

### 3. Flexible Input Options
- **Single file**: Validate individual files
- **Multiple files**: Comma-separated list of files
- **Glob patterns**: Pattern-based file selection (e.g., `*.yml`)
- **Directory patterns**: Validate entire directories

## Usage Examples

### Single File Validation
```bash
/linter-validator --file /everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner-regression-snap-d3.yml
```

### Multiple Files Validation
```bash
/linter-validator --files "/everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner-regression-snap-d3.yml,/everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner-regression-snap-d4.yml"
```

### Pattern-Based Validation
```bash
/linter-validator --pattern "/everest-helm-apps/testset/templates/cronwf/testset_runner/*.yml"
```

### Verbose Output
```bash
/linter-validator --file path/to/file.yml --verbose
```

### Summary Only
```bash
/linter-validator --pattern "*.yml" --summary-only
```

## Input Parameters

- `--file`: Single file path to validate
- `--files`: Comma-separated list of file paths to validate
- `--pattern`: Glob pattern for multiple files
- `--verbose`: Show detailed linter output and test details
- `--summary-only`: Show only summary results without test details

## Output Format

### Standard Output
```
=== LINTER VALIDATION RESULTS ===
Status: SUCCESS
Total files: 2
Passed: 2
Failed: 0

Overall Result: PASS

=== TEST DETAILS ===
Test 1: exitcode check missing after args: PASS
Test 2: AWS_REGION conflicts: PASS
Test 3: underscore character found in resource name: PASS
Test 4: hardcoded auth: PASS
Test 5: workflow file size limit: PASS
Test 6: tab characters: PASS
Test 7: basic YAML validation: PASS
```

### Error Output
```
=== LINTER VALIDATION RESULTS ===
Status: SUCCESS
Total files: 1
Passed: 0
Failed: 1

Overall Result: FAIL

=== TEST DETAILS ===
Test 1: exitcode check missing after args: FAIL
  FAIL: exitcode check missing after args
  /path/to/file.yml:126:        - -c
```

## Use Cases

### 1. Pre-Commit Validation
Validate files before committing to catch linter issues early:
```bash
/linter-validator --pattern "path/to/changed/files/*.yml"
```

### 2. Post-Fix Validation
After fixing linter issues, validate the fixes work:
```bash
/linter-validator --files "fixed-file1.yml,fixed-file2.yml" --verbose
```

### 3. Bulk Directory Validation
Validate entire directories of workflow files:
```bash
/linter-validator --pattern "/everest-helm-apps/testset/templates/**/*.yml"
```

### 4. CI/CD Integration
Use in scripts or pipelines for automated validation:
```bash
/linter-validator --pattern "*.yml" --summary-only
```

## Integration with Main Linter Skill

This skill complements the main `linter` skill:

- **linter-validator**: Direct, immediate file validation
- **linter**: Full Argo workflow integration, error analysis, documentation search

Use `linter-validator` for:
- Quick file checks during development
- Pre-commit validation
- Testing fixes before deployment

Use `linter` for:
- Comprehensive workflow analysis
- Error documentation and help
- Git worktree management
- Full CI/CD integration

## Technical Details

### Isolation
- Creates temporary directories for testing
- Copies files to isolated environment
- Runs linter logic without affecting source files
- Automatic cleanup after validation

### Performance
- Fast execution (seconds, not minutes)
- No Argo workflow overhead
- Local execution only
- Minimal resource usage

### Accuracy
- Uses identical logic to linter-man workflow
- Same validation rules and checks
- Consistent with CI/CD linter results
- Up-to-date with latest linter requirements