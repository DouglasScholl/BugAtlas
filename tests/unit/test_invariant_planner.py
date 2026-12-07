"""Offline contract checks for invariant planning and structured variations."""

from __future__ import annotations

import json
from pathlib import Path

from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import HypothesisPlanner
from bugatlas.input_variation import plan_variations
from bugatlas.invariants import evaluate_invariants, invariant_definitions
from bugatlas.retrieval import Retrieval
from bugatlas.sessions.observations import (
    Boundary,
    EquivalenceClass,
    InputDimension,
    Observation,
    ObservationDraft,
    Relationship,
)

ROOT = Path(__file__).resolve().parents[2]


def observation(
    identifier: str,
    kind: str,
    *,
    provenance: str = "observed",
    detail: str | None = None,
    dimensions: tuple[InputDimension, ...] = (),
) -> Observation:
    return Observation(
        id=f"OBS-{identifier:0>24}",
        session_revision=2,
        created_revision=2,
        updated_revision=2,
        fingerprint="a" * 64,
        observation=ObservationDraft(
            kind=kind,
            subject=f"Observed {kind}",
            detail=detail,
            target="target_one",
            operation="update",
            attribute="value",
            provenance=provenance,
            confidence="medium" if provenance == "inferred" else None,
            dimensions=dimensions,
        ),
    )


def relationship(
    identifier: str,
    kind: str,
    observations: tuple[Observation, ...],
    *,
    provenance: str = "observed",
) -> Relationship:
    return Relationship(
        id=f"REL-{identifier:0>24}",
        session_revision=2,
        created_revision=2,
        updated_revision=2,
        kind=kind,
        observation_ids=tuple(item.id for item in observations),
        description=f"Cited {kind} relation",
        provenance=provenance,
        confidence="medium" if provenance == "inferred" else None,
        fingerprint="b" * 64,
    )


def fixture_observations(
    fixture: dict[str, object], index: int
) -> tuple[Observation, ...]:
    entries = fixture.get("observations")
    assert isinstance(entries, list) and entries
    records = []
    for offset, entry in enumerate(entries, start=1):
        assert isinstance(entry, dict)
        data = dict(entry)
        if offset == 1 and fixture.get("dimensions"):
            data.setdefault("dimensions", fixture["dimensions"])
        data["dimensions"] = tuple(
            InputDimension.model_validate(item) for item in data.get("dimensions", ())
        )
        if data.get("provenance") == "inferred":
            data.setdefault("confidence", "medium")
        draft = ObservationDraft.model_validate(data)
        records.append(
            Observation(
                id=f"OBS-{index:08x}{offset:016x}",
                session_revision=2,
                created_revision=2,
                updated_revision=2,
                observation=draft,
                fingerprint="c" * 64,
            )
        )
    return tuple(records)


def test_definitions_are_bounded_and_have_applicability_contracts() -> None:
    definitions = invariant_definitions()
    assert len(definitions) >= 12
    assert all(
        item.relationship_kinds and item.required_kinds and item.oracle
        for item in definitions
    )
    assert len({item.id for item in definitions}) == len(definitions)


def test_development_and_held_out_fixtures_are_independent_and_cover_domains() -> None:
    development = json.loads(
        (ROOT / "evaluation/invariants/development_cases.json").read_text()
    )
    held_out = json.loads(
        (ROOT / "evaluation/invariants/held_out_cases.json").read_text()
    )
    assert {case["split"] for case in development["cases"]} == {"development"}
    assert {case["split"] for case in held_out["cases"]} == {"held_out"}
    assert not (
        {case["id"] for case in development["cases"]}
        & {case["id"] for case in held_out["cases"]}
    )
    expected_domains = {
        "e-commerce",
        "helpdesk",
        "CRM",
        "inventory",
        "scheduling",
        "administrative dashboard",
        "generic CRUD",
        "generic calculation",
    }
    assert {
        case["domain"] for case in development["cases"] + held_out["cases"]
    } == expected_domains
    assert all(
        case.get("observations") for case in development["cases"] + held_out["cases"]
    )


def test_fictional_fixtures_generate_their_independently_labeled_families() -> None:
    paths = (
        ROOT / "evaluation/invariants/development_cases.json",
        ROOT / "evaluation/invariants/held_out_cases.json",
    )
    for path in paths:
        suite = json.loads(path.read_text())
        for index, case in enumerate(suite["cases"], start=1):
            records = fixture_observations(case, index)
            edge = relationship(f"{index:024x}", case["relationship"], records)
            evaluated = evaluate_invariants(records, (edge,))
            found = {item.family: item for item in evaluated.candidates}
            assert case["expected_family"] in found, case["id"]
            assert found[case["expected_family"]].observation_ids
            assert found[case["expected_family"]].oracle_strength in {
                "stated_requirement",
                "observed_relationship",
                "exploratory",
            }


