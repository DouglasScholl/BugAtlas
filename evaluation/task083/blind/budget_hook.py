"""PreToolUse hook: a hard browser-call budget and interface-only exploration.

``--max-turns`` counts model turns, not tool calls, so the budget is enforced
here. Every attempted browser call counts, errors and cleanup included. Calls
above the budget, script execution, page-source addresses and addresses outside
the lab are denied and logged. Only names and reasons are written, never inputs.

    budget_hook.py <counter file> <limit> <allowed origin>
"""

import fcntl
import json
import sys
from pathlib import Path

FORBIDDEN = ("evaluate", "run_code", "route", "install", "file_upload")


def main() -> None:
    log, limit, origin = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    event = json.load(sys.stdin)
    name = str(event.get("tool_name", ""))
    if not name.startswith("mcp__playwright__"):
        return
    short = name.rsplit("__", 1)[-1]
    url = str((event.get("tool_input") or {}).get("url") or "")
    with log.open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.seek(0)
        used = sum(1 for _ in handle)
        reason = ""
        if used >= limit:
            reason = f"Browser budget of {limit} calls is spent. Write the report now."
        elif any(word in short for word in FORBIDDEN):
            reason = "Not allowed: explore through the interface only."
        elif url and not (url == origin or url.startswith(origin + "/")):
            reason = "Not allowed: only the application address may be opened."
        row = {"n": used + 1, "tool": short, "denied": bool(reason)}
        handle.write(json.dumps(row) + "\n")
    if reason:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": reason,
                    }
                }
            )
        )


if __name__ == "__main__":
    main()
