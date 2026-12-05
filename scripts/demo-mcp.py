"""Run a reproducible BugAtlas STDIO demonstration with the official SDK client."""

import argparse
import asyncio
import json
import platform
import sqlite3
import statistics
import sys
import tempfile
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bugatlas.context import Query
from bugatlas.retrieval import Retrieval

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT / "knowledge"
QUERY = {
    "text": "a confirmed edit loses one saved field after reopening",
    "components": ["form"],
    "operations": ["update"],
    "domains": ["helpdesk"],
    "limit": 3,
    "diversify": False,
}
HYPOTHESIS_QUERY = json.loads(
    (PROJECT / "evaluation/hypotheses/cases.json").read_text(encoding="utf-8")
)["cases"][0]["query"]


def json_bytes(value: object) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


async def demonstrate(root: Path, directory: Path, *, smoke: bool) -> dict:
    index = directory / "demo.sqlite3"
    executable = Path(sys.executable).parent / (
        "bugatlas.exe" if sys.platform == "win32" else "bugatlas"
    )
    parameters = StdioServerParameters(
        command=str(executable),
        cwd=str(directory),
        args=[
            "mcp",
            "serve",
            "--transport",
            "stdio",
            "--root",
            str(root),
            "--index",
            str(index),
            "--session-store",
            str(directory / "sessions.sqlite3"),
        ],
    )
    startup: dict[str, float] = {}
    transcript: dict[str, object] = {}
    sizes: dict[str, int] = {}
    timings: list[float] = []
    for state in ("build_index", "existing_index"):
        start = perf_counter()
        async with (
            stdio_client(parameters) as (read, write),
            ClientSession(
                read, write, read_timeout_seconds=timedelta(seconds=20)
            ) as session,
        ):
            hello = await session.initialize()
            startup[state] = (perf_counter() - start) * 1000
            if state == "build_index":
                continue
            tools = (await session.list_tools()).model_dump(
                mode="json", exclude_none=True
            )
            sizes["tool_discovery"] = json_bytes(tools)
            transcript.update(
                initialize=hello.model_dump(mode="json", exclude_none=True), tools=tools
            )

            async def call(name: str, arguments: dict | None = None) -> dict:
                result = await session.call_tool(name, arguments or {})
                if result.isError or result.structuredContent is None:
                    raise RuntimeError(
                        f"Unexpected result from {name}: {result.content}"
                    )
                value = result.structuredContent
                return value

            transcript["get_catalog_info"] = await call("get_catalog_info")
            compact = await call("search_bug_patterns", {"query": QUERY})
            transcript["search_bug_patterns"] = compact
            selected = compact["results"][0]["id"]
            full = await call("get_bug_pattern", {"pattern_id": selected})
            transcript["get_bug_pattern"] = full
            transcript["search_heuristics"] = await call(
                "search_heuristics", {"query": QUERY}
            )
            transcript["get_related_knowledge"] = await call(
                "get_related_knowledge", {"entry_id": selected}
            )
            transcript["get_exploration_brief"] = await call(
                "get_exploration_brief",
                {
                    "objective": "Check successful synthetic ticket edits",
                    "query": QUERY,
                },
            )
            hypotheses = await call(
                "generate_test_hypotheses", {"query": HYPOTHESIS_QUERY}
            )
            if not hypotheses["results"]:
                raise RuntimeError("MCP hypothesis generation returned no candidates.")
            transcript["generate_test_hypotheses"] = hypotheses
            detailed = await call(
                "search_bug_patterns", {"query": {**QUERY, "detail": "detailed"}}
            )
            sizes.update(
                compact=json_bytes(compact),
                detailed=json_bytes(detailed),
                full_entry=json_bytes(full),
            )
            sizes["discovery_workflow"] = sum(
                json_bytes(value)
                for key, value in transcript.items()
                if key not in {"initialize", "tools"}
            )
            legacy_discovery = (
                "search_bug_patterns",
                "get_bug_pattern",
                "search_heuristics",
                "get_related_knowledge",
                "get_exploration_brief",
                "generate_test_hypotheses",
            )
            legacy_bytes = sum(
                json_bytes(value)
                for value in (
                    compact,
                    full,
                    transcript["search_heuristics"],
                    transcript["get_related_knowledge"],
                    transcript["get_exploration_brief"],
                    hypotheses,
                )
            )
            brief = await call(
                "get_exploration_brief",
                {
                    "objective": "Check successful synthetic ticket edits",
                    "query": QUERY,
                },
            )
            brief_matches = brief["patterns"]["results"]
            if not brief_matches:
                raise RuntimeError("MCP exploration brief returned no patterns.")
            detail = await call(
                "get_bug_pattern", {"pattern_id": brief_matches[0]["id"]}
            )
            focused_hypotheses = await call(
                "generate_test_hypotheses", {"query": HYPOTHESIS_QUERY}
            )
            recommended_bytes = sum(
                json_bytes(value) for value in (brief, detail, focused_hypotheses)
            )
            sizes.update(
                legacy_workflow_calls=len(legacy_discovery),
                legacy_workflow_response_bytes=legacy_bytes,
                recommended_workflow_calls=3,
                recommended_workflow_response_bytes=recommended_bytes,
                recommended_brief_bytes=json_bytes(brief),
                recommended_detail_bytes=json_bytes(detail),
                recommended_hypotheses_bytes=json_bytes(focused_hypotheses),
            )
            for _ in range(2 if smoke else 20):
                start = perf_counter()
                await call("search_bug_patterns", {"query": QUERY})
                timings.append((perf_counter() - start) * 1000)

    engine = Retrieval(root, index)
    normalized = Query.model_validate(QUERY)
    engine.search_patterns(normalized)
    direct = []
    for _ in timings:
        start = perf_counter()
        engine.search_patterns(normalized)
        direct.append((perf_counter() - start) * 1000)
    return {
        "environment": {
            "system": platform.platform(),
            "python": platform.python_version(),
            "mcp": version("mcp"),
            "sqlite": sqlite3.sqlite_version,
        },
        "startup_ms": startup,
        "query_latency_ms": {
            "samples": len(timings),
            "mcp_median": statistics.median(timings),
            "direct_median": statistics.median(direct),
            "median_difference": statistics.median(timings) - statistics.median(direct),
        },
        "bytes": sizes,
        "transcript": transcript,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        result = asyncio.run(
            demonstrate(args.root.resolve(), Path(folder), smoke=args.smoke)
        )
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8", newline="\n")
    else:
        print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
