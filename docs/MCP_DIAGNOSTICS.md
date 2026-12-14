# MCP validation and recovery diagnostics

Phase 09.4.10.6 / IMP-039 makes known request failures explain the affected field,
rule, expected constraint and safe next step. Diagnostics reuse the current MCP error
transport and keep the existing `error`, `tool`, `message`, `retryable` and
`state_changed` fields where they already apply. Structured `details` adds stable
categories without adding a public tool or a second transport format. The compact
`message` is retained for text-only clients; it contains only a stable code and a
predefined reason.

## Examples

A URL in `request.scope.environment` is rejected by the sanitized text validator. The
response identifies the content rule rather than presenting it as a type mismatch:

```json
{
  "error": "invalid_exploration",
  "tool": "start_exploration",
  "details": [{
    "code": "prohibited_url",
    "field": "request.scope.environment",
    "reason": "URL content is not allowed in this sanitized text field.",
    "expected": "single-line text without URLs, credentials, or control characters",
    "suggestion": "Replace the URL with a short, non-sensitive environment label or note."
  }],
  "details_truncated": false,
  "retryable": true,
  "state_changed": false
}
```

Sensitive values are never repeated. For example, credential-like text yields
`prohibited_credential_like_content`, says to remove credentials, and does not include
the supplied value. Multiline and control-character violations use
`prohibited_multiline_content` and `prohibited_control_character`. Length and numeric
bounds identify the field and the applicable maximum or minimum. Type errors use
`invalid_type`; unknown fields use `unknown_field`; missing fields use
`missing_field` or `missing_required_fields`; invalid combinations have their own
category. Candidate and evidence identifiers use `malformed_identifier` and guide the
caller to retrieve a current ID from the session.

Domain failures use their stable domain code, including `revision_conflict`,
`request_conflict`, `candidate_unknown`, `invalid_relationship_reference`,
`invalid_result` for saved evidence/outcome constraints, and authorization codes. A
revision conflict returns the expected and current revision when the service has both.
It advises refreshing and reconciling committed work before creating a new intentional
write. An exact retry is appropriate only for an uncertain
idempotent request with the original request ID and unchanged payload. A request ID
already used for different content must not be replayed with altered content. Authorization
ambiguity and explicit exclusions require operator resolution; diagnostics never suggest
removing an exclusion or widening scope to get past a rejection.

High-level observation or discovery failures after a known partial commit retain the
existing `partial_*` recovery responses. Those responses report committed and latest
revisions where available and instruct callers not to resubmit committed observations.
The new domain envelope is used for failures known to occur before an atomic transaction
commits. If a partial state cannot be established, the adapter does not relabel it as an
unchanged-state validation failure.

If `finish_exploration` commits completion and report construction then fails, the
response uses `partial_finish`, sets `state_changed: true`, and includes the committed
revision plus the current revision when readable. The safe recovery is to refresh the
checkpoint or replay the exact finish request with its original ID; callers must not
resubmit observations or outcomes. An injected in-process service failure covers this
rare post-commit response path; the other synthetic contract cases use real STDIO.
If session creation/activation or an atomic outcome write succeeds before response
construction fails, `partial_response` reports the committed/current revision and
exact-replay rule. Existing observation/discovery partial-commit diagnostics remain
unchanged.

Automatic planner registration is tracked too. If a candidate registration commits but
starting that investigation or building the response then fails, `partial_planning`
reports `state_changed: true`, the committed/current revision, candidate and investigation
IDs, and the saved lifecycle status. Callers should refresh the checkpoint and continue
from that candidate instead of attempting to register it again. A synthetic in-process
boundary regression covers registration at revision 498 followed by the service's
expected `session_limit` rejection at revision 499; it does not simulate an autonomous
caller.

## Redaction and state guarantees

