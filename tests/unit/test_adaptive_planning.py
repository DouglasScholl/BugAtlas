"""Deterministic outcome and budget tests for adaptive candidate ranking."""

from datetime import UTC, datetime

from bugatlas.adaptive_planning import adapt_plan
from bugatlas.hypothesis_planner import HypothesisPlan, InvestigationCandidate
from bugatlas.input_variation import VariationCase, VariationPlan
from bugatlas.sessions.analysis import coverage_for, opportunity_id
from bugatlas.sessions.models import (
    Activity,
    Budget,
    ContextVersion,
    Header,
    HypothesisSource,
    Investigation,
    InvestigationSpec,
    SessionContext,
    SessionExport,
    SessionScope,
    StoredObservation,
    Surface,
    Target,
)

NOW = datetime(2026, 12, 7, tzinfo=UTC)
FINGERPRINT = "a" * 64
SURFACE = Surface(target="target_one", component="editor", operation="save")


def candidate(
    identifier: str, *, effort: str = "low", source: str = "relationship"
) -> InvestigationCandidate:
    cases = (
        VariationCase(
            id="VAR-00000000000000000001",
            kind="equivalence_class",
            values={"entry": "representative"},
            observation_dimensions=("entry",),
        ),
        VariationCase(
            id="VAR-00000000000000000002",
            kind="boundary",
            values={"entry": "boundary"},
            observation_dimensions=("entry",),
        ),
    )
    return InvestigationCandidate(
        id=f"HYP-{identifier:0>24}",
        source=source,  # type: ignore[arg-type]
        state="ready",
        objective="Compare a saved entity across two authorized views.",
        observation_ids=("OBS-" + "1" * 24,),
        relationship_ids=("REL-" + "1" * 24,),
        failure_mechanism="The value may differ between views.",
        applicability_rationale="Both views were reported in this session.",
        procedure=("Save the representative value and read it in the second view.",),
        variations=VariationPlan(
            cases=cases,
            omitted=(),
            assumptions=(),
            pairwise_bounded=False,
        ),
        expected_relationship="The reported value remains consistent.",
        oracle="Compare the observed values.",
        oracle_provenance="observed_relationship",
        oracle_uncertainty="An observation does not establish universal correctness.",
        effort=effort,  # type: ignore[arg-type]
        expected_evidence=("Observed values",),
        authorization_constraints=("Stay within the session charter.",),
        score=50,
        ranking_signals=("observation grounded",),
    )


def bundle(
    investigations: tuple[Investigation, ...] = (),
    *,
    observations: tuple[StoredObservation, ...] = (),
) -> SessionExport:
    baseline = StoredObservation(
        id="OBS-" + "1" * 24,
        fingerprint="c" * 64,
        created_revision=2,
        updated_revision=2,
        document={
            "observation": {
                "kind": "attribute",
                "subject": "Saved value",
                "target": "target_one",
                "component": "editor",
                "operation": "save",
                "provenance": "observed",
            }
        },
    )
    observations = (baseline, *observations)
    scope = SessionScope(
        environment="fictional disposable fixture",
        targets=(
            Target(
                id="target_one",
                label="Target one",
                components=("editor",),
                operations=("save",),
            ),
        ),
        seeds=(SURFACE,),
    )
    header = Header(
        id="SES-" + "1" * 32,
        objective="Explore a functional relationship.",
        charter="Only the named fixture is in scope.",
        scope=scope,
        constraints=(),
        budget=Budget(),
        catalog_fingerprint=FINGERPRINT,
        status="active",
        revision=4,
        context_revision=1,
        created_at=NOW,
        updated_at=NOW,
    )
    return SessionExport(
        session=header,
        contexts=(
            ContextVersion(
                revision=1,
                session_revision=1,
                context=SessionContext(summary="A fictional workflow."),
                created_at=NOW,
            ),
        ),
        investigations=investigations,
        activities=(Activity(revision=1, kind="created", timestamp=NOW),),
        observations=observations,
    )


def prior(candidate_id: str, outcome: str, executed: tuple[str, ...]) -> Investigation:
    hypothesis_id = f"HYP-{candidate_id:0>24}"
    return Investigation(
        id="INV-" + candidate_id.zfill(32),
        context_revision=1,
        outcome_revision=3,
        spec=InvestigationSpec(
            opportunity_id=opportunity_id(SURFACE),
            hypothesis="Compare saved values.",
            source=HypothesisSource(
                kind="generated",
                hypothesis_id=hypothesis_id,
                catalog_fingerprint=FINGERPRINT,
            ),
            planned_variations=(
                {
                    "id": "VAR-00000000000000000001",
                    "kind": "equivalence_class",
                    "dimensions": ["entry"],
                },
                {
                    "id": "VAR-00000000000000000002",
                    "kind": "boundary",
                    "dimensions": ["entry"],
                },
            ),
            parent_candidate_id=hypothesis_id,
        ),
        surface=SURFACE,
        identity=FINGERPRINT,
        status="blocked" if outcome == "blocked" else "finished",
        outcome="not_evaluated" if outcome == "blocked" else outcome,  # type: ignore[arg-type]
        executed_variations=executed,
        partial_executed_variations=executed if outcome == "blocked" else (),
        progress_rationale="A required permission was unavailable."
        if outcome == "blocked"
        else None,
        created_at=NOW,
        updated_at=NOW,
    )


