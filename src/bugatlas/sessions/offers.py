"""Append-only cache of recommendation offers, separate from session state.

Writing an offer is not a session mutation: it never changes the session
revision, budget, investigations or coverage. It preserves what BugAtlas
recommended under one candidate identity so that a later outcome can register
the exact offered content. The cache lives in its own SQLite file, so session
databases keep their schema and older BugAtlas versions can still read them.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .store import SessionError, compact

ROUTINE3_ID = 0x42533346
APPLICATION_ID = 0x4253_4F46  # BSOF
SCHEMA_VERSION = 1
_SCHEMA = (
    """CREATE TABLE offers (
        session_id TEXT NOT NULL,
        candidate_id TEXT NOT NULL,
        version INTEGER NOT NULL CHECK(version >= 1),
        content_digest TEXT NOT NULL,
        offered_revision INTEGER NOT NULL CHECK(offered_revision >= 1),
        offered_at TEXT NOT NULL,
        document TEXT NOT NULL,
        PRIMARY KEY (session_id, candidate_id, version),
        UNIQUE (session_id, candidate_id, content_digest)
    )""",
    """CREATE TRIGGER immutable_offer BEFORE UPDATE ON offers
    BEGIN SELECT RAISE(ABORT, 'offers are append-only'); END""",
    """CREATE TRIGGER retained_offer BEFORE DELETE ON offers
    BEGIN SELECT RAISE(ABORT, 'offers are append-only'); END""",
)


@dataclass(frozen=True)
class Offer:
    session_id: str
    candidate_id: str
    version: int
    content_digest: str
    offered_revision: int
    document: dict[str, Any]


def content_digest(document: dict[str, Any]) -> str:
    payload = json.dumps(
        document, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class OfferStore:
    """Insert-only offer versions keyed by session, candidate and content."""

    def __init__(self, path: Path, *, routine3: bool = False) -> None:
        self.application_id = ROUTINE3_ID if routine3 else APPLICATION_ID
        self.path = path.resolve()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))
        except OSError as error:
            raise SessionError(
                "storage_error", "Check that the offer cache can be created."
            ) from error
        with self._transaction(write=True, initializing=True) as db:
            identity = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if identity == 0 and version == 0:
                if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' LIMIT 1"
                ).fetchone():
                    raise SessionError(
                        "invalid_store",
                        "The offer cache path belongs to another SQLite application.",
                    )
                for statement in _SCHEMA:
                    db.execute(statement)
                db.execute(f"PRAGMA application_id = {self.application_id}")
                db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif identity != self.application_id or version != SCHEMA_VERSION:
                raise SessionError(
                    "invalid_store", "The offer cache format is unsupported."
                )

    @contextmanager
    def _transaction(
        self, *, write: bool = False, initializing: bool = False
    ) -> Iterator[sqlite3.Connection]:
        try:
            db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
            try:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                if (
                    not initializing
                    and db.execute("PRAGMA application_id").fetchone()[0]
                    != self.application_id
                ):
                    raise SessionError(
                        "invalid_store", "The database belongs to another contract."
                    )
                yield db
                db.execute("COMMIT")
            finally:
                db.close()
        except sqlite3.OperationalError as error:
            raise SessionError(
                "storage_busy"
                if getattr(error, "sqlite_errorcode", 0)
                in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}
                else "storage_error",
                "The offer cache is unavailable. Retry the same request.",
            ) from error
        except sqlite3.DatabaseError as error:
            raise SessionError(
                "storage_error", "Check the offer cache integrity."
            ) from error

    def reconcile(
        self,
        session_id: str,
        keys: tuple[tuple[str, ...], ...],
        *,
        committed_revision: int | None = None,
        labels: tuple[str, ...] = (),
        surfaces: tuple[tuple[str | None, str | None], ...] = (),
        corrected: tuple[str, ...] = (),
        matched: tuple[bool, ...] = (),
    ) -> None:
        """Match one pending item per result, most specific key first.

        ``matched[i]`` False skips content matching for item ``i`` (it names its
        pending ref in ``corrected`` instead).

        Store digests and, for a rejection, one short agent-written label per item
        (its title or candidate ID and the rejection code) so a later report can
        name what is still unresolved. A receipt can reconcile once even after a
        restart.
        """
        with self._transaction(write=True) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS unresolved_results (session_id TEXT, item TEXT, PRIMARY KEY(session_id, item))"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS unresolved_labels (session_id TEXT, item TEXT, label TEXT, PRIMARY KEY(session_id, item))"
            )
            if committed_revision is not None:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS reconciled_batches (session_id TEXT, revision INTEGER, PRIMARY KEY(session_id, revision))"
                )
                if not db.execute(
                    "INSERT OR IGNORE INTO reconciled_batches VALUES (?, ?)",
                    (session_id, committed_revision),
                ).rowcount:
                    return
            for ref in corrected:
                # An explicit ``corrects``: checked against session, target and
                # operation before the write; never matched by title.
                db.execute(
                    "DELETE FROM unresolved_results WHERE session_id=? AND substr(item, 1, 12)=?",
                    (session_id, pending_digest(ref)),
                )
            for index, alternatives in enumerate(keys):
                if index < len(matched) and not matched[index]:
                    continue
                for digest in alternatives:
                    if db.execute(
                        "DELETE FROM unresolved_results WHERE session_id=? AND item=?",
                        (session_id, digest),
                    ).rowcount:
                        break
            if committed_revision is None:
                # Delay inserts so a sibling cannot consume a newly created key.
                db.executemany(
                    "INSERT OR IGNORE INTO unresolved_results VALUES (?, ?)",
                    ((session_id, alternatives[0]) for alternatives in keys),
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS unresolved_surfaces (session_id TEXT, item TEXT, target TEXT, operation TEXT, PRIMARY KEY(session_id, item))"
                )
                db.executemany(
                    "INSERT OR REPLACE INTO unresolved_surfaces VALUES (?, ?, ?, ?)",
                    (
                        (session_id, alternatives[0], target, operation)
                        for alternatives, (target, operation) in zip(
                            keys, surfaces, strict=False
                        )
                    ),
                )
                db.executemany(
                    "INSERT OR REPLACE INTO unresolved_labels VALUES (?, ?, ?)",
                    (
                        (session_id, alternatives[0], label[:120])
                        for alternatives, label in zip(keys, labels, strict=False)
                    ),
                )

    def pending_count(self, session_id: str) -> int:
        with self._transaction() as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='unresolved_results'"
            ).fetchone():
                return 0
            return int(
                db.execute(
                    "SELECT COUNT(*) FROM unresolved_results WHERE session_id=?",
                    (session_id,),
                ).fetchone()[0]
            )

    def pending(
        self, session_id: str, limit: int = 5, *, refs: bool = False
    ) -> tuple[str, ...]:
        """Short labels of unresolved rejected results, oldest first.

        ``refs`` puts the PND- ref before each label, for a resumed session.

        Stores written before labels existed name the item by a digest prefix.
        """
        with self._transaction() as db:
            tables = {
                row[0]
                for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            if "unresolved_results" not in tables:
                return ()
            join = (
                "LEFT JOIN unresolved_labels l ON l.session_id=u.session_id AND l.item=u.item"
                if "unresolved_labels" in tables
                else ""
            )
            label = "l.label" if join else "NULL"
            rows = db.execute(
                f"SELECT u.item, {label} FROM unresolved_results u {join} "
                "WHERE u.session_id=? ORDER BY u.rowid LIMIT ?",
                (session_id, limit),
            ).fetchall()
        # Closing lines keep their historical shape; the PND- ref is returned by
        # the rejection itself (``pending``), where a correction needs it.
        if refs:
            return tuple(
                f"{pending_ref(item)} {text}" if text else pending_ref(item)
                for item, text in rows
            )
        return tuple(text or f"result {item[:8]}" for item, text in rows)

    def pending_surface(
        self, session_id: str, ref: str
    ) -> tuple[str | None, str | None] | None:
        """Target and operation saved for a still-pending ref; None if not pending.

        A pending item from a store written before surfaces were kept has
        ``(None, None)``: the caller cannot check it and refuses the correction.
        """
        with self._transaction() as db:
            tables = {
                row[0]
                for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            if "unresolved_results" not in tables:
                return None
            item = db.execute(
                "SELECT item FROM unresolved_results WHERE session_id=? AND substr(item, 1, 12)=?",
                (session_id, pending_digest(ref)),
            ).fetchone()
            if item is None:
                return None
            if "unresolved_surfaces" not in tables:
                return (None, None)
            row = db.execute(
                "SELECT target, operation FROM unresolved_surfaces WHERE session_id=? AND item=?",
                (session_id, item[0]),
            ).fetchone()
            return (row[0], row[1]) if row else (None, None)

    def mark_cleanup(self, session_id: str, observation_ids: tuple[str, ...]) -> None:
        """Remember observations the agent marked as restoring its own changes."""
        if not observation_ids:
            return
        with self._transaction(write=True) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS cleanup_observations (session_id TEXT, observation_id TEXT, PRIMARY KEY(session_id, observation_id))"
            )
            db.executemany(
                "INSERT OR IGNORE INTO cleanup_observations VALUES (?, ?)",
                ((session_id, item) for item in observation_ids),
            )

    def cleanup_ids(self, session_id: str) -> frozenset[str]:
        with self._transaction() as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='cleanup_observations'"
            ).fetchone():
                return frozenset()
            return frozenset(
                row[0]
                for row in db.execute(
                    "SELECT observation_id FROM cleanup_observations WHERE session_id=?",
                    (session_id,),
                )
            )

    def count_use(
        self, session_id: str, mode: str, *, calls: int = 1, empty: bool = False
    ) -> None:
        """Count how the agent used the tools: counts only, never content."""
        with self._transaction(write=True) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS consultations (session_id TEXT, mode TEXT, calls INTEGER NOT NULL, empty INTEGER NOT NULL, PRIMARY KEY(session_id, mode))"
            )
            db.execute(
                "INSERT INTO consultations VALUES (?, ?, ?, ?) ON CONFLICT(session_id, mode) "
                "DO UPDATE SET calls = calls + excluded.calls, empty = empty + excluded.empty",
                (session_id, mode, calls, int(empty)),
            )

    def use(self, session_id: str) -> dict[str, tuple[int, int]]:
        """Per mode: (calls, calls that returned nothing)."""
        with self._transaction() as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='consultations'"
            ).fetchone():
                return {}
            return {
                mode: (calls, empty)
                for mode, calls, empty in db.execute(
                    "SELECT mode, calls, empty FROM consultations WHERE session_id=?",
                    (session_id,),
                )
            }

    def offer(
        self,
        session_id: str,
        candidate_id: str,
        revision: int,
        document: dict[str, Any],
    ) -> Offer:
        """Record an offered candidate; identical content keeps its version.

        Different content under the same candidate identity becomes a new
        version. Earlier versions are never replaced.
        """
        digest = content_digest(document)
        with self._transaction(write=True) as db:
            row = db.execute(
                "SELECT version, offered_revision, document FROM offers WHERE session_id=? AND candidate_id=? AND content_digest=?",
                (session_id, candidate_id, digest),
            ).fetchone()
            if row is not None:
                return Offer(
                    session_id, candidate_id, row[0], digest, row[1], json.loads(row[2])
                )
            latest = db.execute(
                "SELECT COALESCE(MAX(version), 0) FROM offers WHERE session_id=? AND candidate_id=?",
                (session_id, candidate_id),
            ).fetchone()[0]
            version = latest + 1
            db.execute(
                "INSERT INTO offers VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    session_id,
                    candidate_id,
                    version,
                    digest,
                    revision,
                    datetime.now(UTC).isoformat(),
                    json.dumps(document, sort_keys=True, ensure_ascii=False),
                ),
            )
            return Offer(session_id, candidate_id, version, digest, revision, document)

    def forget(self, session_id: str) -> int:
        """Delete every row of one session. Only an operator's deletion calls this.

        ``offers`` is append-only, so its guard is lifted and restored inside the
        same transaction.
        """
        removed = 0
        with self._transaction(write=True) as db:
            db.execute("PRAGMA secure_delete = ON")
            guards = db.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='trigger' AND name='retained_offer'"
            ).fetchall()
            for name, _ in guards:
                db.execute(f'DROP TRIGGER "{name}"')
            tables = [
                row[0]
                for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            ]
            for table in tables:
                quoted = '"' + table.replace('"', '""') + '"'
                columns = {row[1] for row in db.execute(f"PRAGMA table_info({quoted})")}
                if "session_id" in columns:
                    removed += db.execute(
                        f"DELETE FROM {quoted} WHERE session_id=?", (session_id,)
                    ).rowcount
            for _, statement in guards:
                db.execute(statement)
        compact(self.path)
        return removed

    def latest(self, session_id: str, candidate_id: str) -> Offer | None:
        with self._transaction() as db:
            row = db.execute(
                "SELECT version, content_digest, offered_revision, document FROM offers WHERE session_id=? AND candidate_id=? ORDER BY version DESC LIMIT 1",
                (session_id, candidate_id),
            ).fetchone()
        if row is None:
            return None
        return Offer(
            session_id, candidate_id, row[0], row[1], row[2], json.loads(row[3])
        )

    def offered_ids(self, session_id: str) -> tuple[str, ...]:
        with self._transaction() as db:
            return tuple(
                row[0]
                for row in db.execute(
                    "SELECT DISTINCT candidate_id FROM offers WHERE session_id=? ORDER BY candidate_id",
                    (session_id,),
                )
            )

    def versions(self, session_id: str, candidate_id: str) -> int:
        with self._transaction() as db:
            return int(
                db.execute(
                    "SELECT COUNT(*) FROM offers WHERE session_id=? AND candidate_id=?",
                    (session_id, candidate_id),
                ).fetchone()[0]
            )


def pending_ref(digest: str) -> str:
    """Opaque short reference of a pending rejected result."""
    return f"PND-{digest[:12]}"


def pending_digest(ref: str) -> str:
    return ref.removeprefix("PND-")[:12]
