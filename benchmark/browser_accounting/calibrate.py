"""Run paired fictional STDIO journeys with and without the accounting proxy."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import statistics
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError

from benchmark.browser_accounting.reconcile import reconcile

ROOT = Path(__file__).resolve().parents[2]
PROXY = Path(__file__).with_name("proxy.py")
FIXTURE = Path(__file__).with_name("fixture_server.py")


async def journey(log_path: Path | None) -> tuple[int, str, list[tuple[str, Any]]]:
    if log_path is None:
        params = StdioServerParameters(command=sys.executable, args=[str(FIXTURE)])
    else:
        params = StdioServerParameters(
            command=sys.executable,
            args=[
                str(PROXY),
                "--log",
                str(log_path),
                "--timeout-error-code",
                "-32001",
                "--",
                sys.executable,
                str(FIXTURE),
            ],
        )
    started = time.perf_counter_ns()
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(
            reader, writer, read_timeout_seconds=timedelta(seconds=10)
        ) as client,
    ):
        await client.initialize()
        tools = (await client.list_tools()).tools
        schema = json.dumps(
            [tool.model_dump(mode="json", exclude_none=True) for tool in tools],
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
        )
        signatures: list[tuple[str, Any]] = []
        for name in (
            "browser_navigate",
            "browser_click",
            "browser_navigate",
            "browser_timeout",
        ):
            try:
                result = await client.call_tool(name, {"marker": "synthetic"})
            except McpError as error:
                signatures.append((name, {"json_rpc_error_code": error.error.code}))
            else:
                signatures.append(
                    (
                        name,
                        {
                            "is_error": result.isError,
                            "content_types": [item.type for item in result.content],
                            "structured_content": result.structuredContent,
                        },
                    )
                )
    return (
        time.perf_counter_ns() - started,
        hashlib.sha256(schema.encode()).hexdigest(),
        signatures,
    )


async def run(output: Path, repetitions: int) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(
        prefix="browser-accounting-calibration-"
    ) as temp_dir:
        for index in range(repetitions):
            log_path = Path(temp_dir) / f"calibration-{index + 1:02d}.jsonl"
            control_first = index % 2 == 0
            runs: dict[str, tuple[int, str, list[tuple[str, Any]]]] = {}
            order = ("control", "proxy") if control_first else ("proxy", "control")
            for arm in order:
                runs[arm] = await journey(log_path if arm == "proxy" else None)
            control = runs["control"]
            proxied = runs["proxy"]
            if control[1:] != proxied[1:]:
                raise RuntimeError("synthetic protocol or result equivalence failed")
            accounting = reconcile(log_path)
            if (
                accounting["total_observed_physical_calls"] != 4
                or not accounting["measurement_complete"]
            ):
                raise RuntimeError(
                    "proxy accounting did not reconcile to four complete physical calls"
                )
            rows.append(
                {
                    "repetition": index + 1,
                    "order": list(order),
                    "control_elapsed_ns": control[0],
                    "proxy_elapsed_ns": proxied[0],
                    "paired_difference_ns": proxied[0] - control[0],
                    "physical_calls_each": 4,
                    "response_and_schema_equivalent": True,
                    "accounting_reconciliation": accounting,
                    "accounting_artifact_bytes": log_path.stat().st_size,
                }
            )
    differences = [row["paired_difference_ns"] for row in rows]
    return {
        "schema_version": "1",
        "fixture": "fictional MCP STDIO SDK fixture; not browser performance",
        "repetitions": repetitions,
        "physical_calls_per_arm_per_repetition": 4,
        "tool_schemas_equivalent": True,
        "successful_and_error_results_equivalent": True,
        "proxy_accounting_complete": True,
        "process_cleanup": "stdio SDK transports exited through context managers",
        "paired_differences_ns": differences,
        "paired_difference_median_ns": int(statistics.median(differences)),
        "paired_difference_mean_ns": int(statistics.mean(differences)),
        "artifact_bytes": [row["accounting_artifact_bytes"] for row in rows],
        "rows": rows,
        "limitations": [
            "Synthetic fixture results do not estimate actual browser or production overhead.",
            "No concurrent host load or Codex Desktop execution was measured.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--repetitions", type=int, default=10)
    args = parser.parse_args()
    if args.repetitions < 2:
        parser.error("at least two paired repetitions are required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = asyncio.run(run(args.output, args.repetitions))
    args.output.write_text(
        json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
