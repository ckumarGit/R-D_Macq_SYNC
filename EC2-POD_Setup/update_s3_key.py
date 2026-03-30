import subprocess
import json

# AWS CLI command
command = (
    "aws sts assume-role-with-web-identity "
    "--role-arn arn:aws:iam::842602630922:role/syd.quasar.dataeks.evn..approle "
    "--role-session-name cdhnolnd "
    "--web-identity-token file:///var/run/secrets/eks.amazonaws.com/serviceaccount/token "
    "--duration-seconds 43200"
)

# Run the command and capture the output
result = subprocess.run(command, shell=True, capture_output=True, text=True)

# Check if the command was successful
if result.returncode != 0:
    print(f"Error running command: {result.stderr}")
    exit(1)

# Parse the JSON output
credentials = json.loads(result.stdout)

# Extract the necessary values
access_key_id = credentials["Credentials"]["AccessKeyId"]
secret_access_key = credentials["Credentials"]["SecretAccessKey"]
session_token = credentials["Credentials"]["SessionToken"]

# Update the old string with the new values
new_string = f"""[default]
aws_access_key_id = {access_key_id}
aws_secret_access_key = {secret_access_key}
aws_session_token = {session_token}
"""

# Print the updated string
print(new_string)
