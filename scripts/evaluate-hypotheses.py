"""Run offline functional QA hypothesis comparisons against authored fixtures."""

import argparse
import json
import platform
import sqlite3
import tempfile
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

from bugatlas.context import tokens
from bugatlas.heuristic_engine import (
    GenerationTiming,
    HeuristicEngine,
    evaluate_compatibility,
    normalize_rule_context,
)
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.knowledge.models import CombinationRule
from bugatlas.retrieval import Retrieval

REPO = Path(__file__).resolve().parents[1]
KNOWLEDGE = REPO / "knowledge"
CASES = REPO / "evaluation/hypotheses/cases.json"
ARMS = ("static_patterns", "unconstrained_combinations", "contextual_engine")


class FixtureModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Case(FixtureModel):
    id: str
    split: Literal["development", "held_out"]
    title: str
    query: HypothesisQuery
    applicable_patterns: list[str]
    applicable_heuristics: list[str]
    expected_mechanisms: list[str]
    expected_rules: list[str]
    expected_conditions: list[str]
    prohibited_rules: list[str]
    prerequisites: list[str]
    evaluation_criteria: list[str]
    ambiguities: str
    compare_order: bool = False
    ignored_observation: bool = False
    previously_investigated_rule: str | None = None


class FixtureSuite(FixtureModel):
    version: Literal["1"]
    judgments: str
    cases: list[Case]


def fixture_suite(path: Path, engine: HeuristicEngine) -> FixtureSuite:
    suite = FixtureSuite.model_validate_json(path.read_bytes())
    if len(suite.cases) < 40 or len({case.id for case in suite.cases}) != len(
        suite.cases
    ):
        raise ValueError("Expected at least 40 unique case identifiers.")
    if {case.split for case in suite.cases} != {"development", "held_out"}:
        raise ValueError("Both development and held-out splits are required.")
    mechanisms = {rule.mechanism for rule in engine.rules}
    rule_ids = {rule.id for rule in engine.rules}
    taxonomy = engine.retrieval.catalog.taxonomy
    for case in suite.cases:
        normalize_rule_context(case.query, taxonomy)
        for values, known in (
            (case.applicable_patterns, engine.retrieval.patterns),
            (case.applicable_heuristics, engine.retrieval.heuristics),
            (case.expected_mechanisms, mechanisms),
            (case.expected_rules + case.prohibited_rules, rule_ids),
            (case.expected_conditions, taxonomy.conditions),
        ):
            if set(values).difference(known):
                raise ValueError(f"{case.id}: unknown fixture judgment reference.")
        if set(case.expected_rules).intersection(case.prohibited_rules):
            raise ValueError(f"{case.id}: contradictory judgments.")
        if not (
            case.title
            and case.evaluation_criteria
            and case.prerequisites
            and case.ambiguities
        ):
            raise ValueError(f"{case.id}: incomplete review criteria.")
        if (
            case.previously_investigated_rule
            and case.previously_investigated_rule not in rule_ids
        ):
            raise ValueError(f"{case.id}: unknown previous rule.")
    return suite


def payload_bytes(value: object) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def static_patterns(case: Case, retrieval: Retrieval) -> tuple[dict, dict[str, float]]:
    start = perf_counter()
    request = case.query
    query = request.context.model_copy(
        update={
            "text": " ".join(tokens(f"{request.objective} {request.context.text}")),
            "limit": request.limit,
            "detail": "compact",
            "diversify": request.diversify,
            "observations": (),
        }
    )
    result = retrieval.search_patterns(query)
    score = {item.id: item.score for item in result.results}
    expected = set(case.applicable_patterns)
    observed = {item.id for item in result.results}
    return {
        "labeled": bool(expected),
        "hits": len(expected & observed),
        "returned": len(result.results),
        "duplicate_count": len(result.results) - len(observed),
        "irregular_provenance": sum(not item.id for item in result.results),
        "categories": len({item.category for item in result.results}),
        "bytes": payload_bytes(result.model_dump(mode="json", exclude_none=True)),
        "ms": (perf_counter() - start) * 1000,
    }, score


