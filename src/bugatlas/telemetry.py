"""Bounded, local telemetry for server-observed MCP calls and explicit reports.

Only counts, sizes, timings, safe categories and optional session IDs are stored.
Request arguments and response content are used transiently for byte counts and
are never written to the telemetry database.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Telemetry is optional, so a tool call never waits long for its file.
CALL_WAIT = 0.2
PAUSE_SECONDS = 60.0
MAX_EVENTS = 10_000
MAX_REPORTS = 2_000
MAX_TELEMETRY_BYTES = 16 * 1024 * 1024
SESSION_ID_PATTERN = re.compile(r"^SES-[0-9a-f]{32}$")

MetricName = Literal[
    "bugatlas_calls",
    "rejected_bugatlas_calls",
    "rejected_browser_calls",
    "agent_interactions",
    "browser_calls",
    "network_inspections",
    "console_inspections",
    "recovery_attempts",
    "model_tokens",
    "model_cost_microunits",
    "exploration_outcomes",
    "coverage_dimensions",
]
Provenance = Literal["host_reported", "agent_reported"]
MeasurementStatus = Literal["measured", "unavailable", "not_applicable"]
MissingReason = Literal[
    "not_provided",
    "host_did_not_expose",
    "tool_not_available",
    "not_collected",
    "measurement_failed",
    "not_in_scope",
    "not_run",
    "insufficient_data",
]


class TelemetrySummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["measured", "unavailable"]
    source: Literal["server_observed"] = "server_observed"
    snapshot_semantics: Literal[
        "persisted_at_read", "persisted_before_current_call"
    ] = "persisted_at_read"
    current_invocation: Literal["not_applicable", "in_flight_not_included"] = (
        "not_applicable"
    )
    observed_calls: int | None = Field(default=None, ge=0)
    accepted_calls: int | None = Field(default=None, ge=0)
    rejected_calls: int | None = Field(default=None, ge=0)
    validation_errors: int | None = Field(default=None, ge=0)
    domain_errors: int | None = Field(default=None, ge=0)
    unexpected_errors: int | None = Field(default=None, ge=0)
    processing_duration_ms: float | None = Field(default=None, ge=0)
    request_bytes: int | None = Field(default=None, ge=0)
    response_bytes: int | None = Field(default=None, ge=0)
    request_size_measured_calls: int | None = Field(default=None, ge=0)
    request_size_unavailable_calls: int | None = Field(default=None, ge=0)
    response_size_measured_calls: int | None = Field(default=None, ge=0)
    response_size_unavailable_calls: int | None = Field(default=None, ge=0)
    response_size_unavailable_reasons: dict[str, int] | None = None
    unavailable_reason: str | None = None


class ReportedMeasurement(BaseModel):
    """An explicitly supplied external measurement, aligned with benchmark statuses."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    metric: MetricName
    status: MeasurementStatus
    value: int | None = Field(default=None, ge=0, le=2**53)
    provenance: Provenance
    session_id: str | None = None
    reason: MissingReason | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")

    @model_validator(mode="after")
    def cost_currency(self) -> ReportedMeasurement:
        if self.metric == "model_cost_microunits" and self.status == "measured":
            if self.currency is None:
                raise ValueError("Measured model cost needs an ISO currency code.")
        elif self.currency is not None:
            raise ValueError("Currency is valid only for measured model cost.")
        return self


