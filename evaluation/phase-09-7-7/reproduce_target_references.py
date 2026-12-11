"""Before/after SDK reproduction of the Phase 09.7.7 target-reference failure.

Usage: python reproduce_target_references.py <checkout-root>

Runs a fictional three-target session over an MCP SDK STDIO client and prints a
JSON summary. It needs only the MCP Python SDK and the checkout's dependencies.
"""

import asyncio
import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
SCOPE = {
    "environment": "Fictional shipment fixture",
    "statement": "Functional exploration of the fictional shipment ledger. Do not delete or export records.",
    "restriction_resolution": "represented_by_structured_scope",
    "excluded_operations": ["delete", "export"],
    "targets": [
        {
            "label": "Shipment ledger",
            "components": ["data_table"],
            "operations": ["search", "filter", "sort"],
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
        },
    ],
}


def observation(target):
    return {
        "kind": "feature",
        "capability_status": "observed",
        "subject": "Status filter narrows the visible shipments",
        "target": target,
        "component": "data_table",
        "operation": "filter",
    }


async def run(root: Path) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="bugatlas-0977-repro-") as directory:
        data = Path(directory)
        params = StdioServerParameters(
            command=sys.executable,
            cwd=str(root),
            env={"PYTHONPATH": str(root / "src")},
            args=[
                *("-c", BOOT, "mcp", "serve"),
                *("--root", str(root / "knowledge")),
                *("--index", str(data / "knowledge.sqlite3")),
                *("--session-store", str(data / "sessions.sqlite3")),
                *("--telemetry-store", str(data / "telemetry.sqlite3")),
            ],
        )
        summary: dict[str, object] = {}
        async with (
            stdio_client(params) as (read, write),
            ClientSession(
                read, write, read_timeout_seconds=timedelta(seconds=60)
            ) as mcp,
        ):
            await mcp.initialize()

            async def call(name, request):
                result = await mcp.call_tool(name, {"request": request})
                if result.isError:
                    return False, json.loads(result.content[0].text)
                return True, result.structuredContent

            ok, start = await call(
                "start_exploration",
                {
                    "objective": "Explore the fictional shipment ledger",
                    "request_id": "repro-start",
                    "scope": SCOPE,
                },
            )
            assert ok, start
            session_id = start["session_id"]
            summary["start_returns_targets"] = "targets" in start
            ok, plan = await call(
                "explore_next",
                {
                    "session_id": session_id,
                    "response_profile": "compact",
                    "register_candidates": False,
                },
            )
            ledger_id = plan["authorization_scope"]["targets"][0]["id"]
            revision = plan["revision"]
            attempts = {
                "canonical_id": ledger_id,
                "exact_label": "Shipment ledger",
                "normalized_label": "shipment ledger",
                "component_name": "data_table",
            }
            for name, target in attempts.items():
                ok, result = await call(
                    "explore_next",
                    {
                        "session_id": session_id,
                        "expected_revision": revision,
                        "request_id": f"repro-{name.replace('_', '-')}",
                        "observations": {"observations": [observation(target)]},
                    },
                )
                summary[name] = (
                    "accepted"
                    if ok
                    else result.get("code", result["details"][0]["code"])
                )
                if ok:
                    revision = result["revision"]
            ok, result = await call(
                "explore_next",
                {
                    "session_id": session_id,
                    "expected_revision": revision,
                    "request_id": "repro-array",
                    "observations": [observation("Shipment ledger")],
                },
            )
            summary["array_shorthand"] = (
                "accepted"
                if ok
                else f"{result['details'][0]['code']} (expected: {result['details'][0]['expected']})"
            )
            ok, result = await call(
                "explore_next",
                {"session_id": session_id, "request_id": "repro-planning"},
            )
            summary["planning_only_request_id"] = (
                "accepted" if ok else result.get("code", result["details"][0]["code"])
            )
        return summary


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run(Path(sys.argv[1]).resolve())), indent=2))
