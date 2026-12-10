#!/usr/bin/env python3
"""
Jira Knowledge Agent - Smart Hierarchy Detection Version
=======================================================

This tool intelligently detects ticket types and automatically fetches complete hierarchies:
- Epic: Fetches all stories and their subtasks
- Story: Fetches all subtasks and linked issues
- Test Plan: Fetches all test cases and their details
- Single tickets: Enhanced individual analysis

Features:
1. Intelligent Type Detection - Auto-detects Epic/Story/Test Plan/Test Case
2. Smart Hierarchy Fetching - Automatically gets all related tickets
3. Comprehensive Analysis - Single command builds complete knowledge base
4. Enhanced Formatting - User-friendly and agent-compatible output

Usage:
    Copy script to .tmp_execution/jira_extraction_test/jira_smart_extract.py
    python jira_smart_extract.py --ticket CGMDE-12345
    (Script auto-detects type and fetches complete hierarchy)

Prerequisites:
    Set environment variables: JIRA_SERVER, JIRA_USERNAME, JIRA_PASSWORD
    export JIRA_SERVER="https://jira.internal.macquarie.com")
    export JIRA_USERNAME="cgmde_kd"
    export JIRA_PASSWORD="<user_password>"
    
Author: PA-Panda System - Smart Hierarchy Version
Created: 2025-12-19
"""

import os
import sys
import json
import yaml
import argparse
import getpass
import re
from pathlib import Path
from datetime import datetime

# Import testset_lib components
try:
    from testset_lib_jira import JiraClient
    from testset_lib_logger import logger
except ImportError as e:
    print(f"Error importing testset_lib components: {e}")
    print("Please ensure PYTHONPATH includes testset_lib directory")
    sys.exit(1)


