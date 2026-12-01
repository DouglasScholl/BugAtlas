"""Exercise a fictional session using two separate official SDK STDIO clients."""

import argparse
import asyncio
import json
import platform
import sqlite3
import sys
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def connect(directory: Path):
    executable = Path(sys.executable).parent / (
        "bugatlas.exe" if sys.platform == "win32" else "bugatlas"
    )
    parameters = StdioServerParameters(
        command=str(executable),
        cwd=str(directory),
        args=[
            "mcp",
            "serve",
            "--root",
            str(ROOT / "knowledge"),
            "--index",
            str(directory / "derived.db"),
            "--session-store",
            str(directory / "sessions.db"),
        ],
    )
    async with (
        stdio_client(parameters) as (reader, writer),
        ClientSession(
            reader, writer, read_timeout_seconds=timedelta(seconds=20)
        ) as session,
    ):
        hello = await session.initialize()
        yield session, hello


async def demonstrate(directory: Path) -> dict:
    timings = []
    setup = json.loads(
        (ROOT / "examples/sessions/helpdesk.json").read_text(encoding="utf-8")
    )
    receipt: dict = {}

    async def call(client: ClientSession, name: str, arguments: dict) -> dict:
        response = await client.call_tool(name, arguments)
        assert not response.isError, response.content
        assert response.structuredContent is not None
        return response.structuredContent

    async def read(client: ClientSession, name: str, **extra: object) -> dict:
        return await call(client, name, {"session_id": receipt["session_id"], **extra})

    async def write(
        client: ClientSession, name: str, field: str, request: str, **changes: object
    ) -> dict:
        nonlocal receipt
        start = perf_counter()
        receipt = await read(
            client,
            name,
            **{
                field: {
                    "request_id": request,
                    "expected_revision": receipt["revision"],
                    **changes,
                }
            },
        )
        timings.append((perf_counter() - start) * 1000)
        return receipt

    async with connect(directory) as (client, first_hello):
        start = perf_counter()
        receipt = await call(
            client,
            "create_test_session",
            {"session": setup, "request_id": "demo-create"},
        )
        create_ms = (perf_counter() - start) * 1000
        await write(
            client,
            "manage_session_status",
            "change",
            "demo-active",
            status="active",
            rationale="Begin controlled fixture QA.",
        )
        first = await read(client, "get_exploration_coverage")
        samples = []
        for _ in range(5):
            start = perf_counter()
            recommendations = await read(client, "suggest_next_investigation")
            samples.append((perf_counter() - start) * 1000)
            assert recommendations["result"]
        specification = {
            "opportunity_id": first["opportunities"][0]["id"],
            "hypothesis": "A changed title may revert after reopening a saved fixture.",
            "oracle": "The successful Save retains the edited title.",
            "oracle_source": "Fictional Helpdesk Save contract",
            "preconditions": ["One dedicated synthetic record."],
            "cost": "low",
        }
        registered = await write(
            client,
            "manage_investigation",
            "change",
            "demo-register",
            action="register",
            investigation=specification,
        )
        investigation = registered["entity_id"]
        await write(
            client,
            "manage_investigation",
            "change",
            "demo-start",
            action="progress",
            investigation_id=investigation,
            status="in_progress",
            rationale="Started the synthetic comparison.",
        )
        original = await read(client, "get_session_checkpoint")
        await write(
            client,
            "manage_session_status",
            "change",
            "demo-pause",
            status="paused",
            rationale="Handoff between clients.",
        )

    start = perf_counter()
    async with connect(directory) as (client, second_hello):
        read_started = perf_counter()
        recovered = await read(
            client,
            "get_session_checkpoint",
            known_revision=original["session"]["revision"],
        )
        read_ms = (perf_counter() - read_started) * 1000
        recovery_ms = (perf_counter() - start) * 1000
        assert recovered["stale"] and recovered["active"][0]["id"] == investigation
        await write(
            client,
            "manage_session_status",
            "change",
            "demo-resume",
            status="active",
            rationale="Resume from the persisted checkpoint.",
        )
        evidence = [
            {
                "reference": "synthetic-reopen-01",
                "observation": "The fixture showed the prior title after reopen.",
            }
        ]
        await write(
            client,
            "record_test_result",
            "result",
            "demo-result",
            investigation_id=investigation,
            outcome="confirmed_defect",
            observations=["Reopening showed the previous title."],
            evidence=evidence,
            confidence="high",
            interactions=3,
        )
        claim = {
            "title": "A saved synthetic ticket reopens with its prior title",
            "classification": "confirmed_defect",
            "environment": "Fictional Helpdesk staging fixture",
            "steps": [
                "Open the dedicated ticket.",
                "Edit and save the title.",
                "Reopen the same ticket.",
            ],
            "expected_behavior": "The edited title is visible after reopen.",
            "actual_behavior": "The fixture showed its prior title.",
            "oracle_source": "Fictional Helpdesk Save contract",
            "evidence": evidence,
            "reproducibility": "One controlled comparison in the supplied fictional fixture.",
            "confidence": "high",
            "confidence_rationale": "The same record contradicted the supplied contract.",
            "potential_impact": "A user may need to repeat the title edit.",
            "severity": "medium",
            "severity_rationale": "The scope covers the tested field only.",
        }
        finding = await write(
            client,
            "record_finding",
            "finding",
            "demo-finding",
            investigation_id=investigation,
            report=claim,
        )
        evaluated = await read(client, "get_exploration_coverage")
        duplicate = await client.call_tool(
            "manage_investigation",
            {
                "session_id": receipt["session_id"],
                "change": {
                    "action": "register",
                    "expected_revision": receipt["revision"],
                    "request_id": "demo-duplicate",
                    "investigation": specification,
                },
            },
        )
        assert duplicate.isError and "duplicate_investigation" in str(duplicate.content)
        repeat = await write(
            client,
            "manage_investigation",
            "change",
            "demo-repeat",
            action="register",
            investigation={
                **specification,
                "repeat_rationale": "Verify on a second controlled record.",
            },
        )
        await write(
            client,
            "manage_investigation",
            "change",
            "demo-defer-repeat",
            action="progress",
            investigation_id=repeat["entity_id"],
            status="deferred",
            rationale="Carry the controlled repeat into a follow-up plan.",
        )
        await write(
            client,
            "update_session_context",
            "change",
            "demo-discover",
            context={
                "summary": "A separate authorized read view is now known.",
                "surfaces": [
                    {
                        "target": "tickets",
                        "component": "form",
                        "operation": "read",
                        "state": "saved",
                    }
                ],
                "questions": ["Does the read view promise immediate refresh?"],
            },
        )
        expanded = await read(client, "get_exploration_coverage")
        await write(
            client,
            "manage_session_status",
            "change",
            "demo-complete",
            status="completed",
            rationale="The bounded persistence comparison and report are complete.",
        )
        report = await read(
            client, "generate_session_report", detail="detailed", limit=20
        )
        assert report["findings"][0]["id"] == finding["entity_id"]
        assert report["checkpoint"]["session"]["status"] == "completed"
        assert evaluated["applicable_opportunities"]["ratio"] == 1
        assert expanded["applicable_opportunities"]["ratio"] == 0.5

    return {
        "run": "Executed two official SDK STDIO processes with fictional observations",
        "platform": platform.system(),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "protocols": [first_hello.protocolVersion, second_hello.protocolVersion],
        "session_id": receipt["session_id"],
        "original_revision": original["session"]["revision"],
        "recovered_revision": recovered["session"]["revision"],
        "stale_checkpoint": recovered["stale"],
        "recovered_investigations": len(recovered["active"]),
        "final_revision": receipt["revision"],
        "final_status": report["checkpoint"]["session"]["status"],
        "coverage": {
            "initial": first["applicable_opportunities"],
            "evaluated": evaluated["applicable_opportunities"],
            "after_discovery": expanded["applicable_opportunities"],
        },
        "duplicate": {
            "rejected": True,
            "repeat_registered": repeat["entity_id"] != investigation,
        },
        "findings": len(report["findings"]),
        "checkpoint_utf8_bytes": len(
            json.dumps(recovered, ensure_ascii=False, separators=(",", ":")).encode()
        ),
        "latency_ms": {
            "create": round(create_ms, 3),
            "post_creation_write_median": round(median(timings), 3),
            "post_creation_write_samples": len(timings),
            "recommendation_median": round(median(samples), 3),
            "recommendation_samples": len(samples),
            "restart_through_checkpoint": round(recovery_ms, 3),
            "checkpoint_call": round(read_ms, 3),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    with TemporaryDirectory() as temp:
        result = asyncio.run(demonstrate(Path(temp)))
    data = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if options.output:
        options.output.write_text(data, encoding="utf-8")
    else:
        print(data, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
