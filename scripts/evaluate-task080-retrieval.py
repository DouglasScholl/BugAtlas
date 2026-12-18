"""Compare TASK-080 retrieval contexts against a catalog and engine checkout."""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

from bugatlas.context import Query
from bugatlas.retrieval import Retrieval

COMMERCE = {"RULE-003", "RULE-006", "RULE-009"}

# Relevance was fixed from the TASK-079B queries before ranking changes.
CASES: tuple[dict[str, object], ...] = (
    {
        "id": "Q01",
        "kind": "must_not",
        "query": {
            "domains": ("cybersecurity",),
            "components": ("form", "workflow"),
            "operations": ("cancel", "read"),
            "text": "cancel a pending firewall policy change",
        },
        "forbidden": COMMERCE,
    },
    {
        "id": "Q02",
        "kind": "must_not",
        "query": {
            "components": ("form", "workflow"),
            "operations": ("cancel", "read"),
            "text": "cancel a pending configuration change",
        },
        "forbidden": COMMERCE,
    },
    {
        "id": "Q03",
        "kind": "must",
        "query": {
            "domains": ("ecommerce",),
            "components": ("workflow", "data_table"),
            "operations": ("cancel", "read"),
            "text": "cancel an order and reverse the charge",
        },
        "wanted": {"RULE-009"},
    },
    {
        "id": "Q04",
        "kind": "must",
        "query": {
            "domains": ("generic_web",),
            "components": ("search_field", "data_table"),
            "operations": ("filter", "read"),
            "text": "filter the configuration list and read the counts",
        },
        "wanted": {"SEARCH-007"},
    },
    {
        "id": "Q05",
        "kind": "may",
        "query": {
            "components": ("search_field", "data_table"),
            "operations": ("filter", "read"),
            "text": "filter the list and read facet counts",
        },
        "wanted": {"SEARCH-007"},
    },
    {
        "id": "Q06",
        "kind": "must_not",
        "query": {
            "domains": ("generic_web",),
            "components": ("form", "workflow"),
            "operations": ("cancel", "read"),
            "text": "cancel pending settings",
        },
        "forbidden": COMMERCE,
    },
    {
        "id": "Q07",
        "kind": "abstain",
        "query": {"text": "explore the application"},
    },
    {
        "id": "Q08",
        "kind": "must_not",
        "query": {"text": "change the rule order in the policy editor"},
        "forbidden": COMMERCE,
    },
    {
        "id": "Q09",
        "kind": "must",
        "query": {
            "domains": ("helpdesk",),
            "components": ("workflow", "form"),
            "operations": ("restore", "read"),
            "text": "reopen a closed ticket",
        },
        "wanted": {"STATE-007"},
    },
    {
        "id": "Q10",
        "kind": "must_not",
        "query": {
            "domains": ("erp",),
            "components": ("form", "workflow"),
            "operations": ("cancel", "read"),
            "text": "cancel a pending configuration change",
        },
        "forbidden": COMMERCE,
    },
    {
        "id": "Q11",
        "kind": "must",
        "query": {
            "domains": ("scheduling",),
            "components": ("date_picker", "search_field"),
            "operations": ("filter", "read"),
            "text": "show records for today",
        },
        "wanted": {"TIME-001"},
    },
    {
        "id": "Q12",
        "kind": "must_not",
        "query": {
            "domains": ("network",),
            "components": ("form", "workflow"),
            "operations": ("cancel", "read"),
            "text": "cancel a pending interface change",
        },
        "forbidden": COMMERCE,
    },
)


def evaluate(root: Path) -> dict[str, object]:
    index = Path(tempfile.mkdtemp()) / "task080.sqlite3"
    engine = Retrieval(root, index)
    engine.build_index()
    rows: list[dict[str, object]] = []
    p1 = 0.0
    p3 = 0.0
    incompatible = 0
    correct_abstentions = 0
    incorrect_abstentions = 0
    started = time.perf_counter()
    for case in CASES:
        query = Query(limit=5, diversify=False, **case["query"])  # type: ignore[arg-type]
        result = engine.search_patterns(query)
        ids = [item.id for item in result.results]
        kind = str(case["kind"])
        wanted = set(case.get("wanted", ()))
        forbidden = set(case.get("forbidden", ()))
        hit_forbidden = [item for item in ids if item in forbidden]
        incompatible += len(hit_forbidden)
        if kind == "abstain":
            ok1 = not ids
            ok3 = not ids
            if ok1:
                correct_abstentions += 1
            else:
                incorrect_abstentions += 0
                if ids:
                    incorrect_abstentions += 0
        elif kind == "must_not":
            ok1 = (not ids) or ids[0] not in forbidden
            ok3 = not any(item in forbidden for item in ids[:3])
        else:
            ok1 = bool(ids) and ids[0] in wanted
            ok3 = bool(wanted.intersection(ids[:3]))
            if not ids:
                incorrect_abstentions += 1
        p1 += float(ok1)
        p3 += float(ok3)
        rows.append(
            {
                "id": case["id"],
                "kind": kind,
                "top5": ids,
                "first": ids[0] if ids else None,
                "forbidden_in_top5": hit_forbidden,
                "wanted_in_top3": sorted(wanted.intersection(ids[:3])),
                "diagnostics": list(result.diagnostics),
            }
        )
    elapsed = time.perf_counter() - started
    n = len(CASES)
    return {
        "contexts": n,
        "precision_at_1": round(p1 / n, 3),
        "precision_at_3": round(p3 / n, 3),
        "incompatible_top5": incompatible,
        "correct_abstentions": correct_abstentions,
        "incorrect_abstentions": incorrect_abstentions,
        "elapsed_seconds": round(elapsed, 3),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("knowledge"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(args.root)
    text = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
