"""Phase 09.7.7 contract usability and target resolution over an MCP SDK STDIO client.

The fixture is fictional: a shipment ledger with three separately authorized
targets, custom component labels, explicit exclusions and conditions.
"""

import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"

STATEMENT = (
    "Functional exploration of the fictional shipment ledger fixture. "
    "Do not delete or export records and do not open billing settings."
)
SCOPE = {
    "environment": "Fictional shipment fixture",
    "statement": STATEMENT,
    "targets": [
        {
            "label": "Shipment ledger",
            "components": ["table", "Ledger toolbar"],
            "operations": ["search", "filter", "sort", "pagination"],
            "conditions": ["empty_data"],
        },
        {
            "label": "Shipment detail",
            "components": ["detail_view"],
            "operations": ["read"],
        },
        {
            "label": "Column help dialog",
            "components": ["dialog"],
            "operations": ["edit_draft", "discard_draft"],
            "discover_conditions": True,
        },
    ],
    "excluded_targets": ["Billing settings"],
    "excluded_operations": ["delete", "export"],
    "excluded_conditions": ["connection_interruption"],
    "restriction_resolution": "represented_by_structured_scope",
}


def server(data):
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


class Client:
    def __init__(self, session, tools):
        self.session = session
        self.tools = tools
        self.rejected = 0
        self.calls = 0

    async def call(self, name, args, *, error=False, envelope=True):
        arguments = {"request": args} if envelope else args
        if not error:
            Draft202012Validator(self.tools[name].inputSchema).validate(arguments)
        self.calls += 1
        result = await self.session.call_tool(name, arguments)
        assert result.isError == error, result.content
        if error:
            self.rejected += 1
            return json.loads(result.content[0].text)
        Draft202012Validator(self.tools[name].outputSchema).validate(
            result.structuredContent
        )
        return result.structuredContent


def feature(target, component, operation, subject, **extra):
    return {
        "kind": "feature",
        "capability_status": "observed",
        "subject": subject,
        "target": target,
        "component": component,
        "operation": operation,
        "evidence": ["ledger-shot-1"],
        **extra,
    }


