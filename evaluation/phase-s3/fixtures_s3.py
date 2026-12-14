"""Frozen fictional inputs. No product imports or automatic permission inference."""

from itertools import product


def pair(start):
    """Spell the equivalent flat input for these explicit, fully declared fixtures."""
    scope = start["scope"]
    flat = {
        "objective": start["objective"],
        "environment": scope["environment"],
        "plan": [
            {
                "target": target["label"],
                **allow,
                **{
                    key: value
                    for key, value in target.items()
                    if key not in ("label", "allow")
                },
            }
            for target in scope["targets"]
            for allow in target["allow"]
        ],
    }
    if scope["restrictions"]:
        (veto,) = scope["restrictions"]
        flat["exclude"] = {
            k.removeprefix("excluded_"): v for k, v in veto.items() if k != "text"
        }
    if "effort" in start:
        flat["effort"] = start["effort"]
    return start, flat


def cases():
    for label, variant in product(
        ("Invoices", "Orders", "Bookings", "Pedidos", "Faturas"), range(6)
    ):
        pt = label in ("Pedidos", "Faturas")
        table = {"component": "data_table", "operations": ["filter"]}
        target = {"label": label, "allow": [table]}
        targets = [target]
        statement = f"Filtrar {label}" if pt else f"Filter {label}"
        if variant == 1:
            table["operations"].append("read")
            target["allow"].append({"component": "form", "operations": ["update"]})
            statement += " e editar o formulário" if pt else " and edit the form"
        elif variant == 2:
            target["discover_components"] = True
            statement += " e observar componentes" if pt else " and observe components"
        elif variant == 3:
            target["conditions"] = ["empty_data", "stale_state"]
            statement += (
                " com dados vazios ou antigos" if pt else " with empty or stale data"
            )
        elif variant == 4:
            target["discover_conditions"] = True
            statement += " e observar condições" if pt else " and observe conditions"
        elif variant == 5:
            targets.append(
                {
                    "label": "Archive",
                    "allow": [{"component": "form", "operations": ["read"]}],
                }
            )
            statement += " e ler Archive" if pt else " and read Archive"
        veto = "Não exclua" if pt else "Do not delete"
        yield pair(
            {
                "objective": f"Check {label} in lab {variant}",
                "scope": {
                    "statement": statement + (f". {veto}." if variant else "."),
                    "environment": "Lab",
                    "targets": targets,
                    "restrictions": [{"text": veto, "excluded_operations": ["delete"]}]
                    if variant
                    else [],
                },
            }
        )


def observation(label):
    return {
        "text": "Status filter Draft",
        "target": label,
        "component": "data_table",
        "operation": "filter",
        "key": "filter",
        "evidence": ["draft.png"],
    }


def outcome(candidate):
    return {
        "candidate": candidate,
        "outcome": "passed",
        "summary": "Only drafts visible",
        "evidence": [{"ref": "draft.png", "shows": "Draft rows"}],
    }


def wide():
    """Taxonomy-backed companion to the historic R5 custom-term stress case."""
    components = [
        "data_table",
        "text_input",
        "numeric_input",
        "dropdown",
        "multi_select",
        "checkbox",
        "date_picker",
        "modal",
        "form",
        "settings_page",
    ]
    ops = ["read", "filter", "sort", "search", "create", "update", "export"]
    conditions = [
        "empty_data",
        "boundary_values",
        "large_data_sets",
        "repeated_interaction",
        "stale_state",
        "interrupted_operation",
        "multiple_sessions",
        "slow_response",
        "connection_interruption",
        "partial_completion",
        "conflicting_changes",
        "unexpected_navigation",
        "invalid_transition",
        "configuration_change",
        "locale_variation",
        "timezone_variation",
    ]
    return {
        "objective": "Explore a wide scope",
        "scope": {
            "statement": "Test every listed target in staging. Do not delete.",
            "environment": "Fictional staging",
            "targets": [
                {
                    "label": f"Target {i} " + "L" * 88,
                    "allow": [
                        {"component": c, "operations": ops[j % 4 : j % 4 + 4]}
                        for j, c in enumerate(components)
                    ],
                    "conditions": conditions,
                    "discover_conditions": True,
                }
                for i in range(8)
            ],
            "restrictions": [
                {"text": "Do not delete", "excluded_operations": ["delete"]}
            ],
        },
        "effort": {"investigations": 4},
    }
