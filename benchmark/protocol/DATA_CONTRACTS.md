# Data contracts and storage boundary

The JSON Schema file `schemas/contracts.v1.schema.json` defines the v1 collection
records; `schemas/contracts.v1.1.schema.json` extends validated results,
`schemas/contracts.v1.2.schema.json` adds condition-record digests, and
`schemas/contracts.v1.3.schema.json` adds reproducibility metadata to arm
configurations. The separate
`schemas/reviewer-ledger.v1.schema.json` defines independent initial reviewer decisions.
`record_id` is an opaque stable identifier; references use these IDs. Timestamps
use ISO 8601 with an explicit offset. Revisions and digests identify the exact protocol,
task, app/data snapshot, skills and tools used. All report/artifact references are
sanitized handles, not embedded credentials or private URLs.

| Contract | Intended contents | Access class |
| --- | --- | --- |
| `benchmark_definition` | Protocol revision, three arms, five preliminary executions, 120-call ceiling, randomization and freeze reference. | Preparation / operator |
| `application_environment` | Fictional or approved target revision, initial dataset, role, authorized operations and browser setup. | Operator; agents receive only the scoped task subset |
| `arm_configuration` | Exact A/B/C tool and skill availability, model, version, reasoning effort, host, agent client and version, and tool versions. | Operator / de-identified result |
| `run_manifest` | Matched block/order, revisions, timestamps, status, call counts, telemetry, report reference and reproducibility fingerprint. | Restricted execution record |
| `raw_agent_report` | Original submitted report, limitations and scope claims. Keep it unchanged. | Restricted raw-report store |
| `investigation_record` | Actual executed variation signature, step records with evidence links, investigated relationship IDs, outcome and timestamps. | Restricted execution record |
| `evidence_record` | Sanitized evidence provenance, source type, capture time, integrity digest, requirement link and artifact handle. | Restricted evidence store |
| `submitted_finding` | Agent's claim, expected behavior reference, reproduction and evidence links. It is not an adjudicated defect. | Restricted raw-report store |
| `evaluator_ground_truth` | Frozen eligible known defects, requirements, oracle and confirmation criteria, digest. | Synthetic contract fixture only in this repository; any real instance is evaluator-only external data and never enters the runtime |
| `adjudication_decision` | Final blind-review decision, optional known match, duplicate parent, disagreement, rationale and cited evidence. | Restricted evaluator store |
| `independent_review_decision` | One reviewer's initial choice, rationale, evidence, blinding status and limitations. Corrections supersede by append-only reference. | Restricted reviewer/evaluator store |
| `validated_run_result` | Per-run adjudicated counts, defined metrics, available telemetry, missing-data notes and v1.2 calculation provenance. | De-identified analysis store |
| `aggregate_summary` | Legacy fixed-size aggregate contract retained for existing P1 inputs. | De-identified analysis store |
| P3 analytics report | Versioned cohorts, run results, arm distributions, paired differences, defect/exploration summaries and source digests. | De-identified analysis store |

The single frozen truth record is scoped to the benchmark ID, which must cover one
application revision, dataset revision and task revision across its runs. The validator
rejects a benchmark bundle that mixes those scopes. A confirmed-known match must name an
eligible defect in that frozen record and cite same-run evidence. The result retains its
freeze digest so the match is attributable to one exact revision.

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
results. Agents see no evaluator labels. Raw reports are immutable. `collect` creates
separate `raw-execution/`, `reviewer-materials/`, `ground-truth/`, `adjudications/` and
`validated-results/` directories and hashes the imported files. The Unix file modes are
logical local separation only; they do not create separate identities or an access
control system. Any real store needs separately approved user/group or service access,
retention and backup rules. Evidence references are sanitized handles and are not fetched
by the importer. This repository includes only fictional contract fixtures, never
production truth or private report artifacts.

The v1.1 result extension adds duplicate rate, evidence-quality score distribution,
investigation count/range, executed signatures, relationship denominator state, token
source, evaluator and frozen revisions, input digests and warnings. The v1.2 extension
adds canonical digests for the benchmark definition, application environment and arm
configuration, so changes to model or application conditions invalidate a prior result.
Analytics accepts only recalculated v1.2 results; older result contracts remain valid for
historical source records and are not silently upgraded. Run, ground-truth and
adjudication revisions remain explicit fields rather than inferred from titles or
similarity.