def test_observed_relationship_produces_stable_grounded_invariant() -> None:
    fact = observation("1", "attribute")
    edge = relationship("1", "dependent_attribute", (fact,))
    first = evaluate_invariants((fact,), (edge,))
    second = evaluate_invariants((fact,), (edge,))
    candidate = next(
        item for item in first.candidates if item.family == "dependent_attribute"
    )
    assert (
        candidate.id
        == next(
            item for item in second.candidates if item.family == candidate.family
        ).id
    )
    assert candidate.applicability == "ready"
    assert candidate.observation_ids == (fact.id,)
    assert candidate.relationship_ids == (edge.id,)
    assert candidate.oracle_strength == "observed_relationship"
    assert "exploratory comparison" in candidate.uncertainty


def test_unknown_excluded_and_missing_context_are_not_ready() -> None:
    unknown = observation("2", "operation", provenance="unknown")
    excluded = observation("3", "operation", provenance="excluded")
    edge = relationship("2", "operation_sequence", (unknown,))
    excluded_edge = relationship("3", "operation_sequence", (excluded,))
    result = evaluate_invariants((unknown, excluded), (edge, excluded_edge))
    order = next(item for item in result.candidates if item.family == "operation_order")
    assert order.applicability == "conditional"
    assert excluded_edge.id not in order.relationship_ids
    assert (
        "operation_order",
        "The cited relationship or evidence is explicitly excluded.",
    ) in result.inapplicable
    empty = evaluate_invariants((), ())
    assert not empty.candidates
    assert {item[0] for item in empty.unsupported} == {
        item.id for item in invariant_definitions()
    }


def test_explicit_exclusion_never_becomes_ready_hypothesis() -> None:
    excluded = observation("8", "attribute", provenance="excluded")
    edge = relationship("8", "shared_data", (excluded,), provenance="excluded")
    result = HypothesisPlanner().generate(
        HypothesisQuery(objective="Inspect the recorded shared value"),
        observations=(excluded,),
        relationships=(edge,),
    )
    assert not result.ready
    assert not result.candidates


def test_conflicting_values_are_referenced_without_being_resolved() -> None:
    left = observation("9", "attribute")
    right = observation("a", "attribute")
    left = left.model_copy(
        update={
            "observation": left.observation.model_copy(
                update={"value": "alpha", "target": "view_one"}
            )
        }
    )
    right = right.model_copy(
        update={
            "observation": right.observation.model_copy(
                update={"value": "beta", "target": "view_two"}
            )
        }
    )
    edge = relationship("9", "shared_data", (left, right))
    result = HypothesisPlanner().generate(
        HypothesisQuery(objective="Compare the recorded views"),
        observations=(left, right),
        relationships=(edge,),
    )
    candidate = next(
        item for item in result.candidates if item.source == "relationship"
    )
    assert candidate.observation_ids == tuple(sorted((left.id, right.id)))
    assert candidate.oracle_provenance == "observed_relationship"
    assert "not proof" in candidate.oracle_uncertainty


def test_duplicate_relationship_candidates_and_small_budgets_are_reported() -> None:
    fact = observation("b", "attribute")
    edge = relationship("b", "dependent_attribute", (fact,))
    query = HypothesisQuery(
        objective="Explore the dependency", limit=1, max_candidates=2
    )
    result = HypothesisPlanner().generate(
        query, observations=(fact,), relationships=(edge, edge), budget=10
    )
    assert len(result.candidates) == 1
    assert result.duplicate_count > 0
    assert result.truncated
    assert any(
        reason.startswith("ranked after the result limit")
        for _, reason in result.omitted
    )


def test_create_is_not_assumed_idempotent() -> None:
    create = observation("4", "operation", detail="create a record")
    edge = relationship("4", "operation_sequence", (create,))
    candidate = next(
        item
        for item in evaluate_invariants((create,), (edge,)).candidates
        if item.family == "idempotency"
    )
    assert candidate.applicability == "conditional"
    assert "not assumed idempotent" in " ".join(candidate.prerequisites)
    assert candidate.oracle_strength == "exploratory"


def test_idempotency_requires_affirmative_stated_requirement() -> None:
    edge = lambda item: relationship("4", "operation_sequence", (item,))
    negated = observation(
        "c",
        "operation",
        provenance="stated_requirement",
        detail="Creating a record is not idempotent",
    )
    mentioned = observation("d", "operation", detail="This flow mentions idempotency")
    affirmed = observation(
        "e",
        "operation",
        provenance="stated_requirement",
        detail="The operation must be idempotent",
    )
    for item in (negated, mentioned):
        candidate = next(
            candidate
            for candidate in evaluate_invariants((item,), (edge(item),)).candidates
            if candidate.family == "idempotency"
        )
        assert candidate.applicability == "conditional"
        assert candidate.oracle_strength == "exploratory"
        assert any(
            "Confirm that this operation" in text for text in candidate.prerequisites
        )
    candidate = next(
        candidate
        for candidate in evaluate_invariants((affirmed,), (edge(affirmed),)).candidates
        if candidate.family == "idempotency"
    )
    assert candidate.applicability == "ready"
    assert candidate.oracle_strength == "stated_requirement"


def test_observation_candidates_respect_query_allowlists_and_exclusions() -> None:
    item = observation("f", "attribute")
    edge = relationship("f", "dependent_attribute", (item,))
    read_only = HypothesisQuery(
        objective="Check the dependency", allowed_operations=("read",)
    )
    result = HypothesisPlanner().generate(
        read_only, observations=(item,), relationships=(edge,)
    )
    assert not result.candidates
    assert any("outside request scope" in reason for _, reason in result.omitted)

    excluded_condition = item.model_copy(
        update={
            "observation": item.observation.model_copy(
                update={"condition": "archived records"}
            )
        }
    )
    excluded_query = HypothesisQuery(
        objective="Check the dependency", excluded_conditions=("archived records",)
    )
    result = HypothesisPlanner().generate(
        excluded_query,
        observations=(excluded_condition,),
        relationships=(edge,),
    )
    assert not result.candidates
    assert any("explicitly excluded" in reason for _, reason in result.omitted)


def test_stated_requirement_strengthens_oracle_provenance() -> None:
    rule = observation("5", "constraint", provenance="stated_requirement")
    edge = relationship("5", "business_constraint", (rule,), provenance="observed")
    candidate = next(
        item
        for item in evaluate_invariants((rule,), (edge,)).candidates
        if item.family == "boundary"
    )
    assert candidate.applicability == "ready"
    assert candidate.oracle_strength == "stated_requirement"


def test_variations_are_bounded_reproducible_and_use_observed_constraints() -> None:
    dimension = InputDimension(
        name="quantity",
        supported_values=(2, 3, 4),
        boundaries=(Boundary(kind="minimum", value=2), Boundary(kind="above", value=4)),
        equivalence_classes=(EquivalenceClass(label="interior", values=(3,)),),
    )
    other = InputDimension(name="mode", supported_values=("manual", "auto"))
    first = plan_variations(
        (dimension, other),
        budget=9,
        state_values=("draft", "active"),
        relationships=("shared_data",),
    )
    again = plan_variations(
        (dimension, other),
        budget=9,
        state_values=("draft", "active"),
        relationships=("shared_data",),
    )
    assert first == again
    assert len(first.cases) <= 9
    assert len({case.id for case in first.cases}) == len(first.cases)
    assert first.pairwise_bounded
    assert any(case.kind == "state_dependent" for case in first.cases)
    assert any(case.kind == "metamorphic" for case in first.cases)
    assert any(case.kind == "invalid" for case in first.cases)
    assert first.estimated_setup_operations == len(first.cases)
    assert first.estimated_verification_checks == len(first.cases)
    assert any(
        "integer increment of one" in assumption
        for case in first.cases
        for assumption in case.assumptions
    )


def test_fallback_returns_candidates_and_keeps_authorization_visible() -> None:
    item = observation("6", "entity")
    edge = relationship("6", "parent_child", (item,))
    request = HypothesisQuery(objective="Explore linked records", limit=4)
    result = HypothesisPlanner().generate(
        request,
        observations=(item,),
        relationships=(edge,),
        authorization=("Only use authorized synthetic records.",),
        budget=4,
    )
    assert result.candidates
    assert all(
        "Only use authorized synthetic records." in candidate.authorization_constraints
        for candidate in result.candidates
    )
    assert result.ready or result.conditional or result.context_discovery
    assert (
        HypothesisPlanner()
        .generate(HypothesisQuery(objective="No application details"))
        .candidates
        == ()
    )
    partial = HypothesisPlanner().generate(
        HypothesisQuery(objective="Need a grounded follow-up"),
        observations=(observation("7", "operation"),),
    )
    assert partial.candidates == ()
    assert partial.context_suggestions
    assert "operation" in partial.context_suggestions[0].lower()


def test_catalog_hypothesis_result_is_preserved_in_composite_plan(
    tmp_path: Path,
) -> None:
    root = ROOT / "knowledge"
    retrieval = Retrieval(root, tmp_path / "catalog.sqlite3")
    retrieval.build_index()
    engine = HeuristicEngine(root, retrieval)
    request = HypothesisQuery.model_validate(
        {
            "objective": "Check dependent ticket choices after editing",
            "context": {
                "components": ["dropdown", "form"],
                "operations": ["update", "read"],
                "conditions": ["dependent_values"],
                "domains": ["helpdesk"],
                "origins": {"components": "observed", "conditions": "observed"},
            },
            "facts": {
                "editable_record": "specified",
                "feature_dependency": "observed",
                "documented_rule": "specified",
                "durable_read": "specified",
            },
            "allowed_operations": ["update", "read"],
            "limit": 3,
        }
    )
    previous = engine.generate_hypotheses(request)
    plan = HypothesisPlanner(engine).generate(request)
    assert plan.catalog_result is not None
    assert plan.catalog_result.model_dump() == previous.model_dump()
    assert {
        item.catalog_hypothesis_id
        for item in plan.candidates
        if item.source == "catalog"
    } == {item.id for item in previous.results}
