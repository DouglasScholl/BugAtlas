"""Routine (v2) profile over a real MCP SDK STDIO client.

Fictional "Fatura Fácil" invoices fixture. Requests are written the natural v2
way; legitimate rejections must be authorization or integrity rejections and
must leave the stored state unchanged.
"""

import asyncio
import json
import sqlite3
import sys
from contextlib import AsyncExitStack
from datetime import timedelta
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
ROUTINE = {
    "get_catalog_info",
    "start_exploration",
    "explore_next",
    "record_outcomes",
    "finish_exploration",
}
STATEMENT = (
    "Pode testar a área de Faturas na homologação fictícia: listar, filtrar, criar e "
    "editar rascunhos de faturas de teste. Não exclua faturas e não use o envio de "
    "e-mail ao cliente."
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
OBSERVATIONS = [
    "A lista mostra número, cliente, total e status, 20 por página",
    {
        "text": "Filtro por status Rascunho mostra apenas rascunhos na primeira página",
        "component": "data_table",
        "operation": "filter",
        "key": "filtro",
        "evidence": ["lista-filtro.png"],
    },
    {
        "text": "Total da linha = quantidade x preço x (1 - desconto)",
        "component": "form",
        "operation": "update",
        "key": "calculo",
        "evidence": ["editor-linha.png"],
        "values": ["0", "10", "100"],
    },
    {
        "text": "Ajuda do editor: o imposto de 12% incide sobre o valor com desconto",
        "component": "form",
        "operation": "update",
        "source": "requirement",
        "key": "imposto",
    },
]


def server(data: Path, profile: str) -> StdioServerParameters:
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


class Client:
    def __init__(self, session, tools):
        self.session = session
        self.tools = tools
        self.rejections: dict[str, int] = {}
        self.calls = 0

    async def call(self, name, arguments, *, error=False):
        Draft202012Validator(self.tools[name].inputSchema).validate(arguments)
        self.calls += 1
        result = await self.session.call_tool(name, arguments)
        assert result.isError == error, result.content
        if error:
            body = json.loads(result.content[0].text)
            self.rejections[body["class"]] = self.rejections.get(body["class"], 0) + 1
            return body
        return result.structuredContent


async def connect(stack: AsyncExitStack, data: Path, profile: str) -> Client:
    read, write = await stack.enter_async_context(stdio_client(server(data, profile)))
    mcp = await stack.enter_async_context(
        ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120))
    )
    await mcp.initialize()
    tools = {item.name: item for item in (await mcp.list_tools()).tools}
    return Client(mcp, tools)


