# Linter Validator Skill - Examples

## Basic Usage Examples

### Single File Validation
```bash
/test_tools/.claude/skills/linter-validator/linter_validator.py --file /everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner-regression-snap-d3.yml
```

### Multiple Files Validation
```bash
/test_tools/.claude/skills/linter-validator/linter_validator.py --files "/everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner-regression-snap-d3.yml,/everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner-regression-snap-d4.yml"
```

### Pattern-Based Validation
```bash
/test_tools/.claude/skills/linter-validator/linter_validator.py --pattern "/everest-helm-apps/testset/templates/cronwf/testset_runner/*.yml"
```

### Verbose Output
```bash
/test_tools/.claude/skills/linter-validator/linter_validator.py --file path/to/file.yml --verbose
```

## Sample Output

### Successful Validation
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
Test 3: invalid characters found after name: PASS
Test 4: file size check: PASS
Test 5: tab characters: PASS
```

### Failed Validation Example
```
=== LINTER VALIDATION RESULTS ===
Status: SUCCESS
Total files: 1
Passed: 0
Failed: 1

Overall Result: FAIL

=== TEST DETAILS ===
Test 1: exitcode check missing after args: FAIL
  ERROR: exitcode check missing after args:
  /path/to/file.yml:126:        - -c
Test 2: AWS_REGION conflicts: PASS
Test 3: invalid characters found after name: PASS
Test 4: file size check: PASS
Test 5: tab characters: PASS
```

## Integration with Claude Code

When using with Claude Code's Skill tool:

```bash
# From Claude Code session
Skill tool: linter-validator
Arguments: --files "file1.yml,file2.yml" --verbose
```

## Use Cases

1. **Pre-commit validation**: Check files before committing
2. **Post-fix verification**: Validate fixes work correctly
3. **Bulk validation**: Check entire directories
4. **CI/CD integration**: Automated validation in pipelines

## Key Features

- Uses actual lint_bitbucket.sh logic (lines 4226-4235)
- Isolated testing environment
- Immediate feedback
- No Argo workflow overhead
- Consistent with production linter results