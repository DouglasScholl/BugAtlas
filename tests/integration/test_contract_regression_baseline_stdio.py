"""Passing characterizations of audited MCP contract behavior.

These tests lock the verified pre-fix baseline. Future acceptance criteria live in
``docs/MCP_CONTRACT_REGRESSION_BASELINE.md`` and are intentionally not asserted here.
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

ROOT = Path(__file__).resolve().parents[2]


async def _connect(directory: Path):
    executable = Path(sys.executable).parent / (
        "bugatlas.exe" if sys.platform == "win32" else "bugatlas"
    )
    transport = stdio_client(
        StdioServerParameters(
            command=str(executable),
            cwd=str(ROOT),
            args=[
                "mcp",
                "serve",
                "--transport",
                "stdio",
                "--root",
                str(ROOT / "knowledge"),
                "--index",
                str(directory / "index.sqlite3"),
                "--session-store",
                str(directory / "sessions.sqlite3"),
            ],
        )
    )
    reader, writer = await transport.__aenter__()
    client = ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=30))
    await client.__aenter__()
    await client.initialize()
    return transport, client


async def _close(transport, client) -> None:
    await client.__aexit__(None, None, None)
    await transport.__aexit__(None, None, None)


async def _tool_map(client: ClientSession):
    return {tool.name: tool for tool in (await client.list_tools()).tools}


async def _call(client: ClientSession, name: str, arguments: dict) -> dict:
    tool = (await _tool_map(client))[name]
    Draft202012Validator(tool.inputSchema).validate(arguments)
    result = await client.call_tool(name, arguments)
    assert not result.isError, result.content
    assert result.structuredContent is not None
    Draft202012Validator(tool.outputSchema).validate(result.structuredContent)
    return result.structuredContent


async def _rejected(client: ClientSession, name: str, arguments: dict) -> dict:
    tool = (await _tool_map(client))[name]
    Draft202012Validator(tool.inputSchema).validate(arguments)
    result = await client.call_tool(name, arguments)
    assert result.isError
    try:
        diagnostic = json.loads(result.content[0].text)
    except json.JSONDecodeError:
        diagnostic = {"message": result.content[0].text}
    if "state_changed" in diagnostic:
        assert diagnostic["state_changed"] is False
    return diagnostic


def test_schema_valid_start_rejection_has_no_persisted_session(tmp_path: Path) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            tools = await _tool_map(client)
            # The advertised schema accepts this shape; the cross-field validator rejects it.
            arguments = {"request": {"mode": "start"}}
            Draft202012Validator(tools["start_exploration"].inputSchema).validate(
                arguments
            )
            diagnostic = await _rejected(client, "start_exploration", arguments)
            assert diagnostic["error"] == "invalid_arguments"
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0

            started = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional greenhouse inventory panel.",
                        "request_id": "greenhouse-start",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Read and update synthetic inventory rows.",
                            "targets": [
                                {
                                    "label": "Inventory panel",
                                    "components": ["quantity editor"],
                                    "operations": ["update"],
                                }
                            ],
                        },
                    }
                },
            )
            assert started["status"] == "active"
            assert started["revision"] == 2
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_low_level_ids_are_canonical_while_workflow_uses_labels(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            setup = json.loads((ROOT / "examples/sessions/helpdesk.json").read_text())
            setup["objective"] = "Explore a fictional municipal timetable editor."
            setup["charter"] = "Use only the synthetic timetable fixture."
            setup["scope"]["environment"] = "fictional timetable fixture"
            setup["scope"]["targets"][0]["id"] = "local-app"
            arguments = {"request_id": "low-level-invalid-id", "session": setup}
            tool = (await _tool_map(client))["create_test_session"]
            assert not Draft202012Validator(tool.inputSchema).is_valid(arguments)
            response = await client.call_tool("create_test_session", arguments)
            assert response.isError
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0

            setup["scope"]["targets"][0]["id"] = "local_app"
            setup["scope"]["seeds"][0]["target"] = "local_app"
            created = await _call(
                client,
                "create_test_session",
                {"request_id": "low-level-valid-id", "session": setup},
            )
            assert created["session_id"].startswith("SES-")
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_explore_next_omitted_and_null_observations_are_accepted(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            started = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional greenhouse inventory panel.",
                        "request_id": "greenhouse-observations",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Read and update synthetic inventory rows.",
                            "targets": [
                                {
                                    "label": "Inventory panel",
                                    "components": ["quantity editor"],
                                    "operations": ["update"],
                                }
                            ],
                        },
                    }
                },
            )
            missing = await _call(
                client,
                "explore_next",
                {"request": {"session_id": started["session_id"]}},
            )
            null = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "observations": None,
                    }
                },
            )
            assert missing["revision"] == started["revision"]
            assert null["revision"] == started["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_url_scope_statement_is_schema_valid_but_rejected_before_write(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            rejected = await _rejected(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional greenhouse inventory panel.",
                        "request_id": "greenhouse-url-reject",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Authorized fixture: https://greenhouse.example.invalid",
                            "targets": [
                                {
                                    "label": "Inventory panel",
                                    "components": ["quantity editor"],
                                    "operations": ["update"],
                                }
                            ],
                        },
                    }
                },
            )
            assert "message" in rejected or rejected["error"] == "invalid_arguments"
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0
            accepted = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional greenhouse inventory panel.",
                        "request_id": "greenhouse-url-corrected",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Authorized read and update checks on synthetic rows.",
                            "targets": [
                                {
                                    "label": "Inventory panel",
                                    "components": ["quantity editor"],
                                    "operations": ["update"],
                                }
                            ],
                        },
                    }
                },
            )
            assert accepted["status"] == "active"
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_structured_scope_and_narrative_exclusion_are_not_equivalent(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            started = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Characterize a synthetic account control panel.",
                        "request_id": "account-panel-auth",
                        "scope": {
                            "environment": "fictional account panel fixture",
                            "statement": "Do not delete synthetic profile records.",
                            "excluded_operations": ["do not delete profile records"],
                            "targets": [
                                {
                                    "label": "Account panel",
                                    "components": ["profile records"],
                                    "operations": ["delete profile"],
                                }
                            ],
                        },
                    }
                },
            )
            in_scope = {
                "key": "synthetic-delete-control",
                "kind": "operation",
                "subject": "A profile deletion control is present in the fixture.",
                "target": "Account panel",
                "component": "profile records",
                "operation": "delete profile",
                "evidence": ["fixture-control-only"],
            }
            accepted = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": started["revision"],
                        "request_id": "record-contradictory-control",
                        "observations": {"observations": [in_scope]},
                    }
                },
            )
            assert accepted["observation_count"] == 1

            # Structured allowlist enforcement still rejects unknown scope and
            # does not implicitly expand authorization during discovery.
            for index, change in enumerate(
                (
                    {"target": "Unknown panel"},
                    {"component": "unknown component"},
                    {"operation": "unknown operation"},
                ),
                start=1,
            ):
                observation = {**in_scope, **change, "key": f"unknown-{index}"}
                await _rejected(
                    client,
                    "explore_next",
                    {
                        "request": {
                            "session_id": started["session_id"],
                            "expected_revision": accepted["revision"],
                            "request_id": f"unknown-scope-{index}",
                            "observations": {"observations": [observation]},
                        }
                    },
                )
            unchanged = await _call(
                client, "get_test_session", {"session_id": started["session_id"]}
            )
            assert unchanged["revision"] == accepted["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_context_facts_reject_free_form_keys_without_revision_change(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            setup = json.loads((ROOT / "examples/sessions/helpdesk.json").read_text())
            created = await _call(
                client,
                "create_test_session",
                {"request_id": "facts-create", "session": setup},
            )
            active = await _call(
                client,
                "manage_session_status",
                {
                    "session_id": created["session_id"],
                    "change": {
                        "expected_revision": created["revision"],
                        "request_id": "facts-activate",
                        "status": "active",
                        "rationale": "Begin the fictional helpdesk fixture.",
                    },
                },
            )
            arguments = {
                "session_id": created["session_id"],
                "change": {
                    "expected_revision": active["revision"],
                    "request_id": "facts-free-form-reject",
                    "context": {
                        "summary": "A fictional note is available.",
                        "facts": {"unreviewed_free_form_note": "observed"},
                    },
                },
            }
            result = await client.call_tool("update_session_context", arguments)
            assert result.isError
            diagnostic = json.loads(result.content[0].text)
            assert diagnostic["state_changed"] is False
            unchanged = await _call(
                client,
                "get_test_session",
                {"session_id": created["session_id"]},
            )
            assert unchanged["revision"] == active["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_observation_keys_do_not_resolve_across_batches(tmp_path: Path) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            started = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional greenhouse moisture control.",
                        "request_id": "relationship-start",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Observe the synthetic moisture control.",
                            "targets": [
                                {
                                    "label": "Moisture panel",
                                    "components": ["sensor display"],
                                    "operations": ["read"],
                                }
                            ],
                        },
                    }
                },
            )
            first = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": started["revision"],
                        "request_id": "relationship-first-batch",
                        "observations": {
                            "observations": [
                                {
                                    "key": "morning-reading",
                                    "kind": "attribute",
                                    "subject": "The sensor shows the morning reading.",
                                    "target": "Moisture panel",
                                    "component": "sensor display",
                                    "operation": "read",
                                    "evidence": ["morning-reading-fixture"],
                                }
                            ]
                        },
                    }
                },
            )
            later = {
                "key": "afternoon-reading",
                "kind": "attribute",
                "subject": "The sensor shows the afternoon reading.",
                "target": "Moisture panel",
                "component": "sensor display",
                "operation": "read",
                "evidence": ["afternoon-reading-fixture"],
            }
            rejected = await _rejected(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": first["revision"],
                        "request_id": "relationship-cross-batch-key",
                        "observations": {
                            "observations": [later],
                            "relationships": [
                                {
                                    "kind": "operation_sequence",
                                    "observation_keys": [
                                        "morning-reading",
                                        "afternoon-reading",
                                    ],
                                    "description": "Compare the two fixture readings.",
                                    "provenance": "observed",
                                }
                            ],
                        },
                    }
                },
            )
            assert "message" in rejected or rejected["error"] == "invalid_arguments"
            unchanged = await _call(
                client,
                "get_test_session",
                {"session_id": started["session_id"]},
            )
            assert unchanged["revision"] == first["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_checkpoint_stop_means_no_registered_opportunity_not_product_exhaustion(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            setup = json.loads((ROOT / "examples/sessions/helpdesk.json").read_text())
            setup["objective"] = "Explore a fictional greenhouse operations panel."
            setup["charter"] = "Explore only the synthetic greenhouse fixture."
            setup["scope"]["environment"] = "fictional greenhouse fixture"
            target = setup["scope"]["targets"][0]
            target["id"] = "greenhouse_panel"
            target["components"] = ["sensor_display", "ventilation_state"]
            target["operations"] = ["read", "refresh"]
            setup["scope"]["seeds"] = []
            created = await _call(
                client,
                "create_test_session",
                {"request_id": "stop-empty-seeds-create", "session": setup},
            )
            await _call(
                client,
                "manage_session_status",
                {
                    "session_id": created["session_id"],
                    "change": {
                        "expected_revision": created["revision"],
                        "request_id": "stop-empty-seeds-activate",
                        "status": "active",
                        "rationale": "Start synthetic observation discovery.",
                    },
                },
            )
            checkpoint = await _call(
                client,
                "get_session_checkpoint",
                {"session_id": created["session_id"]},
            )
            stop = [
                item for item in checkpoint["recommendations"] if item["kind"] == "stop"
            ]
            assert stop
            assert "No actionable in-scope opportunities remain" in stop[0]["reason"]
            assert len(checkpoint["scope"]["targets"][0]["components"]) == 2
            assert len(checkpoint["scope"]["targets"][0]["operations"]) == 2
            assert checkpoint["gaps"] == []
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_confirmed_finding_requires_literal_recorded_oracle_source(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            setup = json.loads((ROOT / "examples/sessions/helpdesk.json").read_text())
            setup["objective"] = "Check a fictional timetable editor save cycle."
            setup["charter"] = (
                "The published synthetic schedule must remain after save."
            )
            created = await _call(
                client,
                "create_test_session",
                {"request_id": "oracle-create", "session": setup},
            )
            active = await _call(
                client,
                "manage_session_status",
                {
                    "session_id": created["session_id"],
                    "change": {
                        "expected_revision": created["revision"],
                        "request_id": "oracle-activate",
                        "status": "active",
                        "rationale": "Start the synthetic schedule check.",
                    },
                },
            )
            coverage = await _call(
                client,
                "get_exploration_coverage",
                {"session_id": created["session_id"]},
            )
            registered = await _call(
                client,
                "manage_investigation",
                {
                    "session_id": created["session_id"],
                    "change": {
                        "action": "register",
                        "expected_revision": active["revision"],
                        "request_id": "oracle-register",
                        "investigation": {
                            "opportunity_id": coverage["opportunities"][0]["id"],
                            "hypothesis": "A saved schedule may revert after reopening.",
                            "oracle": "The published synthetic schedule remains visible.",
                            "oracle_source": "Fictional timetable charter section 2",
                        },
                    },
                },
            )
            progressed = await _call(
                client,
                "manage_investigation",
                {
                    "session_id": created["session_id"],
                    "change": {
                        "action": "progress",
                        "expected_revision": registered["revision"],
                        "request_id": "oracle-progress",
                        "investigation_id": registered["entity_id"],
                        "status": "in_progress",
                        "rationale": "Run the fictional save and reopen check.",
                    },
                },
            )
            result = await _call(
                client,
                "record_test_result",
                {
                    "session_id": created["session_id"],
                    "result": {
                        "expected_revision": progressed["revision"],
                        "request_id": "oracle-result",
                        "investigation_id": registered["entity_id"],
                        "outcome": "confirmed_defect",
                        "observations": [
                            "The old synthetic schedule appeared after reopening."
                        ],
                        "evidence": [
                            {
                                "reference": "schedule-after-reopen",
                                "observation": "The saved synthetic schedule reverted.",
                            }
                        ],
                        "confidence": "high",
                    },
                },
            )
            report = {
                "title": "Fictional schedule reverts after save",
                "classification": "confirmed_defect",
                "steps": ["Edit the synthetic schedule.", "Save and reopen it."],
                "expected_behavior": "The published synthetic schedule remains visible.",
                "oracle_source": "Equivalent summary of charter section 2",
                "actual_behavior": "The old synthetic schedule appeared.",
                "evidence": [
                    {
                        "reference": "schedule-after-reopen",
                        "observation": "The saved synthetic schedule reverted.",
                    }
                ],
                "reproducibility": "Repeated in the isolated fictional fixture.",
                "confidence": "high",
                "confidence_rationale": "The fictional before and after values differed.",
            }
            bad = await client.call_tool(
                "record_finding",
                {
                    "session_id": created["session_id"],
                    "finding": {
                        "expected_revision": result["revision"],
                        "request_id": "oracle-paraphrase-reject",
                        "investigation_id": registered["entity_id"],
                        "report": report,
                    },
                },
            )
            assert bad.isError
            unchanged = await _call(
                client, "get_test_session", {"session_id": created["session_id"]}
            )
            assert unchanged["revision"] == result["revision"]

            report["oracle_source"] = "Fictional timetable charter section 2"
            good = await _call(
                client,
                "record_finding",
                {
                    "session_id": created["session_id"],
                    "finding": {
                        "expected_revision": result["revision"],
                        "request_id": "oracle-literal-corrected",
                        "investigation_id": registered["entity_id"],
                        "report": report,
                    },
                },
            )
            assert good["revision"] == result["revision"] + 1
        finally:
            await _close(transport, client)

    asyncio.run(exercise())