def combination_record(rule: CombinationRule, condition: str) -> dict:
    return {
        "rule": rule.id,
        "mechanism": rule.mechanism,
        "category": rule.category,
        "components": sorted(rule.requires.components),
        "operations": sorted(rule.requires.operations),
        "condition": condition,
        "patterns": rule.patterns,
        "heuristics": rule.heuristics,
    }


def combination_metrics(case: Case, engine: HeuristicEngine, rows: list[dict]) -> dict:
    context = normalize_rule_context(case.query, engine.retrieval.catalog.taxonomy)
    rule_ids = set(case.expected_rules)
    mechanism_ids = set(case.expected_mechanisms)
    conditions = set(case.expected_conditions)
    prohibited = set(case.prohibited_rules)
    keys = {
        (
            row["mechanism"],
            tuple(row["components"]),
            tuple(row["operations"]),
            row["condition"],
        )
        for row in rows
    }
    counts: Counter[str] = Counter()
    for row in rows:
        rule = engine.get_combination_rule(row["rule"])
        status = evaluate_compatibility(rule, context, row["condition"]).status
        counts[status] += 1
        counts["hits"] += (
            row["rule"] in rule_ids
            and row["mechanism"] in mechanism_ids
            and (not conditions or row["condition"] in conditions)
        )
        counts["prohibited_rule_hits"] += row["rule"] in prohibited
        counts["irregular_provenance"] += not (
            row["rule"] and row["patterns"] and row["heuristics"]
        )
        counts["novel_footprints"] += not any(
            set(row["components"]) <= set(pattern.applicability.components)
            and set(row["operations"]) <= set(pattern.applicability.operations)
            and row["condition"] in pattern.applicability.conditions
            for key in row["patterns"]
            if (pattern := engine.retrieval.patterns.get(key)) is not None
        )
    return {
        "labeled": bool(rule_ids),
        "hits": counts["hits"],
        "returned": len(rows),
        "compatible_returned": len(rows)
        - counts["incompatible"]
        - counts["out_of_scope"],
        "fully_compatible": counts["compatible"],
        "out_of_scope": counts["out_of_scope"],
        "prohibited_rule_hits": counts["prohibited_rule_hits"],
        "duplicate_count": len(rows) - len(keys),
        "mechanisms": len({row["mechanism"] for row in rows}),
        "categories": len({row["category"] for row in rows}),
        "irregular_provenance": counts["irregular_provenance"],
        "novel_footprints": counts["novel_footprints"],
    }


def unconstrained(
    case: Case, engine: HeuristicEngine, scores: dict[str, float], retrieval_ms: float
) -> dict:
    """Offline-only comparator. Sort authored variants without applying any gates."""
    start = perf_counter()
    context = normalize_rule_context(case.query, engine.retrieval.catalog.taxonomy)
    variants = [
        (
            -(
                14 * max((scores.get(key, 0) for key in rule.patterns), default=0) / 100
                + 8
                * len(
                    set(rule.requires.components)
                    & set(context.facets.get("components", ()))
                )
                / len(rule.requires.components)
                + 8
                * len(
                    set(rule.requires.operations)
                    & set(context.facets.get("operations", ()))
                )
                / len(rule.requires.operations)
                + 3 * (condition in context.facets.get("conditions", ()))
            ),
            rule.id,
            condition,
            rule,
        )
        for rule in engine.list_combination_rules()
        for condition in rule.conditions
    ]
    rows = [
        combination_record(rule, condition)
        for _, _, condition, rule in sorted(variants)[: case.query.limit]
    ]
    elapsed = (perf_counter() - start) * 1000
    return {
        **combination_metrics(case, engine, rows),
        "examined": len(variants),
        "bytes": payload_bytes(rows),
        "ms": elapsed + retrieval_ms,
        "combination_ms": elapsed,
    }


