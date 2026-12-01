"""Compare the three retrieval modes on pinned, author-labeled contexts."""

import argparse
import json
import math
import platform
import sqlite3
import statistics
import tempfile
from pathlib import Path
from time import perf_counter
from typing import Literal

import yaml
from pydantic import BaseModel

from bugatlas.context import Kind, Mode, Query
from bugatlas.retrieval import Retrieval
from bugatlas.retrieval_index import fingerprint

ROOT = Path(__file__).resolve().parents[1]
MODES: tuple[Mode, ...] = ("structured", "lexical", "hybrid")


class Case(BaseModel):
    id: str
    split: Literal["development", "held_out"]
    rationale: str
    query: Query
    relevant: dict[str, int]
    excluded: tuple[str, ...] = ()
    kind: Kind = "pattern"


def percentile(samples: list[float], fraction: float) -> float:
    return sorted(samples)[math.ceil(len(samples) * fraction) - 1]


def measure_scale(service: Retrieval, directory: Path, query: Query) -> dict:
    """Measure repeated record shapes with distinct IDs and valid internal references."""
    source = directory / "synthetic-knowledge"
    (source / "taxonomy").mkdir(parents=True)

    def write(path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")

    write(
        source / "taxonomy" / "vocabulary.yaml",
        service.catalog.taxonomy.model_dump(mode="json"),
    )
    for replica in range(10):
        ids = {}
        for key in service.entries:
            prefix, number = key.split("-")
            ids[key] = f"{prefix}-{int(number) + 1000 * replica:03d}"
        for key, entry in service.entries.items():
            row = entry.model_dump(mode="json")
            row["id"] = ids[key]
            path = source / "heuristics"
            if key in service.patterns:
                path = source / "patterns" / row["category"]
                for field in ("related_patterns", "related_heuristics"):
                    row[field] = [ids[reference] for reference in row[field]]
            write(path / f"{row['id']}.yaml", row)
    scaled = Retrieval(source, directory / "scale.sqlite3")
    start = perf_counter()
    scaled.build_index()
    build_ms = (perf_counter() - start) * 1000
    sample = query.model_copy(update={"diversify": False})
    scaled.search_patterns(sample)
    latencies = []
    for _ in range(30):
        start = perf_counter()
        scaled.search_patterns(sample)
        latencies.append((perf_counter() - start) * 1000)
    return {
        "entries": len(scaled.entries),
        "index_build_ms": build_ms,
        "index_bytes": scaled.index.stat().st_size,
        "median_ms": statistics.median(latencies),
        "p95_ms": percentile(latencies, 0.95),
        "samples": len(latencies),
    }


def evaluate(
    service: Retrieval,
    cases: list[Case],
    mode: Mode,
    k: int,
    *,
    diversify: bool = False,
) -> dict:
    rows = []
    samples = []
    for case in cases:
        search = (
            service.search_patterns
            if case.kind == "pattern"
            else service.search_heuristics
        )
        query = case.query.model_copy(
            update={"mode": mode, "limit": k, "diversify": diversify}
        )
        result = search(query)
        for _ in range(3):
            start = perf_counter()
            search(query)
            samples.append((perf_counter() - start) * 1000)
        ids = [match.id for match in result.results]
        hits = [case.relevant.get(key, 0) for key in ids]
        ideal = sorted(case.relevant.values(), reverse=True)[:k]

        def dcg(grades: list[int]) -> float:
            return sum(
                (2**grade - 1) / math.log2(rank + 2)
                for rank, grade in enumerate(grades)
            )

        rows.append(
            {
                "id": case.id,
                "expected": list(case.relevant),
                "returned": ids,
                "precision": sum(grade > 0 for grade in hits) / k,
                "recall": sum(grade > 0 for grade in hits) / len(case.relevant),
                "reciprocal_rank": next(
                    (1 / rank for rank, grade in enumerate(hits, 1) if grade), 0
                ),
                "ndcg": dcg(hits) / dcg(ideal),
                "exclusion_violation": int(any(key in case.excluded for key in ids)),
                "duplicate_rate": (len(ids) - len(set(ids))) / max(1, len(ids)),
                "category_count": len({item.category for item in result.results}),
            }
        )
    return {
        "mode": mode,
        "k": k,
        "diversify": diversify,
        "averages": {
            key: statistics.fmean(row[key] for row in rows)
            for key in (
                "precision",
                "recall",
                "reciprocal_rank",
                "ndcg",
                "exclusion_violation",
                "duplicate_rate",
                "category_count",
            )
        },
        "median_ms": statistics.median(samples),
        "p95_ms": percentile(samples, 0.95),
        "samples": len(samples),
        "cases": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--scale", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT / "knowledge")
    args = parser.parse_args()
    raw = json.loads((ROOT / "evaluation" / "queries.json").read_text(encoding="utf-8"))
    cases = [Case.model_validate(item) for item in raw]
    with tempfile.TemporaryDirectory() as folder:
        service = Retrieval(args.root, Path(folder) / "index.sqlite3")
        if len(cases) < 30 or len({case.id for case in cases}) != len(cases):
            raise ValueError("Expected at least 30 uniquely identified cases.")
        for case in cases:
            pool = service.patterns if case.kind == "pattern" else service.heuristics
            if (
                not case.relevant
                or not case.relevant.keys() <= pool.keys()
                or not set(case.excluded) <= pool.keys()
                or min(case.relevant.values()) <= 0
                or case.relevant.keys() & set(case.excluded)
            ):
                raise ValueError(f"Invalid relevance judgments: {case.id}")
        start = perf_counter()
        service.build_index()
        build_ms = (perf_counter() - start) * 1000
        splits = {
            split: [case for case in cases if case.split == split]
            for split in ("development", "held_out")
        }
        configurations = {
            split: [
                evaluate(service, group[:1] if args.smoke else group, mode, k)
                for mode in MODES
                for k in ((5,) if args.smoke else (5, 10))
            ]
            for split, group in splits.items()
        }
        diversity = evaluate(
            service,
            splits["held_out"][:1] if args.smoke else splits["held_out"],
            "hybrid",
            5,
            diversify=True,
        )
        sample = cases[0].query.model_copy(update={"limit": 5})
        compact = service.search_patterns(sample)
        detailed = service.search_patterns(
            sample.model_copy(update={"detail": "detailed"})
        )
        sizes = {
            "compact": len(compact.model_dump_json(exclude_none=True).encode()),
            "detailed": len(detailed.model_dump_json(exclude_none=True).encode()),
            "full": len(
                json.dumps(
                    [
                        service.get_pattern(row.id).model_dump(mode="json")
                        for row in compact.results
                    ]
                ).encode()
            ),
        }
        result = {
            "environment": {
                "system": platform.platform(),
                "processor": platform.processor(),
                "python": platform.python_version(),
                "sqlite": sqlite3.sqlite_version,
            },
            "case_counts": {split: len(group) for split, group in splits.items()},
            "weights": service.weights,
            "catalog_fingerprint": fingerprint(service.catalog),
            "index_build_ms": build_ms,
            "index_bytes": service.index.stat().st_size,
            "response_bytes": sizes,
            "configurations": configurations,
            "diversity_comparison": diversity,
        }
        if args.scale:
            result["synthetic_scale"] = measure_scale(
                service, Path(folder), cases[0].query
            )
    if any(
        row["averages"]["exclusion_violation"] or row["averages"]["duplicate_rate"]
        for group in (*configurations.values(), [diversity])
        for row in group
    ):
        raise SystemExit("Retrieval safety invariant violated.")
    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8", newline="\n")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
