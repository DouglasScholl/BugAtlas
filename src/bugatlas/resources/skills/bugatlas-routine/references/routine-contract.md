# Routine quick reference

Use returned IDs in place of examples. Check the selected profile and contract before writes. Keep labels short. Omit URLs, secrets, paths and control characters.

## Start on routine-3 only

Use the example in [the adapter](../SKILL.md). Prefer catalog keys or aliases; other words are kept as exact grants or vetoes and reported in `notes` (a veto is never dropped, and a grant that matches a veto is rejected as `authorization_conflict`: remove the grant). Give each target one row per component with its exact operations. Omit forbidden pairs locally. Preserve global vetoes in `exclude.targets`, `exclude.operations` and `exclude.conditions`. Repeat identical conditions and discovery flags across each target's rows. Discovery defaults off. Neither discovery flag adds operations. A listed condition alone cannot enforce a prerequisite.

For identical plans only, `also_targets` names up to seven more targets receiving **every** row of the one named target. Never combine differing plans. If only a subset is safe, narrow the work and report gaps. If none is safe, clarify before writing. Resume with `session_id` and `authorization_digest`.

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

- `environment` is a short label of at most 100 characters. No URL, path or secret in any text field.
- `restrictions` is required; each `text` is the same clause as in `statement`.
- Exact pairs are all that is allowed. `discover_components` and `discover_conditions` add no operations.
- The response gives `session_id`, `targets` (label to ID) and the authorization digest. When the full authorization does not fit, `authorization.partial` is true with `counts` and the digest, and `targets` may list only some labels. What it omits is neither permitted nor denied: page the exact scope with `scope_offset` (see `explore_next`).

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

- For all limits start at offset zero. Follow `next` until absent, checking the digest throughout. Each item sets path `p` to `v`, appending string and list pieces. Only the complete document verifies the scope digest.
- On v3 only, add `focus` with a target label or ID to each page request for just that target and the global limits. Check `target_id` and `full_digest` against the saved session. Never use this subset to infer permissions elsewhere.
- A plain string is a note with unknown provenance.
- With several targets each observation must name its `target`.
- `inferred` needs `confidence`; `absent: true` records something looked for and not found.
- `deferred` in the response counts candidates not shown.
- Relation `kind` takes any wording (`equivalent_paths`, `depends on`); unknown wording becomes `related`. `between` takes keys from this or earlier batches or OBS- IDs; an unresolvable reference is listed in `saved.skipped` while the rest is saved.
- After a save, `context` may list active domains, `seen` capabilities (facts) and `unknown`/`discover` questions. Questions are not requirements.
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
- Each result returns the investigation, evidence status and, for a suspicion, a `follow_up` candidate.

### finish_exploration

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

### Reconciliation

Before offers, log the intended test and origin privately. Keep A (agent) or B (documentation) for prior ideas. Use C (Atlas) or D (Atlas with documentation) only for new choices. Separate requirements from observations with the same entity and attribute. Link supporting reads via observed relations. For discoveries cite the primary action first, label each view and include `variations`. Use `exclude` for irrelevant offers. Check receipts before closing. Retry lost responses identically. Retry rejected items separately if needed. Keep the surface, expectation, source and distinct case IDs in `variations` stable. Report `explored.unresolved_results` as gaps.
