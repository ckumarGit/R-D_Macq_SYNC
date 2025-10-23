#!/usr/bin/env python3
"""
k_apply_with_checks.py

This script processes a Kubernetes YAML file (ConfigMap, CronWorkflow, WorkflowTemplate, etc.) and applies the following checks and modifications before running 'kubectl apply -f <filename>':

1. Ensures the resource name starts with 'testset-', and is immediately followed by the username (e.g., 'testset-chai-alfa-beta').
2. For kind: CronWorkflow, ensures 'suspend: true' is present and 'suspend: false' is not.
3. Removes lines starting with '{{ if' and '(eq .Values.'
4. Removes lines '{{ end }}' or '{{end}}'
5. Removes any '{{`}}' or '{{`}}`' patterns, e.g., '${{`{{`}} ... {{`}}`}}' becomes '${{ ... }}'
6. If any check fails, does not run 'kubectl apply' and notifies the user.

Usage:
    python k_apply_with_checks.py <filename.yml|yaml>
"""
import sys
import re
import subprocess
from pathlib import Path
import yaml

def error(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)

def load_yaml(filename):
    with open(filename, 'r') as f:
        docs = list(yaml.safe_load_all(f))
    return docs

def process_lines(lines):
    new_lines = []
    for line in lines:
        # Remove lines starting with '{{ if' or '(eq .Values.'
        if re.match(r'\s*\{\{ if', line) or re.match(r'\s*\(eq \\.Values\.', line):
            continue
        # Remove lines '{{ end }}' or '{{end}}'
        if re.match(r'\s*\{\{ ?end ?\}\}', line):
            continue
        # Remove '{{`}}' and '{{`}}`' patterns
        line = re.sub(r'\$\{\{`\{\{`}}', '${{', line)
        line = re.sub(r'\{\{`}}`}}', '}}', line)
        line = line.rstrip()  # Remove trailing spaces
        new_lines.append(line)
    return new_lines

def check_and_patch_yaml(yaml_obj, username):
    kind = yaml_obj.get('kind', '')
    metadata = yaml_obj.get('metadata', {})
    name = metadata.get('name', '')
    # Enforce: name must start with 'testset-' and be immediately followed by username
    expected_prefix = f"testset-{username}-"
    # Build new name regardless of current format
    base_name = name
    if base_name.startswith('testset-'):
        base_name = base_name[len('testset-'):]
    username_prefix = f"{username}-"
    if base_name.startswith(username_prefix):
        base_name = base_name[len(username_prefix):]
    new_name = expected_prefix + base_name
    if name != new_name:
        print(f"Resource name '{name}' updated to '{new_name}' to match expected prefix.")
        # Recursively replace all string values matching old name with new name
        def replace_name(obj):
            if isinstance(obj, dict):
                return {k: replace_name(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [replace_name(i) for i in obj]
            elif isinstance(obj, str):
                return obj.replace(name, new_name)
            else:
                return obj
        yaml_obj = replace_name(yaml_obj)
    return yaml_obj
    # For CronWorkflow, ensure 'suspend: true' is present (case-insensitive), and auto-correct if needed
    if kind == 'CronWorkflow':
        spec = yaml_obj.get('spec', {})
        # Check for 'suspend' key, case-insensitive
        suspend_key = None
        for k in spec.keys():
            if k.lower() == 'suspend':
                suspend_key = k
                break
        if suspend_key:
            suspend_val = spec[suspend_key]
            # If suspend is False (any case), set to True
            if isinstance(suspend_val, str):
                if suspend_val.strip().lower() == 'false':
                    spec[suspend_key] = True
                elif suspend_val.strip().lower() != 'true':
                    spec[suspend_key] = True
            elif suspend_val is not True:
                spec[suspend_key] = True
        else:
            # If suspend not present, add it as True
            spec['suspend'] = True
        yaml_obj['spec'] = spec
    return yaml_obj

def main():
    if len(sys.argv) != 2:
        print("Usage: python k_apply_with_checks.py <filename.yml|yaml>")
        sys.exit(1)
    filename = sys.argv[1]
    if not Path(filename).exists():
        error(f"File '{filename}' does not exist.")
    # Read file as text for line-based processing
    with open(filename, 'r') as f:
        lines = f.readlines()
    # Remove unwanted lines and patterns
    lines = process_lines(lines)
    # Write to an _updated file
    updated_file = re.sub(r'(\.ya?ml)$', r'_updated\1', filename, flags=re.IGNORECASE)
    with open(updated_file, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    # Load YAML for checks
    try:
        docs = list(yaml.safe_load_all('\n'.join(lines)))
    except Exception as e:
        error(f"YAML parsing failed: {e}")
    # Ask for username
    username = 'chai'
    if not username:
        username = input("Enter your username (for name check): ").strip()
    updated_docs = []
    for doc in docs:
        if not doc:
            continue
        updated_docs.append(check_and_patch_yaml(doc, username))
    # Write updated YAML to file
    with open(updated_file, 'w') as f:
        yaml.dump_all(updated_docs, f, default_flow_style=False)
    # For CronWorkflow, ensure 'suspend: false' is not present
    with open(updated_file, 'r') as f:
        text = f.read()
        if re.search(r'suspend:\s*false', text):
            error("'suspend: false' found in CronWorkflow. Please set to 'suspend: true'.")
    # All checks passed, run kubectl apply on the _updated file
    print(f"Running: kubectl apply -f {updated_file}")
    try:
        subprocess.run(['kubectl', 'apply', '-f', updated_file], check=True)
    except subprocess.CalledProcessError as e:
        error(f"kubectl apply failed: {e}")
    print(f"kubectl apply succeeded. Updated file saved as: {updated_file}")

if __name__ == '__main__':
    main()
