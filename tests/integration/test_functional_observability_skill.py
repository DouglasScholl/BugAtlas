"""Skill installation and interpretation limits for functional observability."""

from pathlib import Path

from bugatlas.cli import main

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "skills/qa-exploration"
REFERENCE = QA / "references/functional-observability.md"


def test_observability_reference_is_installed_for_routine_3(tmp_path: Path) -> None:
    destination = tmp_path / "skills"
    assert (
        main(
            [
                "skills",
                "install",
                "--client",
                "cursor",
                "--profile",
                "routine-3",
                "--destination",
                str(destination),
            ]
        )
        == 0
    )
    installed = destination / "qa-exploration/references/functional-observability.md"
    assert installed.is_file()
    text = installed.read_text(encoding="utf-8")
    assert "HTTP 200 with a functional error" in text
    assert "HTTP 202" in text
    assert "HTTP 204" in text
    assert "HTTP 400 or 422" in text
    assert "Do not retain tokens" in text
    assert installed.stat().st_size <= 8000
    assert (destination / "qa-exploration/SKILL.md").stat().st_size <= 6000
    assert (destination / "bugatlas-routine/SKILL.md").stat().st_size <= 3000


def test_observability_guidance_does_not_treat_status_as_proof() -> None:
    text = REFERENCE.read_text(encoding="utf-8").lower()
    assert "none of them proves a defect by itself" in text
    assert "http 200 with a functional error in the body is not success" in text
    assert "wait for the documented completion point" in text
    assert "expected result" in text
    assert "unrelated console history is noise" in text
    assert "if a tool is missing, continue the functional exploration" in text
    assert "do not modify, replay or rewrite requests" in text


def interpret(
    status: int, body: dict | None, visible_success: bool, persisted: bool
) -> str:
    """Controlled interpretation used by the lab checks, not an agent run."""
    if status in {400, 422} and not visible_success:
        return "expected_validation"
    if status == 202:
        return "pending"
    if status == 204 and persisted:
        return "success"
    if status == 200 and body and body.get("ok") is False:
        return "functional_failure"
    if status >= 500 and visible_success and not persisted:
        return "silent_failure"
    if visible_success and persisted:
        return "success"
    if not persisted:
        return "functional_failure"
    return "inconclusive"


def test_interpretation_distinguishes_lab_outcomes() -> None:
    assert interpret(200, {"ok": True}, True, True) == "success"
    assert interpret(
        200, {"ok": False, "error": "functional failure"}, True, False
    ) == ("functional_failure")
    assert interpret(202, {"state": "pending"}, False, False) == "pending"
    assert interpret(204, None, True, True) == "success"
    assert interpret(422, {"error": "name is required"}, False, False) == (
        "expected_validation"
    )
    assert interpret(500, {"error": "write failed"}, True, False) == "silent_failure"
