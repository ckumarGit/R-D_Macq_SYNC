# Troubleshooting Guide

## Common Issues and Solutions

### 1. Permission Denied When Deleting `.claude.json`

If you cannot delete `/Users/ckuma2/.claude.json` (directory or file):

- Check ownership and permissions:
	```sh
	ls -ld /Users/ckuma2/.claude.json
	ls -ld /Users/ckuma2/
	```
- Add write permission:
	```sh
	chmod u+w /Users/ckuma2/.claude.json
	```
- Remove immutable flag (macOS only):
	```sh
	chflags nouchg /Users/ckuma2/.claude.json
	```
- Remove ACLs (if present):
	```sh
	chmod -N /Users/ckuma2/.claude.json
	```
- Try deleting again:
	```sh
	rm -r /Users/ckuma2/.claude.json
	```

If you still get permission denied, contact your system administrator.

### 2. Uninstalling Claude Code Does Not Remove `.claude.json`

Uninstalling the npm package only removes the CLI tool. You must manually delete config files like `.claude.json` and `.claude/settings.json` if needed.

### 3. Profile Not Found Errors

Make sure you use the correct profile name from your AWS config:
```sh
aws sso login --profile non-ClaudeCoders-842602630922
```

### 4. EISDIR Error: `.claude.json` Is a Directory

Claude Code expects `.claude.json` to be a file. If it is a directory, remove or rename it before running Claude Code.

### 5. Checking Who Created a File or Directory

Use:
```sh
ls -ld /Users/ckuma2/.claude.json
```
The owner is shown, but macOS does not record which application created it.

### 6. Listing Hidden Files and Directories

To list all hidden files and directories:
```sh
ls -la ~
```
To list only hidden directories starting with `.cloude`:
```sh
ls -ld ~/.cloude*/
```

### 7. Additional useful commands

List Profile
```sh
	aws configure list-profiles
```

---
# Step-by-Step Guide: Setting Up AWS SSO and Node.js Environment for CloudeCode

This guide walks you through the process of configuring AWS SSO and Node.js/npm for CloudeCode, including troubleshooting common issues.

---

## 1. AWS SSO Configuration

### a. Start AWS SSO Setup
Run:
```sh
aws configure sso
```

### b. Enter SSO Details
- **SSO session name**: Choose a name (e.g., `cloudecode` or your account/role name)
- **SSO start URL**: `https://macquarie.awsapps.com/start`
- **SSO region**: `ap-southeast-2`
- **SSO registration scopes**: Usually `sso:account:access` (press Enter)

--- Reference : https://macquarie.atlassian.net/wiki/spaces/~mjacob5/pages/1391894130/Claude+Code+Set+up
```ini
[profile 842602630922_non-ClaudeCoders]
sso_start_url = https://macquarie.awsapps.com/start
sso_region = ap-southeast-2
sso_account_id = 842602630922
sso_role_name = non-ClaudeCoders
region = us-east-1
```

To list and verify your AWS profile, run:
```sh
aws configure list --profile 842602630922_non-ClaudeCoders
```
---

### c. Authorize in Browser
- The CLI will attempt to open the SSO authorization page in your browser.
- If it does not open automatically, copy and paste the provided URL into your browser.
- Complete the login and authorization steps.

### d. Select Account and Role
- Choose the AWS account and role as prompted.
- Example: Account ID `842602630922`, Role `non-ClaudeCoders`

### e. Set Default Region and Output Format
- **Default client Region**: `ap-southeast-2`
- **CLI default output format**: `json` (or press Enter for default)
- **Profile name**: Accept the suggested name or enter your own.

---

## 2. Node.js and npm Setup

### a. Check Node.js and npm Versions
Run:
```sh
node -v
npm -v
```
Ensure you have recent versions (e.g., Node.js v24+, npm v11+).

### b. Configure npm to Use Custom CA Certificate
If you need to use a custom CA certificate (e.g., for CloudeCode):

#### Common Mistake
Do **not** use:
```sh
npm config -g cafile <path>
```
#### Correct Command (User Level)
Use:
```sh
npm config set cafile=/Users/ckuma2/Documents/Resources/CloudeCode/MRP-latest.pem
```

#### Verify
Run:
```sh
npm config get cafile
```
You should see your certificate path.

#### If You Need Global Config (Admin Only)
If you have admin rights, you can use:
```sh
sudo npm config set cafile=/Users/ckuma2/Documents/Resources/CloudeCode/MRP-latest.pem --global
```


## 3. Installing Claude Code (No Admin Rights)

If you get a permissions error (EACCES) when running:

```sh
npm install -g @anthropic-ai/claude-code
```

You do not have rights to install global npm packages. Use one of the following methods:

### Option 1: Local Install (Recommended)

