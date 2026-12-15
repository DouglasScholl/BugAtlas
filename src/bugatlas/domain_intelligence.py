"""Deterministic domain understanding from session records.

The catalog's ``knowledge/domains`` files describe reusable functional
knowledge: what a kind of application is for, which capabilities deliver its
value, and which rules, dependencies, invariants and states commonly fail.
This module only *reads* that knowledge against the session's own words:

* ``classify`` lists domains the agent declared or that the session text
  signals (two or more distinct signals). Unknown declared domains are kept
  and reported; they never cause a rejection. ``universal`` always applies.
* ``groundings`` pairs a domain rule with saved observations that mention the
  capability (and the rule's own signals when it has them). A rule with no
  such observation produces no hypothesis: nothing is invented.
* ``brief`` summarizes purpose, capabilities seen, open questions and
  capabilities still to discover, separating observed facts from unknowns.

No model calls, no network, no randomness.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal

from .knowledge.models import Domain, DomainCapability, DomainRule

DECLARED_PREFIX = "Declared domains:"
MIN_SIGNALS = 2
CHANGE_OPERATIONS = frozenset(
    {
        "create",
        "update",
        "delete",
        "submit",
        "cancel",
        "approve",
        "reject",
        "import",
        "restore",
        "retry",
        "synchronize",
        "apply",
        "assign",
        "configure",
        "edit_draft",
    }
)
_USABLE = frozenset({"observed", "stated_requirement", "inferred"})


def fold(text: object) -> str:
    """Lowercase, accent-free, punctuation-free text padded with spaces."""
    value = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore")
    words = re.sub(r"[^a-z0-9]+", " ", value.decode().casefold()).split()
    return " " + " ".join(words) + " "


def hits(folded: str, signals: Iterable[str]) -> tuple[str, ...]:
    """Signals present in folded text as whole words (simple plurals included)."""
    found: list[str] = []
    for signal in signals:
        phrase = fold(signal).strip()
        if phrase and any(
            f" {form} " in folded for form in (phrase, phrase + "s", phrase + "es")
        ):
            found.append(signal)
    return tuple(dict.fromkeys(found))


@dataclass(frozen=True)
class DomainMatch:
    domain: Domain
    origin: Literal["declared", "inferred", "universal"]
    signals: tuple[str, ...]

    def label(self) -> str:
        if self.origin == "universal":
            return self.domain.id
        shown = ", ".join(self.signals[:3])
        return f"{self.domain.id} ({self.origin}{': ' + shown if shown else ''})"


def declared_in(texts: Iterable[str]) -> tuple[str, ...]:
    """Domains declared by the agent ("Declared domains: a, b."); the latest wins."""
    latest: tuple[str, ...] = ()
    for text in texts:
        text = str(text)
        at = text.rfind(DECLARED_PREFIX)
        if at < 0:
            continue
        names = text[at + len(DECLARED_PREFIX) :].split(".")[0]
        latest = tuple(item.strip() for item in names.split(",") if item.strip())
    return latest


def concepts(signals: Iterable[str]) -> tuple[str, ...]:
    """Distinct concepts among matched signals: 'order' and 'orders' count once."""
    kept: list[str] = []
    for signal in signals:
        word = fold(signal).strip()
        if not any(
            word in {other, other + "s", other + "es"}
            or other in {word, word + "s", word + "es"}
            for other in (fold(item).strip() for item in kept)
        ):
            kept.append(signal)
    return tuple(kept)


def _key(value: str) -> str:
    return fold(value).strip().replace(" ", "_")


def resolve_domain(name: str, domains: tuple[Domain, ...]) -> Domain | None:
    key = _key(name)
    for domain in domains:
        if key in {domain.id, _key(domain.label), *domain.aliases}:
            return domain
    return None


def classify(
    texts: Iterable[str],
    declared: tuple[str, ...],
    domains: tuple[Domain, ...],
) -> tuple[tuple[DomainMatch, ...], tuple[str, ...]]:
    """Active domains (declared first, then inferred) and unknown declared names."""
    folded = fold(" ".join(texts))
    active: list[DomainMatch] = []
    unknown: list[str] = []
    for name in declared:
        found = resolve_domain(name, domains)
        if found is None:
            unknown.append(name)
        elif found.id != "universal" and all(
            item.domain.id != found.id for item in active
        ):
            active.append(
                DomainMatch(found, "declared", concepts(hits(folded, found.signals)))
            )
    inferred = sorted(
        (
            (len(signals), domain.id, DomainMatch(domain, "inferred", signals))
            for domain in domains
            if domain.id != "universal"
            and domain.status == "active"
            and all(item.domain.id != domain.id for item in active)
            and len(signals := concepts(hits(folded, domain.signals))) >= MIN_SIGNALS
        ),
        key=lambda row: (-row[0], row[1]),
    )
    active.extend(row[2] for row in inferred[:3])
    universal = next((d for d in domains if d.id == "universal"), None)
    if universal is not None:
        active.append(DomainMatch(universal, "universal", ()))
    return tuple(active), tuple(dict.fromkeys(unknown))


def observation_text(record: Any) -> str:
    item = record.observation
    parts = (
        item.subject,
        item.detail,
        item.value if isinstance(item.value, str) else None,
        item.state,
        item.entity_id,
        item.attribute,
        item.component,
        item.operation,
        item.condition,
    )
    return " ".join(str(part) for part in parts if part)


def _anchored(record: Any) -> bool:
    item = record.observation
    return bool(
        item.target
        and item.component
        and item.operation
        and item.provenance in _USABLE
        and item.capability_status not in {"absent", "out_of_scope"}
    )


def _triple(record: Any) -> tuple[str, str, str, str]:
    item = record.observation
    return (
        item.target or "",
        _key(item.component or ""),
        _key(item.operation or ""),
        _key(item.condition or ""),
    )


_MUTATING = re.compile(
    r"\b(change|changes|changing|remove|removing|delete|add|adding|create|creating|"
    r"edit|editing|update|updating|apply|applying|assign|reassign|cancel|refund|"
    r"submit|save|configure|set|enable|disable|import|rename|move|book|reply|reopen|"
    r"close|merge|escalate|revoke|grant|lock|unlock|reset|pay|charge|retry|restore|"
    r"reboot|restart|toggle|send|approve|reject|post|void|transfer)\b",
    re.IGNORECASE,
)


def mutates(step: str) -> bool:
    """Whether a procedure step or variation asks for a change to data or state."""
    return bool(_MUTATING.search(step))


def read_only_surface(records: tuple[Any, ...]) -> bool:
    """The cited surface performs no change operation."""
    return all(_triple(record)[2] not in CHANGE_OPERATIONS for record in records)


@dataclass(frozen=True)
class Grounding:
    """A domain rule tied to saved observations on one authorized surface."""

    domain: Domain
    capability: DomainCapability
    rule: DomainRule
    records: tuple[Any, ...]
    signals: tuple[str, ...]
    elsewhere: int  # matching observations on other surfaces (not cited)

    @property
    def observed(self) -> bool:
        return any(r.observation.provenance == "observed" for r in self.records)


def groundings(
    matches: tuple[DomainMatch, ...], records: tuple[Any, ...]
) -> tuple[Grounding, ...]:
    """Every rule of an active domain whose capability appears in saved records."""
    texts = {record.id: fold(observation_text(record)) for record in records}
    found: list[Grounding] = []
    for match in matches:
        for capability in match.domain.capabilities:
            relevant = [
                record
                for record in records
                if _anchored(record) and hits(texts[record.id], capability.signals)
            ]
            if not relevant:
                continue
            for rule in capability.rules:
                pool = [
                    record
                    for record in relevant
                    if not rule.signals or hits(texts[record.id], rule.signals)
                ]
                if not pool:
                    continue
                by_surface: dict[tuple[str, str, str, str], list[Any]] = {}
                for record in pool:
                    by_surface.setdefault(_triple(record), []).append(record)
                if rule.affinity == "change" and not any(
                    surface[2] in CHANGE_OPERATIONS for surface in by_surface
                ):
                    # Testing it needs a change no observed surface performs.
                    continue

                def rank(
                    entry: tuple[tuple[str, str, str, str], list[Any]],
                    affinity: str = rule.affinity,
                ) -> tuple[int, int, int, str]:
                    surface, items = entry
                    change = surface[2] in CHANGE_OPERATIONS
                    fits = affinity == "any" or (affinity == "change") == change
                    latest = max(
                        max(r.created_revision, r.updated_revision) for r in items
                    )
                    return (-int(fits), -len(items), -latest, "|".join(surface))

                surface, cited = min(by_surface.items(), key=rank)
                cited = sorted(
                    cited,
                    key=lambda r: (-max(r.created_revision, r.updated_revision), r.id),
                )[:3]
                words = tuple(
                    dict.fromkeys(
                        signal
                        for record in cited
                        for signal in hits(
                            texts[record.id], (*rule.signals, *capability.signals)
                        )
                    )
                )
                found.append(
                    Grounding(
                        match.domain,
                        capability,
                        rule,
                        tuple(cited),
                        words,
                        len(pool) - len(by_surface[surface]),
                    )
                )
    return tuple(found)


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def brief(
    matches: tuple[DomainMatch, ...],
    unknown: tuple[str, ...],
    records: tuple[Any, ...],
    asked: Iterable[str] = (),
) -> dict[str, Any]:
    """What the session knows about the application and what to find out next.

    ``seen``: capabilities with saved observations (facts). ``unknown``: open
    questions about requirements for those capabilities (not facts).
    ``discover``: capabilities of an active domain with no observation yet,
    phrased conditionally, so nothing is asserted about the product.
    """
    texts = [fold(observation_text(record)) for record in records]
    done = set(asked)
    seen: list[str] = []
    questions: list[str] = []
    missing: list[str] = []
    for match in matches:
        for capability in match.domain.capabilities:
            observed = any(hits(text, capability.signals) for text in texts)
            if observed:
                seen.append(capability.label)
                questions.extend(q for q in capability.discover if q not in done)
            elif match.origin != "universal":
                missing.append(
                    f"If it offers {capability.label.lower()}, observe it: {capability.value}"
                )
    result: dict[str, Any] = {
        "domains": [match.label() for match in matches],
    }
    specific = [match for match in matches if match.origin != "universal"]
    if specific:
        result["purpose"] = _clip(specific[0].domain.purpose, 140)
    if unknown:
        result["unrecognized"] = [_clip(name, 30) for name in unknown[:3]]
    if seen:
        result["seen"] = list(dict.fromkeys(seen))[:5]
    if questions:
        result["unknown"] = [_clip(q, 130) for q in dict.fromkeys(questions)][:3]
    if missing:
        result["discover"] = [_clip(item, 150) for item in missing[:2]]
    return result
