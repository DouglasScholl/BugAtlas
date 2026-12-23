# Telemetry and accounting

Phase 09.4.8.5 (IMP-033) records bounded BugAtlas tool dispatch metadata. Phase
09.4.10.7 (IMP-040) makes the dispatch boundary, byte definitions, summary
snapshot and unavailable measurements explicit, and shares summary enrichment
across checkpoint, report and finish paths. Telemetry remains separate from
host and agent reports and investigation interaction counters. It is descriptive
metadata, not an authorization input, an exploration result or an official
benchmark measurement.

## Metric definitions

| Measurement | Meaning | Provenance and availability |
| --- | --- | --- |
| BugAtlas MCP tool calls | One `BugAtlasMCP.call_tool` dispatch invocation per `tools/call` request that reaches the method. Discovery, handshakes, malformed JSON-RPC rejected before dispatch, and host failures before dispatch are outside the count. | `server_observed`; this is the supported server boundary, not a host transport counter. No request reaching the boundary is intentionally deduplicated. |
| Accepted/rejected calls | Accepted means the tool handler returned. Rejected means dispatch raised or returned an error result. Rejections include input/schema validation, known domain failures, unknown tool names and other tool errors. | `server_observed`; safe categories only. Each physical retry and idempotent replay is another call event. |
| Validation, domain and unexpected errors | Validation covers SDK/Pydantic argument validation; domain covers known session and authorization codes; `unknown_tool` identifies an unregistered name; unexpected tool failures use `tool_error`. | `server_observed`; the SDK's sanitized error message and safe code are inspected, never stored. |
| Processing duration | Wall-clock milliseconds from entry to BugAtlas `call_tool` through handler completion or error. It includes argument-size calculation and session lookup, but ends before the telemetry insert. | `server_observed`; excludes host scheduling, transport framing, and time before/after dispatch. |
| Request bytes | UTF-8 byte length of compact JSON (`ensure_ascii=false`) for the parsed MCP arguments mapping at dispatch. | `server_observed` when JSON serialization succeeds. This is not the original JSON-RPC request or transport bytes. MCP arguments are JSON values; a serialization failure is unavailable. |
| Response bytes | UTF-8 byte length of compact JSON for the SDK-converted result object returned by `FastMCP.call_tool`. The object is measured transiently and its body is not stored. | Measured for serializable returned results. When a handler raises, the SDK builds the error envelope outside this boundary; the event stores null with `sdk_error_envelope_outside_dispatch_boundary`. No diagnostic-size estimate is presented as a response or wire size. |
| Session association | Include an ID only when it matches the safe session format and the session already exists at dispatch, or a successful result identifies a newly persisted session. | `server_observed`; failed starts, unknown tools and pre-session calls without a known session remain unattributed. Invalid/nonexistent IDs do not create telemetry sessions. |
| Recovery attempts | Explicitly reported retry/recovery counts only. | Agent- or host-reported. BugAtlas does not infer that a rejected request was recovered or that a replay represents a new logical operation. |
| Investigation interactions | The historical `interactions` totals stored on investigation outcomes. They retain their prior meaning as values reported by the agent. | `agent_reported`; these are not BugAtlas calls or browser calls. Existing records and session revisions are unchanged. |
| External browser calls | Calls made through a separate browser tool, including accepted/rejected counts when the host exposes them. | `host_reported`; unavailable unless the host reports a measurement. BugAtlas does not observe Playwright. |
| Network/console inspections | Explicitly counted inspection calls from external tools. | `host_reported`; unavailable unless the host reports them. No browser proxy or Playwright integration is present. |
| Exploration outcomes | Outcomes recorded for session investigations, including outcome kind and session context. | Stored by the existing session service. This is not an MCP-call count and does not establish defect truth. |
| Coverage dimensions | Registered opportunity dimensions and their explicit coverage denominators/statuses. | Derived by existing session coverage contracts. It does not measure the full application or unknown functionality. |
| Model token usage/cost | Token and monetary usage only when a host reliably supplies the value. Cost reports use integer micro-units and require a three-letter ISO currency code. | Normally unavailable to BugAtlas. No tokenizer, price model, or LLM dependency is added. |

External measurements use the benchmark-compatible statuses `measured`,
`unavailable`, and `not_applicable`; missing values remain null with a bounded
reason. Server summaries use `measured` only when the session has persisted
events and the retained event history is complete. No events yields
`unavailable/no_session_events`, not measured zero; storage loss and retention
also yield unavailable. Within a measured summary, measured and unavailable
request/response sizes have separate call counts and response-unavailability
reason counts. A measured numeric zero remains distinct from unavailable.
`host_reported`, `agent_reported` and `server_observed` identify source, not
accuracy.

