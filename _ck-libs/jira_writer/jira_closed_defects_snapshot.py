#!/usr/bin/env python3
"""
Script to query Jira for closed Defect tickets (excluding Epics) with 'snapshot' in summary or description, excluding certain reporters and summary keywords, and output summary and description to a plain text file.
"""
import os
from pathlib import Path
from testset_lib_jira import JiraClient  # pytype: disable=import-error
from testset_lib_logger import logger

def main():
    # Jira JQL query as specified
    jql = (
        "status = closed "
        "AND Type NOT IN ('Epic') "
        "AND (summary ~ \"snapshot\" OR description ~ \"snapshot\") "
        "AND Type IN (Defect) "
        "AND key > CGMDE-1 "
        "AND reporter NOT IN ("
        "  'Kiran Alle', 'Sara Tandon (FPE)', 'Ahmad Arshad', 'Rakhi Patel',"
        "  'Alfiya Peerzada', 'Rupesh Jha', 'Shobit Gupta', 'Annesha Banerji',"
        "  'Sudhanshu Agarwal', 'Manish Agrawal', 'Sowmya Shashidhara',"
        "  'Sandipan Razzaque', 'Manisha Patel', 'Abhijit Paul',"
        "  'Amarnath Reddy Dhanireddy'"
        ") "
        "AND summary !~ \"hlba\" AND summary !~\"MTS\""
    )
    logger.info(f"Running Jira query: {jql}")
    try:
        jira_client = JiraClient()
        issues = jira_client.get_jira_query_results(jql)
    except Exception as e:
        logger.error(f"Failed to query Jira: {e}")
        return
    logger.info(f"Found {len(issues)} issues.")
    output_dir = Path("./jira_query_results/")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "closed_defects_snapshot.txt"
    with open(output_file, 'w') as f:
        for issue in issues:
            key = issue.get('key', '')
            fields = issue.get('fields', {})
            summary = fields.get('summary', '(No summary)')
            description = fields.get('description', '(No description)')
            f.write(f"Ticket: {key}\nSummary: {summary}\nDescription: {description}\n{'-'*40}\n\n")
    logger.info(f"Wrote {len(issues)} ticket summaries to {output_file}")

if __name__ == "__main__":
    main()
