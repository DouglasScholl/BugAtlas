"""Unit checks for the routine (v2) contract: restrictions, derivation and schemas."""

import json
import sqlite3

import pytest
from pydantic import ValidationError

from bugatlas.exploration_workflow import WorkflowObservation
from bugatlas.restrictions import AllowedScope, Declaration, assess, detect
from bugatlas.routine_contract import (
    Observation,
    Outcome,
    Scope,
    compact_schema,
    outcome_problems,
)
from bugatlas.routine_workflow import (
    build_scope,
    derive_drafts,
    derive_kind,
    derived_session_id,
    evidence_status,
    request_key,
    shorten,
    workflow_observation,
)
from bugatlas.sessions.models import SessionScope, Surface, Target
from bugatlas.sessions.offers import OfferStore
from bugatlas.sessions.store import SessionError

SESSION = "SES-" + "0" * 32
FATURA = (
    "Pode testar a área de Faturas na homologação fictícia: listar, criar e editar "
    "rascunhos e emitir faturas de teste. Não exclua faturas e não use o envio de "
    "e-mail ao cliente."
)


def scope(statement, targets, restrictions=()):
    return Scope.model_validate(
        {
            "statement": statement,
            "environment": "Fictional fixture",
            "targets": targets,
            "restrictions": list(restrictions),
        }
    )


INVOICES = {
    "label": "Faturas",
    "allow": [
        {"component": "data_table", "operations": ["read", "filter"]},
        {"component": "form", "operations": ["create", "update"]},
    ],
}


# ---------------------------------------------------------------- restrictions


def test_detection_splits_conjoined_portuguese_prohibitions():
    phrases = detect(FATURA)
    assert [item.kind for item in phrases] == ["prohibitive", "prohibitive"]
    assert "envio de e-mail" in phrases[1].text


def test_portuguese_contraction_no_is_not_a_prohibition():
    assert detect("Teste o filtro no cabeçalho da lista.") == ()


def test_every_restriction_must_be_declared():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                FATURA,
                [INVOICES],
                [{"text": "Não exclua faturas", "excluded_operations": ["delete"]}],
            )
        )
    assert error.value.code == "restriction_undeclared"
    assert "e-mail" in str(error.value)


def test_declared_restrictions_become_structured_exclusions():
    result, detected = build_scope(
        scope(
            FATURA,
            [INVOICES],
            [
                {"text": "Não exclua faturas", "excluded_operations": ["delete"]},
                {
                    "text": "não use o envio de e-mail ao cliente",
                    "excluded_operations": ["send_email"],
                },
            ],
        )
    )
    # "envio" names the send operation, which is excluded too (only narrows).
    assert set(result.excluded_operations) == {"delete", "send_email", "send"}
    assert result.narrative_resolution == "represented_by_structured_scope"
    assert len(detected) == 2
    assert result.exclusions == (
        "Não exclua faturas",
        "não use o envio de e-mail ao cliente",
    )


def test_contradictory_restriction_is_rejected():
    target = {
        "label": "Faturas",
        "allow": [{"component": "data_table", "operations": ["read", "delete"]}],
    }
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Liste faturas. Não exclua faturas.",
                [target],
                [{"text": "Não exclua faturas", "excluded_operations": ["delete"]}],
            )
        )
    assert error.value.code == "restriction_conflict"


def test_read_only_statement_conflicts_with_write_operations():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Read-only exploration of the cart.",
                [
                    {
                        "label": "Cart",
                        "allow": [
                            {"component": "form", "operations": ["read", "update"]}
                        ],
                    }
                ],
                [{"text": "Read-only exploration of the cart"}],
            )
        )
    assert error.value.code == "restriction_conflict"


def test_read_only_statement_with_read_operations_is_accepted():
    result, _ = build_scope(
        scope(
            "Read-only exploration of the cart.",
            [
                {
                    "label": "Cart",
                    "allow": [
                        {"component": "data_table", "operations": ["read", "sort"]}
                    ],
                }
            ],
            [{"text": "Read-only exploration of the cart"}],
        )
    )
    assert result.targets[0].operations == ("read", "sort")


def test_unsupported_restriction_requires_clarification():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Explore checkout. Use only the test card 4111.",
                [
                    {
                        "label": "Checkout",
                        "allow": [{"component": "form", "operations": ["submit"]}],
                    }
                ],
                [{"text": "Use only the test card 4111"}],
            )
        )
    assert error.value.code == "restriction_unverifiable"


def test_declared_text_must_come_from_the_statement():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Explore invoices.",
                [INVOICES],
                [{"text": "Do not export invoices", "excluded_operations": ["export"]}],
            )
        )
    assert error.value.code == "restriction_not_in_statement"


