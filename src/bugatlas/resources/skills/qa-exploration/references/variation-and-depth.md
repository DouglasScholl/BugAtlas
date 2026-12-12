# Variation and depth

A passing representative establishes only the condition you ran.

## Choosing variations

- **Equivalence classes**: pick representatives that could behave differently (a current record and a legacy one, empty and populated).
- **Boundaries**: use documented or observed limits and their neighbors only when the unit and precision are known. Otherwise treat the limit as a question.
- **Conditional behavior**: change one controlling field while holding the entity and other state fixed.
- **Derived values**: compare the shown or saved result with an independent calculation only when inputs, formula, rounding and completion point are known.
- **State and sequence**: compare valid transitions or equivalent orders of steps when the intended final state is stated.
- **Persistence**: compare the same entity after the documented save point, a reopen or the destination workflow. A success banner is not a durable read.
- **Alternative routes**: compare two paths for the same intent on comparable state.

Use one or two useful contrasts. Combine factors only when an interaction is plausible and the budget allows. Record the exact values and outcomes; unexecuted variations stay untested.

## Plan format

```text
Question: Does changing the category leave an invalid subcategory selected?
Change: category A to B on the same disposable draft.
Hold constant: other fields, record, role.
Compare: the current selection and the reopened saved pair.
Oracle: product note says only a valid pair may be saved.
Evidence: before, validation message, reopened view.
Stop: one change and one read-back; no external submit.
```

## Depth ladder

| Level | Focus |
| --- | --- |
| 1 Basic function | One operation and its immediate result |
| 2 Boundaries and persistence | Limits, durable state, consistency after reload |
| 3 Feature interaction | A change in one feature and its effect on another |
| 4 Business invariant | A rule across views, calculations or transitions |
| 5 Time and recovery | Elapsed time, interruption, restoration, within scope |

Go deeper when the objective, context and budget support a discriminating question. Prefer a short test with a clear comparison to an expensive sequence with no decision value. Keep budget for reproducing suspicious results.

## Technical signals

Network and console signals are checkpoints, not a routine after every click. Inspect them after meaningful operations when the host exposes them. Do not repeat side effects only to produce a signal.
