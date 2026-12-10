#!/usr/bin/env python3
"""
Jira Ticket Migration Marker - Standalone Version
=================================================

This tool updates Jira tickets with migration markers by:
1. Accepting JQL queries (single or multi-line) as command line input
2. Connecting to Jira and filtering tickets using the JQL query
3. Reading ticket keys and updating descriptions with migration markers
4. Adding "CGMDE-CGMDATAT_Cloud-Migration:<ticket_key>" at the beginning of descriptions

Usage:
    # Single JQL query
    python jira_onprem_update_description.py --jql "project = CGMDE AND status = 'To Do'"

    # Multi-line JQL from file
    python jira_onprem_update_description.py --jql-file complex_query.jql

Prerequisites:
    Set environment variables:
    export JIRA_PASSWORD="your_password"

    Optional (have defaults):
    export JIRA_SERVER-local="https://jira.internal.macquarie.com"  # Default: https://jira.internal.macquarie.com
    export JIRA_USERNAME-local="your_username"                      # Default: ckuma2

Author: Claude Code - Standalone Migration Marker Tool
Created: 2026-05-19
"""

import os
import sys
import argparse
import json
import requests
from pathlib import Path
from requests.auth import HTTPBasicAuth
from datetime import datetime


class JiraMigrationMarker:
    """Standalone tool to mark Jira tickets for migration from on-premise to Cloud"""

    def __init__(self):
        self.server = None
        self.auth = None
        self.api_timeout = 120
        self.processed_count = 0
        self.skipped_count = 0
        self.error_count = 0

    def log_info(self, message):
        """Simple logging"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"{timestamp} - INFO - {message}")

    def log_error(self, message):
        """Simple error logging"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"{timestamp} - ERROR - {message}")

    def test_connection(self):
        """Test Jira connection with a simple query."""
        try:
            # Test with a more generic query that's likely to work
            self.get_tickets_from_jql('key=CGMDE-1 OR key=TEST-1')
            return True
        except Exception:
            return False

    def setup_jira_connection(self):
        """Setup Jira connection using environment variables."""
        jira_url = os.getenv('JIRA_SERVER-local', "https://jira.internal.macquarie.com")
        jira_user = os.getenv('JIRA_USERNAME-local', "ckuma2")
        jira_password = os.getenv('JIRA_PASSWORD')

        self.log_info(f"Jira URL: {jira_url}, User: {jira_user}, Password: {'***' if jira_password else 'Not set'}")

        if not jira_password:
            self.log_error("JIRA_PASSWORD environment variable is required")
            return False

        try:
            self.server = jira_url
            self.auth = HTTPBasicAuth(jira_user, jira_password)

            # Test connection
            if self.test_connection():
                self.log_info("✅ Jira connection established successfully")
                return True
            else:
                raise RuntimeError("Connection test failed")
        except Exception as e:
            self.log_error(f"Jira connection failed: {e}")
            return False


    def get_tickets_from_jql(self, jql_query):
        """Execute JQL query and return matching tickets."""
        self.log_info(f"Executing JQL query: {jql_query}")

        url = f"{self.server}/rest/api/2/search"
        headers = {'Content-Type': 'application/json'}
        start_at = 0
        all_issues = []

        max_results = 100
        while True:
            params = {
                "jql": jql_query,
                "startAt": start_at,
                "maxResults": max_results
            }

            response = requests.get(
                url,
                params=params,
                auth=self.auth,
                timeout=self.api_timeout,
                headers=headers
            )

            if response.status_code != 200:
                raise RuntimeError(f"JQL query failed: HTTP {response.status_code} - {response.text}")

            response_json = response.json()
            issues = response_json.get('issues', [])
            all_issues.extend(issues)

            # Check if we've got all results
            total = response_json.get('total', 0)
            if len(all_issues) >= total or len(issues) < max_results:
                break
            start_at += max_results

        self.log_info(f"Found {len(all_issues)} tickets matching the query")
        return all_issues

    def get_ticket_details(self, ticket_key):
        """Get ticket details including current description."""
        url = f"{self.server}/rest/api/2/issue/{ticket_key}"
        headers = {'Content-Type': 'application/json'}

        response = requests.get(
            url,
            auth=self.auth,
            timeout=self.api_timeout,
            headers=headers
        )

        if response.status_code != 200:
            raise RuntimeError(f"Failed to get ticket {ticket_key}: HTTP {response.status_code} - {response.text}")

        return response.json()

    def has_migration_marker(self, ticket_key, description):
        """Check if ticket already has migration marker."""
        migration_marker = f"CGMDE-CGMDATAT_Cloud-Migration:{ticket_key}"
        # Handle None or empty descriptions
        if description is None:
            return False
        return migration_marker in description

    def update_ticket_description(self, ticket_key, current_description):
        """Update ticket description with migration marker at the top."""
        # Handle None description - convert to empty string for consistent processing
        if current_description is None:
            current_description = ""

        # Check if marker already exists
        if self.has_migration_marker(ticket_key, current_description):
            self.log_info(f"Ticket {ticket_key} already has migration marker - skipping")
            self.skipped_count += 1
            return True

        # Add marker at the beginning of description
        migration_marker = f"CGMDE-CGMDATAT_Cloud-Migration:{ticket_key}"
        if current_description and current_description.strip():
            new_description = f"{migration_marker}\n\n{current_description}"
        else:
            new_description = migration_marker

        url = f"{self.server}/rest/api/2/issue/{ticket_key}"
        headers = {'Content-Type': 'application/json'}
        update_data = {"fields": {"description": new_description}}

        try:
            response = requests.put(
                url,
                data=json.dumps(update_data),
                auth=self.auth,
                timeout=self.api_timeout,
                headers=headers
            )

            if response.status_code in (200, 204):
                self.log_info(f"✅ Updated ticket {ticket_key} with migration marker")
                self.processed_count += 1
                return True
            else:
                self.log_error(f"❌ Failed to update ticket {ticket_key}: HTTP {response.status_code} - {response.text}")
                self.error_count += 1
                return False

        except Exception as e:
            self.log_error(f"❌ Error updating ticket {ticket_key}: {e}")
            self.error_count += 1
            return False

    def process_tickets(self, jql_query, dry_run=False):
        """Process all tickets matching the JQL query."""
        self.log_info(f"Starting ticket processing (dry_run={dry_run})")

        # Reset counters
        self.processed_count = 0
        self.skipped_count = 0
        self.error_count = 0

        # Get tickets from JQL
        tickets = self.get_tickets_from_jql(jql_query)

        if not tickets:
            print("⚠️ No tickets found matching the query")
            return

        print(f"\n📋 Processing {len(tickets)} tickets...")
        if dry_run:
            print("🔍 DRY RUN MODE - No actual updates will be made\n")

        for i, ticket in enumerate(tickets, 1):
            ticket_key = ticket.get('key')
            fields = ticket.get('fields', {})
            current_description = fields.get('description', '')
            summary = fields.get('summary', '(No summary)')

            print(f"[{i}/{len(tickets)}] Processing {ticket_key}: {summary[:60]}...")

            if dry_run:
                if self.has_migration_marker(ticket_key, current_description):
                    print(f"  ⚠️  Would skip - marker already exists")
                    self.skipped_count += 1
                else:
                    print(f"  ✅ Would add migration marker")
                    self.processed_count += 1
            else:
                success = self.update_ticket_description(ticket_key, current_description)
                if not success:
                    print(f"  ❌ Failed to update {ticket_key}")

        # Print summary
        print(f"\n📊 Processing Summary:")
        print(f"  ✅ Processed: {self.processed_count}")
        print(f"  ⚠️  Skipped: {self.skipped_count}")
        print(f"  ❌ Errors: {self.error_count}")
        print(f"  📋 Total: {len(tickets)}")