## Architecture and accounting

`BugAtlasMCP.call_tool` wraps the existing input-diagnostic dispatch path. It
records exactly one event after a dispatch returns or raises. Tool handlers,
session services, telemetry summary lookups and other internal helpers do not
create additional call events. A single event contains a UTC timestamp, tool
name, elapsed time, accepted/rejected result, safe error category, optional
known session ID, request/response byte values and a bounded response-size
reason when unavailable. Session-ID checks read the session database and do not
change it. Failed or invalid starts cannot be assigned a session that was not
persisted.

Telemetry uses a separate SQLite file beside the configured session database,
or `--telemetry-store` / `BUGATLAS_TELEMETRY_STORE` when explicitly configured.
It has restrictive local file modes where supported, its own transactions, and
no foreign keys or writes into the exploration database. The independent
`TelemetryStore` interface offers read-only `summary(session_id)`, `events(...)`,
`measurements(...)` and `storage_status()` methods for future Inspector use. Explicit external
measurements enter through `TelemetryStore.report(ReportedMeasurement)`. The
service returns only whitelisted metric names, provenance, status, integer value,
safe reason code and optional session ID; it never accepts a raw evidence body.

Event rows represent physical dispatch calls. A retry with the same request ID,
an idempotent replay and a revision-conflict retry each add a separate event,
even when session storage deduplicates the logical write. Request IDs are not
stored, so telemetry does not group physical events into logical operations.
Recovery attempts are counted only when separately supplied by a host or agent;
the server does not infer recovery from retries. These physical calls are not
added to agent-reported investigation interactions. Calls without a reliable
session association remain in aggregate event storage and are not assigned a
synthetic session. Process restarts append to the same database.

The `get_session_checkpoint`, `generate_session_report` and
`finish_exploration` report checkpoint use one shared summary builder and the
same summary fields. Each response snapshot includes only events persisted when
the summary is constructed. It reports `snapshot_semantics="persisted_before_current_call"`
and `current_invocation="in_flight_not_included"`; therefore a finalization
response does not claim its own event is already stored. The finalization event
is available to the next checkpoint/report read, and the bounded Python
`TelemetryStore.summary(session_id)` / `events(...)` interface can reconcile
persisted events after response processing. Those follow-up MCP reads also
exclude their own in-flight event. Session identity and persisted revision are
unchanged. Session exports/imports, authorization manifests and revisions do
not contain telemetry. The additive checkpoint field remains nullable for
compatibility.

## Storage, retention, and privacy

The telemetry database stores only tool names, UTC timestamps, duration,
accepted/rejected outcome, a fixed safe error category, optional validated
session ID, byte counts, bounded unavailability reasons, and explicit
measurement metadata. It does not store
arguments, request IDs, response bodies, credentials, application text, browser
content, screenshots, reasoning, or raw failure strings. Input and response
objects are serialized transiently only to calculate byte lengths.

Retention is bounded to the newest 10,000 call events and 2,000 external
measurements. Cleanup removes older rows and vacuums if the database exceeds
16 MiB. This is count-based retention, not a time-based promise; older summary
counts can decrease when rows age out. Once any call events have been evicted,
session call summaries report unavailable because complete per-session totals
can no longer be guaranteed. `storage_status()` exposes truncation for events
and external measurements. Inspector reads are limited to 500 rows per call.
No automatic export, network transmission, or external monitoring service is used.

Telemetry initialization, write, or cleanup failures are logged with a fixed
warning and do not stop normal MCP tool execution. A failed event insert sets a
sticky store-state failure count. Session summaries then return
`status="unavailable"` with `event_recording_incomplete`, even after later writes
recover or the process restarts. `storage_status()` exposes the failure flag and
count. If even the state-marker write fails, the process keeps a pending
in-memory failure; it reports summaries as unavailable and retries persisting
the marker with the next successful event write. If the process exits before
storage becomes writable, that unpersisted marker cannot survive the restart.
Consumers must check status rather than treating absent data as zero.

A tool call waits at most 0.2 s for each telemetry write. When another process holds
the file, recording pauses for 60 s; the calls in that interval are counted as failed
events, so summaries report themselves incomplete.

## Benchmark compatibility and limits

The benchmark contracts continue to distinguish BugAtlas MCP calls, rejected
MCP calls, browser calls, rejected browser calls, token values and their
measurement sources. IMP-033 does not revise those schemas, frozen protocol
records, official benchmark procedures, or historical pilot values. This
telemetry does not retroactively verify pilot counts. If used in a future
benchmark, copy it as one evidence source and preserve its provenance alongside
independent host/agent measurements. Do not call it an official benchmark run.

