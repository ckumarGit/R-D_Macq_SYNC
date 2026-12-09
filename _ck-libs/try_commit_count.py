'''
To get the count of commits between two dates using the Bitbucket API, you can use the commits endpoint and filter by the date range. Here's an example of how you can construct the URL to get the count of commits between two dates:
'''

import requests
import os
from datetime import datetime

# Define your variables
project = "CGMDE"
repo = "everest-helm-apps"
branch = "non"
start_date = datetime.strptime("2024-11-01T00:00:00Z", "%Y-%m-%dT%H:%M:%SZ")
end_date = datetime.strptime("2024-11-30T23:59:59Z", "%Y-%m-%dT%H:%M:%SZ")

# Construct the URL
url = f"https://stash.internal.macquarie.com/rest/api/1.0/projects/{project}/repos/{repo}/commits?until={branch}&limit=100"
user = os.environ.get('user')
password = os.environ.get('password')

commit_count = 0
start = 0

while True:
    # Make the request
    response = requests.get(f"{url}&start={start}", auth=(user, password))

    # Check if the request was successful
    if response.status_code == 200:
        commits = response.json()
        for commit in commits['values']:
            # Convert the Unix timestamp to a datetime object
            commit_date = datetime.fromtimestamp(commit['authorTimestamp'] / 1000)
            if start_date <= commit_date <= end_date:
                commit_count += 1
        if commits['isLastPage']:
            break
        start = commits['nextPageStart']
    else:
        print(f"Failed to retrieve commits: {response.status_code} - {response.text}")
        break

print(f"Number of commits between {start_date} and {end_date}: {commit_count}")


"""
In this example:

Replace your_project, your_repo, your_branch, username, and password with your actual project, repository, branch, and authentication details.
The start_date and end_date are in ISO 8601 format.
The URL is constructed to filter commits by the specified date range.
The request is made using the requests library.
The number of commits is counted by checking the length of the values list in the response.
Make sure to handle authentication properly and securely in your actual implementation.
"""