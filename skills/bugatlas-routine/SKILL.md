---
name: bugatlas-routine
description: Operate the BugAtlas routine MCP profile (routine-2, five tools) during an authorized exploration. Use with qa-exploration when the server reports contract routine-2.
---

# BugAtlas routine adapter

Method lives in `qa-exploration`. This skill maps it to five tools. Check `get_catalog_info` first: `contract` must be `routine-2`. Otherwise stop and tell the operator. Exact fields and examples: [routine contract](references/routine-contract.md).

## Cycle

1. `start_exploration`: put the operator authorization in one `scope.statement` line inside `scope`. List `targets` with exact `allow` pairs (component plus operations). Each `restrictions[].text` is the same prohibition clause (`[]` only if none). Add `effort`. Keep `session_id` and `targets`.
2. `explore_next`: send what you saw as `observations` (a string is a note; objects carry component, operation, `source`, `evidence` labels, `key`). Link them with `relations`. Read the offered candidates; use `detail` for steps and oracle. Offers register nothing.
3. Run a chosen candidate in the application, within scope.
4. `record_outcomes`: one batch of real results by `candidate` ID, or a `discovery` for an unlisted finding. Include actual `variations`, `evidence` (`ref` plus what it `shows`) and a `finding` for defects.
5. Repeat from step 2 while new information gives worthwhile work. Then `finish_exploration`.

## Rules

- Candidate IDs are `HYP-…`; observation IDs are `OBS-…`. Copy them from responses; never invent them.
- Omit `revision` and `request_id` unless you want concurrency control. To retry after a lost response, resend the identical request.
- Omit optional fields instead of sending null. If `authorization.partial` is true, the start response is a summary: omitted is not permitted or denied; read the exact scope with `explore_next` and `scope_offset`.
- `blocked` needs `blocked_reason`. `confirmed_defect` needs evidence and a finding with `reproducibility`. Use `suspected_defect` or `inconclusive` when unsure.
- Evidence labels are short names like `lista-filtro.png`; no paths. Status `associated` is bookkeeping, not inspection.
- A rejection names a class and a fix. Correct a mechanical error once. Never rework a scope or authorization rejection; ask the operator.
- `scope.statement` is one line, with no URL or control character. Keep every permission and prohibition; line breaks become spaces. Do not move a URL into `environment` or `restrictions`. A permission is not a restriction. Each `restrictions[].text` is the same clause, not a paraphrase. `environment` is a label of at most 100 characters. No path or secret.
- `over_budget` is advice, not permission to exceed scope.
- `finish_exploration` may return `active_work_pending` or gaps. Report them as they are. Set `acknowledge_active` only deliberately.
- Report in the final answer: executed, blocked, suspected and untouched work, with limits.
