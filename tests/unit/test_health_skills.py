"""``doctor``'s agent_skills check expects only the recorded profile's Skills."""

import json
from pathlib import Path

import pytest

from bugatlas.installation.health import _skills_check
from bugatlas.skills import LEGACY_SKILLS, PROFILES, ROUTINE_SKILLS

MARKER = ".bugatlas-managed.json"


def manage(destination: Path, names: tuple[str, ...]) -> None:
    for name in names:
        (destination / name).mkdir(parents=True)
        (destination / name / MARKER).write_text(
            json.dumps({"managed_by": "bugatlas"}), encoding="utf-8"
        )


def check(destination: Path, profile: object) -> list[tuple[str, str, str]]:
    records: list[tuple[str, str, str]] = []
    _skills_check(lambda *r: records.append(r), destination, profile)
    return records


@pytest.mark.parametrize("profile", sorted(PROFILES))
def test_active_profile_set_alone_passes(tmp_path: Path, profile: str) -> None:
    manage(tmp_path, PROFILES[profile])
    [(name, status, detail)] = check(tmp_path, profile)
    assert (name, status) == ("agent_skills", "ok")
    assert detail.startswith(f"{len(PROFILES[profile])} BugAtlas Skills ({profile}")


def test_unrecorded_profile_defaults_to_legacy(tmp_path: Path) -> None:
    manage(tmp_path, LEGACY_SKILLS)
    assert check(tmp_path, None)[0][1] == "ok"


@pytest.mark.parametrize(
    ("profile", "names"),
    [
        ("legacy", LEGACY_SKILLS),
        ("routine", ROUTINE_SKILLS),
        ("routine-3", ROUTINE_SKILLS),
    ],
)
def test_missing_active_skill_still_errors(
    tmp_path: Path, profile: str, names: tuple[str, ...]
) -> None:
    manage(tmp_path, names[1:])
    [(_, status, detail)] = check(tmp_path, profile)
    assert status == "error"
    assert detail.startswith(f"{len(names) - 1}/{len(names)} managed")


def test_foreign_marker_in_active_set_errors(tmp_path: Path) -> None:
    manage(tmp_path, ROUTINE_SKILLS)
    (tmp_path / ROUTINE_SKILLS[0] / MARKER).write_text(
        json.dumps({"managed_by": "someone-else"}), encoding="utf-8"
    )
    assert check(tmp_path, "routine")[0][1] == "error"


@pytest.mark.parametrize("profile", ["nonsense", 3])
def test_unknown_profile_is_reported_not_guessed(
    tmp_path: Path, profile: object
) -> None:
    manage(tmp_path, LEGACY_SKILLS)
    [(_, status, detail)] = check(tmp_path, profile)
    assert status == "error"
    assert "unknown tool profile" in detail and repr(profile) in detail
