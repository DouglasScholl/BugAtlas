# Oracles and evidence

## Oracle hierarchy

1. An applicable stated requirement or documented rule supports an expected result.
2. A directly observed relationship supports a limited comparison for the same entity and conditions. One example is not universal behavior.
3. An inferred expectation is a hypothesis; give its confidence and do not confirm a defect on it alone.
4. If source, applicability, completion point or comparison is unknown, the outcome is suspected, inconclusive or a requirement question.

## Reproduction record

Keep: the first symptom and where it came from, environment and target, the record or alias, preconditions and controlled data, the exact input or sequence, expected and actual results, the completion point, alternatives you checked, times when material, and evidence.

Check innocent explanations: cache or refresh delay, fixture setup, documented asynchronous work, intended behavior, a different user role, a different record state.

For intermittent behavior, keep each attempt's conditions and result. A later pass does not erase an earlier failure; it changes confidence and impact.

## Runtime signals

Server errors, unexpected client errors during a valid operation, success statuses with visible failure, contradictions between screen and response, relevant script exceptions, and missing completion are leads. Expected validation errors, cancellations, polling, retries, third-party noise and environment failures can be innocent. A missing network entry does not prove nothing was sent. Never replay requests, probe endpoints, bypass permissions or inject faults.

## Evidence

- Cite only evidence that actually exists and shows the claim, on the surface investigated.
- Use short local labels. No paths, secrets, personal data or credentials.
- State what each item shows.
- Tool bookkeeping that associates a label with a result does not prove the content was inspected. Do not claim it did.

## Classification

Confirm only when a reproducible result contradicts an applicable oracle and evidence is sufficient. Do not assign a root cause without separate evidence. Impact and confidence are separate judgments.
