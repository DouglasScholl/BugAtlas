"""Routine (v2 and opt-in v3) exploration tools over the existing session and planning services.

Planning never registers investigations: ``explore_next`` writes candidate
offers to a separate traceability cache and the session revision does not
move. ``record_outcomes`` registers executed work and closes it in one session
transaction, revalidating authorization against the saved scope.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, nullcontext
from datetime import datetime
from functools import cache
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field, ValidationError

from . import recommendation, retrieval_trace, vocabulary
from .adaptive_planning import _adapt_candidate
from .area_survey_tools import register_area_survey
from .context import slug
from .coverage_memory import CoverageMemory, Identity, summarize, synthetic
from .diagnostics import rejection_class, routine_diagnostic, tool_error_message
from .domain_classification import classify_evidence, opening_note
from .domain_intelligence import (
    CHANGE_OPERATIONS,
    DECLARED_PREFIX,
    authorized_text,
    mutates,
    resolve_domain,
    veto_terms,
)
from .domain_intelligence import brief as domain_brief
from .exploration_workflow import (
    READ as READ_ONLY_TOOL,
)
from .exploration_workflow import (
    WRITE,
    ObservationInput,
    WorkflowObservation,
    _candidate_surface,
    _observations,
    _only_permitting_target,
    _unanchored_reason,
)
from .heuristic_engine import HeuristicEngine
from .hypothesis_planner import (
    HypothesisPlanner,
    InvestigationCandidate,
    classify_snapshot,
)
from .knowledge.models import Taxonomy
from .response_budget import surface_bytes, without_nulls
from .restrictions import (
    COMMAND_CUES,
    AllowedScope,
    Declaration,
    assess,
    detect,
    fold,
    operation_terms,
)
from .routine_contract import (
    NOT_REPORTED,
    Allow,
    Authorization,
    Brief,
    Budget,
    CandidateID,
    Detail,
    DetailRef,
    Effort,
    Exclusions,
    ExploreResult,
    FindingLine,
    FinishResult,
    FinishWithMemory,
    Gaps,
    MemoryKey,
    Observation,
    ObservationItem,
    Observations,
    Outcome,
    Outcomes,
    Plan,
    PlanTerm,
    Recorded,
    RecordResult,
    Relation,
    RequestKey,
    Restrictions,
    Revision,
    RoutineTarget,
    Saved,
    Scope,
    SessionRef,
    Short,
    StartResult,
    Term,
    group_problems,
    outcome_problems,
)
from .scope_view import page as scope_page
from .sessions.analysis import (
    all_known_gaps,
    budget_for,
    coverage_for,
    lifecycle_for,
    opportunity_id,
)
from .sessions.models import (
    PLANNING_CHARTER,
    CreateSession,
    Evidence,
    FindingReport,
    HypothesisSource,
    Investigation,
    InvestigationOutcome,
    InvestigationSpec,
    PlannedVariation,
    SessionContext,
    SessionExport,
    SessionScope,
    SpontaneousDiscovery,
    StatusChange,
    Surface,
    Target,
    authorization_document,
    canonical_evidence_handle,
    scope_authorization_conflicts,
)
from .sessions.models import (
    Budget as SessionBudget,
)
from .sessions.observations import (
    InputDimension,
    ObservationBatch,
    ObservationDraft,
    RelationshipDraft,
    observation_fingerprint,
    stable_id,
)
from .sessions.observations import (
    Observation as SavedObservation,
)
from .sessions.offers import OfferStore, pending_ref
from .sessions.references import (
    TargetResolver,
    canonical_target_id,
    canonical_term,
    normalized_reference,
    reference_collisions,
)
from .sessions.service import (
    RoutineChange,
    SessionService,
    discovery_grounding,
    verified_absence,
)
from .sessions.store import SessionError
from .telemetry import TelemetryStore
from .value_model import is_basic

LOG = logging.getLogger("bugatlas.routine")
TERMINAL = {"completed", "cancelled"}
FOLLOW_UP_PREFIX = "Reproduce and validate the suspected behavior: "
EVIDENCE_NOTE = "Label only; BugAtlas did not open or inspect artifacts."
_SOURCE = {
    "observed": "observed",
    "requirement": "stated_requirement",
    "inferred": "inferred",
}


# ------------------------------------------------------------------ derivation


def _digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def _result_keys(
    session_id: str, item: Outcome, *, invalid_reading: bool = False
) -> tuple[str, ...]:
    """Ordered reconciliation keys, independent of write idempotency.

    Valid readings distinguish repeated checks on different entities. A rejected
    reading cannot anchor an investigation, so allow a corrected reading to
    resolve its case key. Retain the old digest for exact pre-upgrade retries.
    """
    discovery = item.discovery
    legacy = _digest(
        (
            session_id,
            (discovery.title, sorted(discovery.observation_ids))
            if discovery
            else item.candidate,
            item.outcome,
            item.summary,
        )
    )
    if not discovery:
        return (_digest((session_id, "offer", item.candidate, item.variations)), legacy)
    case = _digest(
        (
            session_id,
            "discovery",
            discovery.target,
            discovery.component,
            discovery.operation,
            discovery.condition,
            discovery.expected,
            discovery.expected_source,
            item.variations,
        )
    )
    if invalid_reading:
        return (case, legacy)
    return (_digest((case, sorted(discovery.observation_ids))), case, legacy)


def result_surface(
    scope: SessionScope, item: Outcome, offered: dict[str, Any] | None
) -> tuple[str | None, str | None]:
    """Target ID and canonical operation a result is about, when they can be told."""
    if offered is not None:
        surface = offered.get("surface") or {}
        return surface.get("target"), surface.get("operation")
    discovery = item.discovery
    if discovery is None:
        return None, None
    target = None
    if discovery.target:
        try:
            target = TargetResolver(scope).resolve(discovery.target, field="target").id
        except SessionError:
            target = None
    elif len(scope.targets) == 1:
        target = scope.targets[0].id
    return target, canonical_term(discovery.operation, "operations")


# Saved for a result refused before it named a candidate or a discovery. Unlike
# (None, None), from stores older than surfaces, an explicit ``corrects`` may
# supply the missing origin.
NO_ORIGIN = ("", "")


def incomplete_keys(
    session_id: str,
    outcomes: tuple[Outcome, ...],
    surfaces: tuple[tuple[str | None, str | None], ...],
) -> tuple[str, ...]:
    """One key per item from title and surface only.

    Fields the agent may add while correcting (variations, evidence, summary) stay
    out. Items that share title and surface are told apart by their order.
    """
    seen: dict[tuple[str, str | None, str | None], int] = {}
    keys: list[str] = []
    for item, (target, operation) in zip(outcomes, surfaces, strict=True):
        name = fold(item.discovery.title if item.discovery else item.candidate or "")
        case = (name, target, operation)
        seen[case] = seen.get(case, -1) + 1
        keys.append(_digest((session_id, "incomplete", *case, seen[case])))
    return tuple(keys)


def check_corrections(
    store: OfferStore,
    session_id: str,
    outcomes: tuple[Outcome, ...],
    surfaces: tuple[tuple[str | None, str | None], ...],
) -> tuple[str, ...]:
    """Validate each ``corrects`` before anything is written; return the refs.

    A correction names a result this session's earlier rejection kept pending,
    on the same target. The operation may be what was wrong; the new one is
    checked against the saved scope like any other result. Titles are never
    compared.
    """
    refs: list[str] = []
    for index, item in enumerate(outcomes):
        ref = item.corrects
        if ref is None:
            continue
        field = f"outcomes.{index}.corrects"
        if ref in refs:
            raise SessionError(
                "invalid_correction",
                f"{ref} is corrected twice in this batch; one result replaces one pending ref.",
                field=field,
            )
        saved = store.pending_surface(session_id, ref)
        if saved is None:
            raise SessionError(
                "invalid_correction",
                f"{ref} is not pending in this session (already resolved, or from another session). Omit corrects.",
                field=field,
            )
        if saved == NO_ORIGIN:
            refs.append(ref)
            continue
        target, operation = saved
        mine_target, _ = surfaces[index]
        if operation is None or (
            target is not None and mine_target is not None and target != mine_target
        ):
            raise SessionError(
                "invalid_correction",
                f"{ref} was a{' result on another target' if operation else 'n unknown result'}. A correction keeps the target; otherwise omit corrects.",
                field=field,
            )
        refs.append(ref)
    return tuple(refs)


def check_follows(
    bundle: SessionExport, item: Outcome, surface: Surface, field: str
) -> None:
    """``follows`` names an investigation of this session on the same target."""
    if item.follows is None:
        return
    same_target = tuple(
        other.id
        for other in bundle.investigations
        if other.surface.target == surface.target
    )
    if item.follows not in same_target:
        raise SessionError(
            "investigation_not_found",
            "follows must name a saved investigation of this session on the same target; otherwise omit it.",
            field=f"{field}.follows",
            valid_references=same_target[-5:],
        )


def open_suspicions(bundle: SessionExport) -> tuple[Investigation, ...]:
    """Suspected defects that no later result confirmed or cleared."""
    items = bundle.investigations
    by_id = {item.id: item for item in items}
    # By when the result was recorded: a started candidate may finish later than
    # work registered after it.
    order = {
        item.id: (item.outcome_revision or 0, index) for index, item in enumerate(items)
    }

    def root(item: Investigation) -> str:
        seen = {item.id}
        while item.follows in by_id and item.follows not in seen:
            item = by_id[item.follows]
            seen.add(item.id)
        return item.id

    cases = {item.id: root(item) for item in items}
    findings = {finding.investigation_id for finding in bundle.findings}
    settled = {"confirmed_defect", "passed"}

    def resolves(other: Investigation, item: Investigation) -> bool:
        """A follow-up result, or a later confirmation of the same candidate."""
        if other.id == item.id:
            return False
        if (
            cases[other.id] == cases[item.id]
            and order[other.id] > order[item.id]
            and other.outcome in settled
        ):
            return True
        if set(other.candidate_ids) & set(item.candidate_ids):
            return other.outcome == "confirmed_defect"
        return bool(
            other.spec.parent_candidate_id in item.candidate_ids
            and other.outcome in settled
        )

    def repeats(item: Investigation) -> bool:
        """The same suspicion seen again, with no finding of its own."""
        if item.id in findings:
            return False
        parent = item.spec.parent_candidate_id
        return any(
            other.id != item.id
            and other.outcome == "suspected_defect"
            and (
                (parent is not None and parent in other.candidate_ids)
                or (
                    cases[other.id] == cases[item.id]
                    and order[other.id] < order[item.id]
                    # A suspicion already settled does not hide a new one.
                    and not any(resolves(later, other) for later in items)
                )
            )
            for other in items
        )

    return tuple(
        item
        for item in items
        if item.outcome == "suspected_defect"
        and not repeats(item)
        and not any(resolves(other, item) for other in items)
    )


RESUME_BYTES = 1500


def resume_view(bundle: SessionExport, store: OfferStore) -> dict[str, Any]:
    """What a process that only holds the session ID needs to keep recording."""
    session_id = bundle.session.id
    labels = {target.id: target.label for target in bundle.session.scope.targets}
    facts = []
    for record in bundle.observations[-8:]:
        item = SavedObservation.model_validate(record.document).observation
        where = labels.get(item.target or "", item.target)
        facts.append(
            f"{record.id} {where + ': ' if where else ''}{shorten(item.detail or item.subject, 80)}"
        )
    still_open = (
        *open_suspicions(bundle),
        *(i for i in bundle.investigations if i.status in {"planned", "in_progress"}),
    )
    totals = {
        "observations": len(bundle.observations),
        "open": len(still_open),
        "findings": len(bundle.findings),
        "pending": store.pending_count(session_id),
    }
    lists: dict[str, list[str]] = {
        "observations": facts,
        "open": [f"{i.id} {shorten(i.spec.hypothesis, 60)}" for i in still_open[-5:]],
        "findings": [
            f"{f.id} {shorten(f.report.title, 60)}" for f in bundle.findings[-5:]
        ],
        "pending": [shorten(line, 90) for line in store.pending(session_id, refs=True)],
    }

    def view() -> dict[str, Any]:
        omitted = {
            name: totals[name] - len(lines)
            for name, lines in lists.items()
            if totals[name] > len(lines)
        }
        return {
            "results": len(bundle.investigations),
            **{name: lines for name, lines in lists.items() if lines},
            **({"omitted": omitted} if omitted else {}),
        }

    # The oldest line of the longest list goes first; one line of each kind stays.
    while surface_bytes(view()) > RESUME_BYTES:
        longest = max(lists.values(), key=len)
        if len(longest) <= 1:
            break
        longest.pop(0)
    return view()


def batch_states(
    keys: tuple[tuple[str, ...], ...], field: str | None
) -> tuple[str, ...]:
    """Per rejected item: its pending ref and whether it was checked.

    The batch is atomic and checked in order: items before the failing one
    passed their checks and were not saved; later ones were not checked.
    """
    match = re.match(r"outcomes\.(\d+)", field or "")
    failed = int(match.group(1)) if match else None
    states = []
    for index, alternatives in enumerate(keys):
        state = (
            "not saved"
            if failed is None
            else "invalid"
            if index == failed
            else "valid, not saved"
            if index < failed
            else "not checked"
        )
        states.append(f"{pending_ref(alternatives[0])} #{index} {state}")
    return tuple(states)


def request_key(tool: str, session_id: str, payload: object) -> str:
    """Deterministic request identity for a routine write without request_id."""
    return f"rt-{tool[:12]}-{_digest((tool, session_id, payload))[:48]}"


def derived_session_id(request_id: str) -> str:
    """Session identity derived from its start request, stable across retries."""
    digest = hashlib.sha256(f"routine-session\0{request_id}".encode()).hexdigest()
    return f"SES-{digest[:32]}"


def shorten(text: str, limit: int) -> str:
    """Cut at a word boundary and mark the cut; the full text stays stored."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[: limit - 1].rsplit(" ", 1)[0] or text[: limit - 1]
    return head.rstrip(" ,;:") + "…"


