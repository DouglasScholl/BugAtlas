# BugAtlas exploration MCP

## Recommended path

For an ordinary multi-step exploration, use four high-level tools:

| Tool | Arguments | Purpose |
| --- | --- | --- |
| `start_exploration` | `request` | Create a scoped session with objective, explicit authorized targets/operations, exclusions, budgets, and useful initial observations; or resume by explicit session ID. |
| `explore_next` | `request` | Add a compact observation batch and request a grounded, adaptive shortlist. Use a returned candidate ID for details only when needed. |
| `record_outcomes` | `request` | Record multiple actual outcomes together, including exact executed variations, evidence handles, observations, and effort. |
| `finish_exploration` | `request` | Validate the latest session state, checkpoint, findings, and unresolved work; resolve or acknowledge gaps intentionally. |

`explore_next` is write-capable: by default, ready candidates grounded in an authorized
opportunity may be registered and started even when `observations` is omitted or null.
Set `register_candidates: false` to request suggestions or details without registration.
Omitted and null observations both skip the observation write; an empty batch is invalid.
A non-null batch needs 1–30 observations, `expected_revision`, and `request_id`. On a
call without a batch, `request_id` is optional and ignored. An optional revision without
a batch is checked before planning. For batch writes, the idempotency
ledger is checked before revision validity, so retry an uncertain write exactly with its
original request ID and payload. `focus` affects planning, and
`remaining_budget` defaults to three shortlisted candidates; omit it for
`detail_candidate_id`.

Use `response_profile: "compact"` for shortlist calls in the normal agent workflow.
The compact result keeps current session revision, lifecycle, the saved authorization
digest and exact scope (including exclusions), condition-discovery eligibility,
candidate IDs/origin/state, registration and outcome eligibility, exact oracle
provenance, decision rationale, prerequisites, uncertainty, observation references,
and next action. It explicitly lists omitted sections. Use the stable current candidate
ID to request full procedure and variations only when those details affect the next
safe action. A detail request returns the full candidate even if the compact profile
is supplied. Omit the profile to retain the standard result for existing clients.

For a spontaneous inconsistency with no planner candidate, first save the observation
with its evidence handles and retain its stable ID. Submit `explore_next.discovery` in a
later call with that ID, the exact authorized target/component/operation/condition,
expected behavior and source, actual behavior, confidence, uncertainty, and a
reproduction procedure. Omit `evidence` to reuse the handles already attached to the
cited executed observations. Include the current
`expected_revision` and stable `request_id`. The tool records a manual-source
investigation with spontaneous provenance and starts it for validation. A retry of the
same request returns the same investigation ID. Registration alone is not an outcome or
finding; reproduce against the saved oracle, then use `record_outcomes`.

First request a compact shortlist, then retrieve detail with one of its current-session IDs in a
separate call. Do not combine detail and observations. Only a persisted in-progress
investigation has `outcome_eligible: true`. Relationship keys refer to observations in
the same batch; use returned same-session observation IDs for earlier batches.
Evidence-backed relationship provenance requires references. An uncited inferred
relationship needs explicit confidence and remains an inference. If a batch commits but
planning or registration then fails, the diagnostic gives the observation commit revision
and latest session revision available. Do not resubmit observations; continue with a
no-observation request using that latest revision. If it has advanced again, refresh and
retry with the current revision.

Read the live tool schemas when needed; they define exact field names, limits and enums. Do not query the catalog or inspect every schema by default. Do not use low-level tools to recreate a normal high-level workflow.

## Routine observation

One observation has one shape:

```json
{"kind":"feature","capability_status":"observed","subject":"Status filter narrows the visible rows","detail":"Only rows with the chosen status remained after applying the filter.","target":"target_0123456789ab","component":"data_table","operation":"filter","evidence":["list-shot-1"]}
```

`subject` is a required statement of at most 100 characters; put longer prose in
`detail` (500). `target` is a `targets[].id` from `start_exploration` or the exact
label; it may be omitted only when exactly one authorized target permits the component
and operation, and BugAtlas then saves that target. `evidence` is a list of handle
strings, never objects. Submit each fact once with everything known. Resubmitting the
same observation with new handles, or with the target an earlier copy lacked, updates
the saved observation instead of adding a duplicate; a changed subject or detail is a
different observation. Never write placeholder or test observations to learn the
contract: a rejected request writes nothing, and its diagnostic names the accepted fields.

