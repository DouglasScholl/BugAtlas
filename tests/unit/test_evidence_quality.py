"""Evidence quality and investigation memory on fictional readings (TASK-069)."""

from __future__ import annotations

from types import SimpleNamespace

from bugatlas.evidence_quality import assess, is_empty, stability, view
from bugatlas.investigation_memory import fact_key, newer_readings


def reading(
    ident: str,
    revision: int,
    *,
    value: str | None = None,
    detail: str = "",
    subject: str = "Policy grid",
    state: str | None = None,
    basis: str | None = None,
    entity: str | None = "policy-1",
    attribute: str | None = "policy grid rows",
):
    item = SimpleNamespace(
        subject=subject,
        detail=detail,
        value=value,
        state=state,
        basis=basis,
        entity_id=entity,
        attribute=attribute,
        target="Policies",
        component="grid",
        operation="read",
        provenance="observed",
    )
    return SimpleNamespace(
        id=ident, observation=item, created_revision=revision, updated_revision=revision
    )


def test_loading_read_is_transient_and_settled_read_is_settled() -> None:
    assert (
        stability(reading("a", 1, detail="Grid still loading", value="0"))
        == "transient"
    )
    assert (
        stability(reading("b", 2, detail="Loaded", basis="after the response"))
        == "settled"
    )
    assert stability(reading("c", 3, value="4")) == "unspecified"


def test_empty_detection() -> None:
    assert is_empty(reading("a", 1, value="0"))
    assert not is_empty(reading("b", 1, value="8"))


def test_view_ignores_load_words_but_keeps_filters() -> None:
    plain = view(reading("a", 1, basis="no filter, after the response"))
    other = view(reading("b", 1, basis="status Open, after the response"))
    assert plain == ""
    assert other == "status open"


def test_later_capture_supersedes_transient_empty_read() -> None:
    early = reading("a", 1, value="0", detail="Grid empty while loading")
    late = reading("b", 2, value="8", basis="after the response")
    quality = assess((early, late))
    assert "a" in quality.superseded
    assert quality.current((early, late)) == (late,)


def test_settled_empty_is_not_superseded_by_same_revision() -> None:
    first = reading("a", 1, value="0", basis="after the response")
    second = reading("b", 1, value="0", basis="after the response")
    assert not assess((first, second)).superseded


def test_settled_conflict_is_kept_and_flagged() -> None:
    first = reading("a", 1, value="3", basis="after the response")
    second = reading("b", 2, value="5", basis="after the response")
    quality = assess((first, second))
    assert "a" not in quality.superseded
    assert quality.changed


def test_fact_key_is_stable_across_titles_and_surfaces_order() -> None:
    a = reading("a", 1, value="8")
    b = reading("b", 2, value="8", detail="Different wording entirely")
    assert fact_key("count_vs_items", [a]) == fact_key("count_vs_items", [b])
    assert fact_key("count_vs_items", [a]) != fact_key("reference_integrity", [a])


def test_newer_reading_that_differs_reopens_and_same_reading_does_not() -> None:
    old = reading("a", 1, value="0", basis="after the response")
    same = reading("b", 2, value="0", basis="after the response")
    changed = reading("c", 3, value="8", basis="after the response")
    assert not newer_readings((old,), (old, same), 1)
    assert "c" in newer_readings((old,), (old, same, changed), 1)


def test_completed_loading_phrases_are_settled_and_not_loaded_is_transient() -> None:
    assert stability(reading("a", 1, basis="finished loading")) == "settled"
    assert stability(reading("b", 1, basis="loading finished")) == "settled"
    assert stability(reading("c", 1, basis="not loaded yet")) == "transient"


def test_zero_value_is_not_an_empty_collection() -> None:
    balance = reading("a", 1, value="0", subject="Balance", attribute="closing balance")
    rows = reading("b", 1, value="0", attribute="policy grid rows")
    assert not is_empty(balance)
    assert is_empty(rows)


def test_settled_reread_with_same_value_supersedes_transient_capture() -> None:
    early = reading("a", 1, value="0", detail="still loading")
    late = reading("b", 2, value="0", basis="after the response")
    assert "a" in assess((early, late)).superseded


def test_unrelated_attribute_does_not_reopen_a_checked_count() -> None:
    count = reading("a", 1, value="8", basis="after the response")
    price = reading("p", 2, value="50", attribute="price", basis="after the response")
    assert not newer_readings((count,), (count, price), 1)


def test_currency_change_is_a_different_reading() -> None:
    old = reading("a", 1, value="$100", basis="after the response")
    new = reading("b", 2, value="€100", basis="after the response")
    assert "b" in newer_readings((old,), (old, new), 1)
    plain = reading("c", 2, value="100.00", basis="after the response")
    same = reading("d", 1, value="100", basis="after the response")
    assert not newer_readings((same,), (same, plain), 1)


def test_attributes_of_one_entity_keep_separate_fact_keys() -> None:
    balance = reading("a", 1, value="5", attribute="balance", entity="invoice-1")
    quantity = reading("b", 1, value="5", attribute="quantity", entity="invoice-1")
    assert fact_key("value_across_surfaces", [balance]) != fact_key(
        "value_across_surfaces", [quantity]
    )
    other_surface = reading("c", 2, value="6", attribute="balance", entity="invoice-1")
    assert fact_key("value_across_surfaces", [balance]) == fact_key(
        "value_across_surfaces", [other_surface]
    )


def test_units_are_not_converted_and_equal_units_stay_equal() -> None:
    kg = reading("a", 1, value="100 kg", basis="after the response")
    grams = reading("b", 2, value="100 g", basis="after the response")
    assert "b" in newer_readings((kg,), (kg, grams), 1)
    again = reading("c", 2, value="100 kg", basis="after the response")
    assert not newer_readings((kg,), (kg, again), 1)


def test_currency_change_on_same_entity_and_attribute_is_noticed_as_change() -> None:
    old = reading("a", 1, value="$100", basis="after the response")
    new = reading("b", 2, value="€100", basis="after the response")
    assert assess((old, new)).changed


def test_fact_key_without_entity_or_attribute_is_stable_and_distinct() -> None:
    bare_a = reading(
        "a", 1, value="3", entity=None, attribute=None, subject="Open items"
    )
    bare_b = reading(
        "b", 2, value="4", entity=None, attribute=None, subject="Open items"
    )
    other = reading(
        "c", 1, value="3", entity=None, attribute=None, subject="Closed items"
    )
    key = fact_key("count_vs_items", [bare_a])
    assert key == fact_key("count_vs_items", [bare_b])
    assert key != fact_key("count_vs_items", [other])
    no_attr = reading("d", 1, value="3", attribute=None, entity="invoice-1")
    with_attr = reading("e", 1, value="3", attribute="balance", entity="invoice-1")
    assert fact_key("count_vs_items", [no_attr]) != fact_key(
        "count_vs_items", [with_attr]
    )
