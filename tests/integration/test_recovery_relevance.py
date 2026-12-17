"""Fictional product evidence and held-out wording for planning and registration."""

import asyncio
from contextlib import AsyncExitStack
from pathlib import Path

from bugatlas.catalog_discovery import discovery_recipe
from bugatlas.domain_classification import classify_evidence
from bugatlas.domain_intelligence import count_interval
from bugatlas.hypothesis_planner import _domain_candidates
from bugatlas.knowledge.catalog import load_catalog
from bugatlas.sessions.offers import OfferStore
from tests.integration.test_post_diagnosis_stdio import (
    START,
    discovery_batch,
    saved_ids,
    stored_ids,
)
from tests.integration.test_relation_review_fixes import DOMAINS, obs
from tests.integration.test_routine_stdio import connect


def test_nondirect_catalog_discovery_is_grounded():
    catalog = load_catalog(Path("knowledge"))
    for pattern in catalog.patterns:
        app = pattern.applicability
        if app.direct:
            continue
        reading = obs(
            1,
            pattern.name,
            target="surface",
            component=app.components[0],
            operation=app.operations[0],
        )
        assert discovery_recipe(pattern, (reading,), "surface")
        assert not discovery_recipe(pattern, (reading,), "other")
        unrelated = obs(
            2,
            "Generic form",
            target="surface",
            component=app.components[0],
            operation=app.operations[0],
        )
        assert not discovery_recipe(pattern, (unrelated,), "surface")


def test_ambiguous_or_conflicting_counts_are_not_oracles():
    def rule(i, text):
        return obs(
            i,
            text,
            component="form",
            operation="update",
            entity_id="A",
            attribute="faixas",
            provenance="stated_requirement",
            target="test",
        )

    for phrase in [
        "De 1 a 10 dias",
        "Não permite de 1 a 10 faixas",
        "1,5 a 10 faixas",
        "1 a 10 faixas ou 1 a 12 faixas",
    ]:
        assert count_interval(rule(1, phrase)) is None
    notes = (rule(1, "1 a 10 faixas"), rule(2, "1 a 12 faixas"))
    matches = classify_evidence([], (), DOMAINS, notes)
    assert not any(
        c.requirement_ids for c in _domain_candidates(matches.matches, notes, "test")
    )


def test_entity_specific_offers_and_no_audit_by_generic_word():
    notes = tuple(
        obs(
            i,
            "Período com duas faixas de horário",
            component="form",
            operation="read",
            entity_id=entity,
            target="test",
        )
        for i, entity in enumerate(("A", "B"), 1)
    )
    notes += (
        obs(
            3,
            "Registro duplicado e rejeitado",
            target="test",
            operation="create",
            component="form",
        ),
    )
    matches = classify_evidence([], ("firewall",), DOMAINS, notes)
    candidates = _domain_candidates(matches.matches, notes, "test")
    assert not any("SEC-004" in c.pattern_ids for c in candidates)
    selected = [c for c in candidates if "UNIV-018" in c.pattern_ids]
    assert len({c.id for c in selected}) == len({c.fact_key for c in selected}) == 2
    assert all(len(c.observation_ids) == 1 for c in selected)


