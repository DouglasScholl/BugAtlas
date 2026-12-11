# Outcomes and finalization

## Classify only what evidence supports

For technical evidence, record the associated action, sanitized method/route, status or failure category, short response summary, sanitized console text, relative sequence/time, visible result, reproduction conditions and genuine evidence handle when available. Keep credentials, authorization headers, cookies, session tokens, personal information and unnecessary request/response bodies out of session records. Separate captured observations from inference. State when network or console capability was unavailable or uninspected; do not claim that no errors occurred.

- **Confirmed defect:** reproducible contradiction of an applicable oracle with sufficient evidence.
- **Suspected defect:** credible anomaly, but oracle, reproduction, or evidence is incomplete.
- **Passed:** the exact executed conditions met the stated comparison. Untested proposals remain untested.
- **Blocked:** a prerequisite, permission, or environment capability prevents execution; retry only after the relevant prerequisite changes.
- **Inconclusive:** execution occurred, but evidence or an applicable oracle cannot settle the result.
- **Not applicable / deferred:** state the reason; deferred work remains unresolved.

## Batch example

This fictional `outcomes` payload reports one passed variation and one suspicious variation. Replace candidate IDs with IDs returned by the current `explore_next` response, and evidence handles with handles for artifacts that actually exist. These placeholders are not registered candidates and must not be submitted unchanged.

```json
{
  "outcomes": [
    {"candidate_id":"HYP-000000000000000000000000","outcome":"passed","observations":["The saved title matched after reopen for the single tested value."],"executed_variations":["VAR-00000000000000000000"],"evidence":[{"reference":"title-before-1","observation":"Synthetic ticket title before save."},{"reference":"title-after-1","observation":"Same synthetic ticket title after reopen."}],"interactions":4,"agent_effort_seconds":42},
    {"candidate_id":"HYP-000000000000000000000001","outcome":"suspected_defect","observations":["The dependent value remained visible after its controlling field changed; rule applicability needs reproduction."],"executed_variations":["VAR-00000000000000000001"],"evidence":[{"reference":"dependent-field-3","observation":"Synthetic draft showed the prior dependent value after the controlling field changed."}],"interactions":3,"agent_effort_seconds":38}
  ]
}
```

The enclosing `record_outcomes` request also needs the current `session_id`, `expected_revision`, and a fresh `request_id`. Every outcome requires one or more `observations`; `evidence` items are objects with `reference` and `observation`. `summary` is not an accepted field. Submit several outcomes together using the live schema. Include only variations that were executed, observed effort, genuine sanitized evidence handles that show the asserted result on the investigated surface, and new observations where useful. A transition needs evidence of each asserted state. A handle attached only to another target's observations is rejected; for `completed_discovery`, omit `evidence` to reuse the handles attached to the cited observations. A successful write receipt confirms persistence, not correctness of the reported observation.

## Finish and coverage

Call `finish_exploration` with the latest revision. Review its checkpoint and unresolved pages. Resolve or acknowledge unresolved work intentionally; do not claim an unreturned page is complete. Use additional report pages or details only when pagination says more exists or a decision requires it.

Describe independent dimensions separately: observed features, registered entity/operation opportunities, functional relationships, failure mechanisms, executed variations, and evaluated hypotheses. Include denominators and limitations when material. None means all application behavior is covered. Preserve unknown areas and state why work stopped. Zero confirmed defects is a valid outcome.
