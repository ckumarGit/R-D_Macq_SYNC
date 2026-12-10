#!/usr/bin/env python3
"""
Jira Cloud Migration Mapping Generator
=====================================

This tool scans Jira Cloud project 17076 to find migration markers and creates
an Excel mapping file showing the relationship between on-premise and cloud tickets.

Usage:
    python jira_cloud.py

Prerequisites:
    Set environment variables:
    export JIRA_USERNAME="chaithanya.kumar@macquarie.com"
    export JIRA_API_TOKEN="your_api_token"

Output:
    Creates jira-migration-mapping.xlsx with migration mappings

Author: Claude Code - Jira Cloud Migration Mapper
Created: 2026-05-20
"""

import os
import sys
import re
import json
import requests
import pandas as pd
from requests.auth import HTTPBasicAuth
from datetime import datetime


class JiraCloudMapper:
    """Tool to map migration markers from Jira Cloud to create Excel mapping file"""

    def __init__(self):
        self.server = "https://macquarie.atlassian.net"
        self.auth = None
        self.api_timeout = 120
        self.processed_count = 0
        self.error_count = 0
        self.mappings = []
        # Pattern to match migration markers in both formats:
        # 1. Markdown link format: CGMDE-CGMDATAT_Cloud-Migration:[CGMDE-36446](url)
        # 2. Plain text format: CGMDE-CGMDATAT_Cloud-Migration:CGMDE-36446 or CGMDE-CGMDATAT_Cloud-Migration: CGMDE-36446
        self.migration_pattern = re.compile(r'CGMDE-CGMDATAT_Cloud-Migration:\s*(?:\[([A-Z]+-\d+)\]|([A-Z]+-\d+))')

    def log_info(self, message):
        """Simple logging"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"{timestamp} - INFO - {message}")

    def log_error(self, message):
        """Simple error logging"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"{timestamp} - ERROR - {message}")

    def setup_jira_connection(self):
        """Setup Jira Cloud connection using environment variables."""
        jira_username = os.getenv('JIRA_USERNAME')
        jira_api_token = os.getenv('JIRA_API_TOKEN')

        self.log_info(f"Jira URL: {self.server}")
        self.log_info(f"Username: {jira_username}")
        self.log_info(f"API Token: {'***' if jira_api_token else 'Not set'}")

        if not jira_username or not jira_api_token:
            self.log_error("JIRA_USERNAME and JIRA_API_TOKEN environment variables are required")
            return False

        try:
            self.auth = HTTPBasicAuth(jira_username, jira_api_token)

            # Test connection with a simple query
            if self.test_connection():
                self.log_info("✅ Jira Cloud connection established successfully")
                return True
            else:
                raise RuntimeError("Connection test failed")
        except Exception as e:
            self.log_error(f"Jira Cloud connection failed: {e}")
            return False

    def test_connection(self):
        """Test Jira connection with a simple query."""
        try:
            url = f"{self.server}/rest/api/3/myself"
            response = requests.get(
                url,
                auth=self.auth,
                timeout=self.api_timeout
            )
            if response.status_code == 200:
                return True
            else:
                self.log_error(f"Connection test failed: HTTP {response.status_code} - {response.text}")
                return False
        except Exception as e:
            self.log_error(f"Connection test error: {e}")
            return False

    def get_project_tickets(self, project_id):
        """Get all tickets from the specified project."""
        self.log_info(f"Fetching all tickets from project {project_id}")

        # Use the new JQL API endpoint with proper token-based pagination
        url = f"{self.server}/rest/api/3/search/jql"
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        all_issues = []
        next_page_token = None

        while True:
            # Build request payload
            request_body = {
                "jql": f"project = {project_id}",
                "maxResults": 100,
                "fields": ["key", "description"]
            }

            # Add pagination token if we have one
            if next_page_token:
                request_body["nextPageToken"] = next_page_token

            try:
                response = requests.post(
                    url,
                    json=request_body,
                    auth=self.auth,
                    timeout=self.api_timeout,
                    headers=headers
                )

                if response.status_code != 200:
                    raise RuntimeError(f"Failed to fetch tickets: HTTP {response.status_code} - {response.text}")

                response_json = response.json()
                issues = response_json.get('issues', [])
                all_issues.extend(issues)

                self.log_info(f"Fetched batch of {len(issues)} tickets (total so far: {len(all_issues)})")

                # Check if this is the last page
                is_last = response_json.get('isLast', True)
                if is_last:
                    break

                # Get next page token for pagination
                next_page_token = response_json.get('nextPageToken')
                if not next_page_token:
                    break  # No more pages

            except Exception as e:
                self.log_error(f"❌ Error fetching tickets: {e}")
                break

        self.log_info(f"Found {len(all_issues)} tickets in project {project_id}")
        return all_issues

    def extract_migration_markers(self, description):
        """Extract migration markers from ticket description."""
        if not description:
            return []

        # Handle both string and ADF format descriptions
        if isinstance(description, dict):
            # ADF format - extract text content
            description_text = self._extract_text_from_adf(description)
        elif isinstance(description, str):
            description_text = description
        else:
            return []

        # Find all matches of the migration pattern
        # The regex returns tuples: (markdown_group, plain_group)
        # One will be empty, the other will contain the ticket key
        raw_matches = self.migration_pattern.findall(description_text)
        matches = []
        for match_tuple in raw_matches:
            # Extract the non-empty group (either markdown or plain format)
            ticket_key = match_tuple[0] if match_tuple[0] else match_tuple[1]
            if ticket_key:
                matches.append(ticket_key)
        return matches

    def _extract_text_from_adf(self, adf_content):
        """Extract plain text from ADF (Atlassian Document Format) content."""
        if not isinstance(adf_content, dict):
            return ""

        text_content = []

        def extract_text_recursive(node):
            if isinstance(node, dict):
                if node.get('type') == 'text':
                    text_content.append(node.get('text', ''))
                elif 'content' in node:
                    for child in node['content']:
                        extract_text_recursive(child)
            elif isinstance(node, list):
                for item in node:
                    extract_text_recursive(item)

        extract_text_recursive(adf_content)
        return ' '.join(text_content)

    def process_tickets(self, project_id):
        """Process all tickets in the project to find migration markers."""
        self.log_info(f"Starting migration marker extraction from project {project_id}")

        # Reset counters
        self.processed_count = 0
        self.error_count = 0
        self.mappings = []

        try:
            # Get all tickets from project
            tickets = self.get_project_tickets(project_id)

            if not tickets:
                self.log_info("⚠️ No tickets found in the project")
                return

            print(f"\n📋 Processing {len(tickets)} tickets...")

            for i, ticket in enumerate(tickets, 1):
                try:
                    ticket_key = ticket.get('key')
                    fields = ticket.get('fields', {})
                    description = fields.get('description', '')

                    print(f"[{i}/{len(tickets)}] Processing {ticket_key}...")

                    # Extract migration markers from description
                    migration_markers = self.extract_migration_markers(description)

                    if migration_markers:
                        for marker in migration_markers:
                            self.mappings.append({
                                'cgmde_ticket': marker,
                                'cgmdatat_ticket': ticket_key
                            })
                            self.log_info(f"Found mapping: {marker} -> {ticket_key}")

                    self.processed_count += 1

                except Exception as e:
                    ticket_key = ticket.get('key', 'Unknown')
                    self.log_error(f"❌ Cannot access ticket {ticket_key}: {e}")
                    print(f"  ❌ Inaccessible ticket: {ticket_key}")
                    self.error_count += 1
                    continue

        except Exception as e:
            self.log_error(f"❌ Error during ticket processing: {e}")
            return

        # Print summary
        print(f"\n📊 Processing Summary:")
        print(f"  ✅ Processed: {self.processed_count}")
        print(f"  ❌ Errors: {self.error_count}")
        print(f"  📋 Total Mappings Found: {len(self.mappings)}")

    def create_excel_mapping(self, output_file="jira-migration-mapping.xlsx"):
        """Create Excel file with migration mappings."""
        if not self.mappings:
            self.log_info("⚠️ No mappings found. Excel file will not be created.")
            return

        try:
            # Create DataFrame
            df = pd.DataFrame(self.mappings, columns=['cgmde_ticket', 'cgmdatat_ticket'])

            # Rename columns for Excel
            df.columns = ['CGMDE Ticket Number', 'CGMDATAT Ticket Number']

            # Sort by CGMDE ticket number for better readability
            df = df.sort_values('CGMDE Ticket Number')

            # Remove duplicates if any
            df = df.drop_duplicates()

            # Create Excel writer
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='migration-mapping', index=False)

            self.log_info(f"✅ Excel file created successfully: {output_file}")
            self.log_info(f"📊 Total unique mappings: {len(df)}")

            # Show first few mappings as preview
            if len(df) > 0:
                print(f"\n📋 Preview of mappings:")
                print(df.head(10).to_string(index=False))
                if len(df) > 10:
                    print(f"... and {len(df) - 10} more mappings")

        except Exception as e:
            self.log_error(f"❌ Error creating Excel file: {e}")


def main():
    """Main function"""
    print("🚀 Jira Cloud Migration Mapping Generator")
    print("=" * 50)

    # Initialize mapper
    mapper = JiraCloudMapper()

    # Setup Jira connection
    if not mapper.setup_jira_connection():
        mapper.log_error("Failed to establish Jira Cloud connection")
        return 1

    try:
        # Process tickets in project 17076
        mapper.process_tickets(17076)

        # Create Excel mapping file
        mapper.create_excel_mapping()

        return 0

    except KeyboardInterrupt:
        print("\n⚠️ Operation cancelled by user")
        return 1
    except Exception as e:
        mapper.log_error(f"Unexpected error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())