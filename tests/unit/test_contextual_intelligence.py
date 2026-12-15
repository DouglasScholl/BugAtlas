"""I3/I4: observations become contextual, contradiction-aware hypotheses.

Checks content (titles, procedure, oracle, unknowns), never only the ranking score.
Fixtures are the five fictional scenarios in evaluation/phase-i3/scenarios.py.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation" / "phase-i3"))
from scenarios import planner, run, scenarios

from bugatlas.contextual import find_divergences


@pytest.fixture(scope="module")
def results() -> dict[str, list[dict]]:
    engine = planner()
    return {name: run(name, spec, engine) for name, spec in scenarios().items()}


def _text(row: dict) -> str:
    return " ".join(
        [row["title"], *row["procedure"], row["oracle"], row["uncertainty"]]
    )


def _top(rows: list[dict]) -> dict:
    return rows[0]


def test_divergent_totals_lead_with_the_observed_values(results) -> None:
    rows = results["totals_diverge"]
    top = _top(rows)
    assert (
        "Parcel list total" in top["title"] and "Dashboard parcel total" in top["title"]
    )
    assert "120" in top["title"] and "118" in top["title"]
    # One contextual hypothesis replaces the generic relationship restatement.
    assert not any(row["title"].endswith("(shared data).") for row in rows)
    assert any("value 120" in step for step in top["procedure"])
    assert "Do not decide which value is correct" in " ".join(top["procedure"])
    assert top["state"] == "ready" and top["oracle_basis"] == "observed_relationship"


def test_criteria_difference_quotes_each_description(results) -> None:
    top = _top(results["criteria_differ"])
    steps = " ".join(top["procedure"])
    assert "Counts only dispatched shipments" in steps
    assert "Counts every shipment created" in steps
    assert "different criteria" in top["title"]
    assert "Requirement unknown" in top["uncertainty"]


def test_state_inconsistency_names_both_observed_states(results) -> None:
    top = _top(results["states_inconsistent"])
    steps = " ".join(top["procedure"])
    assert "state delivered" in steps and "state in_transit" in steps
    assert "different states" in top["title"]
    # A complementary invariant stays; it is a different test, not a restatement.
    assert any(row["source"] == "invariant" for row in results["states_inconsistent"])


def test_similar_components_contrast_contexts_and_keep_the_basic_check(results) -> None:
    rows = results["similar_components"]
    assert "2 contexts" in _top(rows)["title"]
    steps = " ".join(_top(rows)["procedure"])
    assert "keeps the page number" in steps and "resets to page one" in steps
    basic = [row for row in rows if row["source"] == "catalog"]
    assert basic, "the pertinent basic check is preserved"
    assert '(observed: "' in basic[0]["title"]


def test_simple_system_invents_no_contradiction(results) -> None:
    rows = results["simple_consistent"]
    assert {row["source"] for row in rows} == {"catalog"}
    assert not find_divergences(
        scenarios()["simple_consistent"]["observations"],
        scenarios()["simple_consistent"]["relationships"],
    )
    # Context is quoted from the records and the expected value stays unknown.
    assert all("expected value is unknown" in row["oracle"] for row in rows)
    assert any('"Parcel sort by date"' in row["title"] for row in rows)


def test_hypotheses_never_state_a_business_rule(results) -> None:
    for name in (
        "totals_diverge",
        "criteria_differ",
        "states_inconsistent",
        "similar_components",
    ):
        for row in results[name]:
            assert "must" not in row["title"] and "should be" not in row["title"]
        assert "requirement" in _text(_top(results[name])).lower(), name


def test_recommendations_are_distinct_not_replicas(results) -> None:
    for rows in results.values():
        assert len({row["title"] for row in rows}) == len(rows)
        assert len({tuple(row["procedure"]) for row in rows}) == len(rows)


def test_contradictions_are_bounded_and_deterministic() -> None:
    spec = scenarios()["totals_diverge"]
    first = find_divergences(spec["observations"], spec["relationships"])
    second = find_divergences(spec["observations"], spec["relationships"])
    assert first == second and 1 <= len(first) <= 8
