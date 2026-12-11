"""R3 measurements over a real MCP SDK STDIO client (fictional Fatura Fácil fixture).

Usage: uv run python evaluation/phase-r3/measure_r3.py OUTPUT.json

Bytes are compact UTF-8 JSON of tools/list entries, call arguments and the
received CallToolResult content. Bytes are not tokens; no token or usability
claim follows from these numbers.
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from contextlib import AsyncExitStack
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
ROUTINE = (
    "get_catalog_info",
    "start_exploration",
    "explore_next",
    "record_outcomes",
    "finish_exploration",
)
FIXED = {"get_catalog_info", "start_exploration", "finish_exploration"}
STATEMENT = (
    "Pode testar a área de Faturas na homologação fictícia: listar, filtrar, criar e editar "
    "rascunhos e emitir faturas de teste. Não exclua faturas e não use o envio de e-mail ao cliente."
)
SCOPE = {
    "statement": STATEMENT,
    "environment": "Homologação fictícia Fatura Fácil",
    "targets": [
        {
            "label": "Faturas",
            "allow": [
                {"component": "data_table", "operations": ["read", "filter", "sort"]},
                {"component": "form", "operations": ["create", "update"]},
                {"component": "workflow", "operations": ["submit"]},
            ],
            "discover_conditions": True,
        }
    ],
    "restrictions": [
        {"text": "Não exclua faturas", "excluded_operations": ["delete"]},
        {
            "text": "não use o envio de e-mail ao cliente",
            "excluded_operations": ["send_email"],
        },
    ],
}


def size(value: object) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


def params(data: Path, profile: str) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        cwd=str(ROOT),
        env={"PYTHONPATH": str(ROOT / "src")},
        args=[
            "-c",
            BOOT,
            "mcp",
            "serve",
            "--root",
            str(ROOT / "knowledge"),
            "--index",
            str(data / "knowledge.sqlite3"),
            "--session-store",
            str(data / "sessions.sqlite3"),
            "--telemetry-store",
            str(data / "telemetry.sqlite3"),
            "--tool-profile",
            profile,
        ],
    )


class Recorder:
    def __init__(self, session):
        self.session = session
        self.log: list[dict[str, object]] = []

    async def call(self, case: str, tool: str, arguments: dict[str, object]):
        result = await self.session.call_tool(tool, arguments)
        text = result.content[0].text if result.content else ""
        entry: dict[str, object] = {
            "case": case,
            "tool": tool,
            "accepted": not result.isError,
            "request_bytes": size(arguments),
            "response_bytes": len(text.encode()),
        }
        body = json.loads(text) if text.startswith("{") else {}
        if result.isError:
            entry["code"] = body.get("error", text[:80])
            entry["class"] = body.get("class", "mechanical")
            entry["state_changed"] = body.get("state_changed")
        else:
            entry["replayed"] = bool(body.get("replayed"))
        self.log.append(entry)
        return (not result.isError), body


async def schemas(stack: AsyncExitStack, data: Path, profile: str) -> dict[str, object]:
    read, write = await stack.enter_async_context(stdio_client(params(data, profile)))
    session = await stack.enter_async_context(
        ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120))
    )
    init = await session.initialize()
    tools = {tool.name: tool for tool in (await session.list_tools()).tools}
    per_tool = {
        name: {
            "input": size(tool.inputSchema),
            "description": len((tool.description or "").encode()),
            "output": size(tool.outputSchema) if tool.outputSchema else 0,
        }
        for name, tool in tools.items()
    }
    routine = {name: per_tool[name] for name in ROUTINE}
    return {
        "tools": len(tools),
        "instructions_bytes": len((init.instructions or "").encode()),
        "routine_five": routine,
        "routine_input_plus_description": sum(
            v["input"] + v["description"] for v in routine.values()
        ),
        "routine_output": sum(v["output"] for v in routine.values()),
        "all_input_plus_description": sum(
            v["input"] + v["description"] for v in per_tool.values()
        ),
        "all_output": sum(v["output"] for v in per_tool.values()),
        "session": session,
    }


async def scenario(client: Recorder) -> dict[str, object]:
    await client.call("catalog", "get_catalog_info", {})
    _, started = await client.call(
        "start",
        "start_exploration",
        {
            "objective": "Explorar filtro e cálculo de faturas",
            "scope": SCOPE,
            "context": "Lista paginada; editor com itens, desconto e imposto de 12%.",
            "effort": {"investigations": 4},
        },
    )
    sid = started["session_id"]
    await client.call(
        "start_retry",
        "start_exploration",
        {
            "objective": "Explorar filtro e cálculo de faturas",
            "scope": SCOPE,
            "context": "Lista paginada; editor com itens, desconto e imposto de 12%.",
            "effort": {"investigations": 4},
        },
    )
    _, explored = await client.call(
        "observe",
        "explore_next",
        {
            "session_id": sid,
            "observations": [
                "A lista mostra número, cliente, total e status, 20 por página",
                {
                    "text": "Filtro por status Rascunho na lista de faturas",
                    "component": "data_table",
                    "operation": "filter",
                    "key": "filtro",
                    "evidence": ["lista-filtro.png"],
                },
                {
                    "text": "Ordenação por total na lista",
                    "component": "data_table",
                    "operation": "sort",
                    "evidence": ["lista-ordem.png"],
                },
                {
                    "text": "Total da linha = quantidade x preço x (1 - desconto)",
                    "component": "form",
                    "operation": "update",
                    "key": "calc",
                    "evidence": ["editor.png"],
                    "values": ["0", "10", "100"],
                },
                {
                    "text": "Ajuda: o imposto de 12% incide sobre o valor com desconto",
                    "component": "form",
                    "operation": "update",
                    "source": "requirement",
                    "key": "req",
                },
                {
                    "text": "Botão Emitir no rascunho",
                    "component": "workflow",
                    "operation": "submit",
                    "state": "Rascunho",
                },
            ],
            "relations": [
                {
                    "kind": "derived_calculation",
                    "between": ["calc", "req"],
                    "source": "requirement",
                }
            ],
        },
    )
    candidates = explored["candidates"]
    table = [c for c in candidates if c["area"].startswith("data_table")]
    other = [c for c in candidates if not c["area"].startswith("data_table")]
    outcomes = []
    if table:
        outcomes.append(
            {
                "candidate": table[0]["id"],
                "outcome": "suspected_defect",
                "summary": "Filtro Rascunho mostrou uma fatura Emitida na página 2",
                "variations": ["página 2"],
                "evidence": [
                    {
                        "ref": "lista-filtro.png",
                        "shows": "fatura Emitida na lista filtrada",
                    }
                ],
                "confidence": "medium",
                "finding": {
                    "title": "Filtro inclui fatura de outro status",
                    "steps": ["Filtre por Rascunho", "Abra a página 2"],
                    "confidence_rationale": "Uma ocorrência",
                },
            }
        )
    if other:
        outcomes.append(
            {
                "candidate": other[0]["id"],
                "outcome": "blocked",
                "summary": "Precisa de fatura emitida",
                "blocked_reason": "Emitir exige aprovação fora do escopo autorizado",
            }
        )
    outcomes.append(
        {
            "discovery": {
                "component": "data_table",
                "operation": "filter",
                "title": "Contador do filtro difere das linhas",
                "expected": "O contador reflete as linhas filtradas",
                "expected_source": "Rótulo do contador",
                "observation_ids": [explored["saved"]["ids"]["filtro"]],
            },
            "outcome": "inconclusive",
            "summary": "Ocorreu uma vez em três",
            "variations": ["Rascunho"],
        }
    )
    _, recorded = await client.call(
        "record_batch", "record_outcomes", {"session_id": sid, "outcomes": outcomes}
    )
    await client.call(
        "record_retry", "record_outcomes", {"session_id": sid, "outcomes": outcomes}
    )
    follow = next(
        (
            item["follow_up"]
            for item in recorded.get("recorded", [])
            if item.get("follow_up")
        ),
        None,
    )
    if follow:
        await client.call(
            "follow_up",
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": follow["id"],
                        "outcome": "passed",
                        "summary": "Não reproduziu após recarregar",
                        "evidence": [
                            {"ref": "lista-filtro.png", "shows": "lista correta"}
                        ],
                    }
                ],
            },
        )
    _, more = await client.call(
        "shortlist", "explore_next", {"session_id": sid, "limit": 3}
    )
    if more.get("candidates"):
        first = more["candidates"][0]
        await client.call(
            "detail", "explore_next", {"session_id": sid, "detail": first["id"]}
        )
    _, finished = await client.call("finish", "finish_exploration", {"session_id": sid})
    return {"session_id": sid, "finish": finished}


async def corpus(client: Recorder) -> None:
    """Historical failure classes rewritten as natural v2 requests."""
    _, started = await client.call(
        "c_start_long_statement",
        "start_exploration",
        {
            "objective": "Corpus histórico",
            "scope": {
                **SCOPE,
                "statement": STATEMENT
                + " "
                + "Contexto adicional do operador sobre a homologação. " * 9,
            },
        },
    )
    sid = started["session_id"]
    natural = [
        (
            "R01_long_text_and_state",
            [
                {
                    "text": "Fatura em estado Aguardando aprovação mostra o botão Emitir desabilitado e uma dica longa sobre aprovação financeira pendente que precisa ser lida inteira",
                    "component": "workflow",
                    "operation": "submit",
                    "state": "Aguardando aprovação",
                }
            ],
        ),
        (
            "R02_R04_text_field",
            [
                {
                    "text": "Lista mostra cliente e total",
                    "component": "data_table",
                    "operation": "read",
                }
            ],
        ),
        ("R05_plain_string", ["Rodapé mostra a versão 2.3 do sistema"]),
        (
            "R06_long_subject",
            [
                {
                    "text": "O editor exibe subtotal, desconto, imposto e total em linhas separadas e recalcula ao sair do campo de quantidade sem recarregar a página",
                    "component": "form",
                    "operation": "update",
                }
            ],
        ),
        (
            "R07_evidence_label",
            [
                {
                    "text": "Ordenação por cliente",
                    "component": "data_table",
                    "operation": "sort",
                    "evidence": ["ordem-cliente.png"],
                }
            ],
        ),
        (
            "2.7_kind_capability_target_revision_request_id_omitted",
            [
                {
                    "text": "Filtro por cliente",
                    "component": "data_table",
                    "operation": "filter",
                    "evidence": ["filtro-cliente.png"],
                }
            ],
        ),
    ]
    ids: dict[str, str] = {}
    for case, observations in natural:
        _, body = await client.call(
            case, "explore_next", {"session_id": sid, "observations": observations}
        )
        ids.update(body.get("saved", {}).get("ids", {}))
    _, saved = await client.call(
        "c_keyed",
        "explore_next",
        {
            "session_id": sid,
            "observations": [
                {
                    "text": "Filtro por cliente aplicado",
                    "component": "data_table",
                    "operation": "filter",
                    "key": "fc",
                    "evidence": ["filtro-cliente.png"],
                },
                {
                    "text": "Editor recalcula",
                    "component": "form",
                    "operation": "update",
                    "key": "ed",
                    "evidence": ["editor-2.png"],
                },
            ],
        },
    )
    keys = saved["saved"]["ids"]
    await client.call(
        "R08_discovery_other_surface",
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {
                    "discovery": {
                        "component": "data_table",
                        "operation": "filter",
                        "title": "Filtro inconsistente",
                        "expected": "Filtro coerente",
                        "expected_source": "Rótulo",
                        "observation_ids": [keys["fc"], keys["ed"]],
                    },
                    "outcome": "inconclusive",
                    "summary": "Uma vez",
                    "variations": ["cliente A"],
                }
            ],
        },
    )
    await client.call(
        "R10_discovery_without_evidence_list",
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {
                    "discovery": {
                        "component": "data_table",
                        "operation": "filter",
                        "title": "Filtro inconsistente",
                        "expected": "Filtro coerente",
                        "expected_source": "Rótulo",
                        "observation_ids": [keys["fc"]],
                    },
                    "outcome": "inconclusive",
                    "summary": "Uma vez",
                    "variations": ["cliente A"],
                }
            ],
        },
    )
    _, short = await client.call(
        "c_shortlist", "explore_next", {"session_id": sid, "limit": 5}
    )
    table = next(
        (c for c in short.get("candidates", []) if c["area"].startswith("data_table")),
        None,
    )
    if table:
        await client.call(
            "E1_evidence_other_surface",
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": table["id"],
                        "outcome": "passed",
                        "summary": "ok",
                        "evidence": [{"ref": "editor-2.png", "shows": "editor"}],
                    }
                ],
            },
        )
        await client.call(
            "R09_unattached_label",
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": table["id"],
                        "outcome": "passed",
                        "summary": "ok",
                        "evidence": [{"ref": "nunca-anexado.png", "shows": "tela"}],
                    }
                ],
            },
        )
    await client.call(
        "auth_out_of_scope_operation",
        "explore_next",
        {
            "session_id": sid,
            "observations": [
                {
                    "text": "Excluir fatura",
                    "component": "data_table",
                    "operation": "delete",
                }
            ],
        },
    )
    await client.call(
        "auth_undeclared_restriction",
        "start_exploration",
        {"objective": "x", "scope": {**SCOPE, "restrictions": []}},
    )


async def main(output: Path) -> None:
    result: dict[str, object] = {}
    for profile in ("legacy", "routine"):
        data = Path(tempfile.mkdtemp(prefix=f"bugatlas-r3-{profile}-"))
        async with AsyncExitStack() as stack:
            measured = await schemas(stack, data, profile)
            session = measured.pop("session")
            result[f"schemas_{profile}"] = measured
            if profile == "routine":
                client = Recorder(session)
                flow = await scenario(client)
                scenario_log = list(client.log)
                client.log.clear()
                await corpus(client)
                corpus_log = list(client.log)
                finish = flow["finish"]
                accepted = [e for e in scenario_log if e["accepted"]]
                result["scenario"] = {
                    "log": scenario_log,
                    "calls": len(scenario_log),
                    "fixed_calls": sum(e["tool"] in FIXED for e in scenario_log),
                    "variable_calls": sum(e["tool"] not in FIXED for e in scenario_log),
                    "replays": sum(bool(e.get("replayed")) for e in scenario_log),
                    "executed_investigations": finish.get("executed"),
                    "blocked_attempts": finish.get("blocked"),
                    "unexecuted_recommendations": finish.get("gaps", {}).get(
                        "offered_not_executed"
                    ),
                    "finish_status": finish.get("status"),
                    "request_bytes": sum(e["request_bytes"] for e in accepted),
                    "response_bytes": sum(e["response_bytes"] for e in accepted),
                    "max_response_bytes": {
                        tool: max(
                            (
                                e["response_bytes"]
                                for e in accepted
                                if e["tool"] == tool
                            ),
                            default=0,
                        )
                        for tool in ROUTINE
                    },
                }
                classes: dict[str, int] = {}
                for entry in corpus_log:
                    if not entry["accepted"]:
                        classes[str(entry["class"])] = (
                            classes.get(str(entry["class"]), 0) + 1
                        )
                result["corpus"] = {
                    "log": corpus_log,
                    "rejections_by_class": classes,
                    "rejected_state_changed": [
                        e["case"] for e in corpus_log if e.get("state_changed")
                    ],
                }
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    summary = {k: v for k, v in result.items() if k.startswith("schemas")}
    summary["scenario"] = {k: v for k, v in result["scenario"].items() if k != "log"}
    summary["corpus"] = {k: v for k, v in result["corpus"].items() if k != "log"}
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