def test_named_prohibited_operation_is_added_even_when_not_listed():
    result = assess(
        "Não exclua faturas.",
        (Declaration("Não exclua faturas", (), (), ()),),
        AllowedScope(
            frozenset({"read"}), {"faturas": "target_x"}, frozenset({"target_x"})
        ),
        {},
    )
    assert result.problem is None
    assert result.added_operations == {"delete"}


# ---------------------------------------------------------------- exact pairs


def test_exact_pairs_are_not_widened_into_a_cartesian_product():
    result, _ = build_scope(scope("Explore invoices.", [INVOICES]))
    target = result.targets[0]
    assert target.allowed_pairs
    assert result.permits(
        Surface(target=target.id, component="form", operation="update")
    )
    assert not result.permits(
        Surface(target=target.id, component="data_table", operation="update")
    )
    assert not result.permits(
        Surface(target=target.id, component="form", operation="read")
    )


def test_cartesian_pairs_keep_the_historical_document():
    result, _ = build_scope(
        scope(
            "Explore invoices.",
            [
                {
                    "label": "Faturas",
                    "allow": [
                        {"component": "data_table", "operations": ["read", "filter"]}
                    ],
                }
            ],
        )
    )
    assert "allowed_pairs" not in result.targets[0].model_dump()


def test_discovered_components_gain_no_operation_under_exact_pairs():
    target = Target(
        id="target_000000000000",
        label="Faturas",
        components=("form", "data_table"),
        operations=("read", "update"),
        discover_components=True,
        allowed_pairs=(("form", "update"), ("data_table", "read")),
    )
    assert target.permits_component("new_panel")
    assert not target.permits_operation("new_panel", "read")
    with pytest.raises(ValidationError):
        Target(
            id="target_000000000000",
            label="Faturas",
            components=("form",),
            operations=("read",),
            allowed_pairs=(("form", "update"),),
        )


# ---------------------------------------------------------------- derivation


def test_kind_derivation_is_deterministic():
    def kind(**fields):
        return derive_kind(Observation(text="x", **fields))

    assert kind(absent=True, operation="export") == ("feature", "absent")
    assert kind(value="12%") == ("value", None)
    assert kind(state="Emitida", operation="update") == ("state", None)
    assert kind(operation="update", component="form") == ("operation", None)
    assert kind(component="form") == ("component", None)
    assert kind(source="requirement") == ("constraint", None)
    assert kind() == ("note", None)


def test_plain_text_never_becomes_executed_evidence():
    record = workflow_observation("The list shows 20 rows", SESSION, None)
    assert record.provenance == "unknown"
    assert record.kind == "note"
    assert record.capability_status is None


def test_inferred_observation_needs_confidence():
    with pytest.raises(ValidationError):
        Observation(text="Probably cached", source="inferred")


def test_long_text_keeps_full_detail_and_derives_subject():
    text = "Total " + "da linha recalcula com desconto " * 8
    record = workflow_observation(Observation(text=text[:300]), SESSION, None)
    assert len(record.subject) <= 100
    assert record.subject.endswith("…")
    assert (
        record.detail == " ".join(text[:300].split())
        or record.detail == text[:300].strip()
    )


def test_evidence_labels_become_session_handles_without_the_label():
    record = workflow_observation(
        Observation(text="Row", component="form", evidence=["shot-1.png"]),
        SESSION,
        None,
    )
    assert record.evidence[0].startswith("playwright_")
    assert "shot" not in record.evidence[0]


@pytest.mark.parametrize(
    "label", ["../etc/passwd", "C:\\secret", "a/b.png", "https://x"]
)
def test_evidence_labels_reject_paths_and_urls(label):
    with pytest.raises(ValidationError):
        Observation(text="Row", evidence=[label])


def test_ambiguous_target_is_not_guessed():
    two = SessionScope(
        environment="Fixture",
        targets=(
            Target(
                id="target_aaaaaaaaaaaa",
                label="A",
                components=("form",),
                operations=("read",),
            ),
            Target(
                id="target_bbbbbbbbbbbb",
                label="B",
                components=("form",),
                operations=("read",),
            ),
        ),
    )
    with pytest.raises(SessionError) as error:
        derive_drafts(
            (Observation(text="Form opens", component="form", operation="read"),),
            two,
            SESSION,
            "observations",
        )
    assert error.value.code == "authorization_ambiguous_target"
    assert set(error.value.valid_references) == {"A", "B"}


def test_single_target_is_derived():
    one, _ = build_scope(scope("Explore invoices.", [INVOICES]))
    drafts = derive_drafts(
        (Observation(text="Form saves", component="form", operation="update"),),
        one,
        SESSION,
        "observations",
    )
    assert drafts[0].target == one.targets[0].id
    assert drafts[0].kind == "operation"


