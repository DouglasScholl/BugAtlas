"""Relational hypotheses stay one investigation over every cited surface (I1)."""

from types import SimpleNamespace

from bugatlas import recommendation
from bugatlas.exploration_workflow import _candidate_surface, _unanchored_reason
from bugatlas.hypothesis_planner import _relationship_candidates
from bugatlas.sessions.models import SessionScope, Target
from bugatlas.sessions.observations import (
    Observation,
    ObservationDraft,
    ObservationSnapshot,
    Relationship,
)


def _scope(**extra: object) -> SessionScope:
    return SessionScope(
        environment="fictional lab",
        targets=(
            Target(
                id="alpha",
                label="Alpha",
                components=("list", "form"),
                operations=("read", "update"),
            ),
            Target(
                id="beta", label="Beta", components=("report",), operations=("read",)
            ),
        ),
        **extra,
    )


def _obs(index: int, **fields: str) -> Observation:
    return Observation(
        id="OBS-" + str(index) * 24,
        session_revision=1,
        created_revision=1,
        updated_revision=1,
        observation=ObservationDraft(subject=f"fixture {index}", **fields),
        fingerprint=str(index) * 64,
    )


def _candidate(scope: SessionScope, *records: Observation):
    relationship = Relationship(
        id="REL-" + "1" * 24,
        session_revision=1,
        created_revision=1,
        updated_revision=1,
        kind="shared_data",
        observation_ids=tuple(item.id for item in records),
        provenance="observed",
        fingerprint="1" * 64,
    )
    snapshot = ObservationSnapshot(
        session_revision=1,
        charter="fictional",
        scope=scope,
        observations=records,
        relationships=(relationship,),
    )
    item = _relationship_candidates(records, (relationship,))[0]
    return item, snapshot, _candidate_surface(item, snapshot, scope, ())


LIST = {"target": "alpha", "component": "list", "operation": "read"}
FORM = {"target": "alpha", "component": "form", "operation": "update"}
REPORT = {"target": "beta", "component": "report", "operation": "read"}


def test_relation_across_targets_is_anchored_and_keeps_every_surface() -> None:
    item, _, surface = _candidate(_scope(), _obs(1, **LIST), _obs(2, **REPORT))

    assert surface is not None and (surface.target, surface.component) == (
        "alpha",
        "list",
    )
    assert item.target_id is None
    assert len(item.observation_ids) == 2
    assert "alpha/list/read; beta/report/read" in item.applicability_rationale
    assert any("beta/report/read" in step for step in item.procedure)


def test_relation_across_components_of_one_target_is_anchored() -> None:
    item, _, surface = _candidate(_scope(), _obs(1, **LIST), _obs(2, **FORM))

    assert surface is not None and surface.component == "form"  # deterministic primary
    assert "alpha/form/update; alpha/list/read" in item.applicability_rationale


def test_relation_within_one_surface_is_unchanged() -> None:
    item, _, surface = _candidate(_scope(), _obs(1, **LIST), _obs(2, **LIST))

    assert surface is not None and surface.operation == "read"
    assert "Related surfaces" not in item.applicability_rationale
    assert not any("related surface" in step for step in item.procedure)


def test_incomplete_surface_blocks_without_losing_content() -> None:
    item, _, surface = _candidate(_scope(), _obs(1, **LIST), _obs(2, target="alpha"))

    assert surface is None
    assert len(item.observation_ids) == 2 and item.procedure


def test_out_of_scope_secondary_surface_blocks_the_whole_hypothesis() -> None:
    for scope in (
        _scope(excluded_targets=("beta",)),
        _scope(excluded_operations=("update",)),
    ):
        _, _, surface = _candidate(
            scope, _obs(1, **LIST), _obs(2, **REPORT), _obs(3, **FORM)
        )
        assert surface is None
    _, _, surface = _candidate(
        _scope(), _obs(1, **LIST), _obs(2, condition="Unlisted State", **REPORT)
    )
    assert surface is None  # a condition outside the target's scope is not widened


def test_shortlist_eligibility_follows_anchoring() -> None:
    bundle = SimpleNamespace(
        contexts=[SimpleNamespace(context=SimpleNamespace(surfaces=()))],
        session=SimpleNamespace(scope=_scope()),
    )
    cross, snapshot, _ = _candidate(_scope(), _obs(1, **LIST), _obs(2, **REPORT))
    blocked, _, _ = _candidate(_scope(), _obs(1, **LIST), _obs(3, target="alpha"))
    plan = SimpleNamespace(candidates=(cross, blocked))

    pairs, unanchored = recommendation.anchored(plan, snapshot, bundle)

    assert [pair[0].id for pair in pairs] == [cross.id]
    assert unanchored == 1


def _reason(scope: SessionScope, *records: Observation, cites: bool = True) -> str:
    item, snapshot, surface = _candidate(scope, *records)
    assert surface is None or not cites
    if not cites:
        item = item.model_copy(update={"observation_ids": ()})
    return _unanchored_reason(item, snapshot, scope)


def test_unanchored_reason_is_specific_and_read_only() -> None:
    incomplete = _reason(_scope(), _obs(1, **LIST), _obs(2, target="alpha"))
    assert (
        f"OBS-{'2' * 24}" in incomplete and "lacks component, operation" in incomplete
    )
    outside = _reason(
        _scope(excluded_targets=("beta",)), _obs(1, **LIST), _obs(2, **REPORT)
    )
    assert "beta/report/read" in outside and "not widened" in outside
    assert "no saved observation" in _reason(_scope(), _obs(1, **LIST), cites=False)
