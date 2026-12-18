"""MCP wiring for the opt-in area survey and coverage memory (TASK-074).

``survey_areas`` is read-only: it never creates or changes a session, never
writes an offer and never grants anything. With ``session_id`` it only reads the
saved scope and results to re-evaluate focus. Coverage memory is written only by
``finish_exploration`` when the agent passes ``remember`` (opt-in server flag).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from typing import Annotated, Any

from pydantic import Field

from . import vocabulary
from .area_planning import Prior, kinds_of, survey
from .coverage_memory import CoverageMemory, Identity
from .knowledge.models import Taxonomy
from .routine_contract import (
    AreaKey,
    MemoryKey,
    SessionRef,
    Short,
    SurveyArea,
    SurveyLink,
    SurveyResult,
    Term,
)
from .sessions.models import SessionExport
from .sessions.offers import OfferStore
from .sessions.service import SessionService
from .sessions.store import SessionError

SURVEY_TOOL = "survey_areas"
CAPABILITY = "area_survey"
_RESULT = {
    "passed": "passed",
    "confirmed_defect": "confirmed",
    "suspected_defect": "suspected",
    "inconclusive": "inconclusive",
}


def catalog_mechanisms(domains: Sequence[Any]) -> tuple[tuple[str, Any], ...]:
    """Catalog rules with explicit signal groups (all groups must be present)."""
    found: list[tuple[str, Any]] = []
    for domain in domains:
        for capability in getattr(domain, "capabilities", ()):
            for rule in capability.rules:
                if rule.signal_groups:
                    found.append((rule.id, tuple(tuple(g) for g in rule.signal_groups)))
    return tuple(found)


def session_priors(
    bundle: SessionExport, offers: OfferStore | None
) -> tuple[list[Prior], str | None]:
    """Current-session coverage (same version by definition) and a streak note."""
    labels = {t.id: t.label for t in bundle.session.scope.targets}
    priors: list[Prior] = []
    executed_ids: set[str] = set()
    ordered: list[tuple[str, str, str]] = []
    for item in sorted(
        bundle.investigations,
        key=lambda i: (i.outcome_revision or i.context_revision, i.updated_at, i.id),
    ):
        label = labels.get(item.surface.target, item.surface.target)
        if item.spec.source.hypothesis_id:
            executed_ids.add(item.spec.source.hypothesis_id)
        if item.status == "blocked":
            result = "blocked"
        elif item.status in {"planned", "in_progress"}:
            result = "partial"
        else:
            result = _RESULT.get(item.outcome, "")
        if not result:
            continue
        for kind in kinds_of(item.spec.hypothesis) or ("basic",):
            priors.append(
                Prior(
                    area=label,
                    kind=kind,
                    result=result,  # type: ignore[arg-type]
                )
            )
            if result == "passed":
                ordered.append((label, kind, item.id))
    if offers is not None:
        for candidate_id in offers.offered_ids(bundle.session.id):
            if candidate_id in executed_ids:
                continue
            offer = offers.latest(bundle.session.id, candidate_id)
            if offer is None:
                continue
            target = offer.document.get("surface", {}).get("target", "")
            text = str(offer.document.get("candidate", {}).get("objective", ""))
            for kind in kinds_of(text) or ("basic",):
                priors.append(
                    Prior(area=labels.get(target, target), kind=kind, result="offered")
                )
    note = None
    runs = [(a, k) for a, k, _ in ordered]
    if len(runs) >= 3 and len(set(runs[-3:])) == 1:
        last_area, last_kind = runs[-1]
        note = (
            f"Diminishing returns: the last three results were equivalent {last_kind} passes "
            f"on {last_area}. Prefer an unexplored flow unless a discrepancy is open."
        )
    return priors, note


def register_area_survey(
    app: Any,
    configured: Callable[..., AbstractContextManager[SessionService]],
    offer_store: Callable[[], OfferStore],
    taxonomy: Taxonomy,
    domain_catalog: Callable[[], Sequence[Any]],
    memory_factory: Callable[[], CoverageMemory | None],
    read_only: Any,
) -> None:
    def canonical(term: str) -> str:
        return vocabulary.resolve(term, "operations", taxonomy.operations).key

    def survey_areas(
        objective: Short,
        areas: Annotated[tuple[SurveyArea, ...], Field(min_length=1, max_length=12)],
        links: Annotated[tuple[SurveyLink, ...], Field(max_length=12)] = (),
        exclude: Annotated[tuple[Term, ...], Field(max_length=16)] = (),
        focus: AreaKey | None = None,
        budget: Annotated[int, Field(ge=1, le=100)] | None = None,
        memory: MemoryKey | None = None,
        session_id: SessionRef | None = None,
        intent: AreaKey | None = None,
        limit: Annotated[int, Field(ge=1, le=5)] = 3,
    ) -> SurveyResult:
        """Before start_exploration, or with session_id to re-focus: rank known areas by functional value; advisory, any authorized area may be chosen. Read-only: saves and grants nothing. allowed: operator's operations per area; exclude: vetoed operations; focus: the only area to compare; intent: your prior choice; budget: investigations."""
        with configured(SURVEY_TOOL, session_id) as sessions:
            ids = [a.id for a in areas]
            if len(set(ids)) != len(ids):
                raise SessionError(
                    "invalid_survey", "Area ids must be distinct.", field="areas"
                )
            for name, value in (("focus", focus), ("intent", intent)):
                if value is not None and value not in ids:
                    raise SessionError(
                        "invalid_survey",
                        f"{name} must be one of the area ids.",
                        field=name,
                    )
            for index, link in enumerate(links):
                if not set(link.between) <= set(ids) or len(set(link.between)) != 2:
                    raise SessionError(
                        "invalid_survey",
                        "Link two distinct area ids.",
                        field=f"links.{index}.between",
                    )
            priors: list[Prior] = []
            notes: list[str] = []
            plan: dict[str, tuple[str, ...]] | None = None
            vetoes = list(exclude)
            if session_id is not None:
                bundle = sessions.snapshot(session_id)
                scope = bundle.session.scope
                vetoes += list(scope.excluded_operations)
                plan = {
                    t.label: tuple(
                        op for op in t.operations if op not in scope.excluded_operations
                    )
                    for t in scope.targets
                }
                found, streak = session_priors(bundle, offer_store())
                priors += found
                if streak:
                    notes.append(streak)
            memory_note = None
            if memory is not None:
                store = memory_factory()
                if store is None:
                    memory_note = "Coverage memory is not enabled on this server."
                else:
                    recalled, memory_note = store.recall(
                        Identity(
                            memory.project,
                            memory.product,
                            memory.environment,
                            memory.version,
                        )
                    )
                    priors += recalled
            result = survey(
                objective,
                areas,
                links=links,
                vetoes=vetoes,
                focus=focus,
                limit=limit,
                investigations=budget,
                priors=priors,
                canonical=canonical,
                plan=plan,
                intent=intent,
                catalog=catalog_mechanisms(domain_catalog()),
                memory_note=memory_note,
            )
            if notes:
                result = result.model_copy(
                    update={"notes": tuple(dict.fromkeys((*notes, *result.notes)))[:5]}
                )
            return result

    app.tool(name=SURVEY_TOOL, annotations=read_only)(survey_areas)