def contextual(case: Case, engine: HeuristicEngine) -> dict:
    timing = GenerationTiming()
    query = case.query
    if case.previously_investigated_rule:
        initial = engine.generate_hypotheses(query)
        prior = next(
            item.id
            for item in initial.results
            if item.sources.rule_id == case.previously_investigated_rule
        )
        query = query.model_copy(update={"investigated": (prior,)})
    start = perf_counter()
    result = engine.generate_hypotheses(query, timing=timing)
    elapsed = (perf_counter() - start) * 1000
    rows = [
        combination_record(
            engine.get_combination_rule(item.sources.rule_id), item.dimensions.condition
        )
        for item in result.results
    ]
    detailed = engine.generate_hypotheses(
        query.model_copy(update={"detail": "detailed"})
    )
    structured_signal_errors = sum(
        (origin.origin == "proposed" and origin.dimension != "conditions")
        or (
            origin.dimension == "facts"
            and origin.origin != query.facts.get(origin.value, "unknown")
        )
        for item in detailed.results
        if item.details
        for origin in item.details.compatibility.signals
    )
    if case.ignored_observation:
        clean = query.model_copy(
            update={"context": query.context.model_copy(update={"observations": ()})}
        )
        assert result == engine.generate_hypotheses(clean)
    if case.compare_order:
        reverse = query.model_copy(
            update={
                "context": query.context.model_copy(
                    update={
                        "components": tuple(reversed(query.context.components)),
                        "operations": tuple(reversed(query.context.operations)),
                        "conditions": tuple(reversed(query.context.conditions)),
                    }
                )
            }
        )
        assert result == engine.generate_hypotheses(reverse)
    if case.previously_investigated_rule:
        assert any(
            item.details
            and item.details.ranking.penalties.get("previously_investigated") == 18
            for item in detailed.results
        )
    assert result.metadata.examined <= query.max_candidates
    assert result.metadata.generated <= query.max_generated and len(rows) <= query.limit
    return {
        **combination_metrics(case, engine, rows),
        **result.metadata.model_dump(),
        "structured_signal_errors": structured_signal_errors,
        "bytes": payload_bytes(result.model_dump(mode="json", exclude_none=True)),
        "detailed_bytes": payload_bytes(
            detailed.model_dump(mode="json", exclude_none=True)
        ),
        "ms": elapsed,
        "ranking_ms": timing.ranking_ms,
    }


def summarize(rows: list[dict]) -> dict:
    rated = [row for row in rows if row["labeled"]]
    returned = sum(row["returned"] for row in rows)
    summary = {
        "cases": len(rows),
        "labeled_cases": len(rated),
        "label_hit_rate": sum(row["hits"] > 0 for row in rated) / len(rated)
        if rated
        else None,
        "returned": returned,
        "structural_duplicate_rate": sum(row["duplicate_count"] for row in rows)
        / max(1, returned),
        "complete_provenance_rate": 1
        - sum(row["irregular_provenance"] for row in rows) / max(1, returned),
        "mean_categories": sum(row["categories"] for row in rows) / len(rows),
        "median_ms": round(median(row["ms"] for row in rows), 3),
        "median_bytes": median(row["bytes"] for row in rows),
    }
    if "compatible_returned" in rows[0]:
        summary.update(
            {
                "compatibility_precision": sum(
                    row["compatible_returned"] for row in rows
                )
                / max(1, returned),
                "full_compatibility_rate": sum(row["fully_compatible"] for row in rows)
                / max(1, returned),
                "explicit_scope_violation_rate": sum(
                    row["out_of_scope"] for row in rows
                )
                / max(1, returned),
                "prohibited_rule_hits": sum(
                    row["prohibited_rule_hits"] for row in rows
                ),
                "mean_mechanisms": sum(row["mechanisms"] for row in rows) / len(rows),
                "novel_footprint_rate": sum(row["novel_footprints"] for row in rows)
                / max(1, returned),
                "examined": sum(row["examined"] for row in rows),
            }
        )
    if "ranking_ms" in rows[0]:
        summary.update(
            {
                "median_ranking_ms": round(
                    median(row["ranking_ms"] for row in rows), 3
                ),
                "median_detailed_bytes": median(row["detailed_bytes"] for row in rows),
                "accepted_candidates": sum(row["accepted"] for row in rows),
                "rejected_candidates": sum(row["rejected"] for row in rows),
                "duplicates_removed": sum(row["duplicates"] for row in rows),
                "structured_signal_errors": sum(
                    row["structured_signal_errors"] for row in rows
                ),
            }
        )
    return summary


