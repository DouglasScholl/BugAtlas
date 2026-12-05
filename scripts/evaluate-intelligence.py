"""Evaluate contextual retrieval and hypothesis grounding on fictional applications."""

import argparse
import json
import math
import platform
import sqlite3
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from typing import Any

from bugatlas.context import Query, SearchInputError, normalize
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.retrieval import Retrieval
from bugatlas.retrieval_index import fingerprint

PROJECT = Path(__file__).resolve().parents[1]
FIXTURES = PROJECT / "evaluation" / "intelligence" / "cases.json"
K = 5


def ndcg(ids: list[str], relevant: set[str]) -> float:
    gains = [
        1.0 / math.log2(rank + 2) for rank, key in enumerate(ids[:K]) if key in relevant
    ]
    ideal = sum(1.0 / math.log2(rank + 2) for rank in range(min(len(relevant), K)))
    return sum(gains) / ideal if ideal else 0.0


def run_case(
    case: dict[str, Any], engine: Retrieval, planner: HeuristicEngine
) -> dict[str, Any]:
    query = Query.model_validate(case["query"])
    facets, excluded, diagnostics = normalize(query, engine.catalog.taxonomy)
    started = perf_counter()
    retrieval = engine.search_patterns(query)
    retrieval_ms = (perf_counter() - started) * 1000
    result_ids = [item.id for item in retrieval.results]
    relevant = set(case["relevant_patterns"])
    found = set(result_ids[:K]) & relevant
    hypothesis_query = HypothesisQuery.model_validate(case["hypothesis"])
    generation_error = None
    started = perf_counter()
    try:
        generated = planner.generate_hypotheses(hypothesis_query)
        hypotheses = list(generated.results)
    except SearchInputError as error:
        generated = None
        hypotheses = []
        generation_error = str(error)
    generation_ms = (perf_counter() - started) * 1000
    app_components = set(facets.get("components", ()))
    app_operations = set(facets.get("operations", ()))
    incompatible = sum(
        item.applicability == "incompatible" for item in retrieval.results
    )
    excluded_component_values = set(excluded.get("components", ()))
    excluded_operation_values = set(excluded.get("operations", ()))
    hypothesis_exclusion_violations = [
        item.id
        for item in hypotheses
        if set(item.dimensions.components) & excluded_component_values
        or set(item.dimensions.operations) & excluded_operation_values
    ]
    unanchored = [
        item.id
        for item in hypotheses
        if not app_components.intersection(item.dimensions.components)
        or not app_operations.intersection(item.dimensions.operations)
    ]
    conditional = [
        item
        for item in hypotheses
        if item.applicability in {"conditional", "insufficient_context"}
    ]
    disclosed = [
        item
        for item in conditional
        if item.details is not None
        and item.details.compatibility.missing
        and item.rationale
    ]
    mechanisms = {
        item.details.failure_mechanism
        for item in hypotheses
        if item.details is not None
    }
    return {
        "id": case["id"],
        "split": case["split"],
        "normalization_diagnostics": list(diagnostics),
        "normalized": facets,
        "patterns": result_ids,
        "relevant_patterns": sorted(relevant),
        "precision_at_5": len(found) / K,
        "recall_at_5": len(found) / len(relevant) if relevant else 0.0,
        "mrr": next(
            (
                1.0 / (rank + 1)
                for rank, key in enumerate(result_ids)
                if key in relevant
            ),
            0.0,
        ),
        "ndcg_at_5": ndcg(result_ids, relevant),
        "applicability_precision": (
            sum(item.applicability == "applicable" for item in retrieval.results)
            / len(retrieval.results)
            if retrieval.results
            else 0.0
        ),
        "incompatible_rate": incompatible / len(retrieval.results)
        if retrieval.results
        else 0.0,
        "hypotheses": [
            {
                "id": item.id,
                "rule_id": item.sources.rule_id,
                "applicability": item.applicability,
                "components": list(item.dimensions.components),
                "operations": list(item.dimensions.operations),
                "missing": list(item.details.compatibility.missing)
                if item.details is not None
                else [],
            }
            for item in hypotheses
        ],
        "hypothesis_count": len(hypotheses),
        "distinct_mechanisms": len(mechanisms),
        "duplicate_hypotheses": len(hypotheses) - len({item.id for item in hypotheses}),
        "unanchored_hypothesis_rate": len(unanchored) / len(hypotheses)
        if hypotheses
        else 0.0,
        "missing_prerequisite_disclosure_rate": (
            len(disclosed) / len(conditional) if conditional else 1.0
        ),
        "explicit_exclusion_violations": hypothesis_exclusion_violations,
        "retrieval_response_bytes": len(retrieval.model_dump_json().encode()),
        "hypothesis_response_bytes": (
            len(generated.model_dump_json().encode()) if generated is not None else 0
        ),
        "hypothesis_input_error": generation_error,
        "retrieval_ms": retrieval_ms,
        "generation_ms": generation_ms,
        "generation_stats": generated.metadata.model_dump(mode="json")
        if generated is not None
        else None,
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"cases": 0}
    names = (
        "precision_at_5",
        "recall_at_5",
        "mrr",
        "ndcg_at_5",
        "applicability_precision",
        "incompatible_rate",
        "distinct_mechanisms",
        "unanchored_hypothesis_rate",
        "missing_prerequisite_disclosure_rate",
    )
    summary: dict[str, Any] = {"cases": len(rows)}
    for name in names:
        summary[f"mean_{name}"] = round(statistics.mean(row[name] for row in rows), 4)
    summary["duplicate_hypotheses"] = sum(row["duplicate_hypotheses"] for row in rows)
    summary["explicit_exclusion_violations"] = sum(
        len(row["explicit_exclusion_violations"]) for row in rows
    )
    summary["median_retrieval_response_bytes"] = statistics.median(
        row["retrieval_response_bytes"] for row in rows
    )
    summary["median_hypothesis_response_bytes"] = statistics.median(
        row["hypothesis_response_bytes"] for row in rows
    )
    summary["median_retrieval_ms"] = round(
        statistics.median(row["retrieval_ms"] for row in rows), 3
    )
    summary["median_generation_ms"] = round(
        statistics.median(row["generation_ms"] for row in rows), 3
    )
    summary["hypotheses_returned"] = sum(row["hypothesis_count"] for row in rows)
    return summary


