"""Routine-3 offers catalog patterns the session's own readings point to.

Before this change a catalog pattern reached the routine-3 offer only through a
reviewed recipe or a reading that quoted its mechanism, so the first offer was
almost always domain knowledge or nothing. Synthetic contexts only.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.context import CapabilityEvidence
from bugatlas.hypothesis_planner import (
    RETRIEVAL_ANCHOR_MIN_SHARED,
    strong_matches,
    text_capabilities,
)
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.retrieval import Match, Results
from bugatlas.sessions.observations import Observation

ROOT = Path(__file__).resolve().parents[2]


def flow(
    tmp_path: Path, start: dict[str, Any], facts: list[dict[str, Any]], limit: int = 1
) -> list[dict[str, Any]]:
    async def run() -> list[dict[str, Any]]:
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=tmp_path / "index.db",
                session_store=tmp_path / "session.db",
                offer_store=tmp_path / "offers.db",
                telemetry_store=tmp_path / "telemetry.db",
                tool_profile="routine-3",
            )
        )
        async with create_connected_server_and_client_session(app) as client:
            opened = await client.call_tool(
                "start_exploration", {"environment": "Synthetic lab", **start}
            )
            assert not opened.isError, opened.content
            sid = opened.structuredContent["session_id"]
            body = await client.call_tool(
                "explore_next",
                {"session_id": sid, "limit": limit, "observations": facts},
            )
            assert not body.isError, body.content
            return list(body.structuredContent.get("candidates", []))

    return asyncio.run(run())


SYMPTOM = (
    {
        "objective": "Check editable line items",
        "plan": [
            {
                "target": "Quotes",
                "component": "form",
                "operations": ["update", "delete", "read"],
            }
        ],
    },
    [
        {
            "text": "After removing a middle row the remaining values shifted to the wrong line items",
            "target": "Quotes",
            "component": "form",
            "operation": "delete",
            "entity": "quote-1",
        }
    ],
)


def test_reading_that_describes_a_mechanism_reaches_the_first_offer(tmp_path):
    offers = flow(tmp_path, *SYMPTOM)
    assert len(offers) == 1
    assert offers[0]["oracle"] == "catalog_pattern"
    assert "middle row" in offers[0]["title"]


COMMERCE = (
    {
        "objective": "Check order cancellation and refunds",
        "plan": [
            {
                "target": "Orders",
                "component": "workflow",
                "operations": ["cancel", "read"],
            }
        ],
        "domains": ["ecommerce"],
    },
    [
        {
            "text": "Order ORD-1 paid with a 10% discount code; cancel button shown",
            "target": "Orders",
            "component": "workflow",
            "operation": "read",
            "entity": "ord-1",
        },
        {
            "text": "Refunds are issued at the original paid price",
            "target": "Orders",
            "component": "workflow",
            "source": "requirement",
            "attribute": "refund_amount",
        },
    ],
)


def test_commerce_reading_offers_the_reversal_pattern_first(tmp_path):
    offers = flow(tmp_path, *COMMERCE)
    assert offers and offers[0]["oracle"] == "catalog_pattern"
    assert "original terms" in offers[0]["title"]


@pytest.mark.parametrize(
    ("start", "facts"),
    [
        pytest.param(
            {
                "objective": "Explore records",
                "plan": [
                    {
                        "target": "Records",
                        "component": "data_table",
                        "operations": ["read"],
                    }
                ],
            },
            [
                {
                    "text": "List loaded",
                    "target": "Records",
                    "component": "data_table",
                    "operation": "read",
                }
            ],
            id="plain-reading",
        ),
        pytest.param(
            {
                "objective": "Check reopening closed tickets",
                "plan": [
                    {
                        "target": "Tickets",
                        "component": "workflow",
                        "operations": ["restore", "read"],
                    }
                ],
                "domains": ["helpdesk"],
            },
            [
                {
                    "text": "Closed ticket TK-1 shows a Reopen button",
                    "target": "Tickets",
                    "component": "workflow",
                    "operation": "read",
                    "entity": "tk-1",
                }
            ],
            id="reopen-without-approval",
        ),
        pytest.param(
            {
                "objective": "Check firewall rule changes",
                "plan": [
                    {
                        "target": "Rules",
                        "component": "form",
                        "operations": ["update", "cancel", "read"],
                    }
                ],
                "domains": ["cybersecurity"],
            },
            [
                {
                    "text": "Pending firewall policy change can be cancelled before apply",
                    "target": "Rules",
                    "component": "form",
                    "operation": "read",
                    "entity": "fw-1",
                }
            ],
            id="unknown-domain",
        ),
    ],
)
def test_plain_or_unrelated_readings_get_no_catalog_offer(tmp_path, start, facts):
    offers = flow(tmp_path, start, facts, limit=5)
    assert not [item for item in offers if item["oracle"] == "catalog_pattern"]


def test_anchored_pattern_detail_never_carries_authored_mutations(tmp_path):
    """The reversal pattern's own steps create and configure; only cancel and
    read are authorized, so the anchored candidate keeps evidence-only steps."""

    async def run() -> dict[str, Any]:
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=tmp_path / "index.db",
                session_store=tmp_path / "session.db",
                offer_store=tmp_path / "offers.db",
                telemetry_store=tmp_path / "telemetry.db",
                tool_profile="routine-3",
            )
        )
        async with create_connected_server_and_client_session(app) as client:
            opened = await client.call_tool(
                "start_exploration",
                {"environment": "Synthetic lab", **COMMERCE[0]},
            )
            sid = opened.structuredContent["session_id"]
            listed = await client.call_tool(
                "explore_next",
                {"session_id": sid, "limit": 1, "observations": COMMERCE[1]},
            )
            offer = listed.structuredContent["candidates"][0]
            detail = await client.call_tool(
                "explore_next", {"session_id": sid, "detail": offer["id"]}
            )
            assert not detail.isError, detail.content
            return detail.structuredContent["detail"]

    detail = asyncio.run(run())
    steps = " ".join(detail["procedure"]).casefold()
    assert "cited reading only" in steps
    for word in ("create", "modify", "configuration"):
        assert word not in steps


def test_retrieved_offer_is_deterministic_and_within_budget(tmp_path):
    first = flow(tmp_path / "a", *SYMPTOM, limit=5)
    second = flow(tmp_path / "b", *SYMPTOM, limit=5)
    strip = [{k: v for k, v in item.items() if k != "id"} for item in first]
    assert strip == [{k: v for k, v in item.items() if k != "id"} for item in second]
    for item in first:
        assert len(json.dumps(item, separators=(",", ":")).encode()) <= 450


def reading(text: str, provenance: str = "observed") -> Observation:
    return Observation.model_validate(
        {
            "id": "OBS-" + "1" * 24,
            "session_revision": 1,
            "created_revision": 1,
            "updated_revision": 1,
            "fingerprint": "0" * 64,
            "observation": {
                "kind": "state",
                "subject": text,
                "target": "Users",
                "component": "search_field",
                "operation": "filter",
                "provenance": provenance,
            },
        }
    )


def test_text_capabilities_need_every_word_and_no_negation():
    named = text_capabilities(
        ("facet_counts",), (reading("Filter shows counts next to each facet"),), "Users"
    )
    assert named == (
        CapabilityEvidence(
            capability="facet_counts",
            status="observed",
            target="Users",
            confidence=named[0].confidence,
            provenance="observed",
        ),
    )
    assert not text_capabilities(
        ("facet_counts",), (reading("The panel has no facet counts"),), "Users"
    )
    assert not text_capabilities(
        ("facet_counts",), (reading("Each facet is listed"),), "Users"
    )
    for text in (
        "Facet counts aren't shown",
        "Facet counts aren\u2019t shown",
        "Facet counts dont appear",
        "The panel doesn't show facet counts",
    ):
        assert not text_capabilities(("facet_counts",), (reading(text),), "Users")
    assert not text_capabilities(
        ("non_persistent_draft",), (reading("Draft is non persistent"),), "Users"
    )
    assert not text_capabilities(
        ("facet_counts",), (reading("counts per facet"),), "Orders"
    )


def test_strong_matches_need_shared_distinctive_words(tmp_path):
    from bugatlas.retrieval import Retrieval

    retrieval = Retrieval(ROOT / "knowledge", tmp_path / "index.db")
    pattern = retrieval.get_pattern("DATA-020")

    def match(score: float, applicability: str = "applicable") -> Results:
        return Results(
            results=[
                Match(
                    id=pattern.id,
                    name=pattern.name,
                    category=pattern.category,
                    description=pattern.description,
                    score=score,
                    applicability=applicability,  # type: ignore[arg-type]
                    rationale="test",
                )
            ]
        )

    said = "After removing a middle row the remaining values shifted"
    assert RETRIEVAL_ANCHOR_MIN_SHARED == 2
    assert strong_matches(match(90), said, retrieval.get_pattern, ("form", "delete"))
    assert not strong_matches(
        match(90), "Form loaded", retrieval.get_pattern, ("form", "delete")
    )
    assert not strong_matches(match(50), said, retrieval.get_pattern, ("form",))
    assert not strong_matches(
        match(90, "incompatible"), said, retrieval.get_pattern, ("form",)
    )


# Authorization matrix (TASK-081B): compact and detail views of anchored
# catalog offers, English and Portuguese, never instruct an operation the
# plan did not authorize.
MUTATION_VERBS = {
    "create": ("create", "add", "criar", "adicionar", "cadastrar"),
    "delete": ("delete", "remove", "excluir", "remover", "apagar"),
    "update": ("update", "edit", "change", "modify", "alterar", "editar"),
    "configure": ("configure", "set", "configurar", "enable", "disable"),
    "import": ("import", "upload", "importar"),
    "export": ("export", "download", "exportar"),
    "approve": ("approve", "aprovar"),
    "reject": ("reject", "rejeitar"),
    "submit": ("submit", "enviar"),
    "cancel": ("cancel", "cancelar"),
    "restore": ("restore", "reopen", "reabrir", "restaurar"),
}

MATRIX = [
    pytest.param(*COMMERCE, id="en-commerce-cancel-read"),
    pytest.param(*SYMPTOM, id="en-form-update-delete-read"),
    pytest.param(
        {
            "objective": "Verificar traduções de categorias",
            "plan": [
                {
                    "target": "Categorias",
                    "component": "form",
                    "operations": ["update", "read"],
                    "conditions": ["locale_variation"],
                }
            ],
        },
        [
            {
                "text": "Categoria tem versões em português e inglês que compartilham as mesmas tags",
                "target": "Categorias",
                "component": "form",
                "operation": "read",
                "entity": "cat-1",
            }
        ],
        id="pt-form-locale-read",
    ),
    pytest.param(
        {
            "objective": "Verificar diálogos do cadastro de fornecedores",
            "plan": [
                {
                    "target": "Fornecedores",
                    "component": "modal",
                    "operations": ["update", "discard_draft"],
                }
            ],
        },
        [
            {
                "text": "Formulário em diálogo abre um segundo diálogo para escolher a categoria",
                "target": "Fornecedores",
                "component": "modal",
                "operation": "update",
                "entity": "forn-1",
            }
        ],
        id="pt-modal-update",
    ),
]


@pytest.mark.parametrize(("start", "facts"), MATRIX)
def test_authorization_matrix_compact_and_detail(tmp_path, start, facts):
    authorized = {op for row in start["plan"] for op in row["operations"]}
    forbidden = {
        verb
        for op, verbs in MUTATION_VERBS.items()
        if op not in authorized
        for verb in verbs
    }

    async def run() -> list[tuple[dict[str, Any], dict[str, Any]]]:
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=tmp_path / "index.db",
                session_store=tmp_path / "session.db",
                offer_store=tmp_path / "offers.db",
                telemetry_store=tmp_path / "telemetry.db",
                tool_profile="routine-3",
            )
        )
        pairs = []
        async with create_connected_server_and_client_session(app) as client:
            opened = await client.call_tool(
                "start_exploration", {"environment": "Synthetic lab", **start}
            )
            sid = opened.structuredContent["session_id"]
            listed = await client.call_tool(
                "explore_next", {"session_id": sid, "limit": 5, "observations": facts}
            )
            for offer in listed.structuredContent.get("candidates", []):
                shown = await client.call_tool(
                    "explore_next", {"session_id": sid, "detail": offer["id"]}
                )
                assert not shown.isError, shown.content
                pairs.append((offer, shown.structuredContent["detail"]))
        return pairs

    pairs = asyncio.run(run())
    anchored = [
        (offer, detail)
        for offer, detail in pairs
        if offer.get("oracle") == "catalog_pattern"
        and any("cited reading only" in step for step in detail["procedure"])
    ]
    assert anchored, [offer["title"] for offer, _ in pairs]
    for offer, detail in anchored:
        steps = [offer["check"], *detail["procedure"], *detail["prerequisites"]]
        for step in steps:
            first = step.split()[0].strip("\"'.:,").casefold()
            assert first not in forbidden, step
        assert 1 <= len(detail["cites"]) <= 2
        scope = " ".join(detail["authorization_constraints"])
        for op in {op for op in MUTATION_VERBS if op not in authorized}:
            assert f"operations={op}" not in scope and f",{op}" not in scope
        assert len(json.dumps(offer, separators=(",", ":")).encode()) <= 450


SETTINGS = {
    "target": "Configurações da organização",
    "component": "settings_page",
}
INHERITED = (
    {
        "objective": "Explorar as configurações herdadas da organização pelos projetos.",
        "domains": ["saas"],
        "plan": [{**SETTINGS, "operations": ["update", "read"]}],
    },
    [
        {
            **SETTINGS,
            "text": "A política de retenção de anexos definida na organização aparece "
            "nos projetos com o selo 'Herdado'.",
            "operation": "read",
        },
        {
            **SETTINGS,
            "text": "Não está claro se um projeto pode sobrescrever o valor herdado: o "
            "campo aparece desabilitado com o meu perfil.",
            "operation": "read",
        },
        {
            **SETTINGS,
            "text": "Segundo a ajuda, alterações na organização valem apenas para os "
            "projetos que ainda usam o valor herdado.",
            "source": "requirement",
            "attribute": "inherited_scope",
        },
    ],
)


def test_conditional_catalog_offer_and_shortlist_keep_their_ceilings(tmp_path):
    """R2 section 7: one candidate <= 450 B, shortlist <= 2,500 B (TASK-081B)."""
    from bugatlas.response_budget import surface_bytes

    async def run() -> dict[str, Any]:
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=tmp_path / "index.db",
                session_store=tmp_path / "session.db",
                offer_store=tmp_path / "offers.db",
                telemetry_store=tmp_path / "telemetry.db",
                tool_profile="routine-3",
            )
        )
        async with create_connected_server_and_client_session(app) as client:
            opened = await client.call_tool(
                "start_exploration",
                {"environment": "Synthetic lab", **INHERITED[0]},
            )
            sid = opened.structuredContent["session_id"]
            body = await client.call_tool(
                "explore_next",
                {"session_id": sid, "limit": 5, "observations": INHERITED[1]},
            )
            return body.structuredContent

    body = asyncio.run(run())
    offers = body["candidates"]
    assert any(
        item["oracle"] == "catalog_pattern" and not item["ready"] for item in offers
    )
    for item in offers:
        assert len(json.dumps(item, separators=(",", ":")).encode()) <= 450
    assert surface_bytes(body) <= 2500
