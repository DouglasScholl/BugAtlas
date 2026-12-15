"""R6 gate: the server profile and the Skills change together, verified, or not at all.

These tests run the real Skills CLI and the real profile probe of the interpreter running
the tests; only the slot layout, the identity probe and the launcher check are faked.
"""

import hashlib
import runpy
import sys
from pathlib import Path

import pytest

from bugatlas.installation import codex_config, lifecycle, system
from bugatlas.installation.verify import VerificationError
from bugatlas.skills import PROFILES

COMMIT = "1" * 40
OTHER = '[mcp_servers.other]\ncommand = "npx"\n'


def tree(path: Path) -> dict[str, str]:
    return {
        p.relative_to(path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(path.rglob("*"))
        if p.is_file()
    }


def entry_args(config: Path) -> list[str]:
    assessment = codex_config.assess(config.read_text(encoding="utf-8"))
    assert assessment.launch is not None
    return assessment.launch.server_args


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root, skills, config = tmp_path / "root", tmp_path / "skills", tmp_path / "c.toml"
    skills.mkdir()
    slot = root / "slots" / "1.0-old"
    slot.mkdir(parents=True)
    python = Path(sys.executable)
    monkeypatch.setattr(system, "slot_python", lambda _slot: python)
    monkeypatch.setattr(
        lifecycle,
        "identity",
        lambda _p, *_a: {"source_commit": COMMIT, "version": "1.0"},
    )
    monkeypatch.setattr(lifecycle, "_launcher_identity", lambda _root: COMMIT)
    config.write_text(
        codex_config.apply(OTHER, codex_config.desired_entry(python, None, None)),
        encoding="utf-8",
    )
    state = {
        "schema": lifecycle.SCHEMA,
        "version": "1.0",
        "source_commit": COMMIT,
        "repository": "o/r",
        "slot": "1.0-old",
        "previous_slot": None,
        "skills_dir": str(skills),
        "codex_config": str(config),
    }
    lifecycle.write_state(root, state)
    # Install the legacy suite as the installed baseline.
    lifecycle._skills(python, "install", skills)
    return root, skills, config


def options(root: Path, **kwargs) -> lifecycle.Options:
    return lifecycle.Options(root=root, yes=True, codex="yes", **kwargs)


def names(skills: Path) -> set[str]:
    return {p.name for p in skills.iterdir() if p.is_dir()}


def test_switch_to_routine_and_back_changes_server_and_skills_together(env) -> None:
    root, skills, config = env
    assert names(skills) == set(PROFILES["legacy"])
    assert "--tool-profile" not in entry_args(config)
    assert OTHER.strip() in config.read_text(encoding="utf-8")

    assert lifecycle.set_profile(options(root), "routine") == 0
    assert names(skills) == set(PROFILES["routine"])
    assert entry_args(config)[-2:] == ["--tool-profile", "routine"]
    assert lifecycle.read_state(root)["tool_profile"] == "routine"
    assert OTHER.strip() in config.read_text(encoding="utf-8")

    # A second switch is a no-op for the Skills and keeps one profile argument.
    assert lifecycle.set_profile(options(root), "routine") == 0
    assert entry_args(config).count("--tool-profile") == 1

    # Rollback: legacy restores the server default and the six Skills.
    assert lifecycle.set_profile(options(root), "legacy") == 0
    assert names(skills) == set(PROFILES["legacy"])
    assert "--tool-profile" not in entry_args(config)
    assert lifecycle.read_state(root)["tool_profile"] == "legacy"
    backups = skills.with_name(skills.name + ".bugatlas-backups")
    assert backups.is_dir() and any(backups.iterdir())


def test_failed_verification_restores_skills_codex_and_record(
    env, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, skills, config = env
    before = (
        tree(skills),
        config.read_bytes(),
        (root / lifecycle.STATE).read_bytes(),
    )

    def broken(*_args, **_kwargs) -> None:
        raise VerificationError("server does not match")

    monkeypatch.setattr(lifecycle, "verify_profile_pair", broken)
    with pytest.raises(VerificationError):
        lifecycle.set_profile(options(root), "routine")
    assert (
        tree(skills),
        config.read_bytes(),
        (root / lifecycle.STATE).read_bytes(),
    ) == before


def test_failed_skill_install_restores_everything(
    env, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, skills, config = env
    before = (tree(skills), config.read_bytes(), (root / lifecycle.STATE).read_bytes())
    real = lifecycle._skills

    def partial(python, action, destination, profile=None):
        real(python, action, destination, profile)
        raise lifecycle.LifecycleError("simulated failure after the Skills changed")

    monkeypatch.setattr(lifecycle, "_skills", partial)
    with pytest.raises(lifecycle.LifecycleError):
        lifecycle.set_profile(options(root), "routine")
    assert (
        tree(skills),
        config.read_bytes(),
        (root / lifecycle.STATE).read_bytes(),
    ) == before


def test_locally_edited_skill_is_kept_and_reported(env) -> None:
    root, skills, _config = env
    mine = skills / "bug-discovery" / "SKILL.md"
    mine.write_text(mine.read_text(encoding="utf-8") + "\nmy note\n", encoding="utf-8")
    assert lifecycle.set_profile(options(root), "routine") == 0
    assert "my note" in mine.read_text(encoding="utf-8")
    assert set(PROFILES["routine"]) <= names(skills)


def test_routine_requires_a_managed_codex_entry(env) -> None:
    root, skills, config = env
    before = (tree(skills), config.read_bytes(), (root / lifecycle.STATE).read_bytes())
    state = lifecycle.read_state(root)
    state["codex_config"] = None
    lifecycle.write_state(root, state)
    with pytest.raises(lifecycle.LifecycleError, match="paired"):
        lifecycle.set_profile(
            lifecycle.Options(root=root, yes=True, codex="no"), "routine"
        )
    assert tree(skills) == before[0] and config.read_bytes() == before[1]


def test_unknown_profile_and_missing_installation_are_refused(tmp_path: Path) -> None:
    with pytest.raises(lifecycle.LifecycleError):
        lifecycle.set_profile(options(tmp_path / "none"), "routine")


def test_existing_installation_without_a_profile_is_untouched(env) -> None:
    """No profile chosen: server arguments and Skills are exactly as before R6."""
    root, _skills, _config = env
    state = lifecycle.read_state(root)
    assert lifecycle.profile_choice(options(root), state) is None
    plan = lifecycle.Plan("t")
    lifecycle.plan_codex(plan, options(root), state, Path(sys.executable), None)
    assert plan.codex_after is None or "--tool-profile" not in plan.codex_after


def test_rollback_to_a_runtime_without_profiles_returns_both_to_legacy(
    env, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, skills, config = env
    assert lifecycle.set_profile(options(root), "routine") == 0
    state = lifecycle.read_state(root)
    (root / "slots" / "0.9-old").mkdir()
    state["previous_slot"] = "0.9-old"
    lifecycle.write_state(root, state)
    real = lifecycle.runtime_supports_profiles
    # The "previous" runtime predates profiles; the current one supports them.
    calls = {"n": 0}

    def supports(python: Path) -> bool:
        calls["n"] += 1
        return False if calls["n"] == 1 else real(python)

    monkeypatch.setattr(lifecycle, "runtime_supports_profiles", supports)
    monkeypatch.setattr(lifecycle, "_schema_of", lambda _p: None)
    assert lifecycle.rollback(options(root)) == 0
    assert names(skills) == set(PROFILES["legacy"])
    assert "--tool-profile" not in entry_args(config)
    assert lifecycle.read_state(root)["tool_profile"] == "legacy"


def test_profile_command_is_dispatched_by_the_cli(env, capsys) -> None:
    """`bugatlas profile ...` reaches the lifecycle (it once fell through to the catalog)."""
    from bugatlas.cli import main

    root, skills, _config = env
    assert main(["profile", "show", "--root", str(root)]) == 0
    assert "profile:" in capsys.readouterr().out
    assert main(["profile", "set", "routine", "--root", str(root), "--yes"]) == 0
    assert names(skills) == set(PROFILES["routine"])


def test_switch_refuses_state_that_changed_while_waiting_for_the_lock(
    env, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another update/rollback finishing after the plan must not be overwritten."""
    root, skills, config = env
    before = (tree(skills), config.read_bytes())
    original_lock = lifecycle.Lock

    class Racing(original_lock):  # type: ignore[misc, valid-type]
        def __enter__(self):
            result = super().__enter__()
            # While this command waited, another operation switched the active slot.
            state = lifecycle.read_state(root)
            state["slot"] = "2.0-new"
            lifecycle.write_state(root, state)
            return result

    monkeypatch.setattr(lifecycle, "Lock", Racing)
    with pytest.raises(lifecycle.LifecycleError, match="changed while waiting"):
        lifecycle.set_profile(options(root), "routine")
    assert (tree(skills), config.read_bytes()) == before
    assert lifecycle.read_state(root)["slot"] == "2.0-new"


def test_pre_profile_probe_uses_only_legacy_fields(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """Exercise the probe itself against the strict pre-R3 config shape."""
    from types import SimpleNamespace

    from pydantic import BaseModel, ConfigDict

    from bugatlas import mcp_server

    class LegacyConfig(BaseModel):
        model_config = ConfigDict(extra="forbid")
        index: Path
        session_store: Path
        telemetry_store: Path

    def create(config):
        assert isinstance(config, LegacyConfig)
        assert (
            config.index.parent
            == config.session_store.parent
            == config.telemetry_store.parent
        )
        tools = [SimpleNamespace(name="legacy_tool")]
        return SimpleNamespace(_tool_manager=SimpleNamespace(list_tools=lambda: tools))

    monkeypatch.setattr(mcp_server, "ServerConfig", LegacyConfig)
    monkeypatch.setattr(mcp_server, "create_server", create)
    script = tmp_path / "probe.py"
    script.write_text(lifecycle._SERVER_PROBE, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["probe", "legacy"])
    runpy.run_path(str(script))
    assert capsys.readouterr().out.strip() == "legacy_tool"
    monkeypatch.setattr(sys, "argv", ["probe", "routine"])
    with pytest.raises(SystemExit, match="only legacy"):
        runpy.run_path(str(script))


def test_skill_plan_distinguishes_repair_from_preserved_edits(env) -> None:
    root, skills, _config = env
    edited = skills / "bug-reporting" / "SKILL.md"
    edited.write_text("Fictional local change", encoding="utf-8")
    asset = skills / "bug-reporting" / "assets" / "bug-report.md"
    original = asset.read_bytes()
    asset.unlink()
    python = Path(sys.executable)
    plan = lifecycle.Plan("Check incomplete Skill")
    lifecycle.plan_skills(plan, options(root), python, skills, "legacy")
    assert plan.skills_actions.count("update") == 1
    assert not asset.exists()
    lifecycle._skills(python, "install", skills, "legacy")
    assert asset.read_bytes() == original
    assert edited.read_text(encoding="utf-8") == "Fictional local change"
    lifecycle.plan_skills(plan, options(root), python, skills, "legacy")
    assert plan.skills_actions.count("preserve") == 1
    assert plan.skills_actions.count("current") == len(PROFILES["legacy"]) - 1


def test_v3_switch_and_coordinated_rollback(env, monkeypatch):
    import argparse

    from bugatlas.installation.cli import add_lifecycle_commands

    root, skills, config = env
    data = root / "lab-data"
    monkeypatch.setenv("BUGATLAS_DATA_DIR", str(data))
    parser = argparse.ArgumentParser()
    add_lifecycle_commands(parser.add_subparsers())
    assert (
        parser.parse_args(
            ["install", "--bundle", "lab", "--tool-profile", "routine-3"]
        ).tool_profile
        == "routine-3"
    )
    selected = parser.parse_args(["profile", "set", "routine-3"]).name
    assert lifecycle.set_profile(options(root), "routine") == 0
    assert lifecycle.set_profile(options(root), selected) == 0
    assert names(skills) == set(PROFILES[selected])
    assert entry_args(config)[-2:] == ["--tool-profile", selected]
    assert lifecycle.read_state(root)["tool_profile"] == selected
    assert "also_targets" in (skills / "bugatlas-routine/SKILL.md").read_text()
    assert lifecycle.session_store(
        Path(sys.executable), {"args": entry_args(config)}
    ) == str(data / "routine-3/sessions.sqlite3")
    note = skills / "qa-exploration" / "SKILL.md"
    note.write_text(note.read_text() + "\nFictional local note\n")
    assert lifecycle.set_profile(options(root), "routine") == 0
    assert entry_args(config)[-2:] == ["--tool-profile", "routine"]
    assert lifecycle.session_store(
        Path(sys.executable), {"args": entry_args(config)}
    ) == str(data / "sessions.sqlite3")
    assert "Fictional local note" in note.read_text()
    assert lifecycle.set_profile(options(root), "legacy") == 0
    assert "--tool-profile" not in entry_args(config)
    assert "Fictional local note" in note.read_text()
    assert set(PROFILES["legacy"]) <= names(skills)


def test_v3_refuses_mixed_store_or_edited_adapter(env, monkeypatch):
    root, skills, config = env
    assert lifecycle.set_profile(options(root), "routine") == 0
    adapter = skills / "bugatlas-routine" / "SKILL.md"
    adapter.write_text("Fictional local adapter")

    def snapshot():
        return tree(skills), config.read_bytes(), (root / lifecycle.STATE).read_bytes()

    before = snapshot()
    with monkeypatch.context() as patch:
        patch.setenv("BUGATLAS_OFFER_STORE", str(root / "v2.db"))
        with pytest.raises(lifecycle.LifecycleError, match="overrides"):
            lifecycle.set_profile(options(root), "routine-3")
    assert snapshot() == before
    with pytest.raises(VerificationError, match="Edited routine adapter"):
        lifecycle.set_profile(options(root), "routine-3")
    assert snapshot() == before


def test_probe_rejects_wrong_handshake(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from bugatlas import mcp_server

    tools = {name: SimpleNamespace(name=name) for name in mcp_server.ROUTINE_TOOLS}
    tools["get_catalog_info"].fn = lambda: SimpleNamespace(
        tool_profile="routine-3", contract="routine-2"
    )
    tools["start_exploration"].parameters = {"properties": {"also_targets": {}}}
    manager = SimpleNamespace(list_tools=lambda: tools.values())
    monkeypatch.setattr(
        mcp_server,
        "create_server",
        lambda config: SimpleNamespace(_tool_manager=manager),
    )
    script = tmp_path / "probe.py"
    script.write_text(lifecycle._SERVER_PROBE)
    monkeypatch.setattr(sys, "argv", ["probe", "routine-3"])
    with pytest.raises(SystemExit, match="handshake"):
        runpy.run_path(str(script))
    tools["get_catalog_info"].fn = lambda: SimpleNamespace(
        tool_profile="routine-3", contract="routine-3"
    )
    tools["start_exploration"].parameters = {"properties": {"plan": {}}}
    with pytest.raises(SystemExit, match="incompatible start"):
        runpy.run_path(str(script))


def test_unpaired_profile_and_abbreviated_overrides_are_rejected(tmp_path, monkeypatch):
    config = tmp_path / "fixture.toml"
    monkeypatch.setattr(system, "codex_config_path", lambda: config)
    python = Path(sys.executable)
    for profile, args in (
        ("routine-3", ["--session-st", "v2.db"]),
        ("routine-3", ["--offer-st=v2.db"]),
        ("legacy", ["--tool-prof=routine-3"]),
        (None, ["--tool-profile=routine-3"]),
        (None, ["--tool-profile=legacy", "--tool-profile=routine-3"]),
    ):
        entry = codex_config.desired_entry(python, None, None)
        entry["args"].extend(args)
        source = codex_config.apply(OTHER, entry)
        config.write_text(source)
        with pytest.raises(lifecycle.LifecycleError):
            lifecycle.plan_codex(
                lifecycle.Plan("test"), options(tmp_path), None, python, profile
            )
        assert config.read_text() == source
    config.write_text("invalid [")
    with pytest.raises(lifecycle.LifecycleError, match="paired"):
        lifecycle.plan_codex(
            lifecycle.Plan("test"),
            lifecycle.Options(root=tmp_path, codex="no"),
            None,
            python,
            "routine-3",
        )
