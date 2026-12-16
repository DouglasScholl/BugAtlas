# Post-diagnosis fixes evaluation (TASK-070)

Four causes found while diagnosing a routine-3 session were reproduced on **fictional**
fixtures and fixed. No transcript, database, appliance or corporate system was used or
touched; the original data stays with the operator. The reproductions follow the written
diagnosis only.

## What is and is not measured

- Fixtures are synthetic ("Surveys", "Periods"). The numbers show planner and registration
  behaviour, not that agents find more real defects.
- "Before" is the base checkout (`897cec4`); "after" is the PR head. Same fixtures.

## Reproductions

| # | Cause | Before | After |
| --- | --- | --- | --- |
| 1 | A follow-up repeats a suspicion with the same class and title | 2 findings, 2 suspected gaps | 1 finding (note "Seen again in INV-…" attached), 1 gap; both investigations kept |
| 1b | A follow-up with another title | 2 findings | 2 findings (unchanged, by design) |
| 1c | Two follow-ups of one parent in one batch (review P2, session service level; the routine tools reject a repeated candidate) | second note overwrote the first (1 of 2 notes, both orders) | both notes kept in batch order; a rejected batch changes no note and no revision |
| 2 | `import` vetoed, `export` outside the target's operations | `SEC-004` offers "import of a policy file"; `UNIV-007` asks to "Export synthetic records…" and loses its inspection branch; `UNIV-001` lists "export" as an authorized surface | `SEC-004` keeps "change through API" and "bulk enable or disable"; `UNIV-007` keeps only "Inspect the file against the screen values."; `UNIV-001` reads "(list, detail, search, API)" |
| 3 | Discovery cites observations saved without labels; the label is only on the outcome | Batch rejected (`invalid_discovery_evidence`), no ref named | Accepted; observation unchanged; with no label anywhere the rejection says the outcome cites none and names `…discovery.evidence`; a label bound to another component still fails with `evidence_surface_mismatch` |
| 4 | Relation between observations without `entity_id` | `fact_key` `None` | stable key from subject and surface; the same relation is one candidate (`duplicate_count` now includes fact-level collapses) |

## Reproduce

```bash
uv run pytest tests/integration/test_post_diagnosis_stdio.py tests/unit/test_post_diagnosis_planner.py
git stash push -- src   # "before": the STDIO tests fail on cases 1 and 3, the unit file cannot import
```

## Decisions and limits

- Authorization is never widened: only vetoed or unauthorized operations are removed from
  text. A veto word such as `send_email` also removes other "send" steps (conservative).
- "remove" only counts when `delete` is explicitly vetoed; it is ambiguous otherwise.
- Saved observations and earlier findings are never rewritten. The follow-up's evidence stays on
  its own investigation; only a `limitations` note is appended to the parent's finding.
- The label from the outcome is opaque and may close as `unverified`, as before.
