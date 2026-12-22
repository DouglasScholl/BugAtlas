"""Stage-by-stage diagnosis of validation misses (TASK-082).

For every catalog-expected context whose expected patterns are not in the
first three offers, and every abstention context that still receives an offer,
this records where each relevant pattern stopped in the planner funnel:

    not_retrieved -> retrieved (score, shared stems) -> strong (>= 2 shared
    stems) -> anchored -> dropped(reason) | candidate -> ranked -> cut -> shown

It uses the off-by-default retrieval trace only; the product is not changed.
Expected answers come from ``contexts_validation.json`` (written before the
runs), never from the engine's own output.

    python -m evaluation.task082.diagnose --root . \
        --contexts evaluation/task082/contexts_validation.json \
        --output evaluation/task082/results/diagnosis-branch-l3.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from bugatlas import reading_terms, retrieval_trace
from bugatlas.applicability import entry_text
from bugatlas.hypothesis_planner import RETRIEVAL_ANCHOR_MIN_SHARED
from bugatlas.knowledge.catalog import load_catalog

from . import evaluate


def overlap(pattern: Any, facts: list[dict[str, Any]]) -> list[str]:
    """Stems the facts' affirmative clauses share with the pattern's text."""
    said = reading_terms.affirmed_stems("\n".join(f["text"] for f in facts))
    return sorted(said & reading_terms.stems(entry_text(pattern), bilingual=False))


def stage(
    pattern: str,
    events: list[dict[str, Any]],
    shown: set[str],
    facts: list[dict[str, Any]] | None = None,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    retrieved = next(
        (e for e in events if e["event"] == "retrieved" and e["pattern"] == pattern),
        None,
    )
    if retrieved is None:
        row: dict[str, Any] = {"pattern": pattern, "stage": "not_retrieved"}
        if catalog is not None and pattern in catalog and facts is not None:
            row["lexical_overlap"] = overlap(catalog[pattern], facts)
        return row
    out: dict[str, Any] = {
        "pattern": pattern,
        "score": retrieved["score"],
        "shared": retrieved["shared"],
    }
    strong = next((e["patterns"] for e in events if e["event"] == "strong"), [])
    if pattern not in strong:
        out["stage"] = (
            "below_anchor_gate"
            if len(retrieved["shared"]) < RETRIEVAL_ANCHOR_MIN_SHARED
            else "outranked_in_strong_set"
        )
        return out
    dropped = next(
        (e for e in events if e["event"] == "dropped" and e["pattern"] == pattern), None
    )
    if dropped is not None:
        out["stage"] = f"dropped:{dropped['reason']}"
        return out
    anchor = next(
        (e for e in events if e["event"] == "anchor" and e["pattern"] == pattern), None
    )
    if anchor is not None and not anchor.get("anchored"):
        out["stage"] = "not_anchored"
        return out
    if pattern in shown:
        out["stage"] = "shown"
        return out
    ranked = next((e for e in events if e["event"] == "ranked"), {"items": []})
    position = next(
        (i["position"] for i in ranked["items"] if pattern in i.get("knowledge", [])),
        None,
    )
    out["stage"] = "cut_after_ranking" if position is not None else "not_a_candidate"
    out["position"] = position
    return out


async def diagnose(
    c: dict[str, Any], root: Path, names: dict[str, str], catalog: dict[str, Any]
) -> dict[str, Any]:
    retrieval_trace.SINK = []
    try:
        with tempfile.TemporaryDirectory(prefix="bugatlas-082-diag-") as data:
            result = await evaluate.run(c, root, Path(data), 3, names)
        events = retrieval_trace.SINK[0]["events"] if retrieval_trace.SINK else []
    finally:
        retrieval_trace.SINK = None
    judged = evaluate.judge(c, result)
    offers = result.get("offers", [])
    shown = {o["pattern"] for o in offers if o["pattern"]}
    row: dict[str, Any] = {
        "id": c["id"],
        "expectation": c["expectation"],
        "offers": [o["pattern"] or f"dynamic:{o.get('oracle')}" for o in offers],
        "strong": next((e["patterns"] for e in events if e["event"] == "strong"), []),
    }
    if c["expectation"] in ("CATALOG_EXPECTED", "CONDITIONAL_EXPECTED"):
        if judged["hit3"]:
            return {}
        row["expected"] = [
            stage(p, events, shown, c["facts"], catalog)
            for p in c.get("expected_patterns", [])
        ]
        row["acceptable_shown"] = judged["relevant"]
    elif c["expectation"] == "ABSTAIN_EXPECTED":
        if not judged["catalog"]:
            return {}
        row["unwanted"] = [stage(p, events, shown) for p in judged["catalog"]]
    else:
        return {}
    return row


async def main_async(a: argparse.Namespace) -> dict[str, Any]:
    root = Path(a.root).resolve()
    names = evaluate.titles(root)
    contexts = json.loads(Path(a.contexts).read_text(encoding="utf-8"))["contexts"]
    catalog = {p.id: p for p in load_catalog(root / "knowledge").patterns}
    rows = [r for c in contexts if (r := await diagnose(c, root, names, catalog))]
    stages = Counter(
        s["stage"] for r in rows for s in r.get("expected", []) + r.get("unwanted", [])
    )
    return {
        "anchor_min_shared": RETRIEVAL_ANCHOR_MIN_SHARED,
        "stages": stages,
        "rows": rows,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--contexts", required=True)
    p.add_argument("--output")
    a = p.parse_args()
    report = asyncio.run(main_async(a))
    text = json.dumps(report, indent=1, ensure_ascii=False) + "\n"
    if a.output:
        Path(a.output).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
