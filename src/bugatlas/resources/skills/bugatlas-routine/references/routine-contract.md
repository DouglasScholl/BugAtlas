# Routine contract (routine-2) quick reference

Load this only when you need exact shapes. Every example below is validated against the live tool input schemas by the test suite. IDs are format examples; use the IDs the server returns.

Tools: `get_catalog_info` (no arguments), `start_exploration`, `explore_next`, `record_outcomes`, `finish_exploration`.

## start_exploration

The operator often writes several lines and includes an address. That text is not the argument. Normalize it: one line inside `scope`, no URL, no control character. Keep every permission and every prohibition. Turn line breaks into spaces. Remove the URL from every field; do not move it into `environment` or `restrictions`. A permission is not a restriction. Each `restrictions[].text` is the same prohibition clause as in that line, not a paraphrase.

Operator authorization, before normalization:

```text
You may test Invoices in staging: list, filter, create and edit drafts.
Do not delete invoices.
Do not export invoices.
Do not send invoices.
Catalog: https://example.invalid/invoices
```

Arguments after normalization. The permission stays a permission. The three prohibitions are repeated in the line and in `restrictions`. The URL is gone.

```json start_exploration
{"objective": "Explore invoice filtering and totals",
 "scope": {
   "statement": "You may test Invoices in staging: list, filter, create and edit drafts. Do not delete invoices. Do not export invoices. Do not send invoices.",
   "environment": "Fictional staging",
   "targets": [{"label": "Invoices",
     "allow": [{"component": "data_table", "operations": ["read", "filter"]},
               {"component": "form", "operations": ["create", "update"]}],
     "discover_conditions": true}],
   "restrictions": [
     {"text": "Do not delete invoices", "excluded_operations": ["delete"]},
     {"text": "Do not export invoices", "excluded_operations": ["export"]},
     {"text": "Do not send invoices", "excluded_operations": ["send"]}]},
 "effort": {"investigations": 4}}
```

- `environment` is a short label of at most 100 characters. No URL, path or secret in any text field.
- `restrictions` is required; each `text` is the same clause as in `statement`.
- Exact pairs are all that is allowed. `discover_components` and `discover_conditions` add no operations.
- The response gives `session_id`, `targets` (label to ID) and the authorization digest. When the full authorization does not fit, `authorization.partial` is true with `counts` and the digest, and `targets` may list only some labels. What it omits is neither permitted nor denied: page the exact scope with `scope_offset` (see `explore_next`).

## explore_next

```json explore_next
{"session_id": "SES-00000000000000000000000000000000",
 "observations": [
   "The list shows 20 invoices per page",
   {"text": "Status filter Draft", "component": "data_table", "operation": "filter",
    "key": "filter", "evidence": ["list-filter.png"]},
   {"text": "Tax is 12% of the discounted amount", "component": "form",
    "operation": "update", "source": "requirement", "key": "rule"}],
 "relations": [{"kind": "derived_calculation", "between": ["filter", "rule"], "source": "requirement"}],
 "limit": 3}
```

```json explore_next
{"session_id": "SES-00000000000000000000000000000000",
 "detail": "HYP-000000000000000000000000"}
```

```json explore_next
{"session_id": "SES-00000000000000000000000000000000", "scope_offset": 0}
```

- `scope_offset` alone reads the saved scope, read-only: it takes no other argument and changes nothing. The page has `digest`, `at`, `of`, `items` and `next` (absent on the last page; call again with `scope_offset` set to it). Each item is `{"p": path, "v": value}`: a scalar (`v` may be null) sets `p`; a list or string is appended to what `p` holds. It is optional and never required to continue.
- A plain string is a note with unknown provenance.
- With several targets each observation must name its `target`.
- `inferred` needs `confidence`; `absent: true` records something looked for and not found.
- `deferred` in the response counts candidates not shown.

## record_outcomes

```json record_outcomes
{"session_id": "SES-00000000000000000000000000000000",
 "outcomes": [
   {"candidate": "HYP-000000000000000000000000", "outcome": "suspected_defect",
    "summary": "Filter Draft showed an Issued invoice on page 2",
    "variations": ["page 2"], "confidence": "medium",
    "evidence": [{"ref": "list-filter.png", "shows": "Issued invoice in filtered list"}],
    "finding": {"title": "Filter includes another status", "steps": ["Filter by Draft", "Open page 2"],
                "confidence_rationale": "One occurrence"}},
   {"discovery": {"component": "data_table", "operation": "filter", "title": "Counter differs from rows",
                  "expected": "Counter reflects rows", "expected_source": "Counter label",
                  "observation_ids": ["OBS-000000000000000000000000"]},
    "outcome": "inconclusive", "summary": "Once in three tries", "variations": ["Draft"]}]}
```

- At most 10 outcomes per call, each candidate at most once per call; the batch is all-or-nothing.
- A blocked item is `{"candidate": "HYP-…", "outcome": "blocked", "summary": "…", "blocked_reason": "…"}`.
- `confirmed_defect` needs `evidence` and a `finding` with `reproducibility`.
- Each result returns the investigation, evidence status and, for a suspicion, a `follow_up` candidate.

## finish_exploration

```json finish_exploration
{"session_id": "SES-00000000000000000000000000000000", "summary": "Filter and totals explored; edit blocked"}
```

Status is `completed`, `completed_with_gaps` or `active_work_pending`. `acknowledge_active: true` completes anyway and keeps active work listed as a gap.

## Fallback text

The text block leaves out null members, `replayed`/`over_budget` when false, `note` and a
follow-up's `follows` (it equals the outcome's `candidate`). A missing member means null or
false. `structuredContent` always has everything. Evidence status is label association only.
A validation error keeps its first diagnostic and gives `details_omitted` for the rest.

## Rejections

Errors have a class (`authorization`, `integrity`, `mechanical`), a `fix` and `valid_references`. A rejected request changes nothing (`state_changed: false`). A `partial_response` means a write committed: resend the identical request to read the result.