def derive_kind(item: Observation) -> tuple[str, str | None]:
    """Deterministic kind and capability status for a routine observation."""
    if item.absent:
        return "feature", "absent"
    if item.value is not None:
        return "value", None
    if item.state:
        return "state", None
    if item.operation:
        return "operation", None
    if item.component:
        return "component", None
    if item.source == "requirement":
        return "constraint", None
    return "note", None


def workflow_observation(
    item: ObservationItem, session_id: str, default_target: str | None
) -> WorkflowObservation:
    """Map a routine observation to the established observation contract.

    A bare string is an unanchored note with unknown provenance: it is never
    treated as an executed interaction, capability or requirement.
    """
    if isinstance(item, str):
        return WorkflowObservation(
            kind="note",
            subject=shorten(item, 100),
            detail=item if len(item) > 100 else None,
            provenance="unknown",
        )
    kind, capability = derive_kind(item)
    dimensions = (
        (
            InputDimension(
                name=item.component or "values",
                supported_values=item.values,
            ),
        )
        if item.values
        else ()
    )
    return WorkflowObservation(
        key=item.key,
        kind=kind,  # type: ignore[arg-type]
        capability_status=capability,  # type: ignore[arg-type]
        subject=shorten(item.text, 100),
        detail=item.text if len(item.text) > 100 else None,
        target=item.target or default_target,
        component=item.component,
        condition=item.condition,
        operation=item.operation,
        state=item.state,
        entity_id=item.entity,
        attribute=item.attribute,
        value=item.value,
        provenance=_SOURCE[item.source],  # type: ignore[arg-type]
        confidence=item.confidence,
        evidence=tuple(
            canonical_evidence_handle(session_id, label) for label in item.evidence
        ),
        dimensions=dimensions,
    )


def derive_drafts(
    items: tuple[ObservationItem, ...],
    scope: SessionScope,
    session_id: str,
    field: str,
    default_target: str | None = None,
) -> tuple[ObservationDraft, ...]:
    """Normalize routine observations through the established domain checks."""
    if not items:
        return ()
    single = (
        scope.targets[0].id
        if len(scope.targets) == 1 and scope.targets[0].id not in scope.excluded_targets
        else None
    )
    converted: list[WorkflowObservation] = []
    for index, item in enumerate(items):
        record = workflow_observation(item, session_id, default_target or single)
        if (
            record.target is None
            and (record.component or record.operation)
            and _only_permitting_target(scope, record) is None
        ):
            raise SessionError(
                "authorization_ambiguous_target",
                "Name the target: several authorized targets could hold this observation.",
                field=f"{field}.{index}.target",
                valid_references=tuple(target.label for target in scope.targets),
            )
        converted.append(record)
    batch = _observations(
        ObservationInput(observations=tuple(converted)), scope, field=field
    )
    labels: dict[str, str] = {}
    for index, draft in enumerate(batch.observations):
        for handle in draft.evidence:
            if draft.target is None:
                continue
            owner = labels.setdefault(handle, draft.target)
            if owner != draft.target:
                raise SessionError(
                    "evidence_surface_mismatch",
                    "An evidence label belongs to one target; use another label for this target.",
                    field=f"{field}.{index}.evidence",
                )
    # The legacy workflow observation has no basis; attach it to the saved draft.
    return tuple(
        draft.model_copy(update={"basis": item.basis})
        if not isinstance(item, str) and item.basis
        else draft
        for item, draft in zip(items, batch.observations, strict=True)
    )


def observation_ids(
    session_id: str, drafts: tuple[ObservationDraft, ...]
) -> dict[str, str]:
    return {
        draft.key or str(index): stable_id(
            "OBS", (session_id, observation_fingerprint(draft))
        )
        for index, draft in enumerate(drafts)
    }


def saved_keys(bundle: SessionExport) -> dict[str, tuple[str, ...]]:
    """Observation IDs each batch key named in earlier batches (oldest first)."""
    found: dict[str, list[str]] = {}
    for record in bundle.observations:
        saved = SavedObservation.model_validate(record.document)
        if saved.observation.key:
            found.setdefault(saved.observation.key, []).append(saved.id)
    return {key: tuple(ids) for key, ids in found.items()}


def relationship_drafts(
    relations: tuple[Relation, ...],
    keys: set[str],
    earlier: dict[str, tuple[str, ...]] | None = None,
    known_ids: set[str] | None = None,
) -> tuple[tuple[RelationshipDraft, ...], tuple[str, ...]]:
    """Resolve relations; a relation that cannot be resolved is skipped, not fatal.

    References resolve to a key of this batch, to the one saved observation an
    earlier batch gave that key, or to a saved ``OBS-`` ID. An ambiguous or
    unknown reference skips only that relation and says how to fix it; the
    batch's observations are still saved. Relation words are mapped to a stored
    kind (``equivalent`` → ``equivalent_paths``; unknown words → ``related``)
    and the agent's own word is kept in the description.
    """
    earlier = earlier or {}
    result: list[RelationshipDraft] = []
    skipped: list[str] = []
    for index, item in enumerate(relations):
        batch_keys: list[str] = []
        ids: list[str] = []
        problem = None
        for ref in item.between:
            if ref.startswith("OBS-"):
                if known_ids is not None and ref not in known_ids:
                    problem = f"{ref} is not saved in this session"
                    break
                ids.append(ref)
            elif ref in keys:
                batch_keys.append(ref)
            elif len(earlier.get(ref, ())) == 1:
                ids.append(earlier[ref][0])
            elif ref in earlier:
                problem = (
                    f"key '{ref}' named {len(earlier[ref])} saved observations; "
                    f"use one ID: {', '.join(earlier[ref][-3:])}"
                )
                break
            else:
                problem = f"key '{ref}' is unknown; use a key from a batch or an OBS- ID from saved.ids"
                break
        if problem is None and len({*batch_keys, *ids}) < 2:
            problem = "a relation needs two different observations"
        if problem is not None:
            skipped.append(f"relations.{index}: {problem}.")
            continue
        kind, reinterpreted = vocabulary.relation_kind(item.kind)
        description = item.text
        if reinterpreted:
            label = f"Agent relation '{shorten(item.kind, 40)}'"
            description = f"{label}: {item.text}" if item.text else label
        result.append(
            RelationshipDraft(
                kind=kind,  # type: ignore[arg-type]
                observation_keys=tuple(dict.fromkeys(batch_keys)),
                observation_ids=tuple(dict.fromkeys(ids)),
                description=shorten(description, 500) if description else None,
                provenance=_SOURCE[item.source],  # type: ignore[arg-type]
                confidence=item.confidence,
            )
        )
    return tuple(result), tuple(skipped)


def routine_outcome(item: Investigation) -> str:
    """One outcome word for an investigation, identical in every routine response."""
    if item.status == "blocked":
        return "blocked"
    if item.status == "finished":
        return item.outcome
    return item.status


def cited_evidence(item: Investigation) -> tuple[str, ...]:
    """Evidence handles of an executed or blocked attempt (blocked work keeps its own)."""
    return tuple(
        note.reference
        for note in (
            item.evidence if item.status != "blocked" else item.partial_evidence
        )
    )


def _bound_labels(
    bundle: SessionExport,
) -> dict[str, set[tuple[str | None, str | None]]]:
    """Map each evidence handle to the (target, component) surfaces it is attached to."""
    owners: dict[str, set[tuple[str | None, str | None]]] = {}
    for record in bundle.observations:
        item = SavedObservation.model_validate(record.document).observation
        for handle in item.evidence:
            owners.setdefault(handle, set()).add((item.target, item.component))
    return owners


def _concrete(bound: set[tuple[str | None, str | None]]) -> set[str]:
    """Targets a label is bound to; untargeted notes bind it to nothing."""
    return {target for target, _ in bound if target is not None}


def check_observation_labels(
    bundle: SessionExport, drafts: tuple[ObservationDraft, ...], field: str
) -> None:
    """A label first used on one target cannot later describe another target."""
    owners = _bound_labels(bundle)
    for index, draft in enumerate(drafts):
        if draft.target is None:
            continue
        for handle in draft.evidence:
            targets = _concrete(owners.get(handle, set()))
            if targets and draft.target not in targets:
                raise SessionError(
                    "evidence_surface_mismatch",
                    "This evidence label is already attached to another target.",
                    field=f"{field}.{index}.evidence",
                )


def surface_set(
    bundle: SessionExport, surface: Surface, cited: tuple[str, ...]
) -> set[tuple[str | None, str | None]]:
    """Primary surface plus the surfaces of the cited observations."""
    allowed: set[tuple[str | None, str | None]] = {(surface.target, surface.component)}
    by_id = {record.id: record for record in bundle.observations}
    for observation_id in cited:
        record = by_id.get(observation_id)
        if record is not None:
            item = SavedObservation.model_validate(record.document).observation
            allowed.add((item.target, item.component))
    return allowed


def evidence_status(
    owners: dict[str, set[tuple[str | None, str | None]]],
    handles: tuple[str, ...],
    allowed: set[tuple[str | None, str | None]],
    field: str | None = None,
) -> str:
    """Association of cited labels with the outcome's surfaces.

    ``missing``: no evidence cited. ``unverified``: a cited label is not
    attached to any saved targeted observation. ``associated``: every label is
    attached to a saved observation on an allowed (target, component) surface,
    or on the same target without a component. A label attached only to other
    surfaces is rejected. Untargeted notes never bind a label, and content is
    never inspected.
    """
    if not handles:
        return "missing"
    status = "associated"
    targets = {target for target, _ in allowed if target is not None}
    for index, handle in enumerate(handles):
        bound = {
            (target, component)
            for target, component in owners.get(handle, set())
            if target is not None
        }
        if not bound:
            status = "unverified"
            continue
        if any(
            pair in allowed or (pair[1] is None and pair[0] in targets)
            for pair in bound
        ):
            continue
        if field is not None:
            raise SessionError(
                "evidence_surface_mismatch",
                "This evidence label is attached only to observations of another surface.",
                field=f"{field}.evidence.{index}.ref",
            )
        status = "unverified"
    return status


# --------------------------------------------------------------------- scope


def compile_targets(
    rows: tuple[RoutineTarget, ...],
    *,
    field: str,
    by_component: dict[str, dict[str, tuple[tuple[str, ...], bool]]] | None = None,
) -> tuple[tuple[Target, ...], tuple[Surface, ...]]:
    targets: list[Target] = []
    seeds: list[Surface] = []
    for item in rows:
        pairs = tuple(
            dict.fromkeys(
                (
                    canonical_term(allow.component, "components"),
                    canonical_term(operation, "operations"),
                )
                for allow in item.allow
                for operation in allow.operations
            )
        )
        components = tuple(dict.fromkeys(pair[0] for pair in pairs))
        operations = tuple(dict.fromkeys(pair[1] for pair in pairs))
        cartesian = len(pairs) == len(components) * len(operations)
        own = (by_component or {}).get(item.label, {})
        target = Target(
            id=canonical_target_id(item.label),
            label=item.label,
            components=components,
            operations=operations,
            conditions=tuple(
                dict.fromkeys(
                    canonical_term(term, "conditions") for term in item.conditions
                )
            ),
            discover_components=item.discover_components,
            discover_conditions=item.discover_conditions,
            # Discovered components gain no operation, so keep exact pairs.
            allowed_pairs=() if cartesian and not item.discover_components else pairs,
            row_conditions=tuple(
                (component, condition)
                for component, (conditions, _) in own.items()
                for condition in conditions
            ),
            row_condition_discovery=tuple(
                component for component, (_, discovery) in own.items() if discovery
            ),
        )
        targets.append(target)
        if len(pairs) == 1:
            seeds.append(
                Surface(target=target.id, component=pairs[0][0], operation=pairs[0][1])
            )
    if len({item.id for item in targets}) != len(targets) or reference_collisions(
        tuple(targets)
    ):
        raise SessionError(
            "invalid_scope",
            "Target labels must stay distinct after case, accent and punctuation normalization.",
            field=field,
        )
    return tuple(targets), tuple(seeds)