class TelemetryStore:
    """Independent bounded SQLite store; telemetry never participates in session writes."""

    def __init__(self, path: Path) -> None:
        self.path = path.expanduser().resolve()
        self.session_resolver: Callable[[str], bool] | None = None
        self._pending_event_recording_failures = 0
        self._paused_until = 0.0
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with sqlite3.connect(self.path, timeout=2) as db:
                os.chmod(self.path, 0o600)
                db.execute("PRAGMA journal_mode=DELETE")
                db.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY,
                        timestamp TEXT NOT NULL,
                        tool_name TEXT NOT NULL,
                        duration_ms REAL NOT NULL,
                        result TEXT NOT NULL CHECK(result IN ('accepted','rejected')),
                        error_category TEXT,
                        session_id TEXT,
                        request_bytes INTEGER,
                        response_bytes INTEGER,
                        response_bytes_reason TEXT
                    );
                    CREATE INDEX IF NOT EXISTS events_session ON events(session_id, id);
                    CREATE TABLE IF NOT EXISTS reports (
                        id INTEGER PRIMARY KEY,
                        timestamp TEXT NOT NULL,
                        metric TEXT NOT NULL,
                        status TEXT NOT NULL,
                        value INTEGER,
                        currency TEXT,
                        provenance TEXT NOT NULL,
                        session_id TEXT,
                        reason TEXT
                    );
                    CREATE INDEX IF NOT EXISTS reports_session ON reports(session_id, id);
                    CREATE TABLE IF NOT EXISTS store_state (
                        id INTEGER PRIMARY KEY CHECK(id=1),
                        events_truncated INTEGER NOT NULL DEFAULT 0,
                        reports_truncated INTEGER NOT NULL DEFAULT 0,
                        event_recording_failures INTEGER NOT NULL DEFAULT 0
                    );
                    INSERT OR IGNORE INTO store_state(id) VALUES(1);
                    """
                )
                report_columns = {
                    row[1] for row in db.execute("PRAGMA table_info(reports)")
                }
                if "currency" not in report_columns:
                    db.execute("ALTER TABLE reports ADD COLUMN currency TEXT")
                event_columns = {
                    row[1] for row in db.execute("PRAGMA table_info(events)")
                }
                if "response_bytes_reason" not in event_columns:
                    db.execute(
                        "ALTER TABLE events ADD COLUMN response_bytes_reason TEXT"
                    )
                    db.execute(
                        "UPDATE events SET response_bytes_reason='legacy_unavailable_reason' WHERE response_bytes IS NULL"
                    )
                state_columns = {
                    row[1] for row in db.execute("PRAGMA table_info(store_state)")
                }
                if "event_recording_failures" not in state_columns:
                    db.execute(
                        "ALTER TABLE store_state ADD COLUMN event_recording_failures INTEGER NOT NULL DEFAULT 0"
                    )
                db.commit()
            self.cleanup()
        except (OSError, sqlite3.Error) as error:
            raise TelemetryUnavailable("Telemetry storage is unavailable.") from error

    def record_call(
        self,
        *,
        tool_name: str,
        duration_ms: float,
        result: Literal["accepted", "rejected"],
        error_category: str | None,
        session_id: str | None,
        request_bytes: int | None,
        response_bytes: int | None,
        response_bytes_reason: str | None = None,
    ) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", tool_name):
            tool_name = "unknown"
        if session_id is not None and not SESSION_ID_PATTERN.fullmatch(session_id):
            session_id = None
        if time.monotonic() < self._paused_until:
            self._pending_event_recording_failures += 1
            raise TelemetryUnavailable("Telemetry is paused after a locked write.")
        try:
            with sqlite3.connect(self.path, timeout=CALL_WAIT) as db:
                if self._pending_event_recording_failures:
                    cursor = db.execute(
                        "UPDATE store_state SET event_recording_failures=event_recording_failures+? WHERE id=1",
                        (self._pending_event_recording_failures,),
                    )
                    if cursor.rowcount != 1:
                        raise sqlite3.OperationalError(
                            "Telemetry state row is unavailable."
                        )
                db.execute(
                    "INSERT INTO events(timestamp,tool_name,duration_ms,result,error_category,session_id,request_bytes,response_bytes,response_bytes_reason) VALUES(?,?,?,?,?,?,?,?,?)",
                    (
                        datetime.now(UTC).isoformat(),
                        tool_name,
                        max(0.0, duration_ms),
                        result,
                        error_category,
                        session_id,
                        request_bytes,
                        response_bytes,
                        response_bytes_reason,
                    ),
                )
                db.commit()
        except sqlite3.Error as error:
            self._pending_event_recording_failures += 1
            if getattr(error, "sqlite_errorcode", 0) in {
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            }:
                # Another process holds the file: waiting again on every call would
                # slow the tools. The failure stays counted and is saved later.
                self._paused_until = time.monotonic() + PAUSE_SECONDS
            else:
                self._persist_pending_event_recording_failures()
            raise TelemetryUnavailable("Telemetry write failed.") from error
        self._pending_event_recording_failures = 0
        self.cleanup(CALL_WAIT)

    def report(self, measurement: ReportedMeasurement) -> None:
        if measurement.session_id is not None and not SESSION_ID_PATTERN.fullmatch(
            measurement.session_id
        ):
            raise ValueError("Invalid session association.")
        if measurement.session_id is not None and (
            self.session_resolver is None
            or not self.session_resolver(measurement.session_id)
        ):
            raise ValueError("External report session is not known to BugAtlas.")
        if measurement.status == "measured" and measurement.value is None:
            raise ValueError("A measured value is required.")
        if measurement.status != "measured" and measurement.value is not None:
            raise ValueError("Unavailable measurements must not contain a value.")
        if measurement.status != "measured" and not measurement.reason:
            raise ValueError("Unavailable measurements need a reason.")
        try:
            with sqlite3.connect(self.path, timeout=2) as db:
                db.execute(
                    "INSERT INTO reports(timestamp,metric,status,value,currency,provenance,session_id,reason) VALUES(?,?,?,?,?,?,?,?)",
                    (
                        datetime.now(UTC).isoformat(),
                        measurement.metric,
                        measurement.status,
                        measurement.value,
                        measurement.currency,
                        measurement.provenance,
                        measurement.session_id,
                        measurement.reason,
                    ),
                )
                db.commit()
            self.cleanup()
        except sqlite3.Error as error:
            raise TelemetryUnavailable("Telemetry write failed.") from error

    def summary(self, session_id: str) -> TelemetrySummary:
        if not SESSION_ID_PATTERN.fullmatch(session_id):
            raise ValueError("Invalid session association.")
        try:
            with sqlite3.connect(self.path, timeout=2) as db:
                row = db.execute(
                    "SELECT COUNT(*), SUM(result='accepted'), SUM(result='rejected'), SUM(error_category='validation_error'), SUM(error_category='domain_error'), SUM(error_category IN ('tool_error','unknown_tool')), SUM(duration_ms), SUM(request_bytes), SUM(response_bytes), SUM(request_bytes IS NOT NULL), SUM(request_bytes IS NULL), SUM(response_bytes IS NOT NULL), SUM(response_bytes IS NULL) FROM events WHERE session_id=?",
                    (session_id,),
                ).fetchone()
                unavailable_reasons = db.execute(
                    "SELECT COALESCE(response_bytes_reason,'reason_unrecorded') AS reason,COUNT(*) FROM events WHERE session_id=? AND response_bytes IS NULL GROUP BY reason ORDER BY reason",
                    (session_id,),
                ).fetchall()
                state = db.execute(
                    "SELECT events_truncated,event_recording_failures FROM store_state WHERE id=1"
                ).fetchone()
        except sqlite3.Error as error:
            raise TelemetryUnavailable("Telemetry read failed.") from error
        assert state is not None
        truncated = state[0]
        if truncated:
            return unavailable_summary("retention_window_exceeded")
        if self._pending_event_recording_failures or state[1]:
            return unavailable_summary("event_recording_incomplete")
        assert row is not None
        if row[0] == 0:
            return unavailable_summary("no_session_events")
        return TelemetrySummary(
            status="measured",
            observed_calls=row[0],
            accepted_calls=row[1] or 0,
            rejected_calls=row[2] or 0,
            validation_errors=row[3] or 0,
            domain_errors=row[4] or 0,
            unexpected_errors=row[5] or 0,
            processing_duration_ms=round(row[6] or 0.0, 3),
            request_bytes=row[7],
            response_bytes=row[8],
            request_size_measured_calls=row[9] or 0,
            request_size_unavailable_calls=row[10] or 0,
            response_size_measured_calls=row[11] or 0,
            response_size_unavailable_calls=row[12] or 0,
            response_size_unavailable_reasons=dict(unavailable_reasons),
        )

    def events(
        self, *, limit: int = 100, session_id: str | None = None
    ) -> tuple[dict[str, object], ...]:
        """Read-only Inspector interface. Returns metadata only, never payloads."""
        if not 1 <= limit <= 500:
            raise ValueError("Limit must be from 1 to 500.")
        sql = "SELECT id,timestamp,tool_name,duration_ms,result,error_category,session_id,request_bytes,response_bytes,response_bytes_reason FROM events"
        args: tuple[object, ...] = ()
        if session_id is not None:
            if not SESSION_ID_PATTERN.fullmatch(session_id):
                raise ValueError("Invalid session association.")
            sql += " WHERE session_id=?"
            args = (session_id,)
        sql += " ORDER BY id DESC LIMIT ?"
        args += (limit,)
        try:
            with sqlite3.connect(self.path, timeout=2) as db:
                db.row_factory = sqlite3.Row
                return tuple(dict(row) for row in db.execute(sql, args))
        except sqlite3.Error as error:
            raise TelemetryUnavailable("Telemetry read failed.") from error

    def measurements(
        self, *, limit: int = 100, session_id: str | None = None
    ) -> tuple[dict[str, object], ...]:
        """Read explicit host/agent reports without merging them with server events."""
        if not 1 <= limit <= 500:
            raise ValueError("Limit must be from 1 to 500.")
        sql = "SELECT id,timestamp,metric,status,value,currency,provenance,session_id,reason FROM reports"
        args: tuple[object, ...] = ()
        if session_id is not None:
            if not SESSION_ID_PATTERN.fullmatch(session_id):
                raise ValueError("Invalid session association.")
            sql += " WHERE session_id=?"
            args = (session_id,)
        sql += " ORDER BY id DESC LIMIT ?"
        args += (limit,)
        try:
            with sqlite3.connect(self.path, timeout=2) as db:
                db.row_factory = sqlite3.Row
                return tuple(dict(row) for row in db.execute(sql, args))
        except sqlite3.Error as error:
            raise TelemetryUnavailable("Telemetry read failed.") from error

    def storage_status(self) -> dict[str, bool | int]:
        """Expose bounded-store completeness state to local read-only consumers."""
        try:
            with sqlite3.connect(self.path, timeout=2) as db:
                state = db.execute(
                    "SELECT events_truncated,reports_truncated,event_recording_failures FROM store_state WHERE id=1"
                ).fetchone()
                counts = db.execute(
                    "SELECT (SELECT COUNT(*) FROM events),(SELECT COUNT(*) FROM reports)"
                ).fetchone()
        except sqlite3.Error as error:
            raise TelemetryUnavailable("Telemetry read failed.") from error
        assert state is not None and counts is not None
        return {
            "events_truncated": bool(state[0]),
            "measurements_truncated": bool(state[1]),
            "events_recording_failed": bool(
                state[2] or self._pending_event_recording_failures
            ),
            "event_recording_failures": (
                state[2] + self._pending_event_recording_failures
            ),
            "retained_events": counts[0],
            "retained_measurements": counts[1],
        }

    def cleanup(self, wait: float = 2.0) -> None:
        try:
            with sqlite3.connect(self.path, timeout=wait) as db:
                event_count = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                report_count = db.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
                if event_count > MAX_EVENTS:
                    db.execute("UPDATE store_state SET events_truncated=1 WHERE id=1")
                if report_count > MAX_REPORTS:
                    db.execute("UPDATE store_state SET reports_truncated=1 WHERE id=1")
                db.execute(
                    "DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT ?)",
                    (MAX_EVENTS,),
                )
                db.execute(
                    "DELETE FROM reports WHERE id NOT IN (SELECT id FROM reports ORDER BY id DESC LIMIT ?)",
                    (MAX_REPORTS,),
                )
                db.commit()
            if self.path.stat().st_size > MAX_TELEMETRY_BYTES:
                with sqlite3.connect(self.path, timeout=wait) as db:
                    db.execute("PRAGMA journal_mode=DELETE")
                    db.execute("VACUUM")
                if self.path.stat().st_size > MAX_TELEMETRY_BYTES:
                    raise TelemetryUnavailable(
                        "Telemetry storage reached its size limit."
                    )
        except (OSError, sqlite3.Error) as error:
            raise TelemetryUnavailable("Telemetry cleanup failed.") from error

    def _persist_pending_event_recording_failures(self) -> None:
        pending = self._pending_event_recording_failures
        if not pending:
            return
        try:
            with sqlite3.connect(self.path, timeout=CALL_WAIT) as db:
                cursor = db.execute(
                    "UPDATE store_state SET event_recording_failures=event_recording_failures+? WHERE id=1",
                    (pending,),
                )
                if cursor.rowcount != 1:
                    return
                db.commit()
        except sqlite3.Error:
            return
        self._pending_event_recording_failures = 0


class TelemetryUnavailable(RuntimeError):
    """Safe indication that optional telemetry could not be read or written."""


def safe_json_size(value: object) -> int | None:
    try:
        value = _json_ready(value)
        return len(
            json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()
        )
    except (TypeError, ValueError):
        return None


def _json_ready(value: object) -> object:
    if isinstance(value, BaseModel):
        return _json_ready(value.model_dump(mode="json"))
    if isinstance(value, Mapping):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_ready(item) for item in value]
    return value


def session_id_from(value: object) -> str | None:
    """Extract only a validated session identifier from shallow tool data."""
    if isinstance(value, Mapping):
        for key in ("session_id", "resume_session_id", "id"):
            candidate = value.get(key)
            if isinstance(candidate, str) and SESSION_ID_PATTERN.fullmatch(candidate):
                return candidate
        for key in ("session", "request", "result"):
            nested = value.get(key)
            found = session_id_from(nested)
            if found:
                return found
    if isinstance(value, BaseModel):
        return session_id_from(value.model_dump(mode="json"))
    if isinstance(value, (list, tuple)):
        for item in value:
            found = session_id_from(item)
            if found:
                return found
    return None


def elapsed_ms(started: float) -> float:
    return (time.perf_counter() - started) * 1000


def unavailable_summary(
    reason: str = "telemetry_storage_unavailable",
) -> TelemetrySummary:
    return TelemetrySummary(
        status="unavailable",
        observed_calls=None,
        accepted_calls=None,
        rejected_calls=None,
        validation_errors=None,
        domain_errors=None,
        processing_duration_ms=None,
        request_bytes=None,
        response_bytes=None,
        request_size_measured_calls=None,
        response_size_measured_calls=None,
        unavailable_reason=reason,
    )


def telemetry_summary_for_call(
    telemetry: TelemetryStore | None, session_id: str
) -> TelemetrySummary:
    """Build a safe pre-persistence snapshot for a tool response."""
    if telemetry is None:
        summary = unavailable_summary("telemetry_storage_unavailable")
    else:
        try:
            summary = telemetry.summary(session_id)
        except TelemetryUnavailable:
            summary = unavailable_summary("telemetry_storage_unavailable")
        except Exception:  # noqa: BLE001 -- optional telemetry cannot change workflow result
            summary = unavailable_summary("summary_construction_failed")
    return summary.model_copy(
        update={
            "snapshot_semantics": "persisted_before_current_call",
            "current_invocation": "in_flight_not_included",
        }
    )


def enrich_session_report[ReportT: BaseModel](
    report: ReportT, telemetry: TelemetryStore | None
) -> ReportT:
    """Attach the common call snapshot to a report's checkpoint, if available."""
    checkpoint = getattr(report, "checkpoint", None)
    if not isinstance(checkpoint, BaseModel):
        return report
    session = getattr(checkpoint, "session", None)
    session_id = getattr(session, "id", None)
    if not isinstance(session_id, str):
        return report
    enriched_checkpoint = checkpoint.model_copy(
        update={"telemetry": telemetry_summary_for_call(telemetry, session_id)}
    )
    return report.model_copy(update={"checkpoint": enriched_checkpoint})


def error_category(error: BaseException) -> str:
    message = str(error)
    if "invalid_arguments" in message or "validation" in type(error).__name__.lower():
        return "validation_error"
    if any(
        marker in message
        for marker in (
            "session_not_found",
            "out_of_scope",
            "revision_conflict",
            "invalid_finding",
            "invalid_discovery_evidence",
            "observation_not_found",
            "candidate_unknown",
            "candidate_not_eligible",
            "investigation_not_found",
            "unknown_identifier",
            "invalid_context",
            "invalid_exploration",
            "authorization_conflict",
            "stale_revision",
            "future_revision",
        )
    ):
        return "domain_error"
    if "authorization_" in message:
        return "domain_error"
    if "Unknown tool" in message:
        return "unknown_tool"
    return "tool_error"


def result_error_category(value: object) -> str | None:
    """Inspect only the protocol error bit, never response text, for failure status."""
    if isinstance(value, Mapping):
        if value.get("isError") is True or value.get("is_error") is True:
            return "tool_error"
        content = value.get("content")
        if isinstance(content, (tuple, list)) and any(
            getattr(block, "isError", False) or getattr(block, "is_error", False)
            for block in content
        ):
            return "tool_error"
    return None
