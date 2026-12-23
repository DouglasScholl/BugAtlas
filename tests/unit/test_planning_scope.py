"""Closed planning scope for the opt-in routine contract."""

from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from bugatlas.knowledge import load_catalog
from bugatlas.routine_contract import Exclusions, Plan
from bugatlas.routine_workflow import planning_scope
from bugatlas.sessions.models import (
    SessionScope,
    Surface,
    Target,
    authorization_diagnostic,
    authorization_digest,
)
from bugatlas.sessions.store import SessionError

ROWS = TypeAdapter(Plan)
ROW = {"target": "Invoices", "component": "table", "operations": ["filter"]}


@pytest.fixture(scope="module")
def taxonomy():
    return load_catalog(Path(__file__).resolve().parents[2] / "knowledge").taxonomy


def test_interleaved_targets_and_condition_aliases(taxonomy):
    first = {**ROW, "conditions": ["empty_data", "stale_state"]}
    last = {
        **ROW,
        "conditions": ["stale_cart", "empty_catalog"],
        "component": "form",
        "operations": ["edit"],
    }
    rows = ROWS.validate_python([first, {**ROW, "target": "Archive"}, last])
    scope = planning_scope("Lab", rows, Exclusions(), taxonomy)
    invoices, archive = scope.targets
    assert invoices.allowed_pairs == (("data_table", "filter"), ("form", "update"))
    assert invoices.conditions == ("empty_data", "stale_state")
    assert not archive.permits_operation("form", "update")
    assert not invoices.permits_operation("data_table", "update")
    assert not invoices.discover_conditions and not invoices.discover_components


def test_target_and_row_limits(taxonomy):
    for count in (16, 17):
        plan = ROWS.validate_python(
            [{**ROW, "component": c} for c in list(taxonomy.components)[:count]]
        )
        if count == 16:
            assert (
                len(
                    planning_scope("Lab", plan, Exclusions(), taxonomy)
                    .targets[0]
                    .components
                )
                == 16
            )
        else:
            with pytest.raises(SessionError):
                planning_scope("Lab", plan, Exclusions(), taxonomy)
    for invalid in (
        [ROW] * 129,
        [{**ROW, "operations": ["read"] * 17}],
        [{**ROW, "component": "table\n"}],
    ):
        with pytest.raises(ValidationError):
            ROWS.validate_python(invalid)


def test_alias_veto_and_no_target_condition_union(taxonomy):
    for rows, deny in (
        ([{**ROW, "operations": ["edit"]}], Exclusions(operations=("update",))),
        (
            [{**ROW, "conditions": ["empty_data"]}],
            Exclusions(conditions=("empty_catalog",)),
        ),
        # The veto sees every row's conditions, not only the first one's.
        (
            [ROW, {**ROW, "component": "form", "conditions": ["empty_data"]}],
            Exclusions(conditions=("empty_data",)),
        ),
    ):
        with pytest.raises(SessionError):
            planning_scope("Lab", ROWS.validate_python(rows), deny, taxonomy)


@pytest.mark.parametrize(
    ("target", "operation", "veto", "allowed"),
    [
        # A shared preposition is not a shared subject.
        ("Ordem de serviço", "editar ordem", "alterar a tabela de preços", True),
        ("Status of order", "update order", "change the list of prices", True),
        # Near misses that must stay refused.
        ("Tabela de preços", "editar preço", "alterar a tabela de preços", False),
        ("Order status", "update order", "change the order status", False),
        ("Ordem de serviço", "excluir ordem", "delete", False),
        # Only a verb and a connective: a veto on the whole family.
        ("Ordem de serviço", "editar ordem", "editar para", False),
    ],
)
def test_a_veto_blocks_what_it_names_not_a_shared_preposition(
    taxonomy, target, operation, veto, allowed
):
    rows = ROWS.validate_python(
        [{"target": target, "component": "form", "operations": [operation]}]
    )
    deny = Exclusions(operations=(veto,))
    if allowed:
        scope = planning_scope("Lab", rows, deny, taxonomy)
        assert scope.excluded_operations
        return
    with pytest.raises(SessionError) as refused:
        planning_scope("Lab", rows, deny, taxonomy)
    assert refused.value.code == "authorization_conflict"


