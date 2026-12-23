"""SQLite migrations and transactional access to the independent session store."""

import json
import os
import sqlite3
import sys
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from pydantic import ValidationError

from ..paths import writable_dir
from .models import (
    Activity,
    ContextVersion,
    Finding,
    Header,
    Investigation,
    SessionExport,
    StoredObservation,
    StoredRelationship,
)

ROUTINE3_ID = 0x42533353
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
    (
        """CREATE TABLE observations (
            session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            id TEXT NOT NULL, fingerprint TEXT NOT NULL,
            created_revision INTEGER NOT NULL CHECK(created_revision >= 1),
            updated_revision INTEGER NOT NULL CHECK(updated_revision >= created_revision),
            document TEXT NOT NULL, PRIMARY KEY(session_id, id),
            UNIQUE(session_id, fingerprint)
        )""",
        """CREATE TABLE relationships (
            session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            id TEXT NOT NULL, fingerprint TEXT NOT NULL,
            created_revision INTEGER NOT NULL CHECK(created_revision >= 1),
            updated_revision INTEGER NOT NULL CHECK(updated_revision >= created_revision),
            document TEXT NOT NULL, PRIMARY KEY(session_id, id),
            UNIQUE(session_id, fingerprint)
        )""",
        """CREATE TABLE relationship_observations (
            session_id TEXT NOT NULL, relationship_id TEXT NOT NULL,
            observation_id TEXT NOT NULL,
            PRIMARY KEY(session_id, relationship_id, observation_id),
            FOREIGN KEY(session_id, relationship_id)
                REFERENCES relationships(session_id, id) ON DELETE CASCADE,
            FOREIGN KEY(session_id, observation_id)
                REFERENCES observations(session_id, id) ON DELETE CASCADE
        )""",
        "CREATE INDEX observation_fingerprint ON observations(session_id, fingerprint)",
        "CREATE INDEX relationship_fingerprint ON relationships(session_id, fingerprint)",
    ),
)
SCHEMA_VERSION = len(MIGRATIONS)


