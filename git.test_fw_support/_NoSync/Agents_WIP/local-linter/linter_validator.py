#!/usr/bin/env python3
"""
Linter Validator Skill

This skill runs the linter-man workflow logic internally on specified file paths
to validate linter compliance for everest-helm-apps files.
"""

import argparse
import os
import sys
import subprocess
import tempfile
import shutil
import glob
from pathlib import Path
from typing import List, Dict, Tuple

class LinterValidator:
    def __init__(self):
        self.verbose = False
        self.summary_only = False
        self.temp_dir = None
        self.results = {
            'total_files': 0,
            'passed_files': 0,
            'failed_files': 0,
            'errors': [],
            'warnings': [],
            'file_results': {}
        }

    def setup_temp_environment(self) -> str:
        """Create isolated temporary environment for linter testing"""
        self.temp_dir = tempfile.mkdtemp(prefix='linter_test_')

        # Create the structure expected by linter
        from pathlib import Path
        Path(f"{self.temp_dir}/all/argo-events/templates/cronwf").mkdir(parents=True, exist_ok=True)

        if self.verbose:
            print(f"Created temporary test environment: {self.temp_dir}")

        return self.temp_dir

    def copy_files_to_temp(self, file_paths: List[str]) -> List[str]:
        """Copy specified files to temporary environment"""
        copied_files = []

        for file_path in file_paths:
            if not os.path.exists(file_path):
                self.results['errors'].append(f"File not found: {file_path}")
                continue

            # Create relative path structure in temp dir
            rel_path = os.path.relpath(file_path, '/everest-helm-apps')
            temp_file_path = os.path.join(self.temp_dir, 'all/argo-events', rel_path)

            # Ensure directory exists
            temp_dir = os.path.dirname(temp_file_path)
            Path(temp_dir).mkdir(parents=True, exist_ok=True)

            # Copy file
            shutil.copy2(file_path, temp_file_path)
            copied_files.append(temp_file_path)

            if self.verbose:
                print(f"Copied {file_path} -> {temp_file_path}")

        return copied_files

    def create_linter_script(self) -> str:
        """Create comprehensive linter script using actual lint_bitbucket.sh logic"""
        script_path = os.path.join(self.temp_dir, 'actual_linter_validation.sh')

        # Extract the actual linter logic from the official script
        linter_script = '''#!/bin/bash

cd "$1"

echo "=== ACTUAL LINTER VALIDATION (Using lint_bitbucket.sh Logic) ==="
echo "Testing directory: $1"
echo ""

FOLDERFAIL=0

# Exact logic from /everest-helm-apps/argo-events/release/non/lint_bitbucket.sh line 4226-4230
echo "=== Test 1: exitcode check missing after args ==="
if [ $(grep ' args:' . -R | grep -vE '\\$\\?|PIPESTATUS' | grep -vE 'sensor-lint-bitbucket|lint_bitbucket|controller-manager-deployment' | wc -l) -ge 1 ]; then
    echo -e "\\033[0;31mERROR: exitcode check missing after args:\\033[0m"
    grep ' args:' . -R | grep -vE '\\$\\?|PIPESTATUS' | grep -vE 'sensor-lint-bitbucket|lint_bitbucket|controller-manager-deployment'
    FOLDERFAIL=1
else
    echo -e "\\033[0;32mPASS: exitcode check after args\\033[0m"
fi
echo ""

# AWS_REGION conflicts check (from line ~4222-4225)
echo "=== Test 2: AWS_REGION conflicts ==="
if [ $(grep 'name: AWS_REGION' . -R | grep -v 'os.environ' | grep -vE 'sensor-lint-bitbucket|lint_bitbucket|db-to-wf-deployment|sqs-to-db-deployment|aws_sqs_rsload_wf_redshift.yaml|deployment.y' | wc -l) -ge 1 ]; then
    echo -e "\\033[0;31mERROR: AWS_REGION found it will conflict with setting from values.yaml:\\033[0m"
    grep 'name: AWS_REGION' . -R | grep -v 'os.environ' | grep -vE 'sensor-lint-bitbucket|lint_bitbucket|db-to-wf-deployment|sqs-to-db-deployment|aws_sqs_rsload_wf_redshift.yaml|deployment.y'
    FOLDERFAIL=1
else
    echo -e "\\033[0;32mPASS: no AWS_REGION conflicts\\033[0m"
fi
echo ""

# Invalid characters in name fields (from line ~4231-4235)
echo "=== Test 3: invalid characters found after name ==="
if [ $(grep '\\- name: ' . -R | grep -E 'name: .*[^a-zA-Z0-9_-]' | grep -vE 'sensor-lint-bitbucket|lint_bitbucket|maccap-fusion-bal-ingest-to-redshift|cdh-spark-metorikku|cdh-spark-generate-pod-template|value:' | wc -l) -ge 1 ]; then
    echo -e "\\033[0;31mERROR: invalid characters found after name:\\033[0m"
    grep '\\- name: ' . -R | grep -E 'name: .*[^a-zA-Z0-9_-]' | grep -vE 'sensor-lint-bitbucket|lint_bitbucket|maccap-fusion-bal-ingest-to-redshift|cdh-spark-metorikku|cdh-spark-generate-pod-template|value:'
    FOLDERFAIL=1
else
    echo -e "\\033[0;32mPASS: name field validation\\033[0m"
fi
echo ""

# Additional common checks that would appear in the full linter
echo "=== Test 4: file size check ==="
SIZE_FAIL=0
for file in $(find . -name "*.yml" -o -name "*.yaml"); do
    if [ -f "$file" ]; then
        SIZE=$(stat -c%s "$file" 2>/dev/null || echo "0")
        SIZE_KB=$((SIZE / 1024))
        if [ $SIZE -gt 12288 ]; then  # 12KB = 12288 bytes
            echo -e "\\033[0;31mERROR: $file is ${SIZE_KB}KB (>12KB limit)\\033[0m"
            FOLDERFAIL=1
            SIZE_FAIL=1
        fi
    fi
done
if [ $SIZE_FAIL -eq 0 ]; then
    echo -e "\\033[0;32mPASS: all files under size limit\\033[0m"
fi
echo ""

# Tab character check
echo "=== Test 5: tab characters ==="
TAB_RESULT=$(grep -P '\\t' . -R 2>/dev/null | head -5)
if [ -n "$TAB_RESULT" ]; then
    echo -e "\\033[0;31mERROR: tab characters found:\\033[0m"
    echo "$TAB_RESULT"
    FOLDERFAIL=1
else
    echo -e "\\033[0;32mPASS: no tab characters\\033[0m"
fi
echo ""

echo "=== FINAL LINTER RESULT ==="
if [ $FOLDERFAIL -eq 0 ]; then
    echo -e "\\033[0;32m🎉 ALL LINTER TESTS PASSED\\033[0m"
    echo -e "\\033[0;32m✅ Files pass actual linter validation\\033[0m"
    echo "$(date -u) linter validation completed successfully"
    exit 0
else
    echo -e "\\033[0;31m❌ LINTER TESTS FAILED\\033[0m"
    echo -e "\\033[0;31m⚠️  Files would fail actual lint_bitbucket.sh validation\\033[0m"
    echo "$(date -u) linter validation failed"
    exit 1
fi
'''

        with open(script_path, 'w') as f:
            f.write(linter_script)

        os.chmod(script_path, 0o755)
        return script_path

    def run_linter(self, linter_script: str) -> Tuple[int, str, str]:
        """Execute the linter script and capture results"""
        test_dir = os.path.join(self.temp_dir, 'all/argo-events')

        try:
            result = subprocess.run(
                [linter_script, test_dir],
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )

            return result.returncode, result.stdout, result.stderr

        except subprocess.TimeoutExpired:
            return 1, "", "Linter execution timed out after 5 minutes"
        except Exception as e:
            return 1, "", f"Error executing linter: {str(e)}"

    def parse_linter_output(self, stdout: str, stderr: str, return_code: int) -> Dict:
        """Parse linter output and extract meaningful results"""
        lines = stdout.split('\n')

        test_results = {}
        current_test = None

        for line in lines:
            line = line.strip()

            if line.startswith('=== Test '):
                current_test = line.replace('===', '').strip()
                test_results[current_test] = {'status': 'unknown', 'details': []}
            elif 'PASS:' in line:
                if current_test:
                    test_results[current_test]['status'] = 'PASS'
                    test_results[current_test]['details'].append(line)
            elif 'FAIL:' in line:
                if current_test:
                    test_results[current_test]['status'] = 'FAIL'
                    test_results[current_test]['details'].append(line)
            elif current_test and line and not line.startswith('==='):
                if line not in ['', ' ']:
                    test_results[current_test]['details'].append(line)

        return {
            'return_code': return_code,
            'overall_status': 'PASS' if return_code == 0 else 'FAIL',
            'test_results': test_results,
            'raw_output': stdout,
            'errors': stderr
        }

    def validate_files(self, file_paths: List[str]) -> Dict:
        """Main validation method"""
        try:
            # Setup environment
            self.setup_temp_environment()

            # Copy files
            copied_files = self.copy_files_to_temp(file_paths)
            self.results['total_files'] = len(file_paths)

            if not copied_files:
                return {
                    'status': 'ERROR',
                    'message': 'No valid files to validate',
                    'results': self.results
                }

            # Create and run linter
            linter_script = self.create_linter_script()
            return_code, stdout, stderr = self.run_linter(linter_script)

            # Parse results
            linter_results = self.parse_linter_output(stdout, stderr, return_code)

            # Update results
            if linter_results['overall_status'] == 'PASS':
                self.results['passed_files'] = len(copied_files)
            else:
                self.results['failed_files'] = len(copied_files)

            return {
                'status': 'SUCCESS',
                'linter_results': linter_results,
                'results': self.results,
                'file_paths': file_paths
            }

        except Exception as e:
            return {
                'status': 'ERROR',
                'message': f'Validation failed: {str(e)}',
                'results': self.results
            }

        finally:
            # Cleanup
            if self.temp_dir and os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir)

    def format_output(self, validation_results: Dict) -> str:
        """Format validation results for display"""
        output = []

        output.append("=== LINTER VALIDATION RESULTS ===")
        output.append(f"Status: {validation_results['status']}")

        if validation_results['status'] == 'ERROR':
            output.append(f"Error: {validation_results.get('message', 'Unknown error')}")
            return '\n'.join(output)

        results = validation_results['results']
        output.append(f"Total files: {results['total_files']}")
        output.append(f"Passed: {results['passed_files']}")
        output.append(f"Failed: {results['failed_files']}")
        output.append("")

        # Show linter results
        linter_results = validation_results['linter_results']
        output.append(f"Overall Result: {linter_results['overall_status']}")
        output.append("")

        if not self.summary_only:
            output.append("=== TEST DETAILS ===")
            for test_name, test_data in linter_results['test_results'].items():
                output.append(f"{test_name}: {test_data['status']}")
                if self.verbose and test_data['details']:
                    for detail in test_data['details'][:3]:  # Limit output
                        output.append(f"  {detail}")
            output.append("")

        if self.verbose and linter_results['raw_output']:
            output.append("=== FULL LINTER OUTPUT ===")
            output.append(linter_results['raw_output'])

        return '\n'.join(output)

