"""
Usage:
    python pack_cm_prtest.py [target_directory]

Description:
    This script generates a Kubernetes ConfigMap YAML file from automation text files
    (Python/Robot/JSON/YAML, excluding test Python files and itself) in the
    specified target directory.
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
    return f"{directory.name.replace('_', '-')}-chai-test.yaml"

def collect_pack_files(directory: Path):
    current_script = Path(__file__).name
    allowed_suffixes = {'.py', '.robot', '.json', '.yml', '.yaml'}
    files = []

    for file_path in directory.iterdir():
        if not file_path.is_file():
            continue
        if file_path.name == current_script:
            continue
        if file_path.suffix.lower() not in allowed_suffixes:
            continue
        if file_path.suffix.lower() == '.py' and file_path.name.startswith('test_'):
            continue
        files.append(file_path)

    return sorted(files, key=lambda p: p.name)

def main():
    target_dir = get_target_directory()
    configmap_name = get_configmap_name(target_dir)
    source_files = collect_pack_files(target_dir)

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

    for source_file in source_files:
        configmap_lines.append(f"  {source_file.name}: |")
        with source_file.open('r') as f:
            for line in f:
                configmap_lines.append(f"    {line.rstrip()}")

    with open(configmap_name, 'w') as out:
        out.write('\n'.join(configmap_lines) + '\n')
    print(f"ConfigMap written to {configmap_name}")

if __name__ == "__main__":
    main()
