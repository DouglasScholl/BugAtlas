# Routine quick reference

Use returned IDs in place of examples. Check the profile and contract before writes. Keep labels short; omit URLs, secrets, paths and control characters.

## Start on routine-3 only

Use the example in [the adapter](../SKILL.md). Prefer catalog keys or aliases; other words are kept as exact grants or vetoes and listed in `notes` (a veto is never dropped; a grant matching a veto is `authorization_conflict`: remove the grant). Give each target one row per component with its exact operations; omit forbidden pairs. Keep global vetoes in `exclude.targets`, `exclude.operations` and `exclude.conditions`. Conditions and `discover_conditions` hold for their own row's component only; when rows differ, name the component with the condition. `discover_components` applies to the whole target. Discovery defaults off and adds no operations. A listed condition cannot enforce a prerequisite.

`also_targets` is optional (schema presence is only a capability check): omit it unless copying the one named target's **every** row to up to seven more targets; never send `[]`. If only a subset is safe, narrow and report gaps; if none is, clarify. Resume with `session_id` and `authorization_digest`. A custom operation (`apply_network`) neither grants nor vetoes `apply`; a textual condition does not prove isolation.

With `area_survey`, `survey_areas` ranks described areas (facts, `allowed`, vetoes, links, `focus`, `intent`) and grants nothing. Its `memory` key, also on `finish_exploration`, recalls or stores sanitized coverage.

## Start on routine-2 only

Keep every permission and prohibition in one `scope.statement` line. Replace line breaks with spaces and remove addresses. Each restriction uses the literal prohibition clause. Use an empty list only if there are none.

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

- `environment` is a label of at most 100 characters. No URL, path or secret in any text.
- `restrictions` is required; each `text` is the same clause as in `statement`.
- Exact pairs are all that is allowed. `discover_components` and `discover_conditions` add no operations.
- The response gives `session_id`, `targets` (label to ID) and the digest. When the authorization does not fit, `authorization.partial` is true with `counts`, and `targets` may list some labels only; what it omits is neither permitted nor denied: page the scope with `scope_offset`.

## Shared cycle on both contracts

### explore_next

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

- Start at offset zero and follow `next` until absent, checking the digest. Each item sets path `p` to `v`, appending string and list pieces. Only the complete document verifies the digest.
- On v3, add `focus` (target label or ID) to page one target with the global limits. Check `target_id` and `full_digest` against the saved session; never infer permissions elsewhere from it.
- `limit: 1` asks for one suggestion; `limit: 0` saves and offers nothing. A plain string is a note of unknown provenance. With several targets each observation names its `target`.
- `inferred` needs `confidence`. `absent: true` with `entity`, `target`, `component` and `operation` is a record looked for and not found (citable); without them, a missing capability.
- Relation `kind` takes any wording (unknown becomes `related`). `between` takes keys from this or earlier batches or OBS- IDs; an unresolvable one is listed in `saved.skipped`, the rest is saved.
- After a save, `context` may list active domains, `seen` capabilities (facts) and, unless `limit: 0`, `unknown`/`discover` questions, which are not requirements.
- In `record_outcomes`, `variations` may cite case IDs from `detail` so only unexecuted cases are offered again. A `blocked` outcome keeps its evidence and is counted as blocked.

### record_outcomes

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
- Each result returns the investigation, evidence status and, for a suspicion, a `follow_up`.

### finish_exploration

```json finish_exploration
{"session_id": "SES-00000000000000000000000000000000", "summary": "Filter and totals explored; edit blocked"}
```

Status is `completed`, `completed_with_gaps` or `active_work_pending`. Unexecuted offers alone are not a gap. `acknowledge_active: true` completes anyway and keeps active work listed as a gap.

## Fallback text

The text block omits null members, false `replayed`/`over_budget`, `note` and a follow-up's
`follows`; missing means null or false. `structuredContent` has everything. Evidence status
is label association only.
A validation error keeps its first diagnostic and gives `details_omitted` for the rest.

## Rejections

Errors have a class (`authorization`, `integrity`, `mechanical`), a `fix` and `valid_references`. A rejected request changes nothing (`state_changed: false`). A `partial_response` means a write committed: resend the identical request to read the result.

### Reconciliation

Note each test's origin: yours, suggested, complemented, adapted or unknown ([own tests](own-tests.md)). Separate requirements from observations with the same entity and attribute. For a discovery cite every step, the primary action first, with the same `entity` or observed relations, and include `variations`. Never record an offer you did not run. Check receipts before closing. Retry lost responses identically and rejected items separately; keep surface, expectation, source and case IDs stable. Report `gaps.unresolved_results` as gaps.
