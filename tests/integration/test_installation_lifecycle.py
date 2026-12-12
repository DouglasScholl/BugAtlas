"""Failure paths of the installation engine (the real lifecycle runs in CI)."""

import json
import os
import sqlite3
import tarfile
from pathlib import Path

import pytest

from bugatlas.installation import artifacts, codex_config, lifecycle, system
from bugatlas.installation.verify import VerificationError

UNRELATED = '[mcp_servers.other]\ncommand = "npx"\n'


def make_state(root: Path, skills: Path, config: Path, slot: str = "1.0-old") -> dict:
    python = system.slot_python(root / "slots" / slot)
    python.parent.mkdir(parents=True)
    python.write_text("")
    state = {
        "schema": lifecycle.SCHEMA,
        "version": "1.0",
        "source_commit": "1" * 40,
        "repository": "o/r",
        "slot": slot,
        "previous_slot": None,
        "skills_dir": str(skills),
        "codex_config": str(config),
    }
    lifecycle.write_state(root, state)
    return state


@pytest.fixture
def installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root, skills, config = (
        tmp_path / "root",
        tmp_path / "skills",
        tmp_path / "config.toml",
    )
    skills.mkdir()
    old_python = system.slot_python(root / "slots" / "1.0-old")
    entry = codex_config.desired_entry(old_python, None, None)
    config.write_text(codex_config.apply(UNRELATED, entry), encoding="utf-8")
    state = make_state(root, skills, config)
    calls: list[tuple[str, str]] = []

    def fake_skills(python: Path, action: str, destination: Path) -> None:
        # The slot is the path component after "slots", whatever the platform layout
        # (<slot>/bin/python3 on POSIX, <slot>/python.exe on Windows).
        calls.append(
            (
                python.parts[python.parts.index("slots") + 1]
                if "slots" in python.parts
                else "?",
                action,
            )
        )
        skill = destination / "bugatlas-explore"
        skill.mkdir(exist_ok=True)
        (skill / "SKILL.md").write_text(str(python), encoding="utf-8")

    monkeypatch.setattr(lifecycle, "_skills", fake_skills)
    monkeypatch.setattr(
        lifecycle, "_bundled_skill_names", lambda _python: ["bugatlas-explore"]
    )
    return root, skills, config, state, calls


def test_failed_activation_restores_skills_state_and_codex(
    installed, monkeypatch
) -> None:
    root, skills, config, state, calls = installed
    (skills / "bugatlas-explore").mkdir()
    (skills / "bugatlas-explore" / "SKILL.md").write_text("pre-existing")
    (skills / "unrelated").mkdir()
    (skills / "unrelated" / "SKILL.md").write_text("mine")
    before = (
        lifecycle._read_exact(config),
        (root / "installation.json").read_bytes(),
        (root / "active").read_bytes(),
    )
    new = root / "slots" / "2.0-new"
    new.mkdir()
    new_python = system.slot_python(new)
    plan = lifecycle.Plan("test", codex_path=config, codex_before=before[0])
    assessment = codex_config.assess(before[0])
    plan.codex_after = codex_config.apply(
        before[0],
        codex_config.desired_entry(new_python, assessment.entry, assessment.launch),
    )
    monkeypatch.setattr(
        lifecycle, "identity", lambda _p, *_a: {"source_commit": "2" * 40}
    )
    monkeypatch.setattr(lifecycle, "_launcher_identity", lambda _root: None)
    target = lifecycle.Target("2.0-new", new, "2.0", "2" * 40, "o/r", staged=True)
    options = lifecycle.Options(root=root, yes=True)

    with pytest.raises(VerificationError, match="launcher"):
        lifecycle.activate(options, plan, target, state)

    assert (
        lifecycle._read_exact(config),
        (root / "installation.json").read_bytes(),
        (root / "active").read_bytes(),
    ) == before
    assert calls == [("2.0-new", "install")]
    assert (skills / "bugatlas-explore" / "SKILL.md").read_text() == "pre-existing"
    assert (skills / "unrelated" / "SKILL.md").read_text() == "mine"
    assert not list(root.glob(".skills-backup-*")), "Skills snapshot left behind"
    assert not new.exists(), "staged version was not removed"
    assert list((root / "backups").iterdir()), "Codex backup missing"


