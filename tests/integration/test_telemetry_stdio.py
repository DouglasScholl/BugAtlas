"""Server-observed telemetry over official MCP STDIO and temporary SQLite files."""

import asyncio
import json
import sqlite3
import sys
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bugatlas.telemetry import TelemetryStore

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
                "--telemetry-store",
                str(directory / "telemetry.sqlite3"),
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
                "observed_calls",
                "accepted_calls",
                "rejected_calls",
                "validation_errors",
                "domain_errors",
                "processing_duration_ms",
                "request_bytes",
                "response_bytes",
                "request_size_measured_calls",
                "response_size_measured_calls",
                "unavailable_reason",
            }
            assert telemetry["status"] == "measured"
            assert telemetry["source"] == "server_observed"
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
        finally:
            await _close(transport, client)

    asyncio.run(first_process())
    with sqlite3.connect(tmp_path / "telemetry.sqlite3") as db:
        rows = db.execute(
            "SELECT tool_name,result,error_category,session_id,request_bytes,response_bytes FROM events ORDER BY id"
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
        assert all(row[3] is None for row in rows[:3])
        assert rows[3][3] == session_id
        assert all(row[4] is not None and row[4] > 0 for row in rows)
        serialized_events = json.dumps(rows)
        assert "PASSWORD=fictional-private-value" not in serialized_events
        assert "fictional greenhouse" not in serialized_events

    asyncio.run(second_process())
    with sqlite3.connect(tmp_path / "telemetry.sqlite3") as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 8
        assert (
            db.execute(
                "SELECT COUNT(*) FROM events WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            == 4
        )
    with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
        assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 2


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
