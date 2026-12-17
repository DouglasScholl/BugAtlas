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

from bugatlas.context import Query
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


def _mail(owner: bool) -> tuple[Any, ...]:
    return (
        obs(
            1,
            "Mailbox list shows an owner column"
            if owner
            else "Mailbox list shows 12 mailboxes",
            target="left",
            component="list",
            operation="read",
            entity_id="mailboxes",
            attribute="count",
            value=12,
        ),
        obs(
            2,
            "User list shows 12 users",
            target="right",
            component="list",
            operation="read",
            entity_id="users",
            attribute="count",
            value=12,
        ),
        obs(
            3,
            "Domain shows a DKIM selector configured",
            target="left",
            component="list",
            operation="read",
        ),
    )


def _orphans(result: Any) -> list[Any]:
    return [c for c in result.candidates if "Orphan reference" in c.objective]


def test_cross_target_relation_needs_a_link_not_shared_vocabulary(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    linked = plan(planner, snapshot(_mail(True), targets=("left", "right")))
    assert _orphans(linked), titles(linked)
    unlinked = plan(planner, snapshot(_mail(False), targets=("left", "right")))
    assert not _orphans(unlinked), titles(unlinked)


def test_cross_target_relation_never_widens_the_scope(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    result = plan(planner, snapshot(_mail(True), targets=("left",)))
    for c in _orphans(result):
        assert c.target_id in {None, "left"}


def _plan_with(
    planner: HypothesisPlanner,  # noqa: F811
    shot: Any,
    exclude: frozenset[str] = frozenset(),
    **query_fields: Any,
) -> Any:
    from bugatlas.context import Query
    from bugatlas.hypothesis_models import HypothesisQuery
    from bugatlas.hypothesis_planner import generate_session_hypotheses

    class Reader:
        def observation_snapshot(self, session_id: str) -> Any:
            return shot

    query = HypothesisQuery(
        objective="Explore the mail console.",
        context=Query(components=("list",), operations=("read",)),
        allowed_operations=("read",),
        limit=10,
        detail="detailed",
    )
    if query_fields:
        query = query.model_copy(update=query_fields)
    return generate_session_hypotheses(
        planner, Reader(), "synthetic", query, exclude_candidate_ids=exclude
    )


def test_cross_target_relation_with_different_views_is_conditional(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    left, right, third = _mail(True)
    left = left.model_copy(
        update={
            "observation": left.observation.model_copy(update={"basis": "active only"})
        }
    )
    right = right.model_copy(
        update={
            "observation": right.observation.model_copy(
                update={"basis": "archived only"}
            )
        }
    )
    result = _plan_with(
        planner, snapshot((left, right, third), targets=("left", "right"))
    )
    found = _orphans(result)
    assert found
    assert all(c.state != "ready" for c in found), [
        (c.objective, c.state) for c in found
    ]
    assert all(any("different views" in p for p in c.prerequisites) for c in found)


def test_excluded_cross_target_candidate_is_not_offered_again(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    shot = snapshot(_mail(True), targets=("left", "right"))
    first = _orphans(_plan_with(planner, shot))
    assert first
    ids = frozenset(c.id for c in first)
    again = _plan_with(planner, shot, ids)
    assert not [c for c in again.candidates if c.id in ids]


def test_cross_target_relation_respects_request_component_scope(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    shot = snapshot(_mail(True), targets=("left", "right"))
    assert _orphans(_plan_with(planner, shot))
    outside = _plan_with(planner, shot, allowed_components=("form",))
    assert not _orphans(outside), titles(outside)
    excluded = _plan_with(
        planner,
        shot,
        context=Query(
            components=("list",), operations=("read",), excluded_components=("list",)
        ),
    )
    assert not _orphans(excluded), titles(excluded)


def test_cross_target_relation_honors_target_capability_evidence(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    mail = _mail(True)
    shot = snapshot(mail, targets=("left", "right"))
    assert _orphans(_plan_with(planner, shot))
    absent = obs(
        9,
        "list",
        kind="feature",
        capability_status="absent",
        target="right",
        component="list",
    )
    result = _plan_with(planner, snapshot((*mail, absent), targets=("left", "right")))
    assert not [c for c in _orphans(result) if c.state == "ready"], [
        (c.objective, c.state) for c in _orphans(result)
    ]


def test_cross_target_relation_on_a_discovered_component_is_kept(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    shot = snapshot(
        tuple(
            o.model_copy(
                update={
                    "observation": o.observation.model_copy(
                        update={"component": "grid"}
                    )
                }
            )
            for o in _mail(True)
        ),
        targets=("left", "right"),
    )
    scope = shot.scope.model_copy(
        update={
            "targets": tuple(
                t.model_copy(update={"discover_components": True})
                for t in shot.scope.targets
            )
        }
    )
    shot = shot.model_copy(update={"scope": scope})
    result = _plan_with(planner, shot)
    assert _orphans(result), titles(result)
    # An explicit request restriction still wins over discovery.
    assert not _orphans(_plan_with(planner, shot, allowed_components=("form",)))