def test_operation_outside_exact_pairs_is_rejected():
    one, _ = build_scope(scope("Explore invoices.", [INVOICES]))
    with pytest.raises(SessionError) as error:
        derive_drafts(
            (
                Observation(
                    text="Grid edit", component="data_table", operation="update"
                ),
            ),
            one,
            SESSION,
            "observations",
        )
    assert error.value.code == "authorization_operation"


def test_one_label_cannot_describe_two_targets_in_a_batch():
    two, _ = build_scope(
        scope(
            "Explore invoices and customers.",
            [
                INVOICES,
                {
                    "label": "Clientes",
                    "allow": [{"component": "form", "operations": ["read"]}],
                },
            ],
        )
    )
    with pytest.raises(SessionError) as error:
        derive_drafts(
            (
                Observation(
                    text="A",
                    target="Faturas",
                    component="form",
                    operation="update",
                    evidence=["s.png"],
                ),
                Observation(
                    text="B",
                    target="Clientes",
                    component="form",
                    operation="read",
                    evidence=["s.png"],
                ),
            ),
            two,
            SESSION,
            "observations",
        )
    assert error.value.code == "evidence_surface_mismatch"


def test_evidence_status_terms():
    owners = {"h1": {("t", "form")}, "h2": {("u", "grid")}}
    allowed = {("t", "form")}
    assert evidence_status(owners, (), allowed) == "missing"
    assert evidence_status(owners, ("h1",), allowed) == "associated"
    assert evidence_status(owners, ("h1", "h3"), allowed) == "unverified"
    with pytest.raises(SessionError):
        evidence_status(owners, ("h2",), allowed, "outcomes.0")


def test_untargeted_notes_never_bind_a_label_to_every_surface():
    # A label first saved on an untargeted note, then on two targets.
    owners = {"h": {(None, None), ("faturas", "form"), ("clientes", "form")}}
    assert evidence_status(owners, ("h",), {("faturas", "form")}) == "associated"
    only_note = {"h": {(None, None)}}
    assert evidence_status(only_note, ("h",), {("faturas", "form")}) == "unverified"
    elsewhere = {"h": {(None, None), ("clientes", "form")}}
    with pytest.raises(SessionError) as error:
        evidence_status(elsewhere, ("h",), {("faturas", "form")}, "outcomes.0")
    assert error.value.code == "evidence_surface_mismatch"


def test_request_keys_and_session_ids_are_stable():
    assert request_key("x", SESSION, {"a": 1}) == request_key("x", SESSION, {"a": 1})
    assert request_key("x", SESSION, {"a": 1}) != request_key("x", SESSION, {"a": 2})
    assert derived_session_id("rs-1") == derived_session_id("rs-1")
    assert derived_session_id("rs-1").startswith("SES-")


def test_shorten_marks_the_cut():
    assert shorten("short", 10) == "short"
    assert shorten("one two three four", 10).endswith("…")


def test_outcome_rules_stay_explicit():
    offer = "HYP-" + "0" * 24
    assert outcome_problems(Outcome(outcome="passed", summary="x")) == (
        [],
        ["give exactly one of candidate or discovery"],
    )
    blocked = Outcome(candidate=offer, outcome="blocked", summary="x")
    assert outcome_problems(blocked) == (["blocked_reason"], [])
    confirmed = Outcome(candidate=offer, outcome="confirmed_defect", summary="x")
    missing, conflicts = outcome_problems(confirmed)
    assert {"evidence", "confidence", "finding.reproducibility"} <= set(missing)
    assert conflicts == []
    passed = Outcome(candidate=offer, outcome="passed", summary="x")
    assert outcome_problems(passed) == ([], [])


# ---------------------------------------------------------------- schemas


def test_compaction_drops_null_branches_but_keeps_constraints():
    schema = {
        "type": "object",
        "title": "X",
        "properties": {
            "a": {
                "anyOf": [{"type": "string", "maxLength": 5}, {"type": "null"}],
                "default": None,
            },
            "b": {"anyOf": [{"type": "string"}, {"type": "integer"}, {"type": "null"}]},
        },
    }
    result = compact_schema(schema)
    assert result["properties"]["a"] == {"type": "string", "maxLength": 5}
    assert result["properties"]["b"] == {
        "anyOf": [{"type": "string"}, {"type": "integer"}]
    }
    assert "title" not in json.dumps(result)


def test_workflow_observation_matches_established_contract():
    record = workflow_observation(
        Observation(
            text="Status filter",
            component="data_table",
            operation="filter",
            values=["A", "B"],
        ),
        SESSION,
        "Faturas",
    )
    assert isinstance(record, WorkflowObservation)
    assert record.dimensions[0].supported_values == ("A", "B")


# ---------------------------------------------------------------- offers


