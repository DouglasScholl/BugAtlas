import asyncio
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from markdown_it import MarkdownIt
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.exploration_workflow import OutcomeBatchInput
from bugatlas.knowledge import load_catalog
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.sessions.observations import ObservationBatch

REPO = Path(__file__).resolve().parents[2]
MCP_REFERENCE = REPO / "skills/bug-discovery/references/bugatlas-mcp.md"
SESSION_REFERENCE = REPO / "skills/exploratory-testing/references/session-mcp.md"
CONTEXT_REFERENCE = REPO / "skills/context-analysis/references/context-model.md"
OBSERVATION_REFERENCE = REPO / "skills/context-analysis/references/observations.md"
OUTCOME_REFERENCE = (
    REPO / "skills/bug-reporting/references/outcomes-and-finalization.md"
)


def test_documented_mcp_inventory_examples_and_resources(tmp_path: Path) -> None:
    markdown = MarkdownIt("commonmark", options_update={"html": False}).enable("table")
    reference = markdown.parse(MCP_REFERENCE.read_text(encoding="utf-8"))
    documented = {}
    inventory = reference + markdown.parse(
        SESSION_REFERENCE.read_text(encoding="utf-8")
    )
    for index, token in enumerate(inventory):
        if token.type != "tr_open" or inventory[index + 1].type != "td_open":
            continue
        name = inventory[index + 2].children[0].content
        arguments = inventory[index + 5].children
        documented[name] = {
            entry.content for entry in arguments if entry.type == "code_inline"
        }
    resources = {
        item.content
        for token in reference
        for item in token.children or []
        if item.type == "code_inline" and item.content.startswith("bugatlas://")
    }
    examples = {
        path: [
            json.loads(token.content)
            for token in markdown.parse(path.read_text(encoding="utf-8"))
            if token.type == "fence" and token.info == "json"
        ]
        for path in (
            MCP_REFERENCE,
            CONTEXT_REFERENCE,
            OBSERVATION_REFERENCE,
            OUTCOME_REFERENCE,
        )
    }
    assert all(len(items) == 1 for items in examples.values())

    async def exercise() -> None:
        server = create_server(
            ServerConfig(
                root=REPO / "knowledge",
                index=tmp_path / "mcp.db",
                session_store=tmp_path / "sessions.sqlite3",
            )
        )
        async with create_connected_server_and_client_session(server) as session:
            tools = {tool.name: tool for tool in (await session.list_tools()).tools}
            initialization_text = (REPO / "docs/MCP.md").read_text(encoding="utf-8")
            initialization_section = initialization_text.split(
                "#### Initialization examples\n", 1
            )[1].split("\n### Evidence reference mapping", 1)[0]
            initialization_examples = [
                json.loads(token.content)
                for token in markdown.parse(initialization_section)
                if token.type == "fence" and token.info == "json"
            ]
            assert len(initialization_examples) == 5
            for example in initialization_examples:
                Draft202012Validator(tools["start_exploration"].inputSchema).validate(
                    example
                )
            assert documented == {
                name: set(tool.inputSchema.get("properties", {}))
                for name, tool in tools.items()
            }
            assert resources == {
                str(resource.uri)
                for resource in (await session.list_resources()).resources
            } | {
                resource.uriTemplate
                for resource in (
                    await session.list_resource_templates()
                ).resourceTemplates
            }
            assert {
                prompt.name for prompt in (await session.list_prompts()).prompts
            } == {"exploratory_testing_brief"}
            tool = tools["search_bug_patterns"]
            assert tool.outputSchema is not None
            arguments = examples[MCP_REFERENCE][0]
            Draft202012Validator(tool.inputSchema).validate(arguments)
            result = await session.call_tool(tool.name, arguments)
            assert not result.isError, result.content
            assert result.structuredContent is not None
            Draft202012Validator(tool.outputSchema).validate(result.structuredContent)
            assert result.structuredContent["metadata"]["detail"] == "compact"
            batch = examples[CONTEXT_REFERENCE][0]
            validated_batch = ObservationBatch.model_validate(
                {
                    **batch,
                    "expected_revision": 1,
                    "request_id": "context-example-1",
                }
            )
            assert len(validated_batch.observations) == 4
            progressive_batch = examples[OBSERVATION_REFERENCE][0]
            assert set(progressive_batch) == {"observations", "relationships"}
            validated_progressive_batch = ObservationBatch.model_validate(
                {
                    **progressive_batch,
                    "expected_revision": 1,
                    "request_id": "observation-example-1",
                }
            )
            assert len(validated_progressive_batch.observations) == 4
            outcome_request = {
                "session_id": "SES-00000000000000000000000000000000",
                "expected_revision": 7,
                "request_id": "tickets-outcomes-02",
                **examples[OUTCOME_REFERENCE][0],
            }
            validated_outcomes = OutcomeBatchInput.model_validate(outcome_request)
            assert len(validated_outcomes.outcomes) == 2
            Draft202012Validator(tools["record_outcomes"].inputSchema).validate(
                {"request": outcome_request}
            )

    asyncio.run(exercise())


def test_report_schema_and_example() -> None:
    schema_path = REPO / "skills/bug-reporting/assets/bug-report.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    report_path = REPO / "examples/skill-bug-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    validator.validate(report)
    catalog = load_catalog(REPO / "knowledge")
    known = {record.id for record in (*catalog.patterns, *catalog.heuristics)}
    assert set(report["knowledge_ids"]) <= known
    for field, value in (
        ("classification", "bug"),
        ("evidence", []),
        ("steps", []),
        ("oracle_source", None),
        ("severity_rationale", None),
        ("knowledge_ids", ["fictional"]),
        ("actual_behavior", " "),
    ):
        with pytest.raises(
            ValidationError,
            match=re.escape(field) if field == "classification" else None,
        ):
            validator.validate({**report, field: value})
    validator.validate(
        {
            **report,
            "classification": "requirement_ambiguity",
            "evidence": [],
            "expected_behavior": None,
            "oracle_source": None,
            "reproducibility": None,
            "steps": [],
            "severity": None,
            "severity_rationale": None,
        }
    )
