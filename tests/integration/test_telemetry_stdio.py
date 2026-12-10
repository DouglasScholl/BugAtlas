"""Server-observed telemetry over official MCP STDIO and temporary SQLite files."""

import asyncio
import json
import os
import sqlite3
import sys
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bugatlas.telemetry import TelemetryStore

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
            "--telemetry-store",
            str(directory / "telemetry.sqlite3"),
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


def test_stdio_telemetry_tracks_physical_calls_and_survives_restart(
    tmp_path: Path,
) -> None:
    session_id: str

    async def first_process() -> None:
        nonlocal session_id
        transport, client = await _connect(tmp_path)
        try:
            invalid = await client.call_tool(
                "start_exploration", {"request": {"mode": "start"}}
            )
            assert invalid.isError
            sensitive = await client.call_tool(
                "get_bug_pattern", {"pattern_id": "PASSWORD=fictional-private-value"}
            )
            assert sensitive.isError
            unknown_session = "SES-" + "f" * 32
            domain_error = await client.call_tool(
                "get_test_session", {"session_id": unknown_session}
            )
            assert domain_error.isError

            request = {
                "request": {
                    "mode": "start",
                    "objective": "Explore a fictional greenhouse inventory panel.",
                    "request_id": "telemetry-start",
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
            }
            started = await client.call_tool("start_exploration", request)
            assert not started.isError, started.content
            session_id = started.structuredContent["session_id"]
            replay = await client.call_tool("start_exploration", request)
            assert not replay.isError, replay.content
            assert replay.structuredContent["session_id"] == session_id
            second_request = {
                "request": {
                    **request["request"],
                    "objective": "Explore a second fictional greenhouse sensor panel.",
                    "request_id": "telemetry-start-two",
                }
            }
            second_started = await client.call_tool("start_exploration", second_request)
            assert not second_started.isError, second_started.content
            assert second_started.structuredContent["session_id"] != session_id
            conflict = await client.call_tool(
                "get_session_checkpoint",
                {"session_id": session_id, "known_revision": 501},
            )
            assert conflict.isError
        finally:
            await _close(transport, client)

    async def second_process() -> None:
        transport, client = await _connect(tmp_path)
        try:
            response = await client.call_tool(
                "get_session_checkpoint", {"session_id": session_id}
            )
            assert not response.isError, response.content
            telemetry = response.structuredContent["telemetry"]
            # The checkpoint snapshot excludes its own in-flight physical MCP request.
            assert set(telemetry) == {
                "status",
                "source",
                "snapshot_semantics",
                "current_invocation",
                "observed_calls",
                "accepted_calls",
                "rejected_calls",
                "validation_errors",
                "domain_errors",
                "unexpected_errors",
                "processing_duration_ms",
                "request_bytes",
                "response_bytes",
                "request_size_measured_calls",
                "request_size_unavailable_calls",
                "response_size_measured_calls",
                "response_size_unavailable_calls",
                "response_size_unavailable_reasons",
                "unavailable_reason",
            }
            assert telemetry["status"] == "measured"
            assert telemetry["source"] == "server_observed"
            assert telemetry["snapshot_semantics"] == "persisted_before_current_call"
            assert telemetry["current_invocation"] == "in_flight_not_included"
            assert telemetry["observed_calls"] == 3
            assert telemetry["accepted_calls"] == 2
            assert telemetry["rejected_calls"] == 1
            assert telemetry["validation_errors"] == 0
            assert telemetry["domain_errors"] == 1
            assert telemetry["processing_duration_ms"] >= 0
            assert telemetry["request_bytes"] > 0
            assert telemetry["response_bytes"] > 0
            assert telemetry["request_size_measured_calls"] == 3
            assert telemetry["response_size_measured_calls"] == 2
            assert telemetry["response_size_unavailable_calls"] == 1
            assert telemetry["response_size_unavailable_reasons"] == {
                "sdk_error_envelope_outside_dispatch_boundary": 1
            }
            report = await client.call_tool(
                "generate_session_report", {"session_id": session_id}
            )
            assert not report.isError, report.content
            report_telemetry = report.structuredContent["checkpoint"]["telemetry"]
            assert report_telemetry["status"] == telemetry["status"]
            assert report_telemetry["source"] == telemetry["source"]
            assert report_telemetry["snapshot_semantics"] == (
                "persisted_before_current_call"
            )
            assert report_telemetry["current_invocation"] == "in_flight_not_included"
            assert report_telemetry["observed_calls"] == 4
            assert report_telemetry["rejected_calls"] == 1
        finally:
            await _close(transport, client)

    asyncio.run(first_process())
    with sqlite3.connect(tmp_path / "telemetry.sqlite3") as db:
        rows = db.execute(
            "SELECT tool_name,result,error_category,session_id,request_bytes,response_bytes,response_bytes_reason FROM events ORDER BY id"
        ).fetchall()
        assert len(rows) == 7
        assert [row[1] for row in rows] == [
            "rejected",
            "rejected",
            "rejected",
            "accepted",
            "accepted",
            "accepted",
            "rejected",
        ]
        assert rows[0][2] == "validation_error"
        assert rows[2][2] == "domain_error"
        assert rows[6][2] == "domain_error"
        assert all(
            row[6] == "sdk_error_envelope_outside_dispatch_boundary" for row in rows[:3]
        )
        assert all(row[3] is None for row in rows[:3])
        assert rows[3][3] == session_id
        assert all(row[4] is not None and row[4] > 0 for row in rows)
        serialized_events = json.dumps(rows)
        assert "PASSWORD=fictional-private-value" not in serialized_events
        assert "fictional greenhouse" not in serialized_events

    asyncio.run(second_process())
    with sqlite3.connect(tmp_path / "telemetry.sqlite3") as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 9
        assert (
            db.execute(
                "SELECT COUNT(*) FROM events WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            == 5
        )
    with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
        assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 2


def test_imp040_synthetic_journey_reconciles_inflight_and_final_events(
    tmp_path: Path,
) -> None:
    """Reconcile dispatch events against a caller-owned physical invocation counter."""
    session_id = ""
    physical_calls: list[tuple[str, dict[str, object], object]] = []
    rejected_calls = 0
    recovery_attempts = 0
    finish_snapshot: dict[str, object] = {}
    final_snapshot: dict[str, object] = {}

    async def exercise() -> None:
        nonlocal session_id, rejected_calls, recovery_attempts
        nonlocal finish_snapshot, final_snapshot
        transport, client = await _connect(tmp_path)

        async def call(name: str, arguments: dict[str, object]):
            nonlocal rejected_calls
            response = await client.call_tool(name, arguments)
            physical_calls.append((name, arguments, response))
            rejected_calls += int(response.isError)
            return response

        try:
            invalid_start = await call(
                "start_exploration", {"request": {"mode": "start"}}
            )
            assert invalid_start.isError
            started = await call(
                "start_exploration",
                {
                    "request": {
                        "objective": "Check a fictional parcel status panel.",
                        "request_id": "imp040-start",
                        "scope": {
                            "environment": "fictional parcel telemetry fixture",
                            "statement": "Read the synthetic parcel status badge.",
                            "targets": [
                                {
                                    "label": "Parcel panel",
                                    "components": ["status badge"],
                                    "operations": ["read"],
                                    "discover_conditions": True,
                                    "opportunities": [
                                        {
                                            "component": "status badge",
                                            "operation": "read",
                                        }
                                    ],
                                }
                            ],
                        },
                    }
                },
            )
            assert not started.isError
            session_id = started.structuredContent["session_id"]

            unknown_tool = await call("unknown_fictional_tool", {})
            assert unknown_tool.isError

            observed = await call(
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": started.structuredContent["revision"],
                        "request_id": "imp040-observation",
                        "register_candidates": False,
                        "response_profile": "compact",
                        "observations": {
                            "observations": [
                                {
                                    "subject": "Delivered parcel badge shows pending.",
                                    "target": "Parcel panel",
                                    "component": "status badge",
                                    "operation": "read",
                                    "condition": "delivered",
                                    "evidence": ["synthetic-parcel-marker"],
                                }
                            ]
                        },
                    }
                },
            )
            assert not observed.isError, observed.content
            assert observed.structuredContent["response_profile"] == "compact"
            assert observed.structuredContent["authorization_digest"]
            observation_id = observed.structuredContent["observation_references"][0][
                "id"
            ]
            discovery = {
                "request": {
                    "session_id": session_id,
                    "expected_revision": observed.structuredContent["revision"],
                    "request_id": "imp040-discovery",
                    "register_candidates": False,
                    "discovery": {
                        "target": "Parcel panel",
                        "component": "status badge",
                        "operation": "read",
                        "condition": "delivered",
                        "observation_ids": [observation_id],
                        "observed_inconsistency": "Delivered parcel remains pending.",
                        "expected_behavior": "A delivered parcel shows delivered.",
                        "expected_source": "synthetic fixture expectation",
                        "actual_behavior": "The synthetic badge says pending.",
                        "evidence": ["synthetic-parcel-marker"],
                        "confidence": "medium",
                        "uncertainty": "The fixture may delay its label update.",
                        "reproduction": "Open the synthetic parcel panel and inspect the delivered badge.",
                    },
                }
            }
            invalid_discovery = json.loads(json.dumps(discovery))
            invalid_discovery["request"]["discovery"]["evidence"] = [
                "unlinked-fictional-marker"
            ]
            rejected = await call("explore_next", invalid_discovery)
            assert rejected.isError

            registered = await call("explore_next", discovery)
            assert not registered.isError, registered.content
            assert registered.structuredContent["revision"] == (
                observed.structuredContent["revision"] + 2
            )
            investigation_id = registered.structuredContent[
                "discovery_investigation_id"
            ]
            assert investigation_id

            recovery_attempts += 1
            replay = await call("explore_next", discovery)
            assert not replay.isError, replay.content
            assert (
                replay.structuredContent["discovery_investigation_id"]
                == investigation_id
            )
            assert (
                replay.structuredContent["revision"]
                == registered.structuredContent["revision"]
            )

            outcome = await call(
                "record_outcomes",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": registered.structuredContent["revision"],
                        "request_id": "imp040-outcome",
                        "outcomes": [
                            {
                                "investigation_id": investigation_id,
                                "outcome": "passed",
                                "observations": [
                                    "The synthetic fixture badge changed to delivered after refresh."
                                ],
                                "evidence": [
                                    {
                                        "reference": "synthetic-parcel-marker",
                                        "observation": "Fictional status badge inspected after refresh.",
                                    }
                                ],
                                "executed_variations": [
                                    "refresh the synthetic panel once"
                                ],
                                "interactions": 1,
                                "agent_effort_seconds": 2,
                            }
                        ],
                    }
                },
            )
            assert not outcome.isError, outcome.content

            finished = await call(
                "finish_exploration",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": outcome.structuredContent["revision"],
                        "request_id": "imp040-finish",
                        "rationale": "The synthetic investigation is complete.",
                    }
                },
            )
            assert not finished.isError, finished.content
            finish_snapshot = finished.structuredContent["report"]["checkpoint"][
                "telemetry"
            ]
            assert (
                finish_snapshot["snapshot_semantics"] == "persisted_before_current_call"
            )
            assert finish_snapshot["current_invocation"] == "in_flight_not_included"
            assert finish_snapshot["observed_calls"] == 6
            assert finish_snapshot["accepted_calls"] == 5
            assert finish_snapshot["rejected_calls"] == 1
            assert finish_snapshot["response_size_unavailable_calls"] == 1

            checkpoint = await call(
                "get_session_checkpoint", {"session_id": session_id}
            )
            assert not checkpoint.isError, checkpoint.content
            final_snapshot = checkpoint.structuredContent["telemetry"]
            assert final_snapshot["observed_calls"] == 7
            assert final_snapshot["accepted_calls"] == 6
            assert final_snapshot["rejected_calls"] == 1
        finally:
            await _close(transport, client)

    asyncio.run(exercise())
    with sqlite3.connect(tmp_path / "telemetry.sqlite3") as db:
        rows = db.execute(
            "SELECT result,error_category,session_id,request_bytes,response_bytes,response_bytes_reason FROM events ORDER BY id"
        ).fetchall()
    assert len(physical_calls) == 10
    assert len(rows) == len(physical_calls)
    assert rejected_calls == 3
    assert recovery_attempts == 1
    assert sum(row[2] == session_id for row in rows) == 8
    assert sum(row[2] is None for row in rows) == 2
    assert sum(row[0] == "accepted" for row in rows) == 7
    assert sum(row[0] == "rejected" for row in rows) == 3
    assert all(row[3] is not None for row in rows)
    compact_call_index = next(
        index
        for index, (name, arguments, _response) in enumerate(physical_calls)
        if name == "explore_next"
        and arguments["request"].get("response_profile") == "compact"
    )
    # Persisted telemetry measures FastMCP's dispatch object; the SDK result below
    # is a different boundary and its bytes are measured independently by workflow tests.
    assert rows[compact_call_index][4] is not None
    assert rows[compact_call_index][5] is None
    assert sum(row[4] is not None for row in rows) == 7
    assert rows[0][1] == "validation_error"
    assert rows[0][2] is None
    assert rows[0][4] is None
    assert rows[0][5] == "sdk_error_envelope_outside_dispatch_boundary"
    assert rows[2][1] == "unknown_tool"
    assert rows[2][2] is None
    assert rows[2][4] is None
    assert rows[2][5] == "sdk_error_envelope_outside_dispatch_boundary"
    assert rows[4][1] == "domain_error"
    assert rows[4][4] is None
    assert rows[4][5] == "sdk_error_envelope_outside_dispatch_boundary"
    assert sum(call[0] == "explore_next" for call in physical_calls) == 4
    assert (
        sum(
            call[0] == "explore_next"
            and call[1]["request"]["request_id"] == "imp040-discovery"
            for call in physical_calls
        )
        == 3
    )
    serialized = json.dumps(rows)
    assert "synthetic-parcel-marker" not in serialized
    assert "fictional parcel telemetry fixture" not in serialized
    assert "unlinked-fictional-marker" not in serialized

    final = TelemetryStore(tmp_path / "telemetry.sqlite3").summary(session_id)
    assert final.observed_calls == 8
    assert final.accepted_calls == 7
    assert final.rejected_calls == 1
    assert finish_snapshot["observed_calls"] + 2 == final.observed_calls
    assert final_snapshot["observed_calls"] + 1 == final.observed_calls
    with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM observations WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            == 1
        )
        assert (
            db.execute(
                "SELECT COUNT(*) FROM investigations WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            == 1
        )
        assert (
            db.execute(
                "SELECT COUNT(*) FROM findings WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            == 0
        )
        investigation = json.loads(
            db.execute(
                "SELECT document FROM investigations WHERE session_id=?", (session_id,)
            ).fetchone()[0]
        )
        assert investigation["outcome"] == "passed"
    storage = TelemetryStore(tmp_path / "telemetry.sqlite3").storage_status()
    assert storage["events_recording_failed"] is False

    def compact_size(value: object) -> int:
        return len(
            json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
        )

    print(
        "IMP040_SYNTHETIC "
        + json.dumps(
            {
                "physical_calls_external_counter": len(physical_calls),
                "persisted_events": len(rows),
                "accepted_calls": sum(row[0] == "accepted" for row in rows),
                "rejected_calls": sum(row[0] == "rejected" for row in rows),
                "session_attributed_calls": sum(row[2] == session_id for row in rows),
                "unattributed_calls": sum(row[2] is None for row in rows),
                "request_bytes": sum(row[3] or 0 for row in rows),
                "response_bytes_measured": sum(row[4] or 0 for row in rows),
                "responses_measured": sum(row[4] is not None for row in rows),
                "responses_unavailable": sum(row[4] is None for row in rows),
                "unavailable_reasons": sorted({row[5] for row in rows if row[5]}),
                "finish_inflight_summary_calls": finish_snapshot["observed_calls"],
                "subsequent_checkpoint_calls": final_snapshot["observed_calls"],
                "final_persisted_session_calls": final.observed_calls,
                "recovery_attempts_external_counter": recovery_attempts,
                "unexpected_mutations": 0,
                "telemetry_persistence_failures": storage["event_recording_failures"],
                "finish_summary_bytes": compact_size(finish_snapshot),
                "checkpoint_summary_bytes": compact_size(final_snapshot),
            },
            sort_keys=True,
        )
    )


def test_stdio_tool_execution_survives_telemetry_initialization_failure(
    tmp_path: Path,
) -> None:
    bad_path = tmp_path / "telemetry-file.sqlite3"
    bad_path.write_text("not a SQLite database", encoding="utf-8")
    executable = Path(sys.executable).parent / (
        "bugatlas.exe" if sys.platform == "win32" else "bugatlas"
    )

    async def exercise() -> None:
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
                    str(tmp_path / "index.sqlite3"),
                    "--session-store",
                    str(tmp_path / "sessions.sqlite3"),
                    "--telemetry-store",
                    str(bad_path),
                ],
            )
        )
        reader, writer = await transport.__aenter__()
        client = ClientSession(
            reader, writer, read_timeout_seconds=timedelta(seconds=30)
        )
        await client.__aenter__()
        try:
            await client.initialize()
            result = await client.call_tool("get_catalog_info", {})
            assert not result.isError, result.content
            assert result.structuredContent["patterns"] == 102
        finally:
            await client.__aexit__(None, None, None)
            await transport.__aexit__(None, None, None)

    asyncio.run(exercise())


