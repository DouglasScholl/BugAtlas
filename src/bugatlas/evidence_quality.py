"""How strong a saved reading is, and which later reading replaces it.

A reading is an observation with a value or a state about one entity. Whether it
can support a suspicion depends on facts the agent already records in ``state``,
``basis`` and the text: was the read taken while the view was still loading, which
filters or period were in force, and did a later capture of the same view show
something else? Pure and deterministic; no model calls, no catalog access.

* ``stability``: ``transient`` (taken while loading), ``settled`` (taken after the
  load or the matching response finished) or ``unspecified`` (nothing said).
* ``view``: the filters, period, page or currency of the reading. Two readings
  are comparable only under the same view; a filtered count and a global count
  are different questions, not a contradiction.
* ``supersession``: a newer reading of the same view replaces an older one that
  was transient, or empty without a stated stabilization. A newer reading that
  disagrees with an older *settled* one is a change in evidence, kept visible.

The module never decides which reading is right; it only labels how much each one
can carry so that planners ask for a better read instead of reporting a defect.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

TRANSIENT_PHRASES = (
    "loading",
    "not loaded",
    "not yet loaded",
    "before load",
    "before the load",
    "load not",
    "right after",
    "just after expand",
    "immediately after",
    "spinner",
    "skeleton",
    "placeholder",
    "refreshing",
    "initial read",
    "first read",
    "premature",
    "pending load",
    "carregando",
    "antes de carregar",
)
SETTLED_PHRASES = (
    "load completed",
    "load complete",
    "loading finished",
    "finished loading",
    "after load",
    "after the load",
    "after the response",
    "response received",
    "response loaded",
    "loaded",
    "stabilized",
    "stabilised",
    "settled",
    "carregado",
    "apos carregar",
)
EMPTY_PHRASES = (
    "empty",
    "no rows",
    "no row",
    "no records",
    "no entries",
    "no items",
    "no results",
    "none listed",
    "lists no",
    "shows no",
    "vazio",
    "vazia",
    "sem registros",
)


def fold(text: object) -> str:
    value = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore")
    words = re.sub(r"[^a-z0-9]+", " ", value.decode().casefold()).split()
    return " " + " ".join(words) + " "


def _has(folded: str, phrases: tuple[str, ...]) -> bool:
    return any(f" {fold(phrase).strip()} " in folded for phrase in phrases)


def _norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").casefold()).strip("_")


_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")


def number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = _NUMBER.fullmatch(str(value).strip())
    return float(match.group().replace(",", ".")) if match else None


def _words(record: Any, *names: str) -> str:
    item = record.observation
    return fold(
        " ".join(str(getattr(item, n, None)) for n in names if getattr(item, n, None))
    )


COLLECTION_WORDS = (
    "rows",
    "row",
    "items",
    "entries",
    "records",
    "results",
    "members",
    "children",
    "list",
    "grid",
    "table",
    "cards",
    "matches",
    "count",
    "total",
)


def stability(record: Any) -> str:
    """``transient``, ``settled`` or ``unspecified`` from the record's own words."""
    folded = _words(record, "basis", "state", "subject", "detail")
    # The longest matching phrase wins: "finished loading" is settled although it
    # contains the transient word "loading"; "not loaded" is transient although it
    # contains "loaded".
    longest = {
        label: max(
            (
                len(fold(phrase).split())
                for phrase in phrases
                if f" {fold(phrase).strip()} " in folded
            ),
            default=0,
        )
        for label, phrases in (
            ("transient", TRANSIENT_PHRASES),
            ("settled", SETTLED_PHRASES),
        )
    }
    if not any(longest.values()):
        return "unspecified"
    return "settled" if longest["settled"] > longest["transient"] else "transient"


def is_empty(record: Any) -> bool:
    """The record reports an empty result (no rows, none listed, a zero reading)."""
    item = record.observation
    if number(item.value) == 0:
        # A zero balance, stock or seat count is a value, not an empty collection.
        return _has(_words(record, "attribute", "subject"), COLLECTION_WORDS)
    return _has(_words(record, "state", "subject", "detail"), EMPTY_PHRASES)


