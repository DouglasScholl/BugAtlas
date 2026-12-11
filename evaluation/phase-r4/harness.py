"""R4 offline ranking evaluation over fictional application fixtures.

Usage:
  uv run python evaluation/phase-r4/harness.py check FIXTURE.json...
  uv run python evaluation/phase-r4/harness.py pools SPLIT OUT_DIR
  uv run python evaluation/phase-r4/harness.py evaluate SPLIT LABEL_DIR OUT.json
  uv run python evaluation/phase-r4/harness.py behavior OUT.json

Fixtures are fictional. Sessions are created through the routine MCP tools in
process (official SDK memory transport) on temporary SQLite stores; the full
candidate pool is read through ``bugatlas.recommendation`` so both ranking
models see exactly the same candidates. Scores are ranking signals, not defect
probabilities, and no result here measures real-agent productivity.
"""

from __future__ import annotations

import asyncio
import hashlib
import itertools
import json
import math
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import TypeAdapter

from bugatlas import recommendation
from bugatlas.adaptive_planning import _tier
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_planner import HypothesisPlanner, InvestigationCandidate
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.retrieval import Retrieval
from bugatlas.routine_contract import Effort, Observations, Relation, Scope
from bugatlas.sessions.analysis import budget_for
from bugatlas.sessions.models import Surface
from bugatlas.sessions.service import SessionService
from bugatlas.value_model import area_family, is_basic

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
MODELS = ("v1", "v2")


def check(paths: list[str]) -> int:
    failures = 0
    for name in paths:
        data = json.loads(Path(name).read_text(encoding="utf-8"))
        try:
            for key in ("id", "split", "title", "functional_context", "objective"):
                if not isinstance(data.get(key), str) or not data[key]:
                    raise ValueError(f"missing {key}")
            Scope.model_validate(data["scope"])
            TypeAdapter(Observations).validate_python(data["observations"])
            for item in data.get("relations", []):
                Relation.model_validate(item)
            if data.get("effort"):
                Effort.model_validate(data["effort"])
            print(f"ok {name}")
        except Exception as error:  # noqa: BLE001 - report every fixture
            failures += 1
            print(f"FAIL {name}: {str(error)[:600]}")
    return 1 if failures else 0


def fixtures(split: str) -> list[dict[str, Any]]:
    folder = FIXTURES / split
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("*.json"))
    ]


class Lab:
    """A temporary routine server plus direct access to the same stores."""

    def __init__(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="bugatlas-r4-"))
        self.config = ServerConfig(
            root=ROOT / "knowledge",
            index=self.dir / "knowledge.sqlite3",
            session_store=self.dir / "sessions.sqlite3",
            tool_profile="routine",
        )
        self.app = create_server(self.config)
        retrieval = Retrieval(self.config.root, self.config.index)
        self.engine = HeuristicEngine(self.config.root, retrieval)
        self.planner = HypothesisPlanner(self.engine)
        from bugatlas.retrieval_index import fingerprint

        self.sessions = SessionService(
            self.dir / "sessions.sqlite3",
            fingerprint(retrieval.catalog),
            retrieval=retrieval,
            planner=self.engine,
        )

    async def call(self, client: Any, tool: str, arguments: dict[str, Any]) -> Any:
        result = await client.call_tool(tool, arguments)
        body = json.loads(result.content[0].text)
        if result.isError:
            raise RuntimeError(f"{tool}: {body}")
        return body

    async def prepare(self, client: Any, fixture: dict[str, Any]) -> str:
        started = await self.call(
            client,
            "start_exploration",
            {
                "objective": fixture["objective"],
                "scope": fixture["scope"],
                **({"context": fixture["context"]} if fixture.get("context") else {}),
                **({"effort": fixture["effort"]} if fixture.get("effort") else {}),
            },
        )
        session_id = started["session_id"]
        await self.call(
            client,
            "explore_next",
            {
                "session_id": session_id,
                "observations": fixture["observations"],
                "relations": fixture.get("relations", []),
            },
        )
        return str(session_id)

    def pool(self, session_id: str) -> list[tuple[InvestigationCandidate, Surface]]:
        planned = recommendation.candidate_plan(self.planner, self.sessions, session_id)
        pairs, _ = recommendation.anchored(
            planned.plan, planned.snapshot, planned.bundle, model="v2"
        )
        return pairs

    def ranked(
        self,
        session_id: str,
        model: str,
        *,
        remaining: int | None = None,
    ) -> list[tuple[InvestigationCandidate, Surface]]:
        pairs, _, _ = recommendation.shortlist(
            self.planner,
            self.sessions,
            session_id,
            remaining_interactions=remaining,
            model=model,
        )
        return pairs


