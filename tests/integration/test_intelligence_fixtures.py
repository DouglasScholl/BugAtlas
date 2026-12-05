import importlib.util
import json
from pathlib import Path

from bugatlas.retrieval import Retrieval

ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE = ROOT / "knowledge"
FIXTURES = ROOT / "evaluation" / "intelligence" / "cases.json"
EVALUATOR_PATH = ROOT / "scripts" / "evaluate-intelligence.py"
SPEC = importlib.util.spec_from_file_location("evaluate_intelligence", EVALUATOR_PATH)
assert SPEC is not None and SPEC.loader is not None
EVALUATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVALUATOR)


def test_domain_independent_intelligence_scenarios() -> None:
    suite = json.loads(FIXTURES.read_text(encoding="utf-8"))
    cases = suite["cases"]
    catalog = Retrieval(KNOWLEDGE).catalog
    patterns = {item.id for item in catalog.patterns}
    assert len(cases) == 8
    assert len({case["id"] for case in cases}) == len(cases)
    assert {case["split"] for case in cases} == {"development", "held_out"}
    for case in cases:
        assert set(case["relevant_patterns"]) <= patterns

    report = EVALUATOR.evaluate(KNOWLEDGE, FIXTURES)
    assert report["fixture_count"] == 8
    assert report["all"]["duplicate_hypotheses"] == 0
    assert report["all"]["explicit_exclusion_violations"] == 0
    assert all(case["hypothesis_input_error"] is None for case in report["cases"])
    assert all(
        case["normalization_diagnostics"]
        for case in report["cases"]
        if case["id"] == "INT-HOLD-006"
    )
