"""Readings that deny a pattern's precondition, and names of records (TASK-081C).

Two holdout misses of TASK-081B, generalized:

* a scheduled-revision pattern was offered ready although the readings said
  there is no separate draft (its precondition) — the readings must be able to
  deny, leave unknown, or confirm a precondition;
* a side-effect pattern was offered for a reply template whose *name* was
  "Refund request" — the name of a record is a label, not evidence of what the
  product does.

Synthetic contexts only; every case runs through the routine-3 MCP tools.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server

ROOT = Path(__file__).resolve().parents[2]


def _titles() -> dict[str, str]:
    titles: dict[str, str] = {}
    for path in sorted((ROOT / "knowledge" / "patterns").rglob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        found = re.search(r"^id:\s*(\S+)", text, re.MULTILINE)
        name = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
        if found and name:
            clean = name.group(1).strip().strip("'\"").rstrip(".").lower()
            titles[f"check whether {clean}"] = found.group(1)
    return titles


TITLES = _titles()


def pattern_of(offer: dict[str, Any]) -> str | None:
    title = str(offer.get("title", "")).lower()
    return next(
        (pid for prefix, pid in TITLES.items() if title.startswith(prefix)), None
    )


def offers(
    tmp_path: Path,
    start: dict[str, Any],
    facts: list[dict[str, Any]],
    limit: int = 5,
    earlier: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Catalog offers by pattern id, each with its compact entry and detail.

    ``earlier`` readings are recorded in a previous call, so they are older.
    """

    async def run() -> dict[str, dict[str, Any]]:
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
            if earlier:
                first = await client.call_tool(
                    "explore_next",
                    {"session_id": sid, "limit": limit, "observations": earlier},
                )
                assert not first.isError, first.content
            body = await client.call_tool(
                "explore_next",
                {"session_id": sid, "limit": limit, "observations": facts},
            )
            assert not body.isError, body.content
            found: dict[str, dict[str, Any]] = {}
            for item in body.structuredContent.get("candidates", []):
                pattern = pattern_of(item)
                if pattern is None:
                    continue
                shown = await client.call_tool(
                    "explore_next", {"session_id": sid, "detail": item["id"]}
                )
                found[pattern] = {
                    **item,
                    "detail": (shown.structuredContent or {}).get("detail", {}),
                }
            return found

    return asyncio.run(run())


def fact(
    text: str, target: str, operation: str = "read", **extra: Any
) -> dict[str, Any]:
    return {
        "text": text,
        "target": target,
        "component": "workflow",
        "operation": operation,
        **extra,
    }


# --- H26: a precondition the readings deny, leave open, or confirm -------------

NOTICES_PT = {
    "objective": "Explorar a publicação agendada de avisos da intranet.",
    "plan": [
        {
            "target": "Avisos",
            "component": "workflow",
            "operations": ["update", "submit", "read"],
        }
    ],
    "domains": ["document_management"],
}
NOTICES_EN = {
    "objective": "Explore scheduled publishing of intranet notices.",
    "plan": [
        {
            "target": "Notices",
            "component": "workflow",
            "operations": ["update", "submit", "read"],
        }
    ],
    "domains": ["document_management"],
}
SCHEDULED_PT = fact(
    "O aviso AV-7 tem publicação agendada para segunda às 9h.", "Avisos"
)
SCHEDULED_EN = fact("Notice N-7 has a scheduled publish for Monday at 9am.", "Notices")
REVISION = "STATE-015"


def test_a_portuguese_reading_that_denies_the_draft_drops_the_pattern(tmp_path):
    found = offers(
        tmp_path,
        NOTICES_PT,
        [
            SCHEDULED_PT,
            fact(
                "Não há rascunho separado; a edição grava direto no aviso publicado.",
                "Avisos",
                "update",
            ),
        ],
    )
    assert REVISION not in found


