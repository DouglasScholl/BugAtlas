# Telemetry and accounting

Phase 09.4.8.5 (IMP-033) adds a local, bounded record of BugAtlas MCP requests
observed at the FastMCP dispatch boundary. It keeps server observations separate
from host and agent reports and from the existing investigation interaction
counters. Telemetry is descriptive metadata; it is not an authorization input,
an exploration result, or an independent benchmark measurement.

## Metric definitions

| Measurement | Meaning | Provenance and availability |
| --- | --- | --- |
| BugAtlas MCP tool calls | Physical `tools/call` requests that reach BugAtlas dispatch, including rejected calls and retries. Tool discovery and transport handshakes are not tool calls. | `server_observed`; a host-side failure before dispatch is invisible and must be `unavailable`, never inferred as zero. |
| Accepted/rejected calls | A request is accepted when the BugAtlas tool handler returns normally. It is rejected when tool dispatch/validation raises a tool error. Every physical retry/replay is another request. | `server_observed`. The log does not deduplicate logical operations. |
| Validation errors | Rejections identified as input/schema or Pydantic validation failures. | `server_observed`; safe category only. |
| Domain errors | Rejections identified by known session/domain codes such as revision conflict, out-of-scope, missing session, or invalid finding. | `server_observed`; safe category only. Unclassified tool failures remain `tool_error`. |
| Processing duration | Wall-clock milliseconds from entry to the BugAtlas `call_tool` method until its tool dispatch succeeds or raises. | `server_observed`; does not include host scheduling, MCP transport framing, or time before dispatch. |
| Request/response bytes | UTF-8 compact JSON byte length of parsed dispatch arguments and converted MCP result content, respectively. | `server_observed` where serializable. Error response size is unavailable when the SDK builds the error envelope outside this boundary. These are payload estimates, not total wire bytes or tokens. |
| Session association | A syntactically valid ID is included only if that session already exists at dispatch, or the successful result identifies a newly created session. | `server_observed`; calls before session creation and failed start calls are unattributed. Invalid/nonexistent caller IDs do not create telemetry sessions. |
| Recovery attempts | Explicitly reported retry/recovery counts only. | Agent- or host-reported. BugAtlas does not infer that a rejected request was recovered or that a replay represents a new logical operation. |
| Investigation interactions | The historical `interactions` totals stored on investigation outcomes. They retain their prior meaning as values reported by the agent. | `agent_reported`; these are not BugAtlas calls or browser calls. Existing records and session revisions are unchanged. |
| External browser calls | Calls made through a separate browser tool, including accepted/rejected counts when the host exposes them. | `host_reported`; unavailable unless the host reports a measurement. BugAtlas does not observe Playwright. |
| Network/console inspections | Explicitly counted inspection calls from external tools. | `host_reported`; unavailable unless the host reports them. No browser proxy or Playwright integration is present. |
| Exploration outcomes | Outcomes recorded for session investigations, including outcome kind and session context. | Stored by the existing session service. This is not an MCP-call count and does not establish defect truth. |
| Coverage dimensions | Registered opportunity dimensions and their explicit coverage denominators/statuses. | Derived by existing session coverage contracts. It does not measure the full application or unknown functionality. |
| Model token usage/cost | Token and monetary usage only when a host reliably supplies the value. Cost reports use integer micro-units and require a three-letter ISO currency code. | Normally unavailable to BugAtlas. No tokenizer, price model, or LLM dependency is added. |

Measurements use the benchmark-compatible statuses `measured`, `unavailable`,
and `not_applicable`. A measured numeric zero is distinct from a missing value.
Unavailable and not-applicable records have a null value and a bounded reason code.
No missing value becomes zero. The names `host_reported`, `agent_reported`, and
`server_observed` identify who supplied or observed a measurement; they do not
prove that source's accuracy.

## Architecture and accounting

`BugAtlasMCP.call_tool` wraps the existing input-diagnostic dispatch path. Each
physical request is recorded after the handler returns or raises, with a UTC
timestamp, tool name, elapsed time, result, safe error category, optional known
session ID and available byte counts. Validation errors retain the existing safe
diagnostics. Session IDs are checked against the session database without
changing it. A failed or invalid request cannot create a session association.

Telemetry uses a separate SQLite file beside the configured session database,
or `--telemetry-store` / `BUGATLAS_TELEMETRY_STORE` when explicitly configured.
It has restrictive local file modes where supported, its own transactions, and
no foreign keys or writes into the exploration database. The independent
`TelemetryStore` interface offers read-only `summary(session_id)`, `events(...)`,
`measurements(...)` and `storage_status()` methods for future Inspector use. Explicit external
measurements enter through `TelemetryStore.report(ReportedMeasurement)`. The
service returns only whitelisted metric names, provenance, status, integer value,
safe reason code and optional session ID; it never accepts a raw evidence body.

Event rows represent physical calls. A retry with the same request ID, an
idempotent replay, and a revision-conflict retry each add observed call events.
The session service continues to deduplicate logical writes and preserve the
original outcome interaction counters. These two accounting systems are not
summed. A rejected call on an existing session is associated with it; a
nonexistent session ID is not. Session creation is associated after its write
succeeds. Calls without a session remain in aggregate event storage but are not
assigned a synthetic session. Process restarts append to the same database.

The `get_session_checkpoint` and `generate_session_report` contracts include an
optional compact `telemetry` summary for their session. The checkpoint snapshot
is taken before its own tool call finishes, so that response omits the current
checkpoint/report call; the completed event appears in subsequent summaries.
Other default agent responses do not include detailed events. Session exports,
imports, authorization manifests and revisions do not contain telemetry.
The additive checkpoint field is nullable for compatibility.

## Storage, retention, and privacy

The telemetry database stores only tool names, UTC timestamps, duration,
accepted/rejected outcome, a fixed safe error category, optional validated
session ID, byte counts, and explicit measurement metadata. It does not store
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

## Future Inspector integration

A future read-only Inspector can use `TelemetryStore.summary(session_id)` for
compact session totals, `events(limit, session_id)` for bounded server-observed
event metadata, `measurements(limit, session_id)` for separately sourced
host/agent reports, and `storage_status()` for retention completeness. It should display source and status for each metric, retain
the distinction between missing and zero, and explain that no unobserved host
activity is visible. This phase provides no Inspector UI or network endpoint.