class SmartJiraKnowledgeAgent:
    """Smart agent with automatic hierarchy detection and comprehensive ticket analysis"""

    def __init__(self):
        self.jira_client = None
        self.output_dir = Path('./jira_knowledge_base')

        # Track processed tickets to avoid infinite loops
        self.processed_tickets = set()

        # Statistics for comprehensive analysis
        self.analysis_stats = {
            'total_tickets': 0,
            'epics': 0,
            'stories': 0,
            'test_plans': 0,
            'test_cases': 0,
            'subtasks': 0,
            'other_types': 0
        }

    def setup_jira_connection(self):
        """Setup Jira connection using environment variables or prompt user."""
        jira_url = os.environ.get('JIRA_SERVER')
        jira_user = os.environ.get('JIRA_USERNAME')
        jira_password = os.environ.get('JIRA_PASSWORD')

        if jira_url and jira_user and jira_password:
            logger.info("Using credentials from environment variables")
            try:
                self.jira_client = JiraClient()
                self.jira_client.get_jira_query_results('key=CGMDE-1')
                return True
            except Exception as e:
                logger.error(f"Environment credential connection failed: {e}")

        return self.request_credentials_from_user()

    def request_credentials_from_user(self):
        """Prompt user for Jira credentials."""
        print("\n🔐 Jira Credentials Required")
        print("These will be set in environment for this session only\n")

        jira_url = input("Jira URL (e.g., https://jira.internal.macquarie.com): ").strip()
        if not jira_url:
            logger.error("Jira URL is required")
            return False

        username = input("Username/Email: ").strip()
        if not username:
            logger.error("Username is required")
            return False

        password = getpass.getpass("Password/API Token: ")
        if not password:
            logger.error("Password/API Token is required")
            return False

        os.environ['JIRA_SERVER'] = jira_url
        os.environ['JIRA_USERNAME'] = username
        os.environ['JIRA_PASSWORD'] = password

        try:
            self.jira_client = JiraClient()
            self.jira_client.get_jira_query_results('key=CGMDE-1')
            logger.info("✅ Credentials verified and set for session")
            return True
        except Exception as e:
            logger.error(f"❌ Credential verification failed: {e}")
            return False

    def analyze_ticket_smart(self, ticket_id):
        """Smart analysis that auto-detects ticket type and builds comprehensive hierarchy"""
        logger.info(f"🧠 Smart analysis starting for ticket: {ticket_id}")

        # Reset stats for new analysis
        self.analysis_stats = {k: 0 for k in self.analysis_stats.keys()}
        self.processed_tickets = set()

        # Get root ticket details
        root_ticket = self.get_ticket_details(ticket_id)
        if not root_ticket:
            logger.error(f"Failed to fetch root ticket: {ticket_id}")
            return None

        # Determine ticket type and processing strategy
        ticket_type = root_ticket['issue_type'].lower()
        logger.info(f"🎯 Detected ticket type: {ticket_type}")

        # Build comprehensive hierarchy based on type
        if ticket_type == 'epic':
            return self._process_epic_hierarchy(root_ticket)
        elif ticket_type in ['test plan', 'test set', 'test execution']:
            return self._process_test_plan_hierarchy(root_ticket)
        elif ticket_type in ['story', 'task', 'bug']:
            return self._process_story_hierarchy(root_ticket)
        elif ticket_type in ['test', 'test case', 'testcase']:
            return self._process_test_case_hierarchy(root_ticket)
        else:
            # Enhanced single ticket analysis with related tickets
            return self._process_single_ticket_enhanced(root_ticket)

    def _process_epic_hierarchy(self, epic_ticket):
        """Process Epic with all stories and subtasks"""
        logger.info(f"📊 Processing Epic hierarchy for: {epic_ticket['key']}")

        hierarchy = {
            'type': 'epic',
            'root_ticket': epic_ticket,
            'stories': [],
            'subtasks': [],
            'all_tickets': [epic_ticket]
        }

        self.analysis_stats['epics'] += 1
        self.analysis_stats['total_tickets'] += 1
        self.processed_tickets.add(epic_ticket['key'])

        # Get all stories in Epic
        try:
            epic_jql = f'"Epic Link" = {epic_ticket["key"]}'
            epic_issues = self.jira_client.get_jira_query_results(epic_jql)

            logger.info(f"Found {len(epic_issues)} stories in Epic")

            for story_issue in epic_issues:
                story_id = story_issue['key']
                if story_id not in self.processed_tickets:
                    story_info = self.get_ticket_details(story_id)
                    if story_info:
                        hierarchy['stories'].append(story_info)
                        hierarchy['all_tickets'].append(story_info)
                        self.analysis_stats['stories'] += 1
                        self.analysis_stats['total_tickets'] += 1
                        self.processed_tickets.add(story_id)

                        # Get subtasks for each story
                        for subtask_id in story_info.get('subtasks', []):
                            if subtask_id not in self.processed_tickets:
                                subtask_info = self.get_ticket_details(subtask_id)
                                if subtask_info:
                                    hierarchy['subtasks'].append(subtask_info)
                                    hierarchy['all_tickets'].append(subtask_info)
                                    self.analysis_stats['subtasks'] += 1
                                    self.analysis_stats['total_tickets'] += 1
                                    self.processed_tickets.add(subtask_id)

        except Exception as e:
            logger.error(f"Error fetching Epic stories: {e}")

        return hierarchy

    def _process_test_plan_hierarchy(self, testplan_ticket):
        """Process Test Plan with all test cases"""
        logger.info(f"🧪 Processing Test Plan hierarchy for: {testplan_ticket['key']}")

        hierarchy = {
            'type': 'test_plan',
            'root_ticket': testplan_ticket,
            'test_cases': [],
            'all_tickets': [testplan_ticket]
        }

        self.analysis_stats['test_plans'] += 1
        self.analysis_stats['total_tickets'] += 1
        self.processed_tickets.add(testplan_ticket['key'])

        # Extract test case IDs from various custom fields
        test_case_ids = self._extract_test_case_ids(testplan_ticket)
        logger.info(f"Found {len(test_case_ids)} test cases in Test Plan")

        # Fetch each test case
        for tc_id in test_case_ids:
            if tc_id not in self.processed_tickets:
                tc_info = self.get_ticket_details(tc_id)
                if tc_info:
                    hierarchy['test_cases'].append(tc_info)
                    hierarchy['all_tickets'].append(tc_info)
                    self.analysis_stats['test_cases'] += 1
                    self.analysis_stats['total_tickets'] += 1
                    self.processed_tickets.add(tc_id)

                    # Get subtasks for each test case if any
                    for subtask_id in tc_info.get('subtasks', []):
                        if subtask_id not in self.processed_tickets:
                            subtask_info = self.get_ticket_details(subtask_id)
                            if subtask_info:
                                hierarchy['all_tickets'].append(subtask_info)
                                self.analysis_stats['subtasks'] += 1
                                self.analysis_stats['total_tickets'] += 1
                                self.processed_tickets.add(subtask_id)

        return hierarchy

    def _process_story_hierarchy(self, story_ticket):
        """Process Story with subtasks and linked issues"""
        logger.info(f"📖 Processing Story hierarchy for: {story_ticket['key']}")

        hierarchy = {
            'type': 'story',
            'root_ticket': story_ticket,
            'subtasks': [],
            'linked_issues': [],
            'all_tickets': [story_ticket]
        }

        self.analysis_stats['stories'] += 1
        self.analysis_stats['total_tickets'] += 1
        self.processed_tickets.add(story_ticket['key'])

        # Get subtasks
        for subtask_id in story_ticket.get('subtasks', []):
            if subtask_id not in self.processed_tickets:
                subtask_info = self.get_ticket_details(subtask_id)
                if subtask_info:
                    hierarchy['subtasks'].append(subtask_info)
                    hierarchy['all_tickets'].append(subtask_info)
                    self.analysis_stats['subtasks'] += 1
                    self.analysis_stats['total_tickets'] += 1
                    self.processed_tickets.add(subtask_id)

        # Get linked issues
        linked_ids = self._get_linked_ticket_ids(story_ticket['key'])
        for linked_id in linked_ids:
            if linked_id not in self.processed_tickets:
                linked_info = self.get_ticket_details(linked_id)
                if linked_info:
                    hierarchy['linked_issues'].append(linked_info)
                    hierarchy['all_tickets'].append(linked_info)
                    self.analysis_stats['other_types'] += 1
                    self.analysis_stats['total_tickets'] += 1
                    self.processed_tickets.add(linked_id)

        return hierarchy

    def _process_test_case_hierarchy(self, test_case_ticket):
        """Process individual Test Case with related information"""
        logger.info(f"🔬 Processing Test Case hierarchy for: {test_case_ticket['key']}")

        hierarchy = {
            'type': 'test_case',
            'root_ticket': test_case_ticket,
            'related_tickets': [],
            'all_tickets': [test_case_ticket]
        }

        self.analysis_stats['test_cases'] += 1
        self.analysis_stats['total_tickets'] += 1
        self.processed_tickets.add(test_case_ticket['key'])

        # Get subtasks and linked issues for test case
        for subtask_id in test_case_ticket.get('subtasks', []):
            if subtask_id not in self.processed_tickets:
                subtask_info = self.get_ticket_details(subtask_id)
                if subtask_info:
                    hierarchy['related_tickets'].append(subtask_info)
                    hierarchy['all_tickets'].append(subtask_info)
                    self.analysis_stats['subtasks'] += 1
                    self.analysis_stats['total_tickets'] += 1
                    self.processed_tickets.add(subtask_id)

        return hierarchy

    def _process_single_ticket_enhanced(self, ticket):
        """Enhanced processing for single tickets with related ticket discovery"""
        logger.info(f"🎫 Processing enhanced single ticket: {ticket['key']}")

        hierarchy = {
            'type': 'single_enhanced',
            'root_ticket': ticket,
            'related_tickets': [],
            'all_tickets': [ticket]
        }

        self.analysis_stats['other_types'] += 1
        self.analysis_stats['total_tickets'] += 1
        self.processed_tickets.add(ticket['key'])

        # Get any subtasks
        for subtask_id in ticket.get('subtasks', []):
            if subtask_id not in self.processed_tickets:
                subtask_info = self.get_ticket_details(subtask_id)
                if subtask_info:
                    hierarchy['related_tickets'].append(subtask_info)
                    hierarchy['all_tickets'].append(subtask_info)
                    self.analysis_stats['subtasks'] += 1
                    self.analysis_stats['total_tickets'] += 1
                    self.processed_tickets.add(subtask_id)

        # Get linked issues (limited to prevent explosion)
        linked_ids = self._get_linked_ticket_ids(ticket['key'])[:5]  # Limit to 5 linked issues
        for linked_id in linked_ids:
            if linked_id not in self.processed_tickets:
                linked_info = self.get_ticket_details(linked_id)
                if linked_info:
                    hierarchy['related_tickets'].append(linked_info)
                    hierarchy['all_tickets'].append(linked_info)
                    self.analysis_stats['other_types'] += 1
                    self.analysis_stats['total_tickets'] += 1
                    self.processed_tickets.add(linked_id)

        return hierarchy

    def _extract_test_case_ids(self, testplan_ticket):
        """Extract test case IDs from Test Plan custom fields"""
        test_case_ids = []
        custom_fields = testplan_ticket.get('custom_fields', {})

        # Check common test plan custom fields
        for field_key, field_value in custom_fields.items():
            if field_value:
                # Direct list of test case IDs (like customfield_23967)
                if isinstance(field_value, list):
                    for item in field_value:
                        if isinstance(item, str) and item.startswith(('CGMDE-', 'TEST-')):
                            test_case_ids.append(item)
                        elif isinstance(item, dict):
                            # Test execution format
                            test_key = item.get('testKey') or item.get('key')
                            if test_key and test_key.startswith(('CGMDE-', 'TEST-')):
                                test_case_ids.append(test_key)

        return list(set(test_case_ids))  # Remove duplicates

    def _get_linked_ticket_ids(self, ticket_id):
        """Get IDs of tickets linked to this ticket"""
        linked_ids = []
        try:
            # Search for tickets that link to this ticket
            jql_inward = f'issue in linkedIssues("{ticket_id}")'
            linked_issues = self.jira_client.get_jira_query_results(jql_inward)

            for issue in linked_issues[:10]:  # Limit to 10 linked issues
                linked_ids.append(issue['key'])

        except Exception as e:
            logger.warning(f"Could not fetch linked issues for {ticket_id}: {e}")

        return linked_ids

    def get_ticket_details(self, ticket_id):
        """Get comprehensive ticket details"""
        if ticket_id in self.processed_tickets:
            logger.debug(f"Ticket {ticket_id} already processed, skipping")
            return None

        logger.debug(f"Fetching details for: {ticket_id}")

        jql = f'key = {ticket_id}'
        try:
            issues = self.jira_client.get_jira_query_results(jql)
            if not issues:
                logger.warning(f"No ticket found: {ticket_id}")
                return None

            issue = issues[0]
            fields = issue.get('fields', {})

            # Extract core information
            ticket_info = {
                'key': ticket_id,
                'summary': fields.get('summary', '(No summary)'),
                'description': fields.get('description', '(No description)'),
                'issue_type': fields.get('issuetype', {}).get('name', ''),
                'status': fields.get('status', {}).get('name', ''),
                'priority': fields.get('priority', {}).get('name', ''),
                'assignee': self._get_user_display_name(fields.get('assignee')),
                'reporter': self._get_user_display_name(fields.get('reporter')),
                'created': fields.get('created', ''),
                'updated': fields.get('updated', ''),
                'project': fields.get('project', {}).get('key', ''),
                'components': [c.get('name', '') for c in fields.get('components', [])],
                'labels': fields.get('labels', []),
                'subtasks': [sub.get('key') for sub in fields.get('subtasks', [])],
                'test_steps': [],
                'custom_fields': {},
                'comments': self._get_recent_comments(issue, 3),  # Last 3 comments
                'attachments': self._get_attachments(fields)
            }

            # Extract test steps for test cases
            if ticket_info['issue_type'].lower() in ['test', 'test case', 'testcase']:
                ticket_info['test_steps'] = self._extract_test_steps(fields)

            # Extract relevant custom fields
            ticket_info['custom_fields'] = self._extract_relevant_custom_fields(fields)

            return ticket_info

        except Exception as e:
            logger.error(f"Error fetching ticket {ticket_id}: {e}")
            return None

    def _get_user_display_name(self, user_obj):
        """Extract display name from user object"""
        if not user_obj:
            return 'Unassigned'
        return user_obj.get('displayName', user_obj.get('name', 'Unknown'))

    def _get_recent_comments(self, issue, limit=3):
        """Extract recent comments"""
        comments = []
        comment_data = issue.get('fields', {}).get('comment', {})
        if comment_data and 'comments' in comment_data:
            recent_comments = comment_data['comments'][-limit:] if comment_data['comments'] else []
            for comment in recent_comments:
                comments.append({
                    'author': self._get_user_display_name(comment.get('author')),
                    'created': comment.get('created', ''),
                    'body': comment.get('body', '')[:300] + '...' if len(comment.get('body', '')) > 300 else comment.get('body', '')
                })
        return comments

    def _get_attachments(self, fields):
        """Extract attachment information"""
        attachments = []
        for attachment in fields.get('attachment', [])[:5]:  # Limit to 5 attachments
            attachments.append({
                'filename': attachment.get('filename', ''),
                'size': attachment.get('size', 0),
                'created': attachment.get('created', ''),
                'author': self._get_user_display_name(attachment.get('author'))
            })
        return attachments

    def _extract_test_steps(self, fields):
        """Extract test steps from test management plugins"""
        test_steps = []

        # Try common test step fields
        for field_key, field_value in fields.items():
            if 'customfield' in field_key and isinstance(field_value, list):
                for item in field_value:
                    if isinstance(item, dict) and ('step' in item or 'action' in item):
                        test_steps.append({
                            'action': item.get('step') or item.get('action', ''),
                            'data': item.get('data', ''),
                            'expected': item.get('result') or item.get('expected_result', '')
                        })

        return test_steps

    def _extract_relevant_custom_fields(self, fields):
        """Extract and filter only relevant custom fields"""
        relevant_fields = {}

        for field_key, field_value in fields.items():
            if field_key.startswith('customfield_') and field_value is not None:
                if self._is_meaningful_custom_field(field_key, field_value):
                    clean_value = self._clean_custom_field_value(field_value)
                    if clean_value:
                        relevant_fields[field_key] = clean_value

        return relevant_fields

    def _is_meaningful_custom_field(self, field_key, field_value):
        """Determine if custom field is meaningful"""
        if not field_value:
            return False

        str_value = str(field_value).strip()
        if not str_value or str_value in ['{}', '[]', 'null', 'None']:
            return False

        if len(str_value) > 1000 and '{' in str_value:
            return False

        template_indicators = [
            'What is the issue?',
            'What is the risk',
            'Action Description',
            'Do not modify/delete'
        ]

        return not any(indicator in str_value for indicator in template_indicators)

    def _clean_custom_field_value(self, field_value):
        """Clean custom field values"""
        if isinstance(field_value, dict):
            if 'value' in field_value:
                return field_value['value']
            elif 'name' in field_value:
                return field_value['name']
        elif isinstance(field_value, list):
            if len(field_value) == 0:
                return None
            # For test case lists, keep them as-is
            if len(field_value) > 0 and isinstance(field_value[0], str) and field_value[0].startswith('CGMDE-'):
                return field_value
            elif len(field_value) == 1:
                return self._clean_custom_field_value(field_value[0])
        elif isinstance(field_value, str):
            cleaned = re.sub(r'\*\*.*?\*\*', '', field_value)
            cleaned = re.sub(r'\|\|.*?\|\|', '', cleaned)
            cleaned = cleaned.strip()
            if 0 < len(cleaned) < 500:
                return cleaned
        elif isinstance(field_value, (int, float)):
            return field_value

        return None

    def write_smart_markdown(self, hierarchy, output_file=None):
        """Write comprehensive hierarchy to markdown with smart formatting"""
        root_ticket = hierarchy['root_ticket']
        hierarchy_type = hierarchy['type']

        if not output_file:
            suffix = f"_{hierarchy_type}_complete" if hierarchy_type != 'single_enhanced' else "_knowledge"
            output_file = self.output_dir / f"{root_ticket['key']}{suffix}.md"

        self.output_dir.mkdir(parents=True, exist_ok=True)

        with open(output_file, 'w', encoding='utf-8') as f:
            # Header with smart title
            title_map = {
                'epic': '🎯 Epic Analysis',
                'test_plan': '🧪 Test Plan Analysis',
                'story': '📖 Story Analysis',
                'test_case': '🔬 Test Case Analysis',
                'single_enhanced': '🎫 Ticket Analysis'
            }

            title = title_map.get(hierarchy_type, '📋 Ticket Analysis')
            f.write(f"# {title}: {root_ticket['key']}\n\n")
            f.write(f"## {root_ticket['summary']}\n\n")

            # Analysis summary box
            f.write("```yaml\n")
            f.write("# Smart Analysis Summary\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Analysis Type: {hierarchy_type}\n")
            f.write(f"Root Ticket: {root_ticket['key']}\n")
            f.write(f"Total Tickets Analyzed: {self.analysis_stats['total_tickets']}\n")
            f.write(f"Hierarchy Depth: {len(hierarchy['all_tickets'])}\n")

            # Type breakdown
            for ticket_type, count in self.analysis_stats.items():
                if count > 0 and ticket_type != 'total_tickets':
                    f.write(f"{ticket_type.replace('_', ' ').title()}: {count}\n")
            f.write("```\n\n")

            # Root ticket overview
            self._write_ticket_overview(f, root_ticket, "Root Ticket Overview")

            # Type-specific sections
            if hierarchy_type == 'epic':
                self._write_epic_sections(f, hierarchy)
            elif hierarchy_type == 'test_plan':
                self._write_test_plan_sections(f, hierarchy)
            elif hierarchy_type == 'story':
                self._write_story_sections(f, hierarchy)
            elif hierarchy_type == 'test_case':
                self._write_test_case_sections(f, hierarchy)
            else:
                self._write_single_ticket_sections(f, hierarchy)

            # Complete ticket details section
            f.write("## 📋 Complete Analysis - All Tickets\n\n")
            for i, ticket in enumerate(hierarchy['all_tickets'], 1):
                f.write(f"### {i}. {ticket['key']} - {ticket['issue_type']}\n\n")
                f.write(f"**Summary**: {ticket['summary']}\n\n")
                f.write(f"**Status**: {ticket['status']} | **Priority**: {ticket['priority']} | **Assignee**: {ticket['assignee']}\n\n")

                if ticket['description'] and ticket['description'] != '(No description)':
                    desc_preview = ticket['description'][:300] + '...' if len(ticket['description']) > 300 else ticket['description']
                    f.write(f"**Description**: {desc_preview}\n\n")

                if ticket['test_steps']:
                    f.write(f"**Test Steps**: {len(ticket['test_steps'])} steps defined\n\n")

                if ticket['comments']:
                    f.write(f"**Recent Activity**: {len(ticket['comments'])} recent comments\n\n")

                f.write("---\n\n")

        logger.info(f"✅ Smart hierarchy analysis saved: {output_file}")
        return output_file

    def _write_ticket_overview(self, f, ticket, section_title):
        """Write ticket overview section"""
        f.write(f"## 📋 {section_title}\n\n")
        f.write("| Field | Value |\n")
        f.write("|-------|-------|\n")
        f.write(f"| **Key** | `{ticket['key']}` |\n")
        f.write(f"| **Status** | **{ticket['status']}** |\n")
        f.write(f"| **Priority** | {ticket['priority']} |\n")
        f.write(f"| **Assignee** | {ticket['assignee']} |\n")
        f.write(f"| **Type** | {ticket['issue_type']} |\n")

        if ticket['created']:
            created_date = self._format_date(ticket['created'])
            f.write(f"| **Created** | {created_date} |\n")
        if ticket['updated']:
            updated_date = self._format_date(ticket['updated'])
            f.write(f"| **Updated** | {updated_date} |\n")

        f.write("\n")

        if ticket['description'] and ticket['description'] != '(No description)':
            f.write("### Description\n\n")
            f.write(f"{ticket['description']}\n\n")

    def _write_epic_sections(self, f, hierarchy):
        """Write Epic-specific sections"""
        f.write(f"## 📊 Epic Statistics\n\n")
        f.write(f"- **Stories**: {len(hierarchy['stories'])}\n")
        f.write(f"- **Subtasks**: {len(hierarchy['subtasks'])}\n")
        f.write(f"- **Total Related Tickets**: {len(hierarchy['all_tickets']) - 1}\n\n")

        if hierarchy['stories']:
            f.write("## 📖 Stories in Epic\n\n")
            for story in hierarchy['stories']:
                f.write(f"### {story['key']}: {story['summary']}\n")
                f.write(f"**Status**: {story['status']} | **Assignee**: {story['assignee']}\n\n")

    def _write_test_plan_sections(self, f, hierarchy):
        """Write Test Plan-specific sections"""
        f.write(f"## 🧪 Test Plan Statistics\n\n")
        f.write(f"- **Test Cases**: {len(hierarchy['test_cases'])}\n")
        f.write(f"- **Total Coverage**: {len(hierarchy['all_tickets']) - 1} related tickets\n\n")

        if hierarchy['test_cases']:
            f.write("## 📋 Test Cases Overview\n\n")
            f.write("| Test Case | Status | Assignee | Summary |\n")
            f.write("|-----------|--------|----------|----------|\n")
            for tc in hierarchy['test_cases']:
                summary_short = tc['summary'][:50] + '...' if len(tc['summary']) > 50 else tc['summary']
                f.write(f"| `{tc['key']}` | {tc['status']} | {tc['assignee']} | {summary_short} |\n")
            f.write("\n")

    def _write_story_sections(self, f, hierarchy):
        """Write Story-specific sections"""
        f.write(f"## 📖 Story Analysis\n\n")
        f.write(f"- **Subtasks**: {len(hierarchy['subtasks'])}\n")
        f.write(f"- **Linked Issues**: {len(hierarchy['linked_issues'])}\n")
        f.write(f"- **Total Related**: {len(hierarchy['all_tickets']) - 1}\n\n")

    def _write_test_case_sections(self, f, hierarchy):
        """Write Test Case-specific sections"""
        root_ticket = hierarchy['root_ticket']
        if root_ticket['test_steps']:
            f.write("## 🧪 Test Steps\n\n")
            for i, step in enumerate(root_ticket['test_steps'], 1):
                f.write(f"### Step {i}\n")
                f.write(f"**Action**: {step['action']}\n\n")
                if step['data']:
                    f.write(f"**Data**: {step['data']}\n\n")
                f.write(f"**Expected**: {step['expected']}\n\n")
                f.write("---\n\n")

    def _write_single_ticket_sections(self, f, hierarchy):
        """Write single ticket sections"""
        if hierarchy['related_tickets']:
            f.write(f"## 🔗 Related Tickets\n\n")
            for related in hierarchy['related_tickets']:
                f.write(f"- **{related['key']}**: {related['summary']} ({related['status']})\n")
            f.write("\n")

    def _format_date(self, date_string):
        """Format date for readability"""
        try:
            dt = datetime.fromisoformat(date_string.replace('Z', '+00:00'))
            return dt.strftime('%Y-%m-%d %H:%M')
        except:
            return date_string