def scaling(case: Case, engine: HeuristicEngine, root: Path) -> dict:
    target = root / "rules"
    target.mkdir()
    for copy in range(10):
        for index, rule in enumerate(engine.rules, start=1):
            key = f"COMB-{1000 + 100 * copy + index}"
            data = {**rule.model_dump(mode="json"), "id": key}
            (target / f"{key}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    start = perf_counter()
    expanded = HeuristicEngine(root, engine.retrieval)
    load_ms = (perf_counter() - start) * 1000
    timings = []
    timing = GenerationTiming()
    ranking = []
    for _ in range(9):
        start = perf_counter()
        result = expanded.generate_hypotheses(case.query, timing=timing)
        timings.append((perf_counter() - start) * 1000)
        ranking.append(timing.ranking_ms)
    return {
        "catalog_rules": len(expanded.rules),
        "catalog_load_ms": round(load_ms, 3),
        "median_generation_ms": round(median(timings), 3),
        "median_ranking_ms": round(median(ranking), 3),
        "compact_bytes": payload_bytes(
            result.model_dump(mode="json", exclude_none=True)
        ),
        "stats": result.metadata.model_dump(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, default=CASES)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--scale", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        retrieval = Retrieval(KNOWLEDGE, path / "evaluation.sqlite3")
        engine = HeuristicEngine(KNOWLEDGE, retrieval)
        suite = fixture_suite(args.fixtures, engine)
        retrieval.build_index()
        smoke_ids = {
            "HGEN-001",
            "HGEN-003",
            "HGEN-033",
            "HGEN-034",
            "HGEN-037",
            "HGEN-038",
            "HGEN-040",
        }
        cases = [case for case in suite.cases if not args.smoke or case.id in smoke_ids]
        if args.smoke:
            for split in ("development", "held_out"):
                if not any(case.split == split for case in cases):
                    cases.append(
                        next(case for case in suite.cases if case.split == split)
                    )
        rows = []
        for case in cases:
            base, scores = static_patterns(case, retrieval)
            compared = {
                "static_patterns": base,
                "unconstrained_combinations": unconstrained(
                    case, engine, scores, base["ms"]
                ),
                "contextual_engine": contextual(case, engine),
            }
            result = compared["contextual_engine"]
            assert (
                result["out_of_scope"]
                == result["prohibited_rule_hits"]
                == result["structured_signal_errors"]
                == 0
            )
            rows.append({"id": case.id, "split": case.split, "arms": compared})
        report = {
            "fixture_count": len(suite.cases),
            "executed_cases": len(rows),
            "judgments": suite.judgments,
            "python": platform.python_version(),
            "platform": platform.system(),
            "sqlite": sqlite3.sqlite_version,
            "summary": {
                split: {
                    arm: summarize(
                        [row["arms"][arm] for row in rows if row["split"] == split]
                    )
                    for arm in ARMS
                }
                for split in ("development", "held_out")
            },
            "cases": rows,
        }
        if args.scale:
            report["synthetic_scale"] = scaling(
                next(case for case in suite.cases if case.query.max_candidates == 200),
                engine,
                path,
            )
    content = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(content, encoding="utf-8")
        print(f"Validated {len(suite.cases)} fixtures and evaluated {len(rows)} cases.")
    else:
        print(content, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
