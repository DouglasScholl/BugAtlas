"""Readiness checks for local BugAtlas installations."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files

from .knowledge import CatalogValidationError, load_catalog
from .knowledge.rules import validate_combination_rules
from .mcp_server import ServerConfig
from .paths import ensure_writable_dir, knowledge_dir, skills_dir
from .retrieval import Retrieval
from .retrieval_index import IndexError as RetrievalIndexError
from .sessions.store import SessionStore, default_store
from .skills import validate_skills


def run_doctor(output_format: str = "text", scope: str = "all") -> int:
    checks: list[dict[str, str]] = []

    def record(name: str, state: str, detail: str) -> None:
        checks.append({"check": name, "status": state, "detail": detail})

    try:
        installed_version = version("bugatlas")
    except PackageNotFoundError:
        installed_version = "source checkout"
    record("version", "ok", installed_version)
    build_resource = files("bugatlas").joinpath("_build.json")
    try:
        build = json.loads(build_resource.read_text(encoding="utf-8"))
        if not isinstance(build, dict) or not isinstance(
            build.get("source_commit"), str
        ):
            raise TypeError("Invalid source metadata")
        record(
            "source_revision",
            "ok" if build.get("version") == installed_version else "error",
            build["source_commit"],
        )
    except FileNotFoundError:
        record(
            "source_revision",
            "optional",
            "No committed-revision metadata in this build.",
        )
    except (KeyError, TypeError, ValueError):
        record(
            "source_revision",
            "error",
            "Installed source-revision metadata is malformed.",
        )
    compatible = sys.version_info >= (3, 12)
    record(
        "python",
        "ok" if compatible else "error",
        f"{sys.version.split()[0]} (requires >=3.12)",
    )

    for module in ("markdown_it", "mcp", "pydantic", "yaml"):
        available = importlib.util.find_spec(module) is not None
        record(
            f"dependency:{module}",
            "ok" if available else "error",
            "installed"
            if available
            else "Install BugAtlas with its runtime dependencies: python -m pip install bugatlas",
        )

    try:
        values: dict[str, str | int] = {}
        for name in ServerConfig.model_fields:
            value = os.environ.get(f"BUGATLAS_{name.upper()}")
            if value is not None:
                values[name] = (
                    int(value)
                    if name in {"default_limit", "max_limit", "max_context_bytes"}
                    else value
                )
        ServerConfig.model_validate(values)
        record(
            "configuration", "ok", "recognized BugAtlas environment settings are valid"
        )
    except (ValueError, TypeError):
        record(
            "configuration",
            "error",
            "Check BUGATLAS_* settings and documented value ranges",
        )

    root = knowledge_dir()
    try:
        catalog = load_catalog(root)
        validate_combination_rules(root, catalog)
        record(
            "knowledge",
            "ok",
            f"{len(catalog.patterns)} patterns, {len(catalog.heuristics)} heuristics; catalog and rules valid",
        )
    except (CatalogValidationError, OSError, ValueError) as error:
        record(
            "knowledge",
            "error",
            f"{error}; reinstall BugAtlas or set BUGATLAS_ROOT_DIR to a valid catalog",
        )

    skill_check = validate_skills(skills_dir())
    record(
        "skills",
        "ok" if not skill_check.issues else "error",
        f"{skill_check.count} bundled skills available"
        if not skill_check.issues
        else f"{len(skill_check.issues)} skill asset issue(s); reinstall BugAtlas",
    )

    try:
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE VIRTUAL TABLE fts_probe USING fts5(text)")
        record("sqlite_fts5", "ok", sqlite3.sqlite_version)
    except sqlite3.DatabaseError:
        record("sqlite_fts5", "error", "SQLite was built without FTS5 support")

    try:
        retrieval = Retrieval(root)
        status = retrieval.get_index_status()
        if status.state != "valid":
            status = retrieval.build_index()
        record(
            "index",
            "ok" if status.state == "valid" else "error",
            f"{status.state}: {status.path}",
        )
    except (OSError, ValueError, RetrievalIndexError, sqlite3.DatabaseError) as error:
        record(
            "index",
            "error",
            f"{type(error).__name__}; reinstall BugAtlas or check the cache directory",
        )

    try:
        path = default_store()
        store = SessionStore(path)
        with sqlite3.connect(path) as db:
            schema_version = db.execute("PRAGMA user_version").fetchone()[0]
        del store
        record("session_database", "ok", f"schema {schema_version}; {path}")
    except (OSError, ValueError, sqlite3.DatabaseError) as error:
        record(
            "session_database",
            "error",
            f"{type(error).__name__}; check BUGATLAS_SESSION_STORE and data directory permissions",
        )

    for kind in ("config", "data", "cache", "logs"):
        try:
            directory = ensure_writable_dir(kind)
            with tempfile.NamedTemporaryFile(
                dir=directory, prefix=".bugatlas-doctor-", delete=True
            ):
                pass
            record(f"directory:{kind}", "ok", str(directory))
        except OSError:
            record(
                f"directory:{kind}",
                "error",
                f"Cannot write to the configured {kind} directory; check its permissions or BUGATLAS_{kind.upper()}_DIR",
            )

    if shutil.which("npx"):
        record(
            "playwright_mcp",
            "optional",
            "npx is available; Playwright MCP is separate and was not started",
        )
    else:
        record(
            "playwright_mcp",
            "optional",
            "npx is not installed; Playwright MCP is optional",
        )
    if scope == "all":
        from .installation.health import installation_checks

        installation_checks(record)
    probe = next((item for item in checks if item["check"] == "mcp_stdio"), None)
    result = {
        "ok": all(item["status"] in {"ok", "optional"} for item in checks),
        "checks": checks,
        "process": "cli",
        "mcp_server_health": (
            "passed"
            if probe and probe["status"] == "ok"
            else "failed"
            if probe and probe["status"] == "error"
            else "unverified"
        ),
        "client_connectivity": "unverified",
    }
    if output_format == "json":
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(f"BugAtlas doctor: {'passed' if result['ok'] else 'issues found'}")
        print("Checks apply to this CLI process and its configured MCP server.")
        for item in checks:
            print(f"[{item['status'].upper()}] {item['check']}: {item['detail']}")
        print(
            "[UNVERIFIED] client_discovery: open your AI client, confirm the BugAtlas "
            "tools are listed and start a session; this command cannot observe the client."
        )
    return 0 if result["ok"] else 1
