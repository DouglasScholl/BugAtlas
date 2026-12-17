"""Where to investigate, over a real STDIO server with temporary stores (TASK-074).

Fictional data only. Covers the opt-in survey and coverage memory, ``also_targets``
ergonomics, multi-step evidence integrity, read-only details and the difference
between a declined offer, a blocked attempt and an execution.
"""

import asyncio
import json
import sqlite3
import sys
from contextlib import AsyncExitStack
from datetime import timedelta
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bugatlas.domain_intelligence import mutates
from tests.integration.test_routine_stdio import BOOT, ROOT, Client

MEMORY = {
    "project": "Demo",
    "product": "Fictional suite",
    "environment": "Lab",
    "version": "1.0",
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
            "--telemetry-store",
            str(data / "telemetry.sqlite3"),
            "--tool-profile",
            "routine-3",
            *extra,
        ],
    )


async def connect(stack: AsyncExitStack, data: Path, *extra: str) -> Client:
    read, write = await stack.enter_async_context(stdio_client(server(data, *extra)))
    mcp = await stack.enter_async_context(
        ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120))
    )
    await mcp.initialize()
    tools = {item.name: item for item in (await mcp.list_tools()).tools}
    return Client(mcp, tools)


def survey_args(**extra):
    areas = [
        {
            "id": "lists",
            "name": "Lists",
            "allowed": ["read", "create", "delete"],
            "entity": "Fictional list 7",
            "facts": [
                "A list keeps several items",
                "A preview and an independent summary show the items",
            ],
        },
        {
            "id": "tags",
            "name": "Tags",
            "allowed": ["read"],
            "facts": ["The same basic tag form passed before in this version"],
        },
    ]
    return {"objective": "Assess list consistency", "areas": areas, **extra}


def rows(*steps, entity=None):
    found = []
    for key, operation, text in steps:
        item = {
            "key": key,
            "text": text,
            "target": "Lists",
            "component": "form",
            "operation": operation,
            "evidence": [f"{key}.png"],
        }
        if entity:
            item["entity"] = entity
        found.append(item)
    return found


CYCLE = (
    ("c", "create", "Created fictional list with two items"),
    ("v", "create", "Empty name was refused with a message"),
    ("r", "read", "Reopened list shows one item only"),
    ("x", "delete", "Deleted the fictional list"),
)


def discovery(ids, keys=("c", "v", "r", "x")):
    return {
        "discovery": {
            "component": "form",
            "operation": "create",
            "title": "Saved list loses an item",
            "expected": "Reopened list keeps both items",
            "expected_source": "Form shows two items before save",
            "observation_ids": [ids[key] for key in keys],
        },
        "outcome": "suspected_defect",
        "summary": "One of two items missing after reopen",
        "variations": ["two items"],
        "evidence": [{"ref": "r.png", "shows": "one item after reopen"}],
    }


def stored(data: Path) -> tuple[str, ...]:
    path = data / "sessions.sqlite3"
    if not path.exists():
        return ()
    with sqlite3.connect(path) as db:
        return tuple(db.iterdump())


