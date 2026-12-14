"""Regression for PR 64. Fixtures reconstruct categories, not pilot transcripts."""

from pydantic import BaseModel, ValidationError

from bugatlas.diagnostics import (
    ROUTINE_ERROR_BYTES,
    fit_error,
    mechanical_diagnostic,
    tool_error_message,
    validation_diagnostic,
)


class Required(BaseModel):
    missing: str


def test_mixed_causes_and_multibyte_unknowns_are_bounded() -> None:
    codes = [
        "unknown_field",
        "maximum_length_exceeded",
        "prohibited_url",
        "prohibited_multiline_content",
        "prohibited_control_character",
        "prohibited_credential_like_content",
    ]
    leading = [
        {
            "code": code,
            "field": "scope.environment",
            "reason": "á" * 100,
            "suggestion": "😀" * 100,
            "expected": "x" * 80,
        }
        for code in codes
    ]
    try:
        Required.model_validate({})
    except ValidationError as error:
        result = validation_diagnostic(
            error,
            tool="start_exploration",
            leading=leading,
            max_bytes=ROUTINE_ERROR_BYTES,
        )
    assert len(tool_error_message(result).encode()) <= 950
    assert {item["code"] for item in result["details"]} == {*codes, "missing_field"}
    unknowns = [dict(leading[0], field="😀" * 100 + str(i)) for i in range(5)]

    def render():
        return mechanical_diagnostic(unknowns, tool="start_exploration", max_bytes=950)

    result = render()
    assert result == render()
    assert len(tool_error_message(result).encode()) <= 950
    assert result["class"] == "mechanical"
    assert result["details_truncated"] and result["details_omitted"] == 4
    assert result["details"][0]["field"].endswith("...")


def test_fitting_does_not_change_refusal() -> None:
    for category in ("authorization", "integrity"):
        flags = {
            "class": category,
            "retryable": False,
            "requires_operator": True,
            "state_changed": False,
        }
        result = fit_error(
            dict(
                flags,
                detail="🌐" * 600,
                valid_references=["á" * 100] * 12,
                fix="Ask the operator",
            ),
            950,
        )
        assert len(tool_error_message(result).encode()) <= 950
        assert flags.items() <= result.items()
        assert result["fix"] == "Ask the operator"