def test_live_lock_refuses_and_stale_lock_recovers(tmp_path: Path) -> None:
    out = lifecycle.Reporter()
    (tmp_path / ".lock").write_text(json.dumps({"pid": os.getpid()}))
    lock = lifecycle.Lock(tmp_path, out)
    with pytest.raises(lifecycle.LifecycleError, match="Another BugAtlas installer"):
        lock.__enter__()
    (tmp_path / ".lock").write_text(json.dumps({"pid": 2**22 + 12345}))
    with lifecycle.Lock(tmp_path, out):
        assert json.loads((tmp_path / ".lock").read_text())["pid"] == os.getpid()
    assert not (tmp_path / ".lock").exists()
    assert any("interrupted" in line for line in out.lines)


def test_leftover_cleanup_keeps_the_current_download(tmp_path: Path) -> None:
    mine = artifacts.working_directory(tmp_path)
    stale = tmp_path / ".staging-old"
    stale.mkdir()
    lifecycle.clean_leftovers(tmp_path, lifecycle.Reporter())
    assert mine.exists() and not stale.exists()


def _archive(tmp_path: Path) -> Path:
    bundle = tmp_path / "src" / artifacts.BUNDLE_DIR
    bundle.mkdir(parents=True)
    (bundle / "bundle.json").write_text("{}")
    archive = tmp_path / "rel" / artifacts.bundle_name("1.0")
    archive.parent.mkdir()
    with tarfile.open(archive, "w:gz") as stream:
        stream.add(bundle, arcname=artifacts.BUNDLE_DIR)
    return archive


