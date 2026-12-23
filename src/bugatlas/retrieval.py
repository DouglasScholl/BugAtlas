"""Typed contextual search service for Python and CLI consumers."""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from .applicability import (
    domain_blocks,
    insufficient_query,
    locale_blocks,
    presumption_blocks,
    unresolved_domains,
)
from .context import (
    DIMENSIONS,
    CapabilityEvidence,
    CapabilityGateStatus,
    Facets,
    Kind,
    Query,
    SearchInputError,
    assess_capabilities,
    normalize,
    tokens,
    unrecognized_terms,
)
from .knowledge import load_catalog
from .knowledge.models import DefectPattern, Heuristic
from .paths import knowledge_dir, writable_dir
from .retrieval_index import (
    Entry,
    IndexError,
    IndexStatus,
    connect,
    facets,
    inspect_index,
    make_index,
)

Applicability = Literal[
    "applicable", "potentially_applicable", "insufficient_context", "incompatible"
]
WEIGHTS = {
    "components": 25,
    "operations": 25,
    "conditions": 15,
    "lexical": 15,
    "domains": 5,
    "risk": 5,
}


class EntryNotFoundError(LookupError):
    """No canonical record exists for the supplied ID."""


class Match(BaseModel):
    id: str
    name: str
    category: str
    description: str
    score: float
    applicability: Applicability
    prerequisite_status: CapabilityGateStatus = "not_defined"
    missing_capabilities: tuple[str, ...] = ()
    capability_evidence: tuple[CapabilityEvidence, ...] = ()
    rationale: str
    matched: Facets | None = None
    lexical_signals: tuple[str, ...] | None = None
    unknown: tuple[str, ...] | None = None
    contributions: dict[str, float] | None = None
    guidance: tuple[str, ...] | None = None


class Results(BaseModel):
    results: list[Match]
    diagnostics: tuple[str, ...] = ()
    truncated: bool = Field(default=False, exclude=True)


class Relation(BaseModel):
    id: str
    name: str
    kind: Kind
    origin: Literal["explicit", "inferred"]
    depth: int


def default_index(root: Path | None = None) -> Path:
    import hashlib

    source = root or knowledge_dir()
    key = hashlib.sha256(str(source.resolve()).encode()).hexdigest()[:16]
    return writable_dir("cache") / "indexes" / f"{key}.sqlite3"