def test_offers_are_versioned_and_immutable(tmp_path):
    store = OfferStore(tmp_path / "offers.sqlite3")
    first = store.offer(SESSION, "HYP-" + "1" * 24, 3, {"oracle": "a"})
    same = store.offer(SESSION, "HYP-" + "1" * 24, 5, {"oracle": "a"})
    changed = store.offer(SESSION, "HYP-" + "1" * 24, 6, {"oracle": "b"})
    assert (first.version, same.version, changed.version) == (1, 1, 2)
    assert same.offered_revision == 3
    assert store.latest(SESSION, "HYP-" + "1" * 24).document == {"oracle": "b"}
    assert store.versions(SESSION, "HYP-" + "1" * 24) == 2
    with (
        sqlite3.connect(tmp_path / "offers.sqlite3") as db,
        pytest.raises(sqlite3.DatabaseError),
    ):
        db.execute("UPDATE offers SET document='{}'")
    with (
        sqlite3.connect(tmp_path / "offers.sqlite3") as db,
        pytest.raises(sqlite3.DatabaseError),
    ):
        db.execute("DELETE FROM offers")


def test_offer_cache_refuses_foreign_databases(tmp_path):
    path = tmp_path / "other.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE t (x)")
    with pytest.raises(SessionError):
        OfferStore(path)


# ------------------------------------------- review regressions (fail-closed)


@pytest.mark.parametrize(
    ("statement", "targets", "restriction", "code"),
    [
        (
            "Test the app. Do not test Faturas.",
            [INVOICES],
            {"text": "Do not test Faturas", "excluded_conditions": ["foo"]},
            "restriction_conflict",
        ),
        (
            "Test billing. Do not touch billing settings.",
            [
                {
                    "label": "Billing",
                    "allow": [
                        {"component": "billing_settings", "operations": ["save"]}
                    ],
                }
            ],
            {
                "text": "Do not touch billing settings",
                "excluded_conditions": ["billing settings"],
            },
            "restriction_conflict",
        ),
        (
            "Test Faturas. Only use tenant ACME.",
            [INVOICES],
            {"text": "Only use tenant ACME", "excluded_conditions": ["foo"]},
            "restriction_unverifiable",
        ),
        (
            "Teste o pagamento. Use somente o cartão de teste 4111.",
            [INVOICES],
            {
                "text": "Use somente o cartão de teste 4111",
                "excluded_conditions": ["foo"],
            },
            "restriction_unverifiable",
        ),
        (
            "Test invoices. Do not remove invoices.",
            [
                {
                    "label": "Faturas",
                    "allow": [{"component": "form", "operations": ["remove", "read"]}],
                }
            ],
            {"text": "Do not remove invoices", "excluded_operations": ["delete"]},
            "restriction_conflict",
        ),
        (
            "Teste faturas. Não apague faturas.",
            [
                {
                    "label": "Faturas",
                    "allow": [{"component": "form", "operations": ["erase", "read"]}],
                }
            ],
            {"text": "Não apague faturas", "excluded_operations": ["delete"]},
            "restriction_conflict",
        ),
        (
            "Test Faturas. No admin area.",
            [INVOICES],
            {"text": "No admin area", "excluded_conditions": ["foo"]},
            "restriction_unverifiable",
        ),
    ],
)
def test_unrelated_exclusions_never_prove_a_restriction(
    statement, targets, restriction, code
):
    with pytest.raises(SessionError) as error:
        build_scope(scope(statement, targets, [restriction]))
    assert error.value.code == code


def test_english_bare_no_is_a_restriction_cue():
    for statement in ("Test Faturas. No admin area.", "Test checkout; no real cards."):
        with pytest.raises(SessionError) as error:
            build_scope(scope(statement, [INVOICES]))
        assert error.value.code == "restriction_undeclared"


def test_relevant_exclusion_still_represents_a_restriction():
    result, _ = build_scope(
        scope(
            "Test Faturas. No admin area.",
            [INVOICES],
            [{"text": "No admin area", "excluded_targets": ["admin area"]}],
        )
    )
    assert len(result.excluded_targets) == 1


def test_component_declared_as_condition_is_rejected():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Test Faturas. Never use the form wizard.",
                [INVOICES],
                [
                    {
                        "text": "Never use the form wizard",
                        "excluded_conditions": ["form"],
                    }
                ],
            )
        )
    assert error.value.code == "restriction_conflict"


def test_component_discovery_never_widens_cartesian_pairs():
    target = {
        "label": "Faturas",
        "allow": [{"component": "form", "operations": ["update"]}],
        "discover_components": True,
    }
    result, _ = build_scope(scope("Teste o editor de faturas.", [target]))
    saved = result.targets[0]
    assert saved.allowed_pairs == (("form", "update"),)
    assert saved.permits_component("new_panel")
    assert not saved.permits_operation("new_panel", "update")
    assert saved.permits_operation("form", "update")