def planning_scope(
    environment: str,
    plan: Plan,
    exclude: Exclusions,
    taxonomy: Taxonomy,
    also_targets: tuple[str, ...] = (),
    notes: list[str] | None = None,
) -> SessionScope:
    """Compile a closed list of pairs. No statement or inferred grants.

    Terms resolve to catalog keys, explicit aliases or unambiguous inflections;
    any other term is kept as the agent's own normalized term (never translated
    into a catalog key, so a grant is never widened). Unknown vetoes are kept
    verbatim and checked against the grants; ``notes`` receives one line per
    normalization or preserved custom term.
    """
    report = notes if notes is not None else []
    resolved: dict[tuple[str, str], vocabulary.Term] = {}

    def term(raw: str, table: dict[str, str], dimension: str) -> str:
        found = vocabulary.resolve(raw, dimension, table)
        if not vocabulary.usable(raw):
            raise SessionError(
                "invalid_term",
                f"'{shorten(raw, 40)}' is not a usable {dimension[:-1]} name.",
                field=f"plan.{dimension[:-1]}",
            )
        resolved.setdefault((dimension, found.key), found)
        return found.key

    def check_label(label: str, field: str) -> None:
        if not normalized_reference(label) or any(char in label for char in "*?"):
            raise SessionError(
                "invalid_scope",
                "Use a distinct label without wildcards.",
                field=field,
            )

    check_label(environment, "environment")
    groups: dict[str, list[Allow]] = {}
    options: dict[str, dict[str, tuple[tuple[str, ...], bool]]] = {}
    open_components: set[str] = set()
    partly_open: list[str] = []
    for index, row in enumerate(plan):
        check_label(row.target, f"plan.{index}.target")
        component = term(row.component, taxonomy.components, "components")
        operations = tuple(
            dict.fromkeys(
                term(op, taxonomy.operations, "operations") for op in row.operations
            )
        )
        conditions = tuple(
            dict.fromkeys(
                term(c, taxonomy.conditions, "conditions") for c in row.conditions
            )
        )
        group = groups.setdefault(row.target, [])
        if len(groups) > 8 or len(group) >= 16:
            raise SessionError(
                "invalid_scope",
                "Use at most 8 targets and 16 components per target.",
                field="plan",
            )
        if any(item.component == component for item in group):
            raise SessionError(
                "invalid_scope",
                f"Component '{component}' appears twice for '{shorten(row.target, 40)}'; "
                "merge its operations into one row.",
                field=f"plan.{index}.component",
            )
        options.setdefault(row.target, {})[component] = (
            conditions,
            row.discover_conditions,
        )
        if group and row.discover_components != (row.target in open_components):
            partly_open.append(row.target)
        if row.discover_components:
            open_components.add(row.target)
        group.append(Allow(component=component, operations=operations))
    for label in dict.fromkeys(partly_open):
        report.append(
            f"discover_components applies to the whole target '{shorten(label, 40)}'; "
            "it adds no operations."
        )

    if also_targets:
        if len(groups) != 1:
            raise SessionError(
                "invalid_scope",
                "also_targets copies a one-target plan. With several plan targets, "
                "omit also_targets and give each target its own rows.",
                field="also_targets",
            )
        original = next(iter(groups))
        for label in also_targets:
            check_label(label, "also_targets")
            if label in groups or len(groups) >= 8:
                raise SessionError(
                    "invalid_scope",
                    "Use up to eight distinct targets.",
                    field="also_targets",
                )
            groups[label] = groups[original]
            options[label] = options[original]
            if original in open_components:
                open_components.add(label)

    # Rows that agree keep the target-wide form, so their digests do not change.
    differing = {
        label: rows
        for label, rows in options.items()
        if len({(frozenset(terms), found) for terms, found in rows.values()}) > 1
    }
    unions: dict[str, tuple[str, ...]] = {}
    for label, rows in options.items():
        first = next(iter(rows.values()))[0]
        unions[label] = (
            tuple(dict.fromkeys(term for terms, _ in rows.values() for term in terms))
            if label in differing
            else first
        )
        if len(unions[label]) > 16:
            raise SessionError(
                "invalid_scope",
                f"The rows of '{shorten(label, 40)}' name {len(unions[label])} different "
                "conditions; the limit is 16 per target.",
                field="plan",
            )
    targets, seeds = compile_targets(
        tuple(
            RoutineTarget(
                label=label,
                allow=tuple(group),
                conditions=unions[label],
                discover_components=label in open_components,
                discover_conditions=label not in differing
                and next(iter(options[label].values()))[1],
            )
            for label, group in groups.items()
        ),
        field="plan",
        by_component=differing,
    )
    names = {normalized_reference(ref) for t in targets for ref in (t.label, t.id)}
    for label in exclude.targets:
        check_label(label, "exclude.targets")
        if normalized_reference(label) in names:
            raise SessionError(
                "authorization_conflict",
                f"Target '{shorten(label, 40)}' is both planned and excluded; "
                "remove it from the plan (keep the veto).",
                field="exclude.targets",
            )

    def veto(raw: str, table: dict[str, str], dimension: str) -> vocabulary.Term:
        found = vocabulary.resolve(raw, dimension, table)
        if not vocabulary.usable(raw):
            raise SessionError(
                "invalid_term",
                f"'{shorten(raw, 40)}' is not a usable {dimension[:-1]} name.",
                field=f"exclude.{dimension}",
            )
        return found

    denied_ops = tuple(
        dict.fromkeys(
            veto(op, taxonomy.operations, "operations") for op in exclude.operations
        )
    )
    denied_conditions = tuple(
        dict.fromkeys(
            veto(c, taxonomy.conditions, "conditions") for c in exclude.conditions
        )
    )
    shared: dict[tuple[str, str], list[str]] = {}
    granted = {
        (target.label, component, operation)
        for target in targets
        for component, operation in (
            target.allowed_pairs
            or tuple((c, o) for c in target.components for o in target.operations)
        )
    }
    for item in denied_ops:
        for label, component, operation in sorted(granted):
            # A veto covers a grant that names every veto word ("delete" covers
            # "delete_user"); a custom veto in the same family as a grant also
            # conflicts when its other words name that grant's target or component.
            family = (
                vocabulary.families(item.key) & vocabulary.families(operation)
                if item.custom or operation not in taxonomy.operations
                else frozenset()
            )
            rest = (
                vocabulary.words(item.key)
                - vocabulary.verbs(item.key)
                - vocabulary.CONNECTIVES
            )
            context = vocabulary.words(normalized_reference(label)) | vocabulary.words(
                component
            )
            if (
                operation == item.key
                or vocabulary.contains(operation, item.key)
                or (family and (not rest or rest & context))
            ):
                raise SessionError(
                    "authorization_conflict",
                    f"Excluded operation '{shorten(item.raw, 40)}' covers the planned "
                    f"'{operation}' on {shorten(label, 40)}/{component}; drop that operation "
                    "from the plan (keep the veto) or ask the operator.",
                    field="exclude.operations",
                )
            if family and item.custom:
                shared.setdefault((item.key, min(family)), []).append(
                    f"{shorten(label, 30)}/{component} '{operation}'"
                )
    for item in denied_conditions:
        for target in targets:
            for condition in target.conditions:
                if condition == item.key or vocabulary.contains(condition, item.key):
                    raise SessionError(
                        "authorization_conflict",
                        f"Excluded condition '{shorten(item.raw, 40)}' covers planned "
                        f"condition '{condition}' on {shorten(target.label, 40)}; "
                        "drop it from the plan (keep the veto).",
                        field="exclude.conditions",
                    )
    for (dimension, _), found in resolved.items():
        if found.resolution in ("alias", "inflection") and slug(found.raw) != found.key:
            report.append(
                f"{dimension[:-1]} '{shorten(found.raw, 30)}' read as '{found.key}'."
            )
    custom = [found.key for (dimension, _), found in resolved.items() if found.custom]
    if custom:
        report.append(
            "Own terms kept (no catalog match, exact grants): "
            + ", ".join(custom[:8])
            + "."
        )
    # One note per custom veto that shares a family with planned operations.
    for (veto_key, veto_family), places in shared.items():
        report.append(
            f"Veto '{veto_key}' kept as written and enforced; it shares the '{veto_family}' family "
            f"with planned {', '.join(dict.fromkeys(places[:4]))} but names something else. "
            "Never use it there."
        )
    for found in (*denied_ops, *denied_conditions):
        if found.resolution in ("alias", "inflection") and slug(found.raw) != found.key:
            report.append(f"Veto '{shorten(found.raw, 30)}' read as '{found.key}'.")
        elif found.custom and not any(key == found.key for key, _ in shared):
            report.append(f"Veto '{found.key}' kept as written and enforced as given.")
    scope = SessionScope(
        environment=environment,
        targets=targets,
        excluded_targets=tuple(
            dict.fromkeys(canonical_target_id(t) for t in exclude.targets)
        ),
        excluded_operations=tuple(dict.fromkeys(item.key for item in denied_ops)),
        excluded_conditions=tuple(
            dict.fromkeys(item.key for item in denied_conditions)
        ),
    )
    if scope_authorization_conflicts(scope):
        raise SessionError(
            "authorization_conflict",
            "Narrow the plan to respect every exclusion.",
            field="exclude",
        )
    report[:] = list(dict.fromkeys(report))
    return scope.model_copy(update={"seeds": seeds})


def build_scope(scope: Scope) -> tuple[SessionScope, tuple[str, ...]]:
    """Exact pairs become the structured scope; restrictions only narrow it."""
    targets, seeds = compile_targets(scope.targets, field="scope.targets")
    operation_map = {
        term: canonical_term(term, "operations")
        for item in scope.restrictions
        for term in item.excluded_operations
    }
    declarations = tuple(
        Declaration(
            text=item.text,
            excluded_operations=item.excluded_operations,
            excluded_targets=item.excluded_targets,
            excluded_conditions=item.excluded_conditions,
        )
        for item in scope.restrictions
    )
    allowed = AllowedScope(
        operations=frozenset(op for target in targets for op in target.operations),
        target_labels={fold(target.label): target.id for target in targets},
        targets=frozenset(target.id for target in targets),
        components=frozenset(c for target in targets for c in target.components),
        conditions=frozenset(c for target in targets for c in target.conditions),
        surface_labels=frozenset(
            text
            for item in scope.targets
            for text in (
                *(allow.component for allow in item.allow),
                *item.conditions,
            )
        ),
    )
    result = assess(scope.statement, declarations, allowed, operation_map)
    if result.problem is not None:
        code, clause, guidance = result.problem
        raise SessionError(
            code,
            f"{guidance} Clause: '{shorten(clause, 160)}'.",
            field="scope.restrictions",
        )
    excluded_operations = tuple(
        dict.fromkeys(
            (
                *(
                    operation_map[term]
                    for item in scope.restrictions
                    for term in item.excluded_operations
                ),
                *sorted(result.added_operations),
            )
        )
    )
    session_scope = SessionScope(
        environment=scope.environment,
        targets=tuple(targets),
        exclusions=tuple(item.text for item in scope.restrictions),
        excluded_targets=tuple(
            dict.fromkeys(
                canonical_target_id(term)
                for item in scope.restrictions
                for term in item.excluded_targets
            )
        ),
        excluded_operations=excluded_operations,
        excluded_conditions=tuple(
            dict.fromkeys(
                canonical_term(term, "conditions")
                for item in scope.restrictions
                for term in item.excluded_conditions
            )
        ),
        seeds=tuple(seeds),
        narrative_resolution=(
            "represented_by_structured_scope" if result.phrases else None
        ),
    )
    return session_scope, tuple(phrase.text for phrase in result.phrases)


def authorization_view(
    scope: SessionScope,
    digest: str | None,
    declared: int | None,
    detected: tuple[str, ...],
) -> Authorization:
    allowed: dict[str, tuple[str, ...]] = {}
    for target in scope.targets:
        pairs = target.allowed_pairs or tuple(
            (component, operation)
            for component in target.components
            for operation in target.operations
        )
        grouped: dict[str, list[str]] = {}
        for component, operation in pairs:
            grouped.setdefault(component, []).append(operation)
        allowed[target.id] = tuple(
            f"{component}: {', '.join(operations)}"
            for component, operations in grouped.items()
        )
    # The compact mapping describes pairs only. Explicit conditions need
    # the existing exact page reader, even if the mapping fits.
    partial = declared is None and any(target.conditions for target in scope.targets)
    return Authorization(
        partial=partial,
        read=SCOPE_READ if partial else None,
        digest=digest or "missing",
        allowed=allowed,
        excluded_operations=scope.excluded_operations,
        excluded_targets=scope.excluded_targets,
        excluded_conditions=scope.excluded_conditions,
        discovery=tuple(
            f"{target.id}: "
            + " and ".join(
                name
                for name, enabled in (
                    ("components", target.discover_components),
                    (
                        "conditions"
                        + (
                            f" on {', '.join(target.row_condition_discovery)}"
                            if target.row_condition_discovery
                            else ""
                        ),
                        target.discovers_conditions,
                    ),
                )
                if enabled
            )
            for target in scope.targets
            if target.discover_components or target.discovers_conditions
        ),
        restrictions=Restrictions(declared=declared, detected=detected)
        if declared is not None
        else None,
    )


START_BYTES = 1500
START_BYTES_WITH_SHORTLIST = 3500
SCOPE_READ = (
    "Summary only: what is not listed is neither permitted nor denied. "
    "explore_next with scope_offset=0 pages the exact grants, restrictions and conditions."
)


def fit_start(result: StartResult, scope: SessionScope) -> StartResult:
    """Keep the complete authorization when the response fits its ceiling on every surface.

    Otherwise answer with an explicitly partial summary (digest, counts, a short guide and as
    many v2 references as fit or one v3 example). The saved scope is untouched; nothing is inferred.
    """
    limit = (
        START_BYTES_WITH_SHORTLIST if result.saved or result.candidates else START_BYTES
    )
    if surface_bytes(result.model_dump(mode="json")) <= limit:
        return result
    pairs = sum(
        len(t.allowed_pairs) or len(t.components) * len(t.operations)
        for t in scope.targets
    )
    counts = {
        "targets": len(scope.targets),
        "pairs": pairs,
        "conditions": sum(len(t.conditions) for t in scope.targets),
        "exclusions": len(scope.exclusions)
        + len(scope.excluded_targets)
        + len(scope.excluded_operations)
        + len(scope.excluded_conditions),
    }
    listed = list(result.targets.items())
    # List as many target references as fit (a small plan lists them all, so the
    # agent never pages just to learn the targets). Label lookup and focused
    # pages remain available for any unlisted target.
    flat = result.authorization.restrictions is None
    trial = result
    for shown in range(len(listed), -1, -1):
        trial = result.model_copy(
            update={
                "targets": dict(listed[:shown]),
                "authorization": Authorization(
                    digest=result.authorization.digest,
                    allowed=None,
                    excluded_operations=None,
                    excluded_targets=None,
                    excluded_conditions=None,
                    discovery=None,
                    restrictions=None,
                    partial=True,
                    counts={**counts, "listed": shown},
                    read=(
                        "Partial. Verify saved plan. scope_offset=0 reads all, add focus for one target."
                        if flat
                        else SCOPE_READ
                    ),
                ),
            }
        )
        if surface_bytes(trial.model_dump(mode="json")) <= limit:
            break
    return trial


# ------------------------------------------------------------------ planning


def _area(
    candidate: InvestigationCandidate,
    surface: Surface | None,
    multi: bool,
    labels: dict[str, str] | None = None,
) -> str:
    if surface is None:
        return "unanchored"
    area = f"{surface.component}/{surface.operation}"
    if surface.condition:
        area += f"[{surface.condition}]"
    if not multi:
        return area
    # The operator's label reads better than the hashed target ID; both resolve.
    return f"{(labels or {}).get(surface.target, surface.target)}:{area}"


_ORIGIN = {
    "catalog": "catalog",
    "domain": "domain",
    "relationship": "your relation",
    "invariant": "invariant",
}


# Between an offer's origin (with its source ID) and the fact it quotes.
_QUOTE = "; from: "