Messages and suggestions are selected from fixed safe mappings. The translator walks the published input schema to retain declared fields and array indices.
An unknown field or dictionary key ends the displayed path at `<invalid-key>`, including
numeric string keys. A misplaced top-level `statement` has fixed guidance for `scope.statement`.
The translator inspects overlong text for URL detection without returning the input. Sanitizer exceptions carry a fixed category, not the
rejected text. Arbitrary exception messages are not returned by the shared translator.
Known validation/domain handlers do not log rejected input or exception text; dispatch
telemetry stores only bounded metadata and byte counts, not requests or diagnostics.
The STDIO regression uses a fictional secret marker and verifies it is absent from tool
responses and the temporary session and telemetry SQLite files. It also verifies rejected
requests do not create session rows. This tests the error and persistence paths in the
fixture; it is not a claim about unrelated host logs or data outside BugAtlas.

Validation failures are marked `state_changed: false` because request validation runs
before persistence. Domain diagnostics include that flag only when the session service
knows the transaction outcome; tracked partial commits continue through their existing
responses. `retryable` describes the safe recovery path, not whether an identical request
is likely to succeed: most validation fixes require correcting the request first.

## Synthetic measurements and limits

The official MCP Python SDK `ClientSession.list_tools` capture uses the IMP-035 method:
compact UTF-8 JSON of the four high-level input schemas. Captures on the same SDK and
serialization reported the same sizes before and after IMP-039:

| Tool | Before | After |
| --- | ---: | ---: |
| `start_exploration` | 14,203 | 14,203 |
| `explore_next` | 12,486 | 12,486 |
| `record_outcomes` | 5,314 | 5,314 |
| `finish_exploration` | 1,646 | 1,646 |
| **Total** | **33,649** | **33,649** |

IMP-039 adds no input schema fields, so the published contracts remain the same size.
These are serialized JSON byte counts, not model tokens.

The scripted real-STDIO fixtures submit 18 rejected synthetic requests in total: 15
validation/domain cases in the bounded-diagnostics test, plus a request-ID conflict, a
rejected relationship, and a stale-revision probe in the correction test. They check for
no session mutation and no fictional secret disclosure. The correction subjourney itself
makes three calls (start, rejected relationship, corrected relationship), with one recovery
attempt and two successful calls. The correction uses only the returned field path and
suggestion plus the request's own observation key. These are deterministic contract scripts,
not autonomous-agent evaluations.

Nine validation responses were measured as compact serialized diagnostic JSON: 428, 348,
287, 407, 426, 452, 381, 457 and 482 bytes in the test order (URL, maximum length, wrong
type, multiline, control character, credential-like text, unknown field, missing start
fields, incompatible start/resume fields). Maximum: 482 bytes. All are below the 1,200-byte
fixture ceiling; these measurements exclude the MCP transport wrapper.

The failure classes were selected from the documented Pilot 04 contract audit and
retrospective. The retrospective says rejected request arguments were not retained, so the
synthetic cases are not claimed as exact reproductions of the 11 historical rejected calls.
No historical pilot database or application was inspected for IMP-039.

| Evidence class | Finding | What was reproduced here |
| --- | --- | --- |
| Historical contract finding from the retrospective | A URL supplied in `scope.environment` was subject to sanitization but the documented error translation was generic. The rejected call's original argument is not retained. | The known contract defect was constructed synthetically over STDIO using `https://example.invalid`; this is not the historical payload. |
| Historical Pilot 04 events | Eleven rejected calls have no stored arguments or response bodies, so their individual causes are unknown. | None are attributed to a particular synthetic test. |
| New synthetic contract cases | Incorrect type/value, prohibited text, unknown/missing field, invalid request combination, authorization, identifiers, evidence limits, revision/idempotency, relationships and pagination. | Temporary SQLite plus the official MCP SDK's real STDIO transport. |

IMP-040 now measures rejected responses only when the SDK dispatch boundary exposes a
serialized tool result. SDK validation envelopes produced outside that boundary remain
unavailable with an explicit reason. See [telemetry semantics](TELEMETRY.md). IMP-041
continues to track broad successful-response optimization.
