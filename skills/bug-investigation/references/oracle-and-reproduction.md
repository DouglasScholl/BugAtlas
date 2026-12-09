# Oracle, reproduction, and recovery

## Oracle hierarchy

Identify the source and limits of the comparison:

1. An applicable stated requirement or contract can support a normative expected result.
2. A directly observed relationship can support a limited comparison for the same entity, state, and conditions. One example does not establish universal behavior.
3. An inferred expectation is a hypothesis; state its confidence and do not use it alone to confirm a defect.
4. If the source, applicability, completion point, or comparison is unknown, classify the outcome as suspected, inconclusive, or requirement ambiguity as appropriate.

## Reproduction record

Keep the initial symptom and source; environment and authorized target; entity/record alias; preconditions and controlled data; exact executed input variation or operation sequence; expected and actual result; completion point; plausible alternatives checked; timestamps or refresh interval when material; and sanitized evidence handles. Record failed or blocked attempts honestly. Evidence references are pointers, not proof BugAtlas independently opened them.

Confirm only when an applicable oracle is contradicted and evidence is sufficient to reproduce or directly demonstrate the violation. Do not assign root cause without separate evidence. Impact and confidence are separate judgments.

## Rejected calls

- `invalid_arguments`: use the returned field path and correction guidance. Fix that field and retry once; rejected validation has no state effect.
- Revision conflict: read the current checkpoint once, reconcile any new information, then use the current revision and a fresh request ID.
- Uncertain delivery: replay the identical request with the original request ID.
- Scope or authorization rejection: do not find another route to perform the same action. Record the block or ask for the needed authorization.

Batch multiple actual results through `record_outcomes`. Do not create a finding for a merely unusual or undocumented behavior.

When an inconsistency has no planner candidate, use the optional `discovery` field on
`explore_next` after saving and retrieving the observation ID. Cite evidence handles
already attached to that same-surface observation, name the expected behavior and its
source, and keep uncertainty visible. The resulting investigation is only a validation
path; it is not confirmation. Record the actual reproduction through `record_outcomes`
and follow the same oracle and evidence checks as any other finding.
# Correlating runtime signals

Treat HTTP 5xx, unexpected 4xx during a valid operation, successful status with application failure, UI/response contradictions, relevant JavaScript exceptions, missing expected signals, and incomplete asynchronous work as leads. Compare only against a sourced oracle and meaningful completion point. Expected 422 validation, cancellation, polling, retries, historical/third-party noise, recovered transients, browser/environment failures and MCP invocation failures can be valid alternatives. A missing network entry is not proof that nothing was sent; a technical message does not prove a root cause. Check visible state and a permitted durable/downstream result where useful. Never replay requests, probe endpoints, bypass permissions or inject faults.

For intermittent behavior, preserve each attempt's conditions, action, observed signals and result. Compare like-for-like attempts and reproduce only as often as safety, the functional scope and remaining budget allow; a successful retry changes impact/classification but does not erase the earlier event.
