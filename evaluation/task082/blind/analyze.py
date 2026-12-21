"""Sanitized metrics per blind run (operator-only).

    python evaluation/task082/blind/analyze.py "$BLIND_WORK/runs"

Prints counts only: no transcript text leaves the run folder.
"""

import json
import sys
from collections import Counter
from pathlib import Path


def run(path: Path) -> dict:
    tools: Counter = Counter()
    bugatlas: Counter = Counter()
    offers_seen = 0
    limits: Counter = Counter()
    errors = 0
    corrects = 0
    cleanup = 0
    result = {}
    network = console = 0
    skills_read = []
    for line in (path / "stream.jsonl").read_text().splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "assistant":
            for c in d["message"].get("content", []):
                if c.get("type") != "tool_use":
                    continue
                name = c["name"]
                tools[name.split("__")[1] if name.startswith("mcp__") else name] += 1
                inp = c.get("input") or {}
                if name.startswith("mcp__bugatlas__"):
                    tool = name.split("__")[2]
                    bugatlas[tool] += 1
                    if tool == "explore_next":
                        limits[str(inp.get("limit", "omitted"))] += 1
                    if tool == "record_outcomes":
                        corrects += sum(
                            1 for o in inp.get("outcomes", []) if o.get("corrects")
                        )
                    if tool == "explore_next":
                        cleanup += sum(
                            1
                            for o in inp.get("observations", []) or []
                            if o.get("cleanup")
                        )
                if "network" in name:
                    network += 1
                if "console" in name:
                    console += 1
                if name == "Skill":
                    skills_read.append(inp.get("skill") or inp.get("command"))
                if name == "Read":
                    skills_read.append(
                        str(inp.get("file_path", "")).split("/skills/")[-1]
                    )
        if d.get("type") == "user":
            for c in d["message"].get("content", []):
                if c.get("type") == "tool_result" and c.get("is_error"):
                    errors += 1
                if c.get("type") == "tool_result":
                    text = json.dumps(c.get("content"))
                    offers_seen += text.count('\\"candidates\\":[{') + text.count(
                        '"candidates":[{'
                    )
        if d.get("type") == "result":
            result = d
    meta = (
        json.loads((path / "meta.json").read_text())
        if (path / "meta.json").exists()
        else {}
    )
    usage = result.get("usage", {})
    return {
        "run": path.name,
        "seconds": meta.get("seconds"),
        "end": result.get("subtype"),
        "turns": result.get("num_turns"),
        "tool_calls": sum(tools.values()),
        "by_server": {
            "playwright": sum(v for k, v in tools.items() if k == "playwright"),
            "bugatlas": sum(bugatlas.values()),
        },
        "bugatlas": dict(bugatlas),
        "explore_limits": dict(limits),
        "responses_with_offers": offers_seen,
        "corrects": corrects,
        "cleanup_marked": cleanup,
        "tool_errors": errors,
        "network_calls": network,
        "console_calls": console,
        "skills": skills_read,
        "tokens": {
            k: usage.get(k)
            for k in (
                "input_tokens",
                "output_tokens",
                "cache_read_input_tokens",
                "cache_creation_input_tokens",
            )
        },
        "cost_usd_reported": result.get("total_cost_usd"),
    }


if __name__ == "__main__":
    runs = Path(sys.argv[1])
    rows = [run(p) for p in sorted(runs.iterdir()) if (p / "stream.jsonl").exists()]
    print(json.dumps(rows, indent=1))