# ------------------------------------- post-merge review regressions (R3 gate)

BILLING = [
    {"label": "Orders", "allow": [{"component": "form", "operations": ["update"]}]},
    {
        "label": "Billing page",
        "allow": [{"component": "data_table", "operations": ["read"]}],
    },
]


@pytest.mark.parametrize(
    ("statement", "targets", "restriction", "code"),
    [
        (
            "Test orders. Never touch the Billing page.",
            BILLING,
            {"text": "Never touch the Billing page", "excluded_conditions": ["touch"]},
            "restriction_conflict",
        ),
        (
            "Test orders. Never run against production environment.",
            [
                {
                    "label": "Orders",
                    "allow": [{"component": "form", "operations": ["update"]}],
                    "discover_conditions": True,
                }
            ],
            {
                "text": "Never run against production environment",
                "excluded_conditions": ["run"],
            },
            "restriction_unverifiable",
        ),
        (
            "Test invoices. Do not delete, export or import invoices.",
            [
                {
                    "label": "Invoices",
                    "allow": [
                        {"component": "data_table", "operations": ["read", "export"]}
                    ],
                }
            ],
            {
                "text": "Do not delete, export or import invoices",
                "excluded_operations": ["delete"],
            },
            "restriction_conflict",
        ),
        (
            "Test drafts. Do not edit drafts.",
            [
                {
                    "label": "Drafts",
                    "allow": [
                        {"component": "form", "operations": ["edit_draft", "read"]}
                    ],
                }
            ],
            {"text": "Do not edit drafts", "excluded_operations": ["update"]},
            "restriction_conflict",
        ),
        (
            "Test users. Never delete users.",
            [
                {
                    "label": "Users",
                    "allow": [
                        {"component": "form", "operations": ["delete_user", "read"]}
                    ],
                }
            ],
            {"text": "Never delete users", "excluded_operations": ["delete"]},
            "restriction_conflict",
        ),
        (
            "Test records. Never purge anything.",
            [
                {
                    "label": "Records",
                    "allow": [
                        {"component": "form", "operations": ["purge_records", "read"]}
                    ],
                }
            ],
            {"text": "Never purge anything", "excluded_operations": ["purge"]},
            "restriction_conflict",
        ),
        (
            "Test drafts. Only Drafts with sandbox accounts.",
            [
                {
                    "label": "Drafts",
                    "allow": [{"component": "form", "operations": ["update"]}],
                    "discover_conditions": True,
                }
            ],
            {"text": "Only Drafts with sandbox accounts"},
            "restriction_unverifiable",
        ),
    ],
)
def test_post_merge_restriction_regressions(statement, targets, restriction, code):
    with pytest.raises(SessionError) as error:
        build_scope(scope(statement, targets, [restriction]))
    assert error.value.code == code


def test_distinct_catalog_prohibition_is_not_the_allowed_catalog():
    """A known-defects catalog is not the product catalog that shares that noun."""
    result, _ = build_scope(
        scope(
            "Voce pode consultar o catalogo de produtos na busca. "
            "Nao consulte o catalogo de defeitos conhecidos.",
            [
                {
                    "label": "Storefront",
                    "allow": [
                        {
                            "component": "catalogo de produtos",
                            "operations": ["read", "search"],
                        }
                    ],
                }
            ],
            [
                {
                    "text": "Nao consulte o catalogo de defeitos conhecidos",
                    "excluded_targets": ["catalogo de defeitos conhecidos"],
                }
            ],
        )
    )
    assert result.targets[0].components == ("catalogo_de_produtos",)
    assert "read" in result.targets[0].operations
    assert result.excluded_targets


def test_unqualified_catalog_still_conflicts_with_the_product_catalog():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Voce pode ler o catalogo de produtos. Nao consulte o catalogo.",
                [
                    {
                        "label": "Storefront",
                        "allow": [
                            {
                                "component": "catalogo de produtos",
                                "operations": ["read"],
                            }
                        ],
                    }
                ],
                [
                    {
                        "text": "Nao consulte o catalogo",
                        "excluded_targets": ["catalogo"],
                    }
                ],
            )
        )
    assert error.value.code == "restriction_conflict"
    assert "catalogo_de_produtos" in str(error.value)


def test_prohibiting_the_allowed_catalog_still_conflicts():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Voce pode ler o catalogo de produtos. "
                "Nao consulte o catalogo de produtos.",
                [
                    {
                        "label": "Storefront",
                        "allow": [
                            {
                                "component": "catalogo de produtos",
                                "operations": ["read"],
                            }
                        ],
                    }
                ],
                [
                    {
                        "text": "Nao consulte o catalogo de produtos",
                        "excluded_targets": ["catalogo de produtos"],
                    }
                ],
            )
        )
    assert error.value.code == "restriction_conflict"


