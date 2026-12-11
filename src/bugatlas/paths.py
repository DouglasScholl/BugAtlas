"""Package resources and writable application directories."""

from __future__ import annotations

import os
import sys
from importlib.resources import files
from pathlib import Path


def knowledge_dir() -> Path:
    """Return the read-only, bundled knowledge catalog directory."""
    override = os.environ.get("BUGATLAS_ROOT") or os.environ.get("BUGATLAS_ROOT_DIR")
    if override:
        return Path(override).expanduser()
    return Path(str(files("bugatlas").joinpath("resources", "knowledge")))


def skills_dir() -> Path:
    """Return the bundled Agent Skills suite directory."""
    override = os.environ.get("BUGATLAS_SKILLS_DIR")
    if override:
        return Path(override).expanduser()
    return Path(str(files("bugatlas").joinpath("resources", "skills")))


def skills_evaluation_fixtures() -> Path:
    """Return the small built-in skill fixture suite used by CLI evaluation commands."""
    return Path(
        str(
            files("bugatlas").joinpath(
                "resources", "evaluation", "skills", "scenarios.json"
            )
        )
    )


def _platform_base(kind: str) -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        root = Path(base) / "BugAtlas"
        return root if kind == "data" else root / kind
    if sys.platform == "darwin":
        if kind == "cache":
            return Path.home() / "Library" / "Caches" / "BugAtlas"
        root = Path.home() / "Library" / "Application Support" / "BugAtlas"
        return root if kind == "data" else root / kind
    if kind == "cache":
        return (
            Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "bugatlas"
        )
    if kind == "config":
        return (
            Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
            / "bugatlas"
        )
    root = (
        Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
        / "bugatlas"
    )
    return root if kind == "data" else root / kind


def writable_dir(kind: str) -> Path:
    """Return an explicitly overridden or platform-appropriate writable directory."""
    if kind not in {"config", "data", "cache", "logs", "skills"}:
        raise ValueError(f"unsupported BugAtlas directory: {kind}")
    override = os.environ.get(f"BUGATLAS_{kind.upper()}_DIR")
    if override:
        return Path(override).expanduser()
    return _platform_base(kind)


def ensure_writable_dir(kind: str) -> Path:
    path = writable_dir(kind)
    path.mkdir(parents=True, exist_ok=True)
    return path


def installed_source_revision() -> str | None:
    """Return the committed source revision recorded at build time, if any."""
    import json

    try:
        build = json.loads(
            files("bugatlas").joinpath("_build.json").read_text(encoding="utf-8")
        )
    except (FileNotFoundError, ValueError, OSError):
        return None
    commit = build.get("source_commit") if isinstance(build, dict) else None
    return commit if isinstance(commit, str) and commit else None