def describe(candidate: InvestigationCandidate, surface: Surface) -> dict[str, Any]:
    """Blind description for labeling: no score, rank or ranking signal."""
    return {
        "id": candidate.id,
        "surface": {
            "component": surface.component,
            "operation": surface.operation,
            "condition": surface.condition,
        },
        "origin": candidate.source,
        "state": candidate.state,
        "objective": candidate.objective,
        "failure_mechanism": candidate.failure_mechanism,
        "expected_relationship": candidate.expected_relationship,
        "oracle": candidate.oracle,
        "oracle_basis": candidate.oracle_provenance,
        "prerequisites": list(candidate.prerequisites),
        "effort": candidate.effort,
        "variation_cases": len(candidate.variations.cases),
    }


async def with_session(fixture: dict[str, Any]) -> tuple[Lab, str, Any]:
    lab = Lab()
    return lab, "", None


def pools(split: str, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)

    async def run() -> None:
        for fixture in fixtures(split):
            lab = Lab()
            async with create_connected_server_and_client_session(lab.app) as client:
                session_id = await lab.prepare(client, fixture)
            pairs = lab.pool(session_id)
            items = sorted(
                (describe(c, s) for c, s in pairs),
                key=lambda item: hashlib.sha256(item["id"].encode()).hexdigest(),
            )
            (out / f"{fixture['id']}.json").write_text(
                json.dumps(
                    {
                        "fixture": fixture["id"],
                        "title": fixture["title"],
                        "candidates": items,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            print(f"{fixture['id']}: {len(items)} candidates")

    asyncio.run(run())


def ndcg(ranked: list[str], gains: dict[str, int], k: int = 3) -> float:
    def dcg(values: list[int]) -> float:
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values[:k]))

    ideal = dcg(sorted(gains.values(), reverse=True))
    return dcg([gains.get(item, 0) for item in ranked]) / ideal if ideal else 1.0


def evaluate(split: str, labels: Path, output: Path) -> None:
    """Score both models against blind graded labels (0-3)."""

    async def run() -> dict[str, Any]:
        rows = []
        for fixture in fixtures(split):
            label_doc = json.loads(
                (labels / f"{fixture['id']}.json").read_text(encoding="utf-8")
            )
            gains = {item["id"]: int(item["grade"]) for item in label_doc["labels"]}
            basic_flags = {
                item["id"]: bool(item.get("basic")) for item in label_doc["labels"]
            }
            gates = {item["id"] for item in label_doc["labels"] if item.get("gate")}
            lab = Lab()
            async with create_connected_server_and_client_session(lab.app) as client:
                session_id = await lab.prepare(client, fixture)
            row: dict[str, Any] = {"fixture": fixture["id"]}
            meaningful = sum(1 for g in gains.values() if g >= 2)
            for model in MODELS:
                pairs = lab.ranked(session_id, model)
                top = [c.id for c, _ in pairs[:3]]
                unlabeled = [item for item in top if item not in gains]
                row[model] = {
                    "top3": [
                        {
                            "id": c.id,
                            "grade": gains.get(c.id),
                            "basic": is_basic(c, s),
                            "family": "/".join(area_family(c, s)),
                            "objective": c.objective[:140],
                        }
                        for c, s in pairs[:3]
                    ],
                    "ndcg3": round(ndcg(top, gains), 4),
                    "basic_in_top3": sum(1 for c, s in pairs[:3] if is_basic(c, s)),
                    "labeled_basic_in_top3": sum(
                        1 for item in top if basic_flags.get(item)
                    ),
                    "gate_promoted": bool(gates & set(top)),
                    "unlabeled_in_top3": len(unlabeled),
                }
            row["meaningful_ready"] = meaningful
            row["gates_labeled"] = len(gates)
            rows.append(row)
            print(
                f"{fixture['id']}: v1 {row['v1']['ndcg3']} v2 {row['v2']['ndcg3']}",
                file=sys.stderr,
            )
        summary = {
            model: {
                "mean_ndcg3": round(
                    sum(r[model]["ndcg3"] for r in rows) / max(1, len(rows)), 4
                ),
                "basic_share_top3": round(
                    sum(r[model]["basic_in_top3"] for r in rows)
                    / max(1, 3 * len(rows)),
                    4,
                ),
                "gate_cases_promoted": sum(r[model]["gate_promoted"] for r in rows),
            }
            for model in MODELS
        }
        summary["v2_not_worse_every_fixture"] = all(
            r["v2"]["ndcg3"] >= r["v1"]["ndcg3"] - 1e-9 for r in rows
        )
        summary["fixtures"] = len(rows)
        return {"split": split, "summary": summary, "rows": rows}

    result = asyncio.run(run())
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result["summary"], indent=2))