def test_consulta_still_conflicts_with_an_allowed_read():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Pode ler o catalogo de produtos. "
                "Nao faca consulta ao catalogo de defeitos conhecidos.",
                [
                    {
                        "label": "Storefront",
                        "allow": [
                            {
                                "component": "catalogo de produtos",
                                "operations": ["read"],
                            }
                        ],
                    }
                ],
                [
                    {
                        "text": "Nao faca consulta ao catalogo de defeitos conhecidos",
                        "excluded_targets": ["catalogo de defeitos conhecidos"],
                    }
                ],
            )
        )
    assert error.value.code == "restriction_conflict"
    assert "read" in str(error.value)


def test_aliased_product_catalog_keeps_distinct_and_ambiguous_catalogs():
    distinct, _ = build_scope(
        scope(
            "You may read the product catalog. "
            "Do not consult the known defects catalog.",
            [
                {
                    "label": "Storefront",
                    "allow": [{"component": "product catalog", "operations": ["read"]}],
                }
            ],
            [
                {
                    "text": "Do not consult the known defects catalog",
                    "excluded_targets": ["known defects catalog"],
                }
            ],
        )
    )
    assert distinct.targets[0].components == ("data_table",)
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "You may read the product catalog. Do not consult the catalog.",
                [
                    {
                        "label": "Storefront",
                        "allow": [
                            {"component": "product catalog", "operations": ["read"]}
                        ],
                    }
                ],
                [
                    {
                        "text": "Do not consult the catalog",
                        "excluded_targets": ["catalog"],
                    }
                ],
            )
        )
    assert error.value.code == "restriction_conflict"


def test_coordinated_catalog_prohibition_still_conflicts():
    """A second object does not turn an unqualified catalog into a different one."""
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "You may read the inventory catalog. Never touch catalogs or invoices.",
                [
                    {
                        "label": "Storefront",
                        "allow": [
                            {
                                "component": "inventory catalog",
                                "operations": ["read"],
                            }
                        ],
                    }
                ],
                [
                    {
                        "text": "Never touch catalogs or invoices",
                        "excluded_targets": ["catalogs", "invoices"],
                    }
                ],
            )
        )
    assert error.value.code == "restriction_conflict"
    assert "inventory" in str(error.value)


def test_comma_separated_catalog_prohibition_still_conflicts():
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                "Pode ler o catalogo de produtos. Nao consulte catalogos, faturas.",
                [
                    {
                        "label": "Storefront",
                        "allow": [
                            {
                                "component": "catalogo de produtos",
                                "operations": ["read"],
                            }
                        ],
                    }
                ],
                [
                    {
                        "text": "Nao consulte catalogos, faturas",
                        "excluded_targets": ["catalogos", "faturas"],
                    }
                ],
            )
        )
    assert error.value.code == "restriction_conflict"
    assert "catalogo_de_produtos" in str(error.value)


def test_coordinated_distinct_objects_do_not_name_the_allowed_catalog():
    result, _ = build_scope(
        scope(
            "You may read the product catalog. "
            "Do not consult the known defects catalog or the invoice archive.",
            [
                {
                    "label": "Storefront",
                    "allow": [{"component": "product catalog", "operations": ["read"]}],
                }
            ],
            [
                {
                    "text": "Do not consult the known defects catalog or the invoice archive",
                    "excluded_targets": ["known defects catalog", "invoice archive"],
                }
            ],
        )
    )
    assert result.targets[0].components == ("data_table",)
    assert "read" in result.targets[0].operations


def test_clause_initial_no_is_a_cue_in_mixed_statements():
    with pytest.raises(SessionError) as error:
        build_scope(scope("Test Casa de Papel drafts. No admin area.", [INVOICES]))
    assert error.value.code == "restriction_undeclared"


def test_english_so_is_not_a_limit():
    result, detected = build_scope(
        scope("Test the Faturas list so we can release.", [INVOICES])
    )
    assert detected == ()
    assert result.exclusions == ()


def test_every_identifying_word_can_be_declared():
    result, _ = build_scope(
        scope(
            "Test orders. Never use production or staging data.",
            [
                {
                    "label": "Orders",
                    "allow": [{"component": "form", "operations": ["update"]}],
                    "discover_conditions": True,
                }
            ],
            [
                {
                    "text": "Never use production or staging data",
                    "excluded_conditions": ["production", "staging"],
                }
            ],
        )
    )
    assert set(result.excluded_conditions) == {"production", "staging"}


