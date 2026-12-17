"""Evidence-based, multilabel classification of an unfamiliar application.

``domain_intelligence.classify`` reads signal words. This module classifies by
what the session has *recorded*: the entities the observations name, the
capabilities they show and the relations between entities, per domain of the
catalog. Each label carries the evidence that supports it, so a reader can check
why it exists.

Rules the classifier keeps:

* **Declared and inferred are different.** A declared domain is always kept, with
  the evidence that confirms it or ``unconfirmed`` when there is none. An inferred
  domain exists only when the evidence reaches the threshold.
* **No label from one word.** An inference needs at least two distinct concepts
  and a weighted score of 2.0. A word that many domains list counts for a third
  of a concept, so ``user`` or ``rule`` alone never classifies.
* **Observed beats framing.** Charter, context and target labels can only give a
  ``tentative`` label; ``moderate`` and ``strong`` need saved observations. A relation
  between two entities seen together is the strongest evidence.
* **Several labels at once.** Hybrid systems keep every label that clears the
  threshold. Two labels with no evidence of their own are marked ``ambiguous``.
* **Insufficient or unknown is a result.** No label clears the threshold: the
  result says so instead of guessing; unknown declared names are kept.
* **Re-evaluated on every call** from the whole record set: a new observation can
  add, strengthen, weaken or remove a label (``changes`` reports the difference).
* **Never an authorization.** The result only selects catalog knowledge. Scope and
  vetoes are decided elsewhere and are not read here.

Deterministic: no model call, no network, no randomness.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

from .domain_intelligence import (
    MAX_ACTIVE,
    MIN_SIGNALS,
    DomainMatch,
    Evidence,
    fold,
    hits,
    observation_text,
    resolve_domain,
)
from .knowledge.models import Domain

THRESHOLD = 2.0
GENERIC_DOMAINS = 3  # a phrase listed by this many domains is generic
GENERIC_WEIGHT = 1 / 3
RELATION_WEIGHT = 2.0
MAX_INFERRED = 4
_USABLE = frozenset({"observed", "stated_requirement", "inferred"})
Confidence = Literal["strong", "moderate", "tentative", "unconfirmed"]


@dataclass(frozen=True)
class Classification:
    matches: tuple[DomainMatch, ...]
    unknown: tuple[str, ...] = ()
    insufficient: bool = False
    reason: str = ""

    def ids(self) -> dict[str, str]:
        return {m.domain.id: m.confidence for m in self.matches if m.active}


def usable_record(record: Any) -> bool:
    """An observation that can be evidence: observed or stated, not absent or out of scope."""
    return _usable(record)


def _usable(record: Any) -> bool:
    item = record.observation
    return item.provenance in _USABLE and item.capability_status not in {
        "absent",
        "out_of_scope",
    }


def _stem(phrase: str) -> str:
    """One key for a phrase and its simple plural: ``user`` and ``users`` match."""
    words = fold(phrase).split()
    return " ".join(
        w[:-2]
        if w.endswith("es") and len(w) > 4
        else w[:-1]
        if w.endswith("s") and len(w) > 3
        else w
        for w in words
    )


def _phrases(domain: Domain) -> set[str]:
    found = {_stem(signal) for signal in domain.signals}
    for entity in domain.entities:
        found |= {_stem(word) for word in (entity.label, *entity.aliases)}
    for capability in domain.capabilities:
        found |= {_stem(signal) for signal in capability.signals}
    return {phrase for phrase in found if phrase}


def _document_frequency(domains: Sequence[Domain]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for domain in domains:
        for phrase in _phrases(domain):
            counts[phrase] = counts.get(phrase, 0) + 1
    return counts


def _weight(phrase: str, frequency: dict[str, int]) -> float:
    return GENERIC_WEIGHT if frequency.get(phrase, 0) >= GENERIC_DOMAINS else 1.0


def _linked(relationships: Iterable[Any]) -> list[frozenset[str]]:
    return [frozenset(item.observation_ids) for item in relationships]


def _score(
    domain: Domain,
    frame: str,
    records: Sequence[Any],
    texts: dict[str, str],
    linked: list[frozenset[str]],
    frequency: dict[str, int],
) -> tuple[float, float, tuple[Evidence, ...]]:
    """Weighted evidence from observations, from framing text, and the evidence list."""
    seen: set[str] = set()
    found: list[Evidence] = []
    observed = 0.0
    framed = 0.0
    by_entity: dict[str, set[str]] = {}

    def add(
        kind: str, label: str, phrases: Iterable[str], ids: tuple[str, ...]
    ) -> None:
        nonlocal observed, framed
        fresh = [p for p in phrases if p not in seen]
        if not fresh:
            return
        seen.update(fresh)
        weight = max(_weight(p, frequency) for p in fresh)
        if ids:
            observed += weight
        else:
            framed += weight
        found.append(Evidence(kind, label, ids, tuple(sorted(fresh))[:3]))

    for entity in domain.entities:
        words = (entity.label, *entity.aliases)
        ids = tuple(
            sorted(r.id for r in records if hits(texts[r.id], words) and _usable(r))
        )
        if ids:
            by_entity[entity.id] = set(ids)
    # Relations first: the strongest evidence, they name two observed entities.
    for relation in domain.relations:
        if relation.a == relation.b:
            continue
        a, b = by_entity.get(relation.a), by_entity.get(relation.b)
        if not a or not b:
            continue
        # Two entities named in one sentence are co-occurrence, not a relation:
        # ambiguous words ("page", "space") would otherwise prove one. A relation
        # needs the pair in two records or an observed link between records.
        proof = set(a & b) if len(a & b) >= 2 else set()
        for pair in linked:
            if pair & a and pair & b:
                proof |= pair & (a | b)
        if not proof:
            continue
        label = f"{relation.a}\u2192{relation.b}"
        if any(e.label == label for e in found):
            continue
        observed += RELATION_WEIGHT
        found.append(Evidence("relation", label, tuple(sorted(proof)), ()))
        for entity in domain.entities:
            if entity.id in {relation.a, relation.b}:
                seen.update(_stem(w) for w in (entity.label, *entity.aliases))
    for entity in domain.entities:
        words = (entity.label, *entity.aliases)
        ids = tuple(sorted(by_entity.get(entity.id, ())))
        if ids:
            joined = " ".join(texts[i] for i in ids)
            matched = [_stem(w) for w in hits(joined, words)]
            add("entity", entity.id, matched[:1], ids)
        elif hits(frame, words):
            add("entity", entity.id, [_stem(words[0])], ())
    for capability in domain.capabilities:
        distinct = []
        holders_all: tuple[str, ...] = ()
        for signal in capability.signals:
            holders = tuple(
                sorted(
                    r.id for r in records if hits(texts[r.id], [signal]) and _usable(r)
                )
            )
            if holders:
                distinct.append(_stem(signal))
                holders_all = tuple(sorted(set(holders_all) | set(holders)))
        fresh = [p for p in distinct if p not in seen]
        if len(set(distinct)) >= MIN_SIGNALS and fresh:
            add("capability", capability.id, fresh[:1], holders_all)
    for signal in domain.signals:
        phrase = _stem(signal)
        ids = tuple(
            sorted(r.id for r in records if hits(texts[r.id], [signal]) and _usable(r))
        )
        if ids:
            add("term", signal, [phrase], ids)
        elif hits(frame, [signal]):
            add("term", signal, [phrase], ())
    return observed, framed, tuple(found)


def _confidence(
    observed: float, framed: float, evidence: tuple[Evidence, ...]
) -> Confidence:
    relation = any(e.kind == "relation" for e in evidence)
    if relation or observed >= 4.0:
        return "strong"
    if observed >= THRESHOLD:
        return "moderate"
    if observed + framed >= THRESHOLD:
        return "tentative"
    return "unconfirmed"


def classify_evidence(
    framing: Iterable[str],
    declared: tuple[str, ...],
    domains: tuple[Domain, ...],
    records: Sequence[Any] = (),
    relationships: Iterable[Any] = (),
) -> Classification:
    """Labels for the domains the evidence supports, each with its evidence."""
    frame = fold(" ".join(framing))
    records = tuple(records)
    texts = {r.id: fold(observation_text(r)) for r in records}
    linked = _linked(relationships)
    frequency = _document_frequency(domains)
    scored: dict[str, tuple[float, float, tuple[Evidence, ...]]] = {
        domain.id: _score(domain, frame, records, texts, linked, frequency)
        for domain in domains
        if domain.id != "universal" and domain.status == "active"
    }

    def concepts(entry: tuple[float, float, tuple[Evidence, ...]]) -> int:
        return len(entry[2])

    def independent(evidence: tuple[Evidence, ...]) -> bool:
        """An inference that changes offers needs independent support: two
        records (the framing text counts as one), or three distinct concepts."""
        sources = {r for e in evidence for r in e.records} | (
            {"<frame>"} if any(not e.records for e in evidence) else set()
        )
        phrases = {p for e in evidence for p in e.phrases} | {
            e.label for e in evidence if e.kind == "relation"
        }
        return len(sources) >= 2 or len(phrases) >= 3

    active: list[DomainMatch] = []
    unknown: list[str] = []
    for name in declared:
        found = resolve_domain(name, domains)
        if found is None:
            unknown.append(name)
            continue
        if found.id == "universal" or any(m.domain.id == found.id for m in active):
            continue
        observed, framed, evidence = scored[found.id]
        confidence = _confidence(observed, framed, evidence)
        if concepts(scored[found.id]) < MIN_SIGNALS:
            confidence = "unconfirmed"
        active.append(
            DomainMatch(
                found,
                "declared",
                tuple(e.label for e in evidence[:3]),
                confidence,
                evidence,
            )
        )
    declared_ids = {m.domain.id for m in active}
    inferred = sorted(
        (-(entry[0] + entry[1]), domain.id)
        for domain in domains
        if (entry := scored.get(domain.id)) is not None
        and all(m.domain.id != domain.id for m in active)
        and concepts(entry) >= MIN_SIGNALS
        and entry[0] + entry[1] >= THRESHOLD
        and (independent(entry[2]) or not declared_ids)
    )
    by_id = {domain.id: domain for domain in domains}
    for _, domain_id in inferred[:MAX_INFERRED]:
        observed, framed, evidence = scored[domain_id]
        active.append(
            DomainMatch(
                by_id[domain_id],
                "inferred",
                tuple(e.label for e in evidence[:3]),
                _confidence(observed, framed, evidence)
                if independent(evidence)
                else "unconfirmed",
                evidence,
            )
        )
    # Labels with no evidence of their own are ambiguous, not stronger together.
    own = {m.domain.id: {p for e in m.evidence for p in e.phrases} for m in active}
    for index, match in enumerate(tuple(active)):
        rivals = tuple(
            other.domain.id
            for other in active
            if other.domain.id != match.domain.id
            and own[match.domain.id]
            and own[match.domain.id] <= own[other.domain.id]
        )
        if rivals:
            active[index] = replace(match, ambiguous_with=rivals)
    for match in tuple(active):
        for name in match.domain.includes:
            shared = resolve_domain(name, domains)
            if (
                shared is not None
                and shared.status == "active"
                and shared.id != "universal"
                and len(active) < MAX_ACTIVE
                and all(item.domain.id != shared.id for item in active)
            ):
                active.append(DomainMatch(shared, "composed", (match.domain.id,)))
    universal = next((d for d in domains if d.id == "universal"), None)
    if universal is not None:
        active.append(DomainMatch(universal, "universal", ()))
    specific = [m for m in active if m.active and m.origin != "composed"]
    insufficient = not specific
    reason = ""
    if insufficient:
        reason = (
            "no domain reached two distinct concepts of evidence"
            if records or frame.strip()
            else "nothing recorded yet"
        )
    return Classification(
        tuple(active), tuple(dict.fromkeys(unknown)), insufficient, reason
    )


def changes(
    before: Classification, after: Classification
) -> dict[str, tuple[str, str]]:
    """Labels that appeared, disappeared or changed confidence between two readings."""
    old, new = before.ids(), after.ids()
    return {
        key: (old.get(key, "none"), new.get(key, "none"))
        for key in sorted(old.keys() | new.keys())
        if old.get(key) != new.get(key)
    }


def opening_note(result: Classification, limit: int = 230) -> str | None:
    """One line for the start of a session: what the description already tells.

    Nothing is observed yet, so every label is declared or tentative; the line says
    which capabilities to observe first and claims nothing about the product.
    """
    specific = [m for m in result.matches if m.origin in {"declared", "inferred"}]
    if not specific:
        return None
    labels = ", ".join(
        f"{m.domain.id} ({m.origin if m.origin == 'declared' else m.confidence})"
        for m in specific[:3]
    )
    first = [c.label.lower() for c in specific[0].domain.capabilities[:2]]
    text = f"Understood from your description: {labels}."
    if first:
        text += f" Observe first: {'; '.join(first)}."
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "\u2026"
