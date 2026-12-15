"""Observation-grounded contradictions and context for exploratory hypotheses.

Pure and deterministic: no model calls, no catalog access. Every statement is either an
observed fact quoted from a saved observation, a hypothesis phrased as one, or an
explicitly unknown requirement. Nothing here invents a business rule or an expected value.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any

MAX_DIVERGENCES = 8
VALUE_KINDS = frozenset(
    {
        "shared_data",
        "equivalent_paths",
        "derived_calculation",
        "dependent_attribute",
        "cross_feature_persistence",
    }
)
CRITERIA_KINDS = frozenset(
    {
        "shared_data",
        "equivalent_paths",
        "dependent_attribute",
        "cross_feature_persistence",
        "business_constraint",
    }
)
STATE_KINDS = frozenset({"state_dependent_operation", "workflow_transfer"})
_USABLE = frozenset({"observed", "stated_requirement", "inferred"})


def clip(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").casefold()).strip("_")


def _surface(record: Any) -> tuple[str | None, str | None]:
    item = record.observation
    return item.target, _norm(item.component) or None


def fact(record: Any) -> str:
    """One observed fact, quoted from the record; never paraphrased into a rule."""
    item = record.observation
    parts = [f'"{clip(item.subject, 60)}"']
    if item.value is not None:
        parts.append(f"value {clip(item.value, 24)}")
    if item.state:
        parts.append(f"state {clip(item.state, 24)}")
    if item.condition:
        parts.append(f"under {clip(item.condition, 24)}")
    if item.detail:
        parts.append(f"detail: {clip(item.detail, 70)}")
    return " ".join(parts[:1]) + (
        f" ({'; '.join(parts[1:])})" if len(parts) > 1 else ""
    )


def facts(records: tuple[Any, ...], limit: int = 3) -> str:
    return "; ".join(fact(item) for item in records[:limit])


@dataclass(frozen=True)
class Divergence:
    kind: str  # value | criteria | state | context
    family: str  # semantic family reused by the value model
    observation_ids: tuple[str, ...]
    relationship_ids: tuple[str, ...]
    objective: str
    mechanism: str
    procedure: tuple[str, ...]
    oracle: str
    unknown: str
    rationale: str
    observed: bool  # every cited record is an observed fact


def _usable(records: tuple[Any, ...]) -> tuple[Any, ...]:
    return tuple(item for item in records if item.observation.provenance in _USABLE)


def _pair(records: tuple[Any, ...]) -> tuple[str, str]:
    first, second = records[0].observation.subject, records[1].observation.subject
    return clip(first, 45), clip(second, 45)


def _make(
    kind: str,
    family: str,
    records: tuple[Any, ...],
    relationships: tuple[str, ...],
    objective: str,
    mechanism: str,
    steps: tuple[str, ...],
    oracle: str,
    unknown: str,
) -> Divergence:
    cited = tuple(sorted(records, key=lambda item: item.id))
    return Divergence(
        kind=kind,
        family=family,
        observation_ids=tuple(item.id for item in cited),
        relationship_ids=tuple(sorted(relationships)),
        objective=objective,
        mechanism=mechanism,
        procedure=(f"Start from the observed facts: {facts(cited)}.", *steps),
        oracle=oracle,
        unknown=unknown,
        rationale=f"Observed: {facts(cited)}.",
        observed=all(item.observation.provenance == "observed" for item in cited),
    )


def _values(records: tuple[Any, ...]) -> tuple[Any, ...]:
    return tuple(item for item in records if item.observation.value is not None)


def find_divergences(
    observations: tuple[Any, ...], relationships: tuple[Any, ...]
) -> tuple[Divergence, ...]:
    """Contradictions and inconsistencies that saved records themselves show."""
    by_id = {item.id: item for item in observations}
    relationships = tuple(
        item for item in relationships if item.provenance != "excluded"
    )
    weak = {item.id for item in relationships if item.provenance != "observed"}
    found: dict[frozenset[str], Divergence] = {}

    def add(item: Divergence) -> None:
        if weak.intersection(item.relationship_ids):
            item = replace(item, observed=False)
        key = frozenset(item.observation_ids)
        if key not in found and not any(key <= other for other in found):
            found[key] = item

    def cited_of(relationship: Any) -> tuple[Any, ...]:
        return _usable(
            tuple(by_id[i] for i in relationship.observation_ids if i in by_id)
        )

    groups: dict[tuple[str, str], list[Any]] = {}
    for record in _usable(observations):
        item = record.observation
        # No entity identity means no evidence the readings are one quantity.
        if item.attribute and item.value is not None and _norm(item.entity_id):
            groups.setdefault(
                (_norm(item.entity_id), _norm(item.attribute)), []
            ).append(record)
    candidates: list[tuple[tuple[Any, ...], tuple[str, ...]]] = [
        (tuple(group), ()) for group in groups.values()
    ]
    candidates += [
        (cited_of(rel), (rel.id,)) for rel in relationships if rel.kind in VALUE_KINDS
    ]
    for records, rels in candidates:
        valued = _values(records)
        if (
            len({str(i.observation.value) for i in valued}) > 1
            and len({_surface(i) for i in valued}) > 1
        ):
            first, second = _pair(valued)
            add(
                _make(
                    "value",
                    "derived_calculation",
                    valued,
                    rels,
                    f"Investigate why {first} and {second} show different values "
                    f"({clip(valued[0].observation.value, 20)} vs {clip(valued[1].observation.value, 20)}).",
                    "Two surfaces present what looks like one quantity with different values; "
                    "a different source, filter, period, rounding or refresh timing is a hypothesis, not a finding.",
                    (
                        "Record the criteria, filters, period and refresh state each surface shows, using only what the application displays.",
                        "Re-read both surfaces and compare the criteria, filters and period each one displays, without changing any control. Vary one displayed control at a time only if the charter authorizes that operation on that target and condition and no exclusion applies. Add synthetic records whose expected count is known by construction only if the charter authorizes an operation that creates data; otherwise stay read-only and record what stays unverified.",
                        "Do not decide which value is correct without a stated requirement; record the open question.",
                    ),
                    "Both surfaces agree under the same visible criteria, or the application states why they differ. "
                    "A difference is reportable only if a stated requirement or on-screen definition says they must agree.",
                    "Requirement unknown: whether both surfaces are meant to count the same population.",
                )
            )

    for relationship in relationships:
        records = cited_of(relationship)
        if (
            relationship.kind in CRITERIA_KINDS
            and len({_surface(i) for i in records}) > 1
        ):
            criteria = {
                _norm(i.observation.detail or i.observation.condition)
                for i in records
                if i.observation.detail or i.observation.condition
            }
            if len(criteria) > 1:
                first, second = _pair(records)
                add(
                    _make(
                        "criteria",
                        "business_constraint",
                        records,
                        (relationship.id,),
                        f"Check whether {first} and {second} apply different criteria to shared data.",
                        "Surfaces that share data describe different inclusion criteria; "
                        "whether the difference is intended is unknown.",
                        (
                            "Identify the criteria each surface displays or documents (status, period, ownership) without assuming either is intended.",
                            "Compare how each surface presents records that fall between the described criteria. Use synthetic records only if the charter authorizes an operation that creates data; otherwise rely on existing records and record what stays unverified.",
                            "Record each treatment next to the criteria quoted above.",
                        ),
                        "The same record is treated consistently on both surfaces, or the application states the criteria that differ. "
                        "A difference is reportable only against a stated requirement.",
                        "Requirement unknown: which criteria each surface is supposed to apply.",
                    )
                )
        if relationship.kind in STATE_KINDS and len({_surface(i) for i in records}) > 1:
            states = {
                _norm(i.observation.state) for i in records if i.observation.state
            }
            if len(states) > 1:
                add(_state_divergence(records, (relationship.id,)))

    entities: dict[str, list[Any]] = {}
    for record in _usable(observations):
        if record.observation.entity_id and record.observation.state:
            entities.setdefault(_norm(record.observation.entity_id), []).append(record)
    for entity_records in entities.values():
        records = tuple(entity_records)
        if (
            len({_norm(i.observation.state) for i in records}) > 1
            and len({_surface(i) for i in records}) > 1
        ):
            add(_state_divergence(records, ()))

    by_pair: dict[tuple[str, str], list[Any]] = {}
    for record in _usable(observations):
        item = record.observation
        if item.component and item.operation and item.target:
            by_pair.setdefault(
                (_norm(item.component), _norm(item.operation)), []
            ).append(record)
    for (component, operation), pair_records in sorted(by_pair.items()):
        records = tuple(pair_records)
        targets = {i.observation.target for i in records}
        behaviours = {
            _norm(i.observation.detail or i.observation.state or i.observation.value)
            for i in records
        } - {""}
        if len(targets) > 1 and len(behaviours) > 1:
            add(
                _make(
                    "context",
                    "view_consistency",
                    tuple(records),
                    (),
                    f"Compare {component.replace('_', ' ')} {operation.replace('_', ' ')} across "
                    f"{len(targets)} contexts whose observed behavior differs.",
                    "Components that look alike may apply context-specific rules; "
                    "whether the difference is intended is unknown.",
                    (
                        "Run the same authorized steps in each context and compare. Use equivalent synthetic data only if the charter authorizes an operation that creates it.",
                        "Record each result next to the observed behavior quoted above.",
                    ),
                    "Equivalent input gives equivalent results in each context, unless a context states a different rule.",
                    "Requirement unknown: whether the contexts are meant to behave alike.",
                )
            )
    return tuple(
        sorted(found.values(), key=lambda d: (d.kind, d.observation_ids))[
            :MAX_DIVERGENCES
        ]
    )


def _state_divergence(records: tuple[Any, ...], rels: tuple[str, ...]) -> Divergence:
    first, second = _pair(records)
    return _make(
        "state",
        "state_dependent_operation",
        records,
        rels,
        f"Check why {first} and {second} show different states.",
        "Surfaces may update at different moments or follow different state models; "
        "this is a hypothesis, not a finding.",
        (
            "Compare the states each surface shows for the entity without changing it. Trigger the transition and record intermediate states only if the charter authorizes a state-changing operation; otherwise record that the transition stays unverified.",
            "Refresh each surface (read-only) and compare the states shown.",
        ),
        "After a completed transition every surface shows the same state, unless the application documents a delay or a per-view meaning.",
        "Requirement unknown: the intended state model and refresh behavior.",
    )
