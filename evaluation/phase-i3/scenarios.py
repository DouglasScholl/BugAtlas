"""Fictional scenarios for contextual exploratory intelligence (I3/I4).

No product names, data or rules: every record is invented and minimal. Observations
use the same fields a session stores; nothing here states a business rule.
"""

from __future__ import annotations

import tempfile
from collections import Counter
from pathlib import Path

from bugatlas import value_model
from bugatlas.context import Query
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import HypothesisPlanner
from bugatlas.retrieval import Retrieval
from bugatlas.sessions.observations import Observation, ObservationDraft, Relationship

ROOT = Path(__file__).resolve().parents[2] / "knowledge"


def _obs(index: int, **fields: object) -> Observation:
    return Observation(
        id="OBS-" + f"{index:x}" * 24,
        session_revision=1,
        created_revision=1,
        updated_revision=1,
        observation=ObservationDraft(**fields),
        fingerprint=f"{index:x}" * 64,
    )


def _rel(
    index: int, kind: str, *records: Observation, description=None
) -> Relationship:
    return Relationship(
        id="REL-" + f"{index:x}" * 24,
        session_revision=1,
        created_revision=1,
        updated_revision=1,
        kind=kind,
        observation_ids=tuple(item.id for item in records),
        description=description,
        provenance="observed",
        fingerprint=f"{index:x}" * 64,
    )


def scenarios() -> dict[str, dict]:
    """Five fictional scenarios: name -> observations, relationships, query terms."""
    out: dict[str, dict] = {}

    # 1. A list and a dashboard present different totals for the same quantity.
    a = _obs(
        1,
        kind="derived_value",
        subject="Parcel list total",
        target="depot",
        component="data_table",
        operation="read",
        attribute="parcel_total",
        value=120,
    )
    b = _obs(
        2,
        kind="derived_value",
        subject="Dashboard parcel total",
        target="depot",
        component="dashboard",
        operation="read",
        attribute="parcel_total",
        value=118,
    )
    out["totals_diverge"] = {
        "observations": (a, b),
        "relationships": (_rel(1, "shared_data", a, b),),
        "components": ("data_table", "dashboard"),
        "operations": ("read",),
    }

    # 2. Two features share data but describe different inclusion criteria.
    c = _obs(
        3,
        kind="constraint",
        subject="Shipment report",
        detail="Counts only dispatched shipments",
        target="depot",
        component="report",
        operation="read",
    )
    d = _obs(
        4,
        kind="constraint",
        subject="Shipment dashboard",
        detail="Counts every shipment created",
        target="depot",
        component="dashboard",
        operation="read",
    )
    out["criteria_differ"] = {
        "observations": (c, d),
        "relationships": (_rel(2, "shared_data", c, d),),
        "components": ("report", "dashboard"),
        "operations": ("read",),
    }

    # 3. The same entity is seen in different states after a transition.
    e = _obs(
        5,
        kind="state",
        subject="Parcel P1 on the detail page",
        entity_id="parcel_p1",
        state="delivered",
        target="depot",
        component="form",
        operation="read",
    )
    f = _obs(
        6,
        kind="state",
        subject="Parcel P1 in the queue",
        entity_id="parcel_p1",
        state="in_transit",
        target="depot",
        component="data_table",
        operation="read",
    )
    out["states_inconsistent"] = {
        "observations": (e, f),
        "relationships": (_rel(3, "state_dependent_operation", e, f),),
        "components": ("form", "data_table"),
        "operations": ("read",),
    }

    # 4. Similar components in different screens whose observed behavior differs.
    g = _obs(
        7,
        kind="feature",
        subject="Parcel filter by status",
        detail="Filter keeps the page number",
        target="depot",
        component="data_table",
        operation="filter",
    )
    h = _obs(
        8,
        kind="feature",
        subject="Invoice filter by status",
        detail="Filter resets to page one",
        target="ledger",
        component="data_table",
        operation="filter",
    )
    out["similar_components"] = {
        "observations": (g, h),
        "relationships": (),
        "components": ("data_table",),
        "operations": ("filter",),
    }

    # 5. A simple system in which nothing contradictory was observed.
    i = _obs(
        9,
        kind="feature",
        subject="Parcel filter by status",
        detail="Rows match the chosen status",
        target="depot",
        component="data_table",
        operation="filter",
    )
    j = _obs(
        10,
        kind="feature",
        subject="Parcel sort by date",
        detail="Rows follow the date order",
        target="depot",
        component="data_table",
        operation="sort",
    )
    out["simple_consistent"] = {
        "observations": (i, j),
        "relationships": (),
        "components": ("data_table",),
        "operations": ("filter", "sort"),
    }
    return out


def planner() -> HypothesisPlanner:
    index = Path(tempfile.mkdtemp()) / "index.sqlite3"
    retrieval = Retrieval(ROOT, index)
    retrieval.build_index()
    return HypothesisPlanner(HeuristicEngine(ROOT, retrieval))


def run(name: str, spec: dict, engine: HypothesisPlanner) -> list[dict]:
    """Candidates in planner order with the value-model priority (no execution history)."""
    targets = {item.observation.target for item in spec["observations"]}
    plan = engine.generate(
        HypothesisQuery(
            objective=f"Explore {name}",
            target_id=min(targets),
            allowed_components=spec["components"],
            allowed_operations=spec["operations"],
            context=Query(
                components=spec["components"],
                operations=spec["operations"],
                target=min(targets),
                origins={"operations": "observed"},
            ),
            limit=10,
        ),
        observations=spec["observations"],
        relationships=spec["relationships"],
    )
    cited = {
        item.id: value_model._Cited(
            item.observation.target,
            item.observation.component,
            item.observation.operation,
            item.observation.condition,
            item.updated_revision,
        )
        for item in spec["observations"]
    }
    context = value_model.RankingContext(
        cited=cited,
        relation_count=Counter(),
        executed=(),
        executed_families=Counter(),
        family_revision={},
        covered=set(),
        last_outcome_revision=0,
        goal_words=set(),
        streak=(None, 0),
    )
    rows = []
    for item in plan.candidates:
        valuation = value_model.valuate(item, context)
        rows.append(
            {
                "source": item.source,
                "state": item.state,
                "title": item.objective,
                "procedure": list(item.procedure),
                "oracle": item.oracle,
                "oracle_basis": item.oracle_provenance,
                "uncertainty": item.oracle_uncertainty,
                "family": "/".join(valuation.family),
                "priority": valuation.priority,
            }
        )
    rows.sort(key=lambda row: (-row["priority"], row["title"]))
    return rows