async def exercise(data):
    async with (
        stdio_client(server(data)) as (read, write),
        ClientSession(read, write, read_timeout_seconds=timedelta(seconds=60)) as mcp,
    ):
        await mcp.initialize()
        tools = {item.name: item for item in (await mcp.list_tools()).tools}
        client = Client(mcp, tools)

        info = await client.call("get_catalog_info", {}, envelope=False)
        assert isinstance(info["source_revision"], str) and info["source_revision"]

        # Schemas advertise the shorthand and the target references directly.
        explore_schema = json.dumps(tools["explore_next"].inputSchema)
        assert '"type": "array"' in explore_schema
        assert "start_exploration.targets" in explore_schema

        # Colliding labels are rejected before any session exists.
        collision = await client.call(
            "start_exploration",
            {
                "objective": "Explore the fictional ledger",
                "request_id": "collision-start",
                "scope": {
                    **SCOPE,
                    "targets": [
                        *SCOPE["targets"],
                        {**SCOPE["targets"][0], "label": "shipment-ledger"},
                    ],
                },
            },
            error=True,
        )
        assert collision["code"] == "invalid_scope"

        # First valid attempt: labels, custom component and array shorthand.
        start = await client.call(
            "start_exploration",
            {
                "objective": "Explore the fictional shipment ledger",
                "request_id": "ledger-start",
                "scope": SCOPE,
                "initial_observations": [
                    feature(
                        "Shipment ledger",
                        "table",
                        "search",
                        "Search narrows shipments by reference",
                    )
                ],
            },
        )
        session_id = start["session_id"]
        targets = {item["label"]: item for item in start["targets"]}
        ledger = targets["Shipment ledger"]
        assert ledger["id"].startswith("target_")
        assert ledger["components"] == ["data_table", "ledger_toolbar"]
        assert ledger["operations"] == ["search", "filter", "sort", "navigate"]
        assert start["excluded_operations"] == ["delete", "export"]
        digest = start["authorization_digest"]
        revision = start["revision"]

        async def assert_unchanged():
            state = await client.call(
                "get_test_session", {"session_id": session_id}, envelope=False
            )
            assert state["revision"] == revision

        async def rejected(observations, request_id):
            result = await client.call(
                "explore_next",
                {
                    "session_id": session_id,
                    "expected_revision": revision,
                    "request_id": request_id,
                    "observations": observations,
                },
                error=True,
            )
            await assert_unchanged()
            return result

        # Negative cases: none of them may change session state.
        unknown = await rejected(
            [feature("Billing settings", "form", "update", "Settings form")],
            "neg-unknown",
        )
        assert unknown["code"] == "authorization_unknown_target"
        assert unknown["requires_operator"] is True
        assert f"{ledger['id']} (Shipment ledger)" in unknown["valid_references"]
        component_as_target = await rejected(
            [feature("data_table", "data_table", "sort", "Sorted rows")],
            "neg-component",
        )
        assert component_as_target["code"] == "authorization_unknown_target"
        prohibited = await rejected(
            [feature(ledger["id"], "data_table", "export", "Export button")],
            "neg-export",
        )
        assert prohibited["code"] == "authorization_prohibited"
        unauthorized = await rejected(
            [feature(ledger["id"], "data_table", "update", "Inline edit")],
            "neg-update",
        )
        assert unauthorized["code"] == "authorization_operation"
        # An atomic batch with one invalid item persists nothing.
        partial = await rejected(
            [
                feature(ledger["id"], "data_table", "filter", "Status filter"),
                feature("Unknown panel", "data_table", "filter", "Other filter"),
            ],
            "neg-batch",
        )
        assert partial["details"][0]["field"].endswith("observations.1.target")
        malformed = await client.call(
            "explore_next",
            {
                "session_id": session_id,
                "expected_revision": revision,
                "request_id": "neg-shape",
                "observations": "filter works",
            },
            error=True,
        )
        assert malformed["details"][0]["expected"] != "null"
        assert "object" in malformed["details"][0]["expected"]
        await assert_unchanged()

        # The same authorized target by returned ID, exact label and normalized label.
        written = await client.call(
            "explore_next",
            {
                "session_id": session_id,
                "expected_revision": revision,
                "request_id": "ledger-observations",
                "response_profile": "compact",
                "observations": [
                    feature(
                        ledger["id"],
                        "data_table",
                        "filter",
                        "Status filter narrows the visible shipments",
                    ),
                    feature(
                        "Shipment ledger",
                        "data_table",
                        "sort",
                        "Shipments sort by dispatch date",
                    ),
                    feature(
                        "shipment detail",
                        "detail_view",
                        "read",
                        "Detail view shows the selected shipment",
                    ),
                    feature(
                        "Shipment ledger",
                        "data_table",
                        "clear filters",
                        "Clearing filters restores the full list",
                    ),
                ],
            },
        )
        assert written["observation_count"] == 5
        assert written["authorization_digest"] == digest
        saved_targets = {item["target"] for item in written["observation_references"]}
        assert saved_targets == {ledger["id"], targets["Shipment detail"]["id"]}
        revision = written["revision"]

        # The observations reach catalog retrieval and produce grounded guidance.
        assert written["candidates"], written
        assert any(item["pattern_ids"] for item in written["candidates"])
        registered = [
            item for item in written["candidates"] if item["outcome_eligible"]
        ]
        assert registered, written["candidates"]

        # A planning-only call may carry a request_id; it is ignored safely.
        planning = await client.call(
            "explore_next",
            {
                "session_id": session_id,
                "request_id": "planning-only",
                "register_candidates": False,
                "response_profile": "compact",
            },
        )
        assert planning["revision"] == revision

        # Low-level context: label-derived key and aliases resolve; out-of-scope is visible.
        context = await client.call(
            "update_session_context",
            {
                "session_id": session_id,
                "change": {
                    "expected_revision": revision,
                    "request_id": "context-1",
                    "context": {
                        "surfaces": [
                            {
                                "target": "shipment_ledger",
                                "component": "table",
                                "operation": "paginate",
                            },
                            {
                                # Permitted by condition discovery: no diagnostic.
                                "target": "column_help_dialog",
                                "component": "dialog",
                                "operation": "edit_draft",
                                "condition": "repeated_interaction",
                            },
                            {
                                "target": "billing_settings",
                                "component": "form",
                                "operation": "update",
                            },
                        ]
                    },
                },
            },
            envelope=False,
        )
        assert context["scope_diagnostics"] == [
            {
                "target": "billing_settings",
                "component": "form",
                "operation": "update",
                "condition": None,
                "status": "out_of_scope",
                "reason": "target_not_authorized",
            }
        ]
        revision = context["revision"]
        coverage = await client.call(
            "get_exploration_coverage", {"session_id": session_id}, envelope=False
        )
        statuses = {
            (item["surface"]["target"], item["surface"]["operation"]): item["status"]
            for item in coverage["opportunities"]
        }
        assert statuses[(ledger["id"], "navigate")] != "out_of_scope"

        # Record an executed synthetic outcome and finish the session.
        outcome = await client.call(
            "record_outcomes",
            {
                "session_id": session_id,
                "expected_revision": revision,
                "request_id": "ledger-outcomes",
                "outcomes": [
                    {
                        "investigation_id": registered[0]["investigation_id"],
                        "outcome": "passed",
                        "observations": [
                            "Filter, sort and clearing preserved the expected rows."
                        ],
                        "interactions": 3,
                    }
                ],
            },
        )
        finish = await client.call(
            "finish_exploration",
            {
                "session_id": session_id,
                "expected_revision": outcome["revision"],
                "request_id": "ledger-finish",
                "acknowledge_unresolved": True,
            },
        )
        assert finish["status"] == "completed"

        resumed = await client.call(
            "start_exploration",
            {"mode": "resume", "resume_session_id": session_id},
        )
        assert resumed["authorization_digest"] == digest
        assert resumed["targets"] == start["targets"]
        return {
            "calls": client.calls,
            "rejected": client.rejected,
            "observations_persisted": written["observation_count"],
            "candidates": [
                {
                    "id": item["id"],
                    "pattern_ids": item["pattern_ids"],
                    "rule_id": item["rule_id"],
                    "lifecycle": item["lifecycle"],
                }
                for item in written["candidates"]
            ],
            "scope_diagnostics": context["scope_diagnostics"],
            "finish_status": finish["status"],
        }


def test_contract_usability_and_target_resolution(tmp_path):
    counts = asyncio.run(exercise(tmp_path))
    # Seven deliberate negative cases; no unintended rejection occurred.
    assert counts["rejected"] == 7


if __name__ == "__main__":
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="bugatlas-0977-") as directory:
        print(json.dumps(asyncio.run(exercise(Path(directory))), indent=2))