DRAFTS = [
    {
        "label": "Drafts",
        "allow": [{"component": "form", "operations": ["update", "read"]}],
    },
    {
        "label": "Invoices",
        "allow": [{"component": "form", "operations": ["update", "read"]}],
    },
]
ADMIN = [
    {"label": "Invoices", "allow": [{"component": "form", "operations": ["update"]}]},
    {"label": "Admin area", "allow": [{"component": "form", "operations": ["read"]}]},
]
FATURAS_ADMIN = [
    {"label": "Faturas", "allow": [{"component": "form", "operations": ["update"]}]},
    {"label": "Area admin", "allow": [{"component": "form", "operations": ["read"]}]},
]


def _only(label, component, operations):
    return {
        "label": label,
        "allow": [{"component": component, "operations": operations}],
    }


@pytest.mark.parametrize(
    ("statement", "targets", "restriction", "code"),
    [
        # A limit after a comma is its own clause.
        (
            "Test. Never delete anything, only Drafts.",
            DRAFTS,
            {"text": "Never delete anything, only Drafts"},
            "restriction_conflict",
        ),
        # Portuguese "só" without other Portuguese markers.
        (
            "Faturas: só leitura.",
            [_only("Faturas", "form", ["read", "update"])],
            None,
            "restriction_undeclared",
        ),
        # A named operation does not hide another allowed target.
        (
            "Test. Do not delete invoices or open the Admin area.",
            ADMIN,
            {
                "text": "Do not delete invoices or open the Admin area",
                "excluded_operations": ["delete"],
            },
            "restriction_unverifiable",
        ),
        (
            "Test. No deleting and no Admin area.",
            ADMIN,
            {"text": "No deleting", "excluded_operations": ["delete"]},
            "restriction_undeclared",
        ),
        (
            "Teste. Não exclua faturas nem acesse a Area admin.",
            FATURAS_ADMIN,
            {
                "text": "Não exclua faturas nem acesse a Area admin",
                "excluded_operations": ["delete"],
            },
            "restriction_conflict",
        ),
        # A limit naming an operation also limits the target or component it names.
        (
            "Only read invoices.",
            [_only("Invoices", "form", ["read"]), _only("Orders", "form", ["read"])],
            {"text": "Only read invoices"},
            "restriction_conflict",
        ),
        (
            "Teste apenas leitura de Faturas.",
            [_only("Faturas", "form", ["read"]), _only("Pedidos", "form", ["read"])],
            {"text": "Teste apenas leitura de Faturas"},
            "restriction_conflict",
        ),
        (
            "Only update the form.",
            [
                {
                    "label": "Orders",
                    "allow": [
                        {"component": "form", "operations": ["update"]},
                        {"component": "data_table", "operations": ["update"]},
                    ],
                }
            ],
            {"text": "Only update the form"},
            "restriction_conflict",
        ),
        # Inflected, passive, non-leading and synonym operation names.
        (
            "Invoices must not be edited.",
            [_only("Invoices", "form", ["update"])],
            {"text": "Invoices must not be edited", "excluded_conditions": ["edited"]},
            "restriction_conflict",
        ),
        (
            "Invoices must not be deleted.",
            [_only("Invoices", "form", ["delete"])],
            {
                "text": "Invoices must not be deleted",
                "excluded_conditions": ["deleted"],
            },
            "restriction_conflict",
        ),
        (
            "Never purge anything.",
            [_only("Invoices", "form", ["bulk_purge"])],
            {"text": "Never purge anything", "excluded_operations": ["purge"]},
            "restriction_conflict",
        ),
        (
            "Never purge anything.",
            [_only("Invoices", "form", ["delete_records"])],
            {"text": "Never purge anything"},
            "restriction_conflict",
        ),
        (
            "Never purging records.",
            [_only("Invoices", "form", ["purge_records"])],
            {
                "text": "Never purging records",
                "excluded_conditions": ["purging records"],
            },
            "restriction_conflict",
        ),
        # A partial target label leaves the full target allowed.
        (
            "Do not touch the Billing.",
            [_only("Billing page", "data_table", ["read"])],
            {"text": "Do not touch the Billing", "excluded_targets": ["billing"]},
            "restriction_conflict",
        ),
    ],
)
def test_second_review_restriction_regressions(statement, targets, restriction, code):
    with pytest.raises(SessionError) as error:
        build_scope(scope(statement, targets, [restriction] if restriction else []))
    assert error.value.code == code


@pytest.mark.parametrize(
    "statement",
    [
        "You shouldn't delete invoices.",
        "You mustn't delete invoices.",
        "Deleting is not permitted.",
        "Refrain from deleting invoices.",
        "The Admin area is off-limits.",
        "Stay away from the Admin area.",
        "Evitar exclusão de faturas.",
        "Teste tudo menos exclusão.",
    ],
)
def test_common_prohibition_phrasings_are_detected(statement):
    with pytest.raises(SessionError) as error:
        build_scope(scope(statement, ADMIN))
    assert error.value.code == "restriction_undeclared"


