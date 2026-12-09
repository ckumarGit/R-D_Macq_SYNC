#!/usr/bin/env python
"""
Pre-requisit: export PYTHONPATH=~ckuma2/SourceTree/test_tools/testset_lib 

Jira Writer Agent Tool
---------------------
This script automates the creation of local files for Jira story tickets using requirements, reference Jira tickets, and optional Confluence links.

Agent Mode Usage:
        python jira-writer.py --agent --prompt prompt
        python jira-writer.py --agent --prompt prompt --use-llm

The prompt file should be in YAML format, for example:

        requirements:
            text: |
                Eliminate hard coding of credentials. Values must be derived from argo workflow and passed as environment variables.
            confluence_links:
                - https://confluence.company.com/display/PROJ/Solution+Design
                - https://confluence.company.com/display/PROJ/Architecture
        jira_references:
            - CGMDE-62227
            - CGMDE-59416
        output_dir: ./Jira_Writer/generated_tickets/

Features:
- Reads requirements text and/or requirement-related Confluence links from the prompt file.
- Fetches Jira ticket summaries and descriptions for all referenced tickets.
- Downloads Confluence content as PDFs for reference.
- Generates a new local file for the next ticket in the specified output directory, including requirements, Jira ticket info, and Confluence PDFs.

Legacy CLI mode for ticket stats is still available (see code for details).
"""

import os
import yaml
import openai
import requests
from pathlib import Path
from testset_lib_jira import JiraClient  # pytype: disable=import-error
from testset_lib_logger import logger


def call_openai_llm(prompt, model="gpt-3.5-turbo", max_tokens=512):
    """
    Calls the OpenAI Chat API with the given prompt and returns the response text.
    Requires OPENAI_API_KEY to be set in the environment.
    """
    logger.info("Calling OpenAI LLM...")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error("OPENAI_API_KEY environment variable not set.")
        raise RuntimeError("OPENAI_API_KEY environment variable not set.")
    openai.api_key = api_key
    response = openai.ChatCompletion.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        temperature=0.7
    )
    logger.info("OpenAI LLM call complete.")
    return response.choices[0].message["content"].strip()


# --- Confluence PDF logic moved to a separate module (to be implemented later) ---
def load_prompt_yaml(prompt_path):
    """
    Loads the YAML prompt file containing requirements, Jira references, and output directory.
    """
    logger.info(f"Loading prompt YAML from: {prompt_path}")
    with open(prompt_path, 'r') as f:
        data = yaml.safe_load(f)
    logger.info(f"Loaded prompt YAML: {data}")
    return data
def get_jira_ticket_info(jira_client, ticket_id):
    """
    Fetches summary, description, and test steps (if test case) for a given Jira ticket ID.
    """
    logger.info(f"Fetching Jira ticket info for: {ticket_id}")
    jql = f'key = {ticket_id}'
    try:
        issues = jira_client.get_jira_query_results(jql)
        if not issues:
            logger.warning(f"No issues found for Jira ticket: {ticket_id}")
            return None
        issue = issues[0]
        fields = issue.get('fields', {})
        summary = fields.get('summary', '(No summary)')
        description = fields.get('description', '(No description)')
        issuetype = fields.get('issuetype', {}).get('name', '').lower()
        test_steps = []
        # Check for Zephyr or Xray test steps (common Jira test management plugins)
        # Zephyr: customfield_* for steps, Xray: 'steps' field
        if issuetype in ['test', 'test case', 'testcase']:
            # Try Zephyr customfield
            zephyr_steps = fields.get('customfield_12345')  # Replace with actual customfield id if known
            if zephyr_steps and isinstance(zephyr_steps, list):
                for step in zephyr_steps:
                    test_steps.append({
                        'action': step.get('step'),
                        'data': step.get('data'),
                        'expected': step.get('result')
                    })
            # Try Xray steps
            xray_steps = fields.get('steps')
            if xray_steps and isinstance(xray_steps, list):
                for step in xray_steps:
                    test_steps.append({
                        'action': step.get('action'),
                        'data': step.get('data'),
                        'expected': step.get('result') or step.get('expected_result')
                    })
        logger.info(f"Got Jira info for {ticket_id}: {summary} (steps: {len(test_steps)})")
        return {'id': ticket_id, 'summary': summary, 'description': description, 'issuetype': issuetype, 'test_steps': test_steps}
    except Exception as e:
        logger.error(f"Error handling Jira ticket {ticket_id}: {e}")
        return None
