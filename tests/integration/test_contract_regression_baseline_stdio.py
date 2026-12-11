"""MCP contract characterizations and IMP-035 client-usability regressions."""

import asyncio
import hashlib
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
            # ADR 0038 inlines definitions; the request object keeps its examples.
            assert schema["properties"]["request"].get("examples")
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
            # Phase 09.7.8 publishes self-contained schemas (ADR 0038); the 09.7.7
            # fingerprints remain in evaluation/phase-09-7-7 as history.
            phase_09_7 = json.loads(
                (ROOT / "evaluation/phase-09-7-8/schema-fingerprints.json").read_text(
                    encoding="utf-8"
                )
            )
            published_total = 0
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
                canonical = json.dumps(
                    schema, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
                assert phase_09_7[name] == {
                    "utf8_bytes": len(canonical),
                    "sha256": hashlib.sha256(canonical).hexdigest(),
                }
                published_total += current_capture["high_level_tool_metrics"][name][
                    "serialized_schema_utf8_bytes"
                ]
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
                assert current_capture["high_level_tool_metrics"][name][
                    "serialized_schema_utf8_bytes"
                ] == len(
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
            assert published_total == 34_534
            assert published_total - historical_total == 885
            assert (
                sum(tool["utf8_bytes"] for tool in phase_09_7.values()) < 39_401
            )  # 09.7.7 total

            start_schema = tools["start_exploration"].inputSchema
            serialized = json.dumps(start_schema)
            assert "discover_conditions" in serialized
            explore_schema = tools["explore_next"].inputSchema
            assert "register_candidates" in json.dumps(explore_schema)
            assert "discovery" in json.dumps(explore_schema)
            assert "known_candidate_ids" in json.dumps(explore_schema)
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
                },
            )
            assert "revision_conflict" in stale["message"]

            # Phase 09.7.7: a planning-only request_id is accepted and ignored.
            orphan = await client.call_tool(
                "explore_next",
                {"request": {**request, "request_id": "orphan-request-id"}},
            )
            assert not orphan.isError, orphan.content
            invalid_combinations = (
                {"detail_candidate_id": "HYP-" + "a" * 24, "remaining_budget": 2},
                {
                    "detail_candidate_id": "HYP-" + "a" * 24,
                    "observations": {"observations": [{"subject": "New fact"}]},
                    "expected_revision": started["revision"],
                    "request_id": "detail-and-write",
                },
            )
            expected_diagnostics = (
                "remaining_budget does not apply",
                "use separate calls",
            )
            for extra, expected_diagnostic in zip(
                invalid_combinations, expected_diagnostics, strict=True
            ):
                invalid = await client.call_tool(
                    "explore_next", {"request": {**request, **extra}}
                )
                assert invalid.isError
                diagnostic = json.loads(invalid.content[0].text)
                assert diagnostic["error"] == "invalid_arguments"
                assert diagnostic["state_changed"] is False
                assert expected_diagnostic in str(diagnostic)

            empty = await client.call_tool(
                "explore_next",
                {
                    "request": {
                        **request,
                        "expected_revision": started["revision"],
                        "request_id": "empty-batch",
                        "observations": {"observations": []},
                    }
                },
            )
            assert empty.isError
            assert json.loads(empty.content[0].text)["state_changed"] is False
            current = await _call(
                client,
                "get_test_session",
                {"session_id": started["session_id"]},
            )
            assert current["revision"] == started["revision"]

            unknown = await client.call_tool(
                "explore_next",
                {
                    "request": {
                        **request,
                        "detail_candidate_id": "HYP-" + "f" * 24,
                    }
                },
            )
            assert unknown.isError
            assert "candidate_unknown" in str(unknown.content)
            malformed = await client.call_tool(
                "explore_next",
                {
                    "request": {
                        **request,
                        "detail_candidate_id": "not-a-candidate",
                    }
                },
            )
            assert malformed.isError
            malformed_diagnostic = json.loads(malformed.content[0].text)
            assert malformed_diagnostic["error"] == "invalid_arguments"
            assert "pattern" in json.dumps(malformed_diagnostic["details"])
            unchanged = await _call(
                client,
                "get_test_session",
                {"session_id": started["session_id"]},
            )
            assert unchanged["revision"] == started["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_explore_next_exact_observation_retry_replays_before_revision_check(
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
                        "objective": "Observe a fictional greenhouse sensor.",
                        "request_id": "imp038-replay-start",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Read the synthetic humidity sensor.",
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
            arguments = {
                "request": {
                    "session_id": started["session_id"],
                    "expected_revision": started["revision"],
                    "request_id": "imp038-replay-batch",
                    "register_candidates": False,
                    "observations": {
                        "observations": [
                            {
                                "key": "humidity",
                                "kind": "attribute",
                                "subject": "The synthetic sensor displays humidity.",
                                "target": "Sensor panel",
                                "component": "sensor display",
                                "operation": "read",
                                "evidence": ["fixture-humidity"],
                            }
                        ]
                    },
                }
            }
            first = await _call(client, "explore_next", arguments)
            replay = await _call(client, "explore_next", arguments)
            assert first["revision"] == started["revision"] + 1
            assert replay["revision"] == first["revision"]
            assert replay["observation_count"] == first["observation_count"] == 1
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                count = db.execute(
                    "SELECT count(*) FROM observations WHERE session_id = ?",
                    (started["session_id"],),
                ).fetchone()[0]
            assert count == 1
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_relationship_provenance_requires_valid_references_or_inference_confidence(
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
                        "objective": "Map a fictional greenhouse sensor.",
                        "request_id": "imp038-provenance-start",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": "Read the synthetic moisture sensor.",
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
            obs = {
                "key": "sensor",
                "kind": "attribute",
                "subject": "The synthetic sensor displays a moisture value.",
                "target": "Moisture panel",
                "component": "sensor display",
                "operation": "read",
                "evidence": ["fixture-sensor"],
            }
            invalid_relationships = (
                {
                    "kind": "state_dependent_operation",
                    "provenance": "observed",
                    "observation_keys": [],
                    "observation_ids": [],
                },
                {
                    "kind": "state_dependent_operation",
                    "provenance": "inferred",
                    "observation_keys": [],
                    "observation_ids": [],
                },
            )
            for index, relationship in enumerate(invalid_relationships):
                rejected = await client.call_tool(
                    "explore_next",
                    {
                        "request": {
                            "session_id": started["session_id"],
                            "expected_revision": started["revision"],
                            "request_id": f"invalid-relationship-{index}",
                            "observations": {
                                "observations": [obs],
                                "relationships": [relationship],
                            },
                        }
                    },
                )
                assert rejected.isError
                diagnostic = json.loads(rejected.content[0].text)
                assert diagnostic["state_changed"] is False
                if index == 0:
                    assert "requires observation references" in str(diagnostic)
                else:
                    assert "needs an explicit confidence" in str(diagnostic)

            valid = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": started["revision"],
                        "request_id": "valid-unreferenced-inference",
                        "observations": {
                            "observations": [obs],
                            "relationships": [
                                {
                                    "kind": "state_dependent_operation",
                                    "provenance": "inferred",
                                    "confidence": "low",
                                    "observation_keys": [],
                                    "observation_ids": [],
                                }
                            ],
                        },
                    }
                },
            )
            assert valid["revision"] == started["revision"] + 1
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                saved = db.execute(
                    "SELECT document FROM relationships WHERE session_id = ?",
                    (started["session_id"],),
                ).fetchone()[0]
            record = json.loads(saved)
            assert record["provenance"] == "inferred"
            assert record["confidence"] == "low"
            assert record["observation_ids"] == []
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_sanitized_scope_statement_constraints_are_public_and_rejected_prewrite(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            tool = (await _tool_map(client))["start_exploration"]
            schema = tool.inputSchema
            schema_text = json.dumps(schema)
            # ADR 0038: the sanitizer rule is stated once in the tool description;
            # the server rejects violations before any write.
            assert "credential-like values" in tool.description
            assert "$ref" not in schema_text
            for index, statement in enumerate(
                (
                    "Authorized fixture: https://greenhouse.example.invalid",
                    "Authorization: Bearer abcdef1234567890",
                    "single line\nsecond line",
                ),
                start=1,
            ):
                arguments = {
                    "request": {
                        "objective": "Explore a fictional greenhouse inventory panel.",
                        "request_id": f"greenhouse-sanitized-{index}",
                        "scope": {
                            "environment": "fictional greenhouse fixture",
                            "statement": statement,
                            "targets": [
                                {
                                    "label": "Inventory panel",
                                    "components": ["quantity editor"],
                                    "operations": ["update"],
                                }
                            ],
                        },
                    }
                }
                # Server-side only since ADR 0038; the request is rejected before any write.
                result = await client.call_tool("start_exploration", arguments)
                assert result.isError
                diagnostic = json.loads(result.content[0].text)
                assert diagnostic["error"] == "invalid_arguments"
                assert diagnostic["state_changed"] is False
                assert statement not in json.dumps(diagnostic)
            unsafe_label = {
                "request": {
                    "objective": "Explore a fictional greenhouse panel.",
                    "request_id": "greenhouse-label-reject",
                    "scope": {
                        "environment": "fictional greenhouse fixture",
                        "statement": "Read synthetic greenhouse rows.",
                        "targets": [
                            {
                                "label": "https://private.example.invalid",
                                "components": ["quantity editor"],
                                "operations": ["update"],
                            }
                        ],
                    },
                }
            }
            # Server-side only since ADR 0038.
            unsafe_label_result = await client.call_tool(
                "start_exploration", unsafe_label
            )
            assert unsafe_label_result.isError
            assert "private.example.invalid" not in str(unsafe_label_result.content)
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0
            accepted = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional greenhouse inventory panel.",
                        "request_id": "greenhouse-sanitized-corrected",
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


def test_observation_scalar_sanitizer_is_advertised_and_redacted(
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
                        "objective": "Explore a fictional catalog panel.",
                        "request_id": "scalar-sanitizer-start",
                        "scope": {
                            "environment": "fictional catalog fixture",
                            "statement": "Read synthetic catalog rows.",
                            "targets": [
                                {
                                    "label": "Catalog panel",
                                    "components": ["product list"],
                                    "operations": ["read"],
                                }
                            ],
                        },
                    }
                },
            )
            arguments = {
                "request": {
                    "session_id": started["session_id"],
                    "expected_revision": started["revision"],
                    "request_id": "scalar-sanitizer-reject",
                    "observations": {
                        "observations": [
                            {
                                "subject": "listed count",
                                "target": "Catalog panel",
                                "component": "product list",
                                "operation": "read",
                                "value": "Authorization: Bearer private-marker-token",
                            }
                        ]
                    },
                }
            }
            schema = (await _tool_map(client))["explore_next"].inputSchema
            schema_text = json.dumps(schema)
            assert (
                "credential-like"
                in (await _tool_map(client))["explore_next"].description
            )
            assert '"not"' not in schema_text
            result = await client.call_tool("explore_next", arguments)
            assert result.isError
            diagnostic = json.loads(result.content[0].text)
            assert diagnostic["error"] == "invalid_arguments"
            assert diagnostic["state_changed"] is False
            assert "private-marker-token" not in json.dumps(diagnostic)
            current = await _call(
                client,
                "get_test_session",
                {"session_id": started["session_id"]},
            )
            assert current["revision"] == started["revision"]
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_authorization_conflicts_ambiguity_and_scoped_discovery(tmp_path: Path) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            base = {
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
            ambiguous = await _rejected(client, "start_exploration", {"request": base})
            assert "authorization_ambiguous" in str(ambiguous)
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0

            contradictory = json.loads(json.dumps(base))
            contradictory["request_id"] = "account-panel-conflict"
            contradictory["scope"]["restriction_resolution"] = (
                "represented_by_structured_scope"
            )
            contradictory["scope"]["excluded_operations"] = ["DELETE-profile"]
            conflict = await _rejected(
                client, "start_exploration", {"request": contradictory}
            )
            assert "authorization_conflict" in str(conflict)
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0

            started = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Discover account panel features in a fictional fixture.",
                        "request_id": "account-panel-discovery",
                        "scope": {
                            "environment": "fictional account panel fixture",
                            "statement": "Explore authorized read operations in the synthetic account panel.",
                            "targets": [
                                {
                                    "label": "Account panel",
                                    "components": ["profile summary"],
                                    "operations": ["read"],
                                    "discover_components": True,
                                }
                            ],
                            "excluded_operations": ["delete"],
                        },
                    }
                },
            )
            assert started["authorization_digest"]
            resumed = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "mode": "resume",
                        "resume_session_id": started["session_id"],
                        "expected_authorization_digest": started[
                            "authorization_digest"
                        ],
                    }
                },
            )
            assert resumed["authorization_digest"] == started["authorization_digest"]
            altered = await _rejected(
                client,
                "start_exploration",
                {
                    "request": {
                        "mode": "resume",
                        "resume_session_id": started["session_id"],
                        "expected_authorization_digest": "0" * 64,
                    }
                },
            )
            assert "authorization_provenance_altered" in str(altered)
            discovered = {
                "key": "new-read-component",
                "kind": "component",
                "subject": "A newly observed read-only component is present.",
                "target": "Account panel",
                "component": "notification preferences",
                "operation": "read",
                "evidence": ["fixture-observation"],
            }
            accepted = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": started["revision"],
                        "request_id": "record-new-component",
                        "observations": {"observations": [discovered]},
                    }
                },
            )
            assert accepted["observation_count"] == 1
            revision = accepted["revision"]
            context_auth_arguments = {
                "session_id": started["session_id"],
                "change": {
                    "expected_revision": revision,
                    "request_id": "context-cannot-change-auth",
                    "context": {
                        "summary": "A context-only update.",
                        "authorization_manifest": {"digest": "0" * 64},
                    },
                },
            }
            context_tool = (await _tool_map(client))["update_session_context"]
            assert not Draft202012Validator(context_tool.inputSchema).is_valid(
                context_auth_arguments
            )
            context_auth_write = await client.call_tool(
                "update_session_context", context_auth_arguments
            )
            assert context_auth_write.isError

            for index, (change, expected_error) in enumerate(
                (
                    ({"target": "Unknown panel"}, "authorization_unknown_target"),
                    ({"operation": "submit"}, "authorization_operation"),
                    ({"operation": "delete"}, "authorization_prohibited"),
                ),
                start=1,
            ):
                rejected = await _rejected(
                    client,
                    "explore_next",
                    {
                        "request": {
                            "session_id": started["session_id"],
                            "expected_revision": revision,
                            "request_id": f"out-of-scope-{index}",
                            "observations": {
                                "observations": [
                                    {
                                        **discovered,
                                        **change,
                                        "key": f"out-of-scope-{index}",
                                    }
                                ]
                            },
                        }
                    },
                )
                assert expected_error in str(rejected)

            narrow = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Inspect one explicitly named profile component.",
                        "request_id": "narrow-profile-start",
                        "scope": {
                            "environment": "fictional narrow profile fixture",
                            "statement": "Explore authorized read operations on the profile summary.",
                            "targets": [
                                {
                                    "label": "Narrow profile",
                                    "components": ["profile summary"],
                                    "operations": ["read"],
                                }
                            ],
                        },
                    }
                },
            )
            component_error = await _rejected(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": narrow["session_id"],
                        "expected_revision": narrow["revision"],
                        "request_id": "narrow-new-component",
                        "observations": {
                            "observations": [
                                {
                                    **discovered,
                                    "key": "narrow-new-component",
                                    "target": "Narrow profile",
                                    "component": "notification preferences",
                                }
                            ]
                        },
                    }
                },
            )
            assert "authorization_component_outside_scope" in str(component_error)
            unchanged = await _call(
                client, "get_test_session", {"session_id": started["session_id"]}
            )
            assert unchanged["revision"] == revision
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                row = db.execute(
                    "SELECT document FROM sessions WHERE id = ?",
                    (started["session_id"],),
                ).fetchone()
                legacy_header = json.loads(row[0])
                legacy_header.pop("authorization_manifest")
                db.execute(
                    "UPDATE sessions SET document = ? WHERE id = ?",
                    (json.dumps(legacy_header), started["session_id"]),
                )
            legacy_resume = await _rejected(
                client,
                "start_exploration",
                {
                    "request": {
                        "mode": "resume",
                        "resume_session_id": started["session_id"],
                        "expected_authorization_digest": started[
                            "authorization_digest"
                        ],
                    }
                },
            )
            assert "authorization_provenance_missing" in str(legacy_resume)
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


