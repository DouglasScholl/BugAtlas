"""Replay TASK-080/080B retrieval contexts against a catalog and engine checkout.

Run from the repository whose engine you want to measure. To measure another
checkout with the same methodology, put its ``src`` first on PYTHONPATH and
pass its catalog with ``--root``; the cases and metrics are read from this
script's checkout.

Metrics are computed on the offered list: results the engine did not label
``incompatible``. The raw list (labels ignored) is reported alongside so a
change of label is not mistaken for a change of ranking.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from retrieval_metrics import Judged, legacy_rates, summarize  # noqa: E402

from bugatlas.context import Query  # noqa: E402
from bugatlas.retrieval import Retrieval  # noqa: E402

CASES = HERE.parent / "evaluation" / "task080b" / "retrieval_cases.json"
SETS = ("historical", "dev", "holdout")


def load_cases(path: Path = CASES) -> tuple[list[dict[str, object]], dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["cases"], data["groups"]


def expand(values: object, groups: dict[str, list[str]]) -> frozenset[str]:
    out: set[str] = set()
    for value in values or ():  # type: ignore[union-attr]
        text = str(value)
        out.update(groups[text[1:]] if text.startswith("@") else (text,))
    return frozenset(out)


def judged(case: dict, ranked: list[str], groups: dict, original: bool = False) -> Judged:
    # The original gabarito replaces the revised judgments entirely.
    spec = case["original"] if original else case
    return Judged(
        id=str(case["id"]),
        kind=str(spec["kind"]),
        ranked=tuple(ranked),
        relevant=expand(spec.get("relevant"), groups),
        forbidden=expand(spec.get("forbidden"), groups),
        irrelevant=expand(spec.get("irrelevant"), groups),
    )


def evaluate(root: Path, limit: int = 5) -> dict[str, object]:
    cases, groups = load_cases()
    index = Path(tempfile.mkdtemp()) / "task080.sqlite3"
    engine = Retrieval(root, index)
    engine.build_index()
    rows: list[dict[str, object]] = []
    offered_cases: dict[str, list[Judged]] = {name: [] for name in SETS}
    raw_cases: dict[str, list[Judged]] = {name: [] for name in SETS}
    original_historical: list[Judged] = []
    started = time.perf_counter()
    for case in cases:
        query = Query(limit=limit, diversify=False, **case["query"])  # type: ignore[arg-type]
        result = engine.search_patterns(query)
        raw = [item.id for item in result.results]
        offered = [
            item.id for item in result.results if item.applicability != "incompatible"
        ]
        name = str(case["set"])
        offered_cases[name].append(judged(case, offered, groups))
        raw_cases[name].append(judged(case, raw, groups))
        if name == "historical" and case.get("added_in") is None:
            original_historical.append(
                judged(case, raw, groups, original="original" in case)
            )
        rows.append(
            {
                "id": case["id"],
                "set": name,
                "kind": case["kind"],
                "lang": case.get("lang"),
                "area": case.get("area"),
                "offered": offered,
                "raw": raw,
                "labels": {
                    item.id: item.applicability
                    for item in result.results
                    if item.applicability == "incompatible"
                },
                "diagnostics": list(result.diagnostics),
            }
        )
    elapsed = time.perf_counter() - started
    report: dict[str, object] = {
        "limit": limit,
        "contexts": len(cases),
        "elapsed_seconds": round(elapsed, 3),
        "metrics_offered": {name: summarize(offered_cases[name]) for name in SETS},
        "metrics_raw": {name: summarize(raw_cases[name]) for name in SETS},
        "all_offered": summarize([c for name in SETS for c in offered_cases[name]]),
        # The TASK-080 aggregate on the original 12 contexts and gabarito
        # (Q09 expecting STATE-007), raw list, as TASK-080 computed it.
        "legacy_task080": legacy_rates(original_historical),
        "rows": rows,
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("knowledge"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--summary", action="store_true", help="omit per-case rows")
    args = parser.parse_args()
    report = evaluate(args.root)
    if args.summary:
        report = {key: value for key, value in report.items() if key != "rows"}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
