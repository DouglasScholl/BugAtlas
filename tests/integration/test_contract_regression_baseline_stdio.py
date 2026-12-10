Warning: truncated output (original token count: 18149)
Total output lines: 1739

"""MCP contract characterizations and IMP-035 client-usability regressions."""

import asyncio
import json
import os
import sqlite3
import sys
from datetime import timedelta
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


async def _connect(directory: Path):
    external_distribution = "BUGATLAS_VALIDATION_CLI" in os.environ
    executable = Path(
        os.environ.get("BUGATLAS_VALIDATION_CLI")
        or Path(sys.executable).parent
        / ("bugatlas.exe" if sys.platform == "win32" else "bugatlas")
    )
    args = ["mcp", "serve", "--transport", "stdio"]
    if not external_distribution:
        args.extend(["--root", str(ROOT / "knowledge")])
    args.extend(
        [
            "--index",
            str(directory / "index.sqlite3"),
            "--session-store",
            str(directory / "sessions.sqlite3"),
        ]
    )
    transport = stdio_client(
        StdioServerParameters(
            command=str(executable),
            cwd=str(ROOT),
            args=args,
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


def test_start_schema_is_flat_and_runtime_preserves_start_resume_rules(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            tools = await _tool_map(client)
            baseline_path = (
                ROOT / "evaluation/mcp-contract-schemas/phase-09-4-10-2-before.json"
            )
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
            for name in (
                "start_exploration",
                "explore_next",
                "record_outcomes",
                "finish_exploration",
            ):
                schema = tools[name].inputSchema
                Draft202012Validator.check_schema(schema)
                size = len(
                    json.dumps(
                        schema, ensure_ascii=False, separators=(",", ":")
                    ).encode("utf-8")
                )
                previous_size = baseline["high_level_tool_metrics"][name][
                    "serialized_schema_utf8_bytes"
                ]
                if name == "finish_exploration":
                    assert size <= previous_size + 32
                else:
                    assert size < previous_size
            # The compact schema gives mode guidance; the server remains authoritative
            # for the cross-field rules that differ between start and resume.
            arguments = {"request": {"mode": "start"}}
            schema = tools["start_exploration"].inputSchema
            Draft202012Validator.check_schema(schema)
            assert Draft202012Validator(schema).is_valid(arguments)
            pending = [schema]
            while pending:
                node = pending.pop()
                if isinstance(node, dict):
                    assert not {"allOf", "if", "then"}.intersection(node)
                    pending.extend(node.values())
                elif isinstance(node, list):
                    pending.extend(node)
            assert any(
                definition.get("examples") for definition in schema["$defs"].values()
            )
            assert (
                "enforces the mode-specific fields"
                in tools["start_exploration"].description
            )
            missing = await client.call_tool("start_exploration", arguments)
            assert missing.isError
            diagnostic = json.loads(missing.content[0].text)
            assert diagnostic["error"] == "invalid_arguments"
            assert diagnostic["state_changed"] is False
            assert "request.objective" in diagnostic["details"][0]["expected"]
            assert "scope" in diagnostic["details"][0]["expected"]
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
            resumed = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "mode": "resume",
                        "resume_session_id": started["session_id"],
                    }
                },
            )
            assert resumed["resumed"] is True
            assert resumed["authorization_digest"] == started["authorization_digest"]
            invalid_resume = {
                "request": {
                    "mode": "resume",
                    "resume_session_id": started["session_id"],
                    "objective": "extra",
                }
            }
            assert Draft202012Validator(schema).is_valid(invalid_resume)
            rejected_resume = await client.call_tool(
                "start_exploration", invalid_resume
            )
            assert rejected_resume.isError
            diagnostic = json.loads(rejected_resume.content[0].text)
            assert diagnostic["error"] == "invalid_arguments"
            assert diagnostic["state_changed"] is False
            assert "Resume accepts only" in diagnostic["details"][0]["reason"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_imp037_publishes_compact_spontaneous_registration_contract(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            tools = await _tool_map(client)
            capture_path = (
                ROOT / "evaluation/mcp-contract-schemas/phase-09-4-10-5-after.json"
            )
            capture = json.loads(capture_path.read_text(encoding="utf-8"))
            previous = json.loads(
                (
                    ROOT / "evaluation/mcp-contract-schemas/phase-09-4-10-4-after.json"
                ).read_text(encoding="utf-8")
            )
            current_capture = json.loads(
                (
                    ROOT
                    / "evaluation/response-efficiency/phase-09-4-10-8-after-schemas.json"
                ).read_text(encoding="utf-8")
            )
            historical_published = {
                item["name"]: item for item in capture["high_level_tools"]
            }
            current_published = {
                item["name"]: item for item in current_capture["high_level_tools"]
            }
            current_total = 0
            historical_total = 0
            previous_total = 0
            for name in (
                "start_exploration",
                "explore_next",
                "record_outcomes",
                "finish_exploration",
            ):
                schema = tools[name].inputSchema
                Draft202012Validator.check_schema(schema)
                current_size = len(
                    json.dumps(
                        schema, ensure_ascii=False, separators=(",", ":")
                    ).encode("utf-8")
                )
                captured_size = current_capture["high_level_tool_metrics"][name][
                    "serialized_schema_utf8_bytes"
                ]
                assert current_size == captured_size
                current_total += current_size
                historical_total += capture["high_level_tool_metrics"][name][
                    "serialized_schema_utf8_bytes"
                ]
                assert capture["high_level_tool_metrics"][name][
                    "serialized_schema_utf8_bytes"
                ] == len(
                    json.dumps(
                        historical_published[name]["inputSchema"],
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                )
                previous_total += previous["high_level_tool_metrics"][name][
                    "serialized_schema_utf8_bytes"
                ]
                assert current_size == len(
                    json.dumps(
                        current_published[name]["inputSchema"],
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                )
                for construct in ("allOf", "if", "then", "else"):
                    assert (
                        current_capture["high_level_tool_metrics"][name][
                            "conditional_construct_counts"
                        ][construct]
                        == previous["high_level_tool_metrics"][name][
                            "conditional_construct_counts"
                        ][construct]
                    )
            assert historical_total == 33_649
            assert historical_total - previous_total == 1_596
            assert current_total == 33_944
            assert current_total - historical_total == 295
            assert current_total < 34_000

            start_schema = tools["start_exploration"].inputSchema
            serialized = json.dumps(start_schema)
            assert "discover_conditions" in serialized
            explore_schema = tools["explore_next"].inputSchema
            assert "register_candidates" in json.dumps(explore_schema)
            assert "discovery" in json.dumps(explore_schema)
            assert current_published["explore_next"]["inputSchema"] == explore_schema
            coverage_schema = tools["get_exploration_coverage"].outputSchema
            assert coverage_schema is not None
            assert "authorization_diagnostic" in json.dumps(coverage_schema)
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
            diagnostic = json.loads(response.content[0].text)
            assert diagnostic["error"] == "invalid_arguments"
            assert any("pattern" in item["expected"] for item in diagnostic["details"])
            assert "local-app" not in json.dumps(diagnostic)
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
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": started["revision"],
                        "register_candidates": False,
                    }
                },
            )
            null = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": started["revision"],
                        "register_candidates": False,
                        "observations": None,
                    }
                },
            )
            assert missing["revision"] == started["revision"]
            assert null["revision"] == started["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_explore_next_optional_fields_and_invalid_combinations_are_explicit(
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
                        "objective": "Explore a fictional greenhouse panel.",
                        "request_id": "imp038-optional-start",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Read the synthetic greenhouse sensor display.",
                            "targets": [
                                {
                                    "label": "Sensor panel",
                                    "components": ["sensor display"],
                                    "operations": ["read"],
                                }
                            ],
                        },
                    }
                },
            )
            request = {
                "session_id": started["session_id"],
                "register_candidates": False,
            }
            omitted = await _call(client, "explore_next", {"request": request})
            null = await _call(
                client,
                "explore_next",
                {"request": {**request, "observations": None}},
            )
            assert omitted["revision"] == started["revision"]
            assert null["revision"] == started["revision"]

            stale = await _rejected(
                client,
                "explore_next",
                {
                    "request": {
                        **request,
                        "expected_revision": started["revision"] - 1,
                    }
  …9149 tokens truncated…he sensor shows the evening reading.",
                                    "evidence": ["evening-reading-fixture"],
                                }
                            ],
                            "relationships": [
                                {
                                    "kind": "operation_sequence",
                                    "observation_ids": ["OBS-" + "f" * 24],
                                    "observation_keys": ["third-reading"],
                                    "description": "Compare an invalid reference.",
                                    "provenance": "observed",
                                }
                            ],
                        },
                    }
                },
            )
            assert "message" in foreign or foreign["error"] == "invalid_relationship"
            unchanged = await _call(
                client,
                "get_test_session",
                {"session_id": started["session_id"]},
            )
            assert unchanged["revision"] == linked["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_checkpoint_recommends_discovery_when_registered_opportunities_are_empty(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            setup = json.loads((ROOT / "examples/sessions/helpdesk.json").read_text())
            setup["objective"] = "Explore a fictional greenhouse operations panel."
            setup["charter"] = "Explore only the synthetic greenhouse fixture."
            setup["scope"]["environment"] = "fictional greenhouse fixture"
            setup["budget"]["interactions"] = None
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
            activated = await _call(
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
            discovery = [
                item
                for item in checkpoint["recommendations"]
                if item["kind"] == "discover"
            ]
            assert discovery
            assert discovery[0]["termination_reason"] == "further_authorized_discovery"
            assert checkpoint["lifecycle"]["registered_opportunities_exhausted"]
            assert checkpoint["lifecycle"]["product_exploration_complete"] is False
            assert checkpoint["lifecycle"]["functional_discovery"] == "incomplete"
            assert checkpoint["budget"]["interactions"]["remaining"] is None
            assert any(
                "external browser calls are not observed" in uncertainty
                for uncertainty in checkpoint["lifecycle"]["uncertainty"]
            )
            assert len(checkpoint["scope"]["targets"][0]["components"]) == 2
            assert len(checkpoint["scope"]["targets"][0]["operations"]) == 2
            assert checkpoint["gaps"] == []
            early = await _call(
                client,
                "finish_exploration",
                {
                    "request": {
                        "session_id": created["session_id"],
                        "expected_revision": checkpoint["session"]["revision"],
                        "request_id": "empty-seeds-finish-unacknowledged",
                        "complete": True,
                    }
                },
            )
            assert not early["completed"]
            assert not early["unresolved_work_acknowledged"]
            finished = await _call(
                client,
                "finish_exploration",
                {
                    "request": {
                        "session_id": created["session_id"],
                        "expected_revision": early["revision"],
                        "request_id": "empty-seeds-finish-acknowledged",
                        "complete": True,
                        "acknowledge_unresolved": True,
                        "rationale": "Stop after reviewing the empty registered scope and remaining discovery uncertainty.",
                    }
                },
            )
            assert finished["completed"]
            assert finished["unresolved_work_acknowledged"]
            assert finished["acknowledged_gaps"]
            checkpoint_recommendations = checkpoint["recommendations"]
            recommendation_keys = [
                (
                    item["kind"],
                    item.get("opportunity_id"),
                    item.get("investigation_id"),
                    item.get("hypothesis_id"),
                )
                for item in checkpoint_recommendations
            ]
            print(
                "SCRIPTED_LIFECYCLE_METRICS "
                + json.dumps(
                    {
                        "scenario": "zero registered opportunities, authorized targets, unknown interaction limit",
                        "mcp_calls": 5,
                        "checkpoint_response_bytes": len(
                            json.dumps(checkpoint, sort_keys=True).encode()
                        ),
                        "workflow_response_bytes": sum(
                            len(json.dumps(item, sort_keys=True).encode())
                            for item in (
                                created,
                                activated,
                                checkpoint,
                                early,
                                finished,
                            )
                        ),
                        "recommendation_kinds": sorted(
                            {item["kind"] for item in checkpoint_recommendations}
                        ),
                        "recommendation_diversity": len(
                            {item["kind"] for item in checkpoint_recommendations}
                        ),
                        "repeated_recommendations": len(recommendation_keys)
                        - len(set(recommendation_keys)),
                        "known_gaps_preserved": len(
                            checkpoint["lifecycle"]["known_gaps"]
                        ),
                        "acknowledged_gaps": len(finished["acknowledged_gaps"]),
                    },
                    sort_keys=True,
                )
            )
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_explore_next_offers_discovery_for_incomplete_application_context(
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
                        "objective": "Map a fictional greenhouse control panel.",
                        "request_id": "incomplete-context-start",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Observe the authorized synthetic control panel.",
                            "targets": [
                                {
                                    "label": "Control panel",
                                    "components": ["status display", "refresh action"],
                                    "operations": ["read", "refresh"],
                                    "discover_components": True,
                                }
                            ],
                        },
                    }
                },
            )
            response = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "remaining_budget": 3,
                    }
                },
            )
            assert response["discovery_guidance"]
            assert (
                "new target or operation requires explicit authorization"
                in (response["discovery_guidance"][0])
            )
            assert response["observation_references"] == []
            paused = await _call(
                client,
                "manage_session_status",
                {
                    "session_id": started["session_id"],
                    "change": {
                        "expected_revision": response["revision"],
                        "request_id": "incomplete-context-pause",
                        "status": "paused",
                        "rationale": "Pause the synthetic exploration session.",
                    },
                },
            )
            while_paused = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "remaining_budget": 3,
                    }
                },
            )
            assert while_paused["discovery_guidance"] == []
            assert "resume" in while_paused["next_action"]
            active = await _call(
                client,
                "manage_session_status",
                {
                    "session_id": started["session_id"],
                    "change": {
                        "expected_revision": paused["revision"],
                        "request_id": "incomplete-context-reactivate",
                        "status": "active",
                        "rationale": "Resume the synthetic exploration session.",
                    },
                },
            )
            finished = await _call(
                client,
                "finish_exploration",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": active["revision"],
                        "request_id": "incomplete-context-finish",
                        "complete": True,
                        "acknowledge_unresolved": True,
                        "rationale": "Stop after acknowledging the remaining discovery uncertainty.",
                    }
                },
            )
            assert finished["completed"]
            after_finish = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "remaining_budget": 3,
                    }
                },
            )
            assert after_finish["discovery_guidance"] == []
            assert "new session" in after_finish["next_action"]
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