def test_offline_bundle_requires_matching_integrity(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    options = lifecycle.Options(root=tmp_path / "root", yes=True)
    with pytest.raises(lifecycle.LifecycleError, match="bugatlas-release.json"):
        lifecycle.install_from(options, archive, None)
    manifest = archive.with_name(artifacts.MANIFEST)
    manifest.write_text(
        json.dumps(
            {
                "version": "1.0",
                "source_commit": "1" * 40,
                "artifacts": [{"name": archive.name, "sha256": "0" * 64}],
            }
        )
    )
    with pytest.raises(artifacts.ArtifactError, match="Integrity check failed"):
        lifecycle.install_from(options, archive, None)
    assert not (tmp_path / "root" / "installation.json").exists()


def test_bundle_for_another_platform_is_refused(tmp_path: Path) -> None:
    bundle = tmp_path / artifacts.BUNDLE_DIR
    bundle.mkdir()
    (bundle / "bundle.json").write_text(
        json.dumps(
            {
                "version": "1.0",
                "source_commit": "1" * 40,
                "platform": "plan9",
                "arch": "mips",
                "repository": "o/r",
                "python": "3.12",
            }
        )
    )
    with pytest.raises(artifacts.ArtifactError, match="plan9-mips"):
        artifacts.load_bundle(bundle)


def test_rollback_refuses_newer_session_schema(
    installed, monkeypatch, tmp_path: Path
) -> None:
    root, _skills, _config, state, _ = installed
    (root / "slots" / "0.9-prev").mkdir()
    state.update(previous_slot="0.9-prev")
    lifecycle.write_state(root, state)
    store = tmp_path / "sessions.sqlite3"
    with sqlite3.connect(store) as db:
        db.execute("PRAGMA user_version = 9")
    monkeypatch.setattr(
        lifecycle,
        "identity",
        lambda _p, *_a: {
            "version": "0.9",
            "source_commit": "9" * 40,
            "session_schema": 3,
        },
    )
    monkeypatch.setattr(lifecycle, "plan_skills", lambda *a: None)
    monkeypatch.setattr(lifecycle, "session_store", lambda *_a: str(store))
    with pytest.raises(lifecycle.LifecycleError, match="cannot open"):
        lifecycle.rollback(lifecycle.Options(root=root, yes=True))
    assert lifecycle.read_state(root)["slot"] == "1.0-old"


def test_uninstall_without_installation_is_a_no_op(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(lifecycle, "detect_previous", lambda *_a: [])
    monkeypatch.setattr(system, "user_bin", lambda: tmp_path / "bin")
    out = lifecycle.Reporter()
    assert lifecycle.uninstall(lifecycle.Options(root=tmp_path / "none", out=out)) == 0
    assert "nothing to remove" in out.lines[-1]


def test_damaged_record_is_reported(tmp_path: Path) -> None:
    (tmp_path / "installation.json").write_text("{not json")
    with pytest.raises(lifecycle.LifecycleError, match="unreadable"):
        lifecycle.read_state(tmp_path)


def test_identity_failure_is_a_verification_error(tmp_path: Path) -> None:
    from bugatlas.installation.verify import identity

    with pytest.raises(VerificationError):
        identity(tmp_path / "missing-python")


@pytest.mark.parametrize(
    "args",
    [
        ["mcp", "serve", "--session-store", "/data/s.sqlite3"],
        ["mcp", "serve", "--session-store=/data/s.sqlite3"],
    ],
)
def test_session_store_honours_server_flag(args: list[str]) -> None:
    entry = {"command": "bugatlas", "args": args}
    found = lifecycle.session_store(Path("/missing/python"), entry)
    assert found == str(Path("/data/s.sqlite3"))


def test_repair_from_bundle_forces_reinstall(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}

    def fake_install_from(_options, source, expected, force=False):
        seen.update(source=source, expected=expected, force=force)
        return 0

    monkeypatch.setattr(lifecycle, "install_from", fake_install_from)
    options = lifecycle.Options(root=tmp_path, yes=True)
    assert lifecycle.repair(options, tmp_path / "bundle.tar.gz") == 0
    assert seen == {
        "source": tmp_path / "bundle.tar.gz",
        "expected": None,
        "force": True,
    }


def test_partial_state_write_is_rolled_back(installed, monkeypatch) -> None:
    root, _skills, config, state, _calls = installed
    monkeypatch.setattr(lifecycle, "_bundled_skill_names", lambda _python: [])
    before = (
        lifecycle._read_exact(config),
        (root / "installation.json").read_bytes(),
        (root / "active").read_bytes(),
    )
    new = root / "slots" / "2.0-new"
    new.mkdir()
    real_write = system.write_atomic

    def failing_write(path: Path, data: bytes) -> None:
        # installation.json is written first; fail on the pointer that follows it.
        if path == root / "active" and data == b"2.0-new":
            assert (root / "installation.json").read_bytes() != before[1]
            raise OSError("disk full")
        real_write(path, data)

    monkeypatch.setattr(system, "write_atomic", failing_write)
    plan = lifecycle.Plan("test", codex_path=config, codex_before=before[0])
    target = lifecycle.Target("2.0-new", new, "2.0", "2" * 40, "o/r", staged=True)

    with pytest.raises(OSError, match="disk full"):
        lifecycle.activate(lifecycle.Options(root=root, yes=True), plan, target, state)

    assert (
        lifecycle._read_exact(config),
        (root / "installation.json").read_bytes(),
        (root / "active").read_bytes(),
    ) == before
    assert lifecycle.read_state(root) == state
    assert not new.exists(), "staged version was not removed"


class _Reinstall(Exception):
    """Raised where a reinstall starts planning, so the test stops there."""


@pytest.mark.parametrize("healthy", [True, False])
def test_same_revision_reinstalls_only_when_damaged(
    installed, monkeypatch, healthy: bool
) -> None:
    root, _skills, _config, state, _calls = installed
    bundle = artifacts.Bundle(
        root / "bundle", "1.0", state["source_commit"], "linux", "x86_64", "o/r", "3"
    )

    def fake_verify(*_args) -> None:
        if not healthy:
            raise VerificationError("damaged")

    def fake_plan_codex(*_args, **_kwargs):
        raise _Reinstall

    monkeypatch.setattr(lifecycle, "verify_runtime", fake_verify)
    monkeypatch.setattr(lifecycle, "repair", lambda _options: 0)
    monkeypatch.setattr(lifecycle, "plan_codex", fake_plan_codex)
    options = lifecycle.Options(root=root, yes=True)

    if healthy:
        assert lifecycle.deploy(options, bundle, "install") == 0
    else:
        with pytest.raises(_Reinstall):
            lifecycle.deploy(options, bundle, "install")
    with pytest.raises(_Reinstall):
        lifecycle.deploy(options, bundle, "install", force=True)