def plan(*items: InvestigationCandidate) -> HypothesisPlan:
    return HypothesisPlan(
        candidates=items,
        ready=tuple(item.id for item in items),
        conditional=(),
        context_discovery=(),
        inapplicable=(),
        omitted=(),
        context_suggestions=(),
        catalog_result=None,
        invariant_count=0,
        relationship_count=0,
        duplicate_count=0,
        truncated=False,
    )


def test_passing_one_representative_keeps_other_cases_unvalidated() -> None:
    original = candidate("1")
    record = prior("1", "passed", ("VAR-00000000000000000001",))
    result = adapt_plan(
        plan(original),
        bundle((record,)),
        candidate_limit=3,
        remaining_interactions=None,
    )

    assert len(result.candidates) == 1
    followup = result.candidates[0]
    assert followup.id != original.id
    assert followup.strategy == "vary_conditions"
    assert [item.id for item in followup.variations.cases] == [
        "VAR-00000000000000000002"
    ]
    assert followup.variations.cases[0].status == "untested"
    assert "does not validate other input conditions" in " ".join(
        followup.ranking_signals
    )
    coverage = coverage_for(bundle((record,)))
    assert coverage.variation_status_counts == {"passed": 1, "untested": 1}
    assert coverage.variation_kinds["equivalence_class"].passed == 1
    assert coverage.variation_dimensions["entry"].untested == 1


def test_suspicion_gets_a_focused_reproduction_candidate() -> None:
    original = candidate("2")
    record = prior("2", "suspected_defect", ("VAR-00000000000000000001",))
    result = adapt_plan(
        plan(original),
        bundle((record,)),
        candidate_limit=3,
        remaining_interactions=None,
    )

    assert result.candidates[0].strategy == "verify_suspected_defect"
    assert result.candidates[0].variations.cases[0].status == "failed"
    assert "Reproduce and validate" in result.candidates[0].objective


def test_blocked_work_waits_for_a_related_new_observation() -> None:
    original = candidate("3")
    record = prior("3", "blocked", ())
    no_change = adapt_plan(
        plan(original),
        bundle((record,)),
        candidate_limit=3,
        remaining_interactions=None,
    )
    assert not no_change.candidates

    raw_observation = {
        "kind": "state",
        "subject": "Save permission is now available",
        "target": "target_one",
        "component": "editor",
        "operation": "save",
        "provenance": "observed",
    }
    stored = StoredObservation(
        id="OBS-" + "2" * 24,
        fingerprint="b" * 64,
        created_revision=4,
        updated_revision=4,
        document={"observation": raw_observation},
    )
    changed = adapt_plan(
        plan(original),
        bundle((record,), observations=(stored,)),
        candidate_limit=3,
        remaining_interactions=None,
    )
    assert changed.candidates[0].strategy == "increase_depth"


def test_interaction_budget_filters_expensive_work_but_keeps_options_diverse() -> None:
    affordable = candidate("4", effort="low")
    expensive = candidate("5", effort="high", source="catalog")
    result = adapt_plan(
        plan(affordable, expensive),
        bundle(),
        candidate_limit=2,
        remaining_interactions=2,
    )
    assert [item.id for item in result.candidates] == [affordable.id]
    assert "explainable ordering signal" in " ".join(
        result.candidates[0].ranking_signals
    )
    assert (
        sum(
            {"low": 1, "medium": 3, "high": 6}[item.effort]
            for item in result.candidates
        )
        <= 2
    )


def test_unobserved_registered_target_remains_explicitly_unknown() -> None:
    empty = bundle().model_copy(update={"observations": ()})
    coverage = coverage_for(empty)
    observed = coverage.dimensions["observed_feature"]
    assert observed.numerator == 0 and observed.denominator == 1
    assert coverage.unknown_areas
    assert observed.applicability == "partial"


def test_not_applicable_opportunities_do_not_inflate_entity_coverage() -> None:
    load_surface = Surface(target="target_one", component="editor", operation="load")
    close_surface = Surface(target="target_one", component="editor", operation="close")
    first = prior("6", "passed", ()).model_copy(
        update={
            "surface": SURFACE,
            "outcome": "not_applicable",
            "spec": prior("6", "passed", ()).spec.model_copy(
                update={"opportunity_id": opportunity_id(SURFACE)}
            ),
        }
    )
    second = prior("7", "passed", ()).model_copy(
        update={
            "surface": load_surface,
            "outcome": "not_applicable",
            "spec": prior("7", "passed", ()).spec.model_copy(
                update={"opportunity_id": opportunity_id(load_surface)}
            ),
        }
    )
    result = bundle((first, second))
    target = result.session.scope.targets[0].model_copy(
        update={"operations": ("save", "load", "close")}
    )
    scope = result.session.scope.model_copy(update={"targets": (target,)})
    contexts = (
        *result.contexts[:-1],
        result.contexts[-1].model_copy(
            update={
                "context": result.contexts[-1].context.model_copy(
                    update={"surfaces": (load_surface, close_surface)}
                )
            }
        ),
    )
    result = result.model_copy(
        update={
            "session": result.session.model_copy(update={"scope": scope}),
            "contexts": contexts,
        }
    )

    coverage = coverage_for(result)
    dimension = coverage.dimensions["entity_operation"]
    assert dimension.numerator == 0
    assert dimension.denominator == 1
    assert dimension.ratio == 0
