"""Audit of the paths TASK-072 changed, with combinations (fictional fixtures)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from test_relation_review_fixes import obs, planner, snapshot  # noqa: F401
from test_transversal_intelligence import (
    _mail,
    _orphans,
    _plan_with,
    pair,
)

from bugatlas.context import Query
from bugatlas.hypothesis_planner import HypothesisPlanner

TARGETS = ("left", "right")


def gaps(result: Any) -> list[Any]:
    return [c for c in result.candidates if "Async completion gap" in c.objective]


def with_fields(record: Any, **fields: Any) -> Any:
    return record.model_copy(
        update={"observation": record.observation.model_copy(update=fields)}
    )


# --- asynchronous states and documented deadlines -------------------------------------
ASYNC = [
    ("Job is processing after 2 minutes", "processing", False),
    ("Job is processing", "processing", False),
    (
        "Job is processing after 5 minutes (documented limit 10 minutes)",
        "processing",
        False,
    ),
    ("Job is processing after 15 minutes (documented limit 10 minutes)", "idle", True),
    ("Job is processing, exceeded the documented window", "idle", True),
    ("Job processando ha 3 minutos", "idle", False),
    ("Job processando ha 15 minutos, prazo documentado de 10 minutos", "idle", True),
    ("Job is no longer processing", "idle", True),
]


@pytest.mark.parametrize(("text", "state", "ready"), ASYNC)
def test_async_gap_is_ready_only_with_evidence_the_wait_is_over(
    planner: HypothesisPlanner,  # noqa: F811
    text: str,
    state: str,
    ready: bool,
) -> None:
    done, running = pair(
        "Update 9 shows completed in the history", text, "completed", state
    )
    result = _plan_with(planner, snapshot((done, running), targets=TARGETS))
    found = gaps(result)
    assert found, [c.objective for c in result.candidates]
    assert all((c.state == "ready") is ready for c in found), [
        (c.objective, c.state) for c in found
    ]


def test_a_superseded_in_flight_reading_does_not_hold_the_check(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    done, running = pair(
        "Update 9 shows completed in the history",
        "Component shows processing",
        "completed",
        "processing",
    )
    later = with_fields(
        running, subject="Component shows completed", state="completed"
    ).model_copy(
        update={"id": "OBS-" + "9" * 24, "created_revision": 5, "updated_revision": 5}
    )
    later = later.model_copy(update={"session_revision": 5})
    result = _plan_with(planner, snapshot((done, running, later), targets=TARGETS))
    found = gaps(result)
    assert not [c for c in found if running.id in c.observation_ids]


def test_a_newer_in_flight_reading_still_holds_the_check(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    done, running = pair(
        "Update 9 shows completed in the history",
        "Component shows completed",
        "completed",
        "completed",
    )
    newer = with_fields(
        running, subject="Component shows processing", state="processing"
    ).model_copy(
        update={
            "id": "OBS-" + "9" * 24,
            "created_revision": 5,
            "updated_revision": 5,
            "session_revision": 5,
        }
    )
    result = _plan_with(planner, snapshot((done, running, newer), targets=TARGETS))
    found = [c for c in gaps(result) if newer.id in c.observation_ids]
    assert found and all(c.state == "conditional" for c in found)


# --- comparability across targets -----------------------------------------------------
VIEWS = [
    (None, None, True),
    ("active only", "active only", True),
    ("active only", "archived only", False),
    ("no filter", None, True),
    ("last 7 days", "last 30 days", False),
]


@pytest.mark.parametrize(("left", "right", "comparable"), VIEWS)
def test_cross_target_views_decide_readiness(
    planner: HypothesisPlanner,  # noqa: F811
    left: str | None,
    right: str | None,
    comparable: bool,
) -> None:
    a, b, c = _mail(True)
    shot = snapshot(
        (with_fields(a, basis=left), with_fields(b, basis=right), c), targets=TARGETS
    )
    found = _orphans(_plan_with(planner, shot))
    assert found
    assert all((x.state == "ready") is comparable or x.state != "ready" for x in found)
    if not comparable:
        assert all(x.state != "ready" for x in found)


# --- request limits, combined ---------------------------------------------------------
LIMITS = [
    ({}, True),
    ({"allowed_components": ("list",)}, True),
    ({"allowed_components": ("form",)}, False),
    ({"allowed_operations": ("read",)}, True),
    ({"allowed_operations": ("filter",)}, False),
    (
        {
            "context": Query(
                components=("list",),
                operations=("read",),
                excluded_operations=("read",),
            )
        },
        False,
    ),
    (
        {
            "context": Query(
                components=("list",),
                operations=("read",),
                excluded_components=("list",),
            )
        },
        False,
    ),
]


@pytest.mark.parametrize(("limits", "offered"), LIMITS)
def test_request_limits_apply_to_cross_target_relations(
    planner: HypothesisPlanner,  # noqa: F811
    limits: dict[str, Any],
    offered: bool,
) -> None:
    shot = snapshot(_mail(True), targets=TARGETS)
    assert bool(_orphans(_plan_with(planner, shot, **limits))) is offered


@pytest.mark.parametrize("excluded_first", [True, False])
def test_exclusion_and_different_views_combine(
    planner: HypothesisPlanner,  # noqa: F811
    excluded_first: bool,
) -> None:
    a, b, c = _mail(True)
    shot = snapshot(
        (
            with_fields(a, basis="active only"),
            with_fields(b, basis="archived only"),
            c,
        ),
        targets=TARGETS,
    )
    first = _orphans(_plan_with(planner, shot))
    assert first and all(x.state != "ready" for x in first)
    ids = frozenset(x.id for x in first)
    again = _plan_with(planner, shot, ids if excluded_first else frozenset())
    assert bool(_orphans(again)) is (not excluded_first)


# --- identity and deduplication of relations -------------------------------------------
def test_a_reread_of_the_same_pair_is_one_check(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    a, b, c = _mail(True)
    reread = a.model_copy(
        update={
            "id": "OBS-" + "8" * 24,
            "session_revision": 6,
            "created_revision": 6,
            "updated_revision": 6,
            "fingerprint": "8" * 64,
        }
    )
    result = _plan_with(planner, snapshot((a, b, c, reread), targets=TARGETS))
    mailbox_user = [
        x
        for x in _orphans(result)
        if "Mailbox" in x.objective and "User" in x.objective
    ]
    assert len(mailbox_user) == 1, [x.objective for x in mailbox_user]
    assert len({x.id for x in result.candidates}) == len(result.candidates)


def test_the_same_pair_on_one_target_and_across_targets_is_not_duplicated(
    planner: HypothesisPlanner,  # noqa: F811
) -> None:
    result = _plan_with(planner, snapshot(_mail(True), targets=TARGETS))
    keys = [x.fact_key for x in _orphans(result)]
    assert len(keys) == len(set(keys))


# --- classification from the description ----------------------------------------------
@pytest.mark.parametrize(
    ("objective", "declared", "note"),
    [
        ("Explore a fictional console", (), False),
        ("Explore the invoice list", (), False),  # one generic word never classifies
        ("Explore a fictional console", ("email_collaboration",), True),
        ("Explore a fictional console", ("no_such_domain",), False),
        (
            "Explore mailboxes, users and DKIM selectors of a fictional console",
            (),
            True,
        ),
    ],
)
def test_opening_note_follows_the_description_and_never_invents(
    objective: str, declared: tuple[str, ...], note: bool
) -> None:
    from test_relation_review_fixes import DOMAINS

    from bugatlas.domain_classification import classify_evidence, opening_note

    text = opening_note(classify_evidence([objective], declared, DOMAINS, []))
    assert (text is not None) is note
    if text:
        assert "Understood from your description" in text
        assert len(text) <= 230


@pytest.mark.parametrize(
    ("record_fields", "scope_fields", "offered"),
    [
        ({}, {}, True),
        ({"condition": "archived"}, {"excluded_conditions": ("archived",)}, False),
        ({"condition": "archived"}, {}, False),  # a condition the target never listed
        ({"operation": "delete"}, {}, False),  # an operation the target never allowed
        ({"operation": "delete"}, {"excluded_operations": ("delete",)}, False),
    ],
)
def test_session_conditions_and_operations_bound_cross_target_relations(
    planner: HypothesisPlanner,  # noqa: F811
    record_fields: dict[str, Any],
    scope_fields: dict[str, Any],
    offered: bool,
) -> None:
    a, b, c = _mail(True)
    shot = snapshot((with_fields(a, **record_fields), b, c), targets=TARGETS)
    shot = shot.model_copy(update={"scope": shot.scope.model_copy(update=scope_fields)})
    assert bool(_orphans(_plan_with(planner, shot))) is offered
