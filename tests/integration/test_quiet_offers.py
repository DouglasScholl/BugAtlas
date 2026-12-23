"""Offers start from what a reading says and always name their source."""

import asyncio
import re
from pathlib import Path

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.routine_workflow import shorter_basis

ROOT = Path(__file__).resolve().parents[2]


def offers(tmp_path, facts, limit=5):
    async def body():
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=tmp_path / "i.db",
                session_store=tmp_path / "s.db",
                offer_store=tmp_path / "o.db",
                telemetry_store=tmp_path / "t.db",
                tool_profile="routine-3",
            )
        )
        async with create_connected_server_and_client_session(app) as client:
            plan: dict[str, list[str]] = {}
            for _, component, operation in facts:
                plan.setdefault(component, [])
                if operation not in plan[component]:
                    plan[component].append(operation)
            started = await client.call_tool(
                "start_exploration",
                {
                    "objective": "Explore the area",
                    "environment": "Lab",
                    "plan": [
                        {"target": "Area", "component": c, "operations": o}
                        for c, o in plan.items()
                    ],
                },
            )
            answer = await client.call_tool(
                "explore_next",
                {
                    "session_id": started.structuredContent["session_id"],
                    "limit": limit,
                    "observations": [
                        {"text": t, "target": "Area", "component": c, "operation": o}
                        for t, c, o in facts
                    ],
                },
            )
            assert not answer.isError, answer.content
            return [c["basis"] for c in answer.structuredContent["candidates"]]

    return asyncio.run(body())


@pytest.mark.parametrize(
    "fact",
    [
        ("The button is blue", "form", "update"),
        ("Escolhi 12/05 e saiu 12/05", "date_picker", "create"),
        ("Data escolhida 12/05 e data no recibo 12/05", "form", "create"),
    ],
)
def test_nothing_to_say_is_silence(tmp_path, fact):
    assert offers(tmp_path, [fact]) == []


@pytest.mark.parametrize(
    "text",
    [
        "The deadline is 12/05",
        (
            "The deadline is 12/05 for this order, and the list already classifies it as overdue"
            " although the working day has not ended for the team that owns the record"
        ),
    ],
)
def test_one_date_is_not_a_comparison(tmp_path, text):
    found = offers(tmp_path, [(text, "form", "read")])
    assert any("UNIV-008" in basis for basis in found)


def test_a_different_date_is_still_asked_about(tmp_path):
    found = offers(tmp_path, [("Escolhi 12/05 e saiu 13/05", "date_picker", "create")])
    assert any("UNIV-008" in basis for basis in found)


@pytest.mark.parametrize(
    ("text", "offered"),
    [
        ("The form accepted subnet 10.0.0.0/24 that overlaps interface eth1", True),
        ("The form refused subnet 10.0.0.0/24 because it overlaps eth1", False),
        # Refusing something else does not answer the question about overlaps.
        ("The form refused an empty mask on interface eth1", True),
        (
            "The form refused an empty mask but accepted a subnet that overlaps interface eth1",
            True,
        ),
        (
            "The form refused an empty mask and accepted a subnet that overlaps interface eth1",
            True,
        ),
        ("The form did not refuse a subnet that overlaps interface eth1", True),
        ("O formulário recusou a sub-rede porque sobrepõe a interface eth1", False),
        ("The overlapping subnet on interface eth1 is not allowed by the form", False),
    ],
)
def test_a_refused_conflict_is_not_suggested_again(tmp_path, text, offered):
    found = offers(tmp_path, [(text, "form", "update")])
    assert any("NET-001" in basis for basis in found) is offered


def test_every_offer_names_its_source_even_with_long_texts(tmp_path):
    filler = " com cada valor lido de novo em outra aba do mesmo registro aberto" * 2
    found = offers(
        tmp_path,
        [
            ("Total mostra 10 e a lista soma 12 itens" + filler, "data_table", "read"),
            (
                "Alterei o prazo, salvei e o relatório ficou igual" + filler,
                "form",
                "update",
            ),
            (
                "Importei o arquivo csv e 3 linhas sumiram" + filler,
                "file_upload",
                "import",
            ),
        ],
    )
    assert found
    for basis in found:
        assert re.match(
            r"(?:catalog|domain) [A-Z]+-\d{3}\b|your relation|invariant", basis
        )


def test_the_source_id_is_never_cut():
    basis = 'catalog SEARCH-009; from: "A long fact about a filter that lost its rows"'
    for keep in range(len(basis)):
        assert shorter_basis(basis, keep).startswith("catalog SEARCH-009")
