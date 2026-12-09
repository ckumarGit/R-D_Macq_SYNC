import os
import base64
from jira import JIRA
import requests
import yaml

JIRA_SERVER = 'https://jira.internal.macquarie.com/'
JIRA_USERNAME = os.environ.get('JIRA_USERNAME', 'DEFAULT_USER')
JIRA_PASSWORD = os.environ.get('JIRA_PASSWORD', 'DEFAULT_PASSWORD')

# This function is to receive a jira query and return the results by executing it.
def jira_query_result(query):
    options = {'server': JIRA_SERVER}
    jira = JIRA(options, basic_auth=(JIRA_USERNAME, base64.b64decode(JIRA_PASSWORD).decode()))
    issues = jira.search_issues(query)
    return issues

# This function is to get the description of a given Jira ticket.
def get_ticket_description(ticket_id):
    options = {'server': JIRA_SERVER}
    jira = JIRA(options, basic_auth=(JIRA_USERNAME, base64.b64decode(JIRA_PASSWORD).decode()))
    issue = jira.issue(ticket_id)
    return issue.fields.description

# This function is to get the attachments of a given Jira ticket.
def get_ticket_attachments(ticket_id):
    options = {'server': JIRA_SERVER}
    jira = JIRA(options, basic_auth=(JIRA_USERNAME, base64.b64decode(JIRA_PASSWORD).decode()))
    issue = jira.issue(ticket_id)
    attachments = issue.fields.attachment
    return attachments

# This function is to download and display the content of .yml files from the attachments.
def display_yml_attachments(ticket_id):
    attachments = get_ticket_attachments(ticket_id)
    for attachment in attachments:
        if attachment.filename.endswith('.yml'):
            response = requests.get(attachment.content, auth=(JIRA_USERNAME, base64.b64decode(JIRA_PASSWORD).decode()))
            if response.status_code == 200:
                yml_content = yaml.safe_load(response.text)
                print(f"Content of {attachment.filename}:")
                print(yaml.dump(yml_content, default_flow_style=False))
            else:
                print(f"Failed to download {attachment.filename}")
        else:
            print(f"Skipping {attachment.filename}")
    if not attachments:
        print("No attachments found")

if __name__ == "__main__":
    ticket_id = input("Enter the Jira ticket ID: ")
    description = get_ticket_description(ticket_id)
    print(f"Description of {ticket_id}:")
    print(description)

    display_yml_attachments(ticket_id)