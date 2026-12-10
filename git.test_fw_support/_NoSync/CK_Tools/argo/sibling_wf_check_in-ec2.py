#!/usr/bin/env python3
"""
Test script for sibling-workflow detection logic.

Run on the EC2 worker node. Uses kubectl — no Python kubernetes module needed.

Usage:
    python3 test_sibling_wf_check_in-ec2.py <workflow_name>

Example:
    python3 test_sibling_wf_check_in-ec2.py testset-runner-regression-chai-rls-x7k2p
"""

import json
import os
import subprocess
import sys


def _get_workflow_name(arg: str) -> str:
    return arg or os.environ.get('WORKFLOW_NAME', '').strip()


def _derive_prefix(workflow_name: str) -> str:
    parts = workflow_name.rsplit('-', 1)
    return parts[0] if len(parts) == 2 else workflow_name


def _list_all_workflows(namespace: str = 'auth') -> list:
    proc = subprocess.Popen(
        ['kubectl', 'get', 'workflows', '-n', namespace, '-o', 'json'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    stdout, stderr = proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"kubectl failed: {stderr.decode().strip()}")
    data = json.loads(stdout.decode())
    return [
        {
            'name': wf['metadata']['name'],
            'phase': wf.get('status', {}).get('phase', 'Unknown'),
        }
        for wf in data.get('items', [])
    ]


def check_no_sibling_workflow(workflow_name: str) -> tuple:
    """Fetch all workflows, filter to prefix, print findings, return (safe: bool, reason: str).

    safe=True  → no sibling with same template prefix is Running.
    safe=False → a sibling is running, workflow_name is empty, or the k8s call failed.
    """
    if not workflow_name:
        return False, 'workflow_name is empty — cannot confirm safety'

    prefix = _derive_prefix(workflow_name)

    try:
        all_wfs = _list_all_workflows()
    except Exception as exc:
        return False, f"workflow listing failed: {exc}"

    related = [
        w for w in all_wfs
        if w['phase'] == 'Running' and w['name'].startswith(prefix)
    ]

    print(f"Prefix          : {prefix}")
    print(f"Matching running: {len(related)}")
    for wf in related:
        marker = "<-- current" if wf['name'] == workflow_name else "<-- sibling"
        print(f"  {wf['name']}  {marker}")
    if not related:
        print("  (none running with this prefix)")

    siblings = [w['name'] for w in related if w['name'] != workflow_name]
    if siblings:
        return False, f"active sibling workflow(s): {siblings}"
    return True, 'ok'


if __name__ == '__main__':
    wf_name = _get_workflow_name(sys.argv[1] if len(sys.argv) > 1 else '')

    print(f"Workflow name   : {wf_name or '(not set)'}")
    print()

    safe, reason = check_no_sibling_workflow(wf_name)

    print()
    print(f"Safe to delete  : {safe}")
    print(f"Reason          : {reason}")
