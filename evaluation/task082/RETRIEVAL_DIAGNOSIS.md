# TASK-082: diagnosis of retrieval misses and wrong abstentions

Diagnosis only. The ranking algorithm, Skills and activation were **not**
changed. Reproduce with:

```bash
python -m evaluation.task082.diagnose --root . --contexts evaluation/task082/contexts_validation.json --output evaluation/task082/results/diagnosis-branch-l3.json
```

The script reruns each validation context with the off-by-default retrieval
trace. It then records where each expected pattern stopped in the funnel:

`retrieved (score, shared stems) → strong (≥ 2 shared stems) → anchored → candidate → ranked → cut by limit → cut by bytes → shown`

Expected patterns come from the frozen `contexts_validation.json`. The engine's
output is never treated as the expected answer.

## Catalog-expected misses (13 of 16 rows, 21 expected patterns)

| Stage where the expected pattern stopped | Patterns | Rows |
|---|---|---|
| Not retrieved: no applicable result above the minimum score | 17 | V01, V02, V04, V06, V07, V08, V11, V12, V14, V17, V19, V22 |
| Retrieved on structure (score 89–100) but **0 shared stems**, so the anchor gate stopped it | 4 | V01 STATE-010, V10 UI-009, V12 RULE-008, V17 SEARCH-001 |
| Strong but dropped, not anchored, cut by `limit` or by the byte ceiling | **0** | — |

Causes:

1. **Vocabulary gap, symptom versus mechanism (main cause).** For 15 of the 17
   unretrieved patterns, the facts share **no** stem with the pattern text. The
   other two share one stem (`fil`, `pric`).
   - The facts describe what the tester sees: "balance", "Cancel button",
     "blocked list", "allowed list".
   - The patterns name the mechanism: "reversal uses original terms",
     "overlapping rules … precedence".
   - Example: V01 expects RULE-009 (reversal). The fact stems are
     `appro, balan, reque, retur…` and the pattern's are
     `rever, origi, term, refun…`, with an empty intersection.
2. **Portuguese contexts never hit: 0/6, against 3/10 in English.** The catalog
   is written in English. Only cognates get through (`retorna`→`retur`,
   `validade`→`valid`).
   - In V07, the decisive clue ("a tela **não** diz qual lista prevalece") sits
     in a negated clause, so it never counts as affirmed, even for a cue close
     to "precedence".
3. **The anchor gate works as designed.** The 4 structural hits share no word
   with the facts. Letting them through would make any surface offer its
   generic patterns. That is the behaviour TASK-081 removed.
4. **Ceilings are not the cause.** `limit` and the 450/2500-byte ceilings cut no
   expected pattern (0 patterns, consistent with "outside the cut 0/16").

## Wrong abstentions (3 of 8 abstention rows got a catalog offer)

| Row | Offered | Shared stems that passed the gate | Why it is wrong |
|---|---|---|---|
| V03 | TIME-007 | `mov`, `view` ("moved", "day view") | The facts state there is no time zone and no series. The overlap is two generic words. |
| V24 | RACE-002, DATA-011 | `docum`, `user` | The account cannot change other users, and roles are documented. The stems are generic. |
| V29 | RULE-012 | `retur`, `valid` ("retorna", "validade") | False cognate: *validade* is an expiry date, not validation. The objective and plan forbid writes. |

Cause: the anchor gate counts stems without weighting them. Two **common,
low-information** stems are enough to pass. Negated facts ("no time zone")
do not block a pattern that depends on the negated thing.

The other abstention rows mostly receive **domain** offers (7/8 with some
offer), not catalog ones. This is by design (domain rules are shown with their
origin), but abstention metrics should count them separately.

## Candidate follow-ups (not in this PR, each to be proven with the trace first)

- Weight shared stems (IDF over the catalog), so generic stems such as `user`,
  `view`, `docum` and `valid` cannot anchor alone.
- Add symptom vocabulary to the patterns, as aliases in the catalog,
  benchmarked on TASK-081 holdout and dev as well as the 29 new contexts.
- Portuguese: a small bilingual glossary for mechanism terms
  (*prevalece/precedência*, *estorno/reversal*), and a guard for false
  cognates.
- Let a negated fact veto the patterns that depend on what it denies.

Each of these changes ranking and must be measured on all three sets. None is
needed for this PR's goal (recoverability and explanation).
