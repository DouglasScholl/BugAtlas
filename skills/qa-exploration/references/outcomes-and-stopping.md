# Outcomes and stopping

## Outcome vocabulary

| Outcome | Use when |
| --- | --- |
| Passed | The exact variations ran and matched the expectation |
| Suspected defect | A contradiction exists but the oracle or reproduction is weak |
| Confirmed defect | A reproducible contradiction of a sourced oracle, with evidence |
| Blocked | A prerequisite or limit stopped the test; say what must change |
| Inconclusive | Results conflict or cannot be explained |

Also say not applicable or requirement ambiguity when true. Never require a defect for a useful session.

## Writing an outcome

State the target, starting conditions, exact variations executed (not those only proposed), expected and actual results, completion point, evidence and limits. Report unusual or undocumented behavior as an observation, not a defect.

## Closing review

Before ending, give each relevant dimension a short disposition: explored, out of scope, blocked, deferred or inapplicable.

| Dimension | Question |
| --- | --- |
| Lifecycle | Existing, new and changed data considered? |
| State | A meaningful transition and its effects? |
| Relationships | A dependency or alternate route checked? |
| Boundaries and recovery | An applicable limit or interruption considered? |
| Persistence | Verified after the save point by reopening? |
| Alternatives | Cache, setup, delay or intended behavior ruled out? |
| Unexplored | Is every consequential gap visible? |

These are prompts, not quotas for actions, scenarios or bugs.

## Stopping

Separate these facts: the session ended, planned work is resolved, suggestions are exhausted, discovery is incomplete, budget remains, and why you stopped. An empty list of ideas does not mean the product is explored. Unused suggestions are not pending work and are no reason to continue.

Stop when asked, when authorization ends, when the budget is spent, or when a blocker prevents progress. Pause on unexpected redirects or side effects and ask before resuming. Finish early when the objective is reasonably met or remaining work has little value, with gaps stated. With budget left and new facts since your last look, one compact review of remaining gaps may change that decision; skip it when restoration needs the budget, nothing changed, or the operator asked to stop. Unknown external telemetry is unknown, not zero. When the budget is spent, summarize with existing evidence and list follow-ups instead of spending more actions.

## Coverage language

Describe coverage only by what was exercised and under which conditions. Do not give a percentage. Say plainly what was not examined.