def entropy(values: list[str]) -> float:
    counts = Counter(values)
    total = len(values)
    return (
        -sum(n / total * math.log2(n / total) for n in counts.values())
        if total
        else 0.0
    )


OUTCOME_CYCLE = (
    "passed",
    "suspected_defect",
    "passed",
    "blocked",
    "inconclusive",
    "passed",
    "confirmed_defect",
    "passed",
)


async def sequence(fixture: dict[str, Any], model: str, rounds: int = 8) -> dict:
    """Execute the top candidate each round and record a scripted outcome."""
    import os

    os.environ[recommendation.RANKING_ENV] = model
    lab = Lab()
    families: list[str] = []
    alternatives: list[bool] = []
    admissible: list[bool] = []
    executed: list[str] = []
    async with create_connected_server_and_client_session(lab.app) as client:
        session_id = await lab.prepare(client, fixture)
        for index in range(rounds):
            shortlist = await lab.call(
                client, "explore_next", {"session_id": session_id, "limit": 3}
            )
            if not shortlist.get("candidates"):
                break
            pick = shortlist["candidates"][0]
            pairs = {c.id: (c, s) for c, s in lab.ranked(session_id, model)}
            candidate, surface = pairs.get(pick["id"], (None, None))
            family = (
                "/".join(area_family(candidate, surface))
                if candidate is not None and surface is not None
                else pick["area"]
            )
            families.append(family)
            alternatives.append(
                any("/".join(area_family(c, s)) != family for c, s in pairs.values())
            )
            # Admissible: an alternative the R2 policy lets precede the pick
            # (unsupported conditional work never precedes executable work).
            admissible.append(
                any(
                    "/".join(area_family(c, s)) != family
                    and (candidate is None or _tier(c) <= _tier(candidate))
                    for c, s in pairs.values()
                )
            )
            executed.append(pick["id"])
            outcome = OUTCOME_CYCLE[index % len(OUTCOME_CYCLE)]
            item: dict[str, Any] = {
                "candidate": pick["id"],
                "outcome": outcome,
                "summary": f"Scripted {outcome} for round {index + 1}",
                "variations": ["representative"],
                "evidence": [
                    {"ref": f"r{index + 1}.png", "shows": "fictional capture"}
                ],
            }
            if outcome == "blocked":
                item.pop("evidence")
                item["blocked_reason"] = "Fixture prerequisite unavailable"
            if outcome in {"suspected_defect", "confirmed_defect"}:
                item["confidence"] = "medium"
                item["finding"] = {
                    "title": f"Scripted finding {index + 1}",
                    "expected": "The fixture expectation holds",
                    "steps": ["Repeat the fixture procedure"],
                    "confidence_rationale": "Scripted",
                    **(
                        {"reproducibility": "always"}
                        if outcome == "confirmed_defect"
                        else {}
                    ),
                }
            try:
                await lab.call(
                    client,
                    "record_outcomes",
                    {"session_id": session_id, "outcomes": [item]},
                )
            except RuntimeError as error:
                if "require an oracle" not in str(error):
                    raise
                # Catalog candidates carry no saved oracle source; name one.
                item["oracle_source"] = "Scripted fixture expectation"
                await lab.call(
                    client,
                    "record_outcomes",
                    {"session_id": session_id, "outcomes": [item]},
                )
    run_lengths = [1]
    for prev, cur in itertools.pairwise(families):
        run_lengths.append(run_lengths[-1] + 1 if cur == prev else 1)

    # A run counts against the R2 gate only while another family was offered.
    def runs(flags: list[bool]) -> int:
        longest = current = 1 if families else 0
        for index in range(1, len(families)):
            same = families[index] == families[index - 1]
            current = current + 1 if same and flags[index] else 1
            longest = max(longest, current)
        return longest

    os.environ.pop(recommendation.RANKING_ENV, None)
    return {
        "executed": len(executed),
        "distinct_families": len(set(families)),
        "family_entropy": round(entropy(families), 4),
        "max_consecutive_family": max(run_lengths) if families else 0,
        "max_consecutive_with_alternative": runs(alternatives),
        "max_consecutive_with_admissible_alternative": runs(admissible),
        "families": families,
    }


