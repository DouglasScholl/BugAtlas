"""Deterministic target and vocabulary resolution (fictional fixtures)."""

import pytest

from bugatlas.sessions.models import SessionScope, Surface, Target
from bugatlas.sessions.references import (
    TargetResolver,
    canonical_target_id,
    canonical_term,
    reference_collisions,
    resolve_surface,
)
from bugatlas.sessions.store import SessionError


def workflow_scope() -> SessionScope:
    return SessionScope(
        environment="Fictional fixture",
        targets=(
            Target(
                id=canonical_target_id("Parcel ledger"),
                label="Parcel ledger",
                components=("data_table", "tabela_de_remessas"),
                operations=("filter", "sort"),
                conditions=("empty_data",),
            ),
            Target(
                id=canonical_target_id("Parcel detail"),
                label="Parcel detail",
                components=("detail_view",),
                operations=("read",),
            ),
        ),
        excluded_operations=("delete",),
        excluded_conditions=("connection_interruption",),
    )


@pytest.mark.parametrize(
    "reference",
    [
        canonical_target_id("Parcel ledger"),
        "Parcel ledger",
        "parcel ledger",
        "PARCEL-LEDGER",
        "parcel_ledger",
        "  Parcel   ledger ",
    ],
)
def test_id_label_and_normalized_forms_resolve_to_one_target(reference):
    target = TargetResolver(workflow_scope()).resolve(reference)
    assert target.id == canonical_target_id("Parcel ledger")


@pytest.mark.parametrize(
    "reference", ["Billing settings", "data_table", "Parcel", "parcel ledgers"]
)
def test_unknown_references_are_rejected_with_bounded_hints(reference):
    with pytest.raises(SessionError) as raised:
        TargetResolver(workflow_scope()).resolve(reference, field="target")
    assert raised.value.code == "authorization_unknown_target"
    assert raised.value.field == "target"
    assert raised.value.valid_references == (
        f"{canonical_target_id('Parcel ledger')} (Parcel ledger)",
        f"{canonical_target_id('Parcel detail')} (Parcel detail)",
    )


def legacy_scope() -> SessionScope:
    # A legacy low-level scope whose custom IDs collide with another label.
    return SessionScope(
        environment="Fictional fixture",
        targets=(
            Target(
                id="orders", label="Shipments", components=("t",), operations=("read",)
            ),
            Target(
                id="shipments", label="Orders", components=("t",), operations=("read",)
            ),
        ),
    )


@pytest.mark.parametrize("reference", ["orders", "Orders", "shipments", "SHIPMENTS"])
def test_id_label_collisions_are_ambiguous_not_guessed(reference):
    assert reference_collisions(legacy_scope().targets)
    with pytest.raises(SessionError) as raised:
        TargetResolver(legacy_scope()).resolve(reference)
    assert raised.value.code == "authorization_ambiguous_target"


def test_unique_legacy_ids_keep_working():
    scope = SessionScope(
        environment="Fictional fixture",
        targets=(
            Target(
                id="ticket_list",
                label="Tickets",
                components=("t",),
                operations=("read",),
            ),
        ),
    )
    resolver = TargetResolver(scope)
    assert resolver.resolve("ticket_list").id == "ticket_list"
    assert resolver.resolve("Tickets").id == "ticket_list"
    assert resolver.resolve_key("unknown_area") == "unknown_area"


def test_vocabulary_is_explicit_not_translated():
    # Custom and non-English labels keep their own key; no implicit translation.
    assert canonical_term("Tabela de remessas", "components") == "tabela_de_remessas"
    assert canonical_term("Tabela", "components") == "tabela"
    assert canonical_term("Filtrar", "operations") == "filtrar"
    # Established aliases only.
    assert canonical_term("table", "components") == "data_table"
    assert canonical_term("Clear filters", "operations") == "filter"
    assert canonical_term("reset filter", "operations") == "filter"
    # Bare reset/clear may mean persistent mutation and stay unmapped.
    assert canonical_term("reset", "operations") == "reset"
    assert canonical_term("clear", "operations") == "clear"


def test_context_surface_resolution_never_widens_scope():
    scope = workflow_scope()
    ledger = canonical_target_id("Parcel ledger")
    resolved = resolve_surface(
        scope, Surface(target="parcel_ledger", component="table", operation="sort")
    )
    assert (resolved.target, resolved.component, resolved.operation) == (
        ledger,
        "data_table",
        "sort",
    )
    assert scope.permits(resolved)
    # An alias that is not authorized for the target stays unchanged and out of scope.
    detail = resolve_surface(
        scope,
        Surface(target="parcel_detail", component="table", operation="clear_filters"),
    )
    assert detail.component == "table" and detail.operation == "clear_filters"
    assert not scope.permits(detail)
    # Excluded conditions stay excluded whatever the discovery policy.
    excluded = resolve_surface(
        scope,
        Surface(
            target=ledger,
            component="data_table",
            operation="filter",
            condition="connection_interruption",
        ),
    )
    assert not scope.permits(excluded)
