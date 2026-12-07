# Knowledge review

Automated validation checks the YAML representation, schemas, taxonomy values, identity conventions and cross-references. Human semantic review evaluates whether the guidance is correct, distinct and useful in practice. Use the production catalog test to confirm the initial category coverage and the CLI to report file and field diagnostics.

| Criterion | Review question |
| --- | --- |
| Distinctness | Does the failure mechanism or reasoning strategy justify a separate ID? Could an existing record cover it with a condition or counterexample? |
| Technical correctness | Are the mechanism, lifecycle and observable outcomes plausible, and can a controlled fixture demonstrate them? |
| Practical applicability | Can a tester tell which products and scenarios benefit from the entry? |
| Clarity | Are actor, action, state and observation specific and understandable? |
| Context awareness | Are prerequisites, disqualifiers and actual contextual severity accounted for? |
| Actionable exploration | Is there a small experiment that can discriminate between plausible explanations? |
| Test oracle | Is the basis independent where practical, and does it address uncertainty and application-specific policy? |
| Evidence | Could another tester reproduce and compare the result using the proposed sanitized evidence? |
| False positives | Does the entry name a concrete legitimate explanation and a way to check it? |
| Safety | Are permissions, synthetic fixtures, action scope, side effects and resource use bounded? |
| Reference accuracy | Does the source support the cited method, and is any licensed reuse properly attributed? |
| Token efficiency | Does each field add information that helps select, perform or interpret an investigation? |

Review entries in the PR by ID. Record source verification, fixture observations or rationale, reviewer identity and unresolved questions. For a shared mechanism, inspect linked records together. Check the exact source and its terms before reusing material. Write original scenarios and wording. Keep company-specific behavior, customer data, proprietary catalogs, training content, credentials and uncontrolled execution instructions out of contributions.

## Initial catalog review status

The original 100 defect patterns and 25 heuristics, plus the IMP-028 additions (two patterns and one heuristic), are AI-authored original formulations and carry `needs_human_review`. Automated checks validate structure and consistency. A person's independent QA review and fixture exercise are still needed to verify technical applicability, oracle assumptions and source attribution. Prioritize high-risk defaults and scenarios involving concurrent effects, temporal rules, delegated workflows, accessibility criteria and runtime-signal interpretation.

Examples can make an unverified product assumption sound definitive. Treat an entry as a starting hypothesis and seek independently observable evidence. Reassess default risk against the application's impact and contract. Use the exact applicable WCAG criterion and a supported interaction mode when reviewing accessibility entries.

## Phase 02.1 review

Categories guide discovery. Explicit links record curated applicability across categories.
The following dispositions are a static review of the integrated Phase 02 catalog.

| Pattern | Original heuristic | Disposition |
| --- | --- | --- |
| DATA-011 | HEUR-011 | Keep. The contract preserves item order after an update, so compare the ordered IDs as well as membership. |
| TIME-001 | HEUR-019 | Keep. Convert the local day to an instant interval independently of the report and compare fixture membership. |
| TIME-003 | HEUR-019 | Keep. Compute the start of the day after the inclusive end date independently and compare the boundary records. |
| FILE-005 | HEUR-019 | Keep. Derive expected export membership from the requested scope and compare it with the exported IDs. |
| INPUT-003 | HEUR-005 | Keep. A fresh read after the completion point helps tell persisted zero apart from display normalization. |
| SYNC-004 | HEUR-015 | Keep. A contract partition for unknown external values distinguishes them from declared terminal states. |
| ROLE-001 | HEUR-014 | Keep. Compare the same synthetic actor before and after an authorized grant and its propagation window. |
| ROLE-002 | HEUR-013 | Keep. A fresh authorized view after the documented settling point helps distinguish a transient switch from persistent state. |
| ROLE-004 | HEUR-013 | Keep. Compare the assigned record and reviewer queue after the documented settling point. |
| RECOV-005 | HEUR-011 | Replace with HEUR-013. Separate repeated attempts from repeated durable effects after retry. Item ordering is incidental to this failure. |
| RECOV-006 | HEUR-004 | Keep. Compare a newly opened view and the previously disabled control under the same recovered service state. |
| RECOV-007 | HEUR-019 | Keep. Compare the documented resume position against the independently recorded completed steps. |
| SEARCH-001 | HEUR-013 | Keep. Compare the restored view immediately and after settlement to separate a transient display from sustained divergence. |
| SEARCH-006 | HEUR-019 | Keep. Determine expected selection membership independently from the new applied filter. |
| SEARCH-008 | HEUR-017 | Keep. Trace the deleted fixture out of the result set and follow the surviving IDs across pages. |
| STATE-007 | HEUR-019 | Keep. Compare the current review revision with the recorded decision history to identify stale state. |
| STATE-008 | HEUR-018 | Keep. Archive and restore should preserve the identity and state of ineligible or unaffected records under the documented contract. |

### Priority observations

| IDs | Contract and expected evidence | Observed in a local synthetic fixture |
| --- | --- | --- |
| DATA-001 | Compare an authoritative read after final completion and documented read lag with both submitted markers. | A temporary pre-completion read returned both old values. After a simulated partial commit, the fresh read returned one new value and one old value. |
| RACE-002, RECOV-001 | Under one effect per intent, compare a replay while the request is pending with a replay after a durable commit whose acknowledgment was discarded. | Sequential fixture replays through a uniqueness guard each retained one record. The fixture did not simulate real concurrency or a transport interruption. |
| HEUR-005, HEUR-006 | Distinguish a fresh durability check from independent reconciliation of a success claim. | For HEUR-006, the independent fixture result omitted one of two reported item IDs. HEUR-005 received static review of its fresh-session example. |
| TIME-002 | An explicitly chosen repeated-hour occurrence should resolve to its own instant. | The same clock label with synthetic offsets of minus four and minus five hours mapped to instants one hour apart. The fixture used fixed offsets. |
| RECOV-005 | Count observable effects per row after retry settlement. | Static review distinguished repeated internal attempts from repeated durable effects. |
| UI-006 | Check whether the required action remains reachable under the applicable Reflow criterion and its layout exception. | Static review identified the relevant conditions. Browser and assistive-input exercise remains pending. |

The fixtures used Python's standard library and synthetic data. They exercise the reasoning in
the entries. Product behavior, source attribution, accessibility observations, and independent
human review remain pending. The records retain `needs_human_review`. For future relevance
scoring, consider excluding generic risk rationales and standard safety boilerplate from indexed
text while preserving those fields for presentation and review.
