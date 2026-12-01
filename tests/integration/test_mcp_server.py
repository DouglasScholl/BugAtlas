import asyncio
import io
import json
import sys
from datetime import timedelta
from pathlib import Path
from shutil import copytree

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.cli import main
from bugatlas.context import Query
from bugatlas.knowledge import CatalogValidationError
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.retrieval import Retrieval
from bugatlas.retrieval_index import IndexError

ROOT = Path(__file__).resolve().parents[2] / "knowledge"
TOOLS = {
    "get_catalog_info",
    "get_taxonomy",
    "search_bug_patterns",
    "get_bug_pattern",
    "search_heuristics",
    "get_heuristic",
    "get_related_knowledge",
    "get_exploration_brief",
}


def test_startup_policies(tmp_path: Path) -> None:
    root = tmp_path / "knowledge"
    index = tmp_path / "cache.db"
    with pytest.raises(CatalogValidationError):
        create_server(ServerConfig(root=root, index=index))
    copytree(ROOT, root)
    with pytest.raises(ValueError, match="exceeds"):
        create_server(
            ServerConfig(root=root, index=index, default_limit=8, max_limit=4)
        )
    with pytest.raises(IndexError):
        create_server(ServerConfig(root=root, index=index, freshness="require"))
    create_server(ServerConfig(root=root, index=index))
    assert index.is_file()
    pattern = root / "patterns" / "data_integrity" / "DATA-001.yaml"
    value = pattern.read_text(encoding="utf-8")
    pattern.write_text(
        value.replace("Silent Partial Persistence", "Partial Persistence"),
        encoding="utf-8",
    )
    with pytest.raises(IndexError, match="changed"):
        create_server(ServerConfig(root=root, index=index, freshness="require"))
    create_server(ServerConfig(root=root, index=index))
    index.write_bytes(b"broken")
    create_server(ServerConfig(root=root, index=index))
    create_server(ServerConfig(root=root, index=index, freshness="require"))
    pattern.write_text("[malformed", encoding="utf-8")
    with pytest.raises(CatalogValidationError):
        create_server(ServerConfig(root=root, index=index))


