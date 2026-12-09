"""Capture published MCP tool schemas and deterministic complexity metrics."""

from __future__ import annotations

import argparse
import asyncio
import json
import tempfile
from collections import Counter
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server

CONDITIONAL_KEYS = {"allOf", "anyOf", "oneOf", "if", "then", "else", "not"}


def _walk(node: Any):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _reference_depth(schema: dict[str, Any]) -> int:
    definitions = schema.get("$defs", {})

    def depth(node: Any, trail: tuple[str, ...]) -> int:
        if isinstance(node, dict):
            reference = node.get("$ref")
            if isinstance(reference, str) and reference.startswith("#/$defs/"):
                name = reference.removeprefix("#/$defs/")
                if name in trail or name not in definitions:
                    return 0
                return 1 + depth(definitions[name], (*trail, name))
            return max((depth(value, trail) for value in node.values()), default=0)
        if isinstance(node, list):
            return max((depth(value, trail) for value in node), default=0)
        return 0

    return depth(schema, ())


def _metrics(tool: dict[str, Any]) -> dict[str, Any]:
    schema = tool["inputSchema"]
    compact = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
    nodes = list(_walk(schema))
    repeated: dict[str, dict[str, int]] = {}
    for key in ("description", "pattern"):
        counts = Counter(node[key] for node in nodes if isinstance(node.get(key), str))
        repeated[key] = {value: count for value, count in counts.items() if count > 1}
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))
    required_count = 0
    optional_count = 0
    for node in nodes:
        if isinstance(node.get("properties"), dict):
            node_properties = set(node["properties"])
            node_required = set(node.get("required", []))
            required_count += len(node_properties & node_required)
            optional_count += len(node_properties - node_required)
    return {
        "serialized_schema_utf8_bytes": len(compact.encode("utf-8")),
        "definition_count": len(schema.get("$defs", {})),
        "reference_depth": _reference_depth(schema),
        "conditional_construct_counts": {
            key: sum(key in node for node in nodes) for key in sorted(CONDITIONAL_KEYS)
        },
        "top_level_required_fields": sorted(required),
        "top_level_optional_fields": sorted(set(properties) - required),
        "required_field_count_including_definitions": required_count,
        "optional_field_count_including_definitions": optional_count,
        "repeated_descriptions": repeated["description"],
        "repeated_patterns": repeated["pattern"],
        "schema_property_count_including_definitions": sum(
            len(node.get("properties", {})) for node in nodes
        ),
    }


async def capture(output: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="bugatlas-schema-capture-") as temporary:
        root = Path(temporary)
        server = create_server(
            ServerConfig(
                index=root / "index.sqlite3",
                session_store=root / "sessions.sqlite3",
                telemetry_store=root / "telemetry.sqlite3",
            )
        )
        async with create_connected_server_and_client_session(
            server, read_timeout_seconds=timedelta(seconds=30)
        ) as client:
            assert isinstance(client, ClientSession)
            listed = await client.list_tools()
    tools = [item.model_dump(mode="json") for item in listed.tools]
    metrics = {item["name"]: _metrics(item) for item in tools}
    selected = {
        name: metrics[name]
        for name in (
            "start_exploration",
            "explore_next",
            "record_outcomes",
            "finish_exploration",
        )
    }
    high_level_names = tuple(selected)
    tool_records = {item["name"]: item for item in tools}
    payload = {
        "capture_method": "official Python MCP SDK ClientSession.list_tools",
        "serialization": "UTF-8 JSON, ensure_ascii=false, separators=(',', ':')",
        "tool_count": len(tools),
        "captured_tool_names": [item["name"] for item in tools],
        "tool_metrics": metrics,
        "high_level_tool_metrics": selected,
        "high_level_tools": [tool_records[name] for name in high_level_names],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"output": str(output), **selected}, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(capture(args.output.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
