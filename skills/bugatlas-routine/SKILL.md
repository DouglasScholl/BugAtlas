---
name: bugatlas-routine
description: Use the five BugAtlas planning tools with qa-exploration on an explicitly selected routine-2 or routine-3 server.
---

# BugAtlas routine adapter

Check `get_catalog_info` once per connection before writing. State the loaded profile and contract. Require the selected pair below. Stop on mismatch, missing fields or an unknown version. Never retry under a different contract.

## Open or resume

- Opt-in `routine-3` profile and `routine-3` contract require `also_targets` in the start schema. Interpret the operator's limits once. Keep the original instruction. Omit work whose constraints cannot be represented or ask for clarification. A prohibition in the objective has no effect. Example for an authorized fictional filter test with a deletion veto

```json start_exploration
{"objective":"Check draft filtering","environment":"Lab","plan":[{"target":"Invoices","component":"data_table","operations":["filter"]}],"exclude":{"operations":["delete"]}}
```

- `routine` profile and `routine-2` contract require `scope.statement`, exact pairs and literal prohibition clauses. Follow the [v2 start and shared examples](references/routine-contract.md).
- On v3, own words for components, operations, vetoes and relation kinds are kept exactly and listed in `notes`; a short system description in `objective` and optional `domains` only guide suggestions; read `notes` for what was understood.
- Call `start_exploration` once. Save session ID, exact plan, digest and revision together. Resume with ID and saved digest on the same profile and store. Partial summaries grant nothing. For a known v3 session, read one target with `scope_offset` and `focus` or recover the whole scope if unsure.

## Follow the evidence

1. Send one concrete observation to `explore_next`. Batch related facts and link their keys with `relations`. Prefer a ready hypothesis that challenges a consequential invariant. Request `detail` only for needed steps or oracle. In `context`, `seen` lists facts; `unknown` and `discover` are questions, never requirements. Offers register nothing.
2. Check the original limits, saved pairs and vetoes. Use an authorized interaction tool. Stop the action on host or tool denial. Discovery grants no new operations.
3. Batch actual results in `record_outcomes` using returned candidate IDs or a discovery grounded in observed IDs. Include variations and evidence labels with what each shows. Association alone proves nothing. A discovery needs a label on its outcome or a cited observation; one bound to another component is an error, an unowned one stays unverified. Follow a consequential discrepancy or move to uncovered risk.
4. Call `finish_exploration`. Report evidence, active work, blockers and gaps. Acknowledge active work only deliberately.

Use one-line sanitized text without URLs, paths or secrets. Omit optional fields instead of null. Retry a lost response identically. Stop on integrity or authorization conflicts. Never weaken limits to resolve an error.
