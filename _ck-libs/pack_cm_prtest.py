"""
Usage:
    python pack_cm_prtest.py [target_directory]

Description:
    This script generates a Kubernetes ConfigMap YAML file from all Python files (excluding test files and itself) in the specified target directory.
    If no directory is provided, it uses the directory where this script is located.

Example:
    python pack_cm_prtest.py /path/to/your/scripts
    # or simply
    python pack_cm_prtest.py
"""

import os
import sys
from pathlib import Path

def get_target_directory():
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).resolve()
    return Path(__file__).parent.resolve()

def get_configmap_name(directory: Path) -> str:
    return f"{directory.name.replace('_', '-')}-pr-test.yaml"

def collect_python_files(directory: Path):
    current_script = Path(__file__).name
    return [f for f in directory.glob('*.py') if not f.name.startswith('test_') and f.name != current_script]

def main():
    target_dir = get_target_directory()
    configmap_name = get_configmap_name(target_dir)
    py_files = collect_python_files(target_dir)

    configmap_lines = [
        "kind: ConfigMap",
        "apiVersion: v1",
        "metadata:",
        f"  name: {target_dir.name.replace('_', '-')}-pr-test",
        "  namespace: auth",
        "  annotations:",
        "    argocd.argoproj.io/sync-options: Replace=true",
        "data:",
    ]

    for py_file in py_files:
        configmap_lines.append(f"  {py_file.name}: | #py")
        with py_file.open('r') as f:
            for line in f:
                configmap_lines.append(f"    {line.rstrip()}")

    with open(configmap_name, 'w') as out:
        out.write('\n'.join(configmap_lines) + '\n')
    print(f"ConfigMap written to {configmap_name}")

if __name__ == "__main__":
    main()