The published `start_exploration` schema keeps one typed request object and describes
mode guidance in fields and examples. The SDK schema does not encode the cross-field
start/resume rules; BugAtlas enforces them at runtime and rejects unknown fields. For a
new session, provide objective, explicit scope and request ID. `mode` may be omitted
because it defaults to `start`. Scope target `label` is human-readable; BugAtlas derives
the internal target ID. Begin with incomplete product context and add observations
progressively. Resume needs `mode="resume"` and the returned `resume_session_id`; only
that reference and the optional saved authorization digest are accepted.

When a call is rejected, read the structured diagnostic's `code`, `field`, `reason`,
`expected`, and `suggestion`. Correct the named field or combination, then retry only
when `retryable` is true and the state/revision allows it. Sanitization errors identify
prohibited URL, credential-like, control-character or multiline content without echoing
the rejected text. Unknown-field errors identify the unsupported path; missing-field
diagnostics list the required fields for the selected start/resume mode. Never paste
credentials back into the request, remove an exclusion, or infer authorization from an
error. For revision conflicts, refresh the checkpoint and reconcile persisted work. For
an uncertain idempotent write, replay only the exact original payload with its original
request ID. If a `partial_*` diagnostic reports committed observations, do not submit them
again; continue from the reported latest revision. Authorization ambiguity or exclusions
need explicit operator resolution.

```json
{"request":{"mode":"start","objective":"Explore a fictional inventory panel","request_id":"inventory-start-1","scope":{"environment":"fictional inventory fixture","statement":"Read and update synthetic inventory rows.","targets":[{"label":"Inventory panel","components":["quantity editor"],"operations":["update"]}]}}}
```

Explicit exclusions:

```json
{"request":{"mode":"start","objective":"Review a fictional profile form","request_id":"profile-start-1","scope":{"environment":"fictional profile fixture","statement":"Inspect and update the synthetic profile; do not delete records.","restriction_resolution":"represented_by_structured_scope","targets":[{"label":"Profile form","components":["profile fields"],"operations":["read","update"]}],"excluded_operations":["delete"]}}}
```

Authorized component discovery remains within the named target and operations:

```json
{"request":{"mode":"start","objective":"Map a fictional helpdesk workflow","request_id":"helpdesk-start-1","scope":{"environment":"fictional helpdesk fixture","statement":"Inspect authorized helpdesk workflows and their components.","targets":[{"label":"Helpdesk","components":["ticket list"],"operations":["read"],"discover_components":true}]}}}
```

Functional condition discovery is a separate, default-off target policy. Empty
`conditions: []` remains non-wildcard. An explicitly enabled target can discover a
condition within its listed components and operations; component discovery is independent
and exclusions always prevail:

```json
{"request":{"mode":"start","objective":"Explore a fictional shipment queue","request_id":"shipment-start-1","scope":{"environment":"fictional shipment fixture","statement":"Read the synthetic shipment queue and discover functional states for listed operations.","targets":[{"label":"Shipment queue","components":["shipment list"],"operations":["read"],"discover_conditions":true}],"excluded_conditions":["archived shipment"]}}}
```

The policy supports observation and planning. It does not authorize a new target, operation,
privilege, environment, or external action. Condition labels are open vocabulary and cannot
reliably classify their meaning; ask for explicit scope authorization when a variation
requires another privilege or environment. Observations alone never grant permission.

Resolve restriction-like wording and preserve the denial in structured scope:

```json
{"request":{"mode":"start","objective":"Inspect a fictional account panel","request_id":"account-start-1","scope":{"environment":"fictional account fixture","statement":"Inspect the account panel; do not change credentials.","restriction_resolution":"represented_by_structured_scope","targets":[{"label":"Account panel","components":["account summary"],"operations":["read"]}],"excluded_operations":["update"]}}}
```

Resume and compare the saved authorization digest returned by start:

```json
{"request":{"mode":"resume","resume_session_id":"SES-00000000000000000000000000000000","expected_authorization_digest":"0000000000000000000000000000000000000000000000000000000000000000"}}
```

## Scope, budgets, and observations

State the target, allowed operations, environment, synthetic data, exclusions, and budget explicitly. Track browser interactions separately from BugAtlas administrative calls and estimated effort units. The planner cannot observe Playwright calls. Leave room to reproduce suspicious behavior.