def test_cross_batch_observation_ids_are_discoverable_and_session_bound(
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
            first_revision = first["revision"]
            await _close(transport, client)
            transport, client = await _connect(tmp_path)
            recovered = await _call(
                client,
                "explore_next",
                {"request": {"session_id": started["session_id"]}},
            )
            assert recovered["revision"] == first_revision
            assert len(recovered["observation_references"]) <= 12
            first = recovered
            later = {
                "key": "afternoon-reading",
                "kind": "attribute",
                "subject": "The sensor shows the afternoon reading.",
                "target": "Moisture panel",
                "component": "sensor display",
                "operation": "read",
                "evidence": ["afternoon-reading-fixture"],
            }
            earlier = next(
                item
                for item in first["observation_references"]
                if item["subject"] == "The sensor shows the morning reading."
            )
            assert earlier["id"].startswith("OBS-")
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
            linked = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": first["revision"],
                        "request_id": "relationship-cross-batch-id",
                        "observations": {
                            "observations": [later],
                            "relationships": [
                                {
                                    "kind": "operation_sequence",
                                    "observation_ids": [earlier["id"]],
                                    "observation_keys": ["afternoon-reading"],
                                    "description": "Compare the two fixture readings.",
                                    "provenance": "observed",
                                }
                            ],
                        },
                    }
                },
            )
            assert linked["revision"] > first["revision"]
            assert linked["relationship_count"] >= 1
            foreign = await _rejected(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": started["session_id"],
                        "expected_revision": linked["revision"],
                        "request_id": "relationship-foreign-id",
                        "observations": {
                            "observations": [
                                {
                                    **later,
                                    "key": "third-reading",
                                    "subject": "The sensor shows the evening reading.",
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
