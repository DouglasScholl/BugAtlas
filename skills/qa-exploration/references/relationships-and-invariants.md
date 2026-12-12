# Relationships and invariants

Build a small, provenance-aware working model of the authorized application. Refine it after every material result.

## What to capture

- Entities and their attributes, units and formats you actually saw.
- Operations: read, search, filter, sort, create, edit, submit, transition, export.
- Rules: stated limits, required fields, validation, permissions, derived values.
- States and transitions, and which operations each state allows.
- Where one fact appears in several places.

## Keep claims apart

| Kind | Meaning | Use |
| --- | --- | --- |
| Observed | You saw it while operating the application | Can support a comparison for the same entity and conditions |
| Requirement | A named source states it | Can support an expected result |
| Inferred | Your reading, with a confidence | A hypothesis only |
| Absent | You looked and did not find it (note where) | A gap, not a defect |
| Unknown | Not examined | Say so |

An observed capability does not authorize use. A catalog or checklist idea is a possibility until the application shows the prerequisite.

## Relationship types worth looking for

- **Shared data**: the same record in a list, a detail view and a summary.
- **Parent and child**: deleting, editing or filtering a parent and what happens to children.
- **Dependent attribute**: a choice that limits another choice.
- **Derived calculation**: totals, tax, discounts, counters, rounding.
- **State-dependent operation**: an action enabled or blocked by status.
- **Persistence across features**: saved here, visible there, after reload.
- **Configuration dependence**: a setting that changes behavior elsewhere.
- **Workflow transfer**: data moved between steps or screens.
- **Business constraint**: uniqueness, ordering, limits across records.
- **Operation sequence**: order of steps changing the end state.

## From relationship to invariant

State the relationship as something that must stay true, with its source: "the list counter equals the number of listed rows (the label says so)". Then design a test that could break it. If no source or observation supports the invariant, record it as an unresolved question rather than a rule.
