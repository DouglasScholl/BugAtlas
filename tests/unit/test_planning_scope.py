"""Closed planning scope for the opt-in routine contract."""

from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from bugatlas.knowledge import load_catalog
from bugatlas.routine_contract import Exclusions, Plan
from bugatlas.routine_workflow import planning_scope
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
        (
            [ROW, {**ROW, "component": "form", "conditions": ["empty_data"]}],
            Exclusions(),
        ),
    ):
        with pytest.raises(SessionError):
            planning_scope("Lab", ROWS.validate_python(rows), deny, taxonomy)