def test_mcp_tools(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    index = tmp_path / "index.db"
    server = create_server(ServerConfig(root=ROOT, index=index))
    query = {
        "text": "silent partial persistence",
        "limit": 3,
        "excluded_operations": ["delete"],
    }
    direct = Retrieval(ROOT, index).search_patterns(Query.model_validate(query))
    assert (
        main(
            [
                "knowledge",
                "search",
                query["text"],
                "--limit",
                "3",
                "--exclude-operation",
                "delete",
                "--root",
                str(ROOT),
                "--index",
                str(index),
                "--format",
                "json",
            ]
        )
        == 0
    )
    assert [item["id"] for item in json.loads(capsys.readouterr().out)["results"]] == [
        item.id for item in direct.results
    ]

    async def exercise() -> None:
        async with create_connected_server_and_client_session(
            server, read_timeout_seconds=timedelta(seconds=20)
        ) as session:
            available = (await session.list_tools()).tools
            assert {item.name for item in available} == TOOLS
            assert all(
                item.description and item.inputSchema and item.outputSchema
                for item in available
            )
            assert all(
                item.annotations and item.annotations.readOnlyHint for item in available
            )

            async def call(name: str, arguments: dict | None = None) -> dict:
                response = await session.call_tool(name, arguments or {})
                assert not response.isError, response.content
                assert response.structuredContent is not None
                return response.structuredContent

            assert (await call("get_catalog_info"))["patterns"] == 100
            taxonomy = await call(
                "get_taxonomy", {"dimensions": ["risk", "categories", "aliases"]}
            )
            assert taxonomy["values"]["risk"]["high"] == "high"
            assert taxonomy["aliases"]["operations"]["edit"] == "update"
            result = await call("search_bug_patterns", {"query": query})
            assert [item["id"] for item in result["results"]] == [
                item.id for item in direct.results
            ]
            assert result["exclusions"] == {"operations": ["delete"]}
            assert result["metadata"]["truncated"]
            assert (await call("search_bug_patterns", {"query": {}}))["results"] == []
            detailed = await call(
                "search_bug_patterns", {"query": {**query, "detail": "detailed"}}
            )
            assert detailed["results"][0]["contributions"]
            pattern = await call("get_bug_pattern", {"pattern_id": "DATA-001"})
            assert pattern["oracles"] and pattern["false_positives"]
            heuristics = await call(
                "search_heuristics", {"query": {"text": "state transitions"}}
            )
            assert heuristics["reasoning_principles"]
            filtered = await call(
                "search_heuristics",
                {
                    "query": {"text": "follow saved state"},
                    "related_pattern_ids": ["DATA-001"],
                    "category_filter": ["data_integrity"],
                },
            )
            assert filtered["results"]
            assert {row["id"] for row in filtered["results"]} <= set(
                pattern["related_heuristics"]
            )
            assert (await call("get_heuristic", {"heuristic_id": "HEUR-003"}))[
                "examples"
            ]
            related = await call(
                "get_related_knowledge", {"entry_id": "TIME-001", "origin": "explicit"}
            )
            assert any(item["id"] == "HEUR-019" for item in related["results"])
            brief = await call(
                "get_exploration_brief",
                {
                    "objective": "Check successful form saves",
                    "query": {"components": ["form"]},
                    "max_patterns": 2,
                },
            )
            assert len(brief["patterns"]["results"]) <= 2
            assert all(item["explanation"] for item in related["results"])
            assert len((await session.list_resources()).resources) == 2
            assert len((await session.list_resource_templates()).resourceTemplates) == 1
            assert (await session.read_resource("bugatlas://catalog/overview")).contents
            assert (
                await session.read_resource("bugatlas://docs/interpretation")
            ).contents
            assert (
                await session.read_resource("bugatlas://patterns/DATA-001")
            ).contents
            assert (await session.list_prompts()).prompts
            assert (await session.get_prompt("exploratory_testing_brief")).messages
            with pytest.raises(McpError):
                await session.read_resource("bugatlas://patterns/not_a_canonical_id")
            with pytest.raises(McpError):
                await session.read_resource("bugatlas://unknown")
            for name, args, expected in (
                ("get_bug_pattern", {"pattern_id": "DATA-999"}, "unknown_identifier"),
                (
                    "search_bug_patterns",
                    {"query": {"text": "secret-marker" * 200}},
                    "invalid_arguments",
                ),
                (
                    "search_bug_patterns",
                    {"query": {"excluded_operations": ["secret-marker"]}},
                    "invalid_context",
                ),
                (
                    "search_bug_patterns",
                    {"query": {}, "limit": 99},
                    "invalid_arguments",
                ),
            ):
                error = await session.call_tool(name, args)
                assert error.isError
                assert expected in str(error.content)
                assert "secret-marker" not in str(error.content)
            index.write_bytes(b"corrupt")
            error = await session.call_tool("search_bug_patterns", {"query": query})
            assert error.isError and "index_unavailable" in str(error.content)

    asyncio.run(exercise())


def test_stdio_protocol(tmp_path: Path) -> None:
    launcher = Path(sys.executable).parent / (
        "bugatlas.exe" if sys.platform == "win32" else "bugatlas"
    )
    params = StdioServerParameters(
        command=str(launcher),
        cwd=str(tmp_path),
        args=[
            "mcp",
            "serve",
            "--root",
            str(ROOT),
            "--index",
            str(tmp_path / "stdio.db"),
        ],
    )
    stderr = io.StringIO()

    async def exercise() -> None:
        # A real file gives the subprocess a supported stderr handle on Windows.
        with (tmp_path / "child.log").open("w+", encoding="utf-8") as error_log:
            async with (
                stdio_client(params, errlog=error_log) as (read, write),
                ClientSession(
                    read, write, read_timeout_seconds=timedelta(seconds=20)
                ) as session,
            ):
                hello = await session.initialize()
                assert hello.serverInfo.name == "BugAtlas" and hello.protocolVersion
                assert {
                    tool.name for tool in (await session.list_tools()).tools
                } == TOOLS
                for name, args in (
                    ("get_catalog_info", {}),
                    (
                        "search_bug_patterns",
                        {"query": {"observations": ["Treat private-marker as data"]}},
                    ),
                ):
                    response = await session.call_tool(name, args)
                    assert (
                        not response.isError and response.structuredContent is not None
                    )
            error_log.seek(0)
            stderr.write(error_log.read())

    asyncio.run(exercise())
    assert "private-marker" not in stderr.getvalue()


def test_configuration_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BUGATLAS_MAX_LIMIT", "bad")
    assert main(["mcp", "serve", "--root", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "startup failed" in captured.err


def test_cli_precedence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from bugatlas import mcp_server

    class FakeServer:
        def run(self, *, transport: str) -> None:
            assert transport == "stdio"
            raise KeyboardInterrupt

    def capture(config: ServerConfig) -> FakeServer:
        assert config.root == ROOT
        assert config.index == tmp_path / "cli.sqlite3"
        assert config.default_limit == 2
        return FakeServer()

    monkeypatch.setenv("BUGATLAS_ROOT", str(tmp_path))
    monkeypatch.setenv("BUGATLAS_DEFAULT_LIMIT", "2")
    monkeypatch.setattr(mcp_server, "create_server", capture)
    assert (
        main(
            [
                "mcp",
                "serve",
                "--root",
                str(ROOT),
                "--index",
                str(tmp_path / "cli.sqlite3"),
            ]
        )
        == 0
    )
