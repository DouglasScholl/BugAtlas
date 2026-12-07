# Outcomes and finalization

## Classify only what evidence supports

- **Confirmed defect:** reproducible contradiction of an applicable oracle with sufficient evidence.
- **Suspected defect:** credible anomaly, but oracle, reproduction, or evidence is incomplete.
- **Passed:** the exact executed conditions met the stated comparison. Untested proposals remain untested.
- **Blocked:** a prerequisite, permission, or environment capability prevents execution; retry only after the relevant prerequisite changes.
- **Inconclusive:** execution occurred, but evidence or an applicable oracle cannot settle the result.
- **Not applicable / deferred:** state the reason; deferred work remains unresolved.

## Batch example

This fictional example reports one passed variation and one suspicious variation. Replace the labels, IDs, and evidence handles with values actually returned or observed. Never copy them as if executed.

```json
{
  "outcomes": [
    {"investigation_id":"returned-id-1","outcome":"passed","executed_variations":["variation-id-1"],"evidence":["real-handle-before","real-handle-after"],"summary":"The saved title matched after reopen for the single tested value."},
    {"investigation_id":"returned-id-2","outcome":"suspected_defect","executed_variations":["variation-id-4"],"evidence":["real-handle-result"],"summary":"The dependent value remained visible after its controlling field changed; rule applicability needs reproduction."}
  ]
}
```

Submit several outcomes together using the live schema. Include only variations that were executed, observed effort, genuine sanitized evidence handles, and new observations where useful. A successful write receipt confirms persistence, not correctness of the reported observation.

## Finish and coverage

Call `finish_exploration` with the latest revision. Review its checkpoint and unresolved pages. Resolve or acknowledge unresolved work intentionally; do not claim an unreturned page is complete. Use additional report pages or details only when pagination says more exists or a decision requires it.

Describe independent dimensions separately: observed features, registered entity/operation opportunities, functional relationships, failure mechanisms, executed variations, and evaluated hypotheses. Include denominators and limitations when material. None means all application behavior is covered. Preserve unknown areas and state why work stopped. Zero confirmed defects is a valid outcome.