Report observations as compact batches in familiar terms. Distinguish observed facts, stated requirements, inferences, hypotheses, unknowns and exclusions. Provide confidence for inferred relationships. Only deterministic, unambiguous aliases are normalized. Do not fill unknown fields with assumptions, and do not register the same context again through `update_session_context`: observations already carry it. Context-analysis provides a compact example batch when that skill is needed.

## Adaptation and output

Evaluate recommendations for scope, grounding, impact, diversity, oracle, cross-feature relevance, unexplored conditions, and effort. Scores order candidates; they do not predict defect probability. If there are no ready candidates, use returned discovery suggestions or a grounded agent-defined investigation. Do not request hypotheses repeatedly with unchanged inputs.

Passed outcomes cover executed conditions only. Suspicious outcomes call for focused reproduction. Blocked work needs a changed prerequisite. Use new observations and outcomes to select the next experiment. Batch outcomes and retain exact variation identities when available. Candidate responses say whether an item is a suggestion, conditional, ready to register, registered, and `outcome_eligible`. Send outcomes only for candidates whose response says `outcome_eligible: true`; prefer the returned `investigation_id`. A ready but unregistered candidate needs observations grounded in one already authorized opportunity, then another `explore_next` call. Never invent a persisted investigation.

## Evidence that supports the outcome

Cite in an outcome only the handles whose artifacts show the asserted result on the
investigated surface. Prefer handles already saved on that surface's observations. For a
transition such as loading to loaded, cite an artifact of each asserted state; a final
state alone does not show the transition, so report what it does show or use
`inconclusive`. A `passed` outcome without supporting evidence must say so in its
observations and confidence. BugAtlas rejects a handle that saved observations attach
only to another target (`evidence_surface_mismatch`). It accepts a handle attached to no
observation as opaque and never inspects artifact contents, so the factual support is
the agent's responsibility.

For a confirmed finding, copy the exact saved `oracle_source` from the candidate response or `detail_oracle_source`; provenance comparison is literal. Do not paraphrase or infer a source.

Playwright artifact paths can contain private filesystem details. Create an opaque, stable, session-scoped reference locally with `bugatlas.sessions.models.canonical_evidence_handle(session_id, artifact_path)`. It hashes the exact locator string without rewriting or opening it, returns `playwright_<full SHA-256 digest>`, and yields the same handle for the same session/locator while separating sessions. Distinct path strings remain distinct. Send only the handle and a safe description to BugAtlas. Keep any handle-to-path mapping in authorized local evidence storage; never put the path in the evidence reference or response.

Use finish output and its pagination flags. Retrieve extra report pages or full details only when they affect the conclusion. Coverage dimensions have independent denominators and limits; registered opportunities do not equal all application coverage.

## Recovery

- `invalid_arguments`: follow the structured field path, accepted type/enum/pattern/length/collection limit and correction guidance; fix the stated issue and retry once. Only pre-execution validation says `state_changed: false`.
- `invalid_exploration`: use the field paths and cross-field recovery guidance. Runtime validation omits `state_changed` unless the transaction establishes that guarantee.
- Revision conflict: read the current checkpoint, reconcile intervening state, and use the latest revision with a new request ID.
- Uncertain delivery: replay the exact same request with the original request ID.
- Scope rejection: stop that action and record the block; a tool error does not expand permission.
- Preserve the original structured allowlists, denials and narrative restrictions in every retry, checkpoint and handoff. Do not remove or soften a prohibition to get past an error.
- For linked resume, compare the checkpoint authorization digest with the saved value when available. A digest identifies stored content; it does not prove who approved it. If a manifest is missing or differs, stop and recover the original record or ask the authorizing person to resolve it. Legacy sessions without provenance are not verified.
- Record newly observed components without individual approval only when component discovery is explicitly enabled for that already authorized target and the operation remains allowed. Observation does not authorize executing that operation. A new target or operation needs explicit scope authorization before use.
- Record newly observed functional conditions without individual approval only when `discover_conditions` is explicitly enabled for the target, all existing target/component/operation boundaries pass, and no exclusion matches. The condition policy is separate from component discovery. Never interpret labels as proof that a privilege or environment change is safe.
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

BugAtlas never drives the browser, opens evidence artifacts, or infers browser actions from MCP call counts. It checks only which saved observations an evidence handle is attached to.
