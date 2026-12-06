from __future__ import annotations

import json
import shutil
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


def _copy_legacy_skill(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination)
    (destination / ".bugatlas-managed.json").unlink(missing_ok=True)


def test_legacy_skill_migration_requires_opt_in_and_previews_backup(
    tmp_path: Path, capsys
) -> None:
    destination = tmp_path / "skills"
    source_skill = skills_dir() / "exploratory-testing"
    target = destination / source_skill.name
    _copy_legacy_skill(source_skill, target)
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=True,
        migrate_legacy=False,
    )
    with pytest.raises(ValueError, match="--migrate-legacy --dry-run"):
        _manage_skills(args)

    args.migrate_legacy = True
    assert _manage_skills(args) == 0
    assert "migrate:" in capsys.readouterr().out
    assert target.is_dir()
    assert not list((tmp_path / "skills.bugatlas-backups").glob("*"))


def test_legacy_skill_migration_backs_up_customizations(tmp_path: Path) -> None:
    destination = tmp_path / "skills"
    source_skill = skills_dir() / "exploratory-testing"
    target = destination / source_skill.name
    _copy_legacy_skill(source_skill, target)
    (target / "SKILL.md").write_text(
        (target / "SKILL.md").read_text(encoding="utf-8") + "\n<!-- local change -->\n",
        encoding="utf-8",
    )
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
        migrate_legacy=True,
    )

    assert _manage_skills(args) == 0
    backups = list((tmp_path / "skills.bugatlas-backups").glob("*/exploratory-testing"))
    assert len(backups) == 1
    assert "<!-- local change -->" in (backups[0] / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert (target / ".bugatlas-managed.json").is_file()


def test_legacy_migration_restores_backup_after_install_failure(
    monkeypatch, tmp_path: Path
) -> None:
    destination = tmp_path / "skills"
    source_skill = skills_dir() / "exploratory-testing"
    target = destination / source_skill.name
    _copy_legacy_skill(source_skill, target)
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
        migrate_legacy=True,
    )

    def fail_install(*_args, **_kwargs):
        raise OSError("simulated write failure")

    monkeypatch.setattr(skills_cli, "_install_skill_operations", fail_install)
    with pytest.raises(OSError, match="existing skill directories were restored"):
        _manage_skills(args)
    assert (target / "SKILL.md").read_text(encoding="utf-8") == (
        source_skill / "SKILL.md"
    ).read_text(encoding="utf-8")
    assert not (target / ".bugatlas-managed.json").exists()


def test_legacy_migration_restores_files_when_managed_manifest_files_are_null(
    monkeypatch, tmp_path: Path
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    for name in ("bug-discovery", "bug-investigation"):
        shutil.copytree(skills_dir() / name, source / name)
    monkeypatch.setattr(skills_cli, "skills_dir", lambda: source)

    destination = tmp_path / "skills"
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
        migrate_legacy=False,
    )
    assert _manage_skills(args) == 0

    legacy = destination / "bug-discovery"
    legacy_files = {
        path.relative_to(legacy): path.read_bytes()
        for path in legacy.rglob("*")
        if path.is_file() and path.name != ".bugatlas-managed.json"
    }
    (legacy / ".bugatlas-managed.json").unlink()
    managed_manifest = destination / "bug-investigation" / ".bugatlas-managed.json"
    metadata = json.loads(managed_manifest.read_text(encoding="utf-8"))
    metadata["files"] = None
    managed_manifest.write_text(json.dumps(metadata), encoding="utf-8")

    args.migrate_legacy = True
    with pytest.raises(OSError, match="existing skill directories were restored"):
        _manage_skills(args)

    assert {
        path.relative_to(legacy): path.read_bytes()
        for path in legacy.rglob("*")
        if path.is_file() and path.name != ".bugatlas-managed.json"
    } == legacy_files
    assert not (legacy / ".bugatlas-managed.json").exists()


def test_ambiguous_or_unrelated_skill_is_never_migrated(tmp_path: Path) -> None:
    destination = tmp_path / "skills"
    source_skill = skills_dir() / "exploratory-testing"
    target = destination / source_skill.name
    _copy_legacy_skill(source_skill, target)
    (target / "user-owned.md").write_text("unrecognized extra file", encoding="utf-8")
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
        migrate_legacy=True,
    )

    with pytest.raises(ValueError, match="unrelated or uncertain"):
        _manage_skills(args)
    assert (target / "user-owned.md").is_file()
    assert not list((tmp_path / "skills.bugatlas-backups").glob("*"))


def test_codex_destination_default_and_non_codex_requires_override(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    home = tmp_path / "Home Ω"
    monkeypatch.setattr(Path, "home", lambda: home)
    args = Namespace(
        action="install",
        client="codex",
        destination=None,
        dry_run=True,
        migrate_legacy=False,
    )
    assert _manage_skills(args) == 0
    assert str(home / ".agents" / "skills") in capsys.readouterr().out
    args.client = "cursor"
    with pytest.raises(ValueError, match="destination is required"):
        _manage_skills(args)


def test_explicit_skill_destination_is_preserved(tmp_path: Path, capsys) -> None:
    destination = tmp_path / "explicit skills Ω"
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=True,
        migrate_legacy=False,
    )
    assert _manage_skills(args) == 0
    assert str(destination) in capsys.readouterr().out
    assert not destination.exists()


def test_managed_skill_upgrade_preserves_local_edits(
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
    skill = destination / "exploratory-testing"
    local_edit = skill / "SKILL.md"
    local_edit.write_text(
        local_edit.read_text(encoding="utf-8") + "\nlocal edit\n", encoding="utf-8"
    )
    local_file = skill / "local-notes.md"
    local_file.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(skills_cli, "_package_version", lambda: "0.2.0")

    assert _manage_skills(args) == 0
    assert local_edit.read_text(encoding="utf-8").endswith("local edit\n")
    assert local_file.read_text(encoding="utf-8") == "keep"
    manifest = (skill / ".bugatlas-managed.json").read_text(encoding="utf-8")
    assert '"version": "0.2.0"' in manifest


def test_legacy_backup_failure_does_not_change_skill(
    monkeypatch, tmp_path: Path
) -> None:
    destination = tmp_path / "skills"
    source_skill = skills_dir() / "exploratory-testing"
    target = destination / source_skill.name
    _copy_legacy_skill(source_skill, target)
    before = (target / "SKILL.md").read_bytes()
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
        migrate_legacy=True,
    )

    def fail_backup(*_args, **_kwargs):
        raise PermissionError("backup denied")

    monkeypatch.setattr(skills_cli.shutil, "copytree", fail_backup)
    with pytest.raises(OSError, match="no skill directories were changed"):
        _manage_skills(args)
    assert (target / "SKILL.md").read_bytes() == before


def test_locked_skill_diagnostic_is_actionable() -> None:
    error = PermissionError(13, "Permission denied", "exploratory-testing/SKILL.md")
    message = skills_cli._management_error("install", error)
    assert "Close the agent host" in message
    assert "earlier operations may have applied" in message
    assert "exploratory-testing/SKILL.md" not in message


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

    with pytest.raises(ValueError, match="managed skill containing a symlink"):
        _manage_skills(args)
    assert external.read_bytes() == original
    assert installed.is_symlink()


def test_failed_partial_fresh_install_removes_new_skill_directories(
    monkeypatch, tmp_path: Path
) -> None:
    destination = tmp_path / "skills"
    args = Namespace(
        action="install",
        client="codex",
        destination=destination,
        dry_run=False,
    )

    def fail_after_partial_write(source, _destination, operations, *_args):
        target = next(path for action, path in operations if action == "install")
        target.mkdir(parents=True)
        (target / "partial.txt").write_text("partial", encoding="utf-8")
        raise OSError("simulated write failure")

    monkeypatch.setattr(
        skills_cli, "_install_skill_operations", fail_after_partial_write
    )
    with pytest.raises(OSError, match="incomplete new skill directories were removed"):
        _manage_skills(args)
    assert not [path for path in destination.iterdir() if path.is_dir()]
