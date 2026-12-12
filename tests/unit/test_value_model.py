"""Exploratory value model (R4) ranking behavior on deterministic fixtures."""

import pytest

from bugatlas import recommendation, value_model
from bugatlas.adaptive_planning import adapt_plan
from bugatlas.hypothesis_planner import InvestigationCandidate
from bugatlas.sessions.models import StoredObservation
from tests.unit.test_adaptive_planning import bundle, candidate, plan, prior


def basic(identifier: str, operation: str = "read") -> InvestigationCandidate:
    return candidate(identifier, source="catalog").model_copy(
        update={
            "operation_scope": (operation,),
            "primary_component": "editor",
            "target_id": "target_one",
            "relationship_ids": (),
            "oracle_provenance": "catalog_pattern",
            "deduplication_context": "editor",
            "score": 92,
        }
    )


def relational(identifier: str, **update: object) -> InvestigationCandidate:
    return candidate(identifier).model_copy(
        update={"deduplication_context": f"rel-{identifier}", **update}
    )


def ids(result) -> list[str]:
    return [item.id for item in result.candidates]


def test_weights_and_effort_multipliers_match_the_design() -> None:
    assert sum(value_model.WEIGHTS.values()) == pytest.approx(1.0)
    assert value_model.EFFORT_MULTIPLIER == {"low": 1.0, "medium": 0.95, "high": 0.88}


def test_high_v1_catalog_scores_no_longer_dominate_relational_work() -> None:
    checks = [basic(str(30 + index)) for index in range(3)]
    work = [relational(str(40 + index)) for index in range(2)]

    result = adapt_plan(
        plan(*checks, *work), bundle(), candidate_limit=5, remaining_interactions=None
    )
    top = ids(result)[:3]
    assert sum(1 for item in top if item.startswith("HYP-00000000000000000000003")) <= 1
    assert "basic_checks_deferred" in result.diagnostics
    baseline = adapt_plan(
        plan(*checks, *work),
        bundle(),
        candidate_limit=5,
        remaining_interactions=None,
        ranking_model="v1",
    )
    assert (
        sum(1 for item in ids(baseline)[:3] if item.endswith(("30", "31", "32"))) >= 2
    )


def test_basic_check_is_kept_when_it_is_the_only_opportunity() -> None:
    checks = [basic(str(30 + index)) for index in range(3)]
    result = adapt_plan(
        plan(*checks), bundle(), candidate_limit=3, remaining_interactions=None
    )
    assert len(result.candidates) == 3


def test_basic_check_is_kept_when_only_low_effort_fits() -> None:
    check = basic("30")
    work = relational("40").model_copy(update={"effort": "medium"})
    second = basic("31", operation="sort")
    result = adapt_plan(
        plan(check, work, second), bundle(), candidate_limit=3, remaining_interactions=2
    )
    assert ids(result) and all(item.effort == "low" for item in result.candidates)
    assert len(result.candidates) == 2
    assert any(
        "only low-effort work fits" in signal
        for item in result.candidates
        for signal in item.ranking_signals
    )


def test_unsupported_conditional_work_follows_executable_work() -> None:
    unsupported = relational(
        "40",
        state="conditional",
        oracle_provenance="exploratory",
        prerequisites=("Confirm the inferred retention rule.",),
    )
    supported = relational(
        "41",
        state="context_discovery",
        oracle_provenance="stated_requirement",
        prerequisites=("Need an observation of: transition.",),
    )
    ready = basic("30", operation="sort").model_copy(
        update={"primary_component": "grid", "target_id": "target_two"}
    )
    result = adapt_plan(
        plan(unsupported, supported, ready),
        bundle(),
        candidate_limit=3,
        remaining_interactions=None,
    )
    order = ids(result)
    assert order.index(ready.id) < order.index(unsupported.id)
    assert order.index(supported.id) < order.index(unsupported.id)
    last = result.candidates[-1]
    assert last.id == unsupported.id
    assert any("listed after executable work" in s for s in last.ranking_signals)


