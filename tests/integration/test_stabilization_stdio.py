"""Phase 09.7.8 stabilization regressions over an MCP SDK STDIO client.

Fictional parcel fixture. Covers the historical rejection classes R01-R10,
observation enrichment without duplicates, outcome evidence association,
schema presentation and telemetry reconciliation.
"""

import asyncio
import json
import sqlite3
import sys
from datetime import timedelta
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bugatlas.telemetry import TelemetryStore

ROOT = Path(__file__).resolve().parents[2]
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
SCOPE = {
    "environment": "Fictional parcel fixture",
    "statement": "Functional exploration of the fictional parcel console. Do not delete records.",
    "restriction_resolution": "represented_by_structured_scope",
    "excluded_operations": ["delete"],
    "targets": [
        {
            "label": "Parcel list",
            "components": ["data_table"],
            "operations": ["search", "filter", "sort"],
        },
        {
            "label": "Parcel detail",
            "components": ["detail_view"],
            "operations": ["read"],
        },
    ],
}
DISCOVERY = {
    "observed_inconsistency": "Filter keeps a parcel whose status differs",
    "expected_behavior": "Only parcels with the selected status remain",
    "expected_source": "Visible filter label",
    "actual_behavior": "One parcel with another status remains",
    "confidence": "medium",
    "uncertainty": "Single fictional run",
    "reproduction": "Apply the status filter and read the rows",
}


def server(data: Path) -> StdioServerParameters:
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
        ],
    )


def feature(subject, **extra):
    return {
        "kind": "feature",
        "capability_status": "observed",
        "subject": subject,
        **extra,
    }


class Client:
    def __init__(self, session, tools):
        self.session = session
        self.tools = tools
        self.calls = 0
        self.session_calls = 0
        self.rejected = 0

    async def call(self, name, arguments, *, error=False, session=True):
        if not error:
            Draft202012Validator(self.tools[name].inputSchema).validate(arguments)
        self.calls += 1
        self.session_calls += session
        result = await self.session.call_tool(name, arguments)
        assert result.isError == error, result.content
        if error:
            self.rejected += 1
            return json.loads(result.content[0].text)
        return result.structuredContent