def state(data: Path, session_id: str) -> tuple[int, int, int, int]:
    """Revision, investigations, findings and observations as stored."""
    with sqlite3.connect(data / "sessions.sqlite3") as db:
        revision = db.execute(
            "SELECT revision FROM sessions WHERE id=?", (session_id,)
        ).fetchone()[0]
        counts = [
            db.execute(
                f"SELECT COUNT(*) FROM {table} WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            for table in ("investigations", "findings", "observations")
        ]
    return (revision, *counts)


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


async def routine_flow(data: Path) -> dict[str, object]:
    async with AsyncExitStack() as stack:
        client = await connect(stack, data, "routine")
        tools = client.tools
        assert set(tools) == ROUTINE
        schema_bytes = 0
        for tool in tools.values():
            text = json.dumps(tool.inputSchema, separators=(",", ":"))
            schema_bytes += len(text.encode()) + len((tool.description or "").encode())
            assert "$ref" not in text and "$defs" not in text
            assert {"type": "null"} not in list(walk(tool.inputSchema))
            assert len(text.encode()) + len((tool.description or "").encode()) <= 2900
            assert tool.outputSchema is not None
        assert schema_bytes <= 9000
        assert (
            sum(
                len(json.dumps(t.outputSchema, separators=(",", ":")).encode())
                for t in tools.values()
            )
            <= 6400
        )
        info = await client.call("get_catalog_info", {})
        assert (info["tool_profile"], info["contract"]) == ("routine", "routine-2")

        # Authorization: an undeclared, an unrepresentable and a contradictory
        # restriction are rejected and create nothing.
        undeclared = await client.call(
            "start_exploration",
            {
                "objective": "Explorar faturas",
                "scope": {**SCOPE, "restrictions": SCOPE["restrictions"][:1]},
            },
            error=True,
        )
        assert (undeclared["error"], undeclared["class"]) == (
            "restriction_undeclared",
            "authorization",
        )
        assert undeclared["state_changed"] is False
        unsupported = await client.call(
            "start_exploration",
            {
                "objective": "Explorar pagamento",
                "scope": {
                    "statement": "Teste o pagamento. Use somente o cartão de teste 4111.",
                    "environment": "Fixture",
                    "targets": [
                        {
                            "label": "Pagamento",
                            "allow": [{"component": "form", "operations": ["submit"]}],
                        }
                    ],
                    "restrictions": [{"text": "Use somente o cartão de teste 4111"}],
                },
            },
            error=True,
        )
        assert unsupported["error"] == "restriction_unverifiable"
        contradiction = await client.call(
            "start_exploration",
            {
                "objective": "Explorar faturas",
                "scope": {
                    **SCOPE,
                    "targets": [
                        {
                            "label": "Faturas",
                            "allow": [
                                {
                                    "component": "data_table",
                                    "operations": ["read", "delete"],
                                }
                            ],
                        }
                    ],
                },
            },
            error=True,
        )
        assert contradiction["error"] == "restriction_conflict"
        with sqlite3.connect(data / "sessions.sqlite3") as db:
            assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0

        start = {
            "objective": "Explorar cálculo e filtro de faturas",
            "scope": SCOPE,
            "effort": {"investigations": 1},
        }
        started = await client.call("start_exploration", start)
        session_id = started["session_id"]
        assert started["authorization"]["excluded_operations"] == [
            "delete",
            "send_email",
            "send",
        ]
        assert started["authorization"]["allowed"][started["targets"]["Faturas"]] == [
            "data_table: read, filter, sort",
            "form: create, update",
        ]
        retry = await client.call("start_exploration", start)
        assert (retry["session_id"], retry["replayed"]) == (session_id, True)

        explored = await client.call(
            "explore_next",
            {
                "session_id": session_id,
                "observations": OBSERVATIONS,
                "relations": [
                    {
                        "kind": "derived_calculation",
                        "between": ["calculo", "imposto"],
                        "source": "requirement",
                    }
                ],
            },
        )
        ids = explored["saved"]["ids"]
        revision_after_write, investigations, _, observations = state(data, session_id)
        assert (investigations, observations) == (0, 4)
        # Planning registers nothing and never moves the revision.
        again = await client.call(
            "explore_next", {"session_id": session_id, "limit": 5}
        )
        assert again["revision"] == revision_after_write
        assert state(data, session_id)[:2] == (revision_after_write, 0)
        replay = await client.call(
            "explore_next",
            {
                "session_id": session_id,
                "observations": OBSERVATIONS,
                "relations": [
                    {
                        "kind": "derived_calculation",
                        "between": ["calculo", "imposto"],
                        "source": "requirement",
                    }
                ],
            },
        )
        assert replay["replayed"] is True
        assert state(data, session_id)[3] == 4

        candidates = {item["area"]: item for item in again["candidates"]}
        assert candidates, again
        table = next(
            item for area, item in candidates.items() if area.startswith("data_table")
        )

        # Integrity: a label bound to the form surface cannot support a table
        # candidate; nothing changes.
        before = state(data, session_id)
        mismatch = await client.call(
            "record_outcomes",
            {
                "session_id": session_id,
                "outcomes": [
                    {
                        "candidate": table["id"],
                        "outcome": "passed",
                        "summary": "Filtro consistente",
                        "evidence": [{"ref": "editor-linha.png", "shows": "editor"}],
                    }
                ],
            },
            error=True,
        )
        assert (mismatch["error"], mismatch["class"]) == (
            "evidence_surface_mismatch",
            "integrity",
        )
        unknown = await client.call(
            "record_outcomes",
            {
                "session_id": session_id,
                "outcomes": [
                    {
                        "candidate": "HYP-" + "f" * 24,
                        "outcome": "passed",
                        "summary": "x",
                    }
                ],
            },
            error=True,
        )
        assert unknown["error"] == "candidate_unknown"
        assert state(data, session_id) == before

        suspected = {
            "candidate": table["id"],
            "outcome": "suspected_defect",
            "summary": "Filtro Rascunho mostrou uma fatura Emitida na página 2",
            "variations": ["página 2"],
            "evidence": [
                {"ref": "lista-filtro.png", "shows": "fatura Emitida na lista filtrada"}
            ],
            "confidence": "medium",
            "finding": {
                "title": "Filtro por status inclui fatura de outro status",
                "steps": ["Filtre por Rascunho", "Vá para a página 2"],
                "confidence_rationale": "Uma ocorrência observada",
            },
        }
        first = await client.call(
            "record_outcomes", {"session_id": session_id, "outcomes": [suspected]}
        )
        recorded = first["recorded"][0]
        assert (recorded["attempt"], recorded["outcome"], recorded["evidence"]) == (
            1,
            "suspected_defect",
            "associated",
        )
        assert recorded["finding"]
        assert first["over_budget"] is False
        assert "did not open or inspect" in first["note"]
        assert state(data, session_id)[1:3] == (1, 1)

        repeated = await client.call(
            "record_outcomes", {"session_id": session_id, "outcomes": [suspected]}
        )
        assert repeated["replayed"] is True
        assert repeated["recorded"][0]["investigation"] == recorded["investigation"]
        assert state(data, session_id)[1:3] == (1, 1)

        second = await client.call(
            "record_outcomes",
            {
                "session_id": session_id,
                "outcomes": [
                    {
                        "candidate": table["id"],
                        "outcome": "passed",
                        "summary": "Após recarregar, filtro mostrou só rascunhos",
                        "evidence": [
                            {"ref": "lista-filtro.png", "shows": "lista filtrada"}
                        ],
                    }
                ],
            },
        )
        attempt = second["recorded"][0]
        assert (
            attempt["attempt"] == 2
            and attempt["investigation"] != recorded["investigation"]
        )
        assert second["over_budget"] is True
        # The earlier attempt and its finding are preserved.
        assert state(data, session_id)[1:3] == (2, 1)

        discovery = await client.call(
            "record_outcomes",
            {
                "session_id": session_id,
                "outcomes": [
                    {
                        "discovery": {
                            "component": "data_table",
                            "operation": "filter",
                            "title": "Contagem do filtro difere das linhas",
                            "expected": "O contador reflete as linhas filtradas",
                            "expected_source": "Rótulo do contador",
                            "observation_ids": [ids["filtro"]],
                        },
                        "outcome": "inconclusive",
                        "summary": "Ocorreu uma vez em três",
                        "variations": ["filtro Rascunho"],
                    }
                ],
            },
        )
        assert discovery["recorded"][0]["evidence"] == "associated"
        outside = await client.call(
            "record_outcomes",
            {
                "session_id": session_id,
                "outcomes": [
                    {
                        "discovery": {
                            "component": "data_table",
                            "operation": "update",
                            "title": "Edição em linha",
                            "expected": "Sem edição",
                            "expected_source": "Escopo",
                            "observation_ids": [ids["filtro"]],
                        },
                        "outcome": "passed",
                        "summary": "x",
                        "variations": ["y"],
                    }
                ],
            },
            error=True,
        )
        assert (outside["error"], outside["class"]) == ("out_of_scope", "authorization")

        finished = await client.call("finish_exploration", {"session_id": session_id})
        assert finished["status"] in {"completed", "completed_with_gaps"}
        assert finished["executed"] == 3
        assert finished["findings"][0]["classification"] == "suspected_defect"
        # TASK-068: the constant content_inspected was removed; counts of what was
        # explored replace it, and evidence remains label association only.
        assert "content_inspected" not in finished["evidence"]
        assert finished["explored"]["offers_investigated"] >= 1
        closed = await client.call(
            "record_outcomes",
            {"session_id": session_id, "outcomes": [{**suspected, "summary": "late"}]},
            error=True,
        )
        assert closed["error"] == "session_closed"
        return {"rejections": client.rejections, "calls": client.calls}


def test_routine_profile_over_stdio(tmp_path):
    result = asyncio.run(routine_flow(tmp_path))
    assert "mechanical" not in result["rejections"]


async def profiles(data: Path) -> dict[str, set[str]]:
    names = {}
    for profile in ("legacy", "full"):
        async with AsyncExitStack() as stack:
            client = await connect(stack, data / profile, profile)
            names[profile] = set(client.tools)
    return names


def test_legacy_and_full_profiles(tmp_path):
    for name in ("legacy", "full"):
        (tmp_path / name).mkdir()
    names = asyncio.run(profiles(tmp_path))
    assert len(names["legacy"]) == 26
    assert "manage_investigation" in names["legacy"]
    assert ROUTINE <= names["full"]
    assert names["full"] - ROUTINE <= names["legacy"]
    assert len(names["full"]) == 26


async def concurrent(data: Path) -> None:
    async with AsyncExitStack() as stack:
        one = await connect(stack, data, "routine")
        two = await connect(stack, data, "full")
        started, same = await asyncio.gather(
            one.call(
                "start_exploration", {"objective": "Concorrência", "scope": SCOPE}
            ),
            two.call(
                "start_exploration", {"objective": "Concorrência", "scope": SCOPE}
            ),
        )
        assert started["session_id"] == same["session_id"]
        session_id = started["session_id"]
        # Concurrent enrichment of one observation keeps one record with both labels.
        base = {
            "text": "Ordenação por total",
            "component": "data_table",
            "operation": "sort",
        }
        await asyncio.gather(
            one.call(
                "explore_next",
                {
                    "session_id": session_id,
                    "observations": [{**base, "evidence": ["a.png"]}],
                },
            ),
            two.call(
                "explore_next",
                {
                    "session_id": session_id,
                    "observations": [{**base, "evidence": ["b.png"]}],
                },
            ),
        )
        with sqlite3.connect(data / "sessions.sqlite3") as db:
            rows = db.execute(
                "SELECT document FROM observations WHERE session_id=?", (session_id,)
            ).fetchall()
        assert len(rows) == 1
        assert len(json.loads(rows[0][0])["observation"]["evidence"]) == 2
        await one.call(
            "explore_next",
            {"session_id": session_id, "observations": [OBSERVATIONS[1]]},
        )
        shortlist = await one.call(
            "explore_next", {"session_id": session_id, "limit": 5}
        )
        table = next(
            item
            for item in shortlist["candidates"]
            if item["area"].startswith("data_table")
        )
        outcome = {
            "candidate": table["id"],
            "outcome": "passed",
            "summary": "Mesmo resultado",
            "evidence": [{"ref": "lista-filtro.png", "shows": "lista"}],
        }
        # Identical concurrent outcomes: one write, one replay.
        a, b = await asyncio.gather(
            one.call(
                "record_outcomes", {"session_id": session_id, "outcomes": [outcome]}
            ),
            two.call(
                "record_outcomes", {"session_id": session_id, "outcomes": [outcome]}
            ),
        )
        assert sorted([a["replayed"], b["replayed"]]) == [False, True]
        assert a["recorded"][0]["investigation"] == b["recorded"][0]["investigation"]
        # Different concurrent outcomes: two attempts, none lost.
        c, d = await asyncio.gather(
            one.call(
                "record_outcomes",
                {
                    "session_id": session_id,
                    "outcomes": [{**outcome, "summary": "Resultado A"}],
                },
            ),
            two.call(
                "record_outcomes",
                {
                    "session_id": session_id,
                    "outcomes": [{**outcome, "summary": "Resultado B"}],
                },
            ),
        )
        assert {c["recorded"][0]["attempt"], d["recorded"][0]["attempt"]} == {2, 3}
        assert state(data, session_id)[1] == 3
        # Outcome racing finalization: either recorded before completion or
        # rejected as closed; never silently dropped.
        late = {**outcome, "summary": "Resultado C"}
        race = await asyncio.gather(
            one.session.call_tool(
                "record_outcomes", {"session_id": session_id, "outcomes": [late]}
            ),
            two.session.call_tool("finish_exploration", {"session_id": session_id}),
        )
        investigations = state(data, session_id)[1]
        if race[0].isError:
            assert json.loads(race[0].content[0].text)["error"] == "session_closed"
            assert investigations == 3
        else:
            assert investigations == 4
        assert not race[1].isError


def test_concurrent_writers_over_two_servers(tmp_path):
    asyncio.run(concurrent(tmp_path))


async def active_work(data: Path) -> None:
    async with AsyncExitStack() as stack:
        routine = await connect(stack, data, "routine")
        advanced = await connect(stack, data, "full")
        started = await routine.call(
            "start_exploration", {"objective": "Trabalho ativo", "scope": SCOPE}
        )
        session_id = started["session_id"]
        explored = await routine.call(
            "explore_next",
            {"session_id": session_id, "observations": [OBSERVATIONS[1]], "limit": 5},
        )
        table = next(
            item
            for item in explored["candidates"]
            if item["area"].startswith("data_table")
        )
        with sqlite3.connect(data / "offers.sqlite3") as db:
            surface = json.loads(
                db.execute(
                    "SELECT document FROM offers WHERE candidate_id=?", (table["id"],)
                ).fetchone()[0]
            )["surface"]
        from bugatlas.sessions.analysis import opportunity_id
        from bugatlas.sessions.models import Surface

        revision = state(data, session_id)[0]
        registered = await advanced.call(
            "manage_investigation",
            {
                "session_id": session_id,
                "change": {
                    "action": "register",
                    "expected_revision": revision,
                    "request_id": "advanced-register",
                    "investigation": {
                        "opportunity_id": opportunity_id(
                            Surface.model_validate(surface)
                        ),
                        "hypothesis": "Manual check by another writer",
                    },
                },
            },
        )
        investigation = registered["entity_id"]
        await advanced.call(
            "manage_investigation",
            {
                "session_id": session_id,
                "change": {
                    "action": "progress",
                    "expected_revision": registered["revision"],
                    "request_id": "advanced-start",
                    "investigation_id": investigation,
                    "status": "in_progress",
                    "rationale": "Another writer started it.",
                },
            },
        )
        pending = await routine.call("finish_exploration", {"session_id": session_id})
        assert pending["status"] == "active_work_pending"
        assert pending["gaps"]["active"][0].startswith(investigation)
        assert state(data, session_id)[0] == registered["revision"] + 1
        closed = await routine.call(
            "finish_exploration", {"session_id": session_id, "acknowledge_active": True}
        )
        assert closed["status"] == "completed_with_gaps"
        assert closed["gaps"]["active"]


def test_finish_never_discards_active_work_silently(tmp_path):
    asyncio.run(active_work(tmp_path))
