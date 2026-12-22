"""Counts and event order per run; no transcript text leaves the run folder.

    python evaluation/task083/blind/analyze.py DIR/runs [--output metrics.json]

"available" (tools listed), "skills" (loaded), "opened" (session started),
"queries" (explore_next that saved facts), "offers" (suggestions shown) and
"recorded" are separate facts: none of them implies the next.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False).encode())


def analyze(run: Path) -> dict[str, Any]:
    calls: Counter[str] = Counter()
    bytes_in: Counter[str] = Counter()
    names: dict[str, str] = {}
    order: list[str] = []
    skills: list[str] = []
    queries = asked = offers = facts = errors = 0
    first_query: dict[str, int] | None = None
    available: list[str] = []
    final: dict[str, Any] = {}
    asking: dict[str, bool] = {}
    for line in (run / "stream.jsonl").read_text().splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            available = event.get("tools", [])
        elif kind == "result":
            final = event
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for item in content:
            if item.get("type") == "tool_use":
                name = item["name"]
                names[item["id"]] = name
                source = name.split("__")[1] if name.startswith("mcp__") else name
                calls[source] += 1
                value = item.get("input") or {}
                if name == "Skill":
                    skills.append(str(value.get("skill") or value.get("command")))
                path = str(value.get("file_path", ""))
                if name == "Read" and "/skills/" in path:
                    skills.append(path.split("/skills/")[-1])
                if source == "bugatlas":
                    tool = name.split("__")[2]
                    calls["bugatlas." + tool] += 1
                    order.append(tool)
                    if tool == "explore_next" and value.get("observations"):
                        queries += 1
                        facts += len(value["observations"])
                        limit = value.get("limit", "omitted")
                        asking[item["id"]] = limit != 0
                        asked += limit != 0
                        order[-1] = f"explore_next(limit={limit})"
                        if first_query is None and limit != 0:
                            first_query = {
                                "browser_calls_before": calls["playwright"],
                                "tool_calls_before": sum(
                                    v for k, v in calls.items() if "." not in k
                                )
                                - 1,
                            }
                elif source == "playwright" and (not order or order[-1] != "browser"):
                    order.append("browser")
            elif item.get("type") == "tool_result":
                name = names.get(item.get("tool_use_id", ""), "?")
                source = name.split("__")[1] if name.startswith("mcp__") else name
                bytes_in[source] += size(item.get("content"))
                errors += bool(item.get("is_error"))
                if asking.get(item.get("tool_use_id", "")):
                    text = json.dumps(item.get("content"))
                    offers += text.count('\\"id\\":\\"HYP-')
    log = run / "browser.jsonl"
    browser = (
        [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    )
    usage = final.get("usage") or {}
    return {
        "run": run.name,
        **json.loads((run / "meta.json").read_text()),
        "atlas_tools_available": sum("bugatlas" in t for t in available),
        "tool_search": "ToolSearch" in available,
        "skills": skills,
        "browser_calls": len(browser),
        "browser_denied": dict(Counter(r["tool"] for r in browser if r["denied"])),
        "browser_network_or_console": sum(
            "network" in r["tool"] or "console" in r["tool"] for r in browser
        ),
        "atlas": {k[9:]: v for k, v in calls.items() if k.startswith("bugatlas.")},
        "queries_with_facts": queries,
        "queries_asking_an_offer": asked,
        "facts_saved": facts,
        "offers_shown": offers,
        "first_contextual_query": first_query,
        "tool_errors": errors,
        "result_bytes_by_source": dict(bytes_in),
        "turns": final.get("num_turns"),
        "cost_usd": round(final.get("total_cost_usd") or 0, 3),
        "tokens": {
            key: usage.get(key)
            for key in (
                "input_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
                "output_tokens",
            )
        },
        "order": order,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("runs", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    rows = [analyze(r) for r in sorted(a.runs.iterdir()) if (r / "meta.json").exists()]
    if a.output:
        a.output.write_text(json.dumps(rows, indent=1) + "\n")
    for r in rows:
        print(
            r["run"],
            f"{r['seconds']}s ${r['cost_usd']} browser={r['browser_calls']}",
            f"denied={r['browser_denied']} atlas={r['atlas']}",
            f"asked={r['queries_asking_an_offer']} offers={r['offers_shown']}",
            f"first={r['first_contextual_query']} skills={r['skills']}",
            f"restored={r['state_restored']} errors={r['tool_errors']}",
        )


if __name__ == "__main__":
    main()