def surface(component, condition, target, operation="filter"):
    return Surface(
        target=target, component=component, operation=operation, condition=condition
    )


def test_a_condition_stays_on_its_own_row(taxonomy):
    rows = [
        {**ROW, "conditions": ["empty_data"], "discover_components": True},
        {**ROW, "component": "form", "discover_conditions": True},
        {**ROW, "component": "dashboard"},
    ]
    notes = []
    scope = planning_scope(
        "Lab",
        ROWS.validate_python(rows),
        Exclusions(conditions=("stale_state",)),
        taxonomy,
        also_targets=("Archive",),
        notes=notes,
    )
    assert sum("discover_components applies" in note for note in notes) == 1
    for target in scope.targets:
        assert target.conditions == ("empty_data",) and not target.discover_conditions
        allowed = {
            (component, condition)
            for component in ("data_table", "form", "dashboard")
            for condition in ("empty_data", "offline", "stale_state")
            if scope.permits(surface(component, condition, target.id))
        }
        assert allowed == {
            ("data_table", "empty_data"),
            ("form", "empty_data"),
            ("form", "offline"),
        }
        # Without a component only what holds on every row is allowed.
        assert not target.permits_condition(None, "empty_data")
        # A component found later gets no condition from the listed ones.
        assert not target.permits_condition("menu", "empty_data")
    refused = authorization_diagnostic(
        scope, surface("dashboard", "empty_data", scope.targets[0].id)
    )
    assert refused == "condition_not_authorized"
    assert SessionScope.model_validate_json(scope.model_dump_json()) == scope


@pytest.mark.parametrize(
    ("rows", "digest"),
    [
        ([ROW], "d1c0498cbf3ca4c597c5d167fb0e28012b2dd457b89adbdadd8d668804e71097"),
        (
            [
                {**ROW, "conditions": ["empty_data", "stale_state"]},
                {
                    **ROW,
                    "component": "form",
                    "operations": ["edit"],
                    "conditions": ["stale_cart", "empty_catalog"],
                },
            ],
            "88d21176390db0fbf55946b56fc7012c3186d72ac6e17f70eeef4b7a7a9eade7",
        ),
        (
            [
                {**ROW, "discover_components": True, "discover_conditions": True},
                {
                    **ROW,
                    "component": "form",
                    "discover_components": True,
                    "discover_conditions": True,
                },
            ],
            "2f62b0ffd541c27ad8c51e35f5e9e65916c384eff81b80ac9e4937e7ef878bc5",
        ),
    ],
)
def test_rows_that_agree_keep_their_earlier_digest(taxonomy, rows, digest):
    """Digests recorded before conditions could differ by row."""
    scope = planning_scope("Lab", ROWS.validate_python(rows), Exclusions(), taxonomy)
    assert authorization_digest("c", scope, "routine-3") == digest


def test_a_target_takes_sixteen_different_conditions(taxonomy):
    names = list(taxonomy.conditions)[:17]
    rows = [
        {**ROW, "conditions": names[:16]},
        {**ROW, "component": "form", "conditions": names[16:]},
    ]
    with pytest.raises(SessionError) as refused:
        planning_scope("Lab", ROWS.validate_python(rows), Exclusions(), taxonomy)
    assert refused.value.code == "invalid_scope" and "17" in str(refused.value)


@pytest.mark.parametrize(
    "broken",
    [
        {"conditions": ["a", "b"], "row_conditions": [["form", "a"]]},
        {"conditions": ["a"], "row_conditions": [["menu", "a"]]},
        {"discover_conditions": True, "row_condition_discovery": ["form"]},
        {"row_condition_discovery": ["menu"]},
    ],
)
def test_inconsistent_row_conditions_are_refused(broken):
    base = {"id": "x", "label": "X", "components": ["form"], "operations": ["read"]}
    with pytest.raises(ValidationError):
        Target.model_validate(base | broken)
