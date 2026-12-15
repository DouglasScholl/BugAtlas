"""Observation-grounded contradictions and context for exploratory hypotheses.

Pure and deterministic: no model calls, no catalog access. Every statement is either an
observed fact quoted from a saved observation, a hypothesis phrased as one, or an
explicitly unknown requirement. Nothing here invents a business rule or an expected value.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from itertools import combinations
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


_NUMERIC = re.compile(
    r"(?P<unit>[^\d\s.,+-]{0,3})\s*(?P<number>-?\d+(?:[.,]\d+)*)\s*(?P<suffix>%|[a-z]{0,3})",
    re.IGNORECASE,
)


def reading(value: object) -> str:
    """Comparable form of a value: one plain number compares numerically (100 == 100.00).

    Units and notation stay part of the reading ($100 differs from €100), and
    anything that is not a single plain number (1/2, ranges, dates) compares as text.
    """
    text = str(value).strip()
    match = _NUMERIC.fullmatch(text)
    if match is None:
        return _norm(text)
    raw = match.group("number")
    if "," in raw and "." in raw:
        raw = (
            raw.replace(".", "").replace(",", ".")
            if raw.rfind(",") > raw.rfind(".")
            else raw.replace(",", "")
        )
    elif raw.count(",") == 1 and len(raw.split(",")[1]) != 3:
        raw = raw.replace(",", ".")
    else:
        raw = raw.replace(",", "")
    try:
        number = repr(float(raw))
    except ValueError:
        return _norm(text)
    unit = (match.group("unit") + "|" + match.group("suffix")).casefold()
    return number if unit == "|" else f"{unit}:{number}"


# Relation kinds that claim one quantity seen twice: a different reading on the
# same surface is still a contradiction (two endpoints of one API, list vs detail).
SAME_QUANTITY = frozenset(
    {"shared_data", "equivalent_paths", "cross_feature_persistence"}
)
QUANTITY_WORDS = frozenset(
    {
        "total",
        "subtotal",
        "amount",
        "price",
        "count",
        "quantity",
        "qty",
        "balance",
        "stock",
        "sum",
        "valor",
        "preco",
        "quantidade",
        "saldo",
        "estoque",
        "soma",
    }
)


def _identity(record: Any) -> tuple[set[str], set[str]]:
    """Identifier tokens (with a digit) and quantity words an observation mentions."""
    item = record.observation
    text = " ".join(
        str(part)
        for part in (item.subject, item.detail, item.entity_id, item.attribute)
        if part
    )
    words = set(re.findall(r"[a-z0-9]+", _fold(text)))
    shown = set(re.findall(r"[a-z0-9]+", _fold(str(item.value))))
    ids = {w for w in words if re.search(r"\d", w) and w not in shown}
    return ids, words & QUANTITY_WORDS


def _fold(text: str) -> str:
    return (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode()
        .casefold()
    )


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
    kinds = {rel.id: rel.kind for rel in relationships}
    # Observations that name the same identifier and the same quantity word
    # (e.g. "order 17 ... total") are compared even without a declared relation;
    # the shared identity is then a hypothesis, reported as such.
    inferred: dict[tuple[str | None, str, str], list[Any]] = {}
    for record in _usable(observations):
        if record.observation.value is None:
            continue
        ids, quantities = _identity(record)
        for ident in ids:
            for word in quantities:
                inferred.setdefault(
                    (record.observation.target, ident, word), []
                ).append(record)
    for (_, ident, word), group in sorted(inferred.items(), key=lambda kv: str(kv[0])):
        if len({item.id for item in group}) > 1:
            candidates.append(
                (
                    tuple({item.id: item for item in group}.values()),
                    (f"identity:{ident}:{word}",),
                )
            )
    for records, rels in candidates:
        valued = _values(records)
        same_quantity = any(
            kinds.get(rel) in SAME_QUANTITY or rel.startswith("identity:")
            for rel in rels
        )
        if len({reading(i.observation.value) for i in valued}) > 1 and (
            len({_surface(i) for i in valued}) > 1
            or (
                same_quantity
                and len({_norm(i.observation.subject) for i in valued}) > 1
            )
        ):
            link = next((rel for rel in rels if rel.startswith("identity:")), None)
            rels = tuple(rel for rel in rels if not rel.startswith("identity:"))
            if link is not None and all(
                any({a.id, b.id} <= key for key in found)
                for a, b in combinations(valued, 2)
                if reading(a.observation.value) != reading(b.observation.value)
            ):
                # Every differing pair already has its own, better-grounded check.
                continue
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
                if link is None
                else replace(
                    _make(
                        "value",
                        "derived_calculation",
                        valued,
                        rels,
                        f"Check whether {first} and {second} report the same "
                        f"{link.split(':')[2]} of {link.split(':')[1]} "
                        f"({clip(valued[0].observation.value, 20)} vs {clip(valued[1].observation.value, 20)}).",
                        "Two readings that name the same identifier and quantity differ; "
                        "they may describe different things (gross vs net, before vs after a change) or one may be wrong.",
                        (
                            "Confirm whether both readings describe the same record and quantity (same identifier, same moment, same definition), using only what the application displays or returns.",
                            "Read both again without changing anything and record any visible definition (gross/net, discount, tax, period).",
                            "Do not decide which value is correct without a stated requirement; record the open question.",
                        ),
                        "Both readings agree once the same record, moment and definition are confirmed, or the application states why they differ.",
                        f"Requirement unknown: whether both readings mean the same {link.split(':')[2]}; the link is inferred from shared words.",
                    ),
                    observed=False,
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
