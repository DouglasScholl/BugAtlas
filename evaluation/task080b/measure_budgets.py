"""Measure TASK-080B context budgets for routine-3 (schemas, skills, payloads).

Measures the checkout whose ``bugatlas`` is imported (put another checkout's
``src`` first on PYTHONPATH to compare). Sizes are UTF-8 bytes of compact JSON,
as the budget tests count them.

    uv run --locked python evaluation/task080b/measure_budgets.py --output out.json
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import json
import tempfile
from pathlib import Path
from typing import Any

from mcp.shared.memory import create_connected_server_and_client_session

import bugatlas
from bugatlas.mcp_server import ServerConfig, create_server

PACKAGE = Path(bugatlas.__file__).resolve().parent
SKILLS = PACKAGE / "resources" / "skills"


def size(node: Any) -> int:
    return len(json.dumps(node, separators=(",", ":"), ensure_ascii=False).encode())


def config(data: Path, area_survey: bool) -> ServerConfig:
    return ServerConfig(
        root=PACKAGE / "resources" / "knowledge",
        index=data / "index.db",
        session_store=data / "session.db",
        offer_store=data / "offers.db",
        telemetry_store=data / "telemetry.db",
        tool_profile="routine-3",
        area_survey=area_survey,
    )


def long_session_facts(n: int) -> list[dict[str, Any]]:
    """Many distinct facts, half in Portuguese with non-ASCII text."""
    facts = []
    for i in range(n):
        pt = i % 2 == 0
        facts.append(
            {
                "text": (
                    f"Registro {i}: edição do campo descrição não é refletida na listagem após salvar — ação nº {i}"
                    if pt
                    else f"Record {i}: saved description differs between list and detail after reload"
                ),
                "target": "Records",
                "component": "form" if i % 3 else "data_table",
                "operation": "update" if i % 2 else "read",
                "entity": f"rec-{i % 7}",
                **(
                    {"source": "requirement", "attribute": f"campo_{i}"}
                    if i % 5 == 0
                    else {}
                ),
            }
        )
    return facts


async def record(
    client: Any, payloads: dict[str, int], name: str, args: dict[str, Any], label: str
) -> dict[str, Any]:
    result = await client.call_tool(name, args)
    body = result.structuredContent or [
        c.model_dump(mode="json") for c in result.content
    ]
    payloads[label] = max(payloads.get(label, 0), size(body))
    return body if isinstance(body, dict) else {}


async def measure() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for area_survey in (False, True):
        data = Path(tempfile.mkdtemp())
        app = create_server(config(data, area_survey))
        async with create_connected_server_and_client_session(app) as client:
            tools = (await client.list_tools()).tools
            cost = {
                t.name: size(t.inputSchema) + len((t.description or "").encode())
                for t in tools
            }
            key = "routine-3+area_survey" if area_survey else "routine-3"
            out[key] = {
                "tools": sorted(cost),
                "input_cost_per_tool": cost,
                "input_cost_total": sum(cost.values()),
                "output_schema_total": sum(size(t.outputSchema) for t in tools),
                "instructions": len((app.instructions or "").encode()),
            }
            if not area_survey:
                continue
            payloads: dict[str, int] = {}

            call = functools.partial(record, client, payloads)
            await call("get_catalog_info", {}, "get_catalog_info")
            await call(
                "survey_areas",
                {
                    "objective": "Choose areas in a synthetic admin",
                    "areas": [
                        {
                            "id": f"a{i}",
                            "name": f"Área número {i} — configurações",
                            "facts": [f"Fato observado {i}"],
                        }
                        for i in range(12)
                    ],
                },
                "survey_areas_12_areas",
            )
            plan = [
                {
                    "target": "Records",
                    "component": "form",
                    "operations": ["update", "read", "create", "delete"],
                },
                {
                    "target": "Records",
                    "component": "data_table",
                    "operations": ["read", "filter", "sort"],
                },
            ]
            opened = await call(
                "start_exploration",
                {
                    "objective": "Exploração sintética longa",
                    "environment": "Lab",
                    "plan": plan,
                },
                "start_exploration",
            )
            sid = opened["session_id"]
            await call(
                "explore_next",
                {"session_id": sid, "limit": 0},
                "explore_next_empty_limit0",
            )
            for batch in range(4):
                facts = long_session_facts(30)
                for fact in facts:
                    fact["text"] = f"[{batch}] " + fact["text"]
                await call(
                    "explore_next",
                    {"session_id": sid, "limit": 5, "observations": facts},
                    "explore_next_30_facts_limit5",
                )
            body = await call(
                "explore_next",
                {"session_id": sid, "limit": 1},
                "explore_next_limit1_long_session",
            )
            offers = body.get("candidates") or []
            if offers:
                await call(
                    "explore_next",
                    {"session_id": sid, "detail": offers[0]["id"]},
                    "explore_next_detail",
                )
            await call(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "candidate": "HYP-000000000000000000000000",
                            "outcome": "passed",
                            "summary": "x",
                        }
                    ],
                },
                "record_outcomes_diagnostic_error",
            )
            await call(
                "finish_exploration",
                {"session_id": sid, "summary": "Encerrada por orçamento"},
                "finish_exploration_long",
            )
            out["payloads"] = payloads
    out["skills"] = {
        "qa-exploration/SKILL.md": (SKILLS / "qa-exploration" / "SKILL.md")
        .stat()
        .st_size,
        "bugatlas-routine/SKILL.md": (SKILLS / "bugatlas-routine" / "SKILL.md")
        .stat()
        .st_size,
    }
    reference = SKILLS / "qa-exploration" / "references" / "functional-observability.md"
    if reference.exists():
        out["skills"]["qa-exploration/references/functional-observability.md"] = (
            reference.stat().st_size
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = asyncio.run(measure())
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