async def exercise(data: Path) -> dict[str, object]:
    async with (
        stdio_client(server(data)) as (read, write),
        ClientSession(read, write, read_timeout_seconds=timedelta(seconds=90)) as mcp,
    ):
        await mcp.initialize()
        tools = {item.name: item for item in (await mcp.list_tools()).tools}
        client = Client(mcp, tools)

        # Every advertised input property states its own type; nothing is a bare $ref.
        for tool in tools.values():
            text = json.dumps(tool.inputSchema)
            assert "$ref" not in text and "$defs" not in text, tool.name
        request = tools["explore_next"].inputSchema["properties"]["request"]
        assert request["type"] == "object"
        observations = request["properties"]["observations"]["anyOf"]
        item = observations[1]["items"]
        assert item["properties"]["subject"]["type"] == "string"
        assert item["properties"]["evidence"]["items"]["type"] == "string"
        # The Skill's single routine observation shape matches the published schema.
        reference = (
            ROOT / "skills/exploratory-testing/references/session-mcp.md"
        ).read_text(encoding="utf-8")
        example = json.loads(
            reference.split("## Routine observation", 1)[1]
            .split("```json\n", 1)[1]
            .split("\n```", 1)[0]
        )
        Draft202012Validator(item).validate(example)

        # A rejected start before any session exists is not session-associated.
        await client.call(
            "start_exploration",
            {"request": {"objective": "x", "request_id": "bad-start"}},
            error=True,
            session=False,
        )
        start = await client.call(
            "start_exploration",
            {
                "request": {
                    "objective": "Explore the fictional parcel console",
                    "request_id": "parcel-start",
                    "scope": SCOPE,
                }
            },
        )
        sid = start["session_id"]
        revision = start["revision"]
        targets = {item["label"]: item["id"] for item in start["targets"]}
        list_id, detail_id = targets["Parcel list"], targets["Parcel detail"]
        on_list = {"target": list_id, "component": "data_table", "operation": "filter"}

        async def explore(observations, request_id, *, error=False):
            nonlocal revision
            body = await client.call(
                "explore_next",
                {
                    "request": {
                        "session_id": sid,
                        "expected_revision": revision,
                        "request_id": request_id,
                        "response_profile": "compact",
                        "observations": observations,
                    }
                },
                error=error,
            )
            if not error:
                revision = body["revision"]
            return body

        async def unchanged():
            state = await client.call("get_test_session", {"session_id": sid})
            assert state["revision"] == revision

        # R02-R05: a misnamed or missing subject names the accepted fields.
        for name in ("summary", "text", "observation", "probe"):
            body = await explore(
                [{"kind": "feature", name: "Filter narrows rows", **on_list}],
                f"r-{name}",
                error=True,
            )
            details = {item["code"]: item for item in body["details"]}
            assert set(details) == {"missing_field", "unknown_field"}, body
            assert "subject" in details["unknown_field"]["expected"]
            assert "rename it to `subject`" in details["unknown_field"]["suggestion"]
            await unchanged()
        # R06: a long subject points to detail.
        body = await explore(
            [feature("Filter " + "narrows the visible parcels " * 5, **on_list)],
            "r06",
            error=True,
        )
        assert body["details"][0]["code"] == "maximum_length_exceeded"
        assert "detail" in body["details"][0]["suggestion"]
        # R07: evidence objects are rejected with the string form named.
        body = await explore(
            [feature("Filter narrows rows", evidence=[{"handle": "a"}], **on_list)],
            "r07",
            error=True,
        )
        assert body["details"][0]["field"].endswith("evidence.0")
        assert "handle strings" in body["details"][0]["suggestion"]
        await unchanged()

        # Enrichment: untargeted, then targeted, then with evidence is one observation.
        subject = "Status filter narrows the visible parcels"
        plain = {"component": "data_table", "operation": "filter"}
        multi = {**plain, "operation": "search"}
        first = await explore([feature(subject, **plain)], "dup-1")
        await explore([feature(subject, target=list_id, **plain)], "dup-2")
        enriched = await explore(
            [feature(subject, target=list_id, evidence=["list-shot-1"], **plain)],
            "dup-3",
        )
        assert first["observation_count"] == enriched["observation_count"] == 1
        reference = enriched["observation_references"][0]
        assert reference["target"] == list_id
        assert reference["id"] == first["observation_references"][0]["id"]
        # An untargeted resubmission after enrichment keeps the assigned target.
        again = await explore(
            [feature(subject, evidence=["list-shot-2"], **plain)], "dup-4"
        )
        assert again["observation_count"] == 1
        assert again["observation_references"][0]["target"] == list_id
        # A different subject stays a distinct observation.
        distinct = await explore(
            [feature("Search narrows the visible parcels", target=list_id, **multi)],
            "distinct-1",
        )
        assert distinct["observation_count"] == 2

        detail = await explore(
            [
                feature(
                    "Detail view shows the selected parcel",
                    target=detail_id,
                    component="detail_view",
                    operation="read",
                    evidence=["detail-shot-1"],
                )
            ],
            "detail-1",
        )
        refs = {
            item["subject"]: item["id"] for item in detail["observation_references"]
        }
        list_obs = refs[subject]
        detail_obs = refs["Detail view shows the selected parcel"]
        eligible = [
            item["investigation_id"]
            for body in (first, enriched, distinct)
            for item in body["candidates"]
            if item["outcome_eligible"]
        ]
        assert eligible
        investigation = eligible[0]

        async def outcomes(items, request_id, *, error=False):
            nonlocal revision
            body = await client.call(
                "record_outcomes",
                {
                    "request": {
                        "session_id": sid,
                        "expected_revision": revision,
                        "request_id": request_id,
                        "outcomes": items,
                    }
                },
                error=error,
            )
            if not error:
                revision = body["revision"]
            else:
                await unchanged()
            return body

        def discovery(observation_ids, evidence=None):
            body = {**DISCOVERY, "observation_ids": observation_ids}
            if evidence is not None:
                body["evidence"] = evidence
            return {
                "completed_discovery": body,
                "outcome": "inconclusive",
                "observations": ["Fictional discovery replay"],
                "executed_variations": ["status filter"],
            }

        # R08: observations on another surface are named precisely.
        body = await outcomes([discovery([list_obs, detail_obs])], "r08", error=True)
        assert body["code"] == "invalid_discovery_evidence"
        assert body["details"][0]["field"].endswith("observation_ids.1")
        assert body["valid_references"] == [list_obs]
        # R09: an unattached handle lists the attached ones.
        body = await outcomes(
            [discovery([list_obs], ["unattached-9"])], "r09", error=True
        )
        assert body["details"][0]["field"].endswith("evidence.0")
        assert body["valid_references"] == ["list-shot-1", "list-shot-2"]
        # Cross-surface outcome evidence is rejected; nothing is written.
        body = await outcomes(
            [
                {
                    "investigation_id": investigation,
                    "outcome": "passed",
                    "observations": ["Filter kept only matching parcels"],
                    "evidence": [
                        {"reference": "detail-shot-1", "observation": "Detail"}
                    ],
                }
            ],
            "cross-surface",
            error=True,
        )
        assert body["code"] == "evidence_surface_mismatch"
        assert "list-shot-1" in body["valid_references"]
        # R10: omitted or empty evidence reuses the attached handles.
        reused = await outcomes(
            [
                discovery([list_obs], []),
                {
                    "investigation_id": investigation,
                    "outcome": "passed",
                    "observations": ["Filter kept only matching parcels"],
                    "evidence": [
                        {"reference": "list-shot-1", "observation": "Filtered list"},
                        {"reference": "new-opaque-2", "observation": "Second view"},
                    ],
                },
            ],
            "outcomes-1",
        )
        assert reused["recorded"] == 2
        report = await client.call(
            "generate_session_report", {"session_id": sid, "detail": "detailed"}
        )
        discovered = [
            item["spec"]["spontaneous_discovery"]
            for item in report["investigations"]
            if item["spec"].get("spontaneous_discovery")
        ]
        assert [item["evidence"] for item in discovered] == [
            ["list-shot-1", "list-shot-2"]
        ]

        # R01: descriptive workflow/state labels normalize; summary length is kept.
        body = await client.call(
            "update_session_context",
            {
                "session_id": sid,
                "change": {
                    "expected_revision": revision,
                    "request_id": "r01-long",
                    "context": {"summary": "Parcel console context. " * 30},
                },
            },
            error=True,
        )
        assert body["details"][0]["code"] == "maximum_length_exceeded"
        context = await client.call(
            "update_session_context",
            {
                "session_id": sid,
                "change": {
                    "expected_revision": revision,
                    "request_id": "r01",
                    "context": {
                        "surfaces": [
                            {
                                **on_list,
                                "workflow": "Search then filter the parcel list",
                                "state": "Filtered list visible",
                            }
                        ]
                    },
                },
            },
        )
        revision = context["revision"]
        finish = await client.call(
            "finish_exploration",
            {
                "request": {
                    "session_id": sid,
                    "expected_revision": revision,
                    "request_id": "finish-1",
                    "acknowledge_unresolved": True,
                }
            },
        )
        assert finish["status"] == "completed"
        checkpoint = await client.call("get_session_checkpoint", {"session_id": sid})
        telemetry = checkpoint["telemetry"]
        # The snapshot excludes the in-flight checkpoint call and unattributed calls.
        assert telemetry["observed_calls"] == client.session_calls - 1
        return {
            "calls": client.calls,
            "session_calls": client.session_calls,
            "rejected": client.rejected,
            "checkpoint_rejected": telemetry["rejected_calls"],
            "session_id": sid,
        }


def test_stabilization_regressions_over_stdio(tmp_path: Path) -> None:
    counts = asyncio.run(exercise(tmp_path))
    store = TelemetryStore(tmp_path / "telemetry.sqlite3")
    events = store.events(limit=500)
    # Per-tool events count every dispatch; the session summary only associated ones.
    assert len(events) == counts["calls"]
    associated = [item for item in events if item["session_id"] == counts["session_id"]]
    assert len(associated) == counts["session_calls"]
    assert sum(item["result"] == "rejected" for item in events) == counts["rejected"]
    # The one rejection outside the session is the failed start.
    assert counts["rejected"] - counts["checkpoint_rejected"] == 1
    with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
        rows = db.execute("SELECT COUNT(*) FROM observations").fetchone()
    assert rows == (3,)