def test_b_english_reading_that_denies_the_draft_drops_the_pattern(tmp_path):
    found = offers(
        tmp_path,
        NOTICES_EN,
        [
            SCHEDULED_EN,
            fact(
                "The editor does not keep drafts; every save changes the live notice.",
                "Notices",
                "update",
            ),
        ],
    )
    assert REVISION not in found


def test_c_confirmed_draft_keeps_the_pattern_ready(tmp_path):
    found = offers(
        tmp_path,
        NOTICES_EN,
        [
            SCHEDULED_EN,
            fact(
                "N-7 has a published revision and a later draft with new text.",
                "Notices",
                "update",
            ),
        ],
    )
    assert found[REVISION]["ready"] is True


def test_d_unknown_draft_is_not_presumed(tmp_path):
    found = offers(tmp_path, NOTICES_EN, [SCHEDULED_EN])
    assert REVISION not in found or found[REVISION]["ready"] is False


def test_e_doubt_about_drafts_is_not_confirmation(tmp_path):
    found = offers(
        tmp_path,
        NOTICES_PT,
        [SCHEDULED_PT, fact("Talvez exista rascunho do aviso.", "Avisos", "update")],
    )
    assert REVISION not in found or found[REVISION]["ready"] is False


def test_f_newer_observation_outweighs_older_documentation(tmp_path):
    found = offers(
        tmp_path,
        NOTICES_EN,
        [
            fact(
                "After editing N-7 the page shows a draft beside the published revision.",
                "Notices",
                "update",
            ),
        ],
        earlier=[
            SCHEDULED_EN,
            fact(
                "The help page says there are no drafts.",
                "Notices",
                source="requirement",
            ),
        ],
    )
    assert found[REVISION]["ready"] is True


def test_f_older_observation_against_newer_documentation_stays_open(tmp_path):
    found = offers(
        tmp_path,
        NOTICES_EN,
        [
            fact(
                "The help page says there are no drafts.",
                "Notices",
                source="requirement",
            ),
        ],
        earlier=[
            SCHEDULED_EN,
            fact(
                "After editing N-7 the page shows a draft beside the published revision.",
                "Notices",
                "update",
            ),
        ],
    )
    assert REVISION not in found or found[REVISION]["ready"] is False


def test_g_denying_another_action_keeps_the_draft_evidence(tmp_path):
    found = offers(
        tmp_path,
        NOTICES_PT,
        [
            SCHEDULED_PT,
            fact(
                "AV-7 tem uma revisão publicada e um rascunho posterior com texto novo.",
                "Avisos",
                "update",
            ),
            fact("A tela não permite alterar o horário agendado.", "Avisos"),
        ],
    )
    assert found[REVISION]["ready"] is True


def test_h_a_denial_on_another_target_does_not_drop_the_pattern(tmp_path):
    start = {
        **NOTICES_EN,
        "plan": [
            *NOTICES_EN["plan"],
            {"target": "Banners", "component": "workflow", "operations": ["read"]},
        ],
    }
    found = offers(
        tmp_path,
        start,
        [
            SCHEDULED_EN,
            fact("Banners have no drafts.", "Banners"),
            fact(
                "N-7 has a published revision and a later draft with new text.",
                "Notices",
                "update",
            ),
        ],
    )
    assert found[REVISION]["ready"] is True


# --- H20: a record's name is a label, not a capability ---------------------------

COMMERCE_PATTERNS = {"RULE-003", "RULE-006", "RULE-009", "STATE-005"}


def macros(target: str, objective: str) -> dict[str, Any]:
    return {
        "objective": objective,
        "plan": [
            {
                "target": target,
                "component": "data_table",
                "operations": ["read", "update"],
            }
        ],
        "domains": ["helpdesk"],
    }


def row(
    text: str, target: str, operation: str = "read", **extra: Any
) -> dict[str, Any]:
    return {
        "text": text,
        "target": target,
        "component": "data_table",
        "operation": operation,
        **extra,
    }


def no_ready_name_evidence(found: dict[str, dict[str, Any]]) -> None:
    assert not set(found) & COMMERCE_PATTERNS
    assert not any(item["ready"] for item in found.values()), found