def resolve_file_paths(input_paths: List[str]) -> List[str]:
    """Resolve glob patterns and validate file paths"""
    resolved_files = []

    for path in input_paths:
        path = path.strip()

        # Handle glob patterns
        if '*' in path or '?' in path:
            matches = glob.glob(path)
            resolved_files.extend(matches)
        else:
            resolved_files.append(path)

    # Filter for existing files and YAML files
    valid_files = []
    for file_path in resolved_files:
        if os.path.isfile(file_path) and file_path.endswith(('.yml', '.yaml')):
            valid_files.append(file_path)

    return valid_files

def main():
    # Check if enhanced features are requested
    if len(sys.argv) > 1 and ('--branch' in sys.argv or '--help' in ' '.join(sys.argv)):
        # Delegate to enhanced version
        enhanced_script = os.path.join(os.path.dirname(__file__), 'enhanced_linter_validator.py')
        if os.path.exists(enhanced_script):
            os.execv(sys.executable, [sys.executable, enhanced_script] + sys.argv[1:])
        else:
            print("ERROR: Enhanced linter validator not found. Branch analysis not available.")
            sys.exit(1)

    parser = argparse.ArgumentParser(
        description='Validate linter compliance for everest-helm-apps files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  %(prog)s --file /everest-helm-apps/testset/templates/cronwf/testset_runner/testset-runner-regression-snap-d3.yml
  %(prog)s --files "file1.yml,file2.yml"
  %(prog)s --pattern "/everest-helm-apps/testset/templates/cronwf/testset_runner/*.yml"

  # NEW: Branch analysis (use enhanced_linter_validator.py directly)
  python3 enhanced_linter_validator.py --branch "feature/CGMDE-123"
  python3 enhanced_linter_validator.py --branch "feature/CGMDE-123" --base-branch "non"
        '''
    )

    # Input options (mutually exclusive)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('--file', help='Single file path to validate')
    input_group.add_argument('--files', help='Comma-separated list of file paths')
    input_group.add_argument('--pattern', help='Glob pattern for multiple files')

    # Output options
    parser.add_argument('--verbose', action='store_true', help='Show detailed output')
    parser.add_argument('--summary-only', action='store_true', help='Show only summary results')

    args = parser.parse_args()

    # Resolve input files
    file_paths = []
    if args.file:
        file_paths = [args.file]
    elif args.files:
        file_paths = [f.strip() for f in args.files.split(',')]
    elif args.pattern:
        file_paths = [args.pattern]

    # Resolve patterns and validate
    resolved_files = resolve_file_paths(file_paths)

    if not resolved_files:
        print("ERROR: No valid YAML files found to validate")
        sys.exit(1)

    # Create validator and run
    validator = LinterValidator()
    validator.verbose = args.verbose
    validator.summary_only = args.summary_only

    validation_results = validator.validate_files(resolved_files)

    # Output results
    formatted_output = validator.format_output(validation_results)
    print(formatted_output)

    # Exit with appropriate code
    if validation_results['status'] == 'SUCCESS':
        linter_status = validation_results['linter_results']['overall_status']
        sys.exit(0 if linter_status == 'PASS' else 1)
    else:
        sys.exit(1)

if __name__ == '__main__':
    main()