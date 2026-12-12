"""Profile-aware Skill installation, ownership verification and rollback."""

import json
import shutil
from pathlib import Path

import pytest

from bugatlas import skills_cli
from bugatlas.cli import main
from bugatlas.paths import skills_dir
from bugatlas.skills import LEGACY_SKILLS, PROFILES, ROUTINE_SKILLS

MARKER = ".bugatlas-managed.json"


def run(destination: Path, *extra: str) -> int:
    return main(
        [
            "skills",
            "install",
            "--client",
            "generic",
            "--destination",
            str(destination),
            *extra,
        ]
    )


def names(path: Path) -> set[str]:
    return {p.name for p in path.iterdir() if p.is_dir()} if path.exists() else set()


def test_profiles_partition_the_packaged_skills() -> None:
    assert set(LEGACY_SKILLS).isdisjoint(ROUTINE_SKILLS)
    packaged = {p.name for p in skills_dir().iterdir() if p.is_dir()}
    assert packaged == set(LEGACY_SKILLS) | set(ROUTINE_SKILLS)
    assert set(PROFILES) == {"legacy", "routine"}


def test_default_install_is_legacy_only(tmp_path: Path) -> None:
    assert run(tmp_path / "s") == 0
    assert names(tmp_path / "s") == set(LEGACY_SKILLS)


def test_routine_profile_retires_owned_legacy_with_backup_and_is_repeatable(
    tmp_path: Path, capsys
) -> None:
    dest = tmp_path / "s"
    run(dest)
    assert run(dest, "--profile", "routine", "--dry-run") == 0
    assert names(dest) == set(LEGACY_SKILLS)  # dry run changes nothing
    assert run(dest, "--profile", "routine") == 0
    assert names(dest) == set(ROUTINE_SKILLS)
    backups = list((tmp_path / "s.bugatlas-backups").iterdir())
    assert len(backups) == 1 and names(backups[0]) == set(LEGACY_SKILLS)
    capsys.readouterr()
    assert run(dest, "--profile", "routine") == 0
    assert "retire:" not in capsys.readouterr().out
    assert len(list((tmp_path / "s.bugatlas-backups").iterdir())) == 1


def test_switching_back_restores_legacy(tmp_path: Path) -> None:
    dest = tmp_path / "s"
    run(dest, "--profile", "routine")
    assert run(dest) == 0
    assert names(dest) == set(LEGACY_SKILLS)


def test_modified_owned_skill_is_kept(tmp_path: Path, capsys) -> None:
    dest = tmp_path / "s"
    run(dest)
    edited = dest / "bug-reporting" / "SKILL.md"
    edited.write_text(edited.read_text(encoding="utf-8") + "\nmine\n", encoding="utf-8")
    capsys.readouterr()
    assert run(dest, "--profile", "routine") == 0
    assert "kept:" in capsys.readouterr().out
    assert names(dest) == (set(LEGACY_SKILLS) & {"bug-reporting"}) | set(ROUTINE_SKILLS)
    assert "mine" in edited.read_text(encoding="utf-8")


def test_extra_file_or_foreign_marker_prevents_retirement(tmp_path: Path) -> None:
    dest = tmp_path / "s"
    run(dest)
    (dest / "bug-discovery" / "notes.md").write_text("mine", encoding="utf-8")
    marker = dest / "context-analysis" / MARKER
    data = json.loads(marker.read_text(encoding="utf-8"))
    data["managed_by"] = "someone-else"
    marker.write_text(json.dumps(data), encoding="utf-8")
    assert run(dest, "--profile", "routine") == 0
    assert {"bug-discovery", "context-analysis"} <= names(dest)
    assert "bug-investigation" not in names(dest)


def test_unrelated_same_name_skill_is_untouched(tmp_path: Path) -> None:
    dest = tmp_path / "s"
    (dest / "bug-discovery").mkdir(parents=True)
    (dest / "bug-discovery" / "SKILL.md").write_text("other tool", encoding="utf-8")
    assert run(dest, "--profile", "routine") == 0
    assert (dest / "bug-discovery" / "SKILL.md").read_text() == "other tool"
    assert names(dest) == {"bug-discovery"} | set(ROUTINE_SKILLS)


def test_unmanaged_recognized_legacy_needs_opt_in_to_retire(tmp_path: Path) -> None:
    dest = tmp_path / "s"
    for name in LEGACY_SKILLS:
        shutil.copytree(skills_dir() / name, dest / name)
    run(dest, "--profile", "routine")
    assert set(LEGACY_SKILLS) <= names(dest)
    run(dest, "--profile", "routine", "--migrate-legacy")
    assert names(dest) == set(ROUTINE_SKILLS)


def test_failure_during_profile_switch_restores_retired_skills(
    tmp_path: Path, monkeypatch
) -> None:
    dest = tmp_path / "s"
    run(dest)
    before = {
        p.relative_to(dest).as_posix(): p.read_bytes()
        for p in dest.rglob("*")
        if p.is_file()
    }

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(skills_cli, "_install_skill_operations", boom)
    assert run(dest, "--profile", "routine") == 1
    after = {
        p.relative_to(dest).as_posix(): p.read_bytes()
        for p in dest.rglob("*")
        if p.is_file()
    }
    assert after == before and names(dest) == set(LEGACY_SKILLS)


def test_uninstall_removes_both_profiles_and_list_reports_profiles(
    tmp_path: Path, capsys
) -> None:
    dest = tmp_path / "s"
    run(dest)
    run(dest, "--profile", "routine")
    run(dest, "--migrate-legacy")  # back to legacy; routine retired
    run(dest, "--profile", "routine")
    assert (
        main(["skills", "uninstall", "--client", "generic", "--destination", str(dest)])
        == 0
    )
    assert names(dest) == set()
    capsys.readouterr()
    assert main(["skills", "list"]) == 0
    listing = json.loads(capsys.readouterr().out)
    assert listing["default_profile"] == "legacy"
    assert listing["profiles"]["routine"] == list(ROUTINE_SKILLS)


def test_symlinked_legacy_directory_is_kept(tmp_path: Path) -> None:
    dest = tmp_path / "s"
    dest.mkdir()
    real = tmp_path / "real"
    real.mkdir()
    try:
        (dest / "bug-discovery").symlink_to(real, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")
    assert run(dest, "--profile", "routine") == 0
    assert real.exists() and (dest / "bug-discovery").is_symlink()
