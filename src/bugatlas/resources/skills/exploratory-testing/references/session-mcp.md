# BugAtlas exploration MCP

## Recommended path

For an ordinary multi-step exploration, use four high-level tools:

| Tool | Arguments | Purpose |
| --- | --- | --- |
| `start_exploration` | `request` | Create a scoped session with objective, explicit authorized targets/operations, exclusions, budgets, and useful initial observations; or resume by explicit session ID. |
| `explore_next` | `request` | Add a compact observation batch and request a grounded, adaptive shortlist. Use a returned candidate ID for details only when needed. |
| `record_outcomes` | `request` | Record multiple actual outcomes together, including exact executed variations, evidence handles, observations, and effort. |
| `finish_exploration` | `request` | Validate the latest session state, checkpoint, findings, and unresolved work; resolve or acknowledge gaps intentionally. |

Read the live tool schemas when needed; they define exact field names. Do not query the catalog or inspect every schema by default. Do not use low-level tools to recreate a normal high-level workflow.

## Scope, budgets, and observations

State the target, allowed operations, environment, synthetic data, exclusions, and budget explicitly. Track browser interactions separately from BugAtlas administrative calls and estimated effort units. The planner cannot observe Playwright calls. Leave room to reproduce suspicious behavior.

Report observations as compact batches in familiar terms. Distinguish observed facts, sourced requirements, inferred relationships, hypotheses, unknowns, and exclusions. Provide confidence for inferred relationships. Do not invent evidence handles or fill unknown fields with assumptions. Context-analysis provides a compact example batch when that skill is needed.

## Adaptation and output

Evaluate recommendations for scope, grounding, impact, diversity, oracle, cross-feature relevance, unexplored conditions, and effort. Scores order candidates; they do not predict defect probability. If there are no ready candidates, use returned discovery suggestions or a grounded agent-defined investigation. Do not request hypotheses repeatedly with unchanged inputs.

Passed outcomes cover executed conditions only. Suspicious outcomes call for focused reproduction. Blocked work needs a changed prerequisite. Use new observations and outcomes to select the next experiment. Batch outcomes and retain exact variation identities when available.

Use finish output and its pagination flags. Retrieve extra report pages or full details only when they affect the conclusion. Coverage dimensions have independent denominators and limits; registered opportunities do not equal all application coverage.

## Recovery

- `invalid_arguments`: follow the structured field path and correction guidance; fix the stated issue and retry once. Validation rejection reports no state change.
- Revision conflict: read the current checkpoint, reconcile intervening state, and use the latest revision with a new request ID.
- Uncertain delivery: replay the exact same request with the original request ID.
- Scope rejection: stop that action and record the block; a tool error does not expand permission.
- Preserve the original structured allowlists, denials and narrative restrictions in every retry, checkpoint and handoff. Do not remove or soften a prohibition to get past an error.
- For linked resume, compare the checkpoint authorization digest with the saved value when available. A digest identifies stored content; it does not prove who approved it. If a manifest is missing or differs, stop and recover the original record or ask the authorizing person to resolve it. Legacy sessions without provenance are not verified.
- Record newly observed components without individual approval only when component discovery is explicitly enabled for that already authorized target and the operation remains allowed. Observation does not authorize executing that operation. A new target or operation needs explicit scope authorization before use.
- If restriction wording is ambiguous, preserve it and request clarification. Do not treat narrative text as executable policy, infer a broader permission, or claim BugAtlas verified human consent.

## Low-level tools

Use low-level session tools only when a specific supported need is missing from the four-tool path, such as manual opportunity registration, a standalone finding, custom context replacement, file transfer, or detailed recovery. Consult the current MCP reference and live schemas for that narrow operation. Avoid repeated catalog discovery, redundant checkpoints, individual administrative writes, and duplicate detail retrieval.

| Tool | Arguments |
| --- | --- |
| `create_test_session` | `session`, `request_id` |
| `get_test_session` | `session_id` |
| `update_session_context` | `session_id`, `change` |
| `manage_investigation` | `session_id`, `change` |
| `record_test_result` | `session_id`, `result` |
| `record_finding` | `session_id`, `finding` |
| `get_exploration_coverage` | `session_id` |
| `suggest_next_investigation` | `session_id`, optional `limit` |
| `manage_session_status` | `session_id`, `change` |
| `get_session_checkpoint` | `session_id`, optional `known_revision` |
| `generate_session_report` | `session_id`, optional `detail`, `limit`, `offset` |

BugAtlas never drives the browser, verifies submitted evidence handles, or infers browser actions from MCP call counts.
