from pydantic import BaseModel, ValidationError, field_validator

from bugatlas.diagnostics import domain_diagnostic, validation_diagnostic
from bugatlas.sessions.store import SessionError


def test_validation_diagnostic_does_not_echo_arbitrary_validator_message() -> None:
    class SyntheticRequest(BaseModel):
        value: str

        @field_validator("value")
        @classmethod
        def reject_value(cls, value: str) -> str:
            raise ValueError(f"Rejected fictional marker {value}")

    try:
        SyntheticRequest(value="FICTIONAL_SENSITIVE_MARKER_039")
    except ValidationError as error:
        diagnostic = validation_diagnostic(error, tool="synthetic_tool")
    else:
        raise AssertionError("synthetic validator should reject the value")

    rendered = str(diagnostic)
    assert "FICTIONAL_SENSITIVE_MARKER_039" not in rendered
    assert "Rejected fictional marker" not in rendered
    assert diagnostic["details"][0]["field"] == "value"
    assert diagnostic["details"][0]["code"] == "invalid_value"


def test_merged_evidence_limit_has_safe_actionable_domain_diagnostic() -> None:
    error = SessionError(
        "invalid_result",
        "Private detail that must not be returned.",
        state_changed=False,
    )
    diagnostic = domain_diagnostic(error, tool="record_outcomes")

    assert diagnostic["details"][0]["field"] == "request.outcomes.evidence"
    assert "eight distinct evidence handles" in diagnostic["details"][0]["expected"]
    assert "eight" in diagnostic["details"][0]["suggestion"]
    assert "Private detail" not in str(diagnostic)
    assert diagnostic["state_changed"] is False
