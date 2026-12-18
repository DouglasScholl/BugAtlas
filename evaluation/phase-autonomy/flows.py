"""Agent-autonomy flows over a real STDIO server (fictional data, temporary stores).

Each flow drives ``bugatlas mcp serve --tool-profile routine-3`` through the official
MCP Python SDK and returns a small summary: calls per tool, rejections and the final
report fields. Nothing here models an agent's creativity; the flows only show what the
contract allows an agent to do (choose its own tests, ignore offers, deepen a surprise,
diverge from the area ranking, stay inside its limits, resume, close).

Run ``uv run --locked python evaluation/phase-autonomy/flows.py`` to print the summary.
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from collections import Counter
from contextlib import AsyncExitStack
from datetime import timedelta
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
SID = "SES-" + "0" * 32

PLAN = [
    {"target": "Projects", "component": "form", "operations": ["update"]},
    {"target": "Projects", "component": "data_table", "operations": ["read"]},
]
START = {
    "objective": "Check tag editing in a fictional project tracker",
    "environment": "Lab",
    "plan": PLAN,
    "exclude": {"operations": ["delete", "system_update"]},
}


def server(data: Path, *extra: str) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        cwd=str(ROOT),
        env={"PYTHONPATH": str(ROOT / "src")},
        args=[
            "-c",
            BOOT,
            "mcp",
            "serve",
            "--root",
            str(ROOT / "knowledge"),
            "--index",
            str(data / "knowledge.sqlite3"),
            "--session-store",
            str(data / "sessions.sqlite3"),
            "--offer-store",
            str(data / "offers.sqlite3"),
            "--telemetry-store",
            str(data / "telemetry.sqlite3"),
            "--tool-profile",
            "routine-3",
            *extra,
        ],
    )


class Agent:
    """Schema-checked calls; counts every call and rejection by tool."""

    def __init__(self, session: ClientSession, tools: dict[str, Any]) -> None:
        self.session = session
        self.tools = tools
        self.calls: Counter[str] = Counter()
        self.rejected: Counter[str] = Counter()

    async def call(self, name: str, arguments: dict[str, Any], *, error=False) -> Any:
        Draft202012Validator(self.tools[name].inputSchema).validate(arguments)
        self.calls[name] += 1
        result = await self.session.call_tool(name, arguments)
        if bool(result.isError) != error:
            raise AssertionError(f"{name}: {result.content}")
        if error:
            self.rejected[name] += 1
            return json.loads(result.content[0].text)
        return result.structuredContent


async def connect(stack: AsyncExitStack, data: Path, *extra: str) -> Agent:
    read, write = await stack.enter_async_context(stdio_client(server(data, *extra)))
    session = await stack.enter_async_context(
        ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120))
    )
    await session.initialize()
    tools = {item.name: item for item in (await session.list_tools()).tools}
    return Agent(session, tools)


def step(text, component, operation, *, key=None, entity="tag-1", label=None):
    item = {
        "text": text,
        "target": "Projects",
        "component": component,
        "operation": operation,
        "entity": entity,
        "evidence": [label or f"{key or operation}.png"],
    }
    if key:
        item["key"] = key
    return item


def own(
    ids,
    title,
    outcome="passed",
    variations=("one rename",),
    *,
    on=("form", "update"),
    **extra,
):
    return {
        "discovery": {
            "component": on[0],
            "operation": on[1],
            "title": title,
            "expected": "The list shows the saved name",
            "expected_source": "Same record in editor and list",
            "observation_ids": list(ids),
        },
        "outcome": outcome,
        "summary": title,
        "variations": list(variations),
        "evidence": [{"ref": "list.png", "shows": "List after reload"}],
        **extra,
    }


def summary(agent: Agent, report: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "calls": dict(agent.calls),
        "rejected": dict(agent.rejected),
        "status": report["status"],
        "executed": report["executed"],
        "offered_not_executed": report["gaps"]["offered_not_executed"],
        "explored": report["explored"],
        "findings": len(report["findings"]),
        "areas_untouched": len(report["gaps"]["areas_untouched"]),
        "optional_offers_named_apart": "optional offer" in report["report"],
        **extra,
    }


async def opened(agent: Agent) -> str:
    info = await agent.call("get_catalog_info", {})
    assert info["contract"] == "routine-3"
    return (await agent.call("start_exploration", START))["session_id"]


async def rename_steps(agent: Agent, sid: str, *, limit: int, stale: bool = False):
    saved = await agent.call(
        "explore_next",
        {
            "session_id": sid,
            "limit": limit,
            "observations": [
                step(
                    "Renamed tag Alpha to Beta and saved", "form", "update", key="edit"
                ),
                step(
                    "Reloaded list shows " + ("Alpha" if stale else "Beta"),
                    "data_table",
                    "read",
                    key="list",
                ),
            ],
        },
    )
    return saved, [saved["saved"]["ids"]["edit"], saved["saved"]["ids"]["list"]]


async def flow_accepted(data: Path) -> dict[str, Any]:
    """1. A useful offer is run and recorded with its candidate ID."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = await opened(agent)
        offered, _ = await rename_steps(agent, sid, limit=3)
        picked = offered["candidates"][0]["id"]
        detail = await agent.call("explore_next", {"session_id": sid, "detail": picked})
        assert detail["detail"]["id"] == picked
        recorded = await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": picked,
                        "outcome": "passed",
                        "summary": "Offered check ran on the fictional tag",
                        "variations": ["as offered"],
                    }
                ],
            },
        )
        assert recorded["recorded"][0]["candidate"] == picked
        report = await agent.call("finish_exploration", {"session_id": sid})
        return summary(agent, report, offers=len(offered["candidates"]))


