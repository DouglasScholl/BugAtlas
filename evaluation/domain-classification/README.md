# Domain classification evaluation (TASK-071)

Offline, synthetic and fictional. It measures this implementation on these scenarios; it
does **not** show practical effectiveness on real systems.

```bash
uv run --locked python evaluation/domain-classification/run.py dev
uv run --locked python evaluation/domain-classification/run.py reserved
```

`dev` (12 scenarios) was used while writing the classifier and the planner. `reserved`
(12 scenarios) was written before the first tuning run and executed **once** on the frozen
model; its output is `results-reserved.json`. The model was not changed afterwards.

Kinds: basic, hybrid, unknown, ambiguous, contradictory, synonym (other names or language),
negative (no defect). The baseline is the previous lexical `classify` over the same catalog;
the "before" for recommendations is no relation candidates.

## Results

| Measure | dev | reserved |
| --- | --- | --- |
| Label precision, evidence / baseline | 1.00 / 0.91 | 0.86 / 0.92 |
| Label recall and coverage, evidence / baseline | 1.00 / 1.00 | 1.00 / 0.92 |
| Insufficient evidence decided correctly | 12/12 | 12/12 |
| Declared label without evidence flagged | 1/1 | 0/0 |
| Relation checks offered / required ones found | 13 / 4 of 4 | 8 / 1 of 1 |
| Offered checks labelled plausible by the author | 11 of 13 | 1 of 8 (7 not labelled) |
| Duplicate checks | 0 | 0 |
| Mutating steps under a veto | 0 | 0 |
| Brief bytes (12 scenarios), baseline -> evidence | 9,175 -> 9,298 (+1.3%) | 7,673 -> 8,297 (+8.1%) |

MCP STDIO (`evaluation/exploratory-intelligence/harness.py`, dev set): 26 calls, 0 rejected,
all summary checks unchanged, response bytes 31,336 -> 32,951 (+5.2%), tool schemas
unchanged at 7,352 B.

## Limitations

- The expected labels, acceptable neighbours and plausible relations are the author's
  judgment. In `reserved`, seven offered checks are structural reference checks between
  entities that were really observed; they were **not** judged, so "1 of 8 plausible" is a
  floor, not a precision estimate.
- The reserved set found one false label (`billing_subscriptions` on a procurement
  scenario, from generic words such as invoice and renewal) and the classifier did not beat
  the baseline on precision there. Not corrected, so the set stays unused for tuning.
- The baseline already required two distinct concepts; the gain is mainly explanation,
  contradictory evidence (absent observations) and declared-without-evidence, not raw labels.
- Twelve scenarios per set cannot support rates; a few observations move the figures.
- Fictional text mirrors the catalog's own vocabulary; real products may name things
  differently. No corporate environment or real pilot was used.
