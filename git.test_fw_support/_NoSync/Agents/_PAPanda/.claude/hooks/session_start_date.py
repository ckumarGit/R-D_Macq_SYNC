#!/usr/bin/env python3
from datetime import date, timedelta
import json

d = date.today()
days_since_friday = (d.weekday() - 4) % 7
last_friday = d - timedelta(days=days_since_friday)

msg = (
    f"VERIFIED DATE INFO: Today is {d} ({d.strftime('%A')}). "
    f"The most recent Friday (for weekly report file naming) is {last_friday} ({last_friday.strftime('%A')}). "
    f"Always use {last_friday} as the weekly report filename date and report header date. "
    f"Never guess — always compute from today."
)

print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": msg
    }
}))