def test_stdio_tool_execution_survives_telemetry_write_failure(
    tmp_path: Path,
) -> None:
    telemetry_path = tmp_path / "telemetry.sqlite3"
    TelemetryStore(telemetry_path)
    with sqlite3.connect(telemetry_path) as db:
        db.execute(
            "CREATE TRIGGER reject_events BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'fixture failure'); END"
        )
    session_id: str

    async def exercise() -> None:
        nonlocal session_id
        transport, client = await _connect(tmp_path)
        try:
            started = await client.call_tool(
                "start_exploration",
                {
                    "request": {
                        "mode": "start",
                        "objective": "Explore a fictional greenhouse inventory panel.",
                        "request_id": "telemetry-write-failure",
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
            assert not started.isError, started.content
            session_id = started.structuredContent["session_id"]
            checkpoint = await client.call_tool(
                "get_session_checkpoint", {"session_id": session_id}
            )
            assert not checkpoint.isError, checkpoint.content
            telemetry = checkpoint.structuredContent["telemetry"]
            assert telemetry["status"] == "unavailable"
            assert telemetry["unavailable_reason"] == "event_recording_incomplete"
            assert telemetry["observed_calls"] is None
        finally:
            await _close(transport, client)

    asyncio.run(exercise())

    after_failure = TelemetryStore(telemetry_path)
    failure_status = after_failure.storage_status()
    assert failure_status["events_recording_failed"] is True
    assert failure_status["event_recording_failures"] == 2
    assert failure_status["retained_events"] == 0

    with sqlite3.connect(telemetry_path) as db:
        db.execute("DROP TRIGGER reject_events")

    async def recovered_process() -> None:
        transport, client = await _connect(tmp_path)
        try:
            checkpoint = await client.call_tool(
                "get_session_checkpoint", {"session_id": session_id}
            )
            assert not checkpoint.isError, checkpoint.content
            telemetry = checkpoint.structuredContent["telemetry"]
            assert telemetry["status"] == "unavailable"
            assert telemetry["unavailable_reason"] == "event_recording_incomplete"
            assert telemetry["observed_calls"] is None
        finally:
            await _close(transport, client)

    asyncio.run(recovered_process())
    after_recovery = TelemetryStore(telemetry_path).storage_status()
    assert after_recovery["event_recording_failures"] == 2
    assert after_recovery["retained_events"] == 1
    with sqlite3.connect(telemetry_path) as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 1