def write_ticket_file(output_dir, ticket_number, requirements, jira_infos, confluence_pdfs, llm_content=None):
    """
    Writes a new ticket file with requirements, Jira ticket info, Confluence PDF references, and optional LLM-generated content.
    """
    logger.info(f"Writing ticket file to: {output_dir}")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    file_path = Path(output_dir) / f"ticket-{ticket_number}"
    with open(file_path, 'w') as f:
        f.write(f"# Requirements\n{requirements}\n\n")
        for info in jira_infos:
            f.write(f"## Reference Ticket: {info['id']}\nSummary: {info['summary']}\nDescription: {info['description']}\n\n")
        if confluence_pdfs:
            f.write("## Confluence References (PDFs saved):\n")
            for pdf in confluence_pdfs:
                f.write(f"- {pdf}\n")
        if llm_content:
            f.write("\n## LLM Generated Ticket Content\n")
            f.write(llm_content)
    logger.info(f"Created {file_path}")





import re
import yaml
from pathlib import Path

def extract_jira_ids_from_text(text):
    # Matches CGMDE-12345 or similar
    return set(re.findall(r'[A-Z]+-\d+', text))

def get_all_related_jira_ids(jira_client, jira_ids):
    """
    For each Jira ID:
      - If Epic, get all issues in Epic
      - For each Story, get sub-tasks
    Returns a set of all unique IDs in logical order (Epic > Story > Sub-task)
    """
    all_ids = []
    seen = set()
    def add_id(jid):
        if jid not in seen:
            all_ids.append(jid)
            seen.add(jid)

    for jid in jira_ids:
        if not jid or str(jid).strip().lower() == 'none':
            continue
        jql = f'key = {jid}'
        issues = jira_client.get_jira_query_results(jql)
        if not issues:
            continue
        issue = issues[0]
        fields = issue.get('fields', {})
        issuetype = fields.get('issuetype', {}).get('name', '').lower()
        add_id(jid)
        if issuetype == 'epic':
            # Get all issues in this Epic
            epic_jql = f'"Epic Link" = {jid}'
            epic_issues = jira_client.get_jira_query_results(epic_jql)
            for story in epic_issues:
                story_id = story['key']
                add_id(story_id)
                story_type = story.get('fields', {}).get('issuetype', {}).get('name', '').lower()
                if story_type == 'story':
                    # Get sub-tasks for this story
                    subtasks = story.get('fields', {}).get('subtasks', [])
                    for sub in subtasks:
                        sub_id = sub.get('key')
                        add_id(sub_id)
        elif issuetype == 'story':
            # Get sub-tasks for this story
            subtasks = fields.get('subtasks', [])
            for sub in subtasks:
                sub_id = sub.get('key')
                add_id(sub_id)
        elif issuetype in ['test plan', 'test set', 'test execution']:
            logger.info(f"Detected Jira ticket {jid} of type '{issuetype}'. Attempting to extract test cases.")
            # if issuetype == 'test execution':
            #     logger.info(f"Full fields for {jid}: {fields}")
            test_case_ids = []
            # For test execution, extract testKey from customfield_23956 (list of dicts)
            if issuetype == 'test execution':
                logger.info(f"customfield_23956 value for {jid}: {fields.get('customfield_23956')}")
                if 'customfield_23956' in fields and isinstance(fields['customfield_23956'], list):
                    for tc in fields['customfield_23956']:
                        tc_id = tc.get('testKey')
                        if tc_id:
                            test_case_ids.append(tc_id)
            # For test plan, extract test case IDs from customfield_23967 (list of strings)
            if issuetype == 'test plan' and 'customfield_23967' in fields and isinstance(fields['customfield_23967'], list):
                for tc_id in fields['customfield_23967']:
                    if tc_id:
                        test_case_ids.append(tc_id)
            # Only extract test cases from customfield_23947 (test execution) and customfield_23967 (test plan)
            logger.info(f"Found {len(test_case_ids)} test cases in {jid}.")
            # For each test case, add its ID and any sub-tasks
            for tc_id in test_case_ids:
                add_id(tc_id)
                # Get sub-tasks for each test case
                tc_jql = f'key = {tc_id}'
                tc_issues = jira_client.get_jira_query_results(tc_jql)
                if tc_issues:
                    tc_issue = tc_issues[0]
                    tc_fields = tc_issue.get('fields', {})
                    subtasks = tc_fields.get('subtasks', [])
                    for sub in subtasks:
                        sub_id = sub.get('key')
                        add_id(sub_id)
    return all_ids

