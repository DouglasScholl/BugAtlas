"""Failure-path checks for the guided package installer."""

import importlib.util
import json
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "install-bugatlas.py"
SPEC = importlib.util.spec_from_file_location("install_bugatlas", SCRIPT)
assert SPEC and SPEC.loader
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


def test_update_restores_managed_skills_if_manifest_commit_fails(
    tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "managed"
    old_slot = root / "venv-old"
    old_slot.mkdir(parents=True)
    destination = tmp_path / "skills"
    skill = destination / "bug-discovery"
    skill.mkdir(parents=True)
    version_file = skill / "fixture-version.txt"
    version_file.write_text("old", encoding="utf-8")
    (root / "installation.json").write_text(
        json.dumps(
            {
                "slot": "venv-old",
                "version": "1.0",
                "source_commit": "1" * 40,
                "sha256": "1" * 64,
                "skills": str(destination),
                "config": None,
            }
        ),
        encoding="utf-8",
    )
    wheel = tmp_path / "bugatlas-2.0-py3-none-any.whl"
    wheel.write_bytes(b"fixture wheel")
    calls: list[tuple[Path, str]] = []

    monkeypatch.setattr(
        installer,
        "checked_artifact",
        lambda _wheel, _sha: {
            "version": "2.0",
            "source_commit": "2" * 40,
        },
    )
    monkeypatch.setattr(installer, "run", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(installer.venv.EnvBuilder, "create", lambda *_args: None)
    monkeypatch.setattr(
        installer.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=0),
    )

    def skills(_executable: Path, action: str, target: Path, *flags: str) -> None:
        calls.append((_executable, action))
        if "--dry-run" in flags:
            return
        if action == "install":
            skill.mkdir(parents=True, exist_ok=True)
            version_file.write_text(
                "old" if _executable == installer.tools_in(old_slot)[1] else "new",
                encoding="utf-8",
            )
        elif action == "uninstall":
            version_file.unlink(missing_ok=True)

    monkeypatch.setattr(installer, "skills", skills)
    write_atomic = installer.write_atomic

    def fail_state_write(path: Path, data: bytes) -> None:
        if path.name == "installation.json":
            raise OSError("simulated state commit failure")
        write_atomic(path, data)

    monkeypatch.setattr(installer, "write_atomic", fail_state_write)
    args = Namespace(
        action="update",
        root=root,
        codex_config=None,
        skills=None,
        configure_codex=False,
        dry_run=False,
        yes=True,
        wheel=wheel,
        sha256="2" * 64,
        wheelhouse=None,
    )

    try:
        installer.execute(args)
    except OSError as error:
        assert "simulated state commit failure" in str(error)
    else:
        raise AssertionError("simulated manifest failure should abort the update")

    assert version_file.read_text(encoding="utf-8") == "old"
    assert (root / "installation.json").exists()
    assert old_slot.exists()
    assert any(action == "install" for _, action in calls)