def shorter_basis(basis: str, keep: int) -> str:
    """Cut the quoted fact, never the origin and its ID."""
    origin, separator, _ = basis.partition(_QUOTE)
    if keep < len(origin) + len(separator) + 16:
        return origin
    return shorten(basis, keep)


def observation_texts(bundle: SessionExport) -> dict[str, str]:
    """Saved observation text by ID, for the offer's motivating fact."""
    texts = {}
    for record in bundle.observations:
        saved = SavedObservation.model_validate(record.document)
        texts[record.id] = saved.observation.subject
    return texts


def basis_of(candidate: InvestigationCandidate, facts: dict[str, str] | None) -> str:
    """Short origin and the saved fact the offer starts from, e.g.
    ``domain NET-001; from: "A mask … is accepted"``. Empty when unknown."""
    origin = _ORIGIN.get(candidate.source, candidate.source)
    knowledge = next(
        (k for k in candidate.knowledge_ids if not k.startswith("relation:")), None
    )
    text = f"{origin} {knowledge}" if knowledge else origin
    fact = next(
        (facts[i] for i in candidate.observation_ids if facts and i in facts), None
    )
    if fact and "observed:" not in candidate.objective:
        text += f'{_QUOTE}"{shorten(fact, 70)}"'
    return text


def in_scope_guidance(text: str | None, scope: SessionScope) -> bool:
    """Check generated advice against vetoes, including hashed target names."""
    if not text:
        return True
    denied = veto_terms(scope.excluded_operations)
    if denied and authorized_text(text, denied, None) != text:
        return False
    if not scope.excluded_targets and not scope.excluded_conditions:
        return True
    tokens = re.findall(r"[^\W_]+", text.casefold())
    for i in range(len(tokens)):
        for size in range(1, min(6, len(tokens) - i) + 1):
            phrase = "_".join(tokens[i : i + size])
            for form in (phrase, phrase.removesuffix("s")):
                if form and (
                    canonical_target_id(form) in scope.excluded_targets
                    or form in scope.excluded_conditions
                ):
                    return False
    return True


def scoped_brief(context: dict[str, Any], scope: SessionScope) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in context.items():
        if isinstance(value, list):
            value = [s for s in value if in_scope_guidance(s, scope)]
        elif not in_scope_guidance(value, scope):
            continue
        if value:
            result[name] = value
    return result


SHORTLIST_BYTES = 2500
CANDIDATE_BYTES = 450


def trace_item(
    position: int, candidate: InvestigationCandidate, surface: Surface | None
) -> dict[str, Any]:
    """One ranked candidate as the retrieval trace records it (no observation text)."""
    return {
        "position": position,
        "id": candidate.id,
        "source": candidate.source,
        "knowledge": list(candidate.knowledge_ids[:4]),
        "mechanism": candidate.failure_mechanism,
        "dedup": retrieval_trace.short(candidate.deduplication_context, 60),
        "surface": (
            [surface.target, surface.component, surface.operation, surface.condition]
            if surface is not None
            else None
        ),
        "cites": len(candidate.observation_ids),
        "state": candidate.state,
        "title": retrieval_trace.short(candidate.objective),
    }


def brief(
    candidate: InvestigationCandidate,
    surface: Surface | None,
    multi: bool,
    labels: dict[str, str] | None = None,
    facts: dict[str, str] | None = None,
) -> Brief:
    """One shortlist line within CANDIDATE_BYTES.

    The usual caps (title 105, check 165, needs 120 characters) fit; when a
    conditional offer with long fields would not, the check and then the title
    are cut further at a word boundary. The full text stays in the detail.
    """
    title = candidate.objective
    for target_id, label in (labels or {}).items():
        title = title.replace(target_id, label)
    item = Brief(
        id=candidate.id,
        title=shorten(title, 105),
        area=_area(candidate, surface, multi, labels),
        basis=basis_of(candidate, facts),
        ready=candidate.state == "ready",
        effort=candidate.effort,
        oracle=candidate.oracle_provenance,
        check=shorten(candidate.oracle, 165),
        needs=(
            shorten(candidate.prerequisites[0], 120)
            if candidate.state != "ready" and candidate.prerequisites
            else None
        ),
        follows=candidate.parent_candidate_id,
    )
    for field, floor in (("basis", 0), ("check", 80), ("title", 60)):
        # ASCII-escaped compact JSON, the larger of the two encodings clients
        # count ("…" is 3 bytes raw, 6 escaped).
        shown = without_nulls(item.model_dump(mode="json"))
        over = len(json.dumps(shown, separators=(",", ":")).encode()) - CANDIDATE_BYTES
        if over <= 0:
            break
        text = getattr(item, field)
        keep = max(floor, len(text) - over - 2)
        cut = shorter_basis if field == "basis" else shorten
        item = item.model_copy(update={field: cut(text, keep)})
    return item


def oracle_source(candidate: InvestigationCandidate) -> str | None:
    if (
        candidate.oracle_provenance == "stated_requirement"
        and candidate.observation_ids
    ):
        return "stated_requirement:" + ",".join(
            candidate.requirement_ids or candidate.observation_ids
        )
    return None


_QUOTED = re.compile(r"\"[^\"]*\"|«[^»]*»|“[^”]*”")


def changes_data(text: str) -> bool:
    """A step asks for a change; quoted facts and open questions do not count."""
    if text.lower().startswith("open question"):
        return False
    return mutates(_QUOTED.sub(" ", text))


def scoped_lines(
    lines: Iterable[str], scope: SessionScope | None, target_id: str | None
) -> tuple[str, ...]:
    """Steps and variations within the saved authorization of the target.

    Vetoed or unauthorized operations leave the text (a conditional step keeps its
    authorized alternative); on a target without any change operation no step that
    changes data is shown, whatever the candidate's source.
    """
    lines = tuple(lines)
    if scope is None:
        return lines
    target = next((t for t in scope.targets if t.id == target_id), None)
    allowed = (
        frozenset(target.operations)
        if target is not None
        else frozenset(op for t in scope.targets for op in t.operations)
    ) - set(scope.excluded_operations)
    vetoed = veto_terms(scope.excluded_operations)
    read_only = not (allowed & CHANGE_OPERATIONS)
    kept: list[str] = []
    for line in lines:
        text = authorized_text(line, vetoed, allowed)
        if text is None or (read_only and changes_data(text)):
            continue
        kept.append(text)
    return tuple(kept)


def detail_of(
    candidate: InvestigationCandidate,
    surface: Surface | None,
    multi: bool,
    scope: SessionScope | None = None,
) -> Detail:
    target_id = surface.target if surface else candidate.target_id
    return Detail(
        id=candidate.id,
        title=candidate.objective,
        area=_area(candidate, surface, multi),
        procedure=scoped_lines(candidate.procedure, scope, target_id),
        prerequisites=candidate.prerequisites,
        variations=tuple(
            case_line(case)
            for case in candidate.variations.cases
            if scoped_lines((case.comparison or "x",), scope, target_id)
        )[:8],
        oracle=candidate.oracle,
        oracle_basis=candidate.oracle_provenance,
        oracle_source=oracle_source(candidate),
        expected_evidence=candidate.expected_evidence[:4],
        authorization_constraints=candidate.authorization_constraints[:4],
        uncertainty=candidate.oracle_uncertainty,
        # The saved facts this suggestion starts from (requirements first).
        cites=tuple(
            dict.fromkeys((*candidate.requirement_ids, *candidate.observation_ids))
        )[:4],
    )


def case_line(case: Any) -> str:
    """One variation case as the agent can cite it back in record_outcomes."""
    shown = case.comparison or ", ".join(
        f"{key}={value}" for key, value in list(case.values.items())[:3]
    )
    return shorten(f"{case.id}: {case.kind}" + (f" - {shown}" if shown else ""), 140)


_CASE_ID = re.compile(r"VAR-[0-9a-f]{20}", re.IGNORECASE)


def executed_cases(texts: tuple[str, ...], cases: tuple[Any, ...]) -> tuple[str, ...]:
    """Map reported variations to the offered case IDs they name or quote.

    Text that names no case is kept verbatim: it is still executed work, and the
    planner must not treat the remaining cases as executed on a guess.
    """
    by_id = {case.id.upper(): case.id for case in cases}
    quoted = {
        fold(case.comparison): case.id
        for case in cases
        if case.comparison and len(fold(case.comparison)) >= 12
    }
    found: list[str] = []
    for text in texts:
        named = [by_id[m.upper()] for m in _CASE_ID.findall(text) if m.upper() in by_id]
        folded = fold(text)
        named += [
            case_id
            for comparison, case_id in quoted.items()
            if comparison == folded or (len(folded) >= 12 and folded in comparison)
        ]
        found.extend(named or (text,))
    return tuple(dict.fromkeys(found))[:12]


BLOCKED = "blocked"


def blocked_detail(candidate: InvestigationCandidate, reason: str) -> Detail:
    """Read-only detail of a candidate with no authorized surface; never offered."""
    return detail_of(candidate, None, False).model_copy(
        update={
            "blocked": {
                "reason": reason,
                "rationale": candidate.applicability_rationale,
            }
        }
    )


def offer_document(
    candidate: InvestigationCandidate, surface: Surface
) -> dict[str, Any]:
    return {
        "candidate": candidate.model_dump(mode="json"),
        "surface": surface.model_dump(mode="json"),
        "oracle_source": oracle_source(candidate),
    }


def spec_from_offer(
    document: dict[str, Any],
    catalog_fingerprint: str | None,
    oracle_override: str | None,
) -> InvestigationSpec:
    candidate = InvestigationCandidate.model_validate(document["candidate"])
    surface = Surface.model_validate(document["surface"])
    saved_source = document.get("oracle_source")
    if saved_source and oracle_override and oracle_override != saved_source:
        raise SessionError(
            "oracle_source_mismatch",
            f"This candidate's oracle source is '{saved_source}'; omit oracle_source or copy it exactly.",
            field="outcomes.oracle_source",
        )
    return InvestigationSpec(
        opportunity_id=opportunity_id(surface),
        hypothesis=shorten(candidate.objective, 500),
        source=HypothesisSource(
            kind="generated",
            hypothesis_id=candidate.id,
            knowledge_ids=candidate.knowledge_ids,
            catalog_fingerprint=catalog_fingerprint,
            fact_key=candidate.fact_key,
        ),
        oracle=shorten(candidate.oracle, 500),
        oracle_source=saved_source or oracle_override,
        preconditions=tuple(shorten(item, 500) for item in candidate.prerequisites[:8]),
        cost=candidate.effort,
        planned_variations=tuple(
            PlannedVariation(
                id=variation.id,
                kind=variation.kind,
                dimensions=variation.observation_dimensions,
            )
            for variation in candidate.variations.cases
        ),
        parent_candidate_id=candidate.parent_candidate_id or candidate.id,
        planned_relationship_ids=candidate.relationship_ids,
    )


def budget_view(bundle: SessionExport, now: datetime) -> Budget | None:
    status = budget_for(bundle, now)
    declared = bundle.session.budget
    if declared.investigations is None and declared.active_seconds is None:
        return None
    return Budget(
        investigations=(
            f"{status.investigations.used}/{declared.investigations}"
            if declared.investigations
            else None
        ),
        minutes=(
            f"{status.active_seconds.used // 60}/{declared.active_seconds // 60}"
            if declared.active_seconds
            else None
        ),
    )


# ------------------------------------------------------------------ registration


