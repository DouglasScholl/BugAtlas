---
name: bugatlas-routine
description: Use the five BugAtlas planning tools with qa-exploration on an explicitly selected routine-2 or routine-3 server.
---

# BugAtlas routine adapter

Check `get_catalog_info` once per connection before writing. State the loaded profile and contract; require the selected pair below. Stop on mismatch, missing fields or an unknown version; never retry under another contract.

## Open or resume

- If `get_catalog_info` lists `area_survey`, call `survey_areas` first with known areas, facts and limits; it ranks, grants nothing and keeps the operator's focus.
- `routine-3`: omit `also_targets` unless copying one target's whole plan to other targets; never send `[]`. Interpret limits once; keep the original instruction. Omit work whose limits cannot be represented, or ask. A prohibition in the objective has no effect. Example with a deletion veto:

```json start_exploration
{"objective":"Check draft filtering","environment":"Lab","plan":[{"target":"Invoices","component":"data_table","operations":["filter"]}],"exclude":{"operations":["delete"]}}
```

- `routine` profile and `routine-2` contract require `scope.statement`, exact pairs and literal prohibition clauses. Follow the [v2 start and shared examples](references/routine-contract.md).
- On v3, own words are kept and listed in `notes`; a custom veto (`apply_network`) does not veto `apply`. `objective` and `domains` are context.
- Call `start_exploration` once. Save session ID, plan, digest and revision together. Resume with ID and digest on the same profile and store. Partial summaries grant nothing. For a known v3 session, read one target with `scope_offset` and `focus`, or recover the whole scope if unsure.

## Follow the evidence

1. Send one concrete observation to `explore_next`. Batch related facts; link keys with `relations`. Log your prior choice. Prefer a consequential invariant to a trivial check. Request `detail` only for steps or oracle. `context.seen` lists facts; `unknown` and `discover` are questions. Offers register nothing; decline one with `exclude`, never by recording.
2. Check the original limits, saved pairs and vetoes. Use an authorized interaction tool; stop on host or tool denial. Discovery grants nothing.
3. Batch actual results in `record_outcomes` with returned candidate IDs or a discovery grounded in observed IDs. Include variations and evidence labels with what each shows. For a discovery cite the executed step first; give each step the same `entity` or an observed relation. Record `blocked` or `inconclusive` only for attempts. Deepen a consequential discrepancy or move to uncovered risk.
4. Reconcile receipts, then `finish_exploration`. Report evidence, active work, blockers and gaps; acknowledge active work deliberately.

Use one-line sanitized text without URLs, paths or secrets. Omit optional fields, never null. Retry lost responses identically. Stop on integrity or authorization conflicts; never weaken limits to clear an error.
