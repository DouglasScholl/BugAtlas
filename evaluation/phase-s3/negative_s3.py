"""Fictional malformed or contradictory requests that must never create a session."""


def invalid_starts():
    row = {"target": "Invoices", "component": "data_table", "operations": ["read"]}
    valid = {"objective": "Check invoices", "environment": "Lab", "plan": [row]}
    other = {**row, "component": "form"}
    rows = [
        [],
        [{**row, "component": "catalog"}],
        [{**row, "target": "*"}],
        [{**row, "operations": []}],
        [{**row, "operations": ["*"]}],
        [{**row, "operations": ["add_to_cart"]}],
        [{**row, "operations": ["read!"]}],
        [{**row, "conditions": ["invented"]}],
        [{**row, "discover_components": "true"}],
        [{**row, "untrusted_key": "anything"}],
        [row, row],
        [row, {**row, "component": "table"}],
        [row, {**other, "target": "INVOICES"}],
        [row, {**other, "discover_conditions": True}],
        [row, {**other, "discover_components": True}],
        [row, {**other, "conditions": ["stale_state"]}],
        [{**row, "target": f"Lab {n}"} for n in range(9)],
    ]
    for plan in rows:
        yield {**valid, "plan": plan}
    for patch in (
        {"exclude": {"operations": ["read"]}},
        {"exclude": {"targets": ["Ínvoices"]}},
        {"exclude": {"conditions": ["unknown"]}},
        {"exclude": {"text": "Keep away"}},
        {"environment": "https://lab.invalid"},
        {"objective": "Cookie: lab"},
        {"objective": "Lab\nnotes"},
        {"effort": {"minutes": 481}},
        {"authorization_digest": "a" * 64},
        {"session_id": "SES-" + "1" * 32},
        {"scope": {"statement": "Read invoices"}},
        {"statement": "Read invoices"},
        {"plan": None},
    ):
        yield {**valid, **patch}