BugAtlas cannot see a host failure that occurs before a request reaches its
dispatch method, external Playwright/network/console calls, agent reasoning,
model token usage, or a host's own recovery policy. Server durations and payload
byte counts are dispatch-level local measurements and do not represent total
workflow latency, wire bytes, model tokens, or agent performance. No browser or
autonomous-agent trial was used to validate this implementation.

BugAtlas does not observe Playwright browser calls, other MCP servers, model
input/output tokens, provider costs, host execution duration or agent reasoning
time. JSON bytes do not imply token use. Internal session operations may affect
dispatch duration but are not separate physical calls. A failed request can be
measured as a rejected dispatch without a response-size value.

The JSON in the sanitized diagnostic message is not separately measured as a
response. It is not the SDK's complete serialized error result or a transport
message. Measuring that diagnostic alone would produce an estimate with a
different boundary, so rejected response bytes stay unavailable.

## IMP-040 synthetic reconciliation

The regression `test_imp040_synthetic_journey_reconciles_inflight_and_final_events`
uses the official SDK STDIO transport, temporary SQLite stores, fictional parcel
data and a client-owned invocation counter. It starts with a rejected incomplete
session request, corrects it, records an authorized observation, rejects a
discovery with an unlinked evidence handle, corrects and registers the discovery,
replays its idempotent request, records an outcome, finalizes, and reads a final
checkpoint. The test opens the SQLite files independently after the client exits.

| Measurement | Observed synthetic result |
| --- | ---: |
| Client-counted physical tool invocations / persisted event rows | 10 / 10 |
| Accepted / rejected calls | 7 / 3 |
| Session-attributed / unattributed calls | 8 / 2 |
| Measured request sizes / serialized argument bytes | 10 / 3,709 B |
| Measured response sizes / serialized result bytes | 7 / 38,558 B |
| Unavailable response sizes | 3; all `sdk_error_envelope_outside_dispatch_boundary` |
| Session events in `finish_exploration` summary | 6 |
| Session events in the following checkpoint summary | 7 |
| Final persisted events for the session after the checkpoint response | 8 |
| External recovery-attempt counter | 1 idempotent replay |
| Unexpected session mutations / telemetry persistence failures | 0 / 0 |
| Representative serialized telemetry summary size | 589 B finish; 591 B checkpoint |

The two unattributed rejections are the incomplete start (SDK/Pydantic
validation) and an unknown tool name; neither can be assigned a session from its
arguments. The session-attributed rejection is the invalid discovery. The test
also checks that one observation, one investigation and one passed outcome were
persisted, no finding was created, the rejected request did not advance the
session revision, and the exact replay did not advance it again. The replay is a
separate physical event. Counts match the independent client counter and the
persisted rows. The finish snapshot excludes its own in-flight call; the next
checkpoint includes the finish event but excludes itself; after that response,
the final session total includes both finish and checkpoint.

These are synthetic contract and measurement checks, not an exploratory
benchmark, real-client integration, browser test or defect-discovery result.
The representative summary size depends on the fixture and timing values; it is
not a response budget or token estimate.

## Efficiency measurements

These are local measurements from equivalent fictional MCP SDK/STDIO workloads,
not official benchmark runs. The 24-call row is the existing scripted
`test_complete_workflow_survives_restart_and_batch_retry` run. The three-call
micro-workload calls `get_catalog_info`, creates a fictional session, and reads
its checkpoint; five fresh-store runs were made on each revision. Response
payloads are compact JSON encodings of SDK `structuredContent`.

| Measure | Base `6ee4118` | IMP-033 working tree | Observed change |
| --- | ---: | ---: | ---: |
| Scripted workflow calls / rejections | 24 / 7 | 24 / 7 | Event log recorded 24 / 7 exactly |
| Scripted workflow request bytes | 10,005 | 10,005 | 0 |
| Scripted workflow response bytes | 79,059 | 79,030 | −29 bytes (−0.04%) |
| Scripted workflow client latency, one run | 1,844.44 ms | 1,901.83 ms | +57.39 ms (+3.11%); one run only |
| Telemetry SQLite file size after 24 calls | none | 24,576 bytes | 24,576 bytes stored |
| Recorded server processing duration, 24-call run | unavailable | 177.746 ms total | Only available after instrumentation |
| Three-call total response payload | 6,179 bytes | 6,501–6,502 bytes | +322–323 bytes (+5.2%) |
| Three-call checkpoint response | 4,934 bytes | 5,256–5,257 bytes | +322–323 bytes (+6.5%) |
| Three-call client latency, five-run median | 283.833 ms | 308.799 ms | +24.966 ms (+8.8%); ranges overlap |
| Three-call event accuracy / telemetry DB | not available | 3 / 3 events; 24,576 bytes | All calls recorded |

