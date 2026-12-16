"""Transversal mechanisms, cross-target relations and opening context (TASK-072, fictional)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from test_relation_review_fixes import (
    DOMAINS,
    obs,
    plan,
    planner,  # noqa: F401  (fixture)
    snapshot,
)

from bugatlas.domain_classification import classify_evidence, opening_note
from bugatlas.hypothesis_planner import HypothesisPlanner
from bugatlas.knowledge.catalog import check_domains


def titles(result: Any) -> list[str]:
    return [c.objective for c in result.candidates]


def pair(
    a: str, b: str, sa: str | None = None, sb: str | None = None, **extra: Any
) -> tuple[Any, ...]:
    return (
        obs(
            1,
            a,
            target="left",
            component="list",
            operation="read",
            entity_id="Item 7",
            attribute="status",
            state=sa,
            **extra,
        ),
        obs(
            2,
            b,
            target="right",
            component="list",
            operation="read",
            entity_id="Item 7",
            attribute="status",
            state=sb,
            **extra,
        ),
    )


MECHANISMS = [
    (
        "Async completion gap",
        "Update 9 shows completed in the history",
        "Component stays in maintenance",
        "completed",
        "maintenance",
    ),
    (
        "Expiry state",
        "Resource was renewed until March 1",
        "Resource banner says it expired",
        "renewed",
        "expired",
    ),
    (
        "Copy freshness",
        "Primary record shows a new name",
        "Replica copy still shows the old name",
        "current",
        "stale",
    ),
]


@pytest.mark.parametrize(("rule", "a", "b", "sa", "sb"), MECHANISMS)
def test_mechanism_is_proposed_without_domain_declaration(
    planner: HypothesisPlanner,  # noqa: F811
    rule: str,
    a: str,
    b: str,
    sa: str,
    sb: str,
) -> None:
    result = plan(planner, snapshot(pair(a, b, sa, sb), targets=("left", "right")))
    assert any(rule in t for t in titles(result)), titles(result)


def test_in_flight_reading_is_conditional_not_ready(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    result = plan(
        planner,
        snapshot(
            pair(
                "Update 9 shows completed in the history",
                "Component shows processing",
                "completed",
                "processing",
            ),
            targets=("left", "right"),
        ),
    )
    gap = [c for c in result.candidates if "completion" in c.objective.lower()]
    assert all(c.state != "ready" for c in gap), [(c.objective, c.state) for c in gap]


def test_no_defect_is_asserted_from_hypotheses(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    result = plan(
        planner,
        snapshot(
            pair("List A shows 5 items", "List B shows 4 items", None, None),
            targets=("left", "right"),
        ),
    )
    for c in result.candidates:
        assert "defect confirmed" not in c.objective.lower()


def test_rule_refs_point_to_existing_patterns() -> None:
    domains = [("d", d) for d in DOMAINS]
    refs = {
        ref
        for _, d in domains
        for c in d.capabilities
        for r in c.rules
        for ref in r.refs
    }
    assert {"RECOV-006", "SYNC-001", "DATA-016"} <= refs
    issues = check_domains(domains, refs)
    assert not [i for i in issues if i.code == "unknown_pattern"]


def test_unknown_ref_is_rejected() -> None:
    domains = [("d", d) for d in DOMAINS]
    issues = check_domains(domains, set())
    assert any(i.code == "unknown_pattern" for i in issues)


def test_opening_note_reuses_declared_domains() -> None:
    result = classify_evidence(
        ["Explore a fictional mail console"], ("email_collaboration",), DOMAINS, []
    )
    note = opening_note(result)
    assert note and "Understood from your description" in note
    assert len(note) <= 260


def test_opening_note_is_silent_when_nothing_is_recognized() -> None:
    result = classify_evidence(["Explore a fictional console"], (), DOMAINS, [])
    assert opening_note(result) is None
