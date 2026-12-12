"""Privacy-minimized transparent MCP STDIO accounting proxy.

This module is benchmark tooling and is intentionally not part of the BugAtlas
runtime package. MCP bytes are forwarded unchanged; accounting is a side record.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import sys
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SAFE_TOOLS = frozenset(
    {
        "browser_navigate",
        "browser_navigate_back",
        "browser_click",
        "browser_type",
        "browser_fill_form",
        "browser_select_option",
        "browser_press_key",
        "browser_wait_for",
        "browser_drag",
        "browser_hover",
        "browser_file_upload",
        "browser_tabs",
        "browser_close",
        "browser_resize",
        "browser_run_code",
        "browser_console_messages",
        "browser_network_requests",
        "browser_snapshot",
        "browser_take_screenshot",
    }
)


# Time a child that closed its pipes is given to exit on its own before termination.
CHILD_EXIT_GRACE_SECONDS = 5.0


def _safe_tool(value: object) -> str:
    if isinstance(value, str) and value in SAFE_TOOLS:
        return value
    return "unrecognized"


class AccountingLog:
    def __init__(self, path: Path, timeout_error_code: int | None = None) -> None:
        self.path = path
        self.salt = secrets.token_bytes(32)
        self.failed = False
        self.failure_marker = path.with_name(path.name + ".invalid")
        self._append(
            {
                "event_type": "session",
                "schema_version": "1",
                "session_id": uuid.uuid4().hex,
                "started_at": datetime.now(UTC).isoformat(),
                "timeout_error_code": timeout_error_code,
            }
        )

    def _append(self, record: dict[str, Any]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            line = json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n"
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(line)
                stream.flush()
                os.fsync(stream.fileno())
        except OSError:
            self.failed = True
            try:
                self.failure_marker.write_text(
                    "accounting persistence failure\n", encoding="ascii"
                )
            except OSError:
                pass
            # Fixed diagnostic only; never echo paths, exceptions, or MCP payloads.
            print("accounting persistence failure", file=sys.stderr, flush=True)

    def correlation(self, request_id: object) -> str:
        try:
            raw = json.dumps(request_id, ensure_ascii=True, separators=(",", ":"))
        except (TypeError, ValueError):
            raw = "unsupported"
        return hashlib.sha256(self.salt + raw.encode("utf-8", "replace")).hexdigest()[
            :24
        ]

    def invocation(self, tool: object, request_id: object) -> tuple[str, int]:
        event_id = uuid.uuid4().hex
        now_ns = time.monotonic_ns()
        self._append(
            {
                "event_type": "invocation",
                "event_id": event_id,
                "tool_name": _safe_tool(tool),
                "request_correlation": self.correlation(request_id),
                "retry_intent": "unknown",
                "timestamp": datetime.now(UTC).isoformat(),
                "forwarding_status": "pending",
                "completion_status": "unresolved",
                "measurement_availability": "available",
            }
        )
        return event_id, now_ns

    def completion(
        self, event_id: str, started_ns: int, status: str, failure: str | None = None
    ) -> None:
        record: dict[str, Any] = {
            "event_type": "completion",
            "event_id": event_id,
            "elapsed_ns": max(0, time.monotonic_ns() - started_ns),
            "completion_status": status,
        }
        if failure:
            record["failure_category"] = failure
        self._append(record)

    def forwarded(self, event_id: str) -> None:
        self._append(
            {
                "event_type": "forwarding",
                "event_id": event_id,
                "forwarding_status": "forwarded",
            }
        )


class Proxy:
    def __init__(
        self, command: list[str], log_path: Path, timeout_error_code: int | None = None
    ) -> None:
        self.command = command
        self.log = AccountingLog(log_path, timeout_error_code)
        self.timeout_error_code = timeout_error_code
        self.pending: dict[str, deque[tuple[str, int]]] = defaultdict(deque)
        self.ambiguous_ids: set[str] = set()
        self.child: asyncio.subprocess.Process | None = None
        self.upstream_lines: asyncio.Queue[bytes | None] | None = None

    @staticmethod
    def _request_key(value: object) -> str:
        return json.dumps(
            value, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        )

    async def _write_downstream(self, raw: bytes) -> None:
        assert self.child is not None and self.child.stdin is not None
        self.child.stdin.write(raw)
        await self.child.stdin.drain()

    async def _upstream_to_downstream(self) -> None:
        while True:
            assert self.upstream_lines is not None
            raw = await self.upstream_lines.get()
            if not raw:
                break
            try:
                message = json.loads(raw)
            except (json.JSONDecodeError, UnicodeDecodeError):
                await self._write_downstream(raw)
                continue
            messages = message if isinstance(message, list) else [message]
            events: list[tuple[str, int, object]] = []
            for item in messages:
                if not isinstance(item, dict):
                    continue
                method = item.get("method")
                if method == "notifications/cancelled":
                    params = item.get("params")
                    request_id = (
                        params.get("requestId") if isinstance(params, dict) else None
                    )
                    queue = self.pending.get(self._request_key(request_id))
                    if queue and len(queue) == 1:
                        event_id, started = queue.popleft()
                        self.log.completion(
                            event_id, started, "cancelled", "client_cancelled"
                        )
                if method == "tools/call" and "id" in item:
                    params = item.get("params")
                    tool = params.get("name") if isinstance(params, dict) else None
                    event_id, started = self.log.invocation(tool, item.get("id"))
                    key = self._request_key(item.get("id"))
                    self.pending[key].append((event_id, started))
                    if len(self.pending[key]) > 1:
                        self.ambiguous_ids.add(key)
                    events.append((event_id, started, item.get("id")))
            try:
                await self._write_downstream(raw)
                for event_id, _, _ in events:
                    self.log.forwarded(event_id)
            except (BrokenPipeError, ConnectionError, OSError):
                for event_id, started, request_id in events:
                    self.log.completion(
                        event_id, started, "transport_failure", "downstream_transport"
                    )
                    queue = self.pending[self._request_key(request_id)]
                    try:
                        queue.remove((event_id, started))
                    except ValueError:
                        pass
                return
        # EOF from the client is an observed disconnect. Unfinished starts remain
        # in the log if the process is interrupted before this marker is appended.
        for queue in self.pending.values():
            for event_id, started in queue:
                self.log.completion(
                    event_id, started, "client_disconnected", "upstream_eof"
                )
        self.pending.clear()
        if self.child is not None and self.child.stdin is not None:
            self.child.stdin.close()

    def _observe_downstream_line(self, raw: bytes) -> None:
        try:
            message = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            message = None
        if not (
            isinstance(message, dict)
            and "id" in message
            and ("result" in message or "error" in message)
        ):
            return
        key = self._request_key(message["id"])
        queue = self.pending.get(key)
        # Reused IDs with overlapping requests cannot be correlated safely.
        if queue and key in self.ambiguous_ids:
            for event_id, started in queue:
                self.log.completion(
                    event_id, started, "unresolved", "duplicate_request_id_ambiguous"
                )
            queue.clear()
            self.ambiguous_ids.remove(key)
        elif queue and len(queue) == 1:
            event_id, started = queue.popleft()
            if "error" in message:
                error = message.get("error")
                code = error.get("code") if isinstance(error, dict) else None
                if code == -32800:
                    status, failure = "cancelled", "downstream_cancelled"
                elif (
                    self.timeout_error_code is not None
                    and code == self.timeout_error_code
                ):
                    status, failure = "observed_timeout", "downstream_timeout_error"
                elif code == -32601:
                    status, failure = "rejected", "unknown_method"
                elif code == -32602:
                    status, failure = "rejected", "invalid_request"
                else:
                    status, failure = "json_rpc_error", "downstream_json_rpc_error"
            else:
                result = message.get("result")
                if isinstance(result, dict) and result.get("isError") is True:
                    status, failure = "tool_error", "tool_result_error"
                else:
                    status, failure = "success", None
            self.log.completion(event_id, started, status, failure)

    @staticmethod
    def _write_upstream(raw: bytes) -> None:
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()

    async def _downstream_to_upstream(self) -> None:
        assert self.child is not None and self.child.stdout is not None
        pending = bytearray()
        while chunk := await self.child.stdout.read(65536):
            pending.extend(chunk)
            while (newline := pending.find(b"\n")) >= 0:
                raw = bytes(pending[: newline + 1])
                del pending[: newline + 1]
                self._observe_downstream_line(raw)
                self._write_upstream(raw)
        if pending:
            raw = bytes(pending)
            self._observe_downstream_line(raw)
            self._write_upstream(raw)
        # A response never seen is not presumed to have timed out.
        for key, queue in self.pending.items():
            for event_id, started in queue:
                if key in self.ambiguous_ids:
                    self.log.completion(
                        event_id,
                        started,
                        "unresolved",
                        "duplicate_request_id_ambiguous",
                    )
                else:
                    self.log.completion(
                        event_id, started, "downstream_terminated", "downstream_eof"
                    )
        self.pending.clear()

    async def run(self) -> int:
        loop = asyncio.get_running_loop()
        upstream_lines: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.upstream_lines = upstream_lines

        def read_upstream() -> None:
            pending = bytearray()
            while chunk := os.read(sys.stdin.fileno(), 4096):
                pending.extend(chunk)
                while (newline := pending.find(b"\n")) >= 0:
                    line = bytes(pending[: newline + 1])
                    del pending[: newline + 1]
                    loop.call_soon_threadsafe(upstream_lines.put_nowait, line)
            if pending:
                loop.call_soon_threadsafe(upstream_lines.put_nowait, bytes(pending))
            loop.call_soon_threadsafe(upstream_lines.put_nowait, None)

        threading.Thread(
            target=read_upstream, name="mcp-stdio-reader", daemon=True
        ).start()
        self.child = await asyncio.create_subprocess_exec(
            *self.command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        upstream = asyncio.create_task(self._upstream_to_downstream())
        downstream = asyncio.create_task(self._downstream_to_upstream())
        done, _ = await asyncio.wait(
            {upstream, downstream}, return_when=asyncio.FIRST_COMPLETED
        )
        if upstream in done:
            # Upstream EOF closes child stdin. Let a conforming STDIO server finish
            # its ordinary shutdown and drain its last protocol output.
            await downstream
        else:
            # The downstream process ended first; stop reading the client pipe.
            upstream.cancel()
        await asyncio.gather(upstream, downstream, return_exceptions=True)
        if self.child.returncode is None:
            # Both pipes can close before the event loop has observed the exit
            # (notably on Windows). Give a child that is already finishing time to
            # report its real status; terminating it would replace that status
            # with the platform's termination code.
            try:
                await asyncio.wait_for(
                    self.child.wait(), timeout=CHILD_EXIT_GRACE_SECONDS
                )
            except TimeoutError:
                self.child.terminate()
        await self.child.wait()
        return 2 if self.log.failed else int(self.child.returncode or 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--log", required=True, type=Path, help="private JSONL accounting output"
    )
    parser.add_argument(
        "--timeout-error-code",
        type=int,
        help="explicit downstream JSON-RPC error code meaning timeout in this controlled harness",
    )
    parser.add_argument(
        "--", dest="separator", action="store_true", help=argparse.SUPPRESS
    )
    parser.add_argument(
        "command", nargs=argparse.REMAINDER, help="downstream command and arguments"
    )
    args = parser.parse_args()
    command = (
        args.command[1:] if args.command and args.command[0] == "--" else args.command
    )
    if not command:
        parser.error("a downstream command is required after --")
    try:
        return asyncio.run(Proxy(command, args.log, args.timeout_error_code).run())
    except (OSError, ValueError):
        print("proxy startup failure", file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
