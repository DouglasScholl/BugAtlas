"""What routine-3 suggests, and when it stays silent, over MCP (TASK-083)."""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server

ROOT = Path(__file__).resolve().parents[2]


def ask(
    data: Path,
    facts: list[dict[str, Any]],
    *,
    operations: tuple[str, ...] = ("create", "read", "update", "cancel"),
    limit: int | None = 3,
    root: Path = ROOT / "knowledge",
    details: bool = False,
) -> dict[str, Any]:
    async def run() -> dict[str, Any]:
        config = ServerConfig(
            root=root,
            index=data / "k.db",
            session_store=data / "s.db",
            offer_store=data / "o.db",
            telemetry_store=data / "t.db",
            tool_profile="routine-3",
        )
        async with create_connected_server_and_client_session(
            create_server(config)
        ) as client:
            start = await client.call_tool(
                "start_exploration",
                {
                    "objective": "Explorar cadastros",
                    "environment": "Lab",
                    "plan": [
                        {
                            "target": "Cadastros",
                            "component": "form",
                            "operations": list(operations),
                        }
                    ],
                },
            )
            sid = start.structuredContent["session_id"]
            body = {"session_id": sid, "observations": facts}
            if limit is not None:
                body["limit"] = limit
            result = await client.call_tool("explore_next", body)
            assert not result.isError, result.content
            answer = dict(result.structuredContent)
            if details:
                answer["details"] = [
                    (
                        await client.call_tool(
                            "explore_next", {"session_id": sid, "detail": item["id"]}
                        )
                    ).structuredContent["detail"]
                    for item in answer["candidates"]
                ]
            return answer

    data.mkdir(parents=True, exist_ok=True)
    return asyncio.run(run())


def fact(text: str, operation: str = "read", **extra: Any) -> dict[str, Any]:
    return {
        "text": text,
        "target": "Cadastros",
        "component": "form",
        "operation": operation,
        **extra,
    }


def origins(answer: dict[str, Any]) -> list[str]:
    return [item["basis"].split(";")[0] for item in answer["candidates"]]


CANCELLED = fact("Cancelei a edição, mas ao reabrir o cadastro o nome novo ficou salvo")


def test_a_portuguese_symptom_gets_one_specific_comparison(tmp_path):
    answer = ask(tmp_path, [CANCELLED], limit=1)
    (offer,) = answer["candidates"]
    assert offer["basis"].startswith("catalog STATE-004; from: ")
    assert "before the cancelled edit" in offer["check"]
    assert len(json.dumps(offer, separators=(",", ":")).encode()) <= 450


def test_a_read_only_plan_gets_no_step_that_writes(tmp_path):
    answer = ask(tmp_path, [CANCELLED], operations=("read",), details=True)
    (offer,), (detail,) = answer["candidates"], answer["details"]
    assert offer["area"] == "form/read"
    for step in detail["procedure"]:
        assert step.startswith(
            ("Start from", "Use the cited", "Compare", "Open question")
        )


@pytest.mark.parametrize(
    "facts",
    [
        [fact("O cadastro carregou")],
        [
            fact("Alterei o nome para Bia e salvei", "update"),
            fact("A lista mostra Bia"),
        ],
        [fact("O botão Salvar fica no rodapé"), fact("Há um filtro por situação")],
    ],
    ids=["loaded", "saved-and-shown", "layout"],
)
def test_ordinary_facts_are_saved_in_silence(tmp_path, facts):
    answer = ask(tmp_path, facts, limit=5)
    assert answer["saved"]["observations"] == len(facts)
    assert answer["candidates"] == []


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (
            (
                "A interface lan1 usa 10.1.0.0/16",
                "Salvei lan2 com 10.1.4.0/24 e foi aceito",
            ),
            "domain NET-001",
        ),
        (
            (
                "A interface lan1 usa 10.1.0.0/24",
                "Salvei lan2 com 10.2.0.0/24 e foi aceito",
            ),
            None,
        ),
        (("O campo Endereço IP aceitou 192.168.0.20",), None),
        (("A lista aceita as máscaras 255.255.255.0 e 255.255.0.0",), None),
        (
            (
                "Incluí 10.0.0.0/8 na lista de bloqueio",
                "Incluí 10.2.3.4 na lista de permissão e a tela não diz qual prevalece",
            ),
            "catalog RULE-002",
        ),
    ],
    ids=["overlap", "apart", "one-address", "masks", "opposite-lists"],
)
def test_addresses_are_compared_only_when_they_conflict(tmp_path, texts, expected):
    found = origins(ask(tmp_path, [fact(text, "update") for text in texts]))
    if expected:
        assert found[0] == expected
    else:
        assert found == []
    assert expected == "domain NET-001" or "domain NET-001" not in found