def register_routine_tools(
    app: FastMCP,
    factory: Callable[[], SessionService],
    engine: HeuristicEngine | None,
    offers_factory: Callable[[], OfferStore],
    telemetry: TelemetryStore | None = None,
    *,
    planning_taxonomy: Taxonomy | None = None,
    area_survey: bool = False,
    memory_factory: Callable[[], CoverageMemory | None] | None = None,
) -> None:
    flat = planning_taxonomy is not None

    def write_key(key: str) -> str:
        return "r3-" + _digest(key) if flat else key

    def named_key(sessions: SessionService, session_id: str, request_id: str) -> str:
        """Key of an agent-chosen request_id, which is unique per session.

        A receipt this session saved under the older store-wide key still answers.
        """
        old = write_key(request_id)
        if not flat:
            return old
        previous = sessions.lookup_request(old)
        if previous is not None and previous.session_id == session_id:
            return old
        return write_key(f"{session_id}:{request_id}")

    service = cache(factory)
    offer_store = cache(offers_factory)
    hypothesis_planner = HypothesisPlanner(engine)

    def domain_catalog() -> tuple[Any, ...]:
        retrieval = getattr(hypothesis_planner.catalog, "retrieval", None)
        return tuple(getattr(getattr(retrieval, "catalog", None), "domains", ()))

    def domain_context(
        session_id: str, sessions: SessionService, *, questions: bool = True
    ) -> dict[str, Any] | None:
        """Application context after a save: shown when the active domains change.

        Facts (``seen``) come from saved observations; ``unknown`` and ``discover``
        are questions, never asserted requirements. A save-only call (limit 0)
        asked for no suggestions, so it gets the facts without the questions.
        """
        known = domain_catalog()
        if not known:
            return None
        snapshot = sessions.observation_snapshot(session_id)
        if not snapshot.observations:
            return None
        matches, unknown = classify_snapshot(snapshot, known)
        newest = max(item.created_revision for item in snapshot.observations)
        earlier = snapshot.model_copy(
            update={
                "observations": tuple(
                    item
                    for item in snapshot.observations
                    if item.created_revision < newest
                )
            }
        )
        before = (
            {(m.domain.id, m.confidence) for m in classify_snapshot(earlier, known)[0]}
            if earlier.observations
            else None
        )
        current = scoped_brief(
            domain_brief(matches, unknown, snapshot.observations), snapshot.scope
        )
        if before == {(m.domain.id, m.confidence) for m in matches}:
            prior = scoped_brief(
                domain_brief(matches, unknown, earlier.observations), snapshot.scope
            )
            if prior == current:
                return None
            for name in ("unknown", "discover"):
                if name in current:
                    current[name] = [
                        q for q in current[name] if q not in prior.get(name, ())
                    ]
        if not questions:
            current.pop("unknown", None)
            current.pop("discover", None)
        return {key: value for key, value in current.items() if value} or None

    def count_use(session_id: str, mode: str, *, empty: bool = False) -> None:
        """Usage counters for the finish report; a counting failure never fails a call."""
        try:
            offer_store().count_use(session_id, mode, empty=empty)
        except SessionError:
            LOG.warning("Could not count %s use", mode)

    @contextmanager
    def configured(
        tool: str, session_id: str | None = None
    ) -> Iterator[SessionService]:
        try:
            yield service()
        except SessionError as error:
            raise ToolError(
                tool_error_message(
                    routine_diagnostic(
                        error,
                        tool=tool,
                        session_id=session_id,
                        flat_start=flat and tool == "start_exploration",
                    )
                )
            ) from None
        except ValidationError as error:
            issues = error.errors()
            first: dict[str, Any] = dict(issues[0]) if issues else {}
            raise ToolError(
                tool_error_message(
                    {
                        "error": "invalid_value",
                        "class": rejection_class("invalid_value"),
                        "tool": tool,
                        "field": ".".join(str(part) for part in first.get("loc", ())),
                        "detail": str(first.get("msg", "Invalid value."))[:300],
                        "state_changed": False,
                    }
                )
            ) from None

    @contextmanager
    def after_commit(revision: int) -> Iterator[None]:
        """A failure after a committed write must not read as 'nothing changed'."""
        try:
            yield
        except Exception as error:
            # Operators need the cause; the agent gets the safe recovery contract.
            LOG.exception("Routine step failed after commit at revision %s", revision)
            raise SessionError(
                "partial_response",
                f"The write committed at revision {revision}; a later step failed. Replay the identical request to read its result.",
                state_changed=True,
                current_revision=revision,
            ) from error

    def shortlist(
        sessions: SessionService,
        session_id: str,
        *,
        focus: str | None,
        limit: int,
        exclude: tuple[str, ...],
        detail: str | None,
    ) -> tuple[
        list[tuple[InvestigationCandidate, Surface]],
        dict[str, int],
        SessionExport,
        str | None,
    ]:
        anchored, unanchored, planned = recommendation.shortlist(
            hypothesis_planner,
            sessions,
            session_id,
            focus=focus,
            exclude=exclude,
            detail=detail,
            remaining_interactions=budget_for(
                sessions.snapshot(session_id), sessions.clock()
            ).interactions.remaining,
        )
        bundle = planned.bundle
        scope = bundle.session.scope
        omitted = len(anchored)
        planned_anchored = list(anchored)
        if retrieval_trace.enabled():
            retrieval_trace.note(
                "ranked",
                facts=len(bundle.observations),
                relations=len(bundle.relationships),
                unanchored=unanchored,
                items=[
                    trace_item(position, c, surface)
                    for position, (c, surface) in enumerate(anchored)
                ],
            )
        if scope.excluded_targets or scope.excluded_conditions:
            target_scope = scope.model_copy(update={"excluded_operations": ()})
            anchored = [
                (c, surface)
                for c, surface in anchored
                if all(
                    in_scope_guidance(line, target_scope)
                    for line in (
                        c.objective,
                        c.oracle,
                        *c.procedure,
                        *(case.comparison for case in c.variations.cases),
                    )
                )
            ]
        if retrieval_trace.enabled():
            kept_ids = {c.id for c, _ in anchored}
            retrieval_trace.note(
                "cut",
                guidance_scope=[
                    c.id for c, _ in planned_anchored if c.id not in kept_ids
                ],
                limit=[c.id for c, _ in anchored[(1 if detail else limit) :]],
            )
        deferred = {
            key: value
            for key, value in (
                ("unanchored", unanchored),
                ("outside_guidance_scope", omitted - len(anchored)),
                ("more", max(0, len(anchored) - limit)),
                (
                    "basic_checks",
                    sum(
                        1
                        for candidate, surface in anchored[limit:]
                        if is_basic(candidate, surface)
                    )
                    if not detail
                    else 0,
                ),
                ("excluded", len(exclude)),
            )
            if value
        }
        stop = None
        if bundle.session.status != "active":
            stop = f"Session is {bundle.session.status}; start a new authorized session to continue."
        elif not bundle.registration_slots:
            stop = "Investigation capacity reached. Finish existing work or close the session."
        elif not anchored and not detail:
            lifecycle = lifecycle_for(
                bundle, coverage_for(bundle), budget_for(bundle, sessions.clock())
            )
            stop = (
                "No anchored suggestion. Your own in-scope tests remain valid; observations with target, component and operation may anchor suggestions"
                + (
                    f" ({lifecycle.termination_reason})."
                    if lifecycle.termination_reason
                    else "."
                )
            )
        elif (
            "investigations" in budget_for(bundle, sessions.clock()).exhausted
            or "active_seconds" in budget_for(bundle, sessions.clock()).exhausted
        ):
            stop = (
                "Advisory effort budget reached; continue only if the operator agrees."
            )
        return anchored[: (1 if detail else limit)], deferred, bundle, stop

    def unanchored_candidate(
        sessions: SessionService,
        session_id: str,
        detail: str,
        exclude: tuple[str, ...],
    ) -> Detail | None:
        """Read the highest-ranked candidate with no authorized surface (``blocked``)
        or one by ID; ``exclude`` skips candidates already read."""
        if detail == BLOCKED:
            # From the uncapped plan, so executable work never crowds them out; the
            # usual adaptation still drops investigated or over-budget candidates.
            planned = recommendation.candidate_plan(
                hypothesis_planner, sessions, session_id, exclude=exclude
            )
            bundle = planned.bundle
            context_surfaces = bundle.contexts[-1].context.surfaces
            blocked = tuple(
                item
                for item in planned.plan.candidates
                if item.state in recommendation.ACTIONABLE
                and item.id not in exclude
                and not _candidate_surface(
                    item, planned.snapshot, bundle.session.scope, context_surfaces
                )
            )
            ranked = recommendation.rank(
                planned.plan.model_copy(update={"candidates": blocked}),
                bundle,
                limit=20,
                remaining_interactions=budget_for(
                    bundle, sessions.clock()
                ).interactions.remaining,
                snapshot=planned.snapshot,
                anchored_only=True,
            )
            found = ranked.candidates[0] if ranked.candidates else None
        else:
            planned = recommendation.candidate_plan(
                hypothesis_planner, sessions, session_id, detail=detail
            )
            bundle = planned.bundle
            found = next(
                (
                    item
                    for item in planned.plan.candidates
                    if item.id == detail
                    and item.state in recommendation.ACTIONABLE
                    and not _candidate_surface(
                        item,
                        planned.snapshot,
                        bundle.session.scope,
                        bundle.contexts[-1].context.surfaces,
                    )
                ),
                None,
            )
        if found is None:
            return None
        return blocked_detail(
            found, _unanchored_reason(found, planned.snapshot, bundle.session.scope)
        )

    def offer(
        session_id: str,
        bundle: SessionExport,
        pairs: list[tuple[InvestigationCandidate, Surface]],
    ) -> None:
        store = offer_store()
        for candidate, surface in pairs:
            document = offer_document(candidate, surface)
            # The server must be able to register every offer before exposing it.
            spec_from_offer(document, bundle.session.catalog_fingerprint, None)
            store.offer(session_id, candidate.id, bundle.session.revision, document)

    def write_observations(
        sessions: SessionService,
        session_id: str,
        observations: tuple[ObservationItem, ...],
        relations: tuple[Relation, ...],
        revision: int | None,
        request_id: str | None,
        tool: str,
    ) -> tuple[Saved, bool, int]:
        current = sessions.snapshot(session_id)
        header = current.session
        drafts = derive_drafts(observations, header.scope, session_id, "observations")
        keys = {draft.key for draft in drafts if draft.key}
        links, skipped = relationship_drafts(
            relations,
            keys,
            saved_keys(current),
            {record.id for record in current.observations},
        )
        if not drafts and not links:
            raise SessionError(
                "invalid_relationship_reference",
                "No relation could be resolved: " + " ".join(skipped)[:300],
                field="relations",
            )
        payload = {
            "observations": [draft.model_dump(mode="json") for draft in drafts],
            "relations": [link.model_dump(mode="json") for link in links],
        }
        key = (
            named_key(sessions, session_id, request_id)
            if request_id
            else write_key(request_key(tool, session_id, payload))
        )
        counts: dict[str, int] = {}

        def apply(
            db: sqlite3.Connection,
            bundle: SessionExport,
            now: datetime,
            next_revision: int,
        ) -> RoutineChange:
            check_observation_labels(bundle, drafts, "observations")
            before = len(bundle.observations)
            if drafts:
                fresh = sessions.record_observations_in(
                    db,
                    session_id,
                    ObservationBatch(
                        expected_revision=bundle.session.revision,
                        request_id=key,
                        observations=drafts,
                        relationships=links,
                    ),
                    bundle,
                    now,
                    next_revision,
                )
            else:
                fresh = sessions.record_relationships_in(
                    db, session_id, links, next_revision
                )
            counts["new"] = len(fresh.observations) - before
            counts["relations"] = len(fresh.relationships) - len(bundle.relationships)
            return RoutineChange(note=f"{len(drafts)} routine observations")

        receipt, replayed = sessions.routine_write(
            session_id, key, payload, revision, "observations_recorded", apply
        )
        positions = observation_ids(session_id, drafts)
        marked = tuple(
            observation_id
            for item, observation_id in zip(
                observations, positions.values(), strict=False
            )
            if not isinstance(item, str) and item.cleanup
        )
        if marked:
            offer_store().mark_cleanup(session_id, marked)
        ids = {name: value for name, value in positions.items() if not name.isdigit()}
        # An unkeyed executed interaction can anchor the agent's own discovery: list its
        # ID by position (after the keys) so it is never lost. Notes stay unlisted.
        ids.update(
            (name, positions[name])
            for name, draft in zip(positions, drafts, strict=True)
            if name.isdigit()
            and draft.component
            and draft.operation
            and draft.provenance == "observed"
            and (
                draft.capability_status in {None, "observed"} or verified_absence(draft)
            )
        )
        new = counts.get("new", 0)
        return (
            Saved(
                observations=new,
                unchanged=len(drafts) - new,
                relations=counts.get("relations", 0),
                ids=ids,
                skipped=skipped,
            ),
            replayed,
            receipt.revision,
        )

    def start_v2(
        objective: Short | None = None,
        scope: Scope | None = None,
        context: Short | None = None,
        effort: Effort | None = None,
        session_id: SessionRef | None = None,
        authorization_digest: str | None = None,
        request_id: RequestKey | None = None,
    ) -> StartResult:
        """Start an authorized session, or resume one by session_id.

        Line breaks in scope.statement become spaces. Do not move a URL into
        environment or restrictions. restrictions[].text is that same clause.
        """
        return start(
            objective,
            scope,
            context,
            effort,
            session_id,
            authorization_digest,
            request_id,
        )

    def start_v3(
        objective: Short | None = None,
        environment: PlanTerm | None = None,
        plan: Plan | None = None,
        also_targets: Annotated[tuple[PlanTerm, ...], Field(min_length=1, max_length=7)]
        | None = None,
        exclude: Exclusions | None = None,
        effort: Effort | None = None,
        session_id: SessionRef | None = None,
        authorization_digest: str | None = None,
        request_id: RequestKey | None = None,
        domains: Annotated[tuple[Term, ...], Field(max_length=4)] = (),
    ) -> StartResult:
        """Omit also_targets unless copying a one-target plan to other targets. domains (optional, any words) only guide suggestions; never scope."""
        notes: list[str] = []
        context: str | None = None
        with configured("start_exploration"):
            if session_id is not None:
                if (
                    any(
                        v is not None
                        for v in (
                            objective,
                            environment,
                            plan,
                            also_targets,
                            exclude,
                            effort,
                            request_id,
                        )
                    )
                    or domains
                ):
                    raise SessionError(
                        "invalid_resume",
                        "Resume takes only session_id and optional authorization_digest.",
                        field="session_id",
                    )
                scope = None
            else:
                if (
                    objective is None
                    or environment is None
                    or plan is None
                    or authorization_digest is not None
                ):
                    raise SessionError(
                        "invalid_start",
                        "Supply objective, environment and plan. Only resume accepts authorization_digest.",
                        field="plan",
                    )
                assert planning_taxonomy is not None
                scope = planning_scope(
                    environment,
                    plan,
                    exclude or Exclusions(),
                    planning_taxonomy,
                    also_targets or (),
                    notes,
                )
                context = objective
                if domains:
                    names = tuple(dict.fromkeys(" ".join(d.split()) for d in domains))
                    context = f"{objective.rstrip('.')}. {DECLARED_PREFIX} {', '.join(names)}."
                    known = domain_catalog()
                    unknown = [n for n in names if resolve_domain(n, known) is None]
                    if unknown:
                        notes.append(
                            f"Domains without catalog knowledge (kept; universal heuristics apply): {', '.join(unknown)}."
                        )
                granted = {op for t in scope.targets for op in t.operations}
                named = {
                    op
                    for phrase in detect(objective)
                    if phrase.cue in COMMAND_CUES
                    for op in operation_terms(phrase.text)
                }
                if clash := sorted(granted & named):
                    notes.append(
                        f"The objective reads as a prohibition of {', '.join(clash)}, but the plan allows it. If it is forbidden, start again without it and list it in exclude."
                    )
                known = domain_catalog()
                if known:
                    # The description alone already says which capabilities to observe
                    # first; recognition is recomputed from observations at every call.
                    heard = opening_note(
                        classify_evidence(
                            [objective],
                            tuple(dict.fromkeys(" ".join(d.split()) for d in domains)),
                            known,
                        )
                    )
                    if heard and in_scope_guidance(heard, scope):
                        notes.append(heard)
        return start(
            objective,
            scope,
            context,
            effort,
            session_id,
            authorization_digest,
            request_id,
            tuple(notes),
        )

    def start(
        objective: str | None,
        scope: Scope | SessionScope | None,
        context: str | None,
        effort: Effort | None,
        session_id: str | None,
        authorization_digest: str | None,
        request_id: str | None,
        notes: tuple[str, ...] = (),
    ) -> StartResult:
        with configured("start_exploration") as sessions:
            if session_id is not None:
                if objective or scope or context or effort:
                    raise SessionError(
                        "invalid_resume",
                        "Resume takes only session_id and optional authorization_digest.",
                        field="session_id",
                    )
                bundle = sessions.snapshot(session_id)
                manifest = bundle.session.authorization_manifest
                if manifest is None:
                    raise SessionError(
                        "authorization_provenance_missing",
                        "This legacy session has no authorization manifest; recover its original scope first.",
                    )
                if (
                    authorization_digest is not None
                    and authorization_digest != manifest.digest
                ):
                    raise SessionError(
                        "authorization_provenance_altered",
                        "The saved authorization digest differs; resolve it before resuming.",
                    )
                resumed = fit_start(
                    StartResult(
                        session_id=bundle.session.id,
                        revision=bundle.session.revision,
                        status=bundle.session.status,
                        targets={t.label: t.id for t in bundle.session.scope.targets},
                        authorization=authorization_view(
                            bundle.session.scope,
                            manifest.digest,
                            None if flat else len(bundle.session.scope.exclusions),
                            ()
                            if flat
                            else tuple(p.text for p in detect(bundle.session.charter)),
                        ),
                        next="Continue within the saved scope with explore_next.",
                    ),
                    bundle.session.scope,
                )
                if not flat:
                    return resumed
                # Added after fitting: it never costs the authorization its room.
                return resumed.model_copy(
                    update={"resume": resume_view(bundle, offer_store())}
                )
            if objective is None or scope is None:
                raise SessionError(
                    "invalid_start",
                    "Start needs objective and scope; resume needs only session_id.",
                    field="scope" if objective else "objective",
                )
            if isinstance(scope, Scope):
                session_scope, detected = build_scope(scope)
                charter = scope.statement
            else:
                session_scope, detected = scope, ()
                charter = PLANNING_CHARTER
            data = CreateSession(
                objective=objective,
                charter=charter,
                scope=session_scope,
                context=SessionContext(
                    summary=context
                    or "Context is incomplete; collect concrete observations before drawing conclusions."
                ),
                budget=SessionBudget(
                    investigations=effort.investigations if effort else None,
                    active_seconds=(effort.minutes * 60)
                    if effort and effort.minutes
                    else None,
                ),
            )
            payload = {"create": data.model_dump(mode="json")}
            base = _digest(payload)[:40]
            keys = [request_id] if request_id else [f"rs-{base}-{n}" for n in range(64)]
            for raw_key in keys:
                key = write_key(raw_key)
                previous = sessions.lookup_request(key)
                if (
                    previous is not None
                    and sessions.show(previous.session_id).status in TERMINAL
                ):
                    if request_id:
                        raise SessionError(
                            "session_closed",
                            "This request_id started a session that is now closed; use a new request_id.",
                        )
                    continue
                break
            else:
                raise SessionError(
                    "session_limit", "Too many identical starts; pass request_id."
                )
            new_id = derived_session_id(key)
            receipt = sessions.create(
                data,
                key,
                None,
                restrictions_assessed=isinstance(scope, Scope),
                session_id=new_id,
            )
            with after_commit(receipt.revision):
                replayed = previous is not None
                summary = sessions.show(receipt.session_id)
                if summary.status == "created":
                    sessions.change_status(
                        receipt.session_id,
                        StatusChange(
                            expected_revision=summary.revision,
                            request_id=f"{key[:88]}-activate",
                            status="active",
                            rationale="Begin the explicitly authorized exploration.",
                        ),
                    )
                bundle = sessions.snapshot(receipt.session_id)
                manifest = bundle.session.authorization_manifest
                return fit_start(
                    StartResult(
                        session_id=receipt.session_id,
                        revision=bundle.session.revision,
                        status=bundle.session.status,
                        replayed=replayed,
                        targets={t.label: t.id for t in bundle.session.scope.targets},
                        authorization=authorization_view(
                            bundle.session.scope,
                            manifest.digest if manifest else None,
                            None if flat else len(session_scope.exclusions),
                            detected,
                        ),
                        notes=notes[:6],
                        next="Explore in scope; explore_next offers optional suggestions."
                        if flat
                        else "Observe the authorized targets, then send observations to explore_next for candidates.",
                    ),
                    bundle.session.scope,
                )

    app.tool(name="start_exploration", annotations=WRITE)(
        start_v3 if flat else start_v2
    )

    @app.tool(annotations=WRITE)
    def explore_next(
        session_id: SessionRef,
        observations: Observations = (),
        relations: tuple[Relation, ...] = (),
        focus: Short | None = None,
        limit: int = 3,
        exclude: tuple[CandidateID, ...] = (),
        detail: DetailRef | None = None,
        revision: Revision | None = None,
        request_id: RequestKey | None = None,
        scope_offset: Annotated[int, Field(ge=0)] | None = None,
    ) -> ExploreResult:
        """Save observations; optional suggestions (limit 0: none). Registers nothing.

        detail: one candidate's procedure and oracle_source (alone). "blocked": top surfaceless candidate, read-only; exclude skips read ones.
        scope_offset alone pages the saved scope.
        """
        with configured("explore_next", session_id) as sessions:
            if scope_offset is not None:
                if (
                    observations
                    or relations
                    or (focus is not None and not flat)
                    or limit != 3
                    or exclude
                    or detail is not None
                    or revision is not None
                    or request_id is not None
                ):
                    raise SessionError(
                        "scope_read_exclusive",
                        "Use scope_offset with session_id and optional target focus."
                        if flat
                        else "scope_offset reads the saved scope and takes only session_id.",
                        field="scope_offset",
                    )
                held = sessions.snapshot(session_id).session
                manifest = held.authorization_manifest
                scope = held.scope
                target_id = None
                if focus is not None:
                    try:
                        target = TargetResolver(scope).resolve(focus, field="focus")
                    except SessionError as error:
                        error.valid_references = tuple(t.id for t in scope.targets)
                        raise
                    target_id = target.id
                    scope = scope.model_copy(
                        update={
                            "targets": (target,),
                            "seeds": tuple(
                                s for s in scope.seeds if s.target == target.id
                            ),
                        }
                    )
                shown = scope_page(
                    authorization_document(held.charter, scope, held.planning_contract),
                    manifest.digest if manifest else "missing",
                    scope_offset,
                    held.revision,
                    target_id=target_id,
                )
                if shown is None:
                    raise SessionError(
                        "scope_offset_out_of_range",
                        "scope_offset is past the end of the saved scope; "
                        "start at 0 and follow next.",
                        field="scope_offset",
                    )
                return ExploreResult(revision=held.revision, scope_view=shown)
            if not 0 <= limit <= 5:
                raise SessionError("invalid_limit", "limit is 0 to 5.", field="limit")
            if len(exclude) > 30:
                raise SessionError(
                    "invalid_limit", "exclude holds at most 30 IDs.", field="exclude"
                )
            if detail and (observations or relations):
                raise SessionError(
                    "invalid_detail",
                    "Request detail without observations; send observations in another call.",
                    field="detail",
                )
            saved = None
            replayed = False
            current = sessions.show(session_id).revision
            if observations or relations:
                saved, replayed, current = write_observations(
                    sessions,
                    session_id,
                    observations,
                    relations,
                    revision,
                    request_id,
                    "explore_next",
                )
            elif revision is not None and revision != current:
                raise SessionError(
                    "revision_conflict",
                    f"Current revision is {current}.",
                    expected_revision=revision,
                    current_revision=current,
                    state_changed=False,
                )
            if limit == 0 and detail is None:
                # Save only: the agent follows its own line; nothing is offered,
                # and the context keeps facts but drops its open questions.
                with after_commit(current) if saved is not None else nullcontext():
                    kept = sessions.snapshot(session_id)
                    count_use(session_id, "save_only")
                    return ExploreResult(
                        revision=kept.session.revision,
                        replayed=replayed,
                        saved=saved,
                        budget=budget_view(kept, sessions.clock()),
                        context=domain_context(session_id, sessions, questions=False)
                        if saved is not None and not replayed and flat
                        else None,
                    )
            with (
                after_commit(current) if saved is not None else nullcontext(),
                retrieval_trace.query(
                    "explore_next",
                    session=session_id[:12],
                    limit=limit,
                    focus=focus,
                    excluded=len(exclude),
                    detail=detail,
                    saved=len(saved.ids) if saved is not None else 0,
                ),
            ):
                picked, deferred, bundle, stop = shortlist(
                    sessions,
                    session_id,
                    focus=focus,
                    limit=limit,
                    exclude=exclude,
                    detail=detail,
                )
                if detail and not picked:
                    blocked = unanchored_candidate(
                        sessions, session_id, detail, exclude
                    )
                    if blocked is not None:
                        # Read-only: nothing is offered, so it cannot be recorded.
                        return ExploreResult(
                            revision=bundle.session.revision,
                            detail=blocked,
                            budget=budget_view(bundle, sessions.clock()),
                            stop=stop,
                        )
                    raise SessionError(
                        "candidate_unknown",
                        "No unread blocked candidate remains."
                        if detail == BLOCKED
                        else "No current anchored candidate has this ID; request a fresh shortlist.",
                        field="detail",
                    )
                multi = len(bundle.session.scope.targets) > 1
                shown_context = (
                    domain_context(session_id, sessions)
                    if saved is not None and not replayed and flat
                    else None
                )
                labels = {t.id: t.label for t in bundle.session.scope.targets}
                facts = observation_texts(bundle)

                quote_facts = True

                def trimmed(item: Brief) -> Brief:
                    if quote_facts or item.basis is None:
                        return item
                    return item.model_copy(
                        update={"basis": shorter_basis(item.basis, 0)}
                    )

                def answer(
                    chosen: list[tuple[InvestigationCandidate, Surface]],
                ) -> ExploreResult:
                    return ExploreResult(
                        revision=bundle.session.revision,
                        replayed=replayed,
                        saved=saved,
                        candidates=()
                        if detail
                        else tuple(
                            trimmed(brief(c, s, multi, labels, facts))
                            for c, s in chosen
                        ),
                        detail=detail_of(
                            chosen[0][0], chosen[0][1], multi, bundle.session.scope
                        )
                        if detail
                        else None,
                        deferred=deferred,
                        budget=budget_view(bundle, sessions.clock()),
                        stop=stop,
                        context=shown_context,
                    )

                # The shortlist keeps its ceiling. The context's open questions
                # go first ("discover", then "unknown"; the facts stay), as on a
                # save-only call; only then do the lowest-ranked offers wait for
                # the next call. Only what is shown is recorded as offered.
                def over(chosen: list[tuple[InvestigationCandidate, Surface]]) -> bool:
                    shown = answer(chosen).model_dump(mode="json")
                    return surface_bytes(shown) > SHORTLIST_BYTES

                if not detail and shown_context:
                    for question in ("discover", "unknown"):
                        if not over(picked):
                            break
                        shown_context = {
                            key: value
                            for key, value in shown_context.items()
                            if key != question
                        }
                before = [c.id for c, _ in picked]
                # Then the offers stop quoting their fact. The source ID always stays:
                # an offer that cannot be traced is worth less than one fewer offer.
                if not detail and over(picked):
                    quote_facts = False
                while not detail and len(picked) > 1 and over(picked):
                    picked = picked[:-1]
                if retrieval_trace.enabled():
                    retrieval_trace.note(
                        "shown",
                        ids=[c.id for c, _ in picked],
                        cut_by_bytes=before[len(picked) :],
                        context_questions_dropped=bool(
                            shown_context is not None
                            and not {"discover", "unknown"} & set(shown_context)
                        ),
                        stop=stop,
                    )
                offer(session_id, bundle, picked)
                if not detail:
                    # Scope pages and detail reads stay read-only: not counted.
                    count_use(session_id, "query", empty=not picked)
                return answer(picked)

    @app.tool(annotations=WRITE)
    def record_outcomes(
        session_id: SessionRef,
        outcomes: Outcomes,
        revision: Revision | None = None,
        request_id: RequestKey | None = None,
    ) -> RecordResult:
        """Record executed work only, atomically. Offered candidate, or your own test as discovery citing saved observations."""
        with configured("record_outcomes", session_id) as sessions:
            sessions.show(session_id)
            offers: dict[int, dict[str, Any]] = {}
            for index, item in enumerate(outcomes):
                if item.candidate is not None:
                    found = offer_store().latest(session_id, item.candidate)
                    if found is None:
                        raise SessionError(
                            "candidate_unknown",
                            "Use a candidate ID returned by this session's explore_next or start_exploration.",
                            field=f"outcomes.{index}.candidate",
                        )
                    offers[index] = found.document
            held_scope = sessions.snapshot(session_id).session.scope
            surfaces = tuple(
                result_surface(held_scope, item, offers.get(index))
                for index, item in enumerate(outcomes)
            )
            missing_readings: set[int] = set()
            payload = [item.model_dump(mode="json") for item in outcomes]
            for entry in payload:
                # Unset, it stays out: retries of older requests keep their key.
                if entry["follows"] is None:
                    del entry["follows"]
            key = (
                named_key(sessions, session_id, request_id)
                if request_id
                else write_key(request_key("record_outcomes", session_id, payload))
            )
            # A lost response is retried unchanged: its stored receipt answers,
            # even though the correction it carried already consumed its ref.
            corrected = (
                tuple(item.corrects for item in outcomes if item.corrects)
                if sessions.routine_replayed(
                    session_id, key, payload, "outcomes_recorded"
                )
                else check_corrections(offer_store(), session_id, outcomes, surfaces)
            )
            # An item that names its pending ref consumes that ref only; it never
            # also reconciles another pending item by matching content.
            matched = tuple(item.corrects is None for item in outcomes)
            incomplete = incomplete_keys(session_id, outcomes, surfaces)
            problems = [outcome_problems(item) for item in outcomes]
            if any(missing or conflicts for missing, conflicts in problems):
                offer_store().reconcile(
                    session_id,
                    tuple(
                        (stable, *_result_keys(session_id, item))
                        for stable, item in zip(incomplete, outcomes, strict=True)
                    ),
                    labels=tuple(
                        f"{shorten(item.discovery.title if item.discovery else item.candidate or item.summary, 70)} (incomplete)"
                        for item in outcomes
                    ),
                    surfaces=tuple(
                        surface if item.candidate or item.discovery else NO_ORIGIN
                        for item, surface in zip(outcomes, surfaces, strict=True)
                    ),
                    corrected=corrected,
                    matched=matched,
                )
                count_use(session_id, "rejected_batch")
                offer_store().count_use(session_id, "rejected", calls=len(outcomes))
                raise SessionError(
                    "incomplete_outcomes",
                    "Resend the whole batch with the missing fields; nothing was saved.",
                    field="outcomes",
                    state_changed=False,
                    pending=tuple(pending_ref(stable) for stable in incomplete),
                    missing=group_problems([missing for missing, _ in problems]),
                    conflicts=group_problems([conflicts for _, conflicts in problems]),
                )

            def apply(
                db: sqlite3.Connection,
                bundle: SessionExport,
                now: datetime,
                next_revision: int,
            ) -> RoutineChange:
                # Atomic rejection also affects items after the first error.
                saved_ids = {record.id for record in bundle.observations}
                missing_readings.update(
                    i
                    for i, item in enumerate(outcomes)
                    if item.discovery
                    and not saved_ids.issuperset(item.discovery.observation_ids)
                )
                owners = _bound_labels(bundle)
                reports: list[InvestigationOutcome] = []
                registered: list[tuple[str, str | None]] = []
                investigations = list(bundle.investigations)
                targets: dict[int, str] = {}
                for index, item in enumerate(outcomes):
                    field = f"outcomes.{index}"
                    handles = tuple(
                        canonical_evidence_handle(session_id, note.ref)
                        for note in item.evidence
                    )
                    # One label cited twice is one piece of evidence showing both.
                    shown: dict[str, list[str]] = {}
                    for handle, note in zip(handles, item.evidence, strict=True):
                        if note.shows not in shown.setdefault(handle, []):
                            shown[handle].append(note.shows)
                    for texts in shown.values():
                        if (size := len("; ".join(texts))) > 500:
                            raise SessionError(
                                "invalid_result",
                                f"The texts of one evidence ref add up to {size} characters; the limit is 500. Nothing was saved. Shorten shows, or use another ref.",
                                field=f"{field}.evidence",
                            )
                    handles = tuple(shown)
                    notes = tuple(
                        Evidence(reference=handle, observation="; ".join(texts))
                        for handle, texts in shown.items()
                    )
                    spec: InvestigationSpec | None = None
                    if index in offers:
                        try:
                            spec = spec_from_offer(
                                offers[index],
                                bundle.session.catalog_fingerprint,
                                item.oracle_source,
                            )
                        except SessionError:
                            raise
                        except (ValueError, IndexError) as error:
                            raise SessionError(
                                "invalid_offer",
                                f"Cannot register {item.candidate}. No outcomes saved. Retry independent items separately.",
                                field=f"{field}.candidate",
                            ) from error
                        candidate = InvestigationCandidate.model_validate(
                            offers[index]["candidate"]
                        )
                        surface = Surface.model_validate(offers[index]["surface"])
                        check_follows(bundle, item, surface, field)
                        allowed = surface_set(
                            bundle, surface, candidate.observation_ids
                        )
                        open_item = next(
                            (
                                record
                                for record in investigations
                                if candidate.id in record.candidate_ids
                                and record.status == "in_progress"
                            ),
                            None,
                        )
                        if open_item is not None:
                            # Work started by another writer is closed, not duplicated.
                            targets[index] = open_item.id
                        else:
                            attempts = sum(
                                candidate.id in record.candidate_ids
                                for record in investigations
                            )
                            rationale = (
                                f"Attempt {attempts + 1}; earlier attempts and their results are preserved."
                                if attempts
                                else None
                            )
                            try:
                                created = sessions.register_executed_in(
                                    db,
                                    session_id,
                                    bundle.model_copy(
                                        update={"investigations": tuple(investigations)}
                                    ),
                                    now,
                                    spec.model_copy(
                                        update={"repeat_rationale": rationale}
                                    ),
                                )
                            except SessionError as error:
                                error.field = f"{field}.candidate"
                                raise
                            investigations.append(created)
                            registered.append((created.id, rationale))
                            targets[index] = created.id
                    else:
                        assert item.discovery is not None
                        discovery = item.discovery
                        cited = discovery.observation_ids
                        scope = bundle.session.scope
                        # The first citation is the executed primary step: its saved
                        # target names the discovery's target when the agent omits it.
                        first = next(
                            (
                                SavedObservation.model_validate(
                                    record.document
                                ).observation.target
                                for record in bundle.observations
                                if cited and record.id == cited[0]
                            ),
                            None,
                        )
                        if (
                            discovery.target is None
                            and first
                            and len(scope.targets) != 1
                        ):
                            discovery = discovery.model_copy(update={"target": first})
                        if discovery.target is None and len(scope.targets) != 1:
                            raise SessionError(
                                "authorization_ambiguous_target",
                                "Name the discovery target.",
                                field=f"{field}.discovery.target",
                                valid_references=tuple(t.label for t in scope.targets),
                            )
                        target = (
                            TargetResolver(scope)
                            .resolve(
                                discovery.target, field=f"{field}.discovery.target"
                            )
                            .id
                            if discovery.target
                            else scope.targets[0].id
                        )
                        surface = Surface(
                            target=target,
                            component=canonical_term(discovery.component, "components"),
                            operation=canonical_term(discovery.operation, "operations"),
                            condition=canonical_term(discovery.condition, "conditions")
                            if discovery.condition
                            else None,
                        )
                        if not bundle.session.scope.permits(surface):
                            raise SessionError(
                                "out_of_scope",
                                "This discovery surface is outside the saved authorization.",
                                field=f"{field}.discovery",
                            )
                        check_follows(bundle, item, surface, field)
                        # The cited observations must lie on the declared surface.
                        discovery_grounding(
                            bundle,
                            cited,
                            (),
                            f"{field}.discovery",
                            surface,
                            declared=handles,
                        )
                        allowed = surface_set(bundle, surface, cited)
                    evidence_status(owners, handles, allowed, field)
                    finding = None
                    if item.finding is not None:
                        finding = FindingReport(
                            title=item.finding.title or "",
                            classification=item.outcome,  # type: ignore[arg-type]
                            environment=bundle.session.scope.environment,
                            steps=item.finding.steps,
                            expected_behavior=item.finding.expected
                            or (spec.oracle if spec else None)
                            or (item.discovery.expected if item.discovery else None),
                            oracle_source=(spec.oracle_source if spec else None)
                            or (
                                item.discovery.expected_source
                                if item.discovery
                                else None
                            ),
                            actual_behavior=item.summary,
                            evidence=notes,
                            reproducibility=item.finding.reproducibility,
                            potential_impact=item.finding.impact,
                            severity=item.finding.severity,
                            severity_rationale=item.finding.severity_rationale,
                            confidence=item.confidence,  # type: ignore[arg-type]
                            confidence_rationale=item.finding.confidence_rationale
                            or "",
                        )
                    variations = item.variations or (
                        (NOT_REPORTED,) if item.discovery else ()
                    )
                    common: dict[str, Any] = {
                        "outcome": item.outcome,
                        "observations": (item.summary,),
                        "evidence": notes,
                        "confidence": item.confidence,
                        "executed_variations": executed_cases(
                            variations,
                            InvestigationCandidate.model_validate(
                                offers[index]["candidate"]
                            ).variations.cases
                            if index in offers
                            else (),
                        ),
                        "interactions": 0,
                        "agent_effort_seconds": 0,
                        "blocked_reason": item.blocked_reason,
                        "finding": finding,
                    }
                    if index in offers:
                        reports.append(
                            InvestigationOutcome(
                                investigation_id=targets[index], **common
                            )
                        )
                    else:
                        assert item.discovery is not None
                        reports.append(
                            InvestigationOutcome(
                                completed_discovery=SpontaneousDiscovery(
                                    observation_ids=cited,
                                    observed_inconsistency=item.discovery.title,
                                    expected_behavior=item.discovery.expected,
                                    expected_source=item.discovery.expected_source,
                                    actual_behavior=item.summary,
                                    evidence=(),
                                    # Conservative default, reported back.
                                    confidence=item.confidence or "low",
                                    uncertainty="Agent-reported discovery; see summary.",
                                    reproduction="; ".join(variations)[:500],
                                ),
                                **common,
                            )
                        )
                try:
                    activity, finding_ids = sessions.apply_outcomes_in(
                        db,
                        session_id,
                        bundle.model_copy(
                            update={"investigations": tuple(investigations)}
                        ),
                        now,
                        tuple(reports),
                        next_revision + 2 * len(registered),
                        tuple(item.follows for item in outcomes),
                    )
                except SessionError as error:
                    known = {other.id for other in bundle.investigations}
                    if error.code != "duplicate_investigation":
                        raise
                    if not error.valid_references or not known.issuperset(
                        error.valid_references
                    ):
                        # Twice in this batch: the first one was not saved either.
                        error.valid_references = ()
                    else:
                        raise SessionError(
                            error.code,
                            f"This test is already recorded as {error.valid_references[0]}. If you ran it again, resend with follows set to that ID.",
                            field=error.field,
                            valid_references=error.valid_references,
                        ) from None
                    raise
                return RoutineChange(
                    note=f"Recorded {len(activity)} routine outcomes.",
                    outcomes=activity,
                    finding_ids=finding_ids,
                    registered=tuple(registered),
                )

            try:
                receipt, replayed = sessions.routine_write(
                    session_id, key, payload, revision, "outcomes_recorded", apply
                )
            except (SessionError, ValidationError) as failure:
                # No session write committed. Keep a separate warning for the
                # whole atomic batch until each independent item is retried.
                try:
                    field = failure.field if isinstance(failure, SessionError) else None
                    keys = tuple(
                        (
                            *_result_keys(
                                session_id,
                                item,
                                invalid_reading=(
                                    index in missing_readings
                                    or (field or "").startswith(
                                        f"outcomes.{index}.discovery.observation_ids"
                                    )
                                ),
                            ),
                            # The same result may be pending as incomplete.
                            incomplete[index],
                        )
                        for index, item in enumerate(outcomes)
                    )
                    # Without variations the content keys change once the agent adds
                    # them, so the title and surface name the pending result.
                    keys = tuple(
                        (found[-1], *found[:-1])
                        if item.discovery and not item.variations
                        else found
                        for found, item in zip(keys, outcomes, strict=True)
                    )
                    code = getattr(failure, "code", "invalid_value")
                    offer_store().reconcile(
                        session_id,
                        keys,
                        labels=tuple(
                            f"{shorten(item.discovery.title if item.discovery else item.candidate or 'result', 70)} ({code})"
                            for item in outcomes
                        ),
                        surfaces=surfaces,
                        # A failed correction replaces the ref it corrected.
                        corrected=corrected,
                        matched=matched,
                    )
                    if isinstance(failure, SessionError):
                        failure.pending = batch_states(keys, field)
                    count_use(session_id, "rejected_batch")
                    offer_store().count_use(session_id, "rejected", calls=len(outcomes))
                except SessionError:
                    LOG.warning("Could not retain rejected batch diagnostics")
                raise
            with after_commit(receipt.revision):
                offer_store().reconcile(
                    session_id,
                    tuple(
                        (*_result_keys(session_id, item), stable)
                        for stable, item in zip(incomplete, outcomes, strict=True)
                    ),
                    committed_revision=receipt.revision,
                    corrected=corrected,
                    matched=matched,
                )
                bundle = sessions.snapshot(session_id)
                owners = _bound_labels(bundle)
                by_id = {item.id: item for item in bundle.investigations}
                recorded: list[Recorded] = []
                new_offers: list[tuple[InvestigationCandidate, Surface]] = []
                for index, (item, investigation_id) in enumerate(
                    zip(outcomes, receipt.investigation_ids, strict=False)
                ):
                    record = by_id[investigation_id]
                    candidate_id = record.spec.source.hypothesis_id
                    attempts = sorted(
                        (
                            r
                            for r in bundle.investigations
                            if candidate_id and candidate_id in r.candidate_ids
                        ),
                        key=lambda r: (r.created_at, r.id),
                    )
                    attempt = next(
                        (n + 1 for n, r in enumerate(attempts) if r.id == record.id), 1
                    )
                    follow = None
                    if (
                        bundle.registration_slots
                        and record.outcome == "suspected_defect"
                        and index in offers
                    ):
                        original = InvestigationCandidate.model_validate(
                            offers[index]["candidate"]
                        )
                        history = tuple(
                            r
                            for r in bundle.investigations
                            if original.id in r.candidate_ids
                            or r.spec.parent_candidate_id == original.id
                        )
                        adapted = _adapt_candidate(original, history, bundle)
                        if adapted is not None:
                            surface = Surface.model_validate(offers[index]["surface"])
                            new_offers.append((adapted, surface))
                            follow = brief(
                                adapted, surface, len(bundle.session.scope.targets) > 1
                            )
                            # The follow-up repeats its parent's oracle, already
                            # shown; ``detail`` returns it in full. Compact label
                            # for the response only; the stored candidate is intact.
                            follow = follow.model_copy(
                                update={
                                    "check": "Same as parent; see detail.",
                                    "basis": None,  # its parent's, already shown
                                }
                            )
                            if adapted.objective.startswith(FOLLOW_UP_PREFIX):
                                follow = follow.model_copy(
                                    update={
                                        "title": shorten(
                                            "Reproduce: "
                                            + adapted.objective[
                                                len(FOLLOW_UP_PREFIX) :
                                            ],
                                            120,
                                        )
                                    }
                                )
                    handles = cited_evidence(record)
                    cited = (
                        record.spec.spontaneous_discovery.observation_ids
                        if record.spec.spontaneous_discovery
                        else InvestigationCandidate.model_validate(
                            offers[index]["candidate"]
                        ).observation_ids
                        if index in offers
                        else ()
                    )
                    status = evidence_status(
                        owners, handles, surface_set(bundle, record.surface, cited)
                    )
                    finding = next(
                        (
                            f.id
                            for f in bundle.findings
                            if f.investigation_id == record.id
                            and f.id in receipt.finding_ids
                        ),
                        None,
                    )
                    recorded.append(
                        Recorded(
                            candidate=item.candidate,
                            investigation=record.id,
                            attempt=attempt,
                            outcome=routine_outcome(record),
                            evidence=status,  # type: ignore[arg-type]
                            finding=finding,
                            follow_up=follow,
                        )
                    )
                if new_offers:
                    offer(session_id, bundle, new_offers)
                budget = budget_for(bundle, sessions.clock())
                declared = bundle.session.budget.investigations
                return RecordResult(
                    revision=receipt.revision,
                    replayed=replayed,
                    current_revision=bundle.session.revision if replayed else None,
                    recorded=tuple(recorded),
                    over_budget=bool(
                        declared and budget.investigations.used > declared
                    ),
                    note=EVIDENCE_NOTE
                    + (
                        " Saved without variations: say what varied next time."
                        if any(o.discovery and not o.variations for o in outcomes)
                        else ""
                    ),
                )

    def finish_exploration(
        session_id: SessionRef,
        summary: Short | None = None,
        revision: Revision | None = None,
        acknowledge_active: bool = False,
    ) -> FinishResult:
        """Complete the session; report gaps. Unexecuted offers are optional, not gaps. Planned or in-progress work blocks completion unless acknowledge_active; it stays open as a gap."""
        with configured("finish_exploration") as sessions:
            for _ in range(3):
                bundle = sessions.validate(session_id)
                header = bundle.session
                if (
                    revision is not None
                    and header.revision != revision
                    and header.status not in TERMINAL
                ):
                    raise SessionError(
                        "revision_conflict",
                        f"Current revision is {header.revision}.",
                        expected_revision=revision,
                        current_revision=header.revision,
                        state_changed=False,
                    )
                active = tuple(
                    item
                    for item in bundle.investigations
                    if item.status in {"planned", "in_progress"}
                )
                if header.status in TERMINAL or (active and not acknowledge_active):
                    break
                try:
                    receipt = sessions.change_status(
                        session_id,
                        StatusChange(
                            expected_revision=header.revision,
                            request_id=write_key(
                                request_key("finish", session_id, header.revision)
                            ),
                            status="completed",
                            rationale=summary
                            or "Routine exploration finished; gaps are reported.",
                        ),
                    )
                except SessionError as error:
                    if error.code != "revision_conflict" or revision is not None:
                        raise
                    continue
                with after_commit(receipt.revision):
                    bundle = sessions.validate(session_id)
                    return finish_report(
                        sessions, offer_store(), bundle, acknowledge_active
                    )
            return finish_report(sessions, offer_store(), bundle, acknowledge_active)

    def finish_remembering(
        session_id: SessionRef,
        summary: Short | None = None,
        revision: Revision | None = None,
        acknowledge_active: bool = False,
        memory: MemoryKey | None = None,
    ) -> FinishWithMemory:
        """Complete the session; report gaps. Unexecuted offers are optional, not gaps. Planned or in-progress work blocks completion unless acknowledge_active; it stays open as a gap. memory (only with the operator's consent) saves a sanitized coverage summary for later survey_areas; no evidence, text or permission is kept."""
        result = finish_exploration(session_id, summary, revision, acknowledge_active)
        note = None
        if memory is not None:
            with configured("finish_exploration", session_id) as sessions:
                bundle = sessions.validate(session_id)
                store = memory_factory() if memory_factory else None
                if store is None:
                    note = "Not remembered: coverage memory is not enabled."
                elif bundle.session.status not in TERMINAL:
                    note = "Not remembered: the session is not completed."
                elif synthetic(bundle):
                    note = "Not remembered: preflight or synthetic sessions are not coverage."
                else:
                    offers = offer_store()
                    documents = [
                        found.document
                        for cid in offers.offered_ids(session_id)
                        if (found := offers.latest(session_id, cid)) is not None
                    ]
                    entries = summarize(bundle, documents)
                    added = store.remember(
                        Identity(
                            memory.project,
                            memory.product,
                            memory.environment,
                            memory.version,
                        ),
                        session_id,
                        entries,
                    )
                    note = (
                        f"Remembered {added} coverage entries."
                        if added
                        else "Already remembered; nothing added."
                    )
        return FinishWithMemory(**result.model_dump(), memory=note)

    app.tool(name="finish_exploration", annotations=WRITE)(
        finish_remembering if area_survey else finish_exploration
    )
    if area_survey:
        assert planning_taxonomy is not None
        register_area_survey(
            app,
            configured,
            offer_store,
            planning_taxonomy,
            domain_catalog,
            memory_factory or (lambda: None),
            READ_ONLY_TOOL,
        )


