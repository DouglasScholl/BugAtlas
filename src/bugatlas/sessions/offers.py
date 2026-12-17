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

from .store import SessionError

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
        self, session_id: str, fingerprints: tuple[str, ...], *, rejected: bool
    ) -> None:
        """Track rejected items separately from immutable offers and session coverage.

        Only opaque item digests are recorded, never observations or finding text.
        A successful retry can be a smaller batch with corrected evidence.
        """
        with self._transaction(write=True) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS unresolved_results (session_id TEXT, item TEXT, PRIMARY KEY(session_id, item))"
            )
            sql = (
                "INSERT OR IGNORE INTO unresolved_results VALUES (?, ?)"
                if rejected
                else "DELETE FROM unresolved_results WHERE session_id=? AND item=?"
            )
            db.executemany(sql, ((session_id, digest) for digest in fingerprints))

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
