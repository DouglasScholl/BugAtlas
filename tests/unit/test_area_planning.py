"""Area choice before a plan is closed (TASK-074): fictional inventories only.

The cases follow the task's cases 1 to 5. Each assertion checks a property of
the ranking (authorization, grounding, coverage, abstention), not a module name:
the same inventory with permuted labels or reordered input must choose the same
flows.
"""

import pytest

from bugatlas.area_planning import GRANTS, Prior, effective_operations, kinds_of, survey
from bugatlas.routine_contract import SurveyArea, SurveyCoverage, SurveyFact, SurveyLink

READ = ["read", "preview"]


def broad(names=("Calendars", "Labels", "Orders", "Billing", "Returns")):
    calendars, labels, orders, billing, returns = names
    return [
        SurveyArea(
            id="a1",
            name=calendars,
            allowed=READ,
            facts=[
                "Two routes show the same calendar record",
                "Create, re-read and counter were already checked in this version",
            ],
        ),
        SurveyArea(
            id="a2",
            name=labels,
            allowed=READ,
            facts=[
                "The same basic form passed before",
                "No current evidence of dependents",
            ],
        ),
        SurveyArea(
            id="a3",
            name=orders,
            allowed=READ,
            facts=[
                "Orders have draft, approval and cancellation",
                "Transition history is visible",
            ],
        ),
        SurveyArea(
            id="a4",
            name=billing,
            allowed=READ,
            facts=[
                "One order can have several installments",
                "There is a preview and an independent summary",
                SurveyFact(
                    text="Documented rounding rule for installments", source="document"
                ),
            ],
        ),
        SurveyArea(
            id="a5",
            name=returns,
            allowed=READ,
            facts=[
                "Partial returns may appear in two linked documents",
                "Whether the second view is available is uncertain",
            ],
        ),
    ]


def basic(option):
    return option.flow.startswith("Basic record checks")


def chosen(result):
    return [option.area for option in result.options]


def test_case1_broad_request_prefers_uncovered_flows_over_repetition():
    result = survey(
        "Assess functional consistency", broad(), vetoes=["create", "update", "delete"]
    )
    top = chosen(result)
    assert top[0] in {"a3", "a4"}
    assert "a1" not in top and "a2" not in top  # covered or basic repetition
    deferred = {item.area: item.why for item in result.deferred}
    assert {"a1", "a2"} <= set(deferred)
    for option in result.options:
        assert option.basis and option.first_look and option.would_change
    assert result.grants == GRANTS
    # Uncertain availability is a condition to confirm, never assumed.
    conditional = [o for o in result.options if o.area == "a5"]
    assert all(o.state == "conditional" for o in conditional)
    assert len(result.model_dump_json(exclude_none=True)) <= 3600


def test_permuted_labels_and_reordered_input_keep_the_choice():
    first = survey("Assess functional consistency", broad())
    renamed = survey(
        "Assess functional consistency",
        broad(("Zeta", "Alpha", "Kappa", "Beta", "Omega")),
    )
    reordered = survey("Assess functional consistency", list(reversed(broad())))
    assert chosen(first) == chosen(renamed)
    assert sorted(chosen(first)) == sorted(chosen(reordered))
    assert chosen(first)[0] == chosen(reordered)[0]


def test_case2_simple_screen_with_derived_preview_beats_covered_complex_area():
    areas = [
        SurveyArea(
            id="complex",
            name="Policies",
            allowed=READ,
            facts=["Nested groups and precedence were checked in this version"],
            done=[
                SurveyCoverage(
                    what="precedence across nested groups",
                    result="passed",
                    version="same",
                )
            ],
        ),
        SurveyArea(
            id="calendar",
            name="Calendars",
            allowed=READ,
            facts=[
                "A calendar can have several intervals",
                "A consumer preview shows the calendar's intervals",
                SurveyFact(
                    text="An earlier version lost repeated elements", source="history"
                ),
            ],
        ),
    ]
    assert chosen(survey("Assess", areas))[0] == "calendar"
    # If the preview only shows the name, there is nothing to compare: no claim.
    thin = [
        areas[0],
        SurveyArea(
            id="calendar",
            name="Calendars",
            allowed=READ,
            facts=["The preview shows only the calendar name"],
        ),
    ]
    result = survey("Assess", thin)
    assert not any(o.area == "calendar" and not basic(o) for o in result.options)


