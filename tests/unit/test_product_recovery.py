"""TASK-068: tolerant vocabulary, domain knowledge and redundancy controls (fictional data)."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from bugatlas import vocabulary
from bugatlas.contextual import find_divergences, reading
from bugatlas.domain_intelligence import (
    brief,
    classify,
    concepts,
    declared_in,
    groundings,
)
from bugatlas.knowledge.catalog import load_catalog
from bugatlas.routine_workflow import executed_cases

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def domains():
    return load_catalog(ROOT / "knowledge").domains


def record(ident, subject, *, component="api", operation="read", value=None, **extra):
    fields = {
        "subject": subject,
        "detail": None,
        "value": value,
        "state": None,
        "entity_id": None,
        "attribute": None,
        "component": component,
        "operation": operation,
        "condition": None,
        "target": "target_a",
        "provenance": "observed",
        "capability_status": None,
        "dimensions": (),
    }
    fields.update(extra)
    return SimpleNamespace(
        id=ident,
        created_revision=2,
        updated_revision=2,
        observation=SimpleNamespace(**fields),
    )


def relation(ident, kind, *ids):
    return SimpleNamespace(
        id=ident, kind=kind, observation_ids=ids, provenance="observed"
    )


def test_relation_wording_never_fails():
    assert vocabulary.relation_kind("equivalent_paths") == ("equivalent_paths", False)
    kind, reinterpreted = vocabulary.relation_kind("something entirely new")
    assert kind == "related" and reinterpreted


def test_numbers_compare_numerically():
    assert reading("100") == reading("100.00") == reading("100,00")
    assert reading("100.00") != reading("90.00")
    assert reading("Draft") == reading("draft")


def test_same_component_value_divergence_is_named_with_a_shared_data_relation():
    a = record("OBS-a", "GET /orders list shows order 17 total", value="100.00")
    b = record("OBS-b", "GET /orders/17 shows total", value="90.00")
    found = find_divergences(
        (a, b), (relation("REL-1", "equivalent_paths", "OBS-a", "OBS-b"),)
    )
    assert len(found) == 1 and found[0].kind == "value"
    assert "100.00" in found[0].objective and "90.00" in found[0].objective
    # Without a relation and without a shared identifier, nothing is asserted.
    c = record("OBS-c", "Cart subtotal", value="90.00")
    assert find_divergences((a, c), ()) == ()


def test_inferred_identity_is_marked_as_a_hypothesis_not_observed():
    a = record("OBS-a", "Order 17 total in the list", value="100.00")
    b = record("OBS-b", "Order 17 total on the invoice", value="90.00")
    found = find_divergences((a, b), ())
    assert len(found) == 1 and not found[0].observed
    assert "inferred" in found[0].unknown


def test_declared_domains_first_unknown_kept_universal_last(domains):
    matches, unknown = classify(["A shop"], ("ecommerce", "library lending"), domains)
    assert [m.domain.id for m in matches] == ["ecommerce", "universal"]
    assert unknown == ("library lending",)


def test_inference_needs_two_distinct_concepts(domains):
    assert concepts(["order", "orders"]) == ("order",)
    matches, _ = classify(["orders and order history"], (), domains)
    assert [m.domain.id for m in matches] == ["universal"]
    matches, _ = classify(["ticket queue with SLA timers"], (), domains)
    assert matches[0].domain.id == "helpdesk" and matches[0].origin == "inferred"


def test_declaration_is_read_from_the_context_sentence():
    assert declared_in(["Explore x. Declared domains: ecommerce, helpdesk."]) == (
        "ecommerce",
        "helpdesk",
    )


def test_change_rules_need_an_observed_change_surface(domains):
    matches, _ = classify([], ("universal",), domains)
    read_only = (record("OBS-1", "Edited record saved and shown", component="form"),)
    assert all(g.rule.affinity != "change" for g in groundings(matches, read_only))
    changed = (
        record(
            "OBS-1",
            "Edited record saved and shown",
            component="form",
            operation="update",
        ),
    )
    assert any(g.rule.affinity == "change" for g in groundings(matches, changed))


def test_brief_separates_facts_from_questions(domains):
    matches, unknown = classify([], ("ecommerce",), domains)
    rows = (
        record(
            "OBS-1", "Cart shows coupon SAVE10 and subtotal", component="shopping_cart"
        ),
    )
    shown = brief(matches, unknown, rows)
    assert "Cart and order pricing" in shown["seen"]
    assert all(question.endswith("?") for question in shown["unknown"])
    assert all(item.startswith("If it offers") for item in shown.get("discover", []))


def test_reported_variations_map_to_case_ids():
    cases = (
        SimpleNamespace(
            id="VAR-0123456789abcdef0123", comparison="quantity change after a coupon"
        ),
        SimpleNamespace(id="VAR-fedcba9876543210fedc", comparison="fractional prices"),
    )
    assert executed_cases(("VAR-0123456789abcdef0123: metamorphic",), cases) == (
        "VAR-0123456789abcdef0123",
    )
    assert executed_cases(("quantity change after a coupon",), cases) == (
        "VAR-0123456789abcdef0123",
    )
    # Unmatched text is kept verbatim; nothing is marked executed on a guess.
    assert executed_cases(("page 2",), cases) == ("page 2",)


def test_domain_rule_ids_are_unique_and_safe(domains):
    ids = [rule.id for d in domains for c in d.capabilities for rule in c.rules]
    assert len(ids) == len(set(ids)) >= 40
    texts = " ".join(
        rule.procedure[0] for d in domains for c in d.capabilities for rule in c.rules
    ).casefold()
    assert "http" not in texts and "password" not in texts


def test_units_and_notation_stay_part_of_a_reading():
    assert reading("$100") != reading("€100")
    assert reading("1/2") != reading("12")
    assert reading("$100") == reading("$100.00")
    assert reading("2030-03-01") != reading("20300301")


def test_read_only_surface_never_gets_a_mutating_domain_procedure(domains):
    from bugatlas.domain_intelligence import mutates
    from bugatlas.hypothesis_planner import _domain_candidates

    matches, _ = classify([], ("ecommerce",), domains)
    rows = (
        record(
            "OBS-1",
            "Cart shows coupon SAVE10, 2 items and subtotal",
            component="shopping_cart",
        ),
    )
    candidates = _domain_candidates(matches, rows, "target_a")
    assert candidates
    for candidate in candidates:
        steps = candidate.procedure[1:-1]
        assert steps and not any(mutates(step) for step in steps), candidate.procedure
        assert not any(mutates(c.comparison or "") for c in candidate.variations.cases)
        assert candidate.prerequisites[0].startswith("Read-only surface")
