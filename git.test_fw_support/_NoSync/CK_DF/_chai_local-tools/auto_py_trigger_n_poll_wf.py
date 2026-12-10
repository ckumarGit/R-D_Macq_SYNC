#!/usr/bin/env python3
"""
Linter-man workflow submission and monitoring script for pod environment

This script:
1. Refreshes argo token using auto.py argowf refresh-token
2. Submits linter-man workflow (no parameters)
3. Extracts workflow ID from async response
4. Polls workflow status using argo CLI until completion
5. Exits when workflow reaches terminal state

Environment requirements:
- /workspace/cgmalpha.test_tools/scripts/auto.py available
- Environment variables: API_USER, AIRFLOWPASSWORD, INGESTION_API_ENDPOINT
"""

import os
import json
import time
import re
import requests
import subprocess
import sys
from datetime import datetime

# Add scripts directory to path for auto.py access
SCRIPTS_PATH = "/workspace/cgmalpha.test_tools/scripts"
if os.path.exists(SCRIPTS_PATH):
    sys.path.insert(0, SCRIPTS_PATH)

def refresh_argo_token():
    """Refresh argo authentication token using auto.py"""
    try:
        cmd = ["python3", os.path.join(SCRIPTS_PATH, "auto.py"), "argowf", "refresh-token"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        if result.returncode == 0:
            print("Argo token refreshed successfully")
            return True
        else:
            print(f"Token refresh failed: {result.stderr}")
            return False

    except Exception as e:
        print(f"Token refresh error: {e}")
        return False

def extract_workflow_id(response_text):
    """Extract workflow ID from PlatAPI submission response"""
    patterns = [
        (r"pass in this value to poll endpoint:\s*([^\s\n]+)", "async_polling_endpoint"),
        (r"(linter-man-\d{14}[a-zA-Z0-9]*)", "linter_workflow_direct"),
    ]

    for pattern, description in patterns:
        try:
            match = re.search(pattern, response_text, re.MULTILINE | re.IGNORECASE)
            if match:
                workflow_id = match.group(1).strip()
                return workflow_id
        except Exception:
            continue

    return None

def submit_linter_workflow():
    """Submit linter-man workflow with no parameters via PlatAPI"""
    username = os.getenv('API_USER') or os.getenv('EVEQA_USER', 'ckuma2')
    password = os.getenv('AIRFLOWPASSWORD') or os.getenv('EVEQA_PASSWORD')
    platapi_url = os.getenv('INGESTION_API_ENDPOINT')

    if not username or not password or not platapi_url:
        print("Missing required environment variables: API_USER, AIRFLOWPASSWORD, INGESTION_API_ENDPOINT")
        return None

    if not platapi_url.startswith('http'):
        platapi_url = f"https://{platapi_url}"

    submit_url = f"{platapi_url}/submitWF/wftmpl%2Flinter-man"

    form_data = {
        "namespace": "auth",
        "mode": "async",
        "quoteParams": "false",
        "params": "{}"
    }

    try:
        response = requests.post(
            url=submit_url,
            data=form_data,
            verify='/ca-bundle.crt',
            auth=(username, password),
            timeout=30
        )

        if response.status_code == 200:
            workflow_id = extract_workflow_id(response.text)
            if workflow_id:
                print(f"Workflow submitted: {workflow_id}")
                return workflow_id
            else:
                print("Failed to extract workflow ID from response")
                return None
        else:
            print(f"Submission failed: HTTP {response.status_code}")
            return None

    except Exception as e:
        print(f"Submission error: {e}")
        return None

def get_workflow_status(workflow_id, namespace="auth"):
    """Get workflow status using argo CLI"""
    try:
        # Try active workflow first
        cmd = ["argo", "get", workflow_id, "-n", namespace, "-o", "json"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

        if result.returncode == 0:
            workflow_data = json.loads(result.stdout)
            status = workflow_data.get("status", {})
            return {
                "success": True,
                "phase": status.get("phase", "Unknown"),
                "message": status.get("message", ""),
                "startedAt": status.get("startedAt", ""),
                "finishedAt": status.get("finishedAt", "")
            }
        else:
            # Try archived workflow
            cmd_archived = ["argo", "get", workflow_id, "-n", namespace, "--archived", "-o", "json"]
            result_archived = subprocess.run(cmd_archived, capture_output=True, text=True, timeout=30)

            if result_archived.returncode == 0:
                workflow_data = json.loads(result_archived.stdout)
                status = workflow_data.get("status", {})
                return {
                    "success": True,
                    "phase": status.get("phase", "Unknown"),
                    "message": status.get("message", ""),
                    "startedAt": status.get("startedAt", ""),
                    "finishedAt": status.get("finishedAt", ""),
                    "archived": True
                }
            else:
                return {"success": False, "error": "Workflow not found"}

    except Exception as e:
        return {"success": False, "error": str(e)}

def wait_for_workflow_completion(workflow_id, timeout_minutes=15):
    """Wait for workflow to complete using argo CLI polling"""
    print(f"Waiting for {workflow_id} to finish")

    start_time = time.time()
    timeout_seconds = timeout_minutes * 60
    terminal_states = ['Succeeded', 'Failed', 'Error']
    last_phase = None
    workflow_found = False

    while True:
        elapsed = time.time() - start_time

        if elapsed >= timeout_seconds:
            print("Timeout reached")
            return False

        status_result = get_workflow_status(workflow_id)

        if status_result.get("success"):
            workflow_found = True
            phase = status_result.get("phase", "Unknown")
            message = status_result.get("message", "")

            if phase in terminal_states:
                print(f"Workflow {workflow_id} completed with status: {phase}")
                if message:
                    print(f"Message: {message}")
                return phase == "Succeeded"
            else:
                if phase != last_phase:
                    print(f"Workflow status: {phase}")
                    last_phase = phase
        else:
            error_msg = status_result.get('error', 'Unknown error')
            if error_msg == "Workflow not found":
                if not workflow_found:
                    print("Waiting for workflow to appear in Argo...")
            else:
                print(f"Status check failed: {error_msg}")

        time.sleep(10)

def main():
    """Main execution flow"""
    print("Linter-man Workflow Submission and Monitoring")
    print("=" * 50)

    # Step 1: Refresh argo token
    print("Step 1: Refreshing argo authentication token...")
    if not refresh_argo_token():
        print("Failed to refresh argo token - continuing anyway")

    # Step 2: Submit workflow
    print("Step 2: Submitting linter-man workflow...")
    workflow_id = submit_linter_workflow()

    if not workflow_id:
        print("Failed to submit workflow")
        sys.exit(1)

    # Step 3: Monitor workflow
    print("Step 3: Monitoring workflow completion...")
    success = wait_for_workflow_completion(workflow_id)

    # Step 4: Final result
    if success:
        print("Workflow completed successfully")
        sys.exit(0)
    else:
        print("Workflow failed or timed out")
        sys.exit(1)

if __name__ == "__main__":
    main()