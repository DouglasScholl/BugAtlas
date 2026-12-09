"""Typed local session tools over the shared domain service."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import cache

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import ValidationError

from .diagnostics import domain_diagnostic, tool_error_message
from .sessions.models import (
    Checkpoint,
    ContextChange,
    Coverage,
    CreateSession,
    Detail,
    FindingWrite,
    ManageInvestigation,
    PageLimit,
    PageOffset,
    Receipt,
    Recommendation,
    RequestID,
    Revision,
    SessionID,
    SessionReport,
    SessionSummary,
    StatusChange,
    TestResult,
)
from .sessions.service import SessionService
from .sessions.store import SessionError
from .telemetry import (
    TelemetryStore,
    TelemetrySummary,
    TelemetryUnavailable,
    unavailable_summary,
)

READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
WRITE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False
)


def register_session_tools(
    app: FastMCP,
    factory: Callable[[], SessionService],
    telemetry: TelemetryStore | None = None,
) -> None:
    service = cache(factory)

    def telemetry_summary(session_id: str) -> TelemetrySummary:
        if telemetry is None:
            return unavailable_summary()
        try:
            return telemetry.summary(session_id)
        except TelemetryUnavailable:
            return unavailable_summary()

    @contextmanager
    def configured_session(tool: str) -> Iterator[SessionService]:
        try:
            yield service()
        except SessionError as error:
            raise ToolError(
                tool_error_message(domain_diagnostic(error, tool=tool))
            ) from None
        except ValidationError:
            raise ToolError(
                "invalid_session_data: Check the argument schema or verify the stored data."
            ) from None

    @app.tool(annotations=WRITE)
    def create_test_session(session: CreateSession, request_id: RequestID) -> Receipt:
        """Create a session with an objective, charter, scope environment and context summary.

        Targets, seeds, constraints and budget are optional. Begin with known context;
        unknown characteristics can be added later without changing authorization.
        """
        with configured_session("create_test_session") as service:
            return service.create(session, request_id)

    @app.tool(annotations=READ)
    def get_test_session(session_id: SessionID) -> SessionSummary:
        """Read a session's status and current revision before making a write."""
        with configured_session("get_test_session") as service:
            return service.show(session_id)

    @app.tool(annotations=WRITE)
    def update_session_context(session_id: SessionID, change: ContextChange) -> Receipt:
        """Append a progressive context patch within the original authorization.

        Omitted fields are preserved. Use replace_context only for an intentional reset.
        """
        with configured_session("update_session_context") as service:
            return service.update_context(session_id, change)

    @app.tool(annotations=WRITE)
    def manage_investigation(
        session_id: SessionID, change: ManageInvestigation
    ) -> Receipt:
        """Register an opportunity-backed investigation or change its progress state.

        Read a current checkpoint for an opportunity ID before registering. It includes
        current gaps, recommendations and budget; use coverage only when denominators matter.
        """
        with configured_session("manage_investigation") as service:
            return service.manage_investigation(session_id, change)

    @app.tool(annotations=WRITE)
    def record_test_result(session_id: SessionID, result: TestResult) -> Receipt:
        """Record an outcome and sanitized evidence handles for a started investigation."""
        with configured_session("record_test_result") as service:
            return service.record_result(session_id, result)

    @app.tool(annotations=WRITE)
    def record_finding(session_id: SessionID, finding: FindingWrite) -> Receipt:
        """Store one structured finding backed by its linked investigation."""
        with configured_session("record_finding") as service:
            return service.record_finding(session_id, finding)

    @app.tool(annotations=READ)
    def get_exploration_coverage(session_id: SessionID) -> Coverage:
        """Read current opportunity coverage and explicit denominators."""
        with configured_session("get_exploration_coverage") as service:
            return service.coverage(session_id)

    @app.tool(annotations=READ)
    def suggest_next_investigation(
        session_id: SessionID, limit: PageLimit = 5
    ) -> tuple[Recommendation, ...]:
        """Rank scoped opportunities by contextual value, impact, readiness and estimated effort. A checkpoint already includes these recommendations."""
        with configured_session("suggest_next_investigation") as service:
            return service.recommendations(session_id, limit)

    @app.tool(annotations=WRITE)
    def manage_session_status(session_id: SessionID, change: StatusChange) -> Receipt:
        """Move the session to an allowed lifecycle state with a rationale."""
        with configured_session("manage_session_status") as service:
            return service.change_status(session_id, change)

    @app.tool(annotations=READ)
    def get_session_checkpoint(
        session_id: SessionID, known_revision: Revision | None = None
    ) -> Checkpoint:
        """Read current context, gaps, budget and recommendations in one call; identify changes since known_revision."""
        with configured_session("get_session_checkpoint") as service:
            checkpoint = service.checkpoint(session_id, known_revision)
            return checkpoint.model_copy(
                update={"telemetry": telemetry_summary(session_id)}
            )

    @app.tool(annotations=READ)
    def generate_session_report(
        session_id: SessionID,
        detail: Detail = "compact",
        limit: PageLimit = 5,
        offset: PageOffset = 0,
    ) -> SessionReport:
        """Return a structured compact, detailed, defect or handoff report."""
        with configured_session("generate_session_report") as service:
            report = service.report(session_id, detail, limit=limit, offset=offset)
            return report.model_copy(
                update={
                    "checkpoint": report.checkpoint.model_copy(
                        update={"telemetry": telemetry_summary(session_id)}
                    )
                }
            )
