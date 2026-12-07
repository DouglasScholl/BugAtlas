# ADR 0021 — Deterministic benchmark analytics and report isolation

- Status: ACCEPTED
- Date: 2026-12-07
- Deciders: BugAtlas maintainers
- Related: TASK-023, [benchmark analytics](../../benchmark/README.md), [ADR 0020](0020-benchmark-evaluator-boundary.md)

## Context

Per-run evaluation is not enough to produce matched-arm comparisons. The v1.1 result
contract does not hash the frozen benchmark definition, the selected application
environment, or the arm configuration records. A change to a model or application
revision could therefore leave an otherwise matching result without enough digest
provenance for aggregation to reject it as stale.

## Decision

Keep aggregation in a standalone `benchmark/analytics.py` module outside BugAtlas runtime,
Skills and MCP. Preserve v1.0 and v1.1 validation and add v1.2 per-run results with the
three additional source-record digests. Analytics requires a fresh v1.2 result and
recalculates it before use.

Give analytics its own versioned report contract rather than changing the legacy fixed
five-block `aggregate_summary` contract. Keep each benchmark/configuration cohort
separate. Pair only completed valid runs in the same matched block with measured values
for the metric. Report paired differences separately from independent median differences.

Export only de-identified analytic fields. Do not copy raw reports, reviewer decisions or
rationales, reproduction details, ground-truth criteria or restricted join maps. Opaque
defect identity analysis is opt-in. Render portable static documents with local data,
HTML escaping and CSV formula protection.

## Consequences

- Changes to benchmark, environment or arm configuration make previous result digests
  stale and require a new evaluation revision.
- Existing historical contracts remain valid; older results require explicit re-evaluation
  before P3 analysis.
- Small samples remain descriptive. No statistical power, causal or generalized
  effectiveness claim is produced.
- Result digests and output schemas improve traceability but do not prove truth,
  reviewer independence or evidence authenticity.