def test_h20_a_english_template_name_pulls_no_pattern(tmp_path):
    target = "Canned responses"
    found = offers(
        tmp_path,
        macros(target, "Explore the canned response list in the agent console."),
        [
            row(
                "One response is named 'Refund request - first reply'; responses "
                "hold only a subject and body.",
                target,
            ),
            row("There are no prices, orders or payment fields in this list.", target),
            row(
                "I edited the body of the 'Refund request' response and saved; the "
                "list shows the new preview.",
                target,
                "update",
            ),
        ],
    )
    no_ready_name_evidence(found)


def test_h20_b_portuguese_template_name_pulls_no_pattern(tmp_path):
    target = "Respostas prontas"
    found = offers(
        tmp_path,
        macros(target, "Explorar a lista de respostas prontas do suporte."),
        [
            row(
                "Um modelo se chama 'Solicitação de reembolso'; modelos têm só "
                "assunto e corpo.",
                target,
            ),
            row("Não há valores, pedidos ou pagamentos nesta área.", target),
            row(
                "Editei o corpo do modelo 'Solicitação de reembolso' e salvei; a "
                "lista mostra a prévia atualizada.",
                target,
                "update",
            ),
        ],
    )
    no_ready_name_evidence(found)


def test_h20_c_a_real_refund_operation_keeps_commerce_knowledge(tmp_path):
    found = offers(
        tmp_path,
        {
            "objective": "Check refunds of paid orders",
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
            fact(
                "Order ORD-3 was paid with a 10% discount code; the Refund action "
                "reverses the settled payment",
                "Orders",
                entity="ord-3",
            ),
            fact(
                "Refunds are issued at the original paid price",
                "Orders",
                source="requirement",
            ),
        ],
    )
    assert "RULE-009" in found


def test_h20_d_record_named_after_an_operation_is_not_that_operation(tmp_path):
    found = offers(
        tmp_path,
        macros("Etiquetas", "Explorar a lista de etiquetas do suporte."),
        [
            row(
                "O registro chamado Cancelamento de pedido permite editar o nome.",
                "Etiquetas",
                "update",
            ),
            row("A lista mostra o histórico de nomes da etiqueta.", "Etiquetas"),
        ],
    )
    assert not set(found) & COMMERCE_PATTERNS


def test_h20_e_capabilities_of_another_module_do_not_transfer(tmp_path):
    start = macros("Macros", "Explore macros next to the billing module.")
    start["plan"] = [
        *start["plan"],
        {"target": "Billing", "component": "workflow", "operations": ["read"]},
    ]
    found = offers(
        tmp_path,
        start,
        [
            fact(
                "Billing reverses settled payments when a refund is issued.", "Billing"
            ),
            row("The macro named 'Refund request' holds only text.", "Macros"),
            row("I edited the macro text and saved.", "Macros", "update"),
        ],
    )
    assert not set(found) & COMMERCE_PATTERNS


def test_h20_f_quoted_button_tied_to_a_refund_still_counts(tmp_path):
    from bugatlas.reading_terms import affirmed_stems, unnamed

    text = "Clicking the 'Refund' button reverses the settled payment of ORD-3."
    assert unnamed(text) == text
    assert "refun" in affirmed_stems(text)


def test_h20_g_a_list_item_name_alone_is_not_ready_evidence(tmp_path):
    found = offers(
        tmp_path,
        macros("Queue", "Explore the queue list."),
        [row("The list has an item named Refund request.", "Queue")],
    )
    assert not set(found) & COMMERCE_PATTERNS
    assert not any(item["ready"] for item in found.values())


def test_h20_h_later_refund_evidence_on_the_target_is_read(tmp_path):
    from bugatlas.reading_terms import affirmed_stems, stems

    readings = (
        "The macro named 'Refund request' holds only text. "
        "The Refund action on ORD-3 reverses the settled payment."
    )
    said = affirmed_stems(readings)
    assert stems("refund reverses settled payment") <= said
