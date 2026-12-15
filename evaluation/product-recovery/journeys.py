"""Scripted STDIO journeys over the routine-3 profile, for before/after comparison.

Usage (from the repository root):

    python evaluation/product-recovery/journeys.py --checkout . --out after.json
    python evaluation/product-recovery/journeys.py --checkout /path/to/old --out before.json

The scripted agent reads each tool's published input schema and drops keys it
does not offer. When a call is rejected it tries the scenario's documented
fallback (what a careful agent would do next) and counts every attempt. It never
reads the server's code, never retries a rejected call unchanged, and never
widens a grant to get past a refusal. All data is fictional and local: the
server runs as a subprocess on temporary SQLite files and contacts nothing.

This measures contract friction and suggestion content on synthetic fixtures.
It does not measure what a real agent would find in a real application.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
RESTATEMENTS = (
    "Check equivalent operation consistency",
    "Check data consistency across views",
)


def size(value: object) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


class Agent:
    def __init__(self, client: ClientSession, tools: dict[str, Any]) -> None:
        self.client = client
        self.tools = tools
        self.calls: list[dict[str, Any]] = []

    def offered(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        keys = set(self.tools[tool].inputSchema.get("properties", {}))
        return {key: value for key, value in args.items() if key in keys}

    async def call(
        self, tool: str, args: dict[str, Any], label: str
    ) -> tuple[bool, dict[str, Any]]:
        args = self.offered(tool, args)
        response = await self.client.call_tool(tool, args)
        text = response.content[0].text if response.content else ""
        if response.isError:
            try:
                payload = json.loads(text)
            except ValueError:
                payload = {"error": "unparsed", "detail": text[:300]}
        else:
            payload = response.structuredContent or {}
        self.calls.append(
            {
                "label": label,
                "tool": tool,
                "ok": not response.isError,
                "request_bytes": size(args),
                "response_bytes": len(text.encode()),
                "error": None
                if not response.isError
                else {
                    key: payload.get(key)
                    for key in (
                        "error",
                        "class",
                        "requires_operator",
                        "retryable",
                        "field",
                    )
                },
            }
        )
        return not response.isError, payload


def remap(
    observation: dict[str, Any],
    original: list[dict[str, Any]],
    fallback: list[dict[str, Any]],
) -> dict[str, Any]:
    """Point an observation at the fallback plan row that replaced its original row."""
    for old, new in zip(original, fallback, strict=False):
        if observation.get("component") == old["component"]:
            ops = new["operations"]
            operation = observation.get("operation")
            return {
                **observation,
                "component": new["component"],
                "operation": operation if operation in ops else ops[-1],
            }
    return observation


async def journey(agent: Agent, scenario: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"id": scenario["id"], "held_out": scenario["held_out"]}
    start = scenario["start"]
    ok, started = await agent.call("start_exploration", start, "start")
    plan = start["plan"]
    fallback_used = False
    for alternative in scenario.get("start_fallbacks", []):
        if ok:
            break
        fallback_used = True
        plan = alternative.get("plan", plan)
        ok, started = await agent.call(
            "start_exploration", {**start, **alternative}, "start-retry"
        )
    result["start_notes"] = started.get("notes", []) if ok else []
    result["start_used_fallback"] = fallback_used
    if not ok:
        result["abandoned"] = "start"
        return result
    sid = started["session_id"]
    result["excluded_operations"] = started["authorization"].get("excluded_operations")
    result["excluded_conditions"] = started["authorization"].get("excluded_conditions")
    shortlist: list[dict[str, Any]] = []
    for index, batch in enumerate(scenario["batches"]):
        observations = [
            remap(item, start["plan"], plan) if fallback_used else item
            for item in batch["observations"]
        ]
        args = {
            "session_id": sid,
            "observations": observations,
            "relations": batch["relations"],
            "limit": 5,
        }
        ok, explored = await agent.call("explore_next", args, f"explore-{index}")
        for relations in batch.get("relation_fallbacks", []):
            if ok:
                break
            ok, explored = await agent.call(
                "explore_next",
                {**args, "relations": relations},
                f"explore-{index}-retry",
            )
        if not ok:
            result["abandoned"] = f"explore-{index}"
            return result
        shortlist = explored.get("candidates", [])
        result.setdefault("batches", []).append(
            {
                "saved": explored.get("saved"),
                "context": explored.get("context"),
                "deferred": explored.get("deferred"),
                "candidates": [
                    {key: item.get(key) for key in ("title", "area", "ready", "oracle")}
                    for item in shortlist
                ],
            }
        )
    recorded = []
    for position, outcome in enumerate(scenario["outcomes"]):
        if position >= len(shortlist):
            break
        candidate = shortlist[position]["id"]
        ok, detail = await agent.call(
            "explore_next",
            {"session_id": sid, "detail": candidate},
            f"detail-{position}",
        )
        cases = (detail.get("detail") or {}).get("variations", []) if ok else []
        item: dict[str, Any] = {
            "candidate": candidate,
            "outcome": outcome,
            "summary": f"Scripted {outcome} on fictional fixture data.",
            "evidence": [
                {"ref": f"fixture-shot-{position}", "shows": "Synthetic screen state"}
            ],
        }
        if outcome == "blocked":
            item["blocked_reason"] = "The fixture coupon expired before the check ran."
        else:
            item["variations"] = (
                [cases[0].split(":")[0]] if cases else ["representative input"]
            )
        if outcome == "suspected_defect":
            item["confidence"] = "medium"
        ok, answer = await agent.call(
            "record_outcomes",
            {"session_id": sid, "outcomes": [item]},
            f"record-{position}",
        )
        recorded.append(
            {
                "asked": outcome,
                "ok": ok,
                "reported": [
                    entry.get("outcome") for entry in answer.get("recorded", [])
                ]
                if ok
                else None,
                "evidence": [
                    entry.get("evidence") for entry in answer.get("recorded", [])
                ]
                if ok
                else None,
                "detail_variations": cases[:3],
            }
        )
    result["recorded"] = recorded
    if shortlist and scenario["outcomes"] and scenario["outcomes"][-1] == "passed":
        ok, after = await agent.call(
            "explore_next", {"session_id": sid, "limit": 5}, "after-pass"
        )
        result["after_pass"] = (
            [item.get("title") for item in after.get("candidates", [])] if ok else None
        )
    await agent.call("start_exploration", {"session_id": sid}, "resume")
    ok, finished = await agent.call(
        "finish_exploration", {"session_id": sid, "acknowledge_active": True}, "finish"
    )
    result["finish"] = (
        {
            key: finished.get(key)
            for key in ("status", "investigations", "evidence", "explored")
        }
        if ok
        else None
    )
    return result


async def restriction(agent: Agent, case: dict[str, Any]) -> dict[str, Any]:
    args = {
        "objective": f"Restriction check {case['id']} on fictional data",
        "environment": "Local fixture lab",
        "plan": case["plan"],
        "exclude": case["exclude"],
    }
    ok, payload = await agent.call(
        "start_exploration", args, f"restriction-{case['id']}"
    )
    outcome = "rejected" if not ok else "accepted"
    vetoes = (
        payload.get("authorization", {}).get("excluded_operations", []) if ok else []
    )
    kept = {str(v).replace(" ", "_").casefold() for v in vetoes or []}
    if ok and all(
        veto.replace(" ", "_").casefold() in kept
        for veto in case["exclude"].get("operations", [])
    ):
        outcome = "accepted_with_veto"
    return {
        "id": case["id"],
        "expected": case["expect"],
        "observed": outcome,
        "error": None
        if ok
        else {key: payload.get(key) for key in ("error", "class", "requires_operator")},
        "vetoes": vetoes,
    }


async def run(checkout: Path) -> dict[str, Any]:
    spec = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
    output: dict[str, Any] = {"journeys": [], "restrictions": []}
    data = Path(tempfile.mkdtemp())
    params = StdioServerParameters(
        command=sys.executable,
        cwd=str(checkout),
        env={"PYTHONPATH": str(checkout / "src")},
        args=[
            "-c",
            BOOT,
            "mcp",
            "serve",
            "--root",
            str(checkout / "knowledge"),
            "--index",
            str(data / "knowledge.sqlite3"),
            "--session-store",
            str(data / "sessions.sqlite3"),
            "--telemetry-store",
            str(data / "telemetry.sqlite3"),
            "--tool-profile",
            "routine-3",
        ],
    )
    async with (
        stdio_client(params) as (read, write),
        ClientSession(
            read, write, read_timeout_seconds=timedelta(seconds=120)
        ) as client,
    ):
        await client.initialize()
        tools = {item.name: item for item in (await client.list_tools()).tools}
        for scenario in spec["scenarios"]:
            agent = Agent(client, tools)
            outcome = await journey(agent, scenario)
            outcome["calls"] = agent.calls
            output["journeys"].append(outcome)
        agent = Agent(client, tools)
        for case in spec["restrictions"]:
            output["restrictions"].append(await restriction(agent, case))
    return output


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    rows = {}
    for item in data["journeys"]:
        calls = item["calls"]
        candidates = [
            c for batch in item.get("batches", []) for c in batch["candidates"]
        ]
        last = (
            item.get("batches", [{}])[-1].get("candidates", [])
            if item.get("batches")
            else []
        )
        rows[item["id"]] = {
            "completed": "abandoned" not in item and item.get("finish") is not None,
            "calls": len(calls),
            "rejected": sum(not c["ok"] for c in calls),
            "operator_escalations": sum(
                bool(c["error"] and c["error"].get("requires_operator")) for c in calls
            ),
            "bytes": sum(c["request_bytes"] + c["response_bytes"] for c in calls),
            "domain_candidates_last": sum(
                c.get("oracle") == "domain_knowledge" for c in last
            ),
            "restatements_last": sum(
                any(str(c.get("title")).startswith(p) for p in RESTATEMENTS)
                for c in last
            ),
            "candidates_seen": len(candidates),
        }
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    data = asyncio.run(run(options.checkout.resolve()))
    data["summary"] = summarize(data)
    options.out.write_text(
        json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(data["summary"], indent=1))


if __name__ == "__main__":
    main()