_OPPORTUNITY_GAP = re.compile(r"^(OPP-[0-9a-f]+): registered opportunity is (\w+)$")


def described_gaps(
    bundle: SessionExport,
    gaps: tuple[str, ...],
    limit: int = 10,
    *,
    cleanup: frozenset[str] = frozenset(),
    cited: dict[str, tuple[str, ...]] | None = None,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Say why each open opportunity is open: (gaps, cleanup-only surfaces).

    Only saved scope, observations and results are used. Observations on the
    exact surface (condition included) tell observed-but-untested from never
    visited; a surface whose observations are all marked ``cleanup`` restored
    the agent's own changes and is listed apart, not as a gap; a surface only
    cited as support by a result on another surface is named as such, since a
    supporting citation does not cover it. Partial ones name their open result.
    """
    labels = {target.id: target.label for target in bundle.session.scope.targets}
    opportunities = {item.id: item for item in coverage_for(bundle).opportunities}
    cited = cited or {}

    def key(value: str | None, dimension: str) -> str | None:
        return canonical_term(value, dimension) if value else None

    on: dict[tuple[str | None, ...], list[str]] = {}
    for record in bundle.observations:
        item = SavedObservation.model_validate(record.document).observation
        coordinates = (
            item.target,
            key(item.component, "components"),
            key(item.operation, "operations"),
            key(item.condition, "conditions"),
        )
        on.setdefault(coordinates, []).append(record.id)
    described: list[str] = []
    restored: list[str] = []
    for gap in gaps:
        match = _OPPORTUNITY_GAP.match(gap)
        found = opportunities.get(match.group(1)) if match else None
        if match is None or found is None:
            described.append(gap)
            continue
        surface = found.surface
        name = (
            f"{found.id}: {labels.get(surface.target, surface.target)}/"
            f"{surface.component} {surface.operation}"
            + (f" [{surface.condition}]" if surface.condition else "")
        )
        here = on.get(
            (surface.target, surface.component, surface.operation, surface.condition),
            [],
        )
        if here and all(item in cleanup for item in here):
            restored.append(f"{name}: cleanup only ({len(here)} observation(s))")
            continue
        own = [
            item
            for item in bundle.investigations
            if item.surface.target == surface.target
            and key(item.surface.component, "components") == surface.component
            and key(item.surface.operation, "operations") == surface.operation
            and key(item.surface.condition, "conditions") == surface.condition
        ]
        supporting = sorted(
            {investigation for item in here for investigation in cited.get(item, ())}
            - {item.id for item in own}
        )
        if own:
            states = sorted({routine_outcome(item) for item in own})
            reason = f"tested ({', '.join(states)}); open until followed up"
        elif supporting:
            reason = (
                f"{len(here)} observation(s), only support for "
                f"{supporting[0][:12]}{' +' + str(len(supporting) - 1) if len(supporting) > 1 else ''}; no own result"
            )
        elif here:
            reason = f"{len(here)} observation(s), no recorded test"
        else:
            reason = "not observed"
        described.append(f"{name} {match.group(2)}: {reason}")
    return tuple(described[:limit]), tuple(restored[:limit])


def finish_report(
    sessions: SessionService,
    store: OfferStore,
    bundle: SessionExport,
    acknowledge_active: bool,
) -> FinishResult:
    header = bundle.session
    counts: dict[str, int] = {}
    for item in bundle.investigations:
        key = routine_outcome(item)
        counts[key] = counts.get(key, 0) + 1
    active = tuple(
        item
        for item in bundle.investigations
        if item.status in {"planned", "in_progress"}
    )
    blocked = tuple(item for item in bundle.investigations if item.status == "blocked")

    suspected = open_suspicions(bundle)
    executed_ids = {cid for item in bundle.investigations for cid in item.candidate_ids}
    offered = set(store.offered_ids(header.id))
    owners = _bound_labels(bundle)
    evidence = {"associated": 0, "unverified": 0, "missing": 0}
    for item in bundle.investigations:
        if item.status not in {"finished", "blocked"}:
            continue
        cited: tuple[str, ...] = ()
        if item.spec.spontaneous_discovery:
            cited = item.spec.spontaneous_discovery.observation_ids
        elif item.spec.source.hypothesis_id:
            # Same surfaces record_outcomes used: the offered candidate's citations.
            found = store.latest(header.id, item.spec.source.hypothesis_id)
            if found is not None:
                cited = InvestigationCandidate.model_validate(
                    found.document["candidate"]
                ).observation_ids
        allowed = surface_set(bundle, item.surface, cited)
        evidence[evidence_status(owners, cited_evidence(item), allowed)] += 1
    cleanup = store.cleanup_ids(header.id)
    citing: dict[str, tuple[str, ...]] = {}
    for item in bundle.investigations:
        sources: tuple[str, ...] = ()
        if item.spec.spontaneous_discovery:
            sources = item.spec.spontaneous_discovery.observation_ids
        elif item.spec.source.hypothesis_id:
            found = store.latest(header.id, item.spec.source.hypothesis_id)
            if found is not None:
                sources = InvestigationCandidate.model_validate(
                    found.document["candidate"]
                ).observation_ids
        for observation_id in sources:
            citing[observation_id] = (*citing.get(observation_id, ()), item.id)
    # Cleanup is filtered against every gap, not the lifecycle's first 8, so a
    # restored surface never hides a later open one.
    every_gap = all_known_gaps(bundle, coverage_for(bundle))
    open_areas, cleanup_only = described_gaps(
        bundle, every_gap, len(every_gap), cleanup=cleanup, cited=citing
    )
    restored = {line.split(":", 1)[0] for line in cleanup_only}
    untouched = sum(1 for gap in every_gap if gap.split(":", 1)[0] not in restored)
    open_areas = open_areas[:8]
    cleanup_only = cleanup_only[:10]
    gaps = Gaps(
        active=tuple(
            f"{item.id}: {shorten(item.spec.hypothesis, 80)}" for item in active[:10]
        ),
        blocked=tuple(
            f"{item.id}: {shorten(item.progress_rationale or 'blocked', 80)}"
            for item in blocked[:10]
        ),
        suspected_unverified=tuple(item.id for item in suspected[:10]),
        offered_not_executed=len(offered - executed_ids),
        areas_untouched=tuple(shorten(gap, 130) for gap in open_areas),
        unresolved_results=store.pending(header.id),
    )
    unresolved = store.pending_count(header.id)
    use = store.use(header.id)
    totals = (
        len(active),
        len(blocked),
        len(suspected),
        untouched,
        unresolved,
    )
    # Offers are optional suggestions: leaving some unexecuted is a choice, not a gap.
    # It stays counted (gaps.offered_not_executed) and is named apart in the report.
    status = (
        "active_work_pending"
        if header.status not in TERMINAL
        else "completed_with_gaps"
        if any(totals)
        else "completed"
    )
    optional = gaps.offered_not_executed
    manifest = header.authorization_manifest
    return FinishResult(
        status=status,  # type: ignore[arg-type]
        revision=header.revision,
        investigations=counts,
        executed=sum(1 for item in bundle.investigations if item.status == "finished"),
        blocked=len(blocked),
        findings=tuple(
            FindingLine(
                id=finding.id,
                title=shorten(finding.report.title, 120),
                classification=finding.report.classification,
                severity=finding.report.severity,
                evidence=len(finding.report.evidence),
            )
            for finding in bundle.findings[:10]
        ),
        gaps=gaps,
        evidence=evidence,
        explored={
            "observations": len(bundle.observations),
            "relations": len(bundle.relationships),
            "offered": len(offered),
            **({"unresolved_results": unresolved} if unresolved else {}),
            **({"cleanup_only": len(cleanup_only)} if cleanup_only else {}),
            "offers_investigated": len(executed_ids & offered),
            "independent_discoveries": sum(
                1 for item in bundle.investigations if item.spec.spontaneous_discovery
            ),
            # How explore_next was used (call counts, never content): a session
            # that never asked differs from one whose questions found nothing.
            **{
                name: value
                for name, value in (
                    ("queries", use.get("query", (0, 0))[0]),
                    ("queries_empty", use.get("query", (0, 0))[1]),
                    ("save_only", use.get("save_only", (0, 0))[0]),
                    ("rejected_calls", use.get("rejected_batch", (0, 0))[0]),
                    ("rejected_results", use.get("rejected", (0, 0))[0]),
                )
                if value
            },
        },
        authorization_digest=manifest.digest if manifest else None,
        report=(
            (
                f"{unresolved} rejected outcome(s) not reconciled. Totals only include saved work. "
                if unresolved
                else ""
            )
            + f"Totals: {len(active)} active, {len(blocked)} blocked, {len(suspected)} suspected, "
            f"{untouched} open areas, {len(bundle.findings)} findings. "
            + (
                f"{len(cleanup_only)} surface(s) only restored your changes (not gaps): "
                + "; ".join(shorten(line, 70).rstrip("…") for line in cleanup_only[:5])
                + ". "
                if cleanup_only
                else ""
            )
            + (
                f"{optional} optional offer(s) not executed: suggestions, not pending work. "
                if optional
                else ""
            )
            + "Evidence counts are label associations; artifacts are never opened. "
            + (
                f"Full report: `bugatlas sessions --store V3_DB report {header.id} --detail detailed`."
                if header.planning_contract
                else f"Full report: generate_session_report (full profile) or `bugatlas session report {header.id} --detail handoff`."
            )
        ),
    )