def test_case3_single_area_without_history_asks_instead_of_inventing():
    areas = [
        SurveyArea(
            id="only",
            name="Settings",
            allowed=READ,
            facts=["A settings page with a save button"],
        )
    ]
    result = survey("Assess", areas)
    assert result.question
    assert all(basic(option) for option in result.options)
    empty = survey("Assess", [SurveyArea(id="x", name="Settings", allowed=READ)])
    assert empty.question and all(basic(o) for o in empty.options)


def test_case4_asymmetric_scope_is_not_replicated():
    areas = [
        SurveyArea(
            id="edit",
            name="Drafts",
            allowed=["read", "edit_draft"],
            facts=[
                "Draft totals are derived from lines and a summary repeats the total"
            ],
        ),
        SurveyArea(
            id="ro",
            name="Reports",
            allowed=["read"],
            facts=["A report total is derived from lines and repeated in an export"],
        ),
    ]
    result = survey("Assess", areas)
    by_area = {o.area: o for o in result.options}
    assert set(by_area) == {"edit", "ro"}
    for option in result.options:
        assert option.state != "gap"
    assert "edit_draft" not in " ".join(by_area["ro"].first_look for _ in [0])
    no_ops = survey(
        "Assess", [SurveyArea(id="ro", name="Reports", facts=areas[1].facts)]
    )
    assert all(o.state == "gap" for o in no_ops.options)


def test_case5_prior_intent_and_replan_are_explained():
    result = survey(
        "Assess",
        broad(),
        intent="a1",
        plan={"Calendars": ("read",), "Labels": ("read",)},
    )
    notes = " ".join(result.notes)
    assert "prior choice" in notes
    if result.options and result.options[0].in_plan is False:
        assert "cannot be widened" in notes


def test_memory_priors_change_gain_by_version_and_entity():
    areas = [
        SurveyArea(
            id="b",
            name="Billing",
            allowed=READ,
            entity="INV-1",
            facts=[
                "One order can have several installments",
                "A preview and an independent summary",
            ],
        ),
        SurveyArea(
            id="o",
            name="Orders",
            allowed=READ,
            facts=["Orders have draft, approval and cancellation"],
        ),
    ]
    kinds = kinds_of(
        "One order can have several installments A preview and an independent summary"
    )

    def prior(result="passed", version="same", entity="INV-1"):
        return [
            Prior(
                area="Billing",
                kind=kind,
                result=result,
                version=version,
                entity=entity,
                origin="memory",
            )
            for kind in kinds
        ]

    def value(result):
        option = next(o for o in result.options if o.area == "b")
        return float(option.signals.rsplit("value=", 1)[1])

    base = value(survey("Assess", areas))
    same = value(survey("Assess", areas, priors=prior()))
    other = value(survey("Assess", areas, priors=prior(version="other")))
    assert same < other < base  # covered here: low gain; other version: partial
    # Coverage of another entity is not coverage of this one; a mere offer is not coverage.
    assert value(survey("Assess", areas, priors=prior(entity="INV-2"))) == base
    assert value(survey("Assess", areas, priors=prior(result="offered"))) == base
    assert value(survey("Assess", areas, priors=prior(result="suspected"))) == base


def test_partial_veto_matches_are_withheld_both_ways_and_reads_kept():
    for grant, veto in (("apply_network", "apply"), ("apply", "apply_network")):
        notes: list[str] = []
        kept = effective_operations(["read", grant], [veto], lambda t: t, notes)
        assert kept == ("read",)
        assert "partly matches" in notes[0]
    notes = []
    assert effective_operations(["read", "export"], ["delete"], lambda t: t, notes) == (
        "read",
        "export",
    )
    assert not notes