def test_equivalent_nouns_and_authorization_in_routine(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            titles = []
            for noun in ("linhas", "registros"):
                start = await client.call(
                    "start_exploration",
                    {
                        "request_id": "same-" + noun,
                        "objective": "Firewall schedule observations",
                        "environment": "Lab",
                        "domains": ["utm", "firewall", "network"],
                        "plan": [
                            {
                                "target": "Periods",
                                "component": c,
                                "operations": ["read"],
                            }
                            for c in ["data_table", "form"]
                        ],
                        "exclude": {
                            "targets": ["interface", "ipv6"],
                            "operations": ["apply", "delete"],
                        },
                    },
                )
                sid = start["session_id"]
                rows = [
                    {
                        "text": t,
                        "component": c,
                        "operation": "read",
                        "target": "Periods",
                        "entity": e,
                        "attribute": a,
                        "source": s,
                    }
                    for t, c, e, a, s in [
                        (
                            f"Períodos do firewall, total de 2 {noun} no rodapé",
                            "data_table",
                            "Periodos",
                            "total",
                            "observed",
                        ),
                        (
                            "Um período permite 1 a 10 faixas de horários",
                            "form",
                            "Comercial",
                            "faixas",
                            "requirement",
                        ),
                        (
                            "Período Comercial tem duas faixas de horários",
                            "form",
                            "Comercial",
                            "faixas",
                            "observed",
                        ),
                        (
                            "Utilização de Comercial mostra duas regras vinculadas",
                            "data_table",
                            "Comercial",
                            "utilização",
                            "observed",
                        ),
                    ]
                ]
                listed = await client.call(
                    "explore_next", {"session_id": sid, "observations": rows}
                )
                context = str(start.get("notes", [])) + str(listed.get("context", {}))
                assert (
                    "unrecognized" not in context
                    and "ipv6" not in context.lower()
                    and "interfaces" not in context.lower()
                )
                candidates = listed["candidates"]
                titles.append([c["title"] for c in candidates])
                assert any("interval preservation" in c["title"] for c in candidates)
                assert any("Object usage" in c["title"] for c in candidates)
                limit = next(c for c in candidates if "1–10 faixas" in c["title"])
                assert not limit["ready"] and limit["oracle"] == "stated_requirement"
                detail = (
                    await client.call(
                        "explore_next", {"session_id": sid, "detail": limit["id"]}
                    )
                )["detail"]
                assert all(
                    f"{n} faixas" in str(detail["variations"])
                    for n in [0, 1, 2, 9, 10, 11]
                )
                assert "edit only" not in str(detail["procedure"])
            assert titles[0] == titles[1]

    asyncio.run(run())


def test_failed_discovery_warns_at_finish_and_corrected_retry_clears(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            for retry in (False, True):
                start = await client.call(
                    "start_exploration", {**START, "request_id": f"retry-case-{retry}"}
                )
                sid = start["session_id"]
                listed = await saved_ids(
                    client, sid, start["revision"], ["Page two stays after a filter"]
                )
                ids = stored_ids(tmp_path, sid)
                await client.call(
                    "record_outcomes",
                    discovery_batch(sid, listed["revision"], ids, None),
                    error=True,
                )
                if retry:
                    await client.call(
                        "record_outcomes",
                        discovery_batch(sid, listed["revision"], ids, "tag.png"),
                    )
                report = await client.call("finish_exploration", {"session_id": sid})
                assert report["explored"].get("unresolved_results", 0) == int(not retry)
                assert report["explored"]["independent_discoveries"] == int(retry)
                assert report["explored"]["offers_investigated"] == 0
                if not retry:
                    assert report["status"] == "completed_with_gaps"

    asyncio.run(run())


def test_compound_signals_preserve_specific_mechanisms_and_reject_single_terms():
    examples = [
        ("UNIV-018", "Período tem três faixas", "Período cadastrado"),
        ("UNIV-019", "Risco no formulário vazio", "Risco médio"),
        ("UNIV-020", "Modo anterior mantém o campo", "Modo básico"),
        ("UNIV-021", "Mesma mensagem para risco em dois campos", "Mensagens do painel"),
        ("UNIV-022", "Máscara sugerida ao sair", "Máscara mostrada"),
        ("UNIV-023", "Cadastro pelo seletor em modal", "Cadastro por nome"),
    ]
    for rule, positive, negative in examples:
        for text, expected in ((positive, True), (negative, False)):
            notes = (
                obs(
                    1,
                    text,
                    target="lab",
                    entity_id="sample",
                    component="form",
                    operation="read",
                ),
            )
            matches = classify_evidence([], (), DOMAINS, notes)
            found = _domain_candidates(matches.matches, notes, "lab")
            assert any(rule in c.pattern_ids for c in found) == expected, (text, rule)


def test_conditional_discovery_requires_matching_evidence_and_granted_pair(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            start = await client.call(
                "start_exploration",
                {
                    "objective": "Review observed form validation",
                    "environment": "Lab",
                    "plan": [
                        {
                            "target": "Editor",
                            "component": "form",
                            "operations": ["update"],
                        }
                    ],
                },
            )
            sid = start["session_id"]
            result = await client.call(
                "explore_next",
                {
                    "session_id": sid,
                    "limit": 5,
                    "observations": [
                        {
                            "text": "Texto muito longo produz erro 500",
                            "target": "Editor",
                            "component": "form",
                            "operation": "update",
                            "entity": "Sample",
                            "attribute": "notes",
                        }
                    ],
                },
            )
            found = next(
                c
                for c in result["candidates"]
                if "invalid request produces server failure" in c["title"].lower()
            )
            assert not found["ready"]
            detail = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": found["id"]}
                )
            )["detail"]
            assert "cited reading only" in str(detail["procedure"])

    asyncio.run(run())


def test_corrected_result_identity_and_independent_pending_work(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            for change in (
                "ids",
                "title",
                "summary",
                "all",
                "other_read",
                "other_case",
            ):
                start = await client.call(
                    "start_exploration", {**START, "request_id": f"repair-{change}"}
                )
                sid = start["session_id"]
                listed = await saved_ids(
                    client,
                    sid,
                    start["revision"],
                    ["Page two stays after a filter", "Filter on page three"],
                )
                first, second = stored_ids(tmp_path, sid)
                revision = listed["revision"]
                bad_id = first[:-1] + ("0" if first[-1] != "0" else "1")
                wrong = change in ("ids", "all", "other_case")
                rejected = discovery_batch(
                    sid,
                    revision,
                    [bad_id if wrong else first],
                    "tag.png" if wrong else None,
                )
                error = await client.call("record_outcomes", rejected, error=True)
                if wrong:
                    assert error["error"] == "observation_not_found"
                corrected = discovery_batch(
                    sid,
                    revision,
                    [second if change == "other_read" else first],
                    "tag.png",
                )
                item = corrected["outcomes"][0]
                if change in ("title", "all"):
                    item["discovery"]["title"] = "Updated title"
                if change in ("summary", "all"):
                    item["summary"] = "Page one was shown"
                if change == "other_case":
                    item["variations"] = ["A different filter"]
                await client.call("record_outcomes", corrected)
                replay = await client.call("record_outcomes", corrected)
                assert replay["replayed"]
                report = await client.call("finish_exploration", {"session_id": sid})
                assert report["explored"]["independent_discoveries"] == 1
                assert report["explored"].get("unresolved_results", 0) == int(
                    change.startswith("other")
                ), change

    asyncio.run(run())


def test_split_retry_and_replay_cannot_consume_a_sibling_after_restart(tmp_path):
    path = tmp_path / "offers.db"
    cache = OfferStore(path, routine3=True)
    incomplete = ("case", "old-incomplete")
    grounded = ("specific", "case", "old-specific")
    cache.reconcile("session", (incomplete, grounded))
    assert cache.pending_count("session") == 2
    cache.reconcile("session", (grounded,), committed_revision=7)
    assert cache.pending_count("session") == 1
    restarted = OfferStore(path, routine3=True)
    restarted.reconcile("session", (grounded,), committed_revision=7)
    assert restarted.pending_count("session") == 1
    restarted.reconcile(
        "session", (("corrected", "case", "old"),), committed_revision=9
    )
    assert restarted.pending_count("session") == 0
