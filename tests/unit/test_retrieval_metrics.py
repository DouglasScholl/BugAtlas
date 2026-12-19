"""Unit tests for TASK-080B retrieval metrics on artificial ranked lists."""

import importlib.util
import sys
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / "scripts" / "retrieval_metrics.py"
spec = importlib.util.spec_from_file_location("retrieval_metrics", PATH)
assert spec and spec.loader
metrics = importlib.util.module_from_spec(spec)
sys.modules["retrieval_metrics"] = metrics
spec.loader.exec_module(metrics)
Judged = metrics.Judged

R = frozenset({"A", "B", "C"})
X = frozenset({"X", "Y", "Z"})  # judged irrelevant
F = frozenset({"F"})  # forbidden


def case(ranked: tuple[str, ...], kind: str = "must", **kw: object) -> Judged:
    defaults: dict[str, object] = {"relevant": R, "irrelevant": X, "forbidden": F}
    if kind == "abstain":
        defaults["relevant"] = frozenset()
    defaults.update(kw)
    return Judged(id="c", kind=kind, ranked=ranked, **defaults)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("ranked", "p1", "p3", "hit1", "hit3"),
    [
        (("A", "X", "Y"), 1.0, 1 / 3, True, True),  # one of three relevant
        (("X", "A", "B"), 0.0, 2 / 3, False, True),  # two of three
        (("A", "B", "C"), 1.0, 1.0, True, True),  # all relevant
        (("X", "Y", "Z"), 0.0, 0.0, False, False),  # none relevant
        ((), 0.0, 0.0, False, False),  # empty list
        (("A",), 1.0, 1 / 3, True, True),  # fewer than three results
    ],
)
def test_precision_and_hit_rate(
    ranked: tuple[str, ...], p1: float, p3: float, hit1: bool, hit3: bool
) -> None:
    item = case(ranked)
    assert metrics.precision_at(item, 1) == pytest.approx(p1)
    assert metrics.precision_at(item, 3) == pytest.approx(p3)
    assert metrics.hit_at(item, 1) is hit1
    assert metrics.hit_at(item, 3) is hit3


def test_not_forbidden_but_irrelevant_is_not_relevant() -> None:
    """The former aggregate passed a must_not case with any non-forbidden first result."""
    item = case(("X", "Y"), kind="must_not")
    assert metrics.passes(item)
    assert metrics.legacy_rates([item])["legacy_pass_at_1"] == 1.0
    # As a positive query the same ranking has no hit and zero precision.
    positive = case(("X", "Y"))
    assert not metrics.hit_at(positive, 1)
    assert metrics.precision_at(positive, 3) == 0.0


def test_unjudged_result_excludes_case_from_precision() -> None:
    item = case(("A", "Q", "B"))
    assert metrics.precision_at(item, 1) == 1.0
    assert metrics.precision_at(item, 3) is None
    summary = metrics.summarize([item])
    assert summary["precision_at_3"] == {
        "value": None,
        "cases": 0,
        "excluded_unjudged": 1,
    }
    assert summary["hit_rate_at_3"]["rate"] == 1.0


def test_summary_denominators_by_kind() -> None:
    cases = [
        case(("A", "X"), relevant=R),  # must, hit@1
        case(("X", "A"), relevant=R),  # must, hit@3 only
        case((), relevant=R),  # must, improper abstention
        case(("F", "A"), kind="may"),  # may with forbidden
        case((), kind="may"),  # may, empty allowed
        case(("X",), kind="must_not"),  # must_not passes
        case(("F",), kind="must_not"),  # must_not fails
        case((), kind="abstain"),  # correct abstention
        case(("X",), kind="abstain"),  # missed abstention
    ]
    summary = metrics.summarize(cases)
    assert summary["cases"] == {"must": 3, "may": 2, "must_not": 2, "abstain": 2}
    assert summary["hit_rate_at_1"] == {"numerator": 1, "denominator": 3, "rate": 0.333}
    assert summary["hit_rate_at_3"]["numerator"] == 2
    assert summary["improper_abstention"] == {
        "numerator": 1,
        "denominator": 3,
        "rate": 0.333,
    }
    assert summary["correct_abstention"] == {
        "numerator": 1,
        "denominator": 2,
        "rate": 0.5,
    }
    assert summary["optional_empty"]["numerator"] == 1
    incompatible = summary["incompatible_results"]
    assert incompatible["numerator"] == 2
    assert incompatible["denominator"] == 9  # offered results across all cases
    assert incompatible["cases_with_incompatible"] == 2
    # passes: must hit@3 x2, may empty, must_not clean, abstain empty
    assert summary["scenario_pass"]["numerator"] == 5


def test_empty_summary_has_null_rates() -> None:
    summary = metrics.summarize([])
    assert summary["hit_rate_at_1"]["rate"] is None
    assert summary["precision_at_3"]["value"] is None


def test_invalid_cases_are_rejected() -> None:
    with pytest.raises(ValueError):
        Judged(id="x", kind="must", ranked=())
    with pytest.raises(ValueError):
        Judged(id="x", kind="must_not", ranked=())
    with pytest.raises(ValueError):
        Judged(id="x", kind="other", ranked=())
    with pytest.raises(ValueError):
        Judged(
            id="x",
            kind="must",
            ranked=(),
            relevant=frozenset({"A"}),
            irrelevant=frozenset({"A"}),
        )
    with pytest.raises(ValueError):
        metrics.precision_at(case(("A",)), 0)
