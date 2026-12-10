# ADR 0032 — Progressive MCP response profiles

- Status: ACCEPTED
- Date: 2026-12-09
- Decision owners: BugAtlas maintainers

## Context

IMP-041 measured successful high-level MCP responses over official SDK STDIO and
temporary SQLite fixtures. The largest repeated cost is the detailed checkpoint and
coverage material included in `finish_exploration`; candidate shortlists also repeat
procedure and variation detail that is already recoverable by the stable candidate ID
through `explore_next(detail_candidate_id=...)`. The four-tool workflow also needs
session revision, lifecycle, saved authorization, eligibility, exact oracle source,
evidence references, unresolved state, continuation status, telemetry provenance and
recovery diagnostics. Payload size alone is not grounds to remove those facts.

## Decision

Add an additive, explicit `response_profile` to `explore_next`. The default remains
`standard`, preserving all existing fields and values. The `compact` profile uses the
same typed response envelope and candidate model, with an explicit profile marker and
an `omitted_sections` inventory. The normal exploratory testing Skill will request
`compact` for shortlist calls. Candidate detail remains an explicit
`explore_next(detail_candidate_id=...)` call using a stable current candidate ID.

Compact shortlist entries retain stable candidate identity and origin, state and
lifecycle, outcome eligibility, persisted investigation identity and exact saved
oracle source, decision summary, prerequisite/oracle/uncertainty information, and
current session authorization digest/scope, revision and discovery status. Procedure,
variation examples, expected relationship narrative, selection rationale and bounded
observation text are available from existing detail and observation retrieval paths.
The response states each omitted section; it does not infer that an empty value means
the source information is missing.

The compact shortlist retains the exact saved authorization digest and scope, whether
condition discovery is authorized, stable candidate identity/strategy and origin,
lifecycle and outcome eligibility, exact oracle provenance, decision summary,
prerequisites and uncertainty. It omits only procedure, variation examples, expected
relationship narrative, effort and selection rationale. Variation count remains
available. A selected candidate detail returns the full existing detail object even
if `compact` was requested. Observation counts/references, session revision, lifecycle
guidance and next action remain in every response. `finish_exploration` remains on the
standard report path: its checkpoint, authorization, lifecycle, gaps, findings,
telemetry and pagination are decision or recovery context, so current evidence does
not justify compacting them safely.

Existing exclusion precedence, registration, outcome, oracle, revision, idempotency
and lifecycle checks remain in the existing services and are not profile-dependent.
Compact metadata is projected from the same persisted session snapshot whose revision
was checked while composing the workflow response. The projection rejects a snapshot
whose revision does not match the response, so lifecycle and budget cannot be mixed
across concurrent session revisions.

## Alternatives considered

1. Keep the existing output only. This maximizes compatibility, but leaves known
   repeated payload costs unaddressed.
2. Make compact output the unconditional default. This creates an avoidable response
   shape break for existing clients.
3. Add a new public detail tool. Rejected because existing stable-ID detail and
   paginated report mechanisms already retrieve the omitted material.
4. Silently remove large fields or return empty/default values. Rejected because
   omission would be indistinguishable from missing data and could hide authorization,
   evidence, findings or stop conditions.
5. Add an explicit opt-in shortlist profile that keeps the same output envelope and
   uses omission metadata. Selected: it preserves the legacy default and makes the
   normal Skill workflow progressive while retaining existing recovery paths.

## Compatibility and measurement

The input and output schema changes are additive; omitted `response_profile` means
`standard`. Existing fields retain their standard meaning and values; persisted
session schemas are unchanged. Compare compact and standard profiles across equivalent
end-to-end journeys, including all detail calls needed to reach the same persisted
outcome state. Count physical MCP calls and use
the IMP-040 request/result byte boundaries; unavailable response sizes remain
unavailable. Do not interpret bytes as tokens, provider cost, or actual model context
consumption.

## Consequences

Compact flows may need additional detail retrieval calls. Their total journey cost
must be reported, and the Skill should retrieve details only when they inform the
next safe action. Current finalization responses are intentionally unchanged because
their repeated information overlaps authorization, stop conditions, evidence and
recovery requirements. If complete journey bytes do not improve or
correctness/usability regresses, retain the standard profile for that path.
