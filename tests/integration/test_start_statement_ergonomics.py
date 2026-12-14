"""Reconstructed pilot regressions (no original transcript) for routine-2 start_exploration argument ergonomics."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.diagnostics import ROUTINE_ERROR_BYTES
from bugatlas.mcp_server import ServerConfig, create_server

REPO = Path(__file__).resolve().parents[2]

TARGET = {
    "label": "Invoices",
    "allow": [{"component": "data_table", "operations": ["read", "filter"]}],
}
NORMAL = {
    "objective": "Explore invoice filtering",
    "scope": {
        "statement": (
            "You may read and filter invoices. "
            "Do not delete invoices. Do not export invoices. Do not send invoices."
        ),
        "environment": "Fictional staging",
        "targets": [TARGET],
        "restrictions": [
            {"text": "Do not delete invoices", "excluded_operations": ["delete"]},
            {"text": "Do not export invoices", "excluded_operations": ["export"]},
            {"text": "Do not send invoices", "excluded_operations": ["send"]},
        ],
    },
}


def _config(tmp_path: Path) -> ServerConfig:
    return ServerConfig(
        root=REPO / "knowledge",
        index=tmp_path / "k.db",
        session_store=tmp_path / "s.db",
        offer_store=tmp_path / "o.db",
        tool_profile="routine",
    )


def _body(result) -> dict:
    assert result.isError
    assert len(result.content[0].text.encode()) <= 950
    blocks = [item.model_dump(mode="json") for item in result.content]
    assert (
        len(json.dumps(blocks, ensure_ascii=False, separators=(",", ":")).encode())
        <= 1200
    )
    return json.loads(result.content[0].text)


def _codes(body: dict) -> set[str]:
    return {item["code"] for item in body["details"]}


def test_default_profile_stays_legacy() -> None:
    assert ServerConfig().tool_profile == "legacy"


def test_published_start_schema_states_the_one_line_rule(tmp_path: Path) -> None:
    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            tools = {item.name: item for item in (await client.list_tools()).tools}
            assert set(tools) == {
                "get_catalog_info",
                "start_exploration",
                "explore_next",
                "record_outcomes",
                "finish_exploration",
            }
            tool = tools["start_exploration"]
            blob = json.dumps(tool.inputSchema) + (tool.description or "")
            folded = blob.casefold()
            assert "copied verbatim" not in folded
            assert "copied faithfully" not in folded
            assert "one line" in folded
            assert "scope.statement" in folded
            schema = json.dumps(tool.inputSchema["properties"]["scope"])
            assert "100" in schema
            assert "2000" in schema

    asyncio.run(run())


def test_sibling_statement_stays_visible_with_url_and_length(tmp_path: Path) -> None:
    """Payload A: statement beside scope, long URL environment, URL target, long term."""
    arguments = {
        "objective": "Explore invoices",
        "statement": "You may read invoices.\nDo not delete invoices.",
        "scope": {
            "environment": (
                "Fictional catalog ".ljust(
                    105 - len("https://example.invalid/catalog"), "a"
                )
            )
            + "https://example.invalid/catalog",
            "targets": [TARGET],
            "restrictions": [
                {
                    "text": "Do not delete invoices",
                    "excluded_targets": ["https://example.invalid/rows"],
                    "excluded_operations": ["x" * 101],
                }
            ],
        },
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            body = _body(await client.call_tool("start_exploration", arguments))

        encoded = json.dumps(body, separators=(",", ":")).encode()
        assert len(encoded) <= ROUTINE_ERROR_BYTES
        assert "example.invalid" not in encoded.decode()
        codes = _codes(body)
        assert "prohibited_url" in codes
        assert body["details_omitted"] >= 1
        assert body["class"] == "mechanical"
        fields = " ".join(item["field"] for item in body["details"])
        assert "statement" in fields
        assert "scope.statement" in json.dumps(body["details"])
        assert any(
            "100" in (item["expected"] + item["suggestion"]) for item in body["details"]
        )
        assert body["state_changed"] is False

    asyncio.run(run())


def test_multiline_keeps_clauses_and_url_stays_visible(tmp_path: Path) -> None:
    """Payload B: two breaks in the statement; URL on the first restriction and a target."""
    arguments = {
        "objective": "Explore invoices",
        "scope": {
            "statement": (
                "You may read invoices.\n"
                "Do not delete invoices.\n"
                "Do not export invoices."
            ).ljust(508, "a"),
            "environment": "Fictional staging",
            "targets": [TARGET],
            "restrictions": [
                {
                    "text": "Do not delete invoices https://example.invalid/invoices",
                    "excluded_targets": ["https://example.invalid/rows"],
                    "excluded_operations": ["delete"],
                }
            ],
        },
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            body = _body(await client.call_tool("start_exploration", arguments))

        assert (
            len(json.dumps(body, separators=(",", ":")).encode()) <= ROUTINE_ERROR_BYTES
        )
        codes = _codes(body)
        assert "prohibited_multiline_content" in codes
        assert "prohibited_url" in codes
        multiline = next(
            item
            for item in body["details"]
            if item["code"] == "prohibited_multiline_content"
        )
        suggestion = multiline["suggestion"].casefold()
        assert "prohibition" in suggestion
        assert "concise" not in suggestion
        assert "shorter" not in suggestion
        assert body["state_changed"] is False

    asyncio.run(run())


def test_long_unknown_field_name_stays_inside_the_error_budget(tmp_path: Path) -> None:
    """A top-level name longer than the error budget is still rejected as unknown_field."""
    name = "n" * (ROUTINE_ERROR_BYTES + 1)
    arguments = {
        "objective": "Explore invoices",
        "scope": NORMAL["scope"],
        name: "ignored",
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            body = _body(await client.call_tool("start_exploration", arguments))

        encoded = json.dumps(body, separators=(",", ":")).encode()
        assert len(encoded) <= ROUTINE_ERROR_BYTES
        assert name not in encoded.decode()
        unknown = [item for item in body["details"] if item["code"] == "unknown_field"]
        assert unknown
        assert unknown[0]["field"] == "<invalid-key>"
        assert "nnn" not in encoded.decode()
        assert body["state_changed"] is False

    asyncio.run(run())


def test_many_unknown_fields_stay_inside_the_error_budget(tmp_path: Path) -> None:
    """Enough extra top-level keys are omitted instead of exceeding the error budget."""
    extra = {f"extra_{index:02d}": "ignored" for index in range(40)}
    arguments = {
        "objective": "Explore invoices",
        "scope": NORMAL["scope"],
        **extra,
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            body = _body(await client.call_tool("start_exploration", arguments))

        encoded = json.dumps(body, separators=(",", ":")).encode()
        unknown = [item for item in body["details"] if item["code"] == "unknown_field"]
        assert unknown
        assert body["details_omitted"] >= 1
        assert len(unknown) + body["details_omitted"] == len(extra)
        assert len(encoded) <= ROUTINE_ERROR_BYTES
        assert body["state_changed"] is False

    asyncio.run(run())


def test_missing_clauses_are_put_back_not_deleted(tmp_path: Path) -> None:
    """Payload C: a permission-only line and six restrictions that are not in it."""
    clauses = [
        f"Do not {name} invoices"
        for name in ("delete", "export", "send", "import", "cancel", "restore")
    ]
    arguments = {
        "objective": "Explore invoices",
        "scope": {
            "statement": "Conduct the exploration.".ljust(135, "a"),
            "environment": "Fictional staging",
            "targets": [TARGET],
            "restrictions": [
                {"text": text, "excluded_operations": [text.split()[2]]}
                for text in clauses
            ],
        },
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            body = _body(await client.call_tool("start_exploration", arguments))

        assert body["error"] == "restriction_not_in_statement"
        assert body["class"] == "authorization"
        assert body["requires_operator"] is True
        assert body["retryable"] is False
        fix = body["fix"].casefold()
        assert "put that exact clause back" in fix
        assert "do not remove the restriction" in fix
        assert "verbatim" not in fix

    asyncio.run(run())


def test_normalized_authorization_keeps_prohibitions(tmp_path: Path) -> None:
    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            started = await client.call_tool("start_exploration", NORMAL)
            assert not started.isError
            auth = started.structuredContent["authorization"]
            excluded = set(auth["excluded_operations"])
            assert {"delete", "export", "send"} <= excluded
            allowed = {op for ops in auth["allowed"].values() for op in ops}
            assert excluded.isdisjoint(allowed)
            sibling = {**NORMAL, "statement": NORMAL["scope"]["statement"]}
            rejected = await client.call_tool("start_exploration", sibling)
            assert rejected.isError
            body = _body(rejected)
            assert "statement" in _codes(body) or any(
                item["field"] == "statement" for item in body["details"]
            )
            assert "scope.statement" in json.dumps(body)

    asyncio.run(run())


def test_permission_sentence_is_not_required_and_does_not_grant(tmp_path: Path) -> None:
    base = {
        "objective": "Explore invoices",
        "scope": {
            "statement": "You may read invoices. Do not delete invoices.",
            "environment": "Fictional staging",
            "targets": [
                {
                    "label": "Invoices",
                    "allow": [{"component": "data_table", "operations": ["read"]}],
                }
            ],
            "restrictions": [
                {"text": "Do not delete invoices", "excluded_operations": ["delete"]}
            ],
        },
    }
    recorded = {
        **base,
        "objective": "Explore invoices again",
        "scope": {
            **base["scope"],
            "restrictions": [
                *base["scope"]["restrictions"],
                {"text": "You may read invoices"},
            ],
        },
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            plain = await client.call_tool("start_exploration", base)
            assert not plain.isError
            both = await client.call_tool("start_exploration", recorded)
            assert not both.isError, both.content
            auth = both.structuredContent["authorization"]
            plain_auth = plain.structuredContent["authorization"]
            assert auth["allowed"] == plain_auth["allowed"]
            assert "delete" in auth["excluded_operations"]
            assert all("delete" not in value for value in auth["allowed"].values())

    asyncio.run(run())


def test_same_item_allowed_and_prohibited_still_blocks(tmp_path: Path) -> None:
    arguments = {
        "objective": "Explore invoices",
        "scope": {
            "statement": "You may delete invoices. Do not delete invoices.",
            "environment": "Fictional staging",
            "targets": [
                {
                    "label": "Invoices",
                    "allow": [{"component": "data_table", "operations": ["delete"]}],
                }
            ],
            "restrictions": [
                {"text": "Do not delete invoices", "excluded_operations": ["delete"]}
            ],
        },
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            body = _body(await client.call_tool("start_exploration", arguments))
        assert body["error"] == "restriction_conflict"
        assert body["class"] == "authorization"
        assert body["requires_operator"] is True

    asyncio.run(run())


def test_prohibition_without_a_restriction_stays_undeclared(tmp_path: Path) -> None:
    arguments = {
        "objective": "Explore invoices",
        "scope": {
            "statement": "You may read invoices. Do not delete invoices.",
            "environment": "Fictional staging",
            "targets": [
                {
                    "label": "Invoices",
                    "allow": [{"component": "data_table", "operations": ["read"]}],
                }
            ],
            "restrictions": [],
        },
    }

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            body = _body(await client.call_tool("start_exploration", arguments))
        assert body["error"] == "restriction_undeclared"
        assert body["class"] == "authorization"
        assert body["requires_operator"] is True

    asyncio.run(run())


def test_escaped_unknown_names_fit_both_mcp_limits(tmp_path: Path) -> None:
    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            marker = "fictional_private_13"
            for args in ({**NORMAL, marker: 1}, {marker: 1}):
                body = _body(await client.call_tool("start_exploration", args))
                assert marker not in json.dumps(body)
                assert any(d["field"] == "<invalid-key>" for d in body["details"])
            for count in (14, 24, 27, 28):
                extra = {'"' * count: 0, '"' * (count - 1) + "a": 1}
                body = _body(
                    await client.call_tool("start_exploration", {**NORMAL, **extra})
                )
                assert body["class"] == "mechanical"
                assert len(body["details"]) + body.get("details_omitted", 0) == 2
            body = _body(
                await client.call_tool(
                    "start_exploration", {**NORMAL, **extra, "statement": "x"}
                )
            )
            assert body["details"][0]["field"] == "statement"

    asyncio.run(run())