def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description="Jira Ticket Migration Marker - Add migration markers to ticket descriptions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Single JQL query
    python jira_onprem_update_description.py --jql "project = CGMDE AND status = 'To Do'"

    # Multi-line JQL from file
    python jira_onprem_update_description.py --jql-file query.jql

    # Dry run mode
    python jira_onprem_update_description.py --jql "project = CGMDE" --dry-run
        """
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--jql', help='JQL query string')
    group.add_argument('--jql-file', help='File containing JQL query')

    parser.add_argument('--dry-run', action='store_true', help='Show what would be updated without making changes')

    args = parser.parse_args()

    # Initialize migration marker tool
    marker = JiraMigrationMarker()

    # Setup Jira connection
    if not marker.setup_jira_connection():
        marker.log_error("Failed to establish Jira connection")
        return 1

    try:
        # Get JQL query
        if args.jql_file:
            jql_file = Path(args.jql_file)
            if not jql_file.exists():
                marker.log_error(f"JQL file not found: {args.jql_file}")
                return 1
            jql_query = jql_file.read_text().strip()
        else:
            jql_query = args.jql.strip()

        if not jql_query:
            marker.log_error("Empty JQL query provided")
            return 1

        # Process tickets
        marker.process_tickets(jql_query, dry_run=args.dry_run)
        return 0

    except KeyboardInterrupt:
        print("\n⚠️ Operation cancelled by user")
        return 1
    except Exception as e:
        marker.log_error(f"Unexpected error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())