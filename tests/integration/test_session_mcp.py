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
            assert len(tools) == 26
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

            async def invalid(name: str, arguments: dict) -> dict:
                result = await client.call_tool(name, arguments)
                assert result.isError
                diagnostic = json.loads(result.content[0].text)
                assert diagnostic["error"] == "invalid_arguments"
                assert diagnostic["tool"] == name
                assert diagnostic["retryable"] is True
                assert diagnostic["state_changed"] is False
                assert diagnostic["details"]
                return diagnostic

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
            partial = await call(
                "update_session_context",
                session_id=key,
                change={
                    "expected_revision": 3,
                    "request_id": "partial-context",
                    "context": {"facts": {"feature_dependency": "unknown"}},
                },
            )
            assert partial["revision"] == 4
            assert (await call("get_session_checkpoint", session_id=key))[
                "current_context"
            ]["context"]["surfaces"] == []
            record = await call(
                "manage_investigation",
                session_id=key,
                change={
                    "expected_revision": 4,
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
                    "expected_revision": 5,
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
                    "expected_revision": 6,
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
                    "expected_revision": 7,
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
            for marker in (
                "fictional-key-13",
                "FICTIONAL_KEY",
                "987654321",
                "fictício-🌐",
            ):
                diagnostic = await invalid(
                    "update_session_context",
                    {
                        "session_id": key,
                        "change": {
                            "expected_revision": 8,
                            "request_id": "fictional-key-test",
                            "context": {
                                "facts": {marker: "fictional-invalid-origin"},
                                marker: False,
                            },
                        },
                    },
                )
                assert marker not in json.dumps(diagnostic, ensure_ascii=False)
                assert {d["field"] for d in diagnostic["details"]} == {
                    "change.context.facts.<invalid-key>",
                    "change.context.<invalid-key>",
                }
            missing = await invalid("create_test_session", {})
            assert {item["field"] for item in missing["details"]} == {
                "session",
                "request_id",
            }
            assert {item["expected"] for item in missing["details"]} == {
                "object",
                "string; pattern `^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$`",
            }
            diagnostic = await invalid(
                "update_session_context",
                {
                    "session_id": key,
                    "change": {
                        "expected_revision": 8,
                        "request_id": "nested-invalid",
                        "context": {
                            "surfaces": [{"target": "tickets", "component": "form"}]
                        },
                    },
                },
            )
            assert diagnostic["details"][0]["field"].endswith("surfaces.0.operation")
            assert (await call("get_test_session", session_id=key))["revision"] == 8

    asyncio.run(exercise())


def test_checkpoint_context_round_trip(tmp_path: Path, capsys) -> None:
    from bugatlas.cli import main

    store = tmp_path / "sessions.db"
    index = tmp_path / "index.db"
    config = ServerConfig(root=ROOT / "knowledge", index=index, session_store=store)
    script = [
        "sessions",
        "--store",
        str(store),
        "--root",
        str(ROOT / "knowledge"),
        "--index",
        str(index),
    ]

    async def exercise() -> None:
        async with create_connected_server_and_client_session(
            create_server(config)
        ) as client:
            setup = json.loads((ROOT / "examples/sessions/helpdesk.json").read_text())
            result = await client.call_tool(
                "create_test_session", {"session": setup, "request_id": "create"}
            )
            key = result.structuredContent["session_id"]
            args = {"session_id": key}
            activation = {
                "expected_revision": 1,
                "request_id": "activate",
                "status": "active",
                "rationale": "Start fictional QA.",
            }
            assert not (
                await client.call_tool(
                    "manage_session_status", {**args, "change": activation}
                )
            ).isError
            schema = next(
                t.inputSchema
                for t in (await client.list_tools()).tools
                if t.name == "update_session_context"
            )
            revision = 2
            for transport in ("cli", "mcp"):
                for replace in (False, True):
                    if transport == "cli":
                        assert main([*script, "checkpoint", key]) == 0
                        checkpoint = json.loads(capsys.readouterr().out)
                    else:
                        checkpoint = (
                            await client.call_tool("get_session_checkpoint", args)
                        ).structuredContent
                    context = checkpoint["current_context"]["context"]
                    assert context["schema_version"] == "1.0"
                    context["summary"] = f"Fictional update {revision}"
                    change = {
                        "expected_revision": revision,
                        "request_id": f"change-{revision}",
                        "context": context,
                        "replace_context": replace,
                    }
                    payload = {**args, "change": change}
                    if transport == "cli":
                        path = tmp_path / "change.json"
                        path.write_text(json.dumps(change))
                        assert main([*script, "context", key, "--file", str(path)]) == 0
                        receipt = json.loads(capsys.readouterr().out)
                    else:
                        Draft202012Validator(schema).validate(payload)
                        result = await client.call_tool(
                            "update_session_context", payload
                        )
                        assert not result.isError, result.content
                        receipt = result.structuredContent
                    revision += 1
                    assert receipt["revision"] == revision
                    del context["schema_version"]
                    replay = await client.call_tool("update_session_context", payload)
                    assert replay.structuredContent == receipt
                    saved = (
                        await client.call_tool("get_session_checkpoint", args)
                    ).structuredContent
                    assert (
                        saved["current_context"]["context"]["summary"]
                        == context["summary"]
                    )

            for invalid in (
                {"schema_version": "1.0"},
                {"summary": "Lab", "schema_version": "2.0"},
                {"summary": "Lab", "schema_version": None},
                {"summary": "Lab", "extra": True},
            ):
                change = {
                    "expected_revision": revision,
                    "request_id": "invalid",
                    "context": invalid,
                }
                assert (
                    await client.call_tool(
                        "update_session_context", {**args, "change": change}
                    )
                ).isError
            assert (
                await client.call_tool("get_session_checkpoint", args)
            ).structuredContent["current_context"] == saved["current_context"]

    asyncio.run(exercise())
