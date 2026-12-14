"""Build and inspect the disposable SQLite search database."""

import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from .context import ALIASES, Facets, Kind
from .knowledge import Catalog
from .knowledge.models import DefectPattern, Heuristic
from .sessions import offers
from .sessions.store import has_database_id, is_session_database

FORMAT = "1"
Entry = DefectPattern | Heuristic


class IndexError(RuntimeError):
    """An index could not be built or read."""


@dataclass(frozen=True)
class IndexStatus:
    state: Literal["missing", "valid", "stale", "incompatible", "corrupt"]
    path: Path
    reason: str
    entry_count: int = 0


def fingerprint(catalog: Catalog) -> str:
    payload = {
        "taxonomy": catalog.taxonomy.model_dump(mode="json"),
        "entries": [
            item.model_dump(mode="json")
            for item in (*catalog.patterns, *catalog.heuristics)
        ],
        "aliases": ALIASES,
        "format": FORMAT,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def facets(entry: Entry) -> Facets:
    if isinstance(entry, DefectPattern):
        app = entry.applicability
        return {
            "components": tuple(app.components),
            "operations": tuple(app.operations),
            "conditions": tuple(app.conditions),
            "domains": tuple(app.domains),
            "categories": (entry.category, *entry.secondary_categories),
            "tags": tuple(entry.tags),
        }
    return {
        "components": tuple(entry.components),
        "operations": tuple(entry.operations),
        "categories": tuple(entry.compatible_categories),
    }


def connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _text(entry: Entry, dimensions: Facets) -> str:
    terms = [
        value.replace("_", " ") for values in dimensions.values() for value in values
    ]
    for dimension, values in dimensions.items():
        terms.extend(
            alias.replace("_", " ")
            for alias, target in ALIASES.get(dimension, {}).items()
            if target in values
        )
    if isinstance(entry, DefectPattern):
        terms.extend(
            (
                entry.failure_mechanism,
                *entry.signals,
                *entry.hypotheses,
                *entry.applicability.applies_when,
            )
        )
    else:
        terms.extend(
            (
                entry.reasoning_principle,
                *entry.applicability,
                *entry.exploration_questions,
            )
        )
    return " ".join(terms)


def inspect_index(path: Path, catalog: Catalog) -> IndexStatus:
    if not path.exists():
        return IndexStatus("missing", path, "Run bugatlas index build.")
    try:
        with closing(connect(path)) as db:
            meta = dict(db.execute("SELECT key, value FROM metadata"))
            if (
                meta["format"] != FORMAT
                or meta["schema"] != catalog.taxonomy.schema_version
            ):
                return IndexStatus(
                    "incompatible",
                    path,
                    "Index format or schema changed. Rebuild the index.",
                )
            if meta["fingerprint"] != fingerprint(catalog):
                return IndexStatus(
                    "stale",
                    path,
                    "Catalog or index configuration changed. Rebuild the index.",
                )
            indexes = db.execute("PRAGMA quick_check").fetchall()
            counts = db.execute(
                "SELECT (SELECT count(*) FROM entries), (SELECT count(*) FROM search)"
            ).fetchone()
            db.execute(
                "SELECT rowid FROM search WHERE search MATCH ? LIMIT 1", ('"probe"',)
            ).fetchall()
            expected = len(catalog.patterns) + len(catalog.heuristics)
            ids = {row[0] for row in db.execute("SELECT id FROM entries")}
            expected_ids = {item.id for item in catalog.patterns} | {
                item.id for item in catalog.heuristics
            }
            if (
                indexes != [("ok",)]
                or counts != (expected, expected)
                or ids != expected_ids
                or db.execute("PRAGMA foreign_key_check").fetchone()
            ):
                return IndexStatus(
                    "corrupt", path, "Index integrity check failed. Rebuild the index."
                )
            return IndexStatus("valid", path, "Index matches the catalog.", expected)
    except (sqlite3.Error, KeyError, OSError) as error:
        return IndexStatus(
            "corrupt", path, f"Cannot read index: {error}. Rebuild the index."
        )


def _guard_index_path(path: Path) -> None:
    if is_session_database(path):
        raise IndexError(
            "Choose a knowledge index path separate from the session database."
        )
    if has_database_id(path, offers.APPLICATION_ID, offers.ROUTINE3_ID):
        raise IndexError(
            "Choose a knowledge index path separate from the offer database."
        )


def make_index(path: Path, catalog: Catalog) -> IndexStatus:
    temp: Path | None = None
    try:
        _guard_index_path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
        db = sqlite3.connect(temp)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript("""
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE entries (id TEXT PRIMARY KEY, kind TEXT NOT NULL);
                CREATE TABLE facets (id TEXT REFERENCES entries, dimension TEXT, value TEXT,
                                     PRIMARY KEY (id, dimension, value));
                CREATE INDEX facet_lookup ON facets (dimension, value, id);
                CREATE TABLE relations (source TEXT REFERENCES entries, target TEXT REFERENCES entries,
                                        PRIMARY KEY (source, target));
                CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED, name, description, terms,
                                                      tokenize='unicode61');
            """)
            records: tuple[tuple[Kind, tuple[Entry, ...]], ...] = (
                ("pattern", catalog.patterns),
                ("heuristic", catalog.heuristics),
            )
            with db:
                for kind, entries in records:
                    for entry in entries:
                        values = facets(entry)
                        db.execute(
                            "INSERT INTO entries VALUES (?, ?)", (entry.id, kind)
                        )
                        db.executemany(
                            "INSERT INTO facets VALUES (?, ?, ?)",
                            (
                                (entry.id, dimension, value)
                                for dimension, terms in values.items()
                                for value in terms
                            ),
                        )
                        db.execute(
                            "INSERT INTO search VALUES (?, ?, ?, ?)",
                            (
                                entry.id,
                                entry.name,
                                entry.description,
                                _text(entry, values),
                            ),
                        )
                db.executemany(
                    "INSERT INTO relations VALUES (?, ?)",
                    (
                        (entry.id, target)
                        for entry in catalog.patterns
                        for target in (
                            *entry.related_patterns,
                            *entry.related_heuristics,
                        )
                    ),
                )
                db.executemany(
                    "INSERT INTO metadata VALUES (?, ?)",
                    (
                        ("format", FORMAT),
                        ("schema", catalog.taxonomy.schema_version),
                        ("fingerprint", fingerprint(catalog)),
                        ("created_at", datetime.now(UTC).isoformat()),
                    ),
                )
                db.execute("INSERT INTO search(search) VALUES ('integrity-check')")
        finally:
            db.close()
        status = inspect_index(temp, catalog)
        if status.state != "valid":
            raise IndexError(status.reason)
        _guard_index_path(path)
        os.replace(temp, path)
        return IndexStatus("valid", path, status.reason, status.entry_count)
    except (sqlite3.Error, OSError) as error:
        if "no such module: fts5" in str(error).lower():
            raise IndexError(
                "SQLite FTS5 unavailable. Install Python with an FTS5-enabled SQLite."
            ) from error
        raise IndexError(f"Index build failed: {error}") from error
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