class Retrieval:
    """Operate on a validated catalog snapshot and its corresponding index."""

    def __init__(
        self,
        root: Path | None = None,
        index: Path | None = None,
        *,
        weights: dict[str, int] | None = None,
    ) -> None:
        root = root or knowledge_dir()
        self.catalog = load_catalog(root)
        self._tokens_by_entry: dict[str, set[str]] = {}
        self.index = (index if index is not None else default_index(root)).resolve()
        self.patterns = {entry.id: entry for entry in self.catalog.patterns}
        self.heuristics = {entry.id: entry for entry in self.catalog.heuristics}
        self.entries: dict[str, Entry] = {**self.patterns, **self.heuristics}
        # Tags have no taxonomy list; a tag is usable when some entry declares it.
        self.known_tags = frozenset(
            tag for entry in self.entries.values() for tag in getattr(entry, "tags", ())
        )
        self.weights = dict(WEIGHTS if weights is None else weights)
        if self.weights.keys() != WEIGHTS.keys() or any(
            weight <= 0 for weight in self.weights.values()
        ):
            raise SearchInputError(
                "Provide positive weights for all documented ranking dimensions."
            )

    def build_index(self) -> IndexStatus:
        return make_index(self.index, self.catalog)

    def get_index_status(self) -> IndexStatus:
        return inspect_index(self.index, self.catalog)

    def validate_index(self) -> IndexStatus:
        status = self.get_index_status()
        if status.state != "valid":
            raise IndexError(status.reason)
        return status

    def get_pattern(self, pattern_id: str) -> DefectPattern:
        record = self.patterns.get(pattern_id.strip().upper())
        if record is None:
            raise EntryNotFoundError(f"Unknown pattern ID: {pattern_id}")
        return record

    def get_heuristic(self, heuristic_id: str) -> Heuristic:
        record = self.heuristics.get(heuristic_id.strip().upper())
        if record is None:
            raise EntryNotFoundError(f"Unknown heuristic ID: {heuristic_id}")
        return record

    def get_related_knowledge(
        self, entry_id: str, *, limit: int = 10, depth: int = 1
    ) -> list[Relation]:
        if not 1 <= limit <= 50 or not 1 <= depth <= 2:
            raise SearchInputError("Related limits are 1–50 entries and 1–2 levels.")
        key = entry_id.strip().upper()
        if key not in self.entries:
            raise EntryNotFoundError(f"Unknown knowledge ID: {entry_id}")
        self.validate_index()
        seen = {key}
        frontier = [key]
        result: list[Relation] = []
        with closing(connect(self.index)) as db:
            for level in range(1, depth + 1):
                next_frontier: set[str] = set()
                for origin in sorted(frontier):
                    rows = db.execute(
                        "SELECT target FROM relations WHERE source=? UNION SELECT source FROM relations WHERE target=?",
                        (origin, origin),
                    )
                    next_frontier.update(row[0] for row in rows)
                for target in sorted(next_frontier - seen):
                    entry = self.entries[target]
                    result.append(
                        Relation(
                            id=target,
                            name=entry.name,
                            kind=_kind(entry),
                            origin="explicit",
                            depth=level,
                        )
                    )
                    seen.add(target)
                frontier = sorted(next_frontier)
                if len(result) >= limit:
                    return result[:limit]
        base = facets(self.entries[key])
        similar = sorted(
            (
                -sum(
                    bool(set(values).intersection(dimensions.get(dimension, ())))
                    for dimension, values in base.items()
                ),
                target,
            )
            for target, entry in self.entries.items()
            if target not in seen and entry.status == "active"
            for dimensions in (facets(entry),)
        )
        for overlap, target in similar:
            if overlap > -2 or len(result) >= limit:
                break
            entry = self.entries[target]
            result.append(
                Relation(
                    id=target,
                    name=entry.name,
                    kind=_kind(entry),
                    origin="inferred",
                    depth=1,
                )
            )
        return result

    def search_patterns(self, query: Query) -> Results:
        return self._search(query, "pattern")

    def search_heuristics(self, query: Query) -> Results:
        return self._search(query, "heuristic")

    def _search(self, query: Query, kind: Kind) -> Results:
        self.validate_index()
        wanted, excluded, diagnostics = normalize(query, self.catalog.taxonomy)
        unknown_domains = unresolved_domains(query, self.catalog.taxonomy)
        if unknown_domains:
            diagnostics = (
                *diagnostics,
                "domains: unrecognized values stay constraints: "
                + ", ".join(unknown_domains),
            )
        if insufficient_query(query, wanted, self.known_tags):
            return Results(
                results=[],
                diagnostics=(
                    *diagnostics,
                    "Insufficient context for a recommendation.",
                ),
            )
        lexical_terms = tokens(
            " ".join(
                (
                    query.text,
                    *query.observations,
                    query.application.description,
                    *query.workflow,
                    query.state,
                    *query.constraints,
                    *unrecognized_terms(query, self.catalog.taxonomy),
                    *(
                        value.replace("_", " ")
                        for values in wanted.values()
                        for value in values
                    ),
                )
            )
        )
        relevant: set[str] = set()
        lexical: dict[str, float] = {}
        try:
            with closing(connect(self.index)) as db:
                if query.mode != "lexical":
                    pairs = [
                        (dimension, value)
                        for dimension, values in wanted.items()
                        for value in values
                    ]
                    for dimension, value in pairs:
                        relevant.update(
                            row[0]
                            for row in db.execute(
                                "SELECT f.id FROM facets f JOIN entries e ON e.id=f.id WHERE e.kind=? AND dimension=? AND value=?",
                                (kind, dimension, value),
                            )
                        )
                if lexical_terms and query.mode != "structured":
                    literal = " OR ".join(f'"{token}"' for token in lexical_terms)
                    rows = db.execute(
                        "SELECT search.id, bm25(search, 0, 4, 2, 1) FROM search JOIN entries e ON e.id=search.id "
                        "WHERE search MATCH ? AND e.kind=? ORDER BY 2, 1",
                        (literal, kind),
                    ).fetchall()
                    if rows:
                        previous: float | None = None
                        ordinal = 0
                        for index, (key, raw_score) in enumerate(rows):
                            if raw_score != previous:
                                ordinal = index
                                previous = raw_score
                            lexical[key] = (len(rows) - ordinal) / len(rows)
        except sqlite3.Error as error:
            raise IndexError(
                f"Cannot search index: {error}. Rebuild the index."
            ) from error
        if not relevant and not lexical:
            return Results(
                results=[], diagnostics=(*diagnostics, "No matching retrieval signals.")
            )
        matches: list[Match] = []
        detailed = query.detail == "detailed"
        skipped: list[str] = []
        for key in sorted(relevant | lexical.keys()):
            entry = self.entries[key]
            if entry.status == "deprecated":
                # Still readable by ID, for reports and links written earlier.
                if len(skipped) < 10:
                    skipped.append(f"{key}: retired")
                continue
            available = facets(entry)
            conflicts = [
                f"{dimension}={value}"
                for dimension, values in excluded.items()
                for value in sorted(
                    set(values).intersection(available.get(dimension, ()))
                )
            ]
            if conflicts:
                if len(skipped) < 10:
                    skipped.append(f"{key}: incompatible ({', '.join(conflicts)})")
                continue
            matched: Facets = {
                dimension: tuple(
                    sorted(set(values).intersection(available.get(dimension, ())))
                )
                for dimension, values in wanted.items()
                if values
            }
            status, contributions = self._score(
                query,
                entry,
                wanted,
                available,
                matched,
                lexical.get(key),
                bool(lexical_terms),
            )
            signals = [dimension for dimension, values in matched.items() if values]
            if key in lexical:
                signals.append("lexical")
            category = (
                entry.category
                if isinstance(entry, DefectPattern)
                else ", ".join(entry.compatible_categories)
            )
            prerequisite_status: CapabilityGateStatus = "not_defined"
            prerequisite_reasons: tuple[str, ...] = ()
            missing_capabilities: tuple[str, ...] = ()
            if isinstance(entry, DefectPattern):
                prerequisite_status, prerequisite_reasons, missing_capabilities = (
                    assess_capabilities(
                        tuple(entry.applicability.required_capabilities),
                        query.capability_evidence,
                        query.target,
                    )
                )
            capability_evidence = tuple(
                item
                for item in query.capability_evidence
                if isinstance(entry, DefectPattern)
                and item.capability in entry.applicability.required_capabilities
                and item.target == query.target
            )
            matches.append(
                Match(
                    id=key,
                    name=entry.name,
                    category=category,
                    description=entry.description
                    if detailed
                    else _compact(entry.description),
                    score=round(sum(contributions.values()), 4),
                    applicability=status,
                    prerequisite_status=prerequisite_status,
                    missing_capabilities=missing_capabilities,
                    capability_evidence=capability_evidence,
                    rationale=(
                        "Strongest signals: "
                        + (
                            ", ".join(signals)
                            if signals
                            else "no direct contextual match"
                        )
                        + f"; retrieval applicability is {status}; prerequisites are {prerequisite_status}."
                        + (
                            " " + " ".join(prerequisite_reasons)
                            if prerequisite_reasons
                            else ""
                        )
                    ),
                    matched=matched if detailed else None,
                    lexical_signals=tuple(
                        term
                        for term in lexical_terms
                        if term in self._entry_tokens(entry)
                    )
                    if detailed and key in lexical
                    else None,
                    unknown=tuple(
                        dimension
                        for dimension in DIMENSIONS
                        if not wanted.get(dimension)
                    )
                    if detailed
                    else None,
                    contributions=contributions if detailed else None,
                    guidance=tuple(
                        entry.hypotheses
                        if isinstance(entry, DefectPattern)
                        else entry.exploration_questions
                    )
                    if detailed
                    else None,
                )
            )
        matches.sort(key=lambda match: (-match.score, match.id))
        truncated = len(matches) > query.limit
        if query.diversify and len(matches) > 1:
            matches = self._diversify(
                matches, query.limit, len(wanted.get("categories", ())) == 1
            )
        return Results(
            results=matches[: query.limit],
            diagnostics=(*diagnostics, *skipped),
            truncated=truncated,
        )

    def _score(
        self,
        query: Query,
        entry: Entry,
        wanted: Facets,
        available: Facets,
        matched: Facets,
        lexical: float | None,
        lexical_active: bool,
    ) -> tuple[Applicability, dict[str, float]]:
        structured = ("components", "operations", "conditions", "domains")
        positives = sum(bool(matched.get(dimension)) for dimension in structured)
        incompatible = any(
            wanted.get(dimension)
            and available.get(dimension)
            and not matched.get(dimension)
            for dimension in ("components", "operations")
        )
        if domain_blocks(
            query,
            entry,
            wanted.get("domains", ()),
            available.get("domains", ()),
            self.catalog.taxonomy,
        ) or locale_blocks(query, entry):
            incompatible = True
        if presumption_blocks(query, entry, wanted.get("operations", ())):
            incompatible = True
        status: Applicability = "insufficient_context"
        if positives or lexical is not None:
            status = "potentially_applicable"
        if matched.get("components") and matched.get("operations"):
            status = "applicable"
        if incompatible:
            status = "incompatible"
        if query.mode == "lexical":
            base = (lexical or 0) * 100
            adjustment = -70.0 if status == "incompatible" else 0.0
            return status, {"lexical": max(0.0, base + adjustment)}
        factors = {
            dimension: len(matched.get(dimension, ())) / len(wanted[dimension])
            for dimension in structured
            if wanted.get(dimension)
        }
        if query.mode != "structured" and lexical_active:
            factors["lexical"] = lexical or 0
        if query.risk and isinstance(entry, DefectPattern):
            factors["risk"] = float(entry.risk.default == query.risk)
        total = sum(self.weights[dimension] for dimension in factors) or 1
        contributions = {
            dimension: factor * self.weights[dimension] * 100 / total
            for dimension, factor in factors.items()
        }
        raw = sum(contributions.values())
        adjusted = (
            raw
            + {
                "applicable": 3,
                "potentially_applicable": -2,
                "insufficient_context": -8,
                "incompatible": -70,
            }[status]
        )
        if matched.get("categories"):
            adjusted += 1
        if matched.get("tags"):
            adjusted += 1
        if entry.id in {item.strip().upper() for item in query.investigated}:
            adjusted -= 8
        if (
            isinstance(entry, DefectPattern)
            and "lower_priority" in entry.tags
            and "lower_priority" not in query.tags
        ):
            adjusted -= 12
        contributions["adjustments"] = min(100, max(0, adjusted)) - raw
        return status, contributions

    def _diversify(self, ranked: list[Match], limit: int, narrow: bool) -> list[Match]:
        def similarity(left: Match, right: Match) -> float:
            first, second = self.entries[left.id], self.entries[right.id]
            a = {
                (k, v)
                for k, values in facets(first).items()
                for v in values
                if k != "categories" or not narrow
            }
            b = {
                (k, v)
                for k, values in facets(second).items()
                for v in values
                if k != "categories" or not narrow
            }
            overlap = len(a & b) / max(1, len(a | b))
            category = 0 if narrow or left.category != right.category else 2
            if isinstance(first, DefectPattern) and isinstance(second, DefectPattern):
                related = (
                    second.id in first.related_patterns
                    or first.id in second.related_patterns
                )
                mechanism_a, mechanism_b = (
                    set(tokens(first.failure_mechanism)),
                    set(tokens(second.failure_mechanism)),
                )
                overlap += len(mechanism_a & mechanism_b) / max(
                    1, len(mechanism_a | mechanism_b)
                )
                return min(10, category + 4 * overlap + 3 * related)
            return min(10, category + 4 * overlap)

        selected = [ranked.pop(0)]
        while ranked and len(selected) < limit:
            best = min(
                ranked,
                key=lambda item: (
                    -(item.score - max(similarity(item, prior) for prior in selected)),
                    item.id,
                ),
            )
            selected.append(best)
            ranked.remove(best)
        return selected

    def _entry_tokens(self, entry: Entry) -> set[str]:
        """Words of one catalog entry; the catalog is fixed for this instance."""
        known = self._tokens_by_entry.get(entry.id)
        if known is None:
            known = self._tokens_by_entry[entry.id] = _entry_tokens(entry)
        return known


def _kind(entry: Entry) -> Kind:
    return "pattern" if isinstance(entry, DefectPattern) else "heuristic"


def _compact(description: str) -> str:
    return (
        description
        if len(description) <= 180
        else description[:177].rsplit(" ", 1)[0] + "…"
    )


def _entry_tokens(entry: Entry) -> set[str]:
    from .retrieval_index import _text

    return set(tokens(entry.name + " " + entry.description)) | {
        term for word in _text(entry, facets(entry)).split() for term in tokens(word)
    }
