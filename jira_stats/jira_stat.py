#!/usr/bin/env python
"""
Jira Ticket Stats Tool
---------------------
This script fetches and displays statistics for Jira tickets, including working days between start and end dates, last updated date, and summary.

Usage:
    python jira_stat.py <JIRA_ID1> [<JIRA_ID2> ...]
    python jira_stat.py CGMDE-62227 CGMDE-59416
    python jira_stat.py CGMDE-62227,CGMDE-59416
    python jira_stat.py 'CGMDE-62227;CGMDE-59416'
    python jira_stat.py --user <username>
    python jira_stat.py --user <username> --days 120
    python jira_stat.py --user <email address> --days 120

Options:
    --user <username>   Fetch all closed tickets assigned to the user in the last N days (default 90).
    --days <N>          Number of days to look back for closed tickets (used with --user).

For each ticket, the script prints:
    - Ticket ID and working days
    - Summary
    - Last updated date
    - Target start and end dates
    - Working days between start and end
    - If end date is missing, uses last updated date as end date
"""

import sys
from datetime import datetime, timedelta
from testset_lib_jira import JiraClient  # pytype: disable=import-error

TARGET_START_FIELD = 'customfield_24240'  # Update as needed
TARGET_END_FIELD = 'customfield_24241'    # Update as needed

def working_days(start_date, end_date):
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    day_count = 0
    current = start
    while current <= end:
        if current.weekday() < 5:
            day_count += 1
        current += timedelta(days=1)
    return day_count

if __name__ == "__main__":
    import re
    import argparse
    from datetime import datetime, timedelta

    parser = argparse.ArgumentParser(description="Jira ticket stats tool")
    parser.add_argument('tickets', nargs='*', help='Jira ticket IDs or user query')
    parser.add_argument('--user', type=str, help='Jira username to query closed tickets for')
    parser.add_argument('--days', type=int, default=90, help='Number of days to look back (default: 90)')
    args = parser.parse_args()

    jira_client = JiraClient()

    ticket_ids = []
    if args.user:
        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=args.days)
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = (end_date + timedelta(days=1)).strftime('%Y-%m-%d')
        # Quote the username if it contains special characters (e.g., @ for email)
        user_jql = args.user
        if not (user_jql.startswith('"') and user_jql.endswith('"')):
            if any(c in user_jql for c in ['@', '.', ' ']):
                user_jql = f'"{user_jql}"'
        # JQL for closed tickets assigned to user in last N days
        jql = f"assignee = {user_jql} AND statusCategory = Done AND updated >= {start_str} AND updated <= {end_str} order by updated DESC"
        print(f"JQL: {jql}")
        issues = jira_client.get_jira_query_results(jql)
        ticket_ids = [issue['key'] for issue in issues]
        if not ticket_ids:
            print(f"No closed tickets found for user {args.user} in the last {args.days} days.")
            sys.exit(0)
    elif args.tickets:
        arg_str = ' '.join(args.tickets).strip()
        arg_str = arg_str.replace('[', '').replace(']', '').replace('(', '').replace(')', '')
        ticket_ids = re.split(r'[\s,;]+', arg_str)
        ticket_ids = [tid for tid in ticket_ids if tid]
    else:
        print("Usage: python jira_stat.py <JIRA_ID1> [<JIRA_ID2> ...] or --user <username>")
        print("Examples:")
        print("  python jira_stat.py CGMDE-62227 CGMDE-59416")
        print("  python jira_stat.py CGMDE-62227,CGMDE-59416")
        print("  python jira_stat.py 'CGMDE-62227;CGMDE-59416'")
        print("  python jira_stat.py --user rjb2")
        print("  python jira_stat.py --user rjb2 --days 120")
        print("  python jira_stat.py --user ravi.josh@macquarie.com --days 120")
        sys.exit(1)

    for jira_id in ticket_ids:
        jql = f'key = {jira_id}'
        issues = jira_client.get_jira_query_results(jql)
        if not issues:
            print(f"\033[91m**Ticket : {jira_id}\033[0m")
            print(f"Issue {jira_id} not found.\n")
            continue
        issue = issues[0]
        fields = issue.get('fields', {})
        summary = fields.get('summary', '(No summary)')
        target_start = fields.get(TARGET_START_FIELD)
        target_end = fields.get(TARGET_END_FIELD)
        last_updated = fields.get('updated')
        days = None
        use_last_updated = False
        if not target_start or not target_end:
            missing = []
            if not target_start:
                missing.append('start date')
            if not target_end:
                missing.append('end date')
            if target_start and last_updated:
                days = working_days(target_start, last_updated[:10])
                use_last_updated = True
                header = f"\033[91m**Ticket : {jira_id} ({days}-Days)\033[0m"
            else:
                header = f"\033[91m**Ticket : {jira_id}\033[0m"
            print(header)
            print(f"**Summary: {summary}")
            print(f"Target {', '.join(missing)} not found for {jira_id}")
            if use_last_updated:
                print("\033[93m[INFO]\033[0m Using last updated date as end date.")
                print(f"Last Updated Date: {last_updated}")
                print(f"Target Start Date: {target_start}")
                print(f"End Date (using last updated): {last_updated[:10]}")
                print(f"Working days between {target_start} and {last_updated[:10]}: {days}")
            print()
            continue
        days = working_days(target_start, target_end)
        header = f"\033[91m**Ticket : {jira_id} ({days}-Days)\033[0m"
        print(header)
        print(f"**Summary: {summary}")
        if not last_updated:
            print(f"No last updated date found for {jira_id}")
        else:
            print(f"Last Updated Date: {last_updated}")
        print(f"Target Start Date: {target_start}")
        print(f"Target End Date: {target_end}")
        print(f"Working days between {target_start} and {target_end}: {days}")
        print()