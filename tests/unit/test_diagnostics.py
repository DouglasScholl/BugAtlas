from pydantic import BaseModel, ValidationError, field_validator

from bugatlas.diagnostics import domain_diagnostic, validation_diagnostic
from bugatlas.routine_contract import Scope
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
        diagnostic = validation_diagnostic(
            error,
            tool="synthetic_tool",
            input_schema=SyntheticRequest.model_json_schema(),
        )
    else:
        raise AssertionError("synthetic validator should reject the value")

    rendered = str(diagnostic)
    assert "FICTIONAL_SENSITIVE_MARKER_039" not in rendered
    assert "Rejected fictional marker" not in rendered
    assert diagnostic["details"][0]["field"] == "value"
    assert diagnostic["details"][0]["code"] == "invalid_value"


def _scope_error(environment: str) -> ValidationError:
    try:
        Scope.model_validate(
            {
                "statement": "Read the fictional catalog.",
                "environment": environment,
                "targets": [
                    {
                        "label": "Storefront",
                        "allow": [{"component": "catalog", "operations": ["read"]}],
                    }
                ],
            }
        )
    except ValidationError as error:
        return error
    raise AssertionError("environment value should have been rejected")


def test_url_in_environment_names_the_limit_without_moving_the_address() -> None:
    diagnostic = validation_diagnostic(
        _scope_error("http://127.0.0.1:3000"),
        tool="start_exploration",
        input_schema=Scope.model_json_schema(),
    )
    detail = diagnostic["details"][0]
    assert detail["code"] == "prohibited_url"
    assert detail["field"] == "environment"
    assert "100" in detail["suggestion"]
    assert "another text field" in detail["suggestion"]
    assert "http://127.0.0.1:3000" not in str(diagnostic)


def test_url_in_another_field_is_not_redirected_into_environment() -> None:
    try:
        Scope.model_validate(
            {
                "statement": "Read the catalog at http://127.0.0.1:3000.",
                "environment": "Fictional storefront",
                "targets": [
                    {
                        "label": "Storefront",
                        "allow": [{"component": "catalog", "operations": ["read"]}],
                    }
                ],
            }
        )
    except ValidationError as error:
        diagnostic = validation_diagnostic(
            error, tool="start_exploration", input_schema=Scope.model_json_schema()
        )
    else:
        raise AssertionError("statement URL should have been rejected")
    detail = diagnostic["details"][0]
    assert detail["code"] == "prohibited_url"
    assert detail["field"] == "statement"
    assert "Do not move the address into environment" in detail["suggestion"]


def test_environment_length_diagnostic_states_the_maximum() -> None:
    diagnostic = validation_diagnostic(
        _scope_error("Fictional storefront " + "label " * 20),
        tool="start_exploration",
        input_schema=Scope.model_json_schema(),
    )
    detail = diagnostic["details"][0]
    assert detail["code"] == "maximum_length_exceeded"
    assert detail["field"] == "environment"
    assert "100" in detail["suggestion"]
    assert "no URL" in detail["suggestion"]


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
