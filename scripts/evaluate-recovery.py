"""Audit catalog reach and compare private, matched exploratory pilot logs."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from bugatlas.knowledge import load_catalog
from bugatlas.knowledge.rules import validate_combination_rules
from bugatlas.retrieval_index import fingerprint

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("browser", "vault", "atlas", "vault_atlas")
STAGES = (
    "retrieved",
    "generated",
    "authorized",
    "top3",
    "selected",
    "executed",
    "registered",
)


def inventory(root: Path) -> dict[str, Any]:
    catalog = load_catalog(root)
    combinations = validate_combination_rules(root, catalog)
    rules = [
        rule
        for domain in catalog.domains
        for capability in domain.capabilities
        for rule in capability.rules
    ]
    rows = {}
    for pattern in catalog.patterns:
        app = pattern.applicability
        rows[pattern.id] = {
            "mechanism": pattern.failure_mechanism,
            "version": pattern.knowledge_version,
            "review": pattern.review_status,
            "direct": bool(app.direct),
            "discovery_only_fallback": app.direct is None,
            "combinations": [
                rule.id for rule in combinations if pattern.id in rule.patterns
            ],
            "references": [rule.id for rule in rules if pattern.id in rule.refs],
            "prerequisites": app.applies_when,
            "exceptions": app.does_not_apply_when,
            "scope": [app.components, app.operations],
            "capabilities": app.required_capabilities,
            "expected": pattern.oracles[0].check,
            "evidence": pattern.evidence,
        }
    version = hashlib.sha256()
    for file in sorted(root.rglob("*.yaml")):
        version.update(file.relative_to(root).as_posix().encode())
        version.update(hashlib.sha256(file.read_bytes()).digest())
    return {
        "catalog": fingerprint(catalog),
        "knowledge_tree": version.hexdigest(),
        "patterns": len(rows),
        "direct": sum(r["direct"] for r in rows.values()),
        "direct_or_combination": sum(
            bool(r["direct"] or r["combinations"]) for r in rows.values()
        ),
        "discovery_fallback": sum(r["discovery_only_fallback"] for r in rows.values()),
        "by_pattern": rows,
    }


def compare(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """One record per independent mechanism and arm, including misses."""
    groups: dict[tuple[str, ...], set[str]] = defaultdict(set)
    totals: dict[str, Counter[str]] = defaultdict(Counter)
    splits: dict[str, str] = {}
    for line, item in enumerate(rows, 1):
        key = tuple(
            item[k]
            for k in ("case", "agent", "replicate", "version", "budget", "split")
        )
        if splits.setdefault(item["case"], item["split"]) != item["split"]:
            raise ValueError(f"Case reused across splits at row {line}")
        arm = item["arm"]
        if (
            arm not in ARMS
            or arm in groups[key]
            or item["split"] not in {"development", "reserved"}
        ):
            raise ValueError(f"Invalid or duplicate pilot arm at row {line}")
        groups[key].add(arm)
        metrics = totals[f"{item['split']}/{arm}"]
        metrics["cases"] += 1
        atlas = arm in ("atlas", "vault_atlas")
        if any(
            type(item[name]) is not bool
            for name in (
                *STAGES,
                "changed_choice",
                "confirmed",
                "oracle_valid",
                "prior_choice",
            )
        ):
            raise ValueError(f"Expected boolean observations at row {line}")
        for field in ("calls", "rejections", "seconds"):
            if (
                type(item[field]) is not int
                or item[field] < 0
                or item["rejections"] > item["calls"]
            ):
                raise ValueError(f"Invalid costs at row {line}")
            metrics[field] += item[field]
        if (
            item["origin"]
            not in {
                "browser": ("A",),
                "vault": ("A", "B"),
                "atlas": ("A", "C"),
                "vault_atlas": ("A", "B", "C", "D"),
            }[arm]
        ):
            raise ValueError(f"Invalid origin at row {line}")
        if (
            (item["top3"] and not (atlas and item["authorized"] and item["generated"]))
            or (item["registered"] and not (atlas and item["executed"]))
            or (item["executed"] and not (item["selected"] and item["authorized"]))
            or (item["confirmed"] and not (item["executed"] and item["oracle_valid"]))
        ):
            raise ValueError(f"Inconsistent pilot observations at row {line}")
        if item["eligibility"] == "negative_control":
            if item["confirmed"] or item["changed_choice"]:
                raise ValueError(f"Review negative control at row {line}")
            metrics["negative_controls"] += 1
            metrics[
                "false_selections" if item["selected"] else "correct_abstentions"
            ] += 1
            metrics["false_top3"] += int(item["top3"])
            continue
        if item["eligibility"] != "eligible":
            if item["eligibility"] not in {
                "vetoed",
                "missing_precondition",
                "unavailable",
            } or any(
                item[k]
                for k in (
                    "executed",
                    "registered",
                    "changed_choice",
                    "confirmed",
                    "top3",
                )
            ):
                raise ValueError(f"Invalid eligibility at row {line}")
            metrics[item["eligibility"]] += 1
            continue
        metrics["eligible"] += 1
        for name in (*STAGES, "oracle_valid", "confirmed"):
            metrics[name] += int(item[name])
        if item["changed_choice"]:
            if (
                not atlas
                or item["prior_choice"]
                or not item["selected"]
                or not item["generated"]
                or item["origin"] not in ("C", "D")
                or (item["origin"] == "D" and arm != "vault_atlas")
            ):
                raise ValueError(f"Invalid attribution at row {line}")
            metrics["new_choices"] += 1
            metrics["new_confirmations"] += int(item["confirmed"])
    if not groups or any(arms != set(ARMS) for arms in groups.values()):
        raise ValueError("Comparison requires four matched arms for every case")
    result = {}
    for name, counts in sorted(totals.items()):
        for counter in (
            *STAGES,
            "eligible",
            "confirmed",
            "new_choices",
            "new_confirmations",
        ):
            counts.setdefault(counter, 0)
        result[name] = {
            **counts,
            "confirmed_per_eligible": counts["confirmed"] / counts["eligible"]
            if counts["eligible"]
            else None,
            "top3_per_eligible": counts["top3"] / counts["eligible"]
            if counts["eligible"] and "atlas" in name
            else None,
            "rejection_rate": counts["rejections"] / counts["calls"]
            if counts["calls"]
            else None,
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pilot", type=Path, help="Local matched pilot JSON, outside the distribution"
    )
    args = parser.parse_args()
    report = (
        compare(json.loads(args.pilot.read_text(encoding="utf-8")))
        if args.pilot
        else inventory(ROOT / "knowledge")
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