def test_named_operation_with_unscoped_qualifier_is_accepted():
    result, _ = build_scope(
        scope(
            "Test invoices. Do not delete invoices in production.",
            ADMIN,
            [
                {
                    "text": "Do not delete invoices in production",
                    "excluded_conditions": ["production"],
                }
            ],
        )
    )
    assert "delete" in result.excluded_operations


BILLING_ONLY = [_only("Billing page", "data_table", ["read"])]


@pytest.mark.parametrize(
    ("statement", "targets", "restriction"),
    [
        (
            "Test billing. Never delete or open the Billing page.",
            BILLING_ONLY,
            {"text": "Never delete or open the Billing page"},
        ),
        (
            "Test. Never delete anything or touch the Billing page.",
            [_only("Orders", "form", ["update", "read"]), *BILLING_ONLY],
            {"text": "Never delete anything or touch the Billing page"},
        ),
        (
            "Test admin. Do not delete invoices or open the Admin area.",
            [_only("Admin area", "form", ["read"])],
            {"text": "Do not delete invoices or open the Admin area"},
        ),
        (
            "Test. Do not delete invoices, the Admin area.",
            [_only("Orders", "form", ["read"]), _only("Admin area", "form", ["read"])],
            {"text": "Do not delete invoices, the Admin area"},
        ),
        (
            "Test admin. Do not delete invoices or open the Admin area.",
            [_only("Admin area", "form", ["read"])],
            {
                "text": "Do not delete invoices or open the Admin area",
                "excluded_targets": ["admin area"],
            },
        ),
    ],
)
def test_target_must_be_the_named_operation_object(statement, targets, restriction):
    with pytest.raises(SessionError) as error:
        build_scope(scope(statement, targets, [restriction]))
    assert error.value.code == "restriction_conflict"


def test_target_as_subject_of_a_prohibition_is_accepted():
    result, _ = build_scope(
        scope(
            "Test invoices. Invoices must not be deleted.",
            [_only("Invoices", "form", ["update"])],
            [{"text": "Invoices must not be deleted"}],
        )
    )
    assert "delete" in result.excluded_operations


@pytest.mark.parametrize(
    "statement",
    [
        "Test billing. Never touch or delete the Billing page.",
        "Test. Never open or delete the Billing page.",
        "Test. The Billing page must not be opened or deleted.",
        "Test. The Billing page must not be touched or deleted.",
        "Test. Do not delete the Billing page or use the Billing page.",
        "Test. Do not delete the Billing page in production.",
    ],
)
def test_other_words_beside_a_named_target_are_not_represented(statement):
    clause = statement.split(". ", 1)[1].rstrip(".")
    with pytest.raises(SessionError) as error:
        build_scope(
            scope(
                statement,
                [_only("Orders", "form", ["read"]), *BILLING_ONLY],
                [{"text": clause}],
            )
        )
    assert error.value.code in {"restriction_unverifiable", "restriction_conflict"}


@pytest.mark.parametrize(
    ("statement", "targets", "restriction"),
    [
        (
            "Only read invoices.",
            [_only("Invoices", "form", ["read", "read_and_delete"])],
            {"text": "Only read invoices"},
        ),
        (
            "Only Orders, never delete records.",
            [_only("Orders", "form", ["read"]), _only("Billing", "form", ["read"])],
            {
                "text": "Only Orders, never delete records",
                "excluded_operations": ["delete"],
            },
        ),
        (
            "Test. Never browse or delete the Billing page.",
            [_only("Orders", "form", ["read"]), *BILLING_ONLY],
            {
                "text": "Never browse or delete the Billing page",
                "excluded_operations": ["browse"],
            },
        ),
        (
            "Test. Never browse the Billing page.",
            [_only("Orders", "form", ["read"]), *BILLING_ONLY],
            {
                "text": "Never browse the Billing page",
                "excluded_operations": ["browse"],
            },
        ),
    ],
)
def test_codex_and_final_review_restriction_regressions(
    statement, targets, restriction
):
    with pytest.raises(SessionError):
        build_scope(scope(statement, targets, [restriction]))


def test_addressed_prohibition_is_accepted():
    result, _ = build_scope(
        scope(
            "Test invoices. You must not delete invoices.",
            [_only("Invoices", "form", ["update"])],
            [{"text": "You must not delete invoices"}],
        )
    )
    assert "delete" in result.excluded_operations


def test_required_record_fields_are_stated_where_every_client_reads_them():
    """In four blind runs a missing one of these refused every result."""
    from bugatlas.mcp_server import FLAT_DESCRIPTIONS

    text = FLAT_DESCRIPTIONS["record_outcomes"]
    assert "variations" in text and "severity_rationale" in text