def test_survey_is_opt_in_read_only_and_remembers_only_with_consent(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            plain = await connect(stack, tmp_path / "plain")
            assert "survey_areas" not in plain.tools
            info = await plain.call("get_catalog_info", {})
            assert "area_survey" not in json.dumps(info)
        data = tmp_path / "on"
        flags = ("--area-survey", "--coverage-memory", str(data / "memory.sqlite3"))
        async with AsyncExitStack() as stack:
            client = await connect(stack, data, *flags)
            info = await client.call("get_catalog_info", {})
            assert {"area_survey", "coverage_memory"} <= set(info["capabilities"])
            before = stored(data)
            first = await client.call("survey_areas", survey_args(memory=MEMORY))
            assert stored(data) == before  # no session, no write
            assert first["options"][0]["area"] == "lists"
            assert "no permission was granted" in first["grants"]
            assert any("no earlier coverage" in note for note in first["notes"])
            start = await client.call(
                "start_exploration",
                {
                    "objective": "Assess list consistency",
                    "environment": "Lab",
                    "plan": [
                        {
                            "target": "Lists",
                            "component": "form",
                            "operations": ["create", "read", "delete"],
                        }
                    ],
                },
            )
            sid = start["session_id"]
            explored = await client.call(
                "explore_next",
                {
                    "session_id": sid,
                    "observations": rows(*CYCLE, entity="Fictional list 7"),
                    "limit": 5,
                },
            )
            ids = explored["saved"]["ids"]
            offered = [item["id"] for item in explored["candidates"]]
            recorded = await client.call(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert recorded["recorded"][0]["outcome"] == "suspected_defect"
            if offered:
                await client.call(
                    "record_outcomes",
                    {
                        "session_id": sid,
                        "outcomes": [
                            {
                                "candidate": offered[0],
                                "outcome": "blocked",
                                "summary": "No second fictional list was available",
                                "blocked_reason": "Missing precondition",
                            }
                        ],
                    },
                )
            if len(offered) > 1:
                # Declining is a per-call exclusion, not a recorded result.
                declined = await client.call(
                    "explore_next",
                    {"session_id": sid, "exclude": offered[1:], "limit": 5},
                )
                assert not set(offered[1:]) & {c["id"] for c in declined["candidates"]}
            finished = await client.call(
                "finish_exploration",
                {"session_id": sid, "acknowledge_active": True, "memory": MEMORY},
            )
            explored_counts = finished["explored"]
            # Declined offers stay offered; blocked is investigated but not executed.
            assert explored_counts["offered"] == len(offered)
            assert explored_counts["offers_investigated"] == (1 if offered else 0)
            assert explored_counts["independent_discoveries"] == 1
            assert finished["executed"] == 1 and finished["blocked"] == (
                1 if offered else 0
            )
            assert finished["gaps"]["offered_not_executed"] == max(0, len(offered) - 1)
            assert finished["memory"].startswith("Remembered")
            again = await client.call(
                "finish_exploration",
                {"session_id": sid, "acknowledge_active": True, "memory": MEMORY},
            )
            assert again["memory"] == "Already remembered; nothing added."
            synthetic = await client.call(
                "start_exploration",
                {
                    "objective": "Preflight check of the tools",
                    "environment": "Lab",
                    "plan": [
                        {"target": "Lists", "component": "form", "operations": ["read"]}
                    ],
                },
            )
            closed = await client.call(
                "finish_exploration",
                {"session_id": synthetic["session_id"], "memory": MEMORY},
            )
            assert closed["memory"].startswith("Not remembered")
        # A new server process recalls the same identity, and only it.
        async with AsyncExitStack() as stack:
            client = await connect(stack, data, *flags)
            later = await client.call("survey_areas", survey_args(memory=MEMORY))
            assert any("from 1 earlier session" in note for note in later["notes"])
            other = await client.call(
                "survey_areas", survey_args(memory=MEMORY | {"environment": "Staging"})
            )
            assert any("no earlier coverage" in note for note in other["notes"])
            version = await client.call(
                "survey_areas", survey_args(memory=MEMORY | {"version": "2.0"})
            )
            assert any("from another version" in note for note in version["notes"])
            focus = await client.call("survey_areas", survey_args(focus="tags"))
            # Focus is respected: nothing outside it, and a covered focus is not padded.
            assert {option["area"] for option in focus["options"]} <= {"tags"}
            assert "lists" in {item["area"] for item in focus["deferred"]}
            bad = await client.call(
                "survey_areas", survey_args(focus="nope"), error=True
            )
            assert bad["error"] == "invalid_survey" and bad["state_changed"] is False

    asyncio.run(run())


def test_also_targets_variants(tmp_path):
    def start(plan, **extra):
        return {"objective": "Check lists", "environment": "Lab", "plan": plan, **extra}

    one = [{"target": "Lists", "component": "form", "operations": ["create", "read"]}]
    two = [
        {"target": "Lists", "component": "form", "operations": ["create", "read"]},
        {"target": "Tags", "component": "form", "operations": ["read"]},
    ]

    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path)
            assert (await client.call("start_exploration", start(one)))["session_id"]
            copied = await client.call(
                "start_exploration", start(one, also_targets=["Labels", "Folders"])
            )
            assert len(copied["targets"]) == 3
            distinct = await client.call("start_exploration", start(two))
            assert len(distinct["targets"]) == 2
            empty = await client.session.call_tool(
                "start_exploration", start(one, also_targets=[])
            )
            assert (
                empty.isError and "omit it for a normal start" in empty.content[0].text
            )
            mixed = await client.session.call_tool(
                "start_exploration", start(two, also_targets=["Labels"])
            )
            assert (
                mixed.isError
                and "give each target its own rows" in mixed.content[0].text
            )

    asyncio.run(run())


def test_multi_step_evidence_is_kept_or_rejected_with_a_specific_reason(tmp_path):
    plan = [
        {
            "target": "Lists",
            "component": "form",
            "operations": ["create", "read", "delete"],
        }
    ]

    async def session(client, name):
        started = await client.call(
            "start_exploration",
            {
                "request_id": f"p0-{name}",
                "objective": "List lifecycle",
                "environment": "Lab",
                "plan": plan,
            },
        )
        return started["session_id"]

    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path)
            # No entity and no relation: rejected, nothing saved, reason names the gap.
            sid = await session(client, "bare")
            ids = (
                await client.call(
                    "explore_next", {"session_id": sid, "observations": rows(*CYCLE)}
                )
            )["saved"]["ids"]
            before = stored(tmp_path)
            refused = await client.session.call_tool(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert refused.isError
            body = json.loads(refused.content[0].text)
            assert "do not both name an entity" in body["detail"]
            assert "Drop only a citation that is not part of this result" in body["fix"]
            assert stored(tmp_path) == before
            # Correction: link the steps with observed relations, then resend.
            relations = [
                {
                    "kind": "same_record",
                    "between": [ids["c"], ids[key]],
                    "source": "observed",
                }
                for key in ("v", "r", "x")
            ]
            linked = await client.call(
                "explore_next", {"session_id": sid, "relations": relations}
            )
            assert linked
            fixed = await client.call(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert fixed["recorded"][0]["outcome"] == "suspected_defect"
            replay = await client.call(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert (
                replay["recorded"][0]["investigation"]
                == fixed["recorded"][0]["investigation"]
            )
            done = await client.call("finish_exploration", {"session_id": sid})
            assert "unresolved_results" not in done["explored"]
            assert done["explored"]["independent_discoveries"] == 1
            # Inferred links do not support a discovery citation.
            sid = await session(client, "inferred")
            ids = (
                await client.call(
                    "explore_next", {"session_id": sid, "observations": rows(*CYCLE)}
                )
            )["saved"]["ids"]
            inferred = [
                {
                    "kind": "same_record",
                    "between": [ids["c"], ids[k]],
                    "confidence": "medium",
                }
                for k in ("v", "r", "x")
            ]
            await client.call(
                "explore_next", {"session_id": sid, "relations": inferred}
            )
            refused = await client.session.call_tool(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert refused.isError and "inferred relation" in refused.content[0].text
            # Another entity's step cannot be cited.
            sid = await session(client, "other")
            mixed = rows(*CYCLE[:3], entity="Fictional list 7") + rows(
                CYCLE[3], entity="Fictional list 8"
            )
            ids = (
                await client.call(
                    "explore_next", {"session_id": sid, "observations": mixed}
                )
            )["saved"]["ids"]
            refused = await client.session.call_tool(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert refused.isError and "another entity" in refused.content[0].text
            # A stated requirement is not an executed step.
            sid = await session(client, "requirement")
            requirement = rows(*CYCLE[:3], entity="Fictional list 7") + [
                {
                    "key": "x",
                    "text": "Help says deleted lists are kept for a day",
                    "target": "Lists",
                    "component": "form",
                    "operation": "delete",
                    "source": "requirement",
                    "entity": "Fictional list 7",
                }
            ]
            ids = (
                await client.call(
                    "explore_next", {"session_id": sid, "observations": requirement}
                )
            )["saved"]["ids"]
            refused = await client.session.call_tool(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert refused.isError and "requirement" in refused.content[0].text
            # Same entity on every step: accepted as one composite result.
            sid = await session(client, "entity")
            ids = (
                await client.call(
                    "explore_next",
                    {
                        "session_id": sid,
                        "observations": rows(*CYCLE, entity="Fictional list 7"),
                    },
                )
            )["saved"]["ids"]
            kept = await client.call(
                "record_outcomes", {"session_id": sid, "outcomes": [discovery(ids)]}
            )
            assert kept["recorded"][0]["evidence"] == "associated"

    asyncio.run(run())


def test_read_only_details_never_ask_for_a_change(tmp_path):
    observations = [
        {
            "key": "n",
            "text": "Counter shows 3 rules",
            "target": "Rules",
            "component": "data_table",
            "operation": "read",
            "entity": "Rule set A",
            "attribute": "count",
            "value": 3,
            "evidence": ["n.png"],
        },
        {
            "key": "g",
            "text": "Grid lists 2 rules",
            "target": "Rules",
            "component": "data_table",
            "operation": "read",
            "entity": "Rule set A",
            "attribute": "count",
            "value": 2,
            "evidence": ["g.png"],
        },
    ]

    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path)
            start = await client.call(
                "start_exploration",
                {
                    "objective": "Read-only rule review",
                    "environment": "Lab",
                    "plan": [
                        {
                            "target": "Rules",
                            "component": "data_table",
                            "operations": ["read"],
                        }
                    ],
                },
            )
            sid = start["session_id"]
            found = await client.call(
                "explore_next",
                {"session_id": sid, "observations": observations, "limit": 5},
            )
            assert found["candidates"]
            for candidate in found["candidates"]:
                detail = (
                    await client.call(
                        "explore_next", {"session_id": sid, "detail": candidate["id"]}
                    )
                )["detail"]
                steps = [*detail["procedure"], *detail["variations"]]
                assert steps
                assert not [
                    step
                    for step in steps
                    if mutates(step) and not step.startswith("Open question")
                ]

    asyncio.run(run())


def test_survey_schema_fits_the_opt_in_budget(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "--area-survey")
            schema = client.tools["survey_areas"].inputSchema
            Draft202012Validator.check_schema(schema)
            assert len(json.dumps(schema, separators=(",", ":"))) <= 2900
            assert client.tools["survey_areas"].annotations.readOnlyHint is True
            # Without a named memory file there is no memory, and nothing is kept.
            info = await client.call("get_catalog_info", {})
            assert "coverage_memory" not in info["capabilities"]
            start = await client.call(
                "start_exploration",
                {
                    "objective": "Lists",
                    "environment": "Lab",
                    "plan": [
                        {"target": "Lists", "component": "form", "operations": ["read"]}
                    ],
                },
            )
            closed = await client.call(
                "finish_exploration",
                {"session_id": start["session_id"], "memory": MEMORY},
            )
            assert closed["memory"] == "Not remembered: coverage memory is not enabled."
            assert not list(tmp_path.glob("*memory*"))

    asyncio.run(run())
