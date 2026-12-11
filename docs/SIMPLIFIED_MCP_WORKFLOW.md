# Simplified MCP workflow

Phase 09.4.6.4 adds four additive MCP operations. See the [MCP contract](MCP.md#compact-exploration-workflow) for request examples and input meanings. The [machine-readable evaluation](../evaluation/mcp-workflow-phase-09-4-6-4.json) records the scripted measurements and limits.

## Contracts and recovery

- `start_exploration` starts a session with explicit target authorization, objective, budget and optional initial observations, or explicitly resumes a session by ID. Its compact flat schema includes mode descriptions and examples; the server validates the different start/resume field sets. Start requires objective, scope and request ID, while `mode` defaults to `start`. Resume accepts only its mode, session ID and optional expected authorization digest. High-level target values are human labels converted to stable internal target IDs; low-level `Target.id` remains a canonical identifier matching `^[a-z][a-z0-9_]{0,63}$`. Starting plus initial observations is persisted in one transaction; activation is a separate revision protected by a stable request ID.
- `explore_next` optionally submits an observation batch with `expected_revision` and `request_id`, then plans against the persisted observation snapshot and returns at most the requested number of compact candidates (three by default). The response reports both the observation revision and planning revision and up to twelve stable recent observation IDs. Use an earlier ID in a later relationship's `observation_ids`; do not resubmit that observation. Each candidate identifies its lifecycle: suggestion, conditionally applicable, ready to register, registered in progress, or registered but not in progress. It also returns `outcome_eligible`; only a registered in-progress investigation is eligible. Generated ready candidates are registered and started only when cited observations map unambiguously to an already authorized opportunity. A ready but unregistered candidate remains a suggestion for outcome-recording purposes; add grounding observations and call `explore_next` again. When the shortlist is absent or insufficient, the response can include bounded discovery guidance within existing authorization. Use `detail_candidate_id` for complete candidate details.
- For a planner-independent discovery, first save an observation batch and retain its stable ID, then call `explore_next` with `discovery`, `expected_revision`, and a stable `request_id`. The discovery names the authorized target, component, operation and optional condition; cites saved observations and their existing evidence handles; and records the inconsistency, expected behavior/source, actual behavior, confidence, uncertainty and reproduction procedure. It must refer to an exact in-scope opportunity. The tool stores spontaneous provenance as a manual-source investigation and starts it for validation; no generated hypothesis is created. A registration retry replays the same investigation ID. It does not establish an outcome or finding. Use `record_outcomes` after reproduction; confirmed findings still need a sourced oracle and saved evidence. See [spontaneous registration](EXPLORATION_LIFECYCLE.md#spontaneous-discovery-registration-imp-037).
- `record_outcomes` accepts one to twenty candidate or persisted investigation IDs and records the batch in one revision and transaction. Each item must reference an eligible in-progress investigation; prefer its returned `investigation_id`. Passed, suspected defect, confirmed defect, blocked and inconclusive outcomes retain agent observations, evidence handles, executed variations and effort. Confirmed defects require a validated finding report. A failure anywhere rolls back all items; an exact retry returns the original receipt.
- `finish_exploration` validates the persisted session bundle, checks its revision, reports findings and a current checkpoint, and pages unresolved investigations. It completes only when no known unresolved work remains or the caller sets `acknowledge_unresolved`; acknowledged gaps remain in the response/report. Undiscovered functionality alone does not prevent a deliberate early completion.

The checkpoint, session report and high-level finish report use the same telemetry summary
builder and nullable fields. The summary is an explicit persisted snapshot taken before the
current physical call is recorded; it identifies the in-flight invocation as excluded.
Thus the finish response does not claim its own event is persisted. A subsequent checkpoint
or report read can include that finish event. These summaries count only BugAtlas dispatch
events, not internal service operations, and rejected response bytes remain unavailable
when the SDK constructs the error envelope beyond the dispatch boundary. See the
[telemetry definitions and synthetic reconciliation](TELEMETRY.md).

Scope and authorization stay explicit. Missing scope never grants access. Unsupported but meaningful vocabulary is normalized and retained rather than rejected merely for lacking a catalog enum. Target, component, operation and condition checks still apply to observations and opportunity registration. State changes use session services and SQLite transactions. No browser connection or external model is introduced.

### Diagnostic recovery and provenance

Schema errors give exact field paths, accepted types/enums, patterns, length and collection
bounds, known cross-field rules, and a safe correction. Input values are excluded. Only
pre-execution schema failures report `state_changed: false`; runtime/domain/revision and
authorization errors remain distinct, and runtime errors omit the state flag unless no
write is established. Single-line sanitized text rejects URLs, credential-like strings
and control characters. Canonical facts are enumerated taxonomy values; descriptive
information belongs in summaries, questions and observations. Deterministic aliases are
normalized only where defined, and unknown observations are retained without being turned
into authorization.

Evidence references are opaque strings and cannot contain artifact paths. Derive a
deterministic session-scoped handle locally with
`bugatlas.sessions.models.canonical_evidence_handle(session_id, artifact_locator)`. This
hashes the exact session and locator strings with full SHA-256 without rewriting paths or
opening files. The same session/locator pair recovers the same handle while a different
session produces a different handle. Distinct locator strings remain distinct inputs.
Keep any path-to-handle record in local
authorized evidence storage and send only the handle and a sanitized description.

The exact saved oracle provenance appears as `oracle_source` on a registered candidate or
`detail_oracle_source` for recovered detail. Confirmed findings must copy it literally;
semantic similarity is not used. If no source is available, the candidate cannot support
a confirmed finding until a valid source is registered.

## IMP-031 authorization contract

New session headers carry an optional additive v1.0 manifest. Its digest covers the
recorded charter and structured scope, including prohibitions, narrative-resolution state
and target-level component discovery. The manifest is returned in checkpoints and
handoff reports and survives process restart, export and import. Linked resume can include
`expected_authorization_digest`; the server checks it against the saved session. Altered
stored/exported content and a missing or mismatching linked manifest require recovery of
the original record. Historical records without the field remain legacy/unverified and
are not silently upgraded.

The digest is a content identifier, not a signature or proof of human approval. BugAtlas
cannot recover an unrelated original user message that is unavailable, verify consent, or
enforce an action performed by an external browser. Narrative restrictions remain stored;
restriction-like wording must be explicitly resolved by the caller and prohibitions must
also be represented structurally. Natural-language text is never parsed as executable
policy. Canonically equivalent allow/deny conflicts are rejected before any session is
persisted for new session creation and manifest-bearing imports. Legacy records with a
historical overlap remain readable; explicit denials continue to take precedence.

Valid broad discovery explicitly enables component discovery for one approved target:

```json
{
  "request": {
    "objective": "Discover features of a fictional catalog panel",
    "request_id": "catalog-discovery-1",
    "scope": {
      "environment": "fictional catalog fixture",
      "statement": "Explore authorized read operations in the catalog fixture.",
      "targets": [{
        "label": "Catalog panel",
        "components": ["product list"],
        "operations": ["read"],
        "discover_components": true
      }]
    }
  }
}
```

An observation may record a newly seen component when it uses this target and an already
authorized operation. It does not authorize executing a newly observed operation.
Narrow scopes default `discover_components` to false. New target/operation requests fail
with an actionable authorization error and require explicit scope authorization.

Invalid canonical allow/deny conflict; this request is rejected without a session:

```json
{
  "request": {
    "objective": "Inspect a fictional account panel",
    "request_id": "account-conflict-1",
    "scope": {
      "environment": "fictional account fixture",
      "statement": "Use the synthetic account fixture.",
      "targets": [{
        "label": "Account panel",
        "components": ["profile records"],
        "operations": ["Delete-profile"]
      }],
      "excluded_operations": ["delete profile"]
    }
  }
}
```

Restriction-like text without caller resolution is also rejected before persistence. For
example, “Do not delete profile records” stays preserved in the request but cannot serve as
an executable denial. Resolve it using a structured exclusion for the operation after
clarifying its meaning; never remove a restriction to bypass an error. Error categories
distinguish unknown target, unauthorized operation, prohibited operation, component outside
scope, ambiguity, conflicting permissions, and missing or altered provenance.

The existing observation and outcome contracts accept concise technical observations and sanitized evidence handles, but define no typed network-event record. Agents can include the authorized action, sanitized route/status or failure category, relevant response summary, console note, relative sequence, visible result and genuine evidence handle in ordinary observation/evidence text. Do not persist raw headers, cookies, tokens, personal information or full bodies. Unavailable capabilities remain unknown; there is no new session schema or MCP operation.

## IMP-032/034 exploration lifecycle

Session completion, investigation resolution, registered opportunity exhaustion,
incomplete functional discovery, remaining budget and actual termination are represented
separately in checkpoint lifecycle fields. An empty seed list or all-finished registered
investigations never means that application exploration is complete. Explicit termination
reasons identify authorized discovery, no registered actionable work, budget exhaustion,
authorization blocks, blocked investigations, diminishing returns, agent-selected
completion, or session cancellation. Session completion and session termination are
separate flags. Unknown browser telemetry remains unknown.

Discovery guidance is part of the existing adaptive workflow. It considers unobserved
authorized targets, incomplete relationships/questions, unregistered observed
functionality, deferred work and budget status. It proposes observation and mapping within
the recorded authorization; it cannot invent product behavior or authorize a new target
or operation. See the [lifecycle contract and validation](EXPLORATION_LIFECYCLE.md).

## Compact output and detail

The standard shortlist remains the compatibility default and includes stable candidate IDs, state, objective, applicability, prerequisites, complete suggested procedure, up to eight variation examples, expected relationship, oracle, uncertainty and estimated effort. Normal agent Skills now request `response_profile: "compact"` for shortlist decisions. Compact results retain session revision/state, the exact current authorization digest and scope (including exclusions), condition discovery eligibility, stable candidate ID and origin, lifecycle/outcome eligibility, exact oracle provenance, decision summary, prerequisites and uncertainty. They declare omitted procedure, variation examples, expected-relationship narrative, effort and ranking rationale. `variation_count` remains visible. Retrieve a selected candidate by its current ID to obtain full detail; explicit detail requests always return full detail. Standard is still the default for existing callers. Report and unresolved pagination returns explicit continuation flags. Do not describe a page as complete while its continuation flag is true.

Historical Phase 09.4.6.3 planner output had a median serialized response of 16,526 bytes. In the STDIO lifecycle regression, the default shortlist response was 3,124 bytes and the full detail response was 2,714 bytes. The default shortlist was 81.1% smaller than that earlier median. These are serialized JSON byte counts, not tokenizer measurements; the payload contents differ.

## Scripted STDIO measurement

The integration tests run an official MCP Python SDK client over real child-process STDIO and temporary SQLite stores. One recovery scenario covers a compact shortlist, candidate detail, restart recovery, out-of-scope rejection, stale revision, atomic rollback, idempotent replay, mixed passed/blocked outcomes and acknowledged finalization. A separate matched fictional eight-investigation workflow records 16 observations and eight relationships, submits eight outcomes (seven passed and one inconclusive) with evidence, variations and effort, and finalizes with a consistent checkpoint. Its low-level comparison progressively submits eight authorized opportunity surfaces, reads a checkpoint, registers and starts each investigation, records each result separately, then checkpoints, completes and reads a detailed report. Tool discovery and handshake are excluded from call counts.

| Measurement | Result |
| --- | ---: |
| Matched eight-investigation workflow | High-level | Low-level |
| --- | ---: | ---: |
| MCP calls | 4 | 38 |
| Separate administrative calls | 0 | 6, plus 24 per-investigation register/start/result calls |
| Rejected requests | 0 | 0 |
| Serialized request argument bytes | 8,743 | 11,760 |
| Serialized response content bytes | 18,311 | 49,427 |
| Summed tool-call latency (single local run) | 375 ms | 983 ms |
| Persisted investigations and evidence references | 8 | 8 |
| Outcome mix | 7 passed, 1 inconclusive | 7 passed, 1 inconclusive |
| Coverage/checkpoint | Evaluation counts plus explicit gaps equal eight scoped opportunities; final checkpoint revision matches completion | Detailed report contains all eight results at its completion revision |

The high-level flow used 89.5% fewer calls and serialized 62.9% fewer response bytes. Latency is one local sample and is not a performance guarantee. The low-level session MCP contract does not expose structured observation/relationship writes, so its comparison submits opportunity context rather than the high-level flow's full 16 observations and eight relationships. That favors the low-level request byte count and means these are equivalent investigation counts and outcomes, not identical observation payloads. The high-level result remains richer.

Reproduce with:

```sh
UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -s -q tests/integration/test_exploration_workflow_stdio.py
```

The separate recovery scenario measured 12 calls including three deliberate rejections (out-of-scope observation, stale revision and invalid outcome batch), 6,864 request argument bytes and 16,324 response content bytes. Its default shortlist was 3,124 bytes and candidate detail was 2,714 bytes. The eight-investigation comparison and this recovery scenario are scripted fixtures, not autonomous-agent behavior. The older pilot's 70-call observation remains historical and is not compared directly. No tokenizer was used, and no token savings or defect-detection improvement is claimed.

## IMP-041 paired response profile evaluation

Before and after measurements use the same fictional official-SDK STDIO fixtures,
temporary SQLite, compact UTF-8 JSON serializer and independent physical-call counter.
The preserved pre-change capture and post-change result are in
[`phase-09-4-10-8-before.json`](../evaluation/response-efficiency/phase-09-4-10-8-before.json)
and [`phase-09-4-10-8-after.json`](../evaluation/response-efficiency/phase-09-4-10-8-after.json).
Successful result bytes count SDK `structuredContent`; the SDK-side rejected result
sizes are unavailable and are not summed as zero.

| Equivalent journey | Calls before/after | Request bytes before/after | Structured result bytes before/after | Combined measured bytes before/after | Additional detail calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Planner recovery, outcome batch and completion | 24 / 24 | 10,005 / 10,063 | 78,280 / 77,768 | 88,285 / 87,831 (−454; −0.51%) | 1 / 1 |
| Recommend, detail and registration | 5 / 5 | 1,595 / 1,657 | 15,900 / 15,780 | 17,495 / 17,437 (−58; −0.33%) | 1 / 1 |

On the 24-call journey, the measured shortlist fell from 6,427 to 5,910 bytes (−517;
−8.04%); selected full detail is 3,720 bytes after the additive metadata change
(3,726 B before). Both include the complete candidate. Call, accepted/rejected and
recovery counts remained 24, 17/7 and 3. No low-level fallbacks were added. The
five-call journey also saves a small net amount after request-profile overhead. The
13-call spontaneous registration fixture has no shortlist-detail payload to compact;
its registration, stable investigation ID, evidence, finding and final report remain
covered by the official-STDIO regression.

The four public input schemas grow from 33,649 to 33,944 bytes (+295; +0.88%); only
`explore_next` changes. The standard output remains the default and keeps its legacy
shape. Full detail is returned for explicit candidate-detail calls. Finalization was
left complete because its authorization, lifecycle, gap, finding, telemetry and
recovery context overlap in ways that are not safe to remove. These are scripted
journey measurements, not autonomous-agent effectiveness, tokens, provider cost or
actual model-context consumption.

## Compatibility and limits

The four tools are additive; the existing catalog, retrieval, hypothesis and low-level session MCP tools and schemas remain available. Low-level session tools remain useful for explicit manual registration, custom context replacement, individual findings, transfer and detailed analysis. Candidate registration is intentionally conservative: an ambiguous candidate remains a suggestion until observations establish an authorized surface. Agent-defined investigations can be reported by their stable session investigation ID after registration through the existing tool. A passed representative never marks unexecuted variations as passed.

The additive output fields `lifecycle`, `outcome_eligible`, `oracle_source`, and
`detail_oracle_source` preserve existing candidate IDs and outcome inputs. The start
schema adds conditional constraints/examples while retaining the existing `{request: ...}`
envelope. Existing literal oracle checks, authorization manifests and historical session
compatibility are unchanged. `canonical_evidence_handle` is an additive local helper; no
browser connection, filesystem access or persisted path mapping is added.

`explore_next` now applies the adaptive ranking described in [the planner contract](HYPOTHESIS_PLANNER.md#adaptive-planning-and-recorded-variation-outcomes-phase-09465), using persisted outcomes and variation lineage without adding a public tool. Default shortlist size remains three; explicit larger limits are honored up to 20. Selection reasons are included per candidate. Coverage remains available from the existing coverage tool with additive independent dimensions and explicit unknown areas.

The workflow does not execute browser steps or claim direct visibility into Playwright interactions. Runtime observations are agent reported and count against the same browser-call budget as other inspection calls. Generated investigations retain bounded variation IDs and relationship links in their existing persisted records. Outcome writes continue to be transactional and idempotent. The fictional development and held-out comparisons are documented in [evaluation notes](../evaluation/adaptive/README.md); they do not show real-world defect discovery improvement.

## `explore_next` invocation semantics (IMP-038)

The tool remains annotated as write-capable. Its compatible default,
`register_candidates: true`, may register and start ready candidates tied to already
authorized opportunities even when `observations` is omitted or null. Set it to `false`
for recommendations or candidate detail without investigation registration. A detail
request never registers candidates.

Omitted observations and explicit `null` both skip observation persistence. An empty
batch is invalid. A non-null batch must contain 1–30 observations and requires both
`expected_revision` and `request_id`; the ID is reserved for observation-write replay and
is rejected when no non-null batch is supplied. If present without a batch,
`expected_revision` is checked before planning. Omitting it keeps existing automatic
registration calls valid. `focus` changes planning; `remaining_budget` defaults to three
and applies to a shortlist, not a single detail request.

Use a candidate ID returned by the current session. Request details in a later call and
omit `remaining_budget`; do not combine detail with an observation batch. This avoids
committing observations and then failing because a requested detail is no longer
available. Diagnostics distinguish malformed, unknown, obsolete and currently
unavailable candidates when that distinction is supported by session state. An
investigation ID appears only for a persisted investigation, and outcome eligibility is
true only while that investigation is in progress.

Observed, stated-requirement, hypothesis and unknown relationships require observation
references. Keys refer only to the submitted batch; use stable same-session IDs for
earlier observations. An uncited inferred relationship requires explicit confidence and
remains an inference. Invalid references are checked before writing where possible and
are revalidated inside the session transaction.

Observation storage and planning/registration are separate operations. If a later step
fails after the batch committed, the diagnostic states the observation commit revision
and latest session revision available. Continue without observations at that latest
revision; if it has advanced again, refresh and retry with the current revision. Exact
batch retries keep the same request ID and consult the receipt ledger before revision
validity, so an uncertain write cannot be duplicated.

## Phase 09.7 session contract

For a narrowly authorized read-only target, use an explicit statement, such as
`Read-only.`, with operations from `read`, `search`, `filter`, `sort`, `navigate`
and `refresh`. Other operation sets require an explicit charter describing the
authorized work. Use `excluded_targets`, `excluded_operations` or
`excluded_conditions` for prohibitions. Unresolved restrictions require operator
clarification. A valid minimum initialization is published in the tool schema.

Use `explore_next` with `response_profile: "compact"` to get candidate IDs,
pattern and rule IDs, applicability, and the current revision. Retrieve the
chosen procedure with `detail_candidate_id`. A candidate without `rule_id` and
with `pattern_ids` is a direct pattern recommendation. Related heuristic
guidance appears in detail. Supply `known_candidate_ids` to omit current work
from one shortlist. An empty shortlist can include `planning_diagnostics` and
bounded `discovery_guidance`.

An outcome references one in-progress `investigation_id`, its eligible
`candidate_id`, or a `completed_discovery`. The latter reuses the spontaneous
discovery evidence fields, omitting target coordinates because the server
derives them from same-session saved observations. Include only work already
executed, with its variation, observations and sanitized saved evidence. Mix
report variants in one batch when appropriate. For `inconclusive`, omit
`finding` and explain the uncertainty in `observations`. Record a finding
for a suspected or confirmed defect according to the existing oracle and
evidence requirements.

Application inventory and stated requirements establish identified functionality.
Only actual interaction provenance counts toward observed coverage. Finished
investigations, executed variations and classified results retain their own
accounting. The denominator represents known scoped opportunities and the total
application surface is unknown.
