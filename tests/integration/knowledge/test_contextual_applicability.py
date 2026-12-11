"""Independent prerequisite evidence tests over the complete source catalog."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from bugatlas.context import CapabilityEvidence, Query
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import (
    MAX_PLAN_BYTES,
    HypothesisPlanner,
    generate_session_hypotheses,
)
from bugatlas.retrieval import Retrieval
from bugatlas.sessions.models import SessionScope, Target
from bugatlas.sessions.observations import (
    Observation,
    ObservationDraft,
    ObservationSnapshot,
)

ROOT = Path(__file__).resolve().parents[3] / "knowledge"
AUDIT_QUERY = {
    "components": ("workflow", "data_table"),
    "operations": ("update", "read"),
    "conditions": ("historical_data",),
    "categories": ("data_integrity",),
    "text": "ordinary audit history after parent change",
    "target": "permit-target",
    "limit": 10,
}


@pytest.fixture
def retrieval(tmp_path: Path) -> Retrieval:
    engine = Retrieval(ROOT, tmp_path / "contextual-applicability.sqlite3")
    engine.build_index()
    return engine


def _audit_match(retrieval: Retrieval, *evidence: CapabilityEvidence):
    result = retrieval.search_patterns(
        Query(**AUDIT_QUERY, capability_evidence=evidence)
    )
    return next(item for item in result.results if item.id == "DATA-013")


def test_prerequisites_are_separate_from_relevance(retrieval: Retrieval) -> None:
    unknown = _audit_match(retrieval)
    absent = _audit_match(
        retrieval,
        CapabilityEvidence(
            capability="audit_history", status="absent", target="permit-target"
        ),
    )
    observed = _audit_match(
        retrieval,
        CapabilityEvidence(
            capability="audit_history", status="observed", target="permit-target"
        ),
    )

    assert unknown.applicability == observed.applicability == absent.applicability
    assert unknown.prerequisite_status == "conditional"
    assert unknown.missing_capabilities == ("audit_history",)
    assert absent.prerequisite_status == "incompatible"
    assert absent.missing_capabilities == ()
    assert observed.prerequisite_status == "satisfied"


def test_provenance_conflict_and_target_scope_remain_uncertain(
    retrieval: Retrieval,
) -> None:
    inferred = CapabilityEvidence(
        capability="audit_history",
        status="inferred",
        target="permit-target",
        confidence="medium",
        provenance="relationship inference",
    )
    other_target = CapabilityEvidence(
        capability="audit_history", status="observed", target="other-target"
    )
    absent = CapabilityEvidence(
        capability="audit_history", status="absent", target="permit-target"
    )
    observed = CapabilityEvidence(
        capability="audit_history", status="observed", target="permit-target"
    )

    assert _audit_match(retrieval, inferred).prerequisite_status == "conditional"
    assert _audit_match(retrieval, inferred).missing_capabilities == ("audit_history",)
    assert _audit_match(retrieval, other_target).prerequisite_status == "conditional"
    conflict = _audit_match(retrieval, absent, observed)
    assert conflict.prerequisite_status == "conditional"
    assert "audit_history" in conflict.missing_capabilities
    excluded = CapabilityEvidence(
        capability="audit_history", status="out_of_scope", target="permit-target"
    )
    assert _audit_match(retrieval, excluded).prerequisite_status == "out_of_scope"


def test_capability_vocabulary_is_open_and_inference_needs_confidence() -> None:
    evidence = CapabilityEvidence(
        capability="unfamiliar_application_feature",
        status="documented",
        target="fictional-target",
        provenance="fictional product requirements",
    )
    assert evidence.capability == "unfamiliar_application_feature"
    with pytest.raises(ValidationError, match="confidence"):
        CapabilityEvidence(
            capability="recurring_schedule",
            status="inferred",
            target="fictional-target",
        )


def test_planner_keeps_incompatible_patterns_out_of_actionable_candidates(
    retrieval: Retrieval,
) -> None:
    query = HypothesisQuery(
        objective="Check dependent ticket choices after editing.",
        context=Query(
            components=("dropdown", "form"),
            operations=("update", "read"),
            conditions=("dependent_values",),
            domains=("helpdesk",),
            capability_evidence=(
                CapabilityEvidence(
                    capability="editable_record",
                    status="observed",
                    target="synthetic-target",
                ),
            ),
        ),
        facts={
            "editable_record": "specified",
            "feature_dependency": "observed",
            "documented_rule": "specified",
            "durable_read": "specified",
        },
        allowed_operations=("update", "read"),
        entity="synthetic-target",
        target_id="synthetic-target",
        limit=5,
        detail="detailed",
    )
    # The test catalog gets one temporary prerequisite on an existing candidate
    # source, leaving production rules and benchmark fixtures unchanged.
    import shutil

    import yaml

    synthetic_root = retrieval.index.parent / "synthetic-catalog"
    shutil.copytree(ROOT, synthetic_root)
    pattern_path = next(synthetic_root.rglob("INPUT-002.yaml"))
    pattern = yaml.safe_load(pattern_path.read_text(encoding="utf-8"))
    pattern["applicability"]["required_capabilities"] = ["hierarchical_relationships"]
    pattern_path.write_text(yaml.safe_dump(pattern, sort_keys=False), encoding="utf-8")
    synthetic_retrieval = Retrieval(
        synthetic_root, retrieval.index.parent / "synthetic-index.sqlite3"
    )
    synthetic_retrieval.build_index()
    synthetic_engine = HeuristicEngine(synthetic_root, synthetic_retrieval)
    planner = HypothesisPlanner(synthetic_engine)
    absent_query = query.model_copy(
        update={
            "context": query.context.model_copy(
                update={
                    "capability_evidence": (
                        CapabilityEvidence(
                            capability="hierarchical_relationships",
                            status="absent",
                            target="synthetic-target",
                        ),
                    )
                }
            )
        }
    )
    absent_result = synthetic_engine.generate_hypotheses(absent_query)
    target = next(
        item for item in absent_result.results if "INPUT-002" in item.sources.patterns
    )
    absent_plan = planner.generate(absent_query)
    assert (
        next(
            item
            for item in absent_plan.candidates
            if item.catalog_hypothesis_id == target.id
        ).state
        == "inapplicable"
    )

    unknown_query = query.model_copy(
        update={"context": query.context.model_copy(update={"capability_evidence": ()})}
    )
    unknown_result = synthetic_engine.generate_hypotheses(unknown_query)
    unresolved = next(
        item for item in unknown_result.results if "INPUT-002" in item.sources.patterns
    )
    unknown_plan = planner.generate(unknown_query)
    assert (
        next(
            item
            for item in unknown_plan.candidates
            if item.catalog_hypothesis_id == unresolved.id
        ).state
        == "context_discovery"
    )


def test_session_replanning_keeps_capabilities_target_scoped(
    retrieval: Retrieval,
) -> None:
    import shutil

    import yaml

    synthetic_root = retrieval.index.parent / "session-synthetic-catalog"
    shutil.copytree(ROOT, synthetic_root)
    pattern_path = next(synthetic_root.rglob("INPUT-002.yaml"))
    pattern = yaml.safe_load(pattern_path.read_text(encoding="utf-8"))
    pattern["applicability"]["required_capabilities"] = ["hierarchical_relationships"]
    pattern_path.write_text(yaml.safe_dump(pattern, sort_keys=False), encoding="utf-8")
    synthetic_retrieval = Retrieval(
        synthetic_root, retrieval.index.parent / "session-synthetic-index.sqlite3"
    )
    synthetic_retrieval.build_index()
    planner = HypothesisPlanner(HeuristicEngine(synthetic_root, synthetic_retrieval))
    targets = (
        Target(
            id="target_a",
            label="Fictional ticket editor A",
            components=("dropdown", "form"),
            operations=("update", "read"),
            conditions=("dependent_values",),
        ),
        Target(
            id="target_b",
            label="Fictional ticket editor B",
            components=("dropdown", "form"),
            operations=("update", "read"),
            conditions=("dependent_values",),
        ),
    )
    feature = Observation(
        id="OBS-" + "a" * 24,
        session_revision=2,
        created_revision=2,
        updated_revision=2,
        observation=ObservationDraft(
            kind="feature",
            subject="hierarchical_relationships",
            target="target_a",
            provenance="observed",
        ),
        fingerprint="a" * 64,
    )
    snapshot = ObservationSnapshot(
        session_revision=2,
        charter="Use only fictional ticket editor fixtures.",
        scope=SessionScope(
            environment="Fictional test fixture",
            targets=targets,
            narrative_resolution="represented_by_structured_scope",
        ),
        observations=(feature,),
        relationships=(),
    )

    class SnapshotReader:
        def observation_snapshot(self, session_id: str) -> ObservationSnapshot:
            assert session_id == "synthetic-session"
            return snapshot

    session_query = HypothesisQuery(
        objective="Check whether dependent choices follow a parent selection.",
        context=Query(
            components=("dropdown", "form"),
            operations=("update", "read"),
            conditions=("dependent_values",),
            domains=("helpdesk",),
        ),
        facts={
            "editable_record": "specified",
            "feature_dependency": "observed",
            "documented_rule": "specified",
            "durable_read": "specified",
        },
        allowed_operations=("update", "read"),
        limit=10,
        detail="detailed",
    )
    plan = generate_session_hypotheses(
        planner, SnapshotReader(), "synthetic-session", session_query
    )
    target_a = [item for item in plan.candidates if item.target_id == "target_a"]
    target_b = [item for item in plan.candidates if item.target_id == "target_b"]
    assert any(
        item.state == "ready" and item.source == "catalog" for item in target_a
    ), target_a
    assert any(
        item.state == "context_discovery" and item.source == "catalog"
        for item in target_b
    )

    bounded_plan = generate_session_hypotheses(
        planner,
        SnapshotReader(),
        "synthetic-session",
        session_query.model_copy(update={"max_generated": 1}),
    )
    assert len(bounded_plan.candidates) == 1
    assert bounded_plan.truncated
    assert any("max_generated" in reason for _, reason in bounded_plan.omitted)

    class QueryRecorder:
        def __init__(self) -> None:
            self.target_queries: list[HypothesisQuery] = []

        def generate(self, query: HypothesisQuery, **kwargs: object):
            if query.target_id:
                self.target_queries.append(query)
            return planner.generate(query, **kwargs)  # type: ignore[arg-type]

    recorder = QueryRecorder()
    generate_session_hypotheses(
        recorder,  # type: ignore[arg-type]
        SnapshotReader(),
        "synthetic-session",
        session_query.model_copy(
            update={"allowed_components": (), "allowed_operations": ()}
        ),
    )
    assert len(recorder.target_queries) == 2
    assert all(query.allowed_components == () for query in recorder.target_queries)
    assert all(query.allowed_operations == () for query in recorder.target_queries)

    class OversizedPlanner:
        def generate(self, query: HypothesisQuery, **kwargs: object):
            plan = planner.generate(query, **kwargs)  # type: ignore[arg-type]
            if query.target_id:
                return plan.model_copy(
                    update={
                        "candidates": tuple(
                            candidate.model_copy(
                                update={"objective": "x" * (MAX_PLAN_BYTES + 1)}
                            )
                            for candidate in plan.candidates
                        )
                    }
                )
            return plan

    oversized_plan = generate_session_hypotheses(
        OversizedPlanner(),  # type: ignore[arg-type]
        SnapshotReader(),
        "synthetic-session",
        session_query,
    )
    assert not oversized_plan.candidates
    assert oversized_plan.truncated
    assert any("192 KiB" in reason for _, reason in oversized_plan.omitted)


def test_direct_catalog_procedure_never_reuses_another_targets_observation(
    retrieval: Retrieval,
) -> None:
    from bugatlas.hypothesis_planner import HypothesisPlanner

    engine = HeuristicEngine(ROOT, retrieval)
    planner = HypothesisPlanner(engine)
    foreign = Observation(
        id="OBS-" + "b" * 24,
        session_revision=2,
        created_revision=2,
        updated_revision=2,
        observation=ObservationDraft(
            kind="operation",
            subject="Sorted fixture rows",
            target="target_b",
            component="data_table",
            operation="sort",
            provenance="observed",
        ),
        fingerprint="b" * 64,
    )
    query = HypothesisQuery(
        objective="Check missing-value placement for target A.",
        context=Query(
            domains=("generic_web",),
            components=("data_table",),
            operations=("sort",),
            target="target_a",
        ),
        target_id="target_a",
        allowed_components=("data_table",),
        allowed_operations=("sort",),
        detail="detailed",
    )

    plan = planner.generate(query, observations=(foreign,))
    candidate = next(
        item
        for item in plan.candidates
        if "SEARCH-005" in item.pattern_ids and item.source == "catalog"
    )

    assert candidate.target_id == "target_a"
    assert candidate.state == "conditional"
    assert candidate.observation_ids == ()