The response increase in the three-call workload is the compact checkpoint
summary. The 24-call high-level journey did not gain that summary field, and its
serialized response total differed by 29 bytes in this run. The 24-call client
latency comparison is a single observation; the five-run micro-workload ranges
overlap, so these timing differences do not isolate a causal overhead. Recorded
processing duration ends before the telemetry row write; client elapsed time
includes the row write and transport. Error response sizes are null when the SDK
creates the error envelope outside BugAtlas dispatch. No token or agent
performance inference is made.

BugAtlas telemetry remains limited to BugAtlas MCP dispatches and separately sourced
external reports. It does not observe browser MCP invocations. Phase 09.4.10.9B adds a
separate benchmark-only STDIO proxy and JSONL reconciliation at the host-to-Playwright
boundary; do not merge its counts into BugAtlas telemetry or treat agent-reported counts
as equivalent. Its fixture calibration is not real-browser validation. See the [operator guide](../benchmark/browser_accounting/README.md).

The IMP-040 schema capture uses the same official-SDK `ClientSession.list_tools`
method and compact UTF-8 input-schema serializer defined for IMP-035. The four
high-level input schemas total 33,649 bytes: start 14,203 B, explore 12,486 B,
outcomes 5,314 B and finish 1,646 B. The capture is saved as
[`phase-09-4-10-7-after.json`](../evaluation/mcp-contract-schemas/phase-09-4-10-7-after.json).
The added fields are in the output summary; request schemas and the four-tool
inventory did not change.

`scripts/measure-telemetry-overhead.py --repetitions 5 --calls 20` compares the
same `get_catalog_info` operation through the official Python SDK in-memory
client/server with telemetry enabled and disabled, using fresh temporary stores
and alternating run order. Each repetition now contributes its own
enabled-minus-disabled difference before the median is calculated. On Linux /
CPython 3.12.14 / `mcp==1.30.0`, the five-run medians were 12.7126 ms disabled and
14.8364 ms enabled. The median of the five paired differences was 2.0965 ms per
call; the median of the five paired relative differences was 16.46%. Sample
ranges were 12.0924–12.7400 ms disabled and 14.1386–15.0501 ms enabled. This small
synthetic sample does not establish causal overhead and does not model STDIO, host
scheduling or production load. The serialized structured result was 697 bytes
in both modes. Do not treat the observed difference as a performance claim.

## Phase 09.7.8 reconciliation

The practical run reported different numbers for related quantities. They measure
different things:

| Quantity | Counts | Excludes |
| --- | --- | --- |
| Per-tool event count | Every dispatched BugAtlas call, accepted or rejected, including retries, replays and calls with no session. | Discovery, handshake, browser calls. |
| Session `observed_calls` | Events associated with one existing session, including the successful `start_exploration` that created it. | Rejected starts, calls before the session existed, invalid session IDs and the in-flight call of the snapshot itself. |
| `rejected_calls` | Associated rejected events. | Rejections without a session association. |
| Checkpoint snapshot | Events persisted before the reading call (`persisted_before_current_call`). | The reading call. |
| `active_seconds` | Wall-clock time while the session status is `active`, from activation (start) to pause or completion, frozen at completion. It includes agent and browser time between BugAtlas calls. | Paused time. It does not grow with call count or reads. |
| Host elapsed time | The host's own measurement window. | Whatever the host's window omits. |

`tests/integration/test_stabilization_stdio.py` reconciles per-tool events, associated
events, rejected events and the checkpoint snapshot over STDIO.
`test_active_seconds_cover_only_active_intervals_and_freeze_at_completion` verifies with a
deterministic clock that reads add no time, paused time is excluded and the value freezes
at completion. No double counting was found, and no metric definition changed. The
reported 736 active seconds against 643 elapsed seconds is consistent with a BugAtlas
session window that started before, or ended after, the host's measured window. The
sanitized evidence does not include timestamps, so this remains an unverified hypothesis.

## Future Inspector integration

A future read-only Inspector can use `TelemetryStore.summary(session_id)` for
compact session totals, `events(limit, session_id)` for bounded server-observed
event metadata, `measurements(limit, session_id)` for separately sourced
host/agent reports, and `storage_status()` for retention completeness. It should display source and status for each metric, retain
the distinction between missing and zero, and explain that no unobserved host
activity is visible. This phase provides no Inspector UI or network endpoint.
