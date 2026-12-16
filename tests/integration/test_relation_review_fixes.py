"""Review fixes for relation planning and classification framing (TASK-071, fictional)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bugatlas.context import Query
from bugatlas.domain_classification import classify_evidence
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import (
    HypothesisPlanner,
    _relation_candidates,
    classify_snapshot,
    generate_session_hypotheses,
)
from bugatlas.knowledge.catalog import load_catalog
from bugatlas.retrieval import Retrieval
from bugatlas.sessions.models import SessionScope, Target
from bugatlas.sessions.observations import (
    Observation,
    ObservationDraft,
    ObservationSnapshot,
)

ROOT = Path(__file__).resolve().parents[2] / "knowledge"
DOMAINS = load_catalog(ROOT).domains


@pytest.fixture(scope="module")
def planner(tmp_path_factory: pytest.TempPathFactory) -> HypothesisPlanner:
    retrieval = Retrieval(ROOT, tmp_path_factory.mktemp("rel") / "index.sqlite3")
    retrieval.build_index()
    return HypothesisPlanner(HeuristicEngine(ROOT, retrieval))


def obs(index: int, subject: str, **fields: Any) -> Observation:
    revision = fields.pop("revision", index)
    return Observation(
        id=f"OBS-{index:024x}",
        session_revision=revision,
        created_revision=revision,
        updated_revision=revision,
        observation=ObservationDraft(subject=subject, **fields),
        fingerprint=f"{index:064x}",
    )


def snapshot(
    observations: tuple[Observation, ...],
    targets: tuple[str, ...] = ("mail",),
    context: str | None = None,
) -> ObservationSnapshot:
    return ObservationSnapshot(
        session_revision=max(o.created_revision for o in observations),
        charter="Use only fictional fixtures.",
        context_summary=context,
        scope=SessionScope(
            environment="Fictional test fixture",
            targets=tuple(
                Target(
                    id=name,
                    label=f"Fictional {name} console",
                    components=("list",),
                    operations=("read",),
                )
                for name in targets
            ),
            narrative_resolution="represented_by_structured_scope",
        ),
        observations=observations,
        relationships=(),
    )


def plan(planner: HypothesisPlanner, shot: ObservationSnapshot) -> Any:
    class Reader:
        def observation_snapshot(self, session_id: str) -> ObservationSnapshot:
            return shot

    query = HypothesisQuery(
        objective="Explore the mail console.",
        context=Query(components=("list",), operations=("read",)),
        allowed_operations=("read",),
        limit=10,
        detail="detailed",
    )
    return generate_session_hypotheses(planner, Reader(), "synthetic", query)


def mailbox_notes(target: str, start: int, **extra: Any) -> tuple[Observation, ...]:
    return (
        obs(
            start,
            "Mailbox list shows an owner column",
            target=target,
            component="list",
            operation="read",
            entity_id=f"mailboxes-{target}",
            attribute="count",
            value=12,
            **extra,
        ),
        obs(
            start + 1,
            "User list shows 12 users",
            target=target,
            component="list",
            operation="read",
            entity_id=f"users-{target}",
            attribute="count",
            value=12,
        ),
        obs(
            start + 2,
            "Domain shows a DKIM selector configured",
            target=target,
            component="list",
            operation="read",
        ),
    )


def relation_items(result: Any) -> list[Any]:
    return [
        c for c in result.candidates if c.deduplication_context.startswith("relation:")
    ]


def test_superseded_reading_does_not_sustain_a_relation_check(
    planner: HypothesisPlanner,
) -> None:
    early = obs(
        1,
        "Mailbox list shows an owner column",
        target="mail",
        component="list",
        operation="read",
        entity_id="mailboxes",
        attribute="count",
        value=12,
        basis="loading",
    )
    settled = obs(
        4,
        "Mailbox list shows an owner column",
        target="mail",
        component="list",
        operation="read",
        entity_id="mailboxes",
        attribute="count",
        value=12,
        basis="finished loading",
    )
    rest = mailbox_notes("mail", 2)[1:]
    result = plan(planner, snapshot((early, *rest, settled)))
    found = relation_items(result)
    assert found, "the settled reread still supports the check"
    assert all(early.id not in c.observation_ids for c in found)
    assert any(settled.id in c.observation_ids for c in found)


def test_rejected_observations_do_not_return_as_framing(
    planner: HypothesisPlanner,
) -> None:
    absent = tuple(
        obs(
            index,
            text,
            kind="feature",
            capability_status="absent",
            target="mail",
        )
        for index, text in enumerate(
            ("Mailboxes belong to users", "DKIM selector configured for the domain"),
            start=1,
        )
    )
    shot = snapshot(absent)
    matches, _ = classify_snapshot(shot, DOMAINS)
    assert not [m for m in matches if m.domain.id == "email_collaboration"]
    assert not relation_items(plan(planner, shot))
    # The same text, observed, does classify: only the rejection differs.
    observed = tuple(
        o.model_copy(
            update={
                "observation": o.observation.model_copy(
                    update={"capability_status": None, "kind": "note"}
                )
            }
        )
        for o in absent
    )
    matches, _ = classify_snapshot(snapshot(observed), DOMAINS)
    assert any(m.domain.id == "email_collaboration" for m in matches)


def test_operator_context_still_frames_and_declares() -> None:
    shot = snapshot(
        (obs(1, "Settings page", target="mail"),),
        context="Declared domains: Education. Projects with tasks, sprint backlog and owners.",
    )
    matches, _ = classify_snapshot(shot, DOMAINS)
    by_id = {m.domain.id: m for m in matches}
    assert by_id["education"].origin == "declared"
    assert by_id["project_management"].confidence == "tentative"
    assert all(not e.records for e in by_id["project_management"].evidence)


def relation_keys(shot: ObservationSnapshot) -> dict[str, set[str]]:
    result = classify_evidence([], (), DOMAINS, shot.observations, ())
    found = _relation_candidates(result.matches, shot.observations, None, ())
    keys: dict[str, set[str]] = {}
    for item in found:
        keys.setdefault(item.deduplication_context, set()).add(item.fact_key or "")
    return keys


def test_same_relation_on_two_targets_has_two_fact_keys() -> None:
    a = snapshot(mailbox_notes("mail_a", 1) + mailbox_notes("mail_b", 11))
    shot_a = snapshot(mailbox_notes("mail_a", 1))
    shot_b = snapshot(mailbox_notes("mail_b", 11))
    keys_a, keys_b = relation_keys(shot_a), relation_keys(shot_b)
    handle = "relation:dangling_reference:mailbox:user"
    assert keys_a[handle] and keys_b[handle]
    assert keys_a[handle].isdisjoint(keys_b[handle])
    # Reaching the same relation again (resumption) yields the identical key.
    assert relation_keys(shot_a) == keys_a
    both = _relation_candidates(
        classify_evidence([], (), DOMAINS, a.observations, ()).matches,
        a.observations,
        None,
        (),
    )
    mailbox = [c for c in both if c.deduplication_context == handle]
    assert len({c.fact_key for c in mailbox}) == len(mailbox)


def test_equivalent_relation_from_overlapping_domains_stays_one_check() -> None:
    shot = snapshot(
        (
            obs(1, "Customers place sales orders", target="erp"),
            obs(2, "Sales order 5 lists its customer", target="erp"),
        )
    )
    result = classify_evidence([], (), DOMAINS, shot.observations, ())
    found = [
        c
        for c in _relation_candidates(result.matches, shot.observations, None, ())
        if c.deduplication_context.startswith("relation:dangling_reference")
    ]
    assert len({c.fact_key for c in found}) == len(found)
    assert len({tuple(c.observation_ids) for c in found}) == len(found)