class SessionError(ValueError):
    """A safe domain error suitable for a CLI or MCP client."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        expected_revision: int | None = None,
        current_revision: int | None = None,
        state_changed: bool | None = None,
        field: str | None = None,
        valid_references: tuple[str, ...] = (),
        pending: tuple[str, ...] = (),
        missing: tuple[tuple[str, tuple[int, ...]], ...] = (),
        conflicts: tuple[tuple[str, tuple[int, ...]], ...] = (),
    ) -> None:
        # Gaps of a refused batch: field or conflict, then item indexes.
        self.missing = missing
        self.conflicts = conflicts
        self.field = field
        # Short refs of rejected results kept pending, for a later ``corrects``.
        self.pending = pending
        # Bounded recovery hints drawn only from the persisted authorized scope.
        self.valid_references = valid_references
        self.code = code
        self.expected_revision = expected_revision
        self.current_revision = current_revision
        self.state_changed = state_changed
        super().__init__(message)


def is_session_database(path: Path) -> bool:
    return has_database_id(path, APPLICATION_ID, ROUTINE3_ID)


def has_database_id(path: Path, *ids: int) -> bool:
    """Identify the durable store without executing SQL or modifying the file."""
    try:
        with path.open("rb") as stream:
            header = stream.read(72)
    except FileNotFoundError:
        return False
    return (
        header.startswith(b"SQLite format 3\0")
        and int.from_bytes(header[68:72], "big") in ids
    )


def default_store() -> Path:
    base = os.environ.get("BUGATLAS_SESSION_STORE")
    if base:
        return Path(base).expanduser()
    destination = writable_dir("data") / "sessions.sqlite3"
    if sys.platform == "darwin":
        _migrate_legacy_macos_store(destination)
    return destination


def routine3_store() -> Path:
    """Default session database of the routine-3 profile."""
    return writable_dir("data") / "routine-3" / "sessions.sqlite3"


def _migrate_legacy_macos_store(destination: Path) -> None:
    """Copy the prior nonstandard macOS store once, retaining the original as backup."""
    old_base = (
        os.environ.get("LOCALAPPDATA")
        or os.environ.get("XDG_DATA_HOME")
        or str(Path.home() / ".local" / "share")
    )
    legacy = Path(old_base).expanduser() / "bugatlas" / "sessions.sqlite3"
    if legacy.resolve() == destination.resolve() or not legacy.is_file():
        return
    marker = destination.with_name("sessions.sqlite3.migration.json")
    expected = {"migrated_from": str(legacy.resolve()), "method": "sqlite-backup-copy"}
    marker_valid = False
    if marker.exists():
        try:
            marker_valid = json.loads(marker.read_text(encoding="utf-8")) == expected
        except (OSError, ValueError):
            marker_valid = False
        if not marker_valid:
            raise SessionError(
                "migration_conflict",
                "A session migration marker exists but does not match the legacy database. Preserve the files and review the paths.",
            )
    if destination.exists():
        if marker_valid:
            return
        raise SessionError(
            "migration_conflict",
            "Both the current and legacy session databases exist. Back them up and choose a session database with BUGATLAS_SESSION_STORE.",
        )
    if not is_session_database(legacy):
        return

    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=".bugatlas-session-migration-",
            suffix=".sqlite3",
            dir=destination.parent,
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
        with (
            closing(sqlite3.connect(legacy)) as source,
            closing(sqlite3.connect(temporary)) as target,
        ):
            source.backup(target)
            if (
                target.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
                or target.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            ):
                raise SessionError(
                    "invalid_store",
                    "The legacy session database failed integrity checks.",
                )
        os.link(temporary, destination)
        if not marker_valid:
            with marker.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(expected, indent=2) + "\n")
    except FileExistsError as error:
        raise SessionError(
            "migration_conflict",
            "The new session database appeared during migration. Verify both files before continuing.",
        ) from error
    except (OSError, sqlite3.DatabaseError) as error:
        raise SessionError(
            "migration_failed",
            "The previous session database was preserved, but could not be copied. Check directory permissions and use BUGATLAS_SESSION_STORE to choose a database.",
        ) from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def compact(path: Path) -> None:
    try:
        with closing(sqlite3.connect(path, timeout=5.0, isolation_level=None)) as db:
            db.execute("PRAGMA secure_delete = ON")
            db.execute("VACUUM")
    except sqlite3.DatabaseError as error:
        raise SessionError(
            "compaction_failed",
            f"The rows were deleted, but {path.name} could not be rewritten and may keep "
            "traces of them until a later deletion rewrites it. Close BugAtlas and check "
            "free disk space.",
        ) from error


class SessionStore:
    def __init__(self, path: Path, *, routine3: bool = False) -> None:
        self.application_id = ROUTINE3_ID if routine3 else APPLICATION_ID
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
        with self.transaction(write=True, initializing=True) as db:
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
                db.execute(f"PRAGMA application_id = {self.application_id}")
            elif identity != self.application_id or not 1 <= version <= SCHEMA_VERSION:
                raise SessionError(
                    "invalid_store", "The session database format is unsupported."
                )
            for revision, migration in enumerate(
                MIGRATIONS[version:], start=version + 1
            ):
                for statement in migration:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version = {revision}")

    def compact(self) -> None:
        """Rewrite the file so that deleted or replaced text leaves no copy in it."""
        compact(self.path)

    @contextmanager
    def transaction(
        self, *, write: bool = False, initializing: bool = False
    ) -> Iterator[sqlite3.Connection]:
        try:
            db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
            try:
                db.execute("PRAGMA foreign_keys = ON")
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
    try:
        header = Header.model_validate_json(row[0])
        routine3 = db.execute("PRAGMA application_id").fetchone()[0] == ROUTINE3_ID
        if routine3 != bool(header.planning_contract):
            raise SessionError(
                "invalid_session_data",
                "Open this session with its original contract and store.",
            )
        return header
    except ValidationError as error:
        if any(
            "Authorization manifest content" in str(issue.get("msg", ""))
            for issue in error.errors(include_input=False)
        ):
            raise SessionError(
                "authorization_provenance_altered",
                "The stored authorization manifest does not match its scope. Restore a verified session copy and resolve the mismatch before continuing.",
            ) from None
        raise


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
        observations=tuple(
            StoredObservation(
                id=row[0],
                fingerprint=row[1],
                created_revision=row[2],
                updated_revision=row[3],
                document=json.loads(row[4]),
            )
            for row in db.execute(
                "SELECT id, fingerprint, created_revision, updated_revision, document FROM observations WHERE session_id = ? ORDER BY created_revision, id",
                (session_id,),
            )
        ),
        relationships=tuple(
            StoredRelationship(
                id=row[0],
                fingerprint=row[1],
                created_revision=row[2],
                updated_revision=row[3],
                document=json.loads(row[4]),
                observation_ids=tuple(
                    link[0]
                    for link in db.execute(
                        "SELECT observation_id FROM relationship_observations WHERE session_id = ? AND relationship_id = ? ORDER BY observation_id",
                        (session_id, row[0]),
                    )
                ),
            )
            for row in db.execute(
                "SELECT id, fingerprint, created_revision, updated_revision, document FROM relationships WHERE session_id = ? ORDER BY created_revision, id",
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
    for observation_data in bundle.observations:
        db.execute(
            "INSERT INTO observations VALUES (?, ?, ?, ?, ?, ?)",
            (
                bundle.session.id,
                observation_data.id,
                observation_data.fingerprint,
                observation_data.created_revision,
                observation_data.updated_revision,
                json.dumps(
                    observation_data.document, sort_keys=True, ensure_ascii=False
                ),
            ),
        )
    for relationship_data in bundle.relationships:
        db.execute(
            "INSERT INTO relationships VALUES (?, ?, ?, ?, ?, ?)",
            (
                bundle.session.id,
                relationship_data.id,
                relationship_data.fingerprint,
                relationship_data.created_revision,
                relationship_data.updated_revision,
                json.dumps(
                    relationship_data.document, sort_keys=True, ensure_ascii=False
                ),
            ),
        )
        for observation_id in relationship_data.observation_ids:
            db.execute(
                "INSERT INTO relationship_observations VALUES (?, ?, ?)",
                (bundle.session.id, relationship_data.id, observation_id),
            )
