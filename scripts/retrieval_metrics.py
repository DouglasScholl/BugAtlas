"""Retrieval metrics with explicit denominators (TASK-080B).

Each case has a kind:

- ``must``: a positive query. ``relevant`` lists IDs judged relevant in advance.
- ``may``: relevant knowledge exists but an empty answer is acceptable.
- ``must_not``: ``forbidden`` lists IDs judged incompatible in advance.
- ``abstain``: the context is insufficient or incompatible; an empty answer is
  expected.

Every kind may also carry ``forbidden`` and ``irrelevant`` lists. ``ranked`` is
the list the engine offered (results not labeled ``incompatible``), in order.

HitRate@k is computed over ``must`` cases only. Precision@k is computed only
for cases whose top k positions are fully judged (each offered ID is in
``relevant``, ``irrelevant`` or ``forbidden``). Its denominator is k: a missing
position counts as not relevant. Cases without complete judgments are counted
and excluded, never assumed relevant or irrelevant.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

KINDS = ("must", "may", "must_not", "abstain")


@dataclass(frozen=True)
class Judged:
    """One evaluated case."""

    id: str
    kind: str
    ranked: tuple[str, ...]
    relevant: frozenset[str] = field(default_factory=frozenset)
    forbidden: frozenset[str] = field(default_factory=frozenset)
    irrelevant: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"{self.id}: unknown kind {self.kind!r}")
        if self.kind in {"must", "may"} and not self.relevant:
            raise ValueError(f"{self.id}: {self.kind} cases need relevant IDs")
        if self.kind == "must_not" and not self.forbidden:
            raise ValueError(f"{self.id}: must_not cases need forbidden IDs")
        overlap = self.relevant & (self.forbidden | self.irrelevant)
        if overlap:
            raise ValueError(f"{self.id}: IDs judged twice: {sorted(overlap)}")


def hit_at(case: Judged, k: int) -> bool:
    return bool(case.relevant.intersection(case.ranked[:k]))


def judged_at(case: Judged, k: int) -> bool:
    known = case.relevant | case.irrelevant | case.forbidden
    return all(item in known for item in case.ranked[:k])


def precision_at(case: Judged, k: int) -> float | None:
    """Relevant results in the first k positions divided by k, or None if unjudged."""
    if k < 1:
        raise ValueError("k must be positive")
    if not judged_at(case, k):
        return None
    return sum(item in case.relevant for item in case.ranked[:k]) / k


def forbidden_hits(case: Judged, k: int = 5) -> tuple[str, ...]:
    return tuple(item for item in case.ranked[:k] if item in case.forbidden)


def passes(case: Judged) -> bool:
    """Acceptance criterion per kind (the former aggregate, renamed)."""
    if forbidden_hits(case):
        return False
    if case.kind == "must":
        return hit_at(case, 3)
    if case.kind == "abstain":
        return not case.ranked
    return True


def _rate(numerator: int, denominator: int) -> dict[str, object]:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "rate": round(numerator / denominator, 3) if denominator else None,
    }


def _mean(values: Sequence[float], excluded: int) -> dict[str, object]:
    return {
        "value": round(sum(values) / len(values), 3) if values else None,
        "cases": len(values),
        "excluded_unjudged": excluded,
    }


def summarize(cases: Iterable[Judged], k_incompatible: int = 5) -> dict[str, object]:
    items = list(cases)
    by_kind = {kind: [case for case in items if case.kind == kind] for kind in KINDS}
    positive = by_kind["must"]
    optional = by_kind["may"]
    abstain = by_kind["abstain"]

    def precision(k: int) -> dict[str, object]:
        scored = [
            value for case in positive if (value := precision_at(case, k)) is not None
        ]
        return _mean(scored, len(positive) - len(scored))

    offered = sum(len(case.ranked[:k_incompatible]) for case in items)
    forbidden = sum(len(forbidden_hits(case, k_incompatible)) for case in items)
    return {
        "cases": {kind: len(values) for kind, values in by_kind.items()},
        "hit_rate_at_1": _rate(sum(hit_at(c, 1) for c in positive), len(positive)),
        "hit_rate_at_3": _rate(sum(hit_at(c, 3) for c in positive), len(positive)),
        "optional_hit_rate_at_3": _rate(
            sum(hit_at(c, 3) for c in optional), len(optional)
        ),
        "precision_at_1": precision(1),
        "precision_at_3": precision(3),
        "incompatible_results": {
            "k": k_incompatible,
            **_rate(forbidden, offered),
            "cases_with_incompatible": sum(
                bool(forbidden_hits(c, k_incompatible)) for c in items
            ),
        },
        "correct_abstention": _rate(sum(not c.ranked for c in abstain), len(abstain)),
        "improper_abstention": _rate(
            sum(not c.ranked for c in positive), len(positive)
        ),
        "optional_empty": _rate(sum(not c.ranked for c in optional), len(optional)),
        "scenario_pass": _rate(sum(passes(c) for c in items), len(items)),
    }


def legacy_rates(cases: Iterable[Judged]) -> dict[str, float]:
    """The TASK-080 aggregate formerly reported as precision@1/@3.

    Kept for historical comparison only. It averages per-case acceptance
    checks over all kinds; it is not precision.
    """
    items = list(cases)
    at1 = at3 = 0
    for case in items:
        ids = case.ranked
        if case.kind == "abstain":
            ok1 = ok3 = not ids
        elif case.kind == "must_not":
            ok1 = (not ids) or ids[0] not in case.forbidden
            ok3 = not any(item in case.forbidden for item in ids[:3])
        else:
            ok1 = bool(ids) and ids[0] in case.relevant
            ok3 = bool(case.relevant.intersection(ids[:3]))
        at1 += ok1
        at3 += ok3
    n = len(items)
    return {
        "legacy_pass_at_1": round(at1 / n, 3) if n else 0.0,
        "legacy_pass_at_3": round(at3 / n, 3) if n else 0.0,
    }