def update_prompt_jira_references(prompt_path, new_jira_ids):
    import re
    # Read the file as text
    with open(prompt_path, 'r') as f:
        content = f.read()
    # Build the new jira_references YAML block
    new_block = 'jira_references:\n' + ''.join([f'- {jid}\n' for jid in new_jira_ids])
    # Replace the jira_references block using regex
    content_new = re.sub(r'jira_references:\n(?:[ \t]*-.*\n)+', new_block + '\n', content)
    with open(prompt_path, 'w') as f:
        f.write(content_new)



if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Jira Writer Agent Tool: Generate a single file with details for all referenced Jira tickets.")
    parser.add_argument('--prompt', type=str, default='./input/prompt', help='Path to prompt YAML file')
    args, unknown = parser.parse_known_args()

    prompt_file_path = args.prompt if args.prompt else './input/prompt'
    logger.info(f"Script started. Prompt file: {prompt_file_path}")

    prompt_data = load_prompt_yaml(prompt_file_path)
    jira_refs = prompt_data.get('jira_references', [])
    output_dir = prompt_data.get('output_dir', './generated_tickets/')
    logger.info(f"Jira references: {jira_refs}")
    logger.info(f"Output directory: {output_dir}")

    logger.info("Instantiating JiraClient...")
    try:
        jira_client = JiraClient()
        # Try a simple query to check credentials and connectivity
        test_query = jira_client.get_jira_query_results('key=CGMDE-1')
    except Exception as e:
        logger.error("Failed to connect to Jira. Please check your Jira credentials and environment variables.")
        logger.error(f"Error details: {e}")
        # Log current env values (mask token)
        jira_url = os.environ.get('JIRA_URL', None)
        jira_user = os.environ.get('JIRA_USER', None)
        jira_token = os.environ.get('JIRA_API_TOKEN', None)
        jira_password = os.environ.get('JIRA_PASSWORD', None)
        if jira_token:
            jira_token_masked = jira_token[:2] + '...' + jira_token[-2:]
        elif jira_password:
            jira_token_masked = jira_password[:2] + '...' + jira_password[-2:]
        else:
            jira_token_masked = None
        logger.error(f"Current JIRA_URL: {jira_url}")
        logger.error(f"Current JIRA_USER: {jira_user}")
        logger.error(f"Current JIRA_API_TOKEN (or JIRA_PASSWORD): {jira_token_masked}")
        logger.error("Required environment variables: JIRA_URL, JIRA_USER, JIRA_API_TOKEN (or JIRA_PASSWORD)")
        logger.error("Example:")
        logger.error("  export JIRA_URL=https://yourcompany.atlassian.net")
        logger.error("  export JIRA_USER=your.email@company.com")
        logger.error("  export JIRA_API_TOKEN=your_api_token")
        exit(1)
    # Expand jira_refs to include test cases from testplan/testset
    expanded_jira_ids = get_all_related_jira_ids(jira_client, jira_refs)
    ticket_details = []
    for ref in expanded_jira_ids:
        info = get_jira_ticket_info(jira_client, ref)
        if info:
            ticket_details.append(info)
        else:
            logger.warning(f"No details found for Jira ticket: {ref}")

    # Write all ticket details to a single file in a user-friendly format
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    output_file = Path(output_dir) / "jira_ticket_details.txt"
    with open(output_file, 'w') as f:
        f.write("Jira Ticket Details\n===================\n\n")
        for info in ticket_details:
            f.write(f"Ticket: {info['id']}\n")
            f.write(f"Summary: {info['summary']}\n")
            f.write(f"Description: {info['description']}\n")
            if info.get('issuetype') in ['test', 'test case', 'testcase'] and info.get('test_steps'):
                f.write("Test Steps:\n")
                for idx, step in enumerate(info['test_steps'], 1):
                    f.write(f"  Step {idx}:\n")
                    f.write(f"    Action: {step.get('action','')}\n")
                    f.write(f"    Data: {step.get('data','')}\n")
                    f.write(f"    Expected: {step.get('expected','')}\n")
            f.write("-"*40 + "\n\n")
    logger.info(f"Wrote all ticket details to {output_file}")

    # ...existing code for CLI mode...
