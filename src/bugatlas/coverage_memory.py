"""Coverage memory between pilots (TASK-074), opt-in and isolated.

A finished session can be *remembered* only on an explicit request that names
its identity: project, product, environment and version. The store keeps a
sanitized summary per area flow: target label, flow kind (see
``area_planning.kinds_of``), result, an optional entity and the version. It never
keeps observations, evidence labels, summaries, titles, steps, permissions,
the scope or the authorization digest.

``recall`` returns earlier coverage for the same project, product and
environment only. A different version is returned marked ``other`` so that it
can justify a return instead of hiding it. Entries older than ``max_age_days``
are ignored and purged. A synthetic or preflight session is never stored: it
is not coverage. Without a complete identity nothing is stored or recalled.

Distinct statuses are kept apart: ``offered`` (shown, never executed) does not
cover anything; ``blocked`` asks for a changed precondition; ``suspected`` and
``inconclusive`` invite deeper work; ``passed`` and ``confirmed`` lower the value
of repeating the same flow under equivalent conditions; ``partial`` is work
left active.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .area_planning import Prior, kinds_of
from .domain_intelligence import fold
from .sessions.models import SessionExport
from .sessions.store import SessionError

APPLICATION_ID = 0x42414D31  # "BAM1"
SCHEMA_VERSION = 1
MAX_AGE_DAYS = 180
_SCHEMA = (
    """CREATE TABLE coverage (
        identity TEXT NOT NULL,
        version TEXT NOT NULL,
        session_ref TEXT NOT NULL,
        area TEXT NOT NULL,
        kind TEXT NOT NULL,
        result TEXT NOT NULL,
        entity TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        PRIMARY KEY (identity, session_ref, area, kind, result, entity)
    )""",
    "CREATE INDEX coverage_identity ON coverage(identity, recorded_at)",
)
_SYNTHETIC = ("preflight", "synthetic", "sintetic", "smoke", "fixture")


@dataclass(frozen=True)
class Identity:
    project: str
    product: str
    environment: str
    version: str

    @property
    def key(self) -> str:
        parts = [
            fold(p).strip() for p in (self.project, self.product, self.environment)
        ]
        if not all(parts):
            raise SessionError(
                "memory_identity_incomplete",
                "Name project, product and environment to remember or recall coverage.",
                field="memory",
            )
        return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()

    @property
    def version_key(self) -> str:
        value = fold(self.version).strip()
        if not value:
            raise SessionError(
                "memory_identity_incomplete",
                "Name the product version to remember or recall coverage.",
                field="memory",
            )
        return value


@dataclass(frozen=True)
class Entry:
    area: str
    kind: str
    result: str
    entity: str = ""


def _result(status: str, outcome: str) -> str | None:
    if status == "blocked":
        return "blocked"
    if status in {"planned", "in_progress"}:
        return "partial"
    return {
        "passed": "passed",
        "confirmed_defect": "confirmed",
        "suspected_defect": "suspected",
        "inconclusive": "inconclusive",
    }.get(outcome)


def synthetic(bundle: SessionExport) -> bool:
    text = fold(f"{bundle.session.objective} {bundle.session.scope.environment}")
    return any(f" {word}" in text for word in _SYNTHETIC)


def summarize(
    bundle: SessionExport,
    offers: Iterable[dict[str, Any]] = (),
    kind_of: Callable[[str], tuple[str, ...]] = kinds_of,
) -> tuple[Entry, ...]:
    """Sanitized coverage of one session: labels and statuses only."""
    labels = {t.id: t.label for t in bundle.session.scope.targets}
    entities: dict[str, set[str]] = {}
    for record in bundle.observations:
        raw = record.document.get("observation", {})
        if isinstance(raw, dict):
            target = raw.get("target") or raw.get("surface", {}).get("target")
            entity = raw.get("entity_id") or raw.get("entity")
            if isinstance(target, str) and isinstance(entity, str) and entity:
                entities.setdefault(target, set()).add(entity)

    def entity_of(target: str) -> str:
        found = entities.get(target, set())
        return next(iter(found)) if len(found) == 1 else ""

    entries: dict[tuple[str, str, str, str], Entry] = {}
    executed: set[str] = set()
    for item in bundle.investigations:
        result = _result(item.status, item.outcome)
        if item.spec.source.hypothesis_id:
            executed.add(item.spec.source.hypothesis_id)
        if result is None:
            continue
        label = labels.get(item.surface.target, item.surface.target)
        for kind in kind_of(item.spec.hypothesis) or ("basic",):
            entry = Entry(label, kind, result, entity_of(item.surface.target))
            entries[(entry.area, entry.kind, entry.result, entry.entity)] = entry
    for document in offers:
        candidate = document.get("candidate", {})
        if candidate.get("id") in executed:
            continue
        target = str(document.get("surface", {}).get("target", ""))
        label = labels.get(target) or target
        for kind in kind_of(str(candidate.get("objective", ""))) or ("basic",):
            entry = Entry(label, kind, "offered", entity_of(target))
            entries.setdefault(
                (entry.area, entry.kind, entry.result, entry.entity), entry
            )
    return tuple(entries.values())


class CoverageMemory:
    """Local SQLite store of sanitized coverage, one file, owner-only."""

    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))
        except OSError as error:
            raise SessionError(
                "storage_error", "Check that the coverage memory can be created."
            ) from error
        with self._db() as db:
            identity = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if identity == 0 and version == 0:
                if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' LIMIT 1"
                ).fetchone():
                    raise SessionError(
                        "invalid_store",
                        "The coverage memory path belongs to another SQLite application.",
                    )
                for statement in _SCHEMA:
                    db.execute(statement)
                db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif identity != APPLICATION_ID or version != SCHEMA_VERSION:
                raise SessionError(
                    "invalid_store", "The coverage memory format is unsupported."
                )

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def remember(
        self,
        identity: Identity,
        session_id: str,
        entries: Iterable[Entry],
        now: datetime | None = None,
    ) -> int:
        """Store a session's summary; replaying the same session adds nothing."""
        key, version = identity.key, identity.version_key
        ref = hashlib.sha256(session_id.encode()).hexdigest()[:24]
        stamp = (now or datetime.now(UTC)).isoformat()
        added = 0
        with self._db() as db:
            for entry in entries:
                cursor = db.execute(
                    "INSERT OR IGNORE INTO coverage VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        key,
                        version,
                        ref,
                        entry.area,
                        entry.kind,
                        entry.result,
                        entry.entity,
                        stamp,
                    ),
                )
                added += cursor.rowcount
        return added

    def recall(
        self,
        identity: Identity,
        now: datetime | None = None,
        max_age_days: int = MAX_AGE_DAYS,
    ) -> tuple[tuple[Prior, ...], str]:
        """Coverage for the same project, product and environment. Purges expired rows."""
        key, version = identity.key, identity.version_key
        moment = now or datetime.now(UTC)
        cutoff = (moment - timedelta(days=max_age_days)).isoformat()
        with self._db() as db:
            purged = db.execute(
                "DELETE FROM coverage WHERE recorded_at < ?", (cutoff,)
            ).rowcount
            rows = db.execute(
                "SELECT version, area, kind, result, entity, session_ref FROM coverage "
                "WHERE identity=? ORDER BY recorded_at, area, kind",
                (key,),
            ).fetchall()
        priors = tuple(
            Prior(
                area=row[1],
                kind=row[2],
                result=row[3],
                version="same" if row[0] == version else "other",
                entity=row[4] or None,
                origin="memory",
            )
            for row in rows
        )
        sessions = len({row[5] for row in rows})
        other = sum(1 for p in priors if p.version == "other")
        note = (
            f"Memory: {len(priors)} entries from {sessions} earlier session(s) of this "
            f"project, product and environment; {other} from another version."
            if priors
            else "Memory: no earlier coverage for this project, product and environment."
        )
        if purged:
            note += f" {purged} expired entries purged."
        return priors, note

    def forget(self, identity: Identity) -> int:
        with self._db() as db:
            return int(
                db.execute(
                    "DELETE FROM coverage WHERE identity=?", (identity.key,)
                ).rowcount
            )
