"""Compare in-process MCP SDK latency with dispatch telemetry on and off."""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server

ROOT = Path(__file__).resolve().parents[1]


async def measure(enabled: bool, calls: int) -> tuple[float, int]:
    with tempfile.TemporaryDirectory(prefix="bugatlas-telemetry-overhead-") as temp:
        directory = Path(temp)
        server = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=directory / "index.sqlite3",
                session_store=directory / "sessions.sqlite3",
                telemetry_store=directory / "telemetry.sqlite3",
            )
        )
        if not enabled:
            server.telemetry = None
        async with create_connected_server_and_client_session(
            server, read_timeout_seconds=timedelta(seconds=30)
        ) as client:
            assert isinstance(client, ClientSession)
            elapsed: list[float] = []
            response_size: int | None = None
            for _ in range(calls):
                started = time.perf_counter()
                result = await client.call_tool("get_catalog_info", {})
                elapsed.append((time.perf_counter() - started) * 1000)
                if result.isError:
                    raise RuntimeError("Synthetic catalog call unexpectedly failed.")
                serialized = json.dumps(
                    result.structuredContent,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
                size = len(serialized)
                if response_size is not None and size != response_size:
                    raise RuntimeError("Equivalent catalog response size changed.")
                response_size = size
            assert response_size is not None
            return statistics.median(elapsed), response_size


async def run(repetitions: int, calls: int) -> dict[str, Any]:
    samples: dict[str, list[float]] = {"disabled": [], "enabled": []}
    paired_differences: list[float] = []
    paired_percentages: list[float] = []
    sizes: set[int] = set()
    for index in range(repetitions):
        order = (False, True) if index % 2 == 0 else (True, False)
        repetition: dict[str, float] = {}
        for enabled in order:
            latency, size = await measure(enabled, calls)
            mode = "enabled" if enabled else "disabled"
            samples[mode].append(latency)
            repetition[mode] = latency
            sizes.add(size)
        difference = repetition["enabled"] - repetition["disabled"]
        paired_differences.append(difference)
        if repetition["disabled"]:
            paired_percentages.append(difference / repetition["disabled"] * 100)
    if len(sizes) != 1:
        raise RuntimeError("Telemetry changed the returned synthetic payload.")
    disabled = statistics.median(samples["disabled"])
    enabled_median = statistics.median(samples["enabled"])
    return {
        "method": "official Python MCP SDK in-memory client/server; get_catalog_info",
        "calls_per_fresh_store": calls,
        "paired_repetitions": repetitions,
        "telemetry_disabled_median_ms_per_call": round(disabled, 4),
        "telemetry_enabled_median_ms_per_call": round(enabled_median, 4),
        "paired_median_difference_ms_per_call": round(
            statistics.median(paired_differences), 4
        ),
        "paired_median_difference_percent": round(
            statistics.median(paired_percentages), 2
        )
        if paired_percentages
        else None,
        "disabled_sample_range_ms_per_call": [
            round(min(samples["disabled"]), 4),
            round(max(samples["disabled"]), 4),
        ],
        "enabled_sample_range_ms_per_call": [
            round(min(samples["enabled"]), 4),
            round(max(samples["enabled"]), 4),
        ],
        "structured_content_bytes": next(iter(sizes)),
        "interpretation": "Synthetic local timing; isolates neither STDIO transport nor production host scheduling.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--calls", type=int, default=20)
    args = parser.parse_args()
    if args.repetitions < 2 or not 1 <= args.calls <= 500:
        parser.error("Use at least two repetitions and 1–500 calls per store.")
    print(json.dumps(asyncio.run(run(args.repetitions, args.calls)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
