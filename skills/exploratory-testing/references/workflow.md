# Workflow and session-local record

Start with authorization and enough context to identify promising investigations. When using a persistent session, prefer `start_exploration`, `explore_next`, `record_outcomes` and `finish_exploration`. Cycle through observe, map, prioritize, investigate, evaluate, and discover again when candidates are absent, context is incomplete, or relationships and states remain unexplored. Completing every registered investigation is not proof that exploration is complete. Submit compact observation batches, inspect only candidate details that can change a decision, and generate hypotheses only for a grounded unresolved interaction. After meaningful actions and observations, record actual outcomes and select from changed uncertainty and coverage gaps. Reuse prior retrieval when context is unchanged. A passed result informs the next choice; a suspicious one prompts focused validation. Do not repeat a recommendation without new information. Review gaps and report when a stop condition applies.

For a short session, choose a few high-value investigations after a compact context pass. Execute and evaluate each, adapt from the result, and keep feasible room for validation and reporting. Do not use fixed budget percentages or continue to meet a defect quota. Track browser interactions separately from BugAtlas administrative calls and planner-estimated effort; BugAtlas cannot see independent Playwright calls.

Maintain short records in conversation or approved temporary storage. Keep sanitized references to evidence and omit raw sensitive data. Compare target, hypothesis and conditions before repeating a test. Repeat when reproduction or a new variable would change confidence.

| Field | What to record |
| --- | --- |
| Investigation ID | A stable session-local label such as I-02 |
| Target | Feature, starting state and relevant conditions |
| Hypothesis | A prediction and the observation that would disprove it |
| Knowledge | IDs actually applied, or none |
| Oracle | Requirement, contract or applicable comparison and its limits |
| Observations | Action, completion point, observed state and pertinent data |
| Outcome | Passed, confirmed defect, suspected defect, inconclusive, blocked, not applicable or deferred |
| Evidence | Sanitized references with a short explanation, or unavailable |
| Follow-up | A discriminating check, question, unresolved risk or none |

Use passed only for a check that met its oracle under the recorded conditions. Use blocked for an unavailable prerequisite, not applicable when the test condition does not apply, and deferred when it remains useful but does not fit this session.
