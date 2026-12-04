from __future__ import annotations

from argparse import Namespace
from pathlib import Path

import pytest

from bugatlas import skills_cli
from bugatlas.paths import knowledge_dir, skills_dir, writable_dir
from bugatlas.sessions.store import (
    SessionError,
    SessionStore,
    _migrate_legacy_macos_store,
    default_store,
)
from bugatlas.skills_cli import _manage_skills


def test_bundled_resources_are_not_repository_relative() -> None:
    assert (knowledge_dir() / "taxonomy" / "vocabulary.yaml").is_file()
    assert (knowledge_dir() / "rules").is_dir()
    assert (skills_dir() / "exploratory-testing" / "SKILL.md").is_file()


def test_platform_storage_overrides_are_explicit(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("BUGATLAS_DATA_DIR", str(tmp_path / "Data Folder Ω"))
    assert writable_dir("data") == tmp_path / "Data Folder Ω"


def test_default_session_store_uses_data_directory(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("BUGATLAS_DATA_DIR", str(tmp_path / "Data Folder Ω"))
    monkeypatch.delenv("BUGATLAS_SESSION_STORE", raising=False)
    assert default_store() == tmp_path / "Data Folder Ω" / "sessions.sqlite3"


def test_legacy_macos_store_is_copied_and_retained(monkeypatch, tmp_path: Path) -> None:
    home = tmp_path / "Old Home"
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    legacy = home / ".local" / "share" / "bugatlas" / "sessions.sqlite3"
    SessionStore(legacy)
    destination = (
        home / "Library" / "Application Support" / "BugAtlas" / "sessions.sqlite3"
    )

    _migrate_legacy_macos_store(destination)
    SessionStore(destination)
    assert legacy.is_file()
    assert destination.is_file()
    assert destination.with_name("sessions.sqlite3.migration.json").is_file()


def test_legacy_store_conflict_refuses_to_overwrite(
    monkeypatch, tmp_path: Path
) -> None:
    home = tmp_path / "Home"
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    legacy = home / ".local" / "share" / "bugatlas" / "sessions.sqlite3"
    destination = (
        home / "Library" / "Application Support" / "BugAtlas" / "sessions.sqlite3"
    )
    SessionStore(legacy)
    SessionStore(destination)

    with pytest.raises(SessionError, match="Both the current and legacy"):
        _migrate_legacy_macos_store(destination)
    assert legacy.is_file()
    assert destination.is_file()


def test_skill_install_removal_preserves_unmanaged_and_changed_files(
    tmp_path: Path,
) -> None:
    destination = tmp_path / "skills with spaces Ω"
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
    )
    assert _manage_skills(args) == 0
    skill = destination / "exploratory-testing"
    assert (skill / "references" / "workflow.md").is_file()
    (skill / "local-notes.md").write_text("keep this", encoding="utf-8")
    managed_file = skill / "SKILL.md"
    managed_file.write_text("local edit", encoding="utf-8")

    args.action = "uninstall"
    assert _manage_skills(args) == 0
    assert (skill / "local-notes.md").read_text(encoding="utf-8") == "keep this"
    assert managed_file.read_text(encoding="utf-8") == "local edit"
    assert not (skill / ".bugatlas-managed.json").exists()


def test_skill_install_dry_run_does_not_write(tmp_path: Path) -> None:
    destination = tmp_path / "not installed"
    args = Namespace(
        action="install",
        client="cursor",
        destination=destination,
        dry_run=True,
    )
    assert _manage_skills(args) == 0
    assert not destination.exists()


def test_skill_update_refuses_symlinked_managed_file(
    monkeypatch, tmp_path: Path
) -> None:
    destination = tmp_path / "skills"
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
    )
    assert _manage_skills(args) == 0
    installed = destination / "exploratory-testing" / "SKILL.md"
    original = installed.read_bytes()
    external = tmp_path / "unrelated user file.md"
    external.write_bytes(original)
    installed.unlink()
    try:
        installed.symlink_to(external)
    except (NotImplementedError, OSError) as error:
        pytest.skip(f"filesystem symlinks are unavailable: {error}")
    monkeypatch.setattr(skills_cli, "_package_version", lambda: "0.2.0")

    with pytest.raises(ValueError, match="skill-file symlink"):
        _manage_skills(args)
    assert external.read_bytes() == original
