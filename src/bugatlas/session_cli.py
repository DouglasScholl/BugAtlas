"""Local session commands, including explicit portable files and deletion."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from .heuristic_engine import HeuristicEngine
from .knowledge import CatalogValidationError
from .paths import knowledge_dir
from .retrieval import Retrieval
from .retrieval_index import IndexError as RetrievalIndexError
from .retrieval_index import fingerprint
from .sessions.models import (
    ContextChange,
    CreateSession,
    FindingWrite,
    ManageInvestigation,
    PageLimit,
    PageOffset,
    RequestID,
    Revision,
    SessionID,
    SessionReport,
    StatusChange,
    TestResult,
    credential_paths,
)
from .sessions.observations import ObservationBatch
from .sessions.offers import APPLICATION_ID as OFFERS_ID
from .sessions.offers import ROUTINE3_ID as OFFERS3_ID
from .sessions.offers import OfferStore
from .sessions.service import MAX_EXPORT_BYTES, SessionService
from .sessions.store import (
    ROUTINE3_ID,
    SessionError,
    default_store,
    has_database_id,
    routine3_store,
)

NO_CREATION_FINGERPRINT = "0" * 64


def add_session_commands(
    modules: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    root = modules.add_parser("sessions", help="Manage local exploratory sessions")
    root.add_argument("--store", type=Path)
    root.add_argument(
        "--tool-profile",
        choices=("routine-3",),
        help="Use the default database of this profile (list, show, report, export, delete)",
    )
    root.add_argument(
        "--offer-store",
        type=Path,
        help="Suggestion cache to clear on delete, when it is not beside the sessions",
    )
    root.add_argument("--root", type=Path, default=knowledge_dir())
    root.add_argument("--index", type=Path)
    actions = root.add_subparsers(dest="action", required=True)
    for action in (
        "create",
        "list",
        "show",
        "activate",
        "pause",
        "resume",
        "block",
        "complete",
        "cancel",
        "context",
        "observe",
        "observations",
        "relationships",
        "observation-summary",
        "investigation",
        "result",
        "finding",
        "coverage",
        "recommendations",
        "checkpoint",
        "report",
        "export",
        "import",
        "delete",
    ):
        parser = actions.add_parser(action)
        parser.add_argument("--format", choices=("json", "markdown"), default="json")
        if action not in {"create", "list", "import"}:
            parser.add_argument("session_id")
        if action in {
            "create",
            "context",
            "observe",
            "investigation",
            "result",
            "finding",
            "export",
            "import",
        }:
            parser.add_argument("--file", type=Path, required=True)
        changes = {"activate", "pause", "resume", "block", "complete", "cancel"}
        if action in changes | {"create"}:
            parser.add_argument("--request-id", required=True)
        if action in changes | {"delete"}:
            parser.add_argument("--revision", type=int, required=True)
        if action in changes:
            parser.add_argument("--reason", required=True)
        if action == "delete":
            parser.add_argument("--confirm", required=True)
            parser.add_argument(
                "--sessions-only",
                action="store_true",
                help="Delete even if the suggestion cache cannot be found; its text stays",
            )
        if action in {"list", "recommendations", "report"}:
            parser.add_argument("--limit", type=int, default=5)
        if action in {"list", "report"}:
            parser.add_argument("--offset", type=int, default=0)
        if action == "checkpoint":
            parser.add_argument("--known-revision", type=int)
        if action == "report":
            parser.add_argument(
                "--detail",
                choices=("compact", "detailed", "handoff", "defects"),
                default="compact",
            )


def _file(path: Path, limit: int) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise SessionError(
            "input_limit", "The supplied local file exceeds the supported size."
        )
    return data


def _incoming(path: Path) -> bytes:
    """A file of new session data: refused before parsing if it carries a credential."""
    data = _file(path, 65_536)
    try:
        found = credential_paths(json.loads(data))
    except ValueError:
        return data  # The model reports malformed JSON.
    if found:
        raise SessionError(
            "prohibited_credential_like_content",
            "Remove the credential at "
            + ".".join(
                # Keys come from the file, so they may carry the secret themselves.
                part
                if re.fullmatch(r"[a-z_]{1,40}|[0-9]{1,6}", part)
                else "<invalid-key>"
                for part in map(str, found[0])
            )
            + " and describe the issue without secret values.",
        )
    return data


def _store_path(args: argparse.Namespace) -> Path:
    if args.store is not None:
        return Path(args.store)
    if args.tool_profile and not os.environ.get("BUGATLAS_SESSION_STORE"):
        path = routine3_store()
        if not path.exists():
            raise SessionError("store_not_found", f"No routine-3 sessions at {path}.")
        return path
    return default_store()


def _forget_offers(args: argparse.Namespace, sessions: Path) -> OfferStore | None:
    """The suggestion cache that keeps facts of the session about to be deleted."""
    routine3 = has_database_id(sessions, ROUTINE3_ID)
    named = args.offer_store or os.environ.get("BUGATLAS_OFFER_STORE")
    path = (
        Path(named).expanduser()
        if named
        else sessions.with_name(
            "offers-routine-3.sqlite3" if routine3 else "offers.sqlite3"
        )
    )
    if has_database_id(path, OFFERS3_ID if routine3 else OFFERS_ID):
        return OfferStore(path, routine3=routine3)
    # Every routine-3 server keeps a cache; the other profiles may never have had one.
    if (routine3 or named) and not args.sessions_only:
        raise SessionError(
            "offer_store_not_found",
            f"No suggestion cache for this profile at {path}, and it keeps text of the "
            "session. Nothing was deleted. Name it with --offer-store before the action, or "
            "add --sessions-only to leave it.",
        )
    return None


def _engine(args: argparse.Namespace) -> SessionService:
    path = _store_path(args)
    retrieval = None
    planner = None
    digest = NO_CREATION_FINGERPRINT
    if args.action in {"create", "recommendations", "checkpoint", "report"}:
        try:
            retrieval = Retrieval(args.root, args.index)
            digest = fingerprint(retrieval.catalog)
            if path.resolve() == retrieval.index:
                raise SessionError(
                    "invalid_store",
                    "Choose separate session and knowledge database paths.",
                )
            if args.action != "create":
                if retrieval.get_index_status().state != "valid":
                    retrieval.build_index()
                if (args.root / "rules").is_dir():
                    planner = HeuristicEngine(args.root, retrieval)
        except (CatalogValidationError, RetrievalIndexError, OSError):
            if args.action == "create":
                raise
            retrieval = None
            planner = None
    # Reading and deleting may follow a v3 database. Its writes stay with the server.
    routine3 = args.action in {
        "list",
        "show",
        "report",
        "export",
        "delete",
    } and has_database_id(path, ROUTINE3_ID)
    return SessionService(
        path, digest, retrieval=retrieval, planner=planner, routine3=routine3
    )


def _markdown(value: Any) -> str:
    return re.sub(r"([\\`*_{}\[\]()#+.!|<>])", r"\\\1", str(value))


def markdown_report(report: SessionReport) -> str:
    checkpoint = report.checkpoint
    summary = checkpoint.session
    lines = [
        f"# {_markdown(summary.objective)}",
        "",
        f"Session `{summary.id}`, revision {summary.revision}, state **{summary.status}**",
        "",
        f"**Authorized environment** {_markdown(checkpoint.scope.environment)}",
        "",
        f"**Charter** {_markdown(checkpoint.charter)}",
    ]
    if checkpoint.completion_rationale:
        lines.extend(
            [
                "",
                f"**Completion rationale** {_markdown(checkpoint.completion_rationale)}",
            ]
        )
    lines.extend(["", "## Scope and constraints", ""])
    for target in checkpoint.scope.targets:
        lines.append(
            f"- {_markdown(target.label)}. Operations {_markdown(', '.join(target.operations))}, components {_markdown(', '.join(target.components))}."
        )
        if target.conditions:
            lines.append(f"  Conditions {_markdown(', '.join(target.conditions))}.")
        if target.conditions_by_component:
            for component in target.components:
                own = [c for owner, c in target.row_conditions if owner == component]
                if component in target.row_condition_discovery:
                    own.append("newly observed ones")
                lines.append(
                    f"  On {_markdown(component)} only {_markdown(', '.join(own) or 'none')}."
                )
    for dimension, items in (
        ("targets", checkpoint.scope.excluded_targets),
        ("operations", checkpoint.scope.excluded_operations),
        ("conditions", checkpoint.scope.excluded_conditions),
    ):
        if items:
            lines.append(f"- Excluded {dimension} {_markdown(', '.join(items))}.")
    lines.extend(
        f"- {_markdown(note)}"
        for note in (*checkpoint.scope.exclusions, *checkpoint.constraints)
    )
    lines.extend(["", "## Coverage and budget", ""])
    for label, metric in (
        (
            "Evaluated / applicable opportunities",
            report.coverage.applicable_opportunities,
        ),
        (
            "Finished / registered investigations",
            report.coverage.investigation_completion,
        ),
        (
            "Structurally complete / evaluated outcomes",
            report.coverage.structural_evidence,
        ),
    ):
        ratio = (
            f"{metric.numerator} / {metric.denominator}"
            if metric.ratio is not None
            else "Unavailable"
        )
        lines.append(f"- {label} — {ratio}")
    for label, meter in (
        ("Investigations", checkpoint.budget.investigations),
        ("Hypotheses", checkpoint.budget.hypotheses),
        ("Active seconds", checkpoint.budget.active_seconds),
        ("Interactions", checkpoint.budget.interactions),
    ):
        if meter.limit is not None or meter.used:
            remaining = meter.remaining if meter.remaining is not None else "Unbounded"
            lines.append(
                f"- {label} — {meter.used} used, {remaining} remaining ({meter.source} reported)."
            )
    lines.extend(
        [
            "",
            "## Current context and handoff",
            "",
            _markdown(checkpoint.current_context.context.summary),
            "",
        ]
    )
    lines.extend(f"- {_markdown(note)}" for note in checkpoint.unresolved_questions)
    lines.extend(f"- {_markdown(item.reason)}" for item in checkpoint.recommendations)
    if checkpoint.gaps:
        lines.extend(["", "### Coverage gaps", ""])
        lines.extend(
            f"- `{gap.id}` {gap.status}, {_markdown(gap.surface.target)} / {_markdown(gap.surface.operation)}."
            for gap in checkpoint.gaps
        )
    if report.investigations or checkpoint.active or checkpoint.completed:
        lines.extend(["", "## Investigations", ""])
        if report.detail == "detailed":
            for detail in report.investigations:
                lines.extend(
                    [
                        f"### {_markdown(detail.spec.hypothesis)}",
                        "",
                        f"- `{detail.id}` {detail.status}, {detail.outcome}, context revision {detail.context_revision}.",
                        f"- Oracle — {_markdown(detail.spec.oracle or 'Unavailable')}",
                        f"- Oracle source — {_markdown(detail.spec.oracle_source or 'Unavailable')}",
                        f"- Hypothesis source — {detail.spec.source.kind}",
                        *(
                            f"- Observation — {_markdown(note)}"
                            for note in detail.observations
                        ),
                        *(
                            f"- Evidence `{note.reference}` — {_markdown(note.observation)}"
                            for note in detail.evidence
                        ),
                        "",
                    ]
                )
        else:
            lines.extend(
                f"- `{item.id}` {item.status}, {item.outcome}. {_markdown(item.hypothesis)}"
                for item in (*checkpoint.active, *checkpoint.completed)
            )
    if report.findings or checkpoint.findings:
        lines.extend(["", "## Findings", ""])
        if not report.findings:
            lines.extend(
                f"- `{item.id}` {item.classification}. {_markdown(item.title)}"
                for item in checkpoint.findings
            )
        for finding in report.findings:
            item_report = finding.report
            lines.extend(
                [
                    f"### {_markdown(item_report.title)}",
                    "",
                    f"- Classification — {item_report.classification}",
                    f"- Actual behavior — {_markdown(item_report.actual_behavior)}",
                    f"- Expected behavior — {_markdown(item_report.expected_behavior or 'Unavailable')}",
                    f"- Oracle source — {_markdown(item_report.oracle_source or 'Unavailable')}",
                    f"- Confidence — {item_report.confidence}. {_markdown(item_report.confidence_rationale)}",
                    f"- Impact — {_markdown(item_report.potential_impact or 'Unavailable')}",
                    f"- Severity — {_markdown(item_report.severity or 'Unspecified')}. {_markdown(item_report.severity_rationale or '')}",
                    f"- Reproducibility — {_markdown(item_report.reproducibility or 'Unavailable')}",
                    f"- Environment — {_markdown(item_report.environment or checkpoint.scope.environment)}",
                    *(
                        f"- {label} — {_markdown(note)}"
                        for label, notes in (
                            ("Precondition", item_report.preconditions),
                            ("Test data", item_report.test_data),
                            ("Knowledge", item_report.knowledge_ids),
                            ("Limitation", item_report.limitations),
                            ("Business question", item_report.business_questions),
                        )
                        for note in notes
                    ),
                    *(
                        f"{index}. {_markdown(step)}"
                        for index, step in enumerate(item_report.steps, start=1)
                    ),
                    *(
                        f"- `{note.reference}` {_markdown(note.observation)}"
                        for note in item_report.evidence
                    ),
                    "",
                ]
            )
    if report.detail == "detailed":
        lines.extend(["", "## Activity page", ""])
        lines.extend(
            f"- Revision {event.revision}. {event.kind}. {_markdown(event.note or '')}"
            for event in report.activities
        )
    if report.has_more:
        lines.extend(["", "Additional records are available with pagination."])
    return "\n".join(lines)


def _print(value: object, output: str) -> None:
    if output == "markdown":
        if not isinstance(value, SessionReport):
            raise SessionError(
                "invalid_format", "Use Markdown with the report command."
            )
        print(markdown_report(value))
    else:
        print(TypeAdapter(type(value)).dump_json(value).decode())


def _run(args: argparse.Namespace, service: SessionService) -> object:
    action = args.action
    if action == "list":
        return service.list(
            TypeAdapter(PageLimit).validate_python(args.limit),
            TypeAdapter(PageOffset).validate_python(args.offset),
        )
    if action == "create":
        return service.create(
            CreateSession.model_validate_json(_incoming(args.file)),
            TypeAdapter(RequestID).validate_python(args.request_id),
        )
    if action == "import":
        return service.import_bundle(_file(args.file, MAX_EXPORT_BYTES))
    key = TypeAdapter(SessionID).validate_python(args.session_id)
    if action == "show":
        return service.show(key)
    statuses = {
        "activate": "active",
        "resume": "active",
        "pause": "paused",
        "block": "blocked",
        "complete": "completed",
        "cancel": "cancelled",
    }
    if action in statuses:
        if credential_paths(args.reason):
            raise SessionError(
                "prohibited_credential_like_content",
                "Remove the credential from --reason.",
            )
        change = StatusChange.model_validate(
            {
                "status": statuses[action],
                "expected_revision": args.revision,
                "request_id": args.request_id,
                "rationale": args.reason,
            }
        )
        return service.change_status(key, change)
    if action == "context":
        return service.update_context(
            key, ContextChange.model_validate_json(_incoming(args.file))
        )
    if action == "observe":
        return service.record_observations(
            key, ObservationBatch.model_validate_json(_incoming(args.file))
        )
    if action == "observations":
        return service.observations(key)
    if action == "relationships":
        return service.relationships(key)
    if action == "observation-summary":
        return service.observation_summary(key)
    if action == "investigation":
        return service.manage_investigation(
            key,
            TypeAdapter(ManageInvestigation).validate_json(_incoming(args.file)),
        )
    if action == "result":
        return service.record_result(
            key, TestResult.model_validate_json(_incoming(args.file))
        )
    if action == "finding":
        return service.record_finding(
            key, FindingWrite.model_validate_json(_incoming(args.file))
        )
    if action == "coverage":
        return service.coverage(key)
    if action == "recommendations":
        return service.recommendations(
            key, TypeAdapter(PageLimit).validate_python(args.limit)
        )
    if action == "checkpoint":
        revision = TypeAdapter(Revision | None).validate_python(args.known_revision)
        return service.checkpoint(key, revision)
    if action == "report":
        return service.report(
            key,
            args.detail,
            limit=TypeAdapter(PageLimit).validate_python(args.limit),
            offset=TypeAdapter(PageOffset).validate_python(args.offset),
        )
    if action == "export":
        payload = service.export(key)
        try:
            fd = os.open(args.file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
        except FileExistsError as error:
            raise SessionError("file_collision", "Choose a new export path.") from error
        return {"exported": key, "bytes": len(payload)}
    offers = _forget_offers(args, service.store.path)
    service.delete(
        key,
        TypeAdapter(Revision).validate_python(args.revision),
        args.confirm,
        forget=offers.forget if offers else None,
    )
    return {"deleted": key, "suggestion_cache": "cleared" if offers else "not_found"}


def run_sessions(args: argparse.Namespace) -> int:
    try:
        if args.format != "json" and args.action != "report":
            raise SessionError(
                "invalid_format", "Use Markdown with the report command."
            )
        _print(_run(args, _engine(args)), args.format)
        if (
            args.action == "list"
            and args.store is None
            and args.tool_profile is None
            and not os.environ.get("BUGATLAS_SESSION_STORE")
            and routine3_store().exists()
        ):
            print(
                "note: routine-3 sessions are in another database: add --tool-profile routine-3 before list.",
                file=sys.stderr,
            )
        return 0
    except SessionError as error:
        print(f"{error.code}: {error}", file=sys.stderr)
    except ValidationError:
        print(
            "invalid_session_data: Check required fields and use sanitized local data.",
            file=sys.stderr,
        )
    except (OSError, CatalogValidationError, RetrievalIndexError) as error:
        print(f"session_io: {error}", file=sys.stderr)
    return 1
