import asyncio
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server

ROOT = Path(__file__).resolve().parents[2]
WRITES = {
    "create_test_session",
    "update_session_context",
    "manage_investigation",
    "record_test_result",
    "record_finding",
    "manage_session_status",
}
READS = {
    "get_test_session",
    "get_exploration_coverage",
    "suggest_next_investigation",
    "get_session_checkpoint",
    "generate_session_report",
}


def test_session_tool_contracts_and_safe_errors(tmp_path: Path) -> None:
    server = create_server(
        ServerConfig(
            root=ROOT / "knowledge",
            index=tmp_path / "derived.db",
            session_store=tmp_path / "sessions.db",
        )
    )
    setup = json.loads((ROOT / "examples/sessions/helpdesk.json").read_text())

    async def exercise() -> None:
        async with create_connected_server_and_client_session(server) as client:
            tools = {item.name: item for item in (await client.list_tools()).tools}
            assert len(tools) == 22
            assert {"delete_session", "import_session", "export_session"}.isdisjoint(
                tools
            )
            for name in WRITES | READS:
                annotation = tools[name].annotations
                assert annotation and annotation.readOnlyHint == (name in READS)
                assert (
                    annotation.idempotentHint is True
                    and annotation.destructiveHint is False
                )

            async def call(name: str, **arguments: object) -> dict:
                Draft202012Validator(tools[name].inputSchema).validate(arguments)
                result = await client.call_tool(name, arguments)
                assert not result.isError, result.content
                assert result.structuredContent is not None
                output_schema = tools[name].outputSchema
                assert output_schema is not None
                Draft202012Validator(output_schema).validate(result.structuredContent)
                return result.structuredContent

            first = await call(
                "create_test_session", session=setup, request_id="create"
            )
            key = first["session_id"]
            assert (
                await call("create_test_session", session=setup, request_id="create")
                == first
            )
            assert (await call("get_test_session", session_id=key))[
                "status"
            ] == "created"
            activation = {
                "expected_revision": 1,
                "request_id": "activate",
                "status": "active",
                "rationale": "Start fixture QA.",
            }
            await call("manage_session_status", session_id=key, change=activation)
            checkpoint = await call(
                "get_session_checkpoint", session_id=key, known_revision=1
            )
            assert checkpoint["stale"] and checkpoint["catalog_state"] == "matched"
            assert (await call("suggest_next_investigation", session_id=key))["result"]
            coverage = await call("get_exploration_coverage", session_id=key)
            opportunity = coverage["opportunities"][0]["id"]

            context = {
                "summary": "Fictional form is available.",
                "questions": ["Is refresh immediate?"],
            }
            await call(
                "update_session_context",
                session_id=key,
                change={
                    "expected_revision": 2,
                    "request_id": "context",
                    "context": context,
                },
            )
            record = await call(
                "manage_investigation",
                session_id=key,
                change={
                    "expected_revision": 3,
                    "request_id": "register",
                    "action": "register",
                    "investigation": {
                        "opportunity_id": opportunity,
                        "hypothesis": "A synthetic value may return after reopening.",
                    },
                },
            )
            iid = record["entity_id"]
            await call(
                "manage_investigation",
                session_id=key,
                change={
                    "expected_revision": 4,
                    "request_id": "start",
                    "action": "progress",
                    "investigation_id": iid,
                    "status": "in_progress",
                    "rationale": "Begin the scoped check.",
                },
            )
            await call(
                "record_test_result",
                session_id=key,
                result={
                    "expected_revision": 5,
                    "request_id": "result",
                    "investigation_id": iid,
                    "outcome": "suspected_defect",
                    "observations": [
                        "The supplied snapshot shows an unexpected value."
                    ],
                },
            )
            await call(
                "record_finding",
                session_id=key,
                finding={
                    "expected_revision": 6,
                    "request_id": "finding",
                    "investigation_id": iid,
                    "report": {
                        "title": "Suspected synthetic value mismatch",
                        "classification": "suspected_defect",
                        "actual_behavior": "The supplied fixture showed its old value.",
                        "confidence": "low",
                        "confidence_rationale": "The required oracle is unavailable.",
                    },
                },
            )
            report = await call(
                "generate_session_report", session_id=key, detail="detailed", limit=1
            )
            assert (
                report["findings"][0]["report"]["classification"] == "suspected_defect"
            )
            assert report["has_more"]
            for name, args, code in (
                (
                    "manage_session_status",
                    {
                        "session_id": key,
                        "change": {**activation, "request_id": "stale"},
                    },
                    "revision_conflict",
                ),
                (
                    "update_session_context",
                    {
                        "session_id": key,
                        "change": {
                            "expected_revision": 7,
                            "request_id": "privacy",
                            "context": {"summary": "Cookie: private-marker"},
                        },
                    },
                    "invalid_arguments",
                ),
                (
                    "get_test_session",
                    {"session_id": "SES-" + "0" * 32},
                    "session_not_found",
                ),
                (
                    "get_session_checkpoint",
                    {"session_id": key, "known_revision": 20},
                    "future_revision",
                ),
                (
                    "generate_session_report",
                    {"session_id": key, "limit": 21},
                    "invalid_arguments",
                ),
            ):
                result = await client.call_tool(name, args)
                assert result.isError and code in str(result.content)
                assert "private-marker" not in str(result.content)

    asyncio.run(exercise())
