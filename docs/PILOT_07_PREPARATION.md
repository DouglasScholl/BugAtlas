# Pilot 07 preparation

Pilot 07 is not executed by this change. The operator runs it later in Cursor against an authorized functional-test appliance. This note prepares that run. It does not describe appliance-specific defects and it does not add catalog rules that recognize a named product.

## Profile and tools

- Server: `bugatlas mcp serve --transport stdio --tool-profile routine-3 --area-survey`
- Skills: `qa-exploration` and `bugatlas-routine`, installed with `--profile routine-3`
- Capability: `survey_areas` available
- Browser: Playwright MCP, configured as a separate server
- Suggestions remain optional. `limit: 0` saves without an offer. `limit: 1` is the contextual look during a required save.
- The agent may create its own hypotheses, adapt or reject a suggestion, and stop an unproductive line.

## Observability

Use selective inspection only after an operation with a durable effect, or after a surprise. Compare the visible result, the operation outcome when the host can show it safely, and a later authorized read. Read [`functional-observability.md`](../skills/qa-exploration/references/functional-observability.md) on demand. Do not inspect HTTP or console after every click. Keep budget for restoration.

A status, toast or console line is a lead. HTTP 200 does not prove functional success. HTTP 202 does not prove completion. Expected 400 or 422 validation is not a defect. Unrelated console history is noise. If inspection tools are missing, continue and record the limit.

Keep evidence sanitized. Do not retain tokens, cookies, passwords, authentication headers, sensitive session identifiers, full personal bodies, or URLs with sensitive parameters.

## Budget and data

- Playwright budget: 120 calls, including network and console inspection
- Count BugAtlas calls separately
- Use synthetic data only
- Preserve the environment and restore changed records
- Stay inside the authorized scope

## Metrics

Record these from the session store, finish report and transcript. A pilot with no confirmed defect can still be a good run.

| Question | Evidence |
| --- | --- |
| Did the agent consult BugAtlas? | `queries`, `save_only`, omitted limits |
| Was a recommendation returned? | `queries_empty` versus offered candidates |
| Was the recommendation applicable? | Evaluator judgment with a one-line reason |
| Did it add knowledge the agent had not planned? | Later action traced to the suggestion |
| Was it executed or adapted? | Candidate record, or an own discovery citing the same facts |
| Did it prompt an own hypothesis? | Independent discovery after the look |
| Was creativity preserved? | Own hypotheses before and after suggestions |
| Were recommendations incompatible? | Domain or capability mismatch |
| Were silent failures identified? | Visible success with failed, pending or unsaved state |
| Did observability help? | Correlated action, response and reread |
| Was the budget used well? | Interaction, confirmation, observability and restoration counts |
| Was the integration bureaucratic? | Rejected calls, repeated administrative reads, unused mandatory steps |

Do not treat the raw defect count as the quality measure.