def behavior(output: Path) -> None:
    """Sequences, short budgets and interface consistency on development fixtures."""

    async def run() -> dict[str, Any]:
        result: dict[str, Any] = {"sequences": {}, "budgets": {}, "consistency": {}}
        for fixture in fixtures("development"):
            result["sequences"][fixture["id"]] = {
                model: await sequence(fixture, model) for model in MODELS
            }
            lab = Lab()
            async with create_connected_server_and_client_session(lab.app) as client:
                session_id = await lab.prepare(client, fixture)
                routine = await lab.call(
                    client, "explore_next", {"session_id": session_id, "limit": 5}
                )
            budgets = {}
            for remaining in (1, 3, None):
                budgets[str(remaining)] = {
                    model: [
                        {"effort": c.effort, "basic": is_basic(c, s)}
                        for c, s in lab.ranked(session_id, model, remaining=remaining)[
                            :3
                        ]
                    ]
                    for model in MODELS
                }
            result["budgets"][fixture["id"]] = budgets
            checkpoint = [
                item.hypothesis_id
                for item in lab.sessions.recommendations(session_id, 5)
                if item.hypothesis_id
            ]
            routine_ids = [item["id"] for item in routine["candidates"]]
            result["consistency"][fixture["id"]] = {
                "routine": routine_ids,
                "checkpoint": checkpoint,
                "same_order": checkpoint[: len(routine_ids)] == routine_ids,
            }
            budget = budget_for(lab.sessions.snapshot(session_id), lab.sessions.clock())
            result["consistency"][fixture["id"]]["interactions_remaining"] = (
                budget.interactions.remaining
            )
        return result

    data = asyncio.run(run())
    output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    summary = {
        model: {
            "mean_entropy": round(
                sum(v[model]["family_entropy"] for v in data["sequences"].values())
                / max(1, len(data["sequences"])),
                4,
            ),
            "max_consecutive": max(
                v[model]["max_consecutive_family"] for v in data["sequences"].values()
            ),
            "max_consecutive_with_alternative": max(
                v[model]["max_consecutive_with_alternative"]
                for v in data["sequences"].values()
            ),
            "max_consecutive_with_admissible_alternative": max(
                v[model]["max_consecutive_with_admissible_alternative"]
                for v in data["sequences"].values()
            ),
        }
        for model in MODELS
    }
    summary["consistent_fixtures"] = sum(
        v["same_order"] for v in data["consistency"].values()
    )
    print(json.dumps(summary, indent=2))


def main() -> int:
    command, *rest = sys.argv[1:]
    if command == "check":
        return check(rest)
    if command == "pools":
        pools(rest[0], Path(rest[1]))
    elif command == "evaluate":
        evaluate(rest[0], Path(rest[1]), Path(rest[2]))
    elif command == "behavior":
        behavior(Path(rest[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