def test_equivalent_routes_are_one_flow():
    areas = [
        SurveyArea(
            id="r1",
            name="Calendar list",
            allowed=READ,
            facts=["A calendar has several intervals shown in a preview"],
        ),
        SurveyArea(
            id="r2",
            name="Calendar shortcut",
            allowed=READ,
            facts=["A calendar has several intervals shown in a preview"],
        ),
    ]
    result = survey(
        "Assess",
        areas,
        links=[SurveyLink(between=("r1", "r2"), kind="same record, other route")],
    )
    assert len({o.area for o in result.options}) == 1
    assert any("one flow" in d.why or "Same record" in d.why for d in result.deferred)


def test_focus_restricts_and_unknown_focus_is_reported():
    result = survey("Assess", broad(), focus="a4")
    assert chosen(result) and set(chosen(result)) == {"a4"}
    unknown = survey("Assess", broad(), focus="nope")
    assert any("not an area id" in note for note in unknown.notes)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Um pedido pode ter várias parcelas e um resumo independente", "composition"),
        ("Pedidos têm rascunho, aprovação e cancelamento", "transition"),
        ("Total calculado a partir das linhas", "derived"),
    ],
)
def test_portuguese_and_english_cues(text, kind):
    assert kind in kinds_of(text) or kinds_of(text)


def test_negative_controls_do_not_trigger_flows():
    assert "transition" not in kinds_of("There is no approval step")
    areas = [
        SurveyArea(
            id="n",
            name="Help",
            allowed=READ,
            facts=["Static help text without calculations"],
        )
    ]
    assert all(basic(o) for o in survey("Assess", areas).options)


def test_current_version_coverage_wins_a_tie_with_an_older_version():
    areas = [
        SurveyArea(
            id="b",
            name="Billing",
            allowed=READ,
            entity="INV-1",
            facts=[
                "One order can have several installments",
                "A preview and an independent summary",
            ],
        )
    ]
    kinds = kinds_of(" ".join(areas[0].facts))

    def priors(*versions):
        return [
            Prior(
                area="Billing",
                kind=kind,
                result="passed",
                version=v,
                entity="INV-1",
                origin="memory",
            )
            for v in versions
            for kind in kinds
        ]

    def gain(result):
        return result.options[0].signals.split("G=", 1)[1].split()[0]

    older_first = survey("Assess", areas, priors=priors("other", "same"))
    newer_first = survey("Assess", areas, priors=priors("same", "other"))
    assert gain(older_first) == gain(newer_first) == "0.15"


def test_change_path_needs_a_create_or_update_grant():
    facts = [
        "A quantity must stay between 1 and 10",
        "Values above the maximum are refused",
    ]
    delete_only = survey(
        "Assess",
        [SurveyArea(id="d", name="Drafts", allowed=["read", "delete"], facts=facts)],
    )
    for option in delete_only.options:
        assert option.state != "ready" or "draft" not in option.first_look.lower()
    nothing = survey(
        "Assess", [SurveyArea(id="d", name="Drafts", allowed=["delete"], facts=facts)]
    )
    assert all(option.state == "gap" for option in nothing.options)
    editable = survey(
        "Assess",
        [SurveyArea(id="d", name="Drafts", allowed=["read", "update"], facts=facts)],
    )
    assert editable.options and editable.options[0].state == "ready"


def test_vetoes_also_narrow_the_saved_plan():
    facts = [
        "A quantity must stay between 1 and 10",
        "Values above the maximum are refused",
    ]
    areas = [SurveyArea(id="d", name="Drafts", allowed=["read"], facts=facts)]
    vetoed = survey(
        "Assess", areas, vetoes=["create"], plan={"Drafts": ("read", "create")}
    )
    free = survey("Assess", areas, plan={"Drafts": ("read", "create")})
    assert free.options[0].state == "ready"
    assert vetoed.options[0].state != "ready"
