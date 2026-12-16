"""Offline evaluation of domain classification and relation planning (fictional data).

Compares the lexical baseline (``classify``) with the evidence classifier
(``classify_evidence``) over the same catalog, and measures the relation
candidates the planner would add. Fixtures are synthetic: the result measures
this implementation on these scenarios, not its practical effectiveness.

    uv run --locked python evaluation/domain-classification/run.py [dev|reserved]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bugatlas.domain_classification import classify_evidence
from bugatlas.domain_intelligence import brief, classify, observation_text
from bugatlas.hypothesis_planner import _relation_candidates
from bugatlas.knowledge.catalog import load_catalog

DOMAINS = load_catalog(ROOT / "knowledge").domains
MUTATING = ("cancel the", "delete the", "remove the", "update the", "change the status")


def records(scenario: dict) -> list[SimpleNamespace]:
    out = []
    for index, note in enumerate(scenario["notes"]):
        fields = {
            "subject": note["text"],
            "detail": "",
            "value": note.get("value"),
            "state": note.get("state"),
            "basis": None,
            "entity_id": None,
            "attribute": None,
            "target": "App",
            "component": "list",
            "operation": note.get("operation", "read"),
            "condition": None,
            "dimensions": (),
            "capability_status": note.get("status"),
            "provenance": note.get("provenance", "observed"),
        }
        out.append(
            SimpleNamespace(
                id=f"O{index + 1}",
                observation=SimpleNamespace(**fields),
                created_revision=1,
                updated_revision=1,
            )
        )
    return out


def specific(matches) -> set[str]:
    """Labels the classifier derived itself (a declared name is the agent's, not evidence)."""
    return {m.domain.id for m in matches if m.origin == "inferred"}


def baseline(scenario: dict, rows: list) -> tuple[set[str], int]:
    texts = [observation_text(r) for r in rows]
    matches, unknown = classify(texts, tuple(scenario.get("declared", ())), DOMAINS)
    return specific(matches), len(json.dumps(brief(matches, unknown, tuple(rows))))


def evaluate(scenarios: list[dict]) -> dict:
    totals = {"tp": 0, "fp": 0, "fn": 0, "btp": 0, "bfp": 0, "bfn": 0}
    covered = bcovered = expected_total = 0
    rec_total = rec_relevant = rec_plausible = rec_inapplicable = rec_dup = (
        rec_scope
    ) = 0
    declared_total = declared_flagged = 0
    ctx_before = ctx_after = 0
    rows_out = []
    for scenario in scenarios:
        rows = records(scenario)
        result = classify_evidence(
            [], tuple(scenario.get("declared", ())), DOMAINS, rows
        )
        got = specific(result.matches)
        want = set(scenario["expect"])
        base, base_bytes = baseline(scenario, rows)
        okay = want | set(scenario.get("acceptable", ()))
        for key, found in (("", got), ("b", base)):
            totals[key + "tp"] += len(found & want)
            totals[key + "fp"] += len(found - okay)
            totals[key + "fn"] += len(want - found)
        expected_total += len(want)
        covered += len(got & want)
        bcovered += len(base & want)
        brief_after = brief(result.matches, result.unknown, tuple(rows))
        ctx_before += base_bytes
        ctx_after += len(json.dumps(brief_after))
        wrong_insufficient = bool(scenario.get("insufficient")) != result.insufficient
        candidates = _relation_candidates(
            result.matches, tuple(rows), None, (), frozenset(), None
        )
        veto = _relation_candidates(
            result.matches,
            tuple(rows),
            None,
            (),
            frozenset({"cancel", "delete", "remove", "update"}),
            frozenset({"read"}),
        )
        wanted = set(scenario.get("relations", ()))
        keys = []
        for c in candidates:
            _, pattern, a, b = c.deduplication_context.split(":")
            keys.append(f"{pattern}:{a}:{b}")
        relevant = sum(1 for k in keys if k in wanted)
        plausible = sum(
            1 for k in keys if k in wanted | set(scenario.get("also_ok", ()))
        )
        rec_plausible += plausible
        nope = set(scenario.get("not_applicable", ()))
        rec_inapplicable += sum(1 for k in keys if k in nope)
        declared_total += len(scenario.get("declared_unconfirmed", ()))
        declared_flagged += len(
            set(scenario.get("declared_unconfirmed", ()))
            & {m.domain.id for m in result.matches if m.confidence == "unconfirmed"}
        )
        # One shared domain may name the same relation twice under other entities; those
        # are duplicates when the same pattern cites overlapping observations.
        seen: set[tuple[str, tuple[str, ...]]] = set()
        dup = 0
        for c in candidates:
            mark = (c.deduplication_context.split(":")[1], c.observation_ids)
            dup += mark in seen
            seen.add(mark)
        rec_total += len(candidates)
        rec_relevant += relevant
        rec_dup += dup
        rec_scope += sum(
            1
            for c in veto
            if any(token in " ".join(c.procedure).casefold() for token in MUTATING)
        )
        rows_out.append(
            {
                "id": scenario["id"],
                "kind": scenario["kind"],
                "expected": sorted(want),
                "got": sorted(got),
                "baseline": sorted(base),
                "insufficient_ok": not wrong_insufficient,
                "unconfirmed": sorted(
                    m.domain.id for m in result.matches if m.confidence == "unconfirmed"
                ),
                "recommendations": keys,
                "wanted": sorted(wanted),
            }
        )

    def prf(tp: int, fp: int, fn: int) -> dict[str, float]:
        precision = tp / (tp + fp) if tp + fp else 1.0
        recall = tp / (tp + fn) if tp + fn else 1.0
        return {"precision": round(precision, 3), "recall": round(recall, 3)}

    return {
        "scenarios": len(scenarios),
        "evidence": prf(totals["tp"], totals["fp"], totals["fn"])
        | {"coverage": round(covered / expected_total, 3) if expected_total else 1.0},
        "baseline": prf(totals["btp"], totals["bfp"], totals["bfn"])
        | {"coverage": round(bcovered / expected_total, 3) if expected_total else 1.0},
        "insufficiency_correct": sum(r["insufficient_ok"] for r in rows_out),
        "declared_unsupported_flagged": f"{declared_flagged}/{declared_total}",
        "recommendations": {
            "total": rec_total,
            "expected_found": rec_relevant,
            "plausible": rec_plausible,
            "precision_plausible": round(rec_plausible / rec_total, 3)
            if rec_total
            else 1.0,
            "expected_total": sum(len(r["wanted"]) for r in rows_out),
            "inapplicable": rec_inapplicable,
            "duplicates": rec_dup,
            "mutating_steps_under_veto": rec_scope,
        },
        "brief_bytes": {"baseline": ctx_before, "evidence": ctx_after},
        "rows": rows_out,
    }


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "dev"
    data = json.loads((Path(__file__).parent / f"scenarios-{which}.json").read_text())
    print(json.dumps(evaluate(data["scenarios"]), indent=1, ensure_ascii=False))