1. In your project directory, run:
	```sh
	npm install @anthropic-ai/claude-code
	npx @anthropic-ai/claude-code --help
	npx @anthropic-ai/claude-code --version

	---

	## 4. Using Multiple AWS Profiles (Best Practice)

	You do not need to overwrite your existing `[default]` credentials in `~/.aws/credentials` to use CloudeCode or other AWS accounts. Instead, use multiple named profiles.

	### How to Set Up Multiple Profiles

	1. **Keep your current `[default]` profile** for your existing AWS bucket or account.
	2. **Add new profiles** for CloudeCode or other accounts in both `~/.aws/config` and `~/.aws/credentials` (if needed).

	#### Example: `~/.aws/config`
	```ini
	[default]
	region=ap-southeast-2
	output=json
	ca_bundle = /Users/ckuma2/Library/CloudStorage/OneDrive-MacquarieGroup/Documents/Resources/EC2_Files/aws_cli_setup/netskope-cert-bundle-output.pem

	[profile non-ClaudeCoders-842602630922]
	sso_session = 842602630922_non-ClaudeCoders
	sso_account_id = 842602630922
	sso_role_name = non-ClaudeCoders
	region = ap-southeast-2
	output = json
	```

	#### Example: `~/.aws/credentials`
	```ini
	[default]
	aws_access_key_id = <your-default-access-key>
	aws_secret_access_key = <your-default-secret-key>

	[non-ClaudeCoders-842602630922]
	aws_access_key_id = <cloudecode-access-key>
	aws_secret_access_key = <cloudecode-secret-key>
	```
	> If you are using SSO, you may not need to add access keys for SSO profiles in `credentials`—the CLI will handle SSO authentication.

	### How to Use a Specific Profile

	When running AWS CLI commands for CloudeCode, specify the profile:
	```sh
	aws s3 ls --profile non-ClaudeCoders-842602630922
	```
	Or set the environment variable for a session:
	```sh
	export AWS_PROFILE=non-ClaudeCoders-842602630922
	```

	### Summary
	- You can have as many profiles as you want in both `config` and `credentials`.
	- Do not overwrite your `[default]` unless you want to change your default account.
	- Use the `--profile` flag or `AWS_PROFILE` environment variable to switch between them.
	```
2. Use `npx` to run Claude Code as shown above.

### Option 2: User Directory for Global npm Packages

1. Set up npm to use a directory in your home folder:
	```sh
	mkdir -p ~/.npm-global
	npm config set prefix ~/.npm-global
	```
2. Add this to your `~/.zshrc`:
	```sh
	export PATH="$HOME/.npm-global/bin:$PATH"
	```
3. Reload your shell:
	```sh
	source ~/.zshrc
	```
4. Now install and use Claude Code globally:
	```sh
	npm install -g @anthropic-ai/claude-code
	npx @anthropic-ai/claude-code --help
	npx @anthropic-ai/claude-code --version
	```
## 4. Modify/create ~/.claude/settings.json
{
  "model": "sonnet",
  "env": {
    "AWS_PROFILE": "non-ClaudeCoders-842602630922",
    "AWS_REGION": "us-east-1",
    "ACCOUNT_ID": "842602630922",
    "ANTHROPIC_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/gd7aaxk3jksr",
    "ANTHROPIC_SMALL_FAST_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/dh1246kzoe8g",
    "CLAUDE_CODE_SUBAGENT_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/gd7aaxk3jksr",
    "CLAUDE_CODE_USE_BEDROCK": 1,
    "ANTHROPIC_REQUEST_TIMEOUT": 600,
    "API_TIMEOUT_MS": 600000
  }
}

## 5. Modify/create ~/.claude/settings.json for auto session login
"awsAuthRefresh": "aws sso login --profile non-ClaudeCoders-842602630922"

  How This Works

  Now when Claude Code detects that your AWS credentials have expired (either from timestamp checks or Bedrock authentication errors), it will automatically:

  1. Run the SSO login command: aws sso login --profile non-ClaudeCoders-842602630922
  2. Display the output to you: You'll see any browser authentication prompts or verification codes
  3. Wait for you to complete the browser authentication
  4. Retry the original request with fresh credentials
  5. Continue your session seamlessly

  What You'll Experience

  - No more session interruptions: Stay in Claude Code when credentials expire
  - Automatic detection: Claude Code handles the timing automatically
  - Browser auth support: You'll see authentication codes to enter in your browser
  - Seamless continuation: After authentication, your original request will continue

  The configuration is now active and will take effect immediately. You won't need to manually exit Claude Code and run aws sso login anymore - it will happen automatically when needed!

ckuma2@H9Y20JKQND ~ % cat ~/.claude/settings.json
{
  "env": {
    "AWS_PROFILE": "non-ClaudeCoders-842602630922",
    "AWS_REGION": "us-east-1",
    "ACCOUNT_ID": "842602630922",
    "ANTHROPIC_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/gd7aaxk3jksr",
    "ANTHROPIC_SMALL_FAST_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/dh1246kzoe8g",
    "CLAUDE_CODE_SUBAGENT_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/gd7aaxk3jksr",
    "CLAUDE_CODE_USE_BEDROCK": "1",
    "ANTHROPIC_REQUEST_TIMEOUT": "600",
    "API_TIMEOUT_MS": "600000"
  },
  "model": "sonnet",
  "alwaysThinkingEnabled": true
}
ckuma2@H9Y20JKQND ~ %
ckuma2@H9Y20JKQND ~ %
ckuma2@H9Y20JKQND ~ %
ckuma2@H9Y20JKQND ~ % cat ~/.claude/settings.json
{
  "awsAuthRefresh": "aws sso login --profile non-ClaudeCoders-842602630922",
  "env": {
    "AWS_PROFILE": "non-ClaudeCoders-842602630922",
    "AWS_REGION": "us-east-1",
    "ACCOUNT_ID": "842602630922",
    "ANTHROPIC_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/gd7aaxk3jksr",
    "ANTHROPIC_SMALL_FAST_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/dh1246kzoe8g",
    "CLAUDE_CODE_SUBAGENT_MODEL": "arn:aws:bedrock:us-east-1:842602630922:application-inference-profile/gd7aaxk3jksr",
    "CLAUDE_CODE_USE_BEDROCK": "1",
    "ANTHROPIC_REQUEST_TIMEOUT": "600",
    "API_TIMEOUT_MS": "600000"
  },
  "model": "sonnet",
  "alwaysThinkingEnabled": true
}

## 5. Login and enter to Cloude Code

aws sso login --profile non-ClaudeCoders-842602630922

aws sts get-caller-identity --profile non-ClaudeCoders-842602630922

# Start Claude
npx @anthropic-ai/claude-code