"""Vetoes reach procedures and variations; relations without entity share a fact key."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from bugatlas.domain_intelligence import (
    authorized_text,
    classify,
    groundings,
    veto_terms,
)
from bugatlas.hypothesis_planner import (
    _domain_candidate,
    _relation_fact_key,
)
from bugatlas.investigation_memory import fact_key
from bugatlas.knowledge.catalog import load_catalog

ROOT = Path(__file__).resolve().parents[2]
TARGET_OPERATIONS = frozenset(
    {"create", "read", "update", "cancel", "filter", "delete"}
)


@pytest.fixture(scope="module")
def domains():
    return load_catalog(ROOT / "knowledge").domains


def record(ident, subject, *, component, operation, entity=None, target="Surveys"):
    item = SimpleNamespace(
        subject=subject,
        detail=None,
        value=None,
        state=None,
        basis=None,
        entity_id=entity,
        attribute=None,
        target=target,
        component=component,
        operation=operation,
        condition=None,
        dimensions=(),
        capability_status=None,
        provenance="observed",
        kind="behavior",
    )
    return SimpleNamespace(
        id=ident, observation=item, created_revision=2, updated_revision=2
    )


def offered(
    rule_id, domain, records, domains, vetoed=("import",), allowed=TARGET_OPERATIONS
):
    matches, _ = classify(["Surveys"], (domain,), domains)
    found = [g for g in groundings(matches, records) if g.rule.id == rule_id]
    assert found, rule_id
    return _domain_candidate(found[0], "Surveys", veto_terms(vetoed), allowed), found[0]


def test_conditional_step_keeps_only_its_authorized_alternative():
    vetoed = veto_terms(["import"])
    step = (
        "If import is authorized, import the file into a disposable area and compare "
        "field by field; otherwise inspect the file against the screen values."
    )
    assert (
        authorized_text(step, vetoed, TARGET_OPERATIONS)
        == "Inspect the file against the screen values."
    )
    assert (
        authorized_text("Export synthetic records.", vetoed, TARGET_OPERATIONS) is None
    )
    assert authorized_text("import of a policy file", vetoed, None) is None
    # An unrelated step, a plain "remove" and a list without the verb are untouched.
    assert authorized_text("Remove the filter and compare", vetoed, TARGET_OPERATIONS)
    assert (
        authorized_text(
            "Read it (list, detail, export, API).", vetoed, TARGET_OPERATIONS
        )
        == "Read it (list, detail, API)."
    )
    # With no authorized set known, only explicit vetoes act.
    assert authorized_text("Export synthetic records.", vetoed, None)


def test_audit_offer_has_no_import_variation_on_a_change_surface(domains):
    cited = (
        record(
            "OBS-1",
            "Registro de auditoria duplicado e rejeitado",
            component="form",
            operation="create",
        ),
    )
    plain, _ = offered(
        "SEC-004", "cybersecurity", cited, domains, vetoed=(), allowed=None
    )
    assert any("import" in (c.comparison or "") for c in plain.variations.cases)
    candidate, _ = offered("SEC-004", "cybersecurity", cited, domains)
    assert not any("import" in (c.comparison or "") for c in candidate.variations.cases)
    assert candidate.variations.cases  # the other variations stay


def test_roundtrip_offer_asks_for_no_export_and_keeps_the_file_inspection(domains):
    cited = (
        record(
            "OBS-2",
            "Há botão Pesquisa, Excluir e Exportar",
            component="data_table",
            operation="read",
        ),
    )
    candidate, _ = offered("UNIV-007", "universal", cited, domains)
    steps = candidate.procedure[1:-1]  # between the quoted facts and the open question
    assert steps == ("Inspect the file against the screen values.",)


def test_universal_read_list_drops_only_the_unauthorized_surface(domains):
    cited = (
        record(
            "OBS-3",
            "Edited record saved and shown",
            component="form",
            operation="update",
        ),
    )
    candidate, _ = offered("UNIV-001", "universal", cited, domains, vetoed=("export",))
    text = " ".join(candidate.procedure)
    assert "export" not in text.casefold()
    assert "(list, detail, search, API)" in text


def test_relation_without_entity_has_a_stable_fact_key():
    a = record(
        "OBS-a", "Empty filter says nothing", component="data_table", operation="filter"
    )
    b = record(
        "OBS-b",
        "Filter with a name lists rows",
        component="data_table",
        operation="filter",
    )
    key = _relation_fact_key((a, b))
    assert key is not None and key == _relation_fact_key((b, a))
    assert key == fact_key("relation", (a, b), by_view=False)
    other = record(
        "OBS-c", "Unrelated total", component="data_table", operation="filter"
    )
    assert _relation_fact_key((a, other)) != key
    # Entities that disagree name no single fact.
    x = record("OBS-x", "Total", component="form", operation="read", entity="order-1")
    y = record("OBS-y", "Total", component="form", operation="read", entity="order-2")
    assert _relation_fact_key((x, y)) is None