def view(record: Any) -> str:
    """Filters, period, page or currency in force, without the load-state words."""
    basis = fold(getattr(record.observation, "basis", None))
    phrases = (
        *sorted(TRANSIENT_PHRASES, key=len, reverse=True),
        *sorted(SETTLED_PHRASES, key=len, reverse=True),
        *UNFILTERED,
    )
    for phrase in phrases:
        basis = basis.replace(f" {fold(phrase).strip()} ", " ")
    words = [word for word in basis.split() if word not in _LOAD_WORDS]
    return " ".join(words)


# Wording that only says no filter was applied: the same view as saying nothing.
UNFILTERED = ("no filter", "no filters", "unfiltered", "all records", "sem filtro")
_LOAD_WORDS = frozenset(
    {"completed", "complete", "finished", "done", "load", "response"}
)


def surface(record: Any) -> tuple[str, str]:
    item = record.observation
    return item.target or "", _norm(item.component)


def entity_key(record: Any) -> tuple[str, str] | None:
    item = record.observation
    entity = _norm(item.entity_id)
    return (entity, _norm(item.attribute)) if entity else None


def revision(record: Any) -> int:
    return int(max(record.created_revision, record.updated_revision))


def reading_key(record: Any) -> tuple[str, ...]:
    """What a record read; listed members count, so equal counts of other sets differ."""
    item = record.observation
    value = number(item.value)
    shown = repr(value) if value is not None else _norm(item.value)
    # A multiset: a repeated member that disappears is a different reading.
    members = tuple(
        sorted(
            _norm(member)
            for dimension in getattr(item, "dimensions", ())
            for member in dimension.supported_values
        )
    )
    return (shown + _unit(item.value), _norm(item.state), *members)


def _unit(value: object) -> str:
    """Currency symbol or unit around a number: $100 and €100 are different readings."""
    if isinstance(value, bool) or not isinstance(value, str):
        return ""
    rest = re.sub(r"[\d.,\s+-]+", " ", value).strip().casefold()
    return (
        f"|{rest}" if rest and number(value) is None and re.search(r"\d", value) else ""
    )


@dataclass(frozen=True)
class Quality:
    """Per-observation quality labels for one session snapshot."""

    superseded: dict[str, str] = field(default_factory=dict)  # older id -> newer id
    changed: tuple[tuple[str, str], ...] = ()  # (older settled, newer) that disagree
    transient: frozenset[str] = frozenset()
    settled: frozenset[str] = frozenset()

    def current(self, records: tuple[Any, ...]) -> tuple[Any, ...]:
        return tuple(item for item in records if item.id not in self.superseded)

    def label(self, record: Any) -> str:
        if record.id in self.superseded:
            return "superseded"
        if record.id in self.transient:
            return "transient"
        return "settled" if record.id in self.settled else "unspecified"


def assess(records: tuple[Any, ...]) -> Quality:
    """Label every record and find the readings a later capture replaced."""
    usable = tuple(
        item
        for item in records
        if item.observation.provenance in {"observed", "stated_requirement", "inferred"}
    )
    transient = frozenset(i.id for i in usable if stability(i) == "transient")
    settled = frozenset(i.id for i in usable if stability(i) == "settled")
    groups: dict[tuple[Any, ...], list[Any]] = {}
    for item in usable:
        key = entity_key(item)
        if key is None or (
            item.observation.value is None and not item.observation.state
        ):
            continue
        groups.setdefault((surface(item), key, view(item)), []).append(item)
    superseded: dict[str, str] = {}
    changed: list[tuple[str, str]] = []
    for group in groups.values():
        for older in group:
            later = [r for r in group if revision(r) > revision(older)]
            if not later:
                continue
            newer = max(later, key=lambda r: (revision(r), r.id))
            if reading_key(older) == reading_key(newer):
                if older.id in transient and newer.id not in transient:
                    # A stable re-read that agrees still replaces the early capture.
                    superseded[older.id] = newer.id
                continue
            weak = older.id in transient or (
                older.id not in settled and is_empty(older)
            )
            if weak or (newer.id in settled and older.id not in settled):
                superseded[older.id] = newer.id
            else:
                changed.append((older.id, newer.id))
    return Quality(superseded, tuple(changed), transient, settled)
