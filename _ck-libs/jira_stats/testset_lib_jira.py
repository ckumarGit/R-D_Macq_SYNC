#!/usr/bin/env python3
import os
import json
import requests
from requests.auth import HTTPBasicAuth
from testset_lib_logger import logger # pytype: disable=import-error
import click
import mimetypes

class JiraClient:
    """
    Jira class to interact with Jira API and Xray API.
    needs environment variables JIRA_SERVER, JIRA_USERNAME and JIRA_PASSWORD
    """
    def __init__(self,time_out=120):
        self.server = os.getenv("JIRA_SERVER", "https://jira.internal.macquarie.com")
        username = os.getenv("JIRA_USERNAME", "cgmde_kd")
        password = os.getenv("JIRA_PASSWORD", "UF9P[b79Z+5kgTx")
        self.auth = HTTPBasicAuth(username, password)
        self.project_key = 'CGMDE'
        self.project_name = 'CGM Data Engineering'
        self.api_timeout = time_out

    def check_issue_exist(self, test_status):
        """
        Check if issue exists in Jira, returns True if exists else False
        """
        try:
            url = self.server + '/rest/raven/1.0/api/test'
            test_keys = [item['testKey'] for item in test_status]
            keys = ";".join(test_keys)
            params = {
            "keys": keys
                    }
            headers = {
                'Content-Type': 'application/json'
            }
            response = requests.get(url,params=params,auth=self.auth,timeout=self.api_timeout,headers=headers)
            if response.status_code == 200:
                reponse_json = response.json()
                existing_keys = [issue.get('key') for issue in reponse_json]
                missing_keys = [key for key in test_keys if key not in existing_keys]
                return existing_keys, missing_keys
            error_message = f"Failed to verify with error code: {response.status_code}\nError message: {response.text}"
            raise RuntimeError(error_message)
        except Exception as e:
            raise RuntimeError(f"Error occured while checking issue exists: {e}")

    def create_test_execution(self, summary,description, start_time=None, end_time=None):
        """
        Create test execution type issue in Jira
        summary : str
        description : str
        returns the key of the created test execution
        https://docs.getxray.app/display/XRAY/Import+Execution+Results+-+REST#ImportExecutionResultsREST-XrayJSONresults
        """
        try:
            url = self.server + '/rest/raven/1.0/import/execution'
            payload = {
                "info":{
                    "project": self.project_key,
                    "summary": summary,
                    "description": description,
                }
            }
            if start_time:
                payload["info"]["startDate"] = start_time
            if end_time:
                payload["info"]["finishDate"] = end_time
            headers = {
                'Content-Type': 'application/json'
            }
            response = requests.post(url,data=json.dumps(payload),auth=self.auth,timeout=self.api_timeout,headers=headers)
            if response.status_code == 200:
                reponse_json = response.json()
                key = reponse_json['testExecIssue']['key']
                return key
            error_message = f"Failed to create test execution with error code: {response.status_code}\nError message: {response.text}"
            raise RuntimeError(error_message)
        except Exception as e:
            raise RuntimeError(f"Error occured while creating test execution: {e}")

    def update_test_execution(self, test_execution_key, tests_status):
        """
        Add test results to test execution in Jira
        tests_status:
        [{"testKey": "CGMDE-1", "status": "PASS", "comment": "#s1-t1"},
         {"testKey": "CGMDE-2", "status": "FAIL", "comment": ""]}]
        """
        try:
            if tests_status is None or len(tests_status) == 0:
                raise ValueError("No tests statuses results provided to update the test execution.")
            payload = {
                "testExecutionKey": test_execution_key,
                "tests": tests_status
            }
            headers = {
                'Content-Type': 'application/json'
                }
            url = self.server + '/rest/raven/1.0/import/execution'
            response = requests.post(url,data=json.dumps(payload),auth=self.auth,timeout=self.api_timeout,headers=headers)

            if response.status_code == 200:
               return response.json()
            else:
                error_message = f"Failed to create test execution with error code: {response.status_code}\nError message: {response.text}"
                raise RuntimeError(error_message)
        except Exception as e:
            raise RuntimeError(f"Error occured while updating test execution: {e}")

    def upload_attachments(self, jira_id, file_paths):
        """
        Upload attachments to the test execution in Jira.
        Returns a list of attachment metadata (including id, filename, etc).
        """
        url = f"{self.server}/rest/api/2/issue/{jira_id}/attachments"
        headers = {
            'X-Atlassian-Token': 'no-check',
             "Accept": "application/json",
        }
        files = []
        file_handles = []
        try:
            for file_path in file_paths:
                f = open(file_path, 'rb')
                file_handles.append(f)
                attach_name = os.path.basename(file_path)
                mime_type, _ = mimetypes.guess_type(attach_name)
                if not mime_type:
                    mime_type = 'application/octet-stream'
                files.append(('file', (os.path.basename(file_path), f, mime_type)))
            response = requests.post(url, headers=headers, auth=self.auth, files=files)
            if response.status_code not in (200, 201):
                raise RuntimeError(f"Failed to upload attachments: {response.text}")
            logger.info(f"{file_paths} Attachments uploaded successfully")
            return response  # List of attachment metadata
        except Exception as e:
            raise RuntimeError(f"Error occurred while uploading attachments: {e}")
        finally:
            for f in file_handles:
                f.close()
            logger.info("closed file handlers.")

    def add_jira_details_to_test_execution(self, test_execution_key, jira_dict):
        """
        Associate a test execution issue with jira details.
        """
        try:
            url = self.server + f'/rest/api/2/issue/{test_execution_key}'
            payload = {
                "fields": jira_dict
            }
            headers = {
                'Content-Type': 'application/json'
            }
            logger.info(f"Associating test execution {test_execution_key} with jira details {jira_dict}")
            response = requests.put(url, data=json.dumps(payload), auth=self.auth,timeout=self.api_timeout, headers=headers)
            if response.status_code == 204:  # 204 No Content indicates success
                logger.info(f"Successfully associated test execution {test_execution_key} jira details {jira_dict}")
            else:
                error_message = f"Failed to associate test execution with Epic. Error code: {response.status_code}\nError message: {response.text}"
                raise RuntimeError(error_message)
        except Exception as e:
            raise RuntimeError(f"Error occurred while associating test execution with Epic: {str(e)}")

    def get_jira_query_results(self, jql_query):
        """
        Execute a JQL query using Jira REST API and return all matching issues.
        :param jql_query: str, JQL query string
        :return: list of issues (dicts)
        """
        try:
            url = f"{self.server}/rest/api/2/search"
            headers = {'Content-Type': 'application/json'}
            start_at = 0
            all_issues = []
            while True:
                params = {
                    "jql": jql_query,
                    "startAt": start_at,
                    "maxResults": 1000  # Jira's max per request
                }
                response = requests.get(url, params=params, auth=self.auth, timeout=self.api_timeout, headers=headers)
                if response.status_code == 200:
                    result = response.json()
                    issues = result.get("issues", [])
                    all_issues.extend(issues)
                    if len(issues) < 1000:
                        break
                    start_at += 1000
                else:
                    error_message = f"Failed to execute JQL query. Error code: {response.status_code}\nError message: {response.text}"
                    raise RuntimeError(error_message)
            return all_issues
        except Exception as e:
            raise RuntimeError(f"Error occurred while executing JQL query: {e}")

jira_client = JiraClient()
