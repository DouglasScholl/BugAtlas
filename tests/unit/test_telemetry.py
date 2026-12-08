import sqlite3

import pytest

import bugatlas.telemetry as telemetry_module
from bugatlas.telemetry import (
    ReportedMeasurement,
    TelemetryStore,
    TelemetryUnavailable,
    result_error_category,
    safe_json_size,
    session_id_from,
)


def test_telemetry_store_tracks_calls_and_bounds_retention(tmp_path) -> None:
    store = TelemetryStore(tmp_path / "telemetry.sqlite3")
    session_id = "SES-" + "a" * 32
    store.record_call(
        tool_name="search_bug_patterns",
        duration_ms=1.25,
        result="accepted",
        error_category=None,
        session_id=session_id,
        request_bytes=4,
        response_bytes=8,
    )
    store.record_call(
        tool_name="record_test_result",
        duration_ms=2.5,
        result="rejected",
        error_category="domain_error",
        session_id=session_id,
        request_bytes=6,
        response_bytes=None,
    )

    summary = store.summary(session_id)
    assert summary.status == "measured"
    assert summary.observed_calls == 2
    assert summary.accepted_calls == 1
    assert summary.rejected_calls == 1
    assert summary.domain_errors == 1
    assert summary.request_bytes == 10
    assert summary.response_bytes == 8
    assert [event["tool_name"] for event in store.events(session_id=session_id)] == [
        "record_test_result",
        "search_bug_patterns",
    ]


def test_external_measurements_keep_provenance_and_missing_distinct(tmp_path) -> None:
    store = TelemetryStore(tmp_path / "telemetry.sqlite3")
    store.report(
        ReportedMeasurement(
            metric="browser_calls",
            status="measured",
            value=0,
            provenance="host_reported",
        )
    )
    store.report(
        ReportedMeasurement(
            metric="model_tokens",
            status="unavailable",
            value=None,
            provenance="host_reported",
            reason="host_did_not_expose",
        )
    )
    store.report(
        ReportedMeasurement(
            metric="agent_interactions",
            status="measured",
            value=12,
            provenance="agent_reported",
        )
    )
    store.report(
        ReportedMeasurement(
            metric="network_inspections",
            status="measured",
            value=3,
            provenance="host_reported",
        )
    )
    store.report(
        ReportedMeasurement(
            metric="bugatlas_calls",
            status="measured",
            value=24,
            provenance="host_reported",
        )
    )
    store.report(
        ReportedMeasurement(
            metric="model_cost_microunits",
            status="measured",
            value=1250,
            provenance="host_reported",
            currency="USD",
        )
    )
    with sqlite3.connect(store.path) as db:
        rows = db.execute(
            "SELECT metric,status,value,provenance,reason FROM reports ORDER BY id"
        ).fetchall()
    assert rows == [
        ("browser_calls", "measured", 0, "host_reported", None),
        (
            "model_tokens",
            "unavailable",
            None,
            "host_reported",
            "host_did_not_expose",
        ),
        ("agent_interactions", "measured", 12, "agent_reported", None),
        ("network_inspections", "measured", 3, "host_reported", None),
        ("bugatlas_calls", "measured", 24, "host_reported", None),
        ("model_cost_microunits", "measured", 1250, "host_reported", None),
    ]
    assert [item["provenance"] for item in store.measurements()] == [
        "host_reported",
        "host_reported",
        "host_reported",
        "agent_reported",
        "host_reported",
        "host_reported",
    ]
    assert store.measurements(limit=10)[0]["currency"] == "USD"


def test_measured_model_cost_requires_explicit_currency() -> None:
    with pytest.raises(ValueError, match="ISO currency"):
        ReportedMeasurement(
            metric="model_cost_microunits",
            status="measured",
            value=100,
            provenance="host_reported",
        )


def test_invalid_external_measurement_is_not_written(tmp_path) -> None:
    store = TelemetryStore(tmp_path / "telemetry.sqlite3")
    with pytest.raises(ValueError, match="must not contain a value"):
        store.report(
            ReportedMeasurement(
                metric="browser_calls",
                status="unavailable",
                value=0,
                provenance="host_reported",
                reason="not_collected",
            )
        )
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 0


def test_telemetry_helpers_only_return_safe_metadata() -> None:
    assert session_id_from({"session_id": "SES-" + "b" * 32}) == "SES-" + "b" * 32
    assert session_id_from({"session_id": "not-a-session"}) is None
    assert safe_json_size({"private": "do not persist"}) == len(
        b'{"private":"do not persist"}'
    )
    assert (
        result_error_category({"isError": True, "content": ["sensitive"]})
        == "tool_error"
    )


def test_telemetry_failure_is_a_safe_degraded_state(tmp_path) -> None:
    invalid = tmp_path / "not-a-directory"
    invalid.write_text("x", encoding="utf-8")
    with pytest.raises(TelemetryUnavailable):
        TelemetryStore(invalid / "telemetry.sqlite3")


def test_retention_keeps_only_the_most_recent_bounded_events(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(telemetry_module, "MAX_EVENTS", 2)
    store = TelemetryStore(tmp_path / "telemetry.sqlite3")
    for index in range(3):
        store.record_call(
            tool_name=f"tool_{index}",
            duration_ms=0,
            result="accepted",
            error_category=None,
            session_id=None,
            request_bytes=0,
            response_bytes=0,
        )
    assert [event["tool_name"] for event in store.events(limit=10)] == [
        "tool_2",
        "tool_1",
    ]
    assert store.storage_status() == {
        "events_truncated": True,
        "measurements_truncated": False,
        "retained_events": 2,
        "retained_measurements": 0,
    }
    assert store.summary("SES-" + "a" * 32).status == "unavailable"
