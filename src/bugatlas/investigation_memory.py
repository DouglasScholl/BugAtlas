"""A stable identity for *what an investigation verifies*, independent of its wording.

Candidate IDs hash the pattern and the cited observation IDs, so a new capture of
the same view changes the ID and two differently titled candidates can verify one
fact. ``fact_key`` instead names the fact itself: the kind of check (``fact``), the
entities or subjects it is about, the surfaces it compares and the view (filters)
it applies to. It deliberately excludes titles, pattern IDs, observation IDs and
outcomes, so that:

* the same fact reached through two rules (a domain rule and a detected
  divergence) shares a key and is not investigated twice;
* the same rule applied to two different entities has two keys and both stay open;
* a later capture of the same fact keeps the key, so history follows it.

Whether a prior result still holds is decided separately, by comparing readings
newer than the recorded outcome (``newer_readings``).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from typing import Any

from .evidence_quality import entity_key, reading_key, revision, view

_WORD = re.compile(r"[^a-z0-9]+")
# Facts that ask the same question ("do the readings of one quantity agree?") share
# a class, so a detected divergence and a counter rule are one investigation.
FACT_CLASS = {
    "count_vs_items": "reading_agreement",
    "value_across_surfaces": "reading_agreement",
}


def _norm(value: object) -> str:
    return _WORD.sub("_", str(value or "").casefold()).strip("_")


def fact_key(fact: str, records: Iterable[Any], *, by_view: bool = True) -> str:
    """Identity of a verification over the given observation records.

    ``by_view=False`` is for rule-level recommendations (one per rule and entity):
    the filters in force are then something to record while checking, not a reason
    to recommend the same check twice.
    """
    cited = tuple(records)
    fact = FACT_CLASS.get(fact, fact)
    entities = sorted(
        {_norm(r.observation.entity_id) for r in cited if r.observation.entity_id}
    )
    views = sorted({view(r) for r in cited}) if by_view else []
    if entities:
        # Once the entity is named, the fact is about the entity, not about how many
        # surfaces were read: the same check reached from two screens is one check.
        # Different attributes of one entity are different facts; the same fact read
        # on two surfaces cites the same attributes and keeps one key.
        attributes = sorted({_norm(r.observation.attribute) for r in cited})
        parts: list[Any] = [fact, entities, attributes, views]
    else:
        # Without a stated entity the subject text and the surface are the identity.
        parts = [
            fact,
            sorted({_norm(r.observation.subject)[:60] for r in cited}),
            sorted(
                {
                    f"{r.observation.target or ''}/{_norm(r.observation.component)}"
                    for r in cited
                }
            ),
            views,
        ]
    data = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()[:32]


def newer_readings(
    cited: Iterable[Any], observations: Iterable[Any], after_revision: int
) -> tuple[str, ...]:
    """Observations saved after ``after_revision`` that re-read what was checked.

    The scope is the cited records' entities (or, with no entity, their surface).
    A later record in that scope that presents a reading none of the earlier
    ones did is new evidence: it can reopen a result, or contradict it. A later
    re-read that repeats an earlier reading adds nothing and is ignored.
    """
    cited = tuple(cited)
    views = {(key, view(r)) for r in cited if (key := entity_key(r))}
    surfaces = {
        (
            r.observation.target,
            _norm(r.observation.component),
            _norm(r.observation.operation),
        )
        for r in cited
        if not entity_key(r)
    }

    def in_scope(record: Any) -> bool:
        if record.observation.provenance not in {
            "observed",
            "stated_requirement",
            "inferred",
        }:
            return False
        key = entity_key(record)
        if key is not None:
            # Same quantity under the same view: another attribute or filter is a
            # different question and must not reopen this one.
            return (key, view(record)) in views
        return (
            record.observation.target,
            _norm(record.observation.component),
            _norm(record.observation.operation),
        ) in surfaces

    scoped = [r for r in observations if in_scope(r)]
    before = {reading_key(r) for r in scoped if revision(r) <= after_revision}
    return tuple(
        sorted(
            r.id
            for r in scoped
            if revision(r) > after_revision and reading_key(r) not in before
        )
    )