def test_basic_check_that_establishes_a_prerequisite_is_promoted() -> None:
    conditional = relational(
        "40",
        state="conditional",
        prerequisites=("Read the stored total in the editor before execution.",),
    )
    gate = basic("30")
    other = relational("41", oracle_provenance="exploratory").model_copy(
        update={"observation_ids": (), "target_id": "target_two"}
    )
    result = adapt_plan(
        plan(conditional, gate, other),
        bundle(),
        candidate_limit=3,
        remaining_interactions=None,
    )
    assert ids(result)[0] == gate.id
    assert any(
        "establishes a prerequisite" in signal
        for signal in result.candidates[0].ranking_signals
    )


def test_promoted_check_precedes_a_supported_conditional_candidate() -> None:
    # The conditional id sorts before the check's, so only explicit precedence
    # keeps the prerequisite first when both share the executable tier.
    conditional = relational(
        "10",
        state="conditional",
        oracle_provenance="observed_relationship",
        prerequisites=("Read the stored total in the editor before execution.",),
    )
    gate = basic("90")
    for limit in (1, 3):
        result = adapt_plan(
            plan(conditional, gate),
            bundle(),
            candidate_limit=limit,
            remaining_interactions=None,
        )
        assert ids(result)[0] == gate.id


def test_generic_prerequisite_wording_does_not_promote_basic_checks() -> None:
    conditional = relational(
        "40",
        state="conditional",
        prerequisites=("Verify this relationship before execution.",),
    )
    checks = [
        basic(str(30 + index)).model_copy(
            update={"deduplication_context": f"editor-{index}"}
        )
        for index in range(3)
    ]
    alternatives = [
        relational(str(41 + index), oracle_provenance="exploratory").model_copy(
            update={"observation_ids": (), "target_id": "target_two"}
        )
        for index in range(2)
    ]
    result = adapt_plan(
        plan(conditional, *checks, *alternatives),
        bundle(),
        candidate_limit=5,
        remaining_interactions=None,
    )
    top = result.candidates[: value_model.TOP]
    assert sum(value_model.is_basic(item) for item in top) <= 1
    assert not any(
        "establishes a prerequisite" in signal
        for item in result.candidates
        for signal in item.ranking_signals
    )


def test_one_basic_check_is_promoted_per_conditional_candidate() -> None:
    conditional = relational(
        "40",
        state="conditional",
        prerequisites=("Read the stored total in the editor before execution.",),
    )
    checks = [
        basic(str(30 + index)).model_copy(
            update={"deduplication_context": f"editor-{index}"}
        )
        for index in range(3)
    ]
    other = relational("41", oracle_provenance="exploratory").model_copy(
        update={"observation_ids": (), "target_id": "target_two"}
    )
    result = adapt_plan(
        plan(conditional, *checks, other),
        bundle(),
        candidate_limit=5,
        remaining_interactions=None,
    )
    promoted = [
        item.id
        for item in result.candidates
        if any("establishes a prerequisite" in s for s in item.ranking_signals)
    ]
    assert len(promoted) == 1
    top = result.candidates[: value_model.TOP]
    assert sum(value_model.is_basic(item) for item in top) <= 2


def test_unanchored_candidates_do_not_consume_the_basic_check_cap() -> None:
    from bugatlas.sessions.models import Surface

    unanchored = relational("40", oracle_provenance="stated_requirement")
    anchored = [
        relational(str(41 + index), oracle_provenance="exploratory").model_copy(
            update={
                "observation_ids": (),
                "target_id": "target_two",
                "primary_component": f"grid{index}",
            }
        )
        for index in range(2)
    ]
    checks = [
        basic(str(30 + index)).model_copy(
            update={
                "primary_component": f"c{index}",
                "deduplication_context": f"c{index}",
            }
        )
        for index in range(3)
    ]
    surfaces = {
        item.id: Surface(
            target=item.target_id or "target_one",
            component=item.primary_component or "editor",
            operation=item.operation_scope[0] if item.operation_scope else "save",
        )
        for item in (*anchored, *checks)
    }
    result = adapt_plan(
        plan(unanchored, *anchored, *checks),
        bundle(),
        candidate_limit=20,
        remaining_interactions=None,
        surface_of=lambda item: surfaces.get(item.id),
        anchored_only=True,
    )
    visible = [item for item in result.candidates if item.id in surfaces]
    assert sum(value_model.is_basic(item) for item in visible[: value_model.TOP]) <= 1
    assert result.candidates[-1].id == unanchored.id


