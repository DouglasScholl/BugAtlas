"""Synthetic independent browser MCP accounting proxy regressions."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError

from benchmark.browser_accounting.reconcile import reconcile

ROOT = Path(__file__).resolve().parents[2]
PROXY = ROOT / "benchmark" / "browser_accounting" / "proxy.py"
FIXTURE = ROOT / "benchmark" / "browser_accounting" / "fixture_server.py"
SENSITIVE = "FICTIONAL_SECRET_MARKER_9B_DO_NOT_PERSIST"


def _params(tmp_path: Path) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=[
            str(PROXY),
            "--log",
            str(tmp_path / "browser-accounting.jsonl"),
            "--timeout-error-code",
            "-32001",
            "--",
            sys.executable,
            str(FIXTURE),
        ],
        read_timeout_seconds=timedelta(seconds=10),
    )


def test_official_sdk_four_call_calibration_and_privacy(tmp_path: Path) -> None:
    async def exercise() -> None:
        transport = stdio_client(_params(tmp_path))
        reader, writer = await transport.__aenter__()
        client = ClientSession(
            reader, writer, read_timeout_seconds=timedelta(seconds=5)
        )
        await client.__aenter__()
        try:
            await client.initialize()
            listed = await client.list_tools()
            assert {tool.name for tool in listed.tools} == {
                "browser_navigate",
                "browser_click",
                "browser_timeout",
                "browser_crash",
            }
            success = await client.call_tool("browser_navigate", {"url": SENSITIVE})
            assert not success.isError
            assert success.content[0].text == SENSITIVE
            rejected = await client.call_tool("browser_click", {"selector": SENSITIVE})
            assert rejected.isError
            # The independent harness declares this second navigate as a retry;
            # the proxy still records it as a distinct physical request.
            retry = await client.call_tool("browser_navigate", {"url": SENSITIVE})
            assert not retry.isError
            with pytest.raises(McpError):
                await client.call_tool("browser_timeout", {"marker": SENSITIVE})
        finally:
            await client.__aexit__(None, None, None)
            await transport.__aexit__(None, None, None)

    asyncio.run(exercise())
    log = tmp_path / "browser-accounting.jsonl"
    report = reconcile(log)
    assert report["total_observed_physical_calls"] == 4
    assert report["forwarded_calls"] == 4
    assert report["successful_results"] == 2
    assert report["rejected_or_failed_results"] == 1
    assert report["observed_timeouts"] == 1
    assert report["measurement_status"] == "valid"
    raw = log.read_text(encoding="utf-8")
    assert json.loads(raw.splitlines()[0])["timeout_error_code"] == -32001
    assert SENSITIVE not in raw
    assert "url" not in raw
    assert all(
        record.get("event_type") != "completion" or "response" not in record
        for record in map(json.loads, raw.splitlines())
    )


def test_init_and_tool_discovery_are_not_physical_tool_calls(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with (
            stdio_client(_params(tmp_path)) as (reader, writer),
            ClientSession(reader, writer) as client,
        ):
            await client.initialize()
            assert len((await client.list_tools()).tools) == 4

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["total_observed_physical_calls"] == 0
    assert report["measurement_status"] == "valid"


def test_interrupted_or_corrupt_logs_cannot_supply_valid_denominator(
    tmp_path: Path,
) -> None:
    log = tmp_path / "broken.jsonl"
    log.write_text(
        '{"event_type":"invocation","event_id":"unfinished","tool_name":"browser_navigate"}\n'
        "{malformed sensitive marker excluded}\n",
        encoding="utf-8",
    )
    result = reconcile(log)
    assert result["measurement_status"] == "incomplete_or_invalid"
    assert result["total_observed_physical_calls"] == 1
    assert result["unresolved_completions"] == 1
    assert any(issue.startswith("malformed_record_line_") for issue in result["issues"])


def test_sensitive_identifiers_are_hashed_and_arbitrary_tool_names_bounded(
    tmp_path: Path,
) -> None:
    from benchmark.browser_accounting.proxy import AccountingLog

    log = AccountingLog(tmp_path / "events.jsonl")
    marker = SENSITIVE
    event_id, _ = log.invocation(marker, marker)
    content = (tmp_path / "events.jsonl").read_text(encoding="utf-8")
    assert marker not in content
    assert event_id in content
    assert "unrecognized" in content


def test_concurrent_requests_keep_out_of_order_responses_correlated(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        async with (
            stdio_client(_params(tmp_path)) as (reader, writer),
            ClientSession(
                reader, writer, read_timeout_seconds=timedelta(seconds=5)
            ) as client,
        ):
            await client.initialize()
            slow, fast = await asyncio.gather(
                client.call_tool(
                    "browser_navigate", {"delay": "slow", "url": "SLOW_MARKER"}
                ),
                client.call_tool("browser_navigate", {"url": "FAST_MARKER"}),
            )
            assert slow.content[0].text == "SLOW_MARKER"
            assert fast.content[0].text == "FAST_MARKER"

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["total_observed_physical_calls"] == 2
    assert report["successful_results"] == 2
    assert report["measurement_status"] == "valid"
    assert "SLOW_MARKER" not in (tmp_path / "browser-accounting.jsonl").read_text()
    assert "FAST_MARKER" not in (tmp_path / "browser-accounting.jsonl").read_text()


def test_persistence_failure_marker_invalidates_measurement(tmp_path: Path) -> None:
    from benchmark.browser_accounting.proxy import AccountingLog

    blocked = tmp_path / "directory-log"
    blocked.mkdir()
    accounting = AccountingLog(blocked)
    accounting.invocation("browser_navigate", "safe-id")
    assert accounting.failed
    report = reconcile(blocked)
    assert report["measurement_status"] == "incomplete_or_invalid"
    assert report["accounting_persistence_failures"] == 1


def test_unknown_tool_is_counted_and_safely_labeled(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with (
            stdio_client(_params(tmp_path)) as (reader, writer),
            ClientSession(reader, writer) as client,
        ):
            await client.initialize()
            result = await client.call_tool(
                "UNKNOWN_" + SENSITIVE, {"marker": SENSITIVE}
            )
            assert result.isError

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["total_observed_physical_calls"] == 1
    content = (tmp_path / "browser-accounting.jsonl").read_text(encoding="utf-8")
    assert SENSITIVE not in content
    assert "unrecognized" in content


def test_client_cancellation_is_not_reported_as_timeout(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with (
            stdio_client(_params(tmp_path)) as (reader, writer),
            ClientSession(reader, writer) as client,
        ):
            await client.initialize()
            pending = asyncio.create_task(
                client.call_tool("browser_navigate", {"delay": "cancel"})
            )
            await asyncio.sleep(0.05)
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            await asyncio.sleep(0.1)

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["cancellations"] == 0
    assert report["client_disconnections"] == 1
    assert report["observed_timeouts"] == 0


def test_downstream_process_termination_is_distinct_from_timeout(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        async with (
            stdio_client(_params(tmp_path)) as (reader, writer),
            ClientSession(
                reader, writer, read_timeout_seconds=timedelta(seconds=3)
            ) as client,
        ):
            await client.initialize()
            with pytest.raises(McpError):
                await client.call_tool("browser_crash", {})

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["rejected_or_failed_results"] == 1
    assert report["downstream_terminations"] == 1
    assert report["observed_timeouts"] == 0


def test_explicit_cancellation_notification_is_counted_separately(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            str(PROXY),
            "--log",
            str(tmp_path / "browser-accounting.jsonl"),
            "--",
            sys.executable,
            "-c",
            "import sys; sys.stdin.buffer.read()",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        assert process.stdin is not None
        messages = [
            {
                "jsonrpc": "2.0",
                "id": "cancel-id",
                "method": "tools/call",
                "params": {"name": "browser_navigate", "arguments": {}},
            },
            {
                "jsonrpc": "2.0",
                "method": "notifications/cancelled",
                "params": {"requestId": "cancel-id"},
            },
        ]
        output, _ = await process.communicate(
            b"".join(json.dumps(message).encode() + b"\n" for message in messages)
        )
        assert output == b""
        assert process.returncode == 0

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["cancellations"] == 1
    assert report["client_disconnections"] == 0
    assert report["observed_timeouts"] == 0


def test_malformed_payload_is_forwarded_byte_for_byte_without_logging(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        child = tmp_path / "echo_child.py"
        child.write_text(
            "import sys\nline = sys.stdin.buffer.readline()\nsys.stdout.buffer.write(line)\nsys.stdout.flush()\n",
            encoding="utf-8",
        )
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            str(PROXY),
            "--log",
            str(tmp_path / "browser-accounting.jsonl"),
            "--",
            sys.executable,
            str(child),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        malformed = f"NOT_JSON {SENSITIVE}\n".encode()
        output, _ = await process.communicate(malformed)
        assert output == malformed

    asyncio.run(exercise())
    path = tmp_path / "browser-accounting.jsonl"
    assert SENSITIVE not in path.read_text(encoding="utf-8")
    report = reconcile(path)
    assert report["total_observed_physical_calls"] == 0
    assert report["measurement_status"] == "valid"


def test_overlapping_reused_request_ids_remain_unresolved(tmp_path: Path) -> None:
    async def exercise() -> None:
        child = tmp_path / "response_child.py"
        child.write_text(
            "import json, sys\n"
            "requests = [json.loads(sys.stdin.buffer.readline()) for _ in range(2)]\n"
            "for request in requests:\n"
            "    response = {'jsonrpc': '2.0', 'id': request['id'], 'result': {}}\n"
            "    sys.stdout.buffer.write(json.dumps(response).encode() + b'\\n')\n"
            "sys.stdout.flush()\n",
            encoding="utf-8",
        )
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            str(PROXY),
            "--log",
            str(tmp_path / "browser-accounting.jsonl"),
            "--",
            sys.executable,
            str(child),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        request = {
            "jsonrpc": "2.0",
            "id": "reused",
            "method": "tools/call",
            "params": {"name": "browser_navigate", "arguments": {}},
        }
        assert process.stdin is not None and process.stdout is not None
        process.stdin.write(
            (json.dumps(request) + "\n" + json.dumps(request) + "\n").encode()
        )
        await process.stdin.drain()
        responses = [await process.stdout.readline(), await process.stdout.readline()]
        assert all(b'"id": "reused"' in response for response in responses)
        process.stdin.close()
        await process.wait()

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["total_observed_physical_calls"] == 2
    assert report["unresolved_completions"] == 2
    assert report["measurement_status"] == "incomplete_or_invalid"


def test_duplicate_event_identity_invalidates_reconciliation(tmp_path: Path) -> None:
    log = tmp_path / "duplicate.jsonl"
    header = {"event_type": "session", "schema_version": "1", "session_id": "fixture"}
    invocation = {
        "event_type": "invocation",
        "event_id": "duplicate",
        "tool_name": "browser_navigate",
    }
    log.write_text(
        "\n".join(json.dumps(item) for item in (header, invocation, invocation)) + "\n",
        encoding="utf-8",
    )
    result = reconcile(log)
    assert result["duplicate_event_identities"] == 1
    assert result["measurement_status"] == "incomplete_or_invalid"


def test_downstream_exit_terminates_proxy_while_upstream_is_idle(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            str(PROXY),
            "--log",
            str(tmp_path / "browser-accounting.jsonl"),
            "--",
            sys.executable,
            "-c",
            "pass",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await asyncio.wait_for(process.wait(), timeout=2)
        assert process.returncode == 0

    asyncio.run(exercise())
    report = reconcile(tmp_path / "browser-accounting.jsonl")
    assert report["total_observed_physical_calls"] == 0
    assert report["measurement_status"] == "valid"


def test_large_downstream_response_is_forwarded_without_line_limit(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        child = tmp_path / "large_response_child.py"
        child.write_text(
            "import json, sys\n"
            "request = json.loads(sys.stdin.buffer.readline())\n"
            "response = {'jsonrpc': '2.0', 'id': request['id'], 'result': "
            "{'content': [{'type': 'text', 'text': 'L' * 100_000}], 'isError': False}}\n"
            "sys.stdout.buffer.write(json.dumps(response, separators=(',', ':')).encode() + b'\\n')\n"
            "sys.stdout.flush()\n",
            encoding="utf-8",
        )
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            str(PROXY),
            "--log",
            str(tmp_path / "browser-accounting.jsonl"),
            "--",
            sys.executable,
            str(child),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        assert process.stdin is not None and process.stdout is not None
        request = {
            "jsonrpc": "2.0",
            "id": "large-response",
            "method": "tools/call",
            "params": {"name": "browser_navigate", "arguments": {}},
        }
        process.stdin.write(json.dumps(request).encode() + b"\n")
        await process.stdin.drain()
        response = bytearray()
        while b"\n" not in response:
            chunk = await process.stdout.read(32768)
            assert chunk
            response.extend(chunk)
        expected_result = {
            "jsonrpc": "2.0",
            "id": "large-response",
            "result": {
                "content": [{"type": "text", "text": "L" * 100_000}],
                "isError": False,
            },
        }
        expected = json.dumps(expected_result, separators=(",", ":")).encode() + b"\n"
        assert bytes(response) == expected
        process.stdin.close()
        await process.wait()
        assert process.returncode == 0

    asyncio.run(exercise())
    path = tmp_path / "browser-accounting.jsonl"
    report = reconcile(path)
    assert report["total_observed_physical_calls"] == 1
    assert report["successful_results"] == 1
    assert report["measurement_status"] == "valid"
    assert "L" * 100_000 not in path.read_text(encoding="utf-8")
