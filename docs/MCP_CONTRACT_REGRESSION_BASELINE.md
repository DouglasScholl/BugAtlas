# MCP contract regression baseline — Phase 09.4.8.1

## Purpose and provenance

This is a reproducible **pre-correction characterization**, not a desired contract.
It carries forward the synthetic findings in [MCP_CONTRACT_AUDIT.md](MCP_CONTRACT_AUDIT.md).
The first five sections pin the pre-correction control; its runtime revision, SDK,
fictional request configuration, and pilot protocol remain unchanged for equivalent
comparisons. The IMP-031 rows below record Phase 09.4.8.2 corrected behavior. No real
session database was read or changed.

| Baseline item | Pinned value |
| --- | --- |
| Fetched `origin/main` | `658cb20f2dc91f558ab9585a2320aa9335f23722` (PR #29 merge) |
| Audit runtime under test | `55663980ef73ed18c4138770c354536d9747b00d` (PR #28 merge; PR #29 changes are documentation only) |
| Skills | No numeric version; six-skill content revision `059c021` (IMP-028); combined PR head `2ad7276` |
| Knowledge catalog | Taxonomy/content `1.0.0`; RECOV-009, RECOV-010 and HEUR-026 each `1.0.0`, introduced at `7a426df` |
| Official MCP client | Locked Python SDK `mcp==1.30.0` |
| Runtime | Linux, CPython 3.12.14 (as recorded by the audit) |
| Persistence | Per-test temporary SQLite index/session files only |
| Existing third-pilot protocol | `docs/THIRD_PILOT.md`, SHA-256 `09fd882c41d317ead85bf6453a3f4d7f2cffd5edc875fd23a10545a46ba4b1c4` (unchanged) |

Rebuild and validate from a checkout of this revision with:

```sh
uv sync --locked
UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -q tests/integration/test_contract_regression_baseline_stdio.py tests/integration/test_exploration_workflow_stdio.py
```

The fixture processes use the installed `bugatlas mcp serve --transport stdio` executable,
`ClientSession` from the official SDK, and temporary SQLite paths. The suite does not use a
browser, an agent host, Almost Works materials, a user session store, or the official benchmark.
The existing pilot protocol and configuration are left byte-for-byte unchanged.

## Verified current behavior and future acceptance

All cases below are fictional. A pending criterion describes a later corrective phase; it is
not asserted as current behavior. Evidence of unchanged state is required for rejected writes.

| Case and improvement | Current server behavior and advertised contract | Rejection state evidence | Future acceptance criteria | Security / compatibility implications |
| --- | --- | --- | --- | --- |
| High-level label vs low-level target ID — IMP-029 | `start_exploration` accepts human `label` and canonicalizes an internal ID. Low-level `Target.id` requires `^[a-z][a-z0-9_]{0,63}$`; labels, hyphenated values, UUIDs and URLs are not equivalent IDs. | Existing low-level validation and workflow tests; rejected writes validate before creation. | Descriptions distinguish labels from internal IDs; high and low level variants have examples and clear errors. | Additive description/schema guidance; never reinterpret persisted IDs. |
| Conditional start/resume fields — IMP-029 / IMP-035 | Runtime requires objective, explicit scope and request ID for start, and only mode + session ID for resume. The IMP-035 schema is a flat typed request with field descriptions and examples; it intentionally leaves cross-field mode validation to the server. | The current STDIO characterization asserts schema-valid incomplete start and contradictory resume requests are rejected before state changes; it also checks the legacy omitted-mode start. | Keep examples explicit, runtime diagnostics actionable, authorization fail-closed and unknown fields rejected. | Preserve `{request: ...}` and all previously valid start/resume payloads; do not weaken authoritative runtime checks. |
| Sanitized URL/text — IMP-030 | Schema permits ordinary bounded strings, but `Text`/`Label` runtime validators reject URLs (`://`), credentials, controls and line breaks. | Audit synthetic rejected writes occur before persistence; no raw sensitive input should appear in diagnostics. | Public constraints or safe descriptions explain rejected text; diagnostics identify field/rule without echoing secrets. | Keep sanitization; do not weaken input security to match an incomplete schema. |
| Evidence handles with dots, slashes, length — IMP-030 | `Evidence.reference` is 1–80 chars matching `^[A-Za-z0-9][A-Za-z0-9_-]*$`; schema/diagnostic currently gives a generic string expectation. | Audit observed session revision unchanged at 4 after `.playwright-mcp/page-1`; `page_1` then succeeded. | Advertise regex and bounds; actionable path and a safe handle example; rejected outcome has no receipt/state change. | Retain opaque sanitized handles; additive diagnostics only. |
| Candidate without persisted investigation — IMP-030 | Syntactically valid candidate ID can be rejected as `investigation_not_found` unless linked investigation is persisted in this session. | Audit observed revision 4 and no receipt after rejection. | Candidate readiness and registration prerequisites are explicit; usable candidate can be registered or recovery steps identify the right persisted investigation. | Do not treat planner visibility as durable authorization or investigation. |
| Literal `oracle_source` — IMP-030 | A confirmed outcome's finding must repeat the recorded oracle source exactly; paraphrase passes the input schema but fails service validation. | Audit observed revision 5 unchanged after paraphrase; exact saved source succeeded at revision 6. | Explain retrieval/copy path and literal comparison before write; preserve provenance check. | Keep source binding strict; avoid semantic guessing. |
| Cross-batch relationships — IMP-034 | `observation_keys` resolve only within the current submitted batch. `observation_ids` can refer to saved observations in the session, but high-level responses return counts rather than a discoverable ID catalog. | Rejected unknown IDs/keys must leave revision and relationship count unchanged. | Public workflow exposes safe stable IDs or an equivalent lookup and clearly demonstrates linking a later observation to an earlier batch. | Additive response/data support; preserve session ownership checks and reject foreign IDs. |
| Free-form facts vs canonical taxonomy — IMP-029/030 | Context `facts` and hypothesis facts are maps of canonical `Fact` keys to enumerated `Origin` values. Free-form facts are rejected; descriptive prose belongs in summary/questions/observations. | Existing model validation prevents write; characterization verifies no revision increase for invalid taxonomy. | Descriptions point free-form notes to text fields and enumerate accepted taxonomy; recovery is clear. | Keep canonical taxonomy for machine-readable facts; do not silently coerce arbitrary keys. |
| Unknown target/component/operation — IMP-031/034 | Structured session allowlist is enforced. Unknown or out-of-scope observation references fail with `out_of_scope`; unknown functionality is not automatically added. | Audit and existing scope tests inspect revision after rejection; no write is accepted. | Remain fail-closed; distinguish already authorized discovery from genuinely new scope and provide explicit approval path. | No automatic authorization expansion. |
| Contradictory structured permission and narrative prohibition — IMP-031 | Pre-correction control: narrative restrictions were stored but not semantically enforced. Structured allowed operation could remain permitted despite prose such as “do not delete profile records”. | The pre-correction fixture and source revision are retained above; current official-SDK STDIO regression asserts a rejected request leaves the store empty. | Canonically conflicting structured allow/deny entries fail before persistence. Restriction-like prose requires an explicit caller resolution and structured prohibitions where applicable. | Natural language is never executed as policy. Resolution records the caller's interpretation; it is not proof of human approval. |
| Authorization provenance, recovery and handoff — IMP-031 | Pre-correction headers had no authorization provenance field; checkpoints and exports carried scope but no integrity identifier. | Current session tests verify stable manifest digest through context mutation, checkpoint, export/import, and restart; altered exports and mismatched linked-resume digests are rejected. Legacy imports remain explicitly without a manifest. | New records carry versioned request-recorded manifests; linked resume can compare the expected digest; missing or altered manifests require recovery of the original record. | A digest identifies represented content and is not a signature or proof of human consent. Unlinked sessions cannot be compared to an unavailable original user message. |
| Discovery inside approved scope — IMP-031 | Pre-correction discovery rejected every component not already listed. | Official-SDK STDIO records a newly observed component when target-specific component discovery is explicitly enabled, then rejects a new operation and target without changing revision. | Explicit discovery flag allows recording newly observed components only under an existing target and its authorized operations. | Recording an observation does not authorize executing an operation. Narrow scopes keep their prior meaning; no target or operation wildcard is introduced. |
| Stop with no actionable registered surface — IMP-032/034 | **Historical pre-fix:** checkpoint could recommend `stop` when no actionable opportunity was registered, even if the product might have unknown functionality. | Synthetic audit had zero registered opportunities; the recommendation did not prove product exploration was complete. | **Corrected in Phase 09.4.8.4:** lifecycle reports session status, investigation resolution, registered-opportunity exhaustion, discovery state, remaining budget, uncertainty, known gaps, and explicit termination reason independently. Product exploration is never inferred complete. | Additive fields/text; existing status and denominator meanings remain readable. |
| Interactions vs browser calls — IMP-033 | Investigation `interactions` are values reported by the agent. BugAtlas does not observe Playwright calls. Reported pilot totals (about 23 vs 47) cannot be reconciled. | Existing pilot values remain independently reported. New BugAtlas call events are server-observed; there is still no browser observation. | Report browser calls, BugAtlas MCP calls and per-investigation interactions separately, with provenance and measured/unavailable/not-applicable status. | Preserve historical values as agent-reported; missing telemetry is not zero. IMP-033 adds only local server dispatch telemetry and explicit external measurement reports. |
| `explore_next` omitted or null observations — unresolved | On the IMP-034 baseline revision, the schema accepted omission and `null`; the pilot rejection remained unexplained. | The original baseline test made both calls with `register_candidates: false` and confirmed no observation write or revision change. | Preserve the omission/null behavior; document that the legacy registration default can still mutate investigations. Keep the historical pilot uncertainty. | No historical cause is inferred; see the IMP-038 follow-up below. |

## IMP-035 — MCP client-compatible initialization contract

The pre-change server state is pinned at `origin/main` `84b4c6b`; the reproducible
synthetic capture is
[`phase-09-4-10-2-before.json`](../evaluation/mcp-contract-schemas/phase-09-4-10-2-before.json).
The capture script records the SDK-published four high-level tool records and metrics
for the full tool inventory. Both captures use locked official Python SDK `mcp==1.30.0`
on Linux CPython 3.12.14 through `ClientSession.list_tools`. Capture another revision
to a separate path with:

```sh
UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked python scripts/capture-mcp-contract-schema.py --output /tmp/mcp-contract-current.json
```

The script serializes each input schema as UTF-8 compact JSON with
`ensure_ascii=false` and separators `(',', ':')`. It records the full SDK-published
tools list plus serialized sizes, nested `$defs`, reference depth, conditional
constructs, required/optional fields, and duplicate descriptions/patterns. All SQLite
files are created in a temporary directory and removed. No pilot database is opened.

At the pre-change revision, the high-level schemas measured 29,845 bytes for
`start_exploration` (11 definitions, reference depth 5, with `allOf=1`, `if=2`,
`then=2`, `not=38` and `anyOf=33`); `explore_next` 18,501 bytes; `record_outcomes`
15,555 bytes; and `finish_exploration` 1,635 bytes. The start schema repeated the
sanitization pattern 35 times and several field descriptions up to 20 times. The
authoritative Pydantic validators already required distinct fields for start and
resume, so publication and runtime did not disagree on accepted requests; the
conditional schema was verbose, but the specific Codex representation cause remains
unconfirmed.

Alternatives considered:

1. Keep `allOf` with `if`/`then`/`not`: preserves machine-visible cross-field rules,
   but retains the large conditional schema implicated as a usability hypothesis.
2. Use a discriminated union of separate start/resume models: makes each mode's
   required fields explicit, but adds a union/discriminator schema shape and risks
   changing the previously valid omitted-`mode` start representation.
3. Add separate start and resume public tools: creates a simpler contract per tool,
   but adds public MCP methods and duplicates workflow discoverability without
   evidence that one compact typed request cannot work.
4. Keep one typed request object and make the flat schema descriptive, with
   authoritative mode-specific checks at runtime: selected. This preserves the
   envelope, mode default, typed fields, extra-field rejection, and all runtime
   authorization checks while removing conditional composition from initialization.

The flat input schema is intentionally permissive about cross-field combinations: a
JSON Schema validator alone will accept an incomplete start or start-only fields on a
resume. Field descriptions, tool guidance and examples show the mode contract; the
server rejects missing start fields, start fields on resume, unknown fields, ambiguous
or conflicting authorization, and unsafe text before persistence. Hosts must still
call the server and handle its safe validation diagnostics. This is an explicit
schema/runtime distinction, not a runtime validation change.

The identical SDK capture and UTF-8 compact JSON serialization measured these results:

| High-level tool | Before | After | Change | Required / optional field counts before → after | `$defs` before → after | Reference depth before → after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `start_exploration` | 29,845 B | 14,116 B | −52.7% | 17 / 51 → 15 / 51 | 11 → 14 | 5 → 6 |
| `explore_next` | 18,501 B | 9,900 B | −46.5% | 8 / 36 → 8 / 36 | 7 → 10 | 5 → 6 |
| `record_outcomes` | 15,555 B | 5,314 B | −65.8% | 14 / 23 → 14 / 23 | 4 → 5 | 4 → 5 |
| `finish_exploration` | 1,635 B | 1,646 B | +11 B | 4 / 5 → 4 / 5 | 1 → 2 | 1 → 2 |
| **Total** | **65,536 B** | **30,976 B** | **−52.7%** | — | — | — |

Required/optional counts sum direct field membership across object properties and
definitions. Mode-dependent requirements are reported separately because they are
cross-field runtime rules.

On `start_exploration`, the mode-specific JSON Schema constructs changed from
`allOf=1`, `if=2`, `then=2` to zero; nested `anyOf` changed 33 → 32. The sanitization
`not` pattern is still present, but is now referenced through typed reusable
`Text`, `Label` and `Term` definitions: its repeated placements fell 35 → 7, and
the most repeated description count fell 20 → 4. Definitions and reference depth
increased by one to share those rules. `finish_exploration` has one text field and
therefore gains 11 bytes from the added reference; the other three payloads shrink
substantially. Both full SDK snapshots preserve each tool's published schema and are
stored beside this report.

The complete initialization matrix, sanitizer, authorization and idempotency
regressions run over real MCP STDIO with temporary stores. The original Codex tool
representation and historical initialization arguments remain unavailable; these
measurements do not confirm that Codex caused the pilot failures or establish
autonomous initialization reliability. See
`test_start_schema_is_flat_and_runtime_preserves_start_resume_rules` and the
[MCP examples](MCP.md#initialization-examples). The decision is recorded in
[ADR 0026](decisions/0026-compact-mcp-initialization-schemas.md).

## IMP-036 — Authorized condition discovery schema measurement

The capture method and serializer above were reused without modification on Linux,
CPython 3.12.14, and official Python MCP SDK `mcp==1.30.0`, through
`ClientSession.list_tools`. Temporary index, session, and telemetry SQLite files were
created and removed by the capture script. The complete capture is
[`phase-09-4-10-3-after.json`](../evaluation/mcp-contract-schemas/phase-09-4-10-3-after.json).

| High-level input schema | IMP-035 after | IMP-036 after | Change |
| --- | ---: | ---: | ---: |
| `start_exploration` | 14,116 B | 14,203 B | +87 B |
| `explore_next` | 9,900 B | 9,900 B | 0 B |
| `record_outcomes` | 5,314 B | 5,314 B | 0 B |
| `finish_exploration` | 1,646 B | 1,646 B | 0 B |
| **Total** | **30,976 B** | **31,063 B** | **+87 B (+0.28%)** |

Against the pre-IMP-035 total of 65,536 bytes, the new total remains 52.6% smaller.
The 87-byte increase is the optional per-target policy and its concise description; no
workflow tool was added. The complete SDK capture also records the additive structured
`authorization_diagnostic` output shape. These are serialized JSON bytes, not tokens or
wire size.

The policy and opportunity diagnostics are covered by real-STDIO schema validation and
fictional temporary-SQLite regressions. This does not verify the actual Codex client's
representation.

### IMP-031 corrected acceptance checklist

- Explicit canonical allow/deny conflicts fail closed before persistence.
- New headers carry a versioned content digest and request-recorded provenance label; context writes cannot change it.
- Checkpoint, restart, export and import retain the manifest; linked resume compares a supplied digest. Altered content is rejected, while a legacy export without a manifest remains identifiable.
- Historical allow/deny overlaps remain readable with explicit denials taking precedence; new sessions and manifest-bearing imports reject overlaps before persistence.
- Discovery is separately opted into per target and permits observations of new components only when the operation remains authorized.
- New targets and operations remain rejected. Actual scope expansion requires an explicit replacement authorization request by the operator; no automatic widening occurs.
- Restriction-like text is retained and requires explicit caller resolution; BugAtlas does not interpret sentences as executable policy or verify who supplied them.

## Agent-facing scripted journey and measurements

`tests/integration/test_exploration_workflow_stdio.py::test_complete_workflow_survives_restart_and_batch_retry`
is a **scripted contract fixture**, not an agent trial. It uses a fictional helpdesk ticket editor,
starts with incomplete functional context, uses the human label “Ticket editor”, records observations,
generates and registers a ready candidate, rejects a stale/revision-conflict request, recovers, records
batched outcomes, and completes with unresolved work acknowledged. Its observed fixture counters are:

| Measurement | Scripted value |
| --- | ---: |
| BugAtlas MCP calls | 24 |
| Rejected calls | 7 |
| Recovery calls after rejection | 3 (corrected outcome batch, corrected batch after revision/atomic rejections, unresolved-gap acknowledgment) |
| Request payload bytes | 9,946 |
| Response payload bytes | 66,194 |
| Default shortlist response bytes | 5,657 (limit 16,526) |
| Candidate-detail response bytes | 3,308 (limit 16,526) |
| Registered candidates | 3 |
| Scripted MCP-call latency sum | 1,369.45 ms (environment-specific; not an agent-performance measure) |
| Investigation interactions | 12 agent-reported total (4 for each of 3 outcomes) |
| Browser calls | 0; no browser was run |

The test prints exact call/rejection and request/response byte totals when run; recovery calls are
counted from its explicit sequence of corrected requests. Totals above came from one local run.
Do not treat scripted counters, fictional
outcomes or payload size as autonomous agent performance, token savings, usability evidence, or bug
discovery effectiveness. The separate cross-domain scripted fixture is likewise not an agent trial.
The 12 investigation interactions are explicitly separate from the 0 browser calls and 24 MCP calls.

### Phase 09.4.8.3 measurement update

Reproduced the same official-SDK scripted journey after adding candidate lifecycle and
oracle-source fields. This is an equivalent workload, not an agent trial:

| Measurement | Phase 09.4.8.1 baseline | Phase 09.4.8.3 | Change |
| --- | ---: | ---: | ---: |
| BugAtlas MCP calls | 24 | 24 | 0 |
| Total rejected calls | 7 | 7 | 0 |
| Intentional negative tests | Not split out | 7 | Recorded separately |
| Unexpected rejections | Not split out | 0 | Recorded separately |
| Recovery attempts | 3 | 3 | 0 |
| Serialized request argument bytes | 9,946 | 10,005 | +59 (+0.6%) |
| Serialized response content bytes | 66,194 | 69,437 | +3,243 (+4.9%) |
| Default shortlist response bytes | 5,657 | 6,063 | +406 (+7.2%) |
| Candidate detail response bytes | 3,308 | 3,336 | +28 (+0.8%) |

Updated command: `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -s -q tests/integration/test_exploration_workflow_stdio.py::test_complete_workflow_survives_restart_and_batch_retry`.
The current instrumentation separately counts all tool calls, intentional negative tests,
unexpected rejections, three defined recovery attempts (state refresh, corrected outcome,
unresolved-work acknowledgment) and serialized payload bytes. Browser calls were 0/not
run. These are fixture counters and payload measurements, not agent performance, UX proof,
or token savings.

## Test-to-improvement map

| Test / artifact | Characterizes |
| --- | --- |
| `test_contract_regression_baseline_stdio.py::test_start_schema_documents_conditional_fields_and_minimal_resume` | IMP-029 schema-visible conditional start/resume, minimal initialization, valid resume and no-store invalid start |
| `test_contract_regression_baseline_stdio.py::test_low_level_ids_are_canonical_while_workflow_uses_labels` | IMP-029 low-level `Key` versus high-level human label; invalid ID leaves the session store empty |
| `test_contract_regression_baseline_stdio.py::test_explore_next_omitted_and_null_observations_are_accepted` | Unresolved omitted/null pilot finding over real STDIO |
| `test_contract_regression_baseline_stdio.py::test_sanitized_scope_statement_constraints_are_public_and_rejected_prewrite` | IMP-030 sanitized URL is excluded by the advertised schema and rejected before writes; corrected safe request succeeds |
| `test_contract_regression_baseline_stdio.py::test_authorization_conflicts_ambiguity_and_scoped_discovery` | IMP-031 conflicting/ambiguous authorization rejection, empty-store assertions, request-digest recovery, protected context updates, permitted scoped discovery, and rejected target/operation expansion |
| `test_sessions.py::test_authorization_manifest_survives_export_and_rejects_altered_or_legacy_scope` | Manifest stability through context updates and checkpoint, export/import integrity, altered export rejection, and legacy activation blocking |
| `test_sessions.py::test_scope_conflicts_reject_new_records_but_preserve_legacy_reads` | New writes and manifest imports reject conflicts; historical overlap loads/export and keeps denial precedence |
| `test_contract_regression_baseline_stdio.py::test_context_facts_reject_free_form_keys_without_revision_change` | IMP-029 canonical fact taxonomy rejects free-form keys without a write |
| `test_contract_regression_baseline_stdio.py::test_cross_batch_observation_ids_are_discoverable_and_session_bound` | IMP-034 prior-batch IDs are returned and accepted in a later relationship; invalid and foreign IDs fail without a revision change; batch-local keys remain local |
| `test_contract_regression_baseline_stdio.py::test_checkpoint_recommends_discovery_when_registered_opportunities_are_empty` | IMP-032/034 zero registered opportunities produce bounded discovery guidance, explicit unknown budget/telemetry and acknowledged early completion |
| `test_sessions.py::test_completed_registered_work_keeps_authorized_discovery_open` | IMP-032/034 all registered investigations can resolve while authorized discovery remains open |
| `test_contract_regression_baseline_stdio.py::test_confirmed_finding_requires_literal_recorded_oracle_source` | IMP-030 paraphrased `oracle_source` is rejected without a write; copying the persisted source succeeds |
| `test_exploration_workflow_stdio.py::test_complete_workflow_survives_restart_and_batch_retry` | IMP-030 candidate lifecycle and eligibility, exact oracle-source retrieval, evidence path redaction, atomic batch/retry and call/payload metrics |
| `test_exploration_workflow_stdio.py` | IMP-029 workflow labels/normalization, IMP-030 recovery and batch candidate lifecycle, IMP-032 unresolved finish, call and payload instrumentation |
| `test_session_stdio_regression.py`, `test_session_mcp.py`, `test_sessions.py` | Low-level identifiers, structured scope enforcement, evidence/outcome/finding/session persistence and domain validation |
| Existing service/integration tests and audit record | IMP-033 interactions are agent-reported rather than browser-call telemetry |
| IMP-033 official-SDK STDIO regression — `tests/integration/test_telemetry_stdio.py` | Physical call rows include accepted, validation-rejected, domain-rejected and unattributed requests; successful session association survives process restart; nonexistent session IDs remain unattributed; raw fixture strings are absent from telemetry tables; checkpoint summary is compact and excludes its in-flight request. |
| IMP-033 store regression — `tests/unit/test_telemetry.py` | Explicit host-reported zero differs from unavailable token values; invalid external measurement is rejected; event retention is bounded; safe metadata helpers and degraded initialization are covered. |
| Pending future acceptance | Independent review and delivery checks remain pending under the temporary CI policy. IMP-031 provenance/approval limits remain documented. IMP-033 still cannot observe host failures before dispatch, browser tools, reasoning, or model-token meters. |

The audit's one-off temporary repro scripts were not carried forward. The maintained SDK/STDIO suite
now reproduces the principal input, state and recovery limitations with durable fictional cases;
service-level oracle and termination findings remain mapped to existing integration coverage.
Authorization provenance across future recovery/handoff and explicit approval for expanded scope are
future acceptance requirements, not current capabilities or passing tests. Future fixes must update
these characterizations and add acceptance tests without weakening assertions.

## Phase 09.4.8.3 before/after contract map

| Finding | Verified before | Corrected contract | Regression evidence |
| --- | --- | --- | --- |
| IMP-029 start/resume | Schema allowed `{"request":{"mode":"start"}}`, then runtime rejected it. | Schema expresses conditional start requirements and resume-only fields and contains minimal examples. Incomplete initial product context is allowed. | `test_start_schema_documents_conditional_fields_and_minimal_resume`; official SDK over STDIO and temporary SQLite. |
| IMP-029 target identity | Low-level `Target.id` accepted only canonical snake-case IDs; high-level workflow accepted labels. | Descriptions and Skills distinguish readable high-level labels from canonical low-level IDs. Callers need no internal ID at start. | `test_low_level_ids_are_canonical_while_workflow_uses_labels`; schema path/pattern/redaction assertions. |
| IMP-030 constraints | Evidence regex, string lengths and sanitization were missing from useful diagnostics; cross-field failures were generic. | Descriptions expose sanitized text rules; schemas retain regex, enum, length and collection constraints. Diagnostics identify safe paths, expected constraints and known cross-field recovery. | Baseline STDIO rejections and `test_complete_workflow_survives_restart_and_batch_retry`; rejected values are not echoed. |
| IMP-030 state/error categories | Generic errors obscured the recovery category; some paths claimed no state change without proof. | Only pre-execution schema failures report `state_changed: false`. Domain, authorization and revision codes remain distinct; runtime errors omit the flag unless no-write behavior is established. | STDIO validation, atomic outcome and revision-conflict regressions. |
| IMP-030 evidence | Playwright paths did not fit `EvidenceID`; there was no deterministic mapping. | `canonical_evidence_handle(session_id, locator)` hashes the exact locator string with full SHA-256 scoped to the session. It does not rewrite or resolve files or persist paths. | `test_playwright_evidence_handles_are_deterministic_and_session_scoped`; malformed handle and redaction cases. |
| IMP-030 candidate eligibility | A planner ID could be mistaken for a persisted investigation. | Candidate response marks lifecycle and `outcome_eligible`; eligible records include their persisted investigation ID. Registration/recovery steps are explicit. | `test_complete_workflow_survives_restart_and_batch_retry`, including unregistered and eligible candidates. |
| IMP-030 oracle provenance | Confirmed finding required an exact source string that was difficult to recover from high-level outputs. | Candidate/detail outputs return the exact saved `oracle_source`; literal provenance binding remains unchanged. | `test_confirmed_finding_requires_literal_recorded_oracle_source` and high-level detail assertions. |
| Context/taxonomy | Free-form fact keys were rejected without enough direction about where descriptive notes belong. | Schema descriptions distinguish prose from enumerated canonical fact keys/origins; aliases are deterministic where defined, arbitrary facts are not silently coerced. | `test_context_facts_reject_free_form_keys_without_revision_change` and schema-backed STDIO workflow tests. |

The reported omitted/null `explore_next.observations` failure remains unresolved. Tests still
assert both forms are accepted. No root cause is inferred. The high-level journey and scripted
call/payload values remain fixture measurements, not autonomous-agent performance or token
savings. Phase 09.4.8.4 lifecycle recommendation and response-size measurements are recorded in
[the exploration lifecycle scripted evaluation](EXPLORATION_LIFECYCLE_EVALUATION.md).

## Remaining uncertainties and exclusions

- Original pilot requests, exact host SDK version and per-call traces remain unavailable. No reproduced
  payload is represented as an original pilot request.
- The reported `explore_next` rejection has no current server reproduction with omitted or null
  observations; host, version, envelope and request differences remain unknown.
- Candidate persistence, exact oracle source, rejection counts and interaction totals from the pilot
  cannot be mapped to individual calls.
- No browser calls or real agent trials were run. No Almost Works source, data, challenge, solution or
  ground truth was accessed; no official benchmark ran; no UI or runtime fix was made.
- Hosted checks and independent review are pending for this branch until a PR is opened. Merge remains
  gated on required checks and independent review.

## IMP-033 telemetry characterization

Telemetry now measures physical calls that reach the BugAtlas MCP dispatch boundary, including rejected
and failed calls, with tool, timestamp, duration, result/error category, nullable session attribution,
request size and response-size availability. It does not observe host failures before dispatch. Event
rows exclude arguments, bodies, error text, credentials and application content; storage is bounded and
separate from session records. External measurements are accepted only as explicit host- or
agent-reported values with status and provenance. Missing is not zero. Historical investigation
interaction counts retain their prior semantics.

Future acceptance tests should continue to exercise pre-session failures without fabricated sessions,
multiple sessions and restart, physical retries and idempotent logical replay, revision conflict,
bounded retention, unavailable response measurements, report provenance, exported-session
compatibility, telemetry degradation and unchanged authorization/session revisions. Event insert
failures must persist an incomplete-summary state through a later successful write and process
restart; a rejected failure-marker write must remain visible in-process and be persisted after
recovery. Tests must use official SDK STDIO and temporary SQLite stores. These counters do not
retroactively verify pilot results, and telemetry remains independent from official benchmark
measurements.

## Phase 09.4.10.4 — IMP-038 `explore_next` contract reliability

### Evidence and limitations

The original Pilot 04 arguments remain unavailable. None of the synthetic cases below is
presented as a replay or confirmed cause of a historical rejection. On the IMP-036 main
revision, omission and explicit `null` for `observations` were accepted over official MCP
SDK STDIO when `request_id` was absent. The rejection counter therefore remains
unexplained.

Synthetic STDIO cases confirmed these current-contract behaviors before the change:

| Case | Synthetic reproduction | Selected behavior after IMP-038 |
| --- | --- | --- |
| Omitted or null observations | Accepted; no observation write | Same; automatic candidate registration remains enabled by default for compatibility. Set `register_candidates=false` to request suggestions without registration. |
| Empty observation batch | Pydantic collection bound rejected it before write | Still rejected before state change; a batch needs 1–30 observations. |
| `request_id` without observations | Runtime cross-field validator rejected it | Still rejected; request IDs identify observation writes only. |
| `expected_revision` without observations | Accepted but ignored | Checked against the current session revision before planning. |
| Detail plus observation write | Could commit observations before later detail lookup failed | Rejected as an incompatible field combination before mutation; write the batch first, then request detail. |
| Detail plus explicit `remaining_budget` | The budget was unused in detail mode | Rejected with correction guidance; it applies to a shortlist. |
| Evidence-backed relationship with empty references | Runtime model rejected non-inferred provenance; generic wrapper text hid the exact rule | Actionable diagnostic requires same-batch keys or same-session IDs. References are checked before mutation where possible and checked again transactionally. |
| Uncited inferred relationship | Accepted only with confidence | Same; it remains explicitly inferred and no observation reference is fabricated. |
| Candidate detail ID | Regex validation plus current-plan/registered-follow-up lookup | Malformed, unknown, obsolete and unavailable diagnostics are separated where persisted state supports it. No ID or eligibility is fabricated. |
| Observation write followed by planning/registration error | Operations were separate, so a later failure could follow a committed observation revision | Error reports the observation commit revision and latest session revision available; continue without resubmitting at the latest revision. |

No historical database was opened. The current server, published schemas and regression
fixtures were tested using fictional data, official `mcp==1.30.0` STDIO clients and
temporary SQLite databases only. Authorization boundaries, relationship provenance,
revision checks and the observation request-replay ledger remain authoritative.

### Schema capture

The existing IMP-035 `scripts/capture-mcp-contract-schema.py` method and serializer were
reused without modification: official SDK `ClientSession.list_tools`, compact UTF-8 JSON,
temporary SQLite stores. The complete capture is
[`phase-09-4-10-4-after.json`](../evaluation/mcp-contract-schemas/phase-09-4-10-4-after.json).

| High-level input schema | IMP-036 after | IMP-038 after | Change |
| --- | ---: | ---: | ---: |
| `start_exploration` | 14,203 B | 14,203 B | 0 B |
| `explore_next` | 9,900 B | 10,890 B | +990 B |
| `record_outcomes` | 5,314 B | 5,314 B | 0 B |
| `finish_exploration` | 1,646 B | 1,646 B | 0 B |
| **Total** | **31,063 B** | **32,053 B** | **+990 B (+3.2%)** |

The capture uses UTF-8 compact JSON and includes tool schemas, not wire framing. No
conditional JSON Schema constructs were added; `explore_next` retains its existing
`anyOf=24`, seven sanitization `not` references, 10 definitions and reference depth 6.
The added 990 bytes publish the optional registration intent and exact field semantics.
The total remains about 51.1% below the pre-IMP-035 65,536-byte four-tool baseline.
JSON byte changes are not model-token savings.

## Phase 09.4.10.5 — IMP-037 spontaneous registration

The IMP-035 capture script and serialization settings above were reused on the current
branch with `mcp==1.30.0`, the official SDK `ClientSession.list_tools`, and temporary
SQLite. The captured artifact is
[`phase-09-4-10-5-after.json`](../evaluation/mcp-contract-schemas/phase-09-4-10-5-after.json).

| High-level input schema | IMP-038 after | IMP-037 after | Change |
| --- | ---: | ---: | ---: |
| `start_exploration` | 14,203 B | 14,203 B | 0 B |
| `explore_next` | 10,890 B | 12,486 B | +1,596 B |
| `record_outcomes` | 5,314 B | 5,314 B | 0 B |
| `finish_exploration` | 1,646 B | 1,646 B | 0 B |
| **Total** | **32,053 B** | **33,649 B** | **+1,596 B (+5.0%)** |

The optional typed discovery object adds no new MCP tool and no conditional `allOf`,
`if`, `then`, or `else` constructs. `explore_next` has 11 definitions and reference
depth 6; its schema size is 12,486 bytes. These are published schema bytes only, not
model-token savings.

The official-STDIO synthetic parcel journey is characterized in
`test_spontaneous_discovery_registers_and_validates_without_planner_candidate`. It uses
fictional data and a disposable session database. Its 13 tool calls include 7 accepted
requests, 6 intentional rejections (missing evidence, unauthorized target, component,
operation and excluded condition, plus a revision conflict), and one
exact retry after a separate client/server restart. It recorded 9,499 request bytes and
12,245 structured response bytes using the test helper's compact UTF-8 JSON serializer.
No low-level fallback was used. The journey registers two distinct inconsistencies on
one authorized functional surface, records one confirmed result and one inconclusive
result, then checks the finding in the final checkpoint. The numbers describe this
scripted contract trace only; they do not describe agent performance or token use.

### Scripted journey comparison

`tests/integration/test_exploration_workflow_stdio.py::test_complete_workflow_survives_restart_and_batch_retry`
uses the same fictional helpdesk scenario, official SDK STDIO, temporary SQLite, and
metric serializer before and after. The before figures are from the baseline run on
IMP-036; after figures are recorded in the TASK-037 checkpoint. These are contract
fixtures, not autonomous-agent performance.

| Measurement | IMP-036 baseline | IMP-038 result |
| --- | ---: | ---: |
| Physical MCP calls | 24 | 24 |
| Accepted / rejected | 17 / 7 (all seven intentional negatives) | 17 / 7 (all seven intentional negatives) |
| Unexpected rejections | 0 | 0 |
| Recovery attempts | 3 | 3 |
| Low-level fallback calls | 4 | 4 |
| Request bytes | 10,005 | 10,005 |
| Response bytes | 79,370 | 79,303 |
| Default shortlist / detail response bytes | 6,393 / 3,692 | 6,393 / 3,686 |

The dedicated invocation-intent journey records its own measures:

| Measurement | Result |
| --- | ---: |
| Physical MCP calls | 5 |
| Accepted / rejected | 4 / 1 (the stale retry) |
| Unexpected rejections | 0 |
| Recovery attempts | 0 |
| Low-level fallback calls | 0 |
| Request / response bytes | 1,595 / 15,952 |

Both payload measurements serialize SDK arguments and structured response content with
the test's compact UTF-8 JSON method. Byte differences are not token savings. These are
deterministic fictional contracts, not autonomous agent trials or evidence of better
exploration outcomes.

The IMP-038 recommendation/detail/registration journey is also covered separately: it
starts a fictional authorized session with observations, obtains candidates without
registering, retrieves one candidate's detail, then registers authorized ready work and
verifies persisted outcome eligibility. It uses no low-level MCP fallback. The stale
retry rejection and final state consistency are verified using the disposable SQLite
test store. No model-token estimate is made.

### Phase 09.4.10.7 — IMP-040 telemetry consistency

IMP-040 defines physical-call measurement at the MCP tool-dispatch boundary, one event
per invocation, including rejected calls. SDK validation envelopes created before
dispatch have request byte counts but no observable serialized result size; their
response measurement stays unavailable as `sdk_error_envelope_outside_dispatch_boundary`.
Successful result sizes count compact JSON of the structured tool result, not MCP
protocol or transport bytes. See [telemetry definitions](TELEMETRY.md) and
[ADR 0031](decisions/0031-telemetry-measurement-boundaries.md).

The synthetic official-SDK STDIO journey uses temporary SQLite and an external test
counter. Ten physical invocations reconcile to ten persisted events: seven accepted,
three rejected, eight attributed to the session, and two unattributed. Request bytes
were measured for all ten; structured result bytes for seven, with three unavailable
for the SDK-side rejection boundary. The finish response summarizes six persisted
events before its own in-flight call; a later snapshot sees seven and final persistence
shows eight session-attributed events. No write failures or unexpected mutations were
observed. This is measurement validation, not an exploratory benchmark. Full synthetic
measurements and limitations are in [TELEMETRY.md](TELEMETRY.md#imp-040-synthetic-reconciliation).

### Phase 09.4.10.8 — IMP-041 response efficiency and progressive disclosure

The pre-change capture at
[`phase-09-4-10-8-before.json`](../evaluation/response-efficiency/phase-09-4-10-8-before.json)
uses the official Python SDK over STDIO, fictional fixtures and temporary SQLite.
The baseline response-path audit classifies candidate procedure/variation examples
and ranking narratives as **D** (useful, recoverable by stable candidate ID); candidate
identity, origin, lifecycle/outcome eligibility, exact oracle provenance, decision
rationale and prerequisites as **A/C**; persisted authorization scope, digest,
exclusions and discovery policy as **B**; current revision, partial-write diagnostics,
observation/evidence references and telemetry availability as **B/C**. Repeated
procedure detail in shortlist and later detail paths is **E** when it is not selected.
Final checkpoint scope, lifecycle, gaps, findings, telemetry, continuation and stop
conditions remain **A/B/C**. Their repetition across finish and later reads is not
removed because no safe projection has demonstrated complete-journey savings.

The selected design is an additive `explore_next.request.response_profile` with
`standard` as the default and `compact` as an explicit shortlist projection. Compact
results retain the existing result envelope and IDs; the response explicitly reports
omitted sections, complete current authorization scope/digest, exclusions, lifecycle,
budget, discovery eligibility, exact oracle and outcome eligibility. Existing
`detail_candidate_id` retrieves full procedure and variations. No new public tool or
session mutation was added. Session authorization remains server-enforced with the
existing exclusion precedence.

The four input schemas grow 33,649 → 33,944 B (+295; +0.88%). On the equivalent
24-call recovery/outcome/completion journey, physical calls remain 24 (17 accepted,
7 rejected), retries 3, detail calls 1 and fallbacks 0. Requests are 10,005 → 10,063 B;
successful structured results 78,280 → 77,768 B; combined measured bytes 88,285 →
87,831 B (−454; −0.51%). The shortlist is 6,427 → 5,910 B (−517; −8.04%); selected
full detail is 3,726 → 3,720 B with all candidate fields still present. A five-call
recommend/detail/register journey saves 58 combined bytes with the same physical
calls/detail count. The spontaneous fixture
continues to register and validate findings without a planner candidate. Paired
numbers, unavailable-size accounting, persisted-state checks and scope limits are in
the [after capture](../evaluation/response-efficiency/phase-09-4-10-8-after.json).

These synthetic scripts do not establish autonomous-agent effectiveness. Byte counts
are not tokens, provider cost or actual model context. `finish_exploration` remains
standard and complete; its potential payload trimming was rejected for this phase
because it risks authorization, evidence, lifecycle, telemetry and recovery context.