def test_novelty_decays_for_an_executed_family_and_new_observations_restore_it() -> (
    None
):
    item = relational("40")
    fresh = value_model.valuate(item, value_model.RankingContext.build(bundle()))
    executed = bundle((prior("50", "passed", ("VAR-00000000000000000001",)),))
    repeated = value_model.valuate(item, value_model.RankingContext.build(executed))
    newer = StoredObservation(
        id="OBS-" + "2" * 24,
        fingerprint="d" * 64,
        created_revision=5,
        updated_revision=5,
        document={
            "observation": {
                "kind": "value",
                "subject": "A new saved value",
                "target": "target_one",
                "component": "editor",
                "operation": "save",
                "provenance": "observed",
            }
        },
    )
    restored = value_model.valuate(
        item,
        value_model.RankingContext.build(
            bundle(
                (prior("50", "passed", ("VAR-00000000000000000001",)),),
                observations=(newer,),
            )
        ),
    )
    assert fresh.factors["novelty"] == 1.0
    assert repeated.factors["novelty"] == 0.5
    assert restored.factors["novelty"] == 0.75
    assert repeated.priority < fresh.priority


def test_repeated_family_is_diversified_in_the_shortlist() -> None:
    same = [
        relational(str(40 + index)).model_copy(update={"source": "invariant"})
        for index in range(3)
    ]
    elsewhere = basic("30", operation="update").model_copy(
        update={"primary_component": "grid", "target_id": "target_two"}
    )
    result = adapt_plan(
        plan(*same, elsewhere), bundle(), candidate_limit=4, remaining_interactions=None
    )
    assert elsewhere.id in ids(result)[:3]


def test_signals_explain_every_factor_without_claiming_probability() -> None:
    result = adapt_plan(
        plan(relational("40")), bundle(), candidate_limit=1, remaining_interactions=None
    )
    signals = " ".join(result.candidates[0].ranking_signals)
    for factor in ("S=", "G=", "R=", "O=", "E=", "N="):
        assert factor in signals
    assert "not a calibrated defect probability" in signals


def test_ranking_model_switch_defaults_to_v2(monkeypatch) -> None:
    monkeypatch.delenv(recommendation.RANKING_ENV, raising=False)
    assert recommendation.ranking_model() == "v2"
    monkeypatch.setenv(recommendation.RANKING_ENV, "v1")
    assert recommendation.ranking_model() == "v1"
    monkeypatch.setenv(recommendation.RANKING_ENV, "unknown")
    assert recommendation.ranking_model() == "v2"


def test_legacy_ranking_keeps_unanchored_supported_work_in_competition() -> None:
    from bugatlas.sessions.models import Surface

    discovery = relational(
        "40", state="context_discovery", oracle_provenance="stated_requirement"
    )
    check = basic("30")
    surfaces = {
        check.id: Surface(target="target_one", component="editor", operation="read")
    }
    common = {
        "candidate_limit": 1,
        "remaining_interactions": None,
        "surface_of": lambda item: surfaces.get(item.id),
    }
    legacy = adapt_plan(plan(discovery, check), bundle(), **common)
    unresolved = adapt_plan(
        plan(discovery, check),
        bundle(),
        candidate_limit=1,
        remaining_interactions=None,
    )
    assert ids(legacy) == ids(unresolved) == [discovery.id]
    anchored = adapt_plan(
        plan(discovery, check), bundle(), **common, anchored_only=True
    )
    assert ids(anchored) == [check.id]
