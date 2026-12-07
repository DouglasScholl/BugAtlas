# Data contracts and storage boundary

The JSON Schema file `schemas/contracts.v1.schema.json` defines strict, versioned
records. `record_id` is an opaque stable identifier; references use these IDs. Timestamps
use ISO 8601 with an explicit offset. Revisions and digests identify the exact protocol,
task, app/data snapshot, skills and tools used. All report/artifact references are
sanitized handles, not embedded credentials or private URLs.

| Contract | Intended contents | Access class |
| --- | --- | --- |
| `benchmark_definition` | Protocol revision, three arms, five preliminary executions, 120-call ceiling, randomization and freeze reference. | Preparation / operator |
| `application_environment` | Fictional or approved target revision, initial dataset, role, authorized operations and browser setup. | Operator; agents receive only the scoped task subset |
| `arm_configuration` | Exact A/B/C tool and skill availability, model, version, reasoning effort, host and tool versions. | Operator / de-identified result |
| `run_manifest` | Matched block/order, revisions, timestamps, status, call counts, telemetry, report reference and reproducibility fingerprint. | Restricted execution record |
| `raw_agent_report` | Original submitted report, limitations and scope claims. Keep it unchanged. | Restricted raw-report store |
| `investigation_record` | Actual executed variation signature, step records with evidence links, investigated relationship IDs, outcome and timestamps. | Restricted execution record |
| `evidence_record` | Sanitized evidence provenance, source type, capture time, integrity digest, requirement link and artifact handle. | Restricted evidence store |
| `submitted_finding` | Agent's claim, expected behavior reference, reproduction and evidence links. It is not an adjudicated defect. | Restricted raw-report store |
| `evaluator_ground_truth` | Frozen eligible known defects, requirements, oracle and confirmation criteria, digest. | Synthetic contract fixture only in this repository; any real instance is evaluator-only external data and never enters the runtime |
| `adjudication_decision` | Blind review decisions, optional known match, duplicate parent, disagreement, rationale and cited evidence. | Restricted evaluator store |
| `validated_run_result` | Per-run adjudicated counts, defined metrics, available telemetry and missing-data notes. | De-identified analysis store |
| `aggregate_summary` | Per-arm counts/distributions and matched differences. | De-identified analysis store |

## Missing values and absent session metadata

Every measurement is a tagged object. `{"status":"measured","value":0}` means a
reliable zero. `{"status":"unavailable","value":null,"reason":"..."}` means the
value should exist but could not be obtained. `{"status":"not_applicable","value":null,
"reason":"..."}` means the metric or tool does not apply. Thus arms A and B represent
BugAtlas call/session fields as not applicable, while arm C can record zero, a measured
count or unavailable telemetry. All three arms share the same result shape.

Use `status` on the run to distinguish completed, incomplete, failed and invalid. Keep
invalid reasons and incomplete reasons explicit. If the measured browser-call count is
above 120, retain the run with status `invalid`, a human-readable invalid reason, and
the `browser_call_limit_exceeded` code in `invalid_reason_codes`. The validator rejects
an over-budget run without that status and code, or the code without measured over-budget
calls. A submitted finding can be confirmed
without a known match; only `confirmed_known` can contain a known defect ID. Novel,
false-positive, inconclusive and duplicate decisions require a not-applicable match.

An adjudicated `confirmed_novel` finding receives an adjudicator-assigned novel defect
ID. Reports with the same novel mechanism share one ID or are marked as duplicate
symptoms, so a run counts that novel defect only once. Actual variation diversity uses
only distinct signatures on executed investigation records. Registered or suggested
variations do not count. Relationship exploration uses relationship IDs attached to
executed investigations.

## Boundary and retention

Agent instructions and raw reports are kept separate from ground truth, adjudication and
aggregates. Agents see no evaluator labels. Raw reports are immutable. The later analysis
process joins a de-identified validated result to the frozen truth only after adjudication
is locked. The exact storage provider, access list and retention period must be approved
and recorded in a later execution plan before any formal trial. This repository includes
only synthetic contract fixtures, never production truth or private report artifacts.
