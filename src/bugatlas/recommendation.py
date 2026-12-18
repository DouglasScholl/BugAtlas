"""The single session recommendation path.

Retrieval -> HeuristicEngine -> HypothesisPlanner -> AdaptivePlanner -> ranked
shortlist. Routine ``explore_next``, legacy ``explore_next`` and checkpoint
recommendations all call these functions, so equivalent session state yields
the same candidate order everywhere. This module composes existing components;
it does not generate candidates of its own.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Literal, Protocol

from .adaptive_planning import (
    RANKING_ENV,
    adapt_plan,
    recover_registered_followup,
    resolve_ranking_model,
)
from .context import Application, Query
from .domain_intelligence import declared_in
from .hypothesis_models import HypothesisQuery
from .hypothesis_planner import (
    HypothesisPlan,
    HypothesisPlanner,
    InvestigationCandidate,
    SessionObservationReader,
    generate_session_hypotheses,
)
from .sessions.models import SessionExport, Surface
from .sessions.observations import ObservationSnapshot

__all__ = [
    "ACTIONABLE",
    "RANKING_ENV",
    "RANKING_MODELS",
    "CandidatePlan",
    "PlanningSessions",
    "anchored",
    "candidate_plan",
    "rank",
    "ranking_model",
    "session_query",
    "shortlist",
    "surface_resolver",
]

type RankingModel = Literal["v1", "v2"]
RANKING_MODELS: tuple[RankingModel, ...] = ("v1", "v2")
ACTIONABLE = frozenset({"ready", "conditional", "context_discovery"})


def ranking_model(value: str | None = None) -> RankingModel:
    """Resolve the ranking model; unknown values fall back to v2."""
    return resolve_ranking_model(value)


class PlanningSessions(SessionObservationReader, Protocol):
    def snapshot(self, session_id: str) -> SessionExport: ...


def session_query(snapshot: ObservationSnapshot, focus: str | None) -> HypothesisQuery:
    objective = focus or snapshot.charter
    declared = declared_in((snapshot.context_summary or "",))
    return HypothesisQuery(
        objective=objective[:400],
        context=Query(
            application=Application(description=snapshot.context_summary or ""),
            domains=declared,
            text=focus or "",
            limit=50,
        ),
        limit=50,
        max_candidates=200,
        max_generated=100,
        detail="detailed",
    )


@dataclass(frozen=True)
class CandidatePlan:
    plan: HypothesisPlan
    snapshot: ObservationSnapshot
    bundle: SessionExport


def candidate_plan(
    planner: HypothesisPlanner,
    sessions: PlanningSessions,
    session_id: str,
    *,
    focus: str | None = None,
    exclude: Collection[str] = (),
    detail: str | None = None,
) -> CandidatePlan:
    """Unranked candidates for the current session state."""
    snapshot = sessions.observation_snapshot(session_id)
    plan = generate_session_hypotheses(
        planner,
        sessions,
        session_id,
        session_query(snapshot, focus),
        snapshot=snapshot,
        budget=50,
        exclude_candidate_ids=frozenset(exclude) - ({detail} if detail else set()),
    )
    bundle = sessions.snapshot(session_id)
    if detail and not any(item.id == detail for item in plan.candidates):
        recovered = recover_registered_followup(plan, bundle, detail)
        if recovered is not None:
            plan = plan.model_copy(update={"candidates": (recovered,)})
    if not bundle.registration_slots:
        # A detail read can still support an existing investigation. Never
        # send full sessions through adaptation with new work to rank.
        existing = detail and any(
            detail in item.candidate_ids and item.status == "in_progress"
            for item in bundle.investigations
        )
        if not existing:
            plan = plan.model_copy(update={"candidates": ()})
    return CandidatePlan(plan, snapshot, bundle)


def rank(
    plan: HypothesisPlan,
    bundle: SessionExport,
    *,
    limit: int,
    remaining_interactions: int | None,
    focus: str | None = None,
    model: str | None = None,
    snapshot: ObservationSnapshot | None = None,
    anchored_only: bool = False,
) -> HypothesisPlan:
    """Rank with session history; the only place ranking policy is applied.

    ``anchored_only`` restricts selection to candidates with one authorized
    surface, for interfaces that show only those (routine and checkpoints).
    Legacy ``explore_next`` lists unanchored candidates too, so it ranks all.
    """
    return adapt_plan(
        plan,
        bundle,
        candidate_limit=limit,
        remaining_interactions=remaining_interactions,
        ranking_model=ranking_model(model),
        focus=focus,
        surface_of=surface_resolver(snapshot, bundle) if snapshot else None,
        anchored_only=anchored_only and snapshot is not None,
    )


def surface_resolver(
    snapshot: ObservationSnapshot, bundle: SessionExport
) -> Callable[[InvestigationCandidate], Surface | None]:
    """The authorized surface each interface would anchor a candidate to."""
    from .exploration_workflow import _candidate_surface

    context_surfaces = bundle.contexts[-1].context.surfaces

    def resolve(item: InvestigationCandidate) -> Surface | None:
        return _candidate_surface(
            item, snapshot, bundle.session.scope, context_surfaces
        )

    return resolve


def anchored(
    plan: HypothesisPlan,
    snapshot: ObservationSnapshot,
    bundle: SessionExport,
    *,
    detail: str | None = None,
    model: str | None = None,
) -> tuple[list[tuple[InvestigationCandidate, Surface]], int]:
    """Actionable candidates with one authorized surface, in ranked order."""
    from .exploration_workflow import _candidate_surface

    context_surfaces = bundle.contexts[-1].context.surfaces
    pairs: list[tuple[InvestigationCandidate, Surface]] = []
    unanchored = 0
    for item in plan.candidates:
        if item.state not in ACTIONABLE or (detail is not None and item.id != detail):
            continue
        surface = _candidate_surface(
            item, snapshot, bundle.session.scope, context_surfaces
        )
        if surface is None:
            unanchored += 1
        else:
            pairs.append((item, surface))
    if ranking_model(model) == "v1":
        # Historical routine behavior: ready candidates first.
        pairs.sort(key=lambda pair: (pair[0].state != "ready",))
    return pairs, unanchored


def shortlist(
    planner: HypothesisPlanner,
    sessions: PlanningSessions,
    session_id: str,
    *,
    focus: str | None = None,
    exclude: Collection[str] = (),
    detail: str | None = None,
    remaining_interactions: int | None = None,
    model: str | None = None,
) -> tuple[list[tuple[InvestigationCandidate, Surface]], int, CandidatePlan]:
    """The authoritative ranked, anchored shortlist (up to 20 candidates)."""
    planned = candidate_plan(
        planner, sessions, session_id, focus=focus, exclude=exclude, detail=detail
    )
    plan = planned.plan
    if not detail:
        plan = rank(
            plan,
            planned.bundle,
            limit=20,
            # The v1 rollback keeps routine's historical unbudgeted ranking.
            remaining_interactions=(
                None if ranking_model(model) == "v1" else remaining_interactions
            ),
            focus=focus,
            model=model,
            snapshot=planned.snapshot,
            anchored_only=True,
        )
    pairs, unanchored = anchored(
        plan, planned.snapshot, planned.bundle, detail=detail, model=model
    )
    if not detail and plan is not planned.plan:
        # Ranking keeps anchored work only; count blocked work before that cut so
        # it stays visible however many anchored candidates compete.
        _, unanchored = anchored(
            planned.plan, planned.snapshot, planned.bundle, model=model
        )
    return pairs, unanchored, CandidatePlan(plan, planned.snapshot, planned.bundle)
