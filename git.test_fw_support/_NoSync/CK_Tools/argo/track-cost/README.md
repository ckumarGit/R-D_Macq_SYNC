LLM Cost Tracking tools

Files:
- `llm_cost_estimator.py` — scan Copilot debug logs and estimate token costs.

Quick run example (adjust paths):

```bash
python3 llm_cost_estimator.py \
  --models /home/ckuma2/.vscode-server/data/User/workspaceStorage/a9b2fb1f2362f9a56d597b15ffa2672f/GitHub.copilot-chat/debug-logs/243d4aac-0838-4e86-a5fc-ffb5341939ad/models.json \
  --logs /home/ckuma2/.vscode-server/data/User/workspaceStorage/a9b2fb1f2362f9a56d597b15ffa2672f/GitHub.copilot-chat/debug-logs/243d4aac-0838-4e86-a5fc-ffb5341939ad
```

Notes:
- Run with `python3` to avoid shebang/noexec issues in some environments.
- If you want, I can add a wrapper that auto-detects the current Copilot debug-log path.