def evaluate(root: Path, fixtures: Path) -> dict[str, Any]:
    suite = json.loads(fixtures.read_text(encoding="utf-8"))
    cases = suite["cases"]
    if len(cases) != len({case["id"] for case in cases}):
        raise ValueError("Evaluation case IDs must be unique.")
    with tempfile.TemporaryDirectory(prefix="bugatlas-intelligence-") as directory:
        engine = Retrieval(root, Path(directory) / "index.sqlite3")
        engine.build_index()
        planner = HeuristicEngine(root, engine)
        rows = [run_case(case, engine, planner) for case in cases]
    splits = {
        split: summarize([row for row in rows if row["split"] == split])
        for split in sorted({row["split"] for row in rows})
    }
    return {
        "environment": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "sqlite": sqlite3.sqlite_version,
        },
        "catalog_fingerprint": fingerprint(engine.catalog),
        "fixture_count": len(rows),
        "label_policy": suite["label_policy"],
        "splits": splits,
        "all": summarize(rows),
        "cases": rows,
        "judgment_limits": [
            "Pattern relevance labels are author judgments in this fictional fixture set, not independent product ground truth.",
            "Unanchored rate and prerequisite disclosure are structural proxies; they do not determine whether hypothesis wording assumes an unsupported business workflow.",
            "Latency is a local observation. Response sizes count compact serialized Python models, not the MCP envelope or tokens.",
            "No browser activity, external model behavior or real-world defect discovery is measured.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT / "knowledge")
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.root.resolve(), args.fixtures.resolve())
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8", newline="\n")
        print(f"Evaluated {result['fixture_count']} fictional intelligence fixtures.")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