def test_a_note_without_operation_is_context_not_a_component(tmp_path):
    """A help sentence used to be read whole as a component name, which put every
    suggestion citing it out of scope."""
    rule = {
        "text": "A ajuda diz que cancelar descarta tudo o que foi digitado",
        "target": "Cadastros",
        "source": "requirement",
    }
    assert "catalog STATE-004" in origins(ask(tmp_path, [rule, CANCELLED]))


def test_limits_choose_how_many_never_which(tmp_path):
    facts = [
        CANCELLED,
        fact("Cliquei duas vezes em Enviar e apareceram dois pedidos iguais", "create"),
        fact("Dividi R$ 100,00 em 3 parcelas de R$ 33,33", "create"),
    ]
    answers = {
        limit: ask(tmp_path / str(limit), facts, limit=limit)
        for limit in (0, 1, 3, 5, None)
    }
    shown = {limit: origins(answer) for limit, answer in answers.items()}
    assert shown[0] == []
    assert len(shown[1]) == 1 and len(shown[3]) == 3
    assert shown[5][:3] == shown[3] and shown[3][0] == shown[1][0]
    assert shown[None] == shown[3][: len(shown[None])]
    for answer in answers.values():
        assert answer["saved"]["observations"] == 3


def test_a_catalog_without_symptoms_still_answers(tmp_path):
    root = tmp_path / "knowledge"
    shutil.copytree(ROOT / "knowledge", root)
    shutil.rmtree(root / "symptoms")
    answer = ask(tmp_path / "data", [CANCELLED], root=root)
    assert answer["saved"]["observations"] == 1


def test_finished_work_is_not_repeated_but_another_screen_is_new(tmp_path):
    async def run() -> list[list[str]]:
        config = ServerConfig(
            root=ROOT / "knowledge",
            index=tmp_path / "k.db",
            session_store=tmp_path / "s.db",
            offer_store=tmp_path / "o.db",
            telemetry_store=tmp_path / "t.db",
            tool_profile="routine-3",
        )
        async with create_connected_server_and_client_session(
            create_server(config)
        ) as client:
            start = await client.call_tool(
                "start_exploration",
                {
                    "objective": "Explorar cadastros",
                    "environment": "Lab",
                    "plan": [
                        {
                            "target": target,
                            "component": "form",
                            "operations": ["read", "update", "create"],
                        }
                        for target in ("Cadastros", "Contratos")
                    ],
                },
            )
            sid = start.structuredContent["session_id"]
            shown: list[list[str]] = []

            async def look(item: dict[str, Any]) -> list[dict[str, Any]]:
                answer = await client.call_tool(
                    "explore_next",
                    {"session_id": sid, "limit": 3, "observations": [item]},
                )
                assert not answer.isError, answer.content
                shown.append(origins(answer.structuredContent))
                return answer.structuredContent["candidates"]

            first = await look({**CANCELLED, "entity": "Ana"})
            done = await client.call_tool(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "candidate": first[0]["id"],
                            "outcome": "passed",
                            "summary": "Uma nova leitura mostra o nome antigo",
                            "variations": ["releitura"],
                        }
                    ],
                },
            )
            assert not done.isError, done.content
            same = "Cancelei a alteração e o nome novo continuou gravado"
            await look(fact(same, entity="Ana"))
            other = "Cancelei a edição do contrato, mas o valor novo ficou salvo"
            await look({**fact(other, entity="CT-1"), "target": "Contratos"})
            twice = "Cliquei duas vezes em Enviar e apareceram dois cadastros iguais"
            await look(fact(twice, "create", entity="Bia"))
            return shown

    first, same, other, twice = asyncio.run(run())
    assert first == ["catalog STATE-004"]
    assert same == []
    assert other == ["catalog STATE-004"]
    assert "catalog RACE-002" in twice