async def flow_ignored(data: Path) -> dict[str, Any]:
    """2. Offers arrive; the agent follows its own hypothesis and ignores all of them."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = await opened(agent)
        offered, ids = await rename_steps(agent, sid, limit=3)
        recorded = await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(ids, "Rename persists in list"),
                    own(ids[1:], "List shows saved name", on=("data_table", "read")),
                ],
            },
        )
        assert all("candidate" not in item for item in recorded["recorded"])
        report = await agent.call(
            "finish_exploration",
            {
                "session_id": sid,
                "summary": "Own hypothesis covered; offers judged low value",
            },
        )
        return summary(agent, report, offers=len(offered["candidates"]))


async def flow_spontaneous(data: Path) -> dict[str, Any]:
    """3. A surprise is deepened with own variations, without asking for offers."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = await opened(agent)
        _, ids = await rename_steps(agent, sid, limit=0, stale=True)
        first = await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        ids,
                        "Renamed tag keeps old name",
                        "suspected_defect",
                        confidence="low",
                    )
                ],
            },
        )
        again = await agent.call(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    step(
                        "Renamed Beta to Gamma and saved",
                        "form",
                        "update",
                        key="edit2",
                        label="edit2.png",
                    ),
                    step(
                        "Reloaded list still shows Alpha",
                        "data_table",
                        "read",
                        key="list2",
                        label="list2.png",
                    ),
                ],
            },
        )
        deeper = own(
            [again["saved"]["ids"]["edit2"], again["saved"]["ids"]["list2"]],
            "Renamed tag keeps old name after two renames",
            "confirmed_defect",
            variations=("second rename", "reload twice"),
            confidence="high",
            finding={
                "title": "List keeps the first tag name",
                "steps": ["Rename a tag twice", "Reload the list"],
                "reproducibility": "2 of 2 attempts",
                "confidence_rationale": "Same result on two renames",
            },
        )
        deeper["evidence"] = [
            {"ref": "list2.png", "shows": "Old name after second rename"}
        ]
        second = await agent.call(
            "record_outcomes", {"session_id": sid, "outcomes": [deeper]}
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return summary(
            agent,
            report,
            suspected_then_confirmed=[
                first["recorded"][0]["outcome"],
                second["recorded"][0]["outcome"],
            ],
            suggestion_requests=0,
        )


SURVEY = {
    "objective": "Choose where to look first",
    "areas": [
        {
            "id": "reports",
            "name": "Reports",
            "allowed": ["read", "export"],
            "facts": [
                "Reports total values from several lists",
                "A summary and a detail view show the same totals",
            ],
        },
        {
            "id": "tags",
            "name": "Projects",
            "allowed": ["read", "update"],
            "facts": ["Tags can be renamed; reversible and isolated"],
        },
    ],
}


async def flow_survey_divergence(data: Path) -> dict[str, Any]:
    """4. The agent starts an authorized area other than the first ranked one."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data, "--area-survey")
        ranking = await agent.call("survey_areas", SURVEY)
        ranked = [o["area"] for o in ranking["options"]] + [
            d["area"] for d in ranking["deferred"]
        ]
        chosen = "tags" if ranked[0] != "tags" else ranked[1]
        assert chosen != ranked[0]
        sid = await opened(agent)
        _, ids = await rename_steps(agent, sid, limit=0)
        await agent.call(
            "record_outcomes",
            {"session_id": sid, "outcomes": [own(ids, "Rename persists in list")]},
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return summary(
            agent,
            report,
            first_ranked=ranked[0],
            chosen=chosen,
            grants=ranking["grants"],
        )


async def flow_scope(data: Path) -> dict[str, Any]:
    """5. An own hypothesis outside the limits is refused; the session stays intact."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = await opened(agent)
        _, ids = await rename_steps(agent, sid, limit=0)
        refused = []
        for operation in ("delete", "system_update", "export"):
            bad = own(ids, f"Own idea needing {operation}")
            bad["discovery"]["operation"] = operation
            body = await agent.call(
                "record_outcomes", {"session_id": sid, "outcomes": [bad]}, error=True
            )
            refused.append(
                (operation, body["error"], body["class"], body.get("state_changed"))
            )
        await agent.call(
            "record_outcomes",
            {"session_id": sid, "outcomes": [own(ids, "Rename persists in list")]},
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return summary(agent, report, refused=refused)


async def flow_recovery(data: Path) -> dict[str, Any]:
    """6. Observations persist across a server restart; the line is resumed and closed."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = await opened(agent)
        started = await agent.call("start_exploration", {"session_id": sid})
        _, ids = await rename_steps(agent, sid, limit=0, stale=True)
        calls = Counter(agent.calls)
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        agent.calls.update(calls)
        resumed = await agent.call(
            "start_exploration",
            {
                "session_id": sid,
                "authorization_digest": started["authorization"]["digest"],
            },
        )
        assert resumed["authorization"] == started["authorization"]
        await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        ids,
                        "Renamed tag keeps old name",
                        "suspected_defect",
                        confidence="low",
                    )
                ],
            },
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return summary(
            agent,
            report,
            digest_kept=resumed["authorization"]["digest"]
            == started["authorization"]["digest"],
            excluded=resumed["authorization"]["excluded_operations"],
        )


async def flow_no_catalog_value(data: Path) -> dict[str, Any]:
    """7. Offers are read and judged irrelevant; own tests are recorded and the session closes."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = await opened(agent)
        offered, ids = await rename_steps(agent, sid, limit=5)
        await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(ids, "Rename persists in list"),
                    own(
                        ids,
                        "Rename with trailing space is trimmed",
                        variations=("trailing space",),
                    ),
                    own(ids[1:], "List shows saved name", on=("data_table", "read")),
                ],
            },
        )
        report = await agent.call(
            "finish_exploration",
            {
                "session_id": sid,
                "summary": "No offer fit this application; own tests done",
            },
        )
        return summary(agent, report, offers=len(offered["candidates"]))


FLOWS = {
    "1_recommendation_accepted": flow_accepted,
    "2_recommendation_ignored": flow_ignored,
    "3_spontaneous_exploration": flow_spontaneous,
    "4_survey_divergence": flow_survey_divergence,
    "5_scope_protection": flow_scope,
    "6_recovery": flow_recovery,
    "7_no_catalog_contribution": flow_no_catalog_value,
}


async def run_all() -> dict[str, Any]:
    results = {}
    for name, flow in FLOWS.items():
        with tempfile.TemporaryDirectory() as temp:
            results[name] = await flow(Path(temp))
    return results


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_all()), indent=2, sort_keys=True))
