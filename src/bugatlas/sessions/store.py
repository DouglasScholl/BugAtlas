"""SQLite migrations and transactional access to the independent session store."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .models import (
    Activity,
    ContextVersion,
    Finding,
    Header,
    Investigation,
    SessionExport,
)

APPLICATION_ID = 0x42534753  # BSGS
MIGRATIONS = (
    (
        """CREATE TABLE sessions (
            id TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK(revision >= 1),
            updated_at TEXT NOT NULL, document TEXT NOT NULL
        )""",
        """CREATE TABLE contexts (
            session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            revision INTEGER NOT NULL CHECK(revision >= 1), document TEXT NOT NULL,
            PRIMARY KEY (session_id, revision)
        )""",
        """CREATE TABLE investigations (
            session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            id TEXT NOT NULL, context_revision INTEGER NOT NULL, identity TEXT NOT NULL,
            document TEXT NOT NULL, PRIMARY KEY (session_id, id),
            FOREIGN KEY (session_id, context_revision) REFERENCES contexts(session_id, revision)
        )""",
        "CREATE INDEX investigation_identity ON investigations(session_id, identity)",
        """CREATE TABLE findings (
            session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            id TEXT NOT NULL, investigation_id TEXT NOT NULL, document TEXT NOT NULL,
            PRIMARY KEY (session_id, id),
            FOREIGN KEY (session_id, investigation_id) REFERENCES investigations(session_id, id)
        )""",
        """CREATE TABLE activities (
            session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            revision INTEGER NOT NULL, document TEXT NOT NULL,
            PRIMARY KEY (session_id, revision)
        )""",
        """CREATE TRIGGER immutable_activity BEFORE UPDATE ON activities
        BEGIN SELECT RAISE(ABORT, 'activity history is append-only'); END""",
        """CREATE TRIGGER immutable_context BEFORE UPDATE ON contexts
        BEGIN SELECT RAISE(ABORT, 'context history is append-only'); END""",
    ),
    (
        """CREATE TABLE requests (
            id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            digest TEXT NOT NULL, receipt TEXT NOT NULL
        )""",
    ),
)
SCHEMA_VERSION = len(MIGRATIONS)


class SessionError(ValueError):
    """A safe domain error suitable for a CLI or MCP client."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


def is_session_database(path: Path) -> bool:
    """Identify the durable store without executing SQL or modifying the file."""
    try:
        with path.open("rb") as stream:
            header = stream.read(72)
    except FileNotFoundError:
        return False
    return (
        header.startswith(b"SQLite format 3\0")
        and int.from_bytes(header[68:72], "big") == APPLICATION_ID
    )


def default_store() -> Path:
    base = os.environ.get("BUGATLAS_SESSION_STORE")
    if base:
        return Path(base)
    data = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
    parent = Path(data) if data else Path.home() / ".local" / "share"
    return parent / "bugatlas" / "sessions.sqlite3"


class SessionStore:
    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        except OSError as error:
            raise SessionError(
                "storage_error", "Check that the session directory is writable."
            ) from error
        try:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
        except OSError as error:
            raise SessionError(
                "storage_error", "Check that the session database can be created."
            ) from error
        with self.transaction(write=True) as db:
            identity = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if identity == 0:
                foreign_tables = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' LIMIT 1"
                ).fetchone()
                if foreign_tables or version:
                    raise SessionError(
                        "invalid_store",
                        "The file belongs to another SQLite application.",
                    )
                db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            elif identity != APPLICATION_ID or not 1 <= version <= SCHEMA_VERSION:
                raise SessionError(
                    "invalid_store", "The session database format is unsupported."
                )
            for revision, migration in enumerate(
                MIGRATIONS[version:], start=version + 1
            ):
                for statement in migration:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version = {revision}")

    @contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
            try:
                db.execute("PRAGMA foreign_keys = ON")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
                db.execute("COMMIT")
            finally:
                db.close()
        except sqlite3.OperationalError as error:
            if getattr(error, "sqlite_errorcode", 0) in {
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            }:
                raise SessionError(
                    "storage_busy", "Session storage is busy. Retry the same request."
                ) from error
            raise SessionError(
                "storage_error",
                "Check the configured session database and permissions.",
            ) from error
        except sqlite3.DatabaseError as error:
            raise SessionError(
                "storage_error",
                "Check database integrity or restore a verified backup.",
            ) from error


def get_header(db: sqlite3.Connection, session_id: str) -> Header:
    row = db.execute(
        "SELECT document FROM sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if row is None:
        raise SessionError("session_not_found", "Use an existing session identifier.")
    return Header.model_validate_json(row[0])


def load_session(db: sqlite3.Connection, session_id: str) -> SessionExport:
    return SessionExport(
        session=get_header(db, session_id),
        contexts=tuple(
            ContextVersion.model_validate_json(row[0])
            for row in db.execute(
                "SELECT document FROM contexts WHERE session_id = ? ORDER BY revision",
                (session_id,),
            )
        ),
        investigations=tuple(
            Investigation.model_validate_json(row[0])
            for row in db.execute(
                "SELECT document FROM investigations WHERE session_id = ? ORDER BY rowid",
                (session_id,),
            )
        ),
        findings=tuple(
            Finding.model_validate_json(row[0])
            for row in db.execute(
                "SELECT document FROM findings WHERE session_id = ? ORDER BY rowid",
                (session_id,),
            )
        ),
        activities=tuple(
            Activity.model_validate_json(row[0])
            for row in db.execute(
                "SELECT document FROM activities WHERE session_id = ? ORDER BY revision",
                (session_id,),
            )
        ),
    )


def insert_header(db: sqlite3.Connection, header: Header) -> None:
    db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?, ?)",
        (
            header.id,
            header.revision,
            header.updated_at.isoformat(),
            header.model_dump_json(),
        ),
    )


def insert_context(
    db: sqlite3.Connection, session_id: str, context: ContextVersion
) -> None:
    db.execute(
        "INSERT INTO contexts VALUES (?, ?, ?)",
        (session_id, context.revision, context.model_dump_json()),
    )


def insert_activity(
    db: sqlite3.Connection, session_id: str, activity: Activity
) -> None:
    db.execute(
        "INSERT INTO activities VALUES (?, ?, ?)",
        (session_id, activity.revision, activity.model_dump_json()),
    )


def insert_investigation(
    db: sqlite3.Connection, session_id: str, item: Investigation
) -> None:
    db.execute(
        "INSERT INTO investigations VALUES (?, ?, ?, ?, ?)",
        (
            session_id,
            item.id,
            item.context_revision,
            item.identity,
            item.model_dump_json(),
        ),
    )


def insert_finding(db: sqlite3.Connection, session_id: str, finding: Finding) -> None:
    db.execute(
        "INSERT INTO findings VALUES (?, ?, ?, ?)",
        (session_id, finding.id, finding.investigation_id, finding.model_dump_json()),
    )


def store_session(db: sqlite3.Connection, bundle: SessionExport) -> None:
    insert_header(db, bundle.session)
    for context in bundle.contexts:
        insert_context(db, bundle.session.id, context)
    for item in bundle.investigations:
        insert_investigation(db, bundle.session.id, item)
    for finding in bundle.findings:
        insert_finding(db, bundle.session.id, finding)
    for activity in bundle.activities:
        insert_activity(db, bundle.session.id, activity)
