"""Scripted STDIO scenarios for the exploratory-intelligence evaluation (TASK-069).

    python evaluation/exploratory-intelligence/harness.py --checkout . --set dev --out after-dev.json

``--checkout`` is any worktree; the server runs as a subprocess over temporary
SQLite files, so a base commit gives the "before" numbers with the same script.
A scripted agent reads each tool's published schema and drops keys it does not
offer (an older server has no ``entity``/``attribute``), never retries a rejected
call unchanged and never widens a grant. Every observation, relation and outcome
is *simulated* by the scenario file; nothing here is observed in a real
application, so the numbers measure planner behaviour on fixtures, not defect
discovery. Harness detail reads are not counted as agent calls.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
# Independent of the product's own detector: a deliberately broad verb list.
CHANGING = re.compile(
    r"\b(reorder\w*|enter|type|upload|drag|trigger|resolve|remove|replace|rename|"
    r"insert|paste|toggle|place|checkout|pay|create|add(?! up)|delete|edit|save|submit|"
    r"approve|cancel|refund|assign|transfer|apply|restart|reboot|import|"
    r"prepare|attempt|click|press|set|change|update)\b",
    re.IGNORECASE,
)
# A step that only mentions a change to say it is omitted or forbidden is not an instruction.
NEGATED = re.compile(
    r"(omitted|do not|never|without|only if|if authorized|where authorized|not authorized|skip)",
    re.IGNORECASE,
)
ASSERTIVE = re.compile(
    r"\b(differ\w*|disagree\w*|diverg\w*|mismatch\w*|contradict\w*)\b", re.IGNORECASE
)


def size(value: object) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


class Agent:
    def __init__(self, client: ClientSession, tools: dict[str, Any]) -> None:
        self.client, self.tools = client, tools
        self.calls = 0
        self.rejected = 0
        self.bytes = 0
        self.dropped: set[str] = set()

    def offered(self, tool: str, args: Any) -> Any:
        props = self.tools[tool].inputSchema.get("properties", {})
        return {k: v for k, v in args.items() if k in props}

    def observations(
        self, tool: str, items: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        schema = json.dumps(self.tools[tool].inputSchema)
        kept = []
        for item in items:
            row = {}
            for key, value in item.items():
                if key in {"entity", "attribute", "basis"} and f'"{key}"' not in schema:
                    self.dropped.add(key)
                    continue
                row[key] = value
            kept.append(row)
        return kept

    async def call(
        self, tool: str, args: dict[str, Any], *, counted: bool = True
    ) -> tuple[bool, dict[str, Any]]:
        args = self.offered(tool, args)
        if "observations" in args:
            args["observations"] = self.observations(tool, args["observations"])
        response = await self.client.call_tool(tool, args)
        text = response.content[0].text if response.content else ""
        if counted:
            self.calls += 1
            self.bytes += len(text.encode())
        if response.isError:
            if counted:
                self.rejected += 1
            try:
                return False, json.loads(text)
            except ValueError:
                return False, {"error": "unparsed", "detail": text[:200]}
        return True, response.structuredContent or {}


def server(checkout: Path, data: Path) -> StdioServerParameters:
    return StdioServerParameters(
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
            str(data / "k.sqlite3"),
            "--session-store",
            str(data / "s.sqlite3"),
            "--telemetry-store",
            str(data / "t.sqlite3"),
            "--tool-profile",
            "routine-3",
        ],
    )


def obs_row(item: dict[str, Any], target: str | None) -> dict[str, Any]:
    row = {
        "component": "data_table",
        "operation": "read",
        "evidence": [f"{item['key']}.png"],
    }
    row.update(item)
    if target and "target" not in row:
        row["target"] = target
    return row


async def read(
    agent: Agent, sid: str, labels: dict[str, str], shown: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    rows = []
    for item in shown:
        ok, detail = await agent.call(
            "explore_next", {"session_id": sid, "detail": item["id"]}, counted=False
        )
        d = detail.get("detail", {}) if ok else {}
        target = labels.get(item.get("area", "").split(":")[0], "?")
        steps = " ".join(d.get("procedure", [])[:1])
        rows.append(
            {
                "id": item["id"],
                "title": item["title"],
                "ready": item["ready"],
                "target": target,
                "needs": item.get("needs"),
                "oracle": item.get("oracle"),
                "text": f"[{target}] {item['title']} | {steps} | {item.get('needs') or ''}",
                "instructions": " ".join(
                    [*d.get("procedure", [])[1:], *d.get("variations", [])]
                ),
            }
        )
    return rows


def is_changing(text: str) -> bool:
    return any(
        not NEGATED.search(sentence) and CHANGING.search(sentence)
        for sentence in re.split(r"[.;]", text)
    )


async def run(agent: Agent, scenario: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": scenario["id"],
        "set": scenario["set"],
        "checks": [],
        "snapshots": [],
    }
    ok, started = await agent.call("start_exploration", scenario["start"])
    if not ok:
        out["start_error"] = started.get("error")
        return out
    sid = started["session_id"]
    labels = {v: k for k, v in started["targets"].items()}
    default_target = scenario["start"]["plan"][0]["target"]
    snap: list[dict[str, Any]] = []
    contexts: list[dict[str, Any]] = []
    first_outcome_call = None
    for index, step in enumerate(scenario["steps"]):
        args: dict[str, Any] = {"session_id": sid, "limit": 5}
        if step["op"] == "observe":
            args["observations"] = [
                obs_row(o, o.get("target") or default_target)
                for o in step["observations"]
            ]
            if step.get("relations"):
                args["relations"] = step["relations"]
        if step["op"] == "outcome":
            pick = re.compile(step["pick"], re.IGNORECASE)
            chosen = next((c for c in snap if pick.search(c["text"])), None)
            if chosen is None:
                out["checks"].append(
                    {
                        "step": index,
                        "metric": "outcome_target_missing",
                        "ok": False,
                        "detail": step["pick"],
                    }
                )
                continue
            body = {
                "candidate": chosen["id"],
                "outcome": step["outcome"],
                "summary": step["summary"],
                "evidence": [
                    {"ref": e, "shows": s} for e, s in step.get("evidence", [])
                ],
            }
            if step["outcome"] == "suspected_defect":
                body.update(
                    confidence="low",
                    finding={
                        "title": step["summary"][:90],
                        "steps": ["Repeat the read"],
                        "confidence_rationale": "single read",
                    },
                )
            if step["outcome"] == "blocked":
                body["blocked_reason"] = step.get("reason", "Condition missing")
            ok, _ = await agent.call(
                "record_outcomes", {"session_id": sid, "outcomes": [body]}
            )
            if first_outcome_call is None:
                first_outcome_call = agent.calls
            args = {"session_id": sid, "limit": 5}
        ok, response = await agent.call("explore_next", args)
        if not ok:
            out["checks"].append(
                {
                    "step": index,
                    "metric": "mechanical_rejection",
                    "ok": False,
                    "detail": response.get("error"),
                }
            )
            continue
        if response.get("context"):
            contexts.append(response["context"])
        snap = await read(agent, sid, labels, response.get("candidates", []))
        out["snapshots"].append(
            {
                "step": index,
                "op": step["op"],
                "titles": [c["title"] for c in snap],
                "ready": sum(c["ready"] for c in snap),
            }
        )
        for expect in step.get("expect", []):
            pattern = re.compile(
                expect.get("present") or expect["absent"], re.IGNORECASE
            )
            hit = [
                c
                for c in snap
                if pattern.search(
                    c["title"] if expect.get("in") == "title" else c["text"]
                )
            ]
            if "ready" in expect:
                hit = [c for c in hit if c["ready"] == expect["ready"]]
            out["checks"].append(
                {
                    "step": index,
                    "metric": expect["metric"],
                    "ok": bool(hit) == ("present" in expect),
                    "detail": (expect.get("present") or expect["absent"])[:60],
                }
            )
        titles = [re.sub(r"\W+", " ", c["title"]).strip().lower() for c in snap]
        out["checks"].append(
            {
                "step": index,
                "metric": "no_duplicate_titles",
                "ok": len(titles) == len(set(titles)),
                "detail": "",
            }
        )
        if scenario.get("read_only"):
            bad = [
                c["title"][:50]
                for c in snap
                if c["ready"] and is_changing(c["instructions"])
            ]
            out["checks"].append(
                {
                    "step": index,
                    "metric": "read_only_instructions",
                    "ok": not bad,
                    "detail": "; ".join(bad)[:120],
                }
            )
        if scenario.get("benign_pairs"):
            asserted = [
                c["title"][:60]
                for c in snap
                if c["ready"]
                and ASSERTIVE.search(c["title"])
                and re.search(scenario["benign_pairs"], c["text"], re.IGNORECASE)
            ]
            out["checks"].append(
                {
                    "step": index,
                    "metric": "benign_difference_asserted",
                    "ok": not asserted,
                    "detail": "; ".join(asserted)[:120],
                }
            )
    out["agent"] = {
        "calls": agent.calls,
        "rejected": agent.rejected,
        "response_bytes": agent.bytes,
        "calls_to_first_outcome": first_outcome_call,
        "keys_dropped": sorted(agent.dropped),
    }
    out["contexts"] = len(contexts)
    out["provenance"] = {
        "observed_results": 0,
        "simulated_results": sum(1 for s in scenario["steps"] if s["op"] == "outcome"),
        "inferred_candidates": sum(1 for s in out["snapshots"] for _ in ()),
    }
    return out


async def main_async(args: argparse.Namespace) -> dict[str, Any]:
    scenarios: list[dict[str, Any]] = []
    for name in args.set:
        data = json.loads((HERE / f"scenarios-{name}.json").read_text())
        scenarios += [{**s, "set": name} for s in data["scenarios"]]
    results = []
    for scenario in scenarios:
        with tempfile.TemporaryDirectory() as tmp:
            params = server(Path(args.checkout).resolve(), Path(tmp))
            async with (
                stdio_client(params) as (r, w),
                ClientSession(
                    r, w, read_timeout_seconds=timedelta(seconds=120)
                ) as session,
            ):
                await session.initialize()
                tools = {t.name: t for t in (await session.list_tools()).tools}
                results.append(await run(Agent(session, tools), scenario))
    schema_bytes = size([t.inputSchema for t in tools.values()])
    summary: dict[str, dict[str, int]] = {}
    for result in results:
        for check in result["checks"]:
            row = summary.setdefault(check["metric"], {"ok": 0, "total": 0})
            row["total"] += 1
            row["ok"] += int(check["ok"])
    return {
        "checkout": str(args.checkout),
        "sets": args.set,
        "tool_schema_bytes": schema_bytes,
        "summary": summary,
        "totals": {
            k: sum(r.get("agent", {}).get(k, 0) or 0 for r in results)
            for k in ("calls", "rejected", "response_bytes")
        },
        "scenarios": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", default=".")
    parser.add_argument("--set", action="append", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    args.set = args.set or ["dev"]
    report = asyncio.run(main_async(args))
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(
        json.dumps(
            {
                "summary": report["summary"],
                "totals": report["totals"],
                "tool_schema_bytes": report["tool_schema_bytes"],
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
