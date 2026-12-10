"""Public SDK checks for retrieval relevance and target-scoped prerequisites."""

import asyncio
import shutil
import sys
from datetime import timedelta
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


async def _connect(tmp_path: Path, root: Path = ROOT / "knowledge"):
    tmp_path.mkdir(parents=True, exist_ok=True)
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
                str(root),
                "--index",
                str(tmp_path / "knowledge.sqlite3"),
                "--session-store",
                str(tmp_path / "sessions.sqlite3"),
            ],
        )
    )
    read, write = await transport.__aenter__()
    client = ClientSession(read, write, read_timeout_seconds=timedelta(seconds=30))
    await client.__aenter__()
    await client.initialize()
    return transport, client


async def _call(client: ClientSession, query: dict) -> dict:
    tools = {item.name: item for item in (await client.list_tools()).tools}
    tool = tools["search_bug_patterns"]
    arguments = {"query": query}
    Draft202012Validator(tool.inputSchema).validate(arguments)
    result = await client.call_tool("search_bug_patterns", arguments)
    assert not result.isError, result.content
    assert result.structuredContent is not None
    Draft202012Validator(tool.outputSchema).validate(result.structuredContent)
    return result.structuredContent


async def _call_tool(client: ClientSession, name: str, arguments: dict) -> dict:
    tools = {item.name: item for item in (await client.list_tools()).tools}
    tool = tools[name]
    Draft202012Validator(tool.inputSchema).validate(arguments)
    result = await client.call_tool(name, arguments)
    assert not result.isError, result.content
    assert result.structuredContent is not None
    Draft202012Validator(tool.outputSchema).validate(result.structuredContent)
    return result.structuredContent


def test_official_sdk_applies_capability_gate_without_hiding_retrieval_matches(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            base = {
                "components": ["workflow", "data_table"],
                "operations": ["update", "read"],
                "conditions": ["historical_data"],
                "categories": ["data_integrity"],
                "text": "ordinary audit history after parent change",
                "target": "permit-target",
                "limit": 10,
            }
            cases = {
                "unknown": [],
                "absent": [
                    {
                        "capability": "audit_history",
                        "status": "absent",
                        "target": "permit-target",
                        "provenance": "fictional capability check",
                    }
                ],
                "observed": [
                    {
                        "capability": "audit_history",
                        "status": "observed",
                        "target": "permit-target",
                        "provenance": "fictional test observation",
                    }
                ],
                "other_target": [
                    {
                        "capability": "audit_history",
                        "status": "observed",
                        "target": "other-target",
                        "provenance": "fictional test observation",
                    }
                ],
                "out_of_scope": [
                    {
                        "capability": "audit_history",
                        "status": "out_of_scope",
                        "target": "permit-target",
                        "provenance": "session charter",
                    }
                ],
            }
            result = {
                name: await _call(
                    client,
                    {**base, "capability_evidence": evidence},
                )
                for name, evidence in cases.items()
            }
            matches = {
                name: next(
                    item for item in response["results"] if item["id"] == "DATA-013"
                )
                for name, response in result.items()
            }
            assert len(matches) == len(cases)
            assert len({item["score"] for item in matches.values()}) == 1
            assert matches["unknown"]["prerequisite_status"] == "conditional"
            assert matches["absent"]["prerequisite_status"] == "incompatible"
            assert matches["observed"]["prerequisite_status"] == "satisfied"
            assert matches["observed"]["capability_evidence"][0]["provenance"] == (
                "fictional test observation"
            )
            assert matches["other_target"]["prerequisite_status"] == "conditional"
            assert matches["out_of_scope"]["prerequisite_status"] == "out_of_scope"
            assert matches["absent"]["applicability"] == "applicable"
        finally:
            await client.__aexit__(None, None, None)
            await transport.__aexit__(None, None, None)

    asyncio.run(exercise())


def test_official_sdk_gates_actionable_hypotheses_and_reconsiders_new_evidence(
    tmp_path: Path,
) -> None:
    catalog = tmp_path / "catalog"
    shutil.copytree(ROOT / "knowledge", catalog)
    pattern_path = next(catalog.rglob("INPUT-002.yaml"))
    pattern = yaml.safe_load(pattern_path.read_text(encoding="utf-8"))
    pattern["applicability"]["required_capabilities"] = ["hierarchical_relationships"]
    pattern_path.write_text(yaml.safe_dump(pattern, sort_keys=False), encoding="utf-8")

    async def exercise() -> None:
        transport, client = await _connect(tmp_path / "server", catalog)
        try:
            base = {
                "objective": "Check dependent choices after editing a synthetic ticket.",
                "context": {
                    "components": ["dropdown", "form"],
                    "operations": ["update", "read"],
                    "conditions": ["dependent_values"],
                    "domains": ["helpdesk"],
                    "target": "target-a",
                },
                "facts": {
                    "editable_record": "specified",
                    "feature_dependency": "observed",
                    "documented_rule": "specified",
                    "durable_read": "specified",
                },
                "allowed_operations": ["update", "read"],
                "entity": "target-a",
                "target_id": "target-a",
                "detail": "detailed",
                "limit": 5,
            }

            async def candidate(evidence: list[dict]) -> dict:
                response = await _call_tool(
                    client,
                    "generate_test_hypotheses",
                    {
                        "query": {
                            **base,
                            "context": {
                                **base["context"],
                                "capability_evidence": evidence,
                            },
                        }
                    },
                )
                return next(
                    item
                    for item in response["results"]
                    if "INPUT-002" in item["sources"]["patterns"]
                )

            missing = await candidate([])
            absent = await candidate(
                [
                    {
                        "capability": "hierarchical_relationships",
                        "status": "absent",
                        "target": "target-a",
                        "provenance": "fictional capability review",
                    }
                ]
            )
            other_target = await candidate(
                [
                    {
                        "capability": "hierarchical_relationships",
                        "status": "observed",
                        "target": "target-b",
                        "provenance": "fictional observation",
                    }
                ]
            )
            inferred = await candidate(
                [
                    {
                        "capability": "hierarchical_relationships",
                        "status": "inferred",
                        "target": "target-a",
                        "confidence": "medium",
                        "provenance": "fictional relationship inference",
                    }
                ]
            )
            confirmed = await candidate(
                [
                    {
                        "capability": "hierarchical_relationships",
                        "status": "documented",
                        "target": "target-a",
                        "provenance": "fictional requirements document",
                    }
                ]
            )

            assert missing["applicability"] == "insufficient_context"
            assert (
                "hierarchical_relationships"
                in missing["details"]["compatibility"]["missing"]
            )
            assert absent["applicability"] == "incompatible"
            assert other_target["applicability"] == "insufficient_context"
            assert inferred["applicability"] == "conditional"
            assert confirmed["applicability"] == "compatible"
        finally:
            await client.__aexit__(None, None, None)
            await transport.__aexit__(None, None, None)

    asyncio.run(exercise())