def main():
    """Main function with smart analysis"""
    parser = argparse.ArgumentParser(
        description="Smart Jira Knowledge Agent - Auto-detects hierarchies and builds comprehensive analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python jira_smart_extract.py --ticket CGMDE-12345
    (Auto-detects Epic/Story/Test Plan and fetches complete hierarchy)
        """
    )

    parser.add_argument('--ticket', required=True, help='Jira ticket(s) to analyze (comma-separated for multiple tickets, auto-detects type and hierarchy)')
    parser.add_argument('--output-dir', default='./jira_knowledge_base',
                       help='Output directory for markdown files (default: ./jira_knowledge_base)')

    args = parser.parse_args()

    # Initialize smart agent
    agent = SmartJiraKnowledgeAgent()
    agent.output_dir = Path(args.output_dir)

    # Setup Jira connection
    if not agent.setup_jira_connection():
        logger.error("Failed to establish Jira connection")
        return

    # Handle multiple tickets separated by comma
    ticket_list = [t.strip() for t in args.ticket.split(',') if t.strip()]
    for ticket_id in ticket_list:
        logger.info(f"🧠 Starting smart analysis for: {ticket_id}")
        hierarchy = agent.analyze_ticket_smart(ticket_id)

        if hierarchy:
            output_file = agent.write_smart_markdown(hierarchy)
            print(f"\n✅ Smart analysis complete!")
            print(f"📄 Output: {output_file}")
            print(f"📊 Analysis: {agent.analysis_stats['total_tickets']} total tickets processed")

            # Summary by type
            summary_parts = []
            if agent.analysis_stats['epics'] > 0:
                summary_parts.append(f"{agent.analysis_stats['epics']} Epic(s)")
            if agent.analysis_stats['stories'] > 0:
                summary_parts.append(f"{agent.analysis_stats['stories']} Story(s)")
            if agent.analysis_stats['test_plans'] > 0:
                summary_parts.append(f"{agent.analysis_stats['test_plans']} Test Plan(s)")
            if agent.analysis_stats['test_cases'] > 0:
                summary_parts.append(f"{agent.analysis_stats['test_cases']} Test Case(s)")
            if agent.analysis_stats['subtasks'] > 0:
                summary_parts.append(f"{agent.analysis_stats['subtasks']} Subtask(s)")

            if summary_parts:
                print(f"🎯 Breakdown: {', '.join(summary_parts)}")
        else:
            print(f"❌ Failed to analyze ticket: {ticket_id}")


if __name__ == "__main__":
    main()