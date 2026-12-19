# TASK-081B: routine-3 catalog offers in Portuguese, evidence anchoring and budgets

Follow-up to [TASK_080B_REVIEW.md](TASK_080B_REVIEW.md) on PR #95 ("Make routine-3 offers reach
catalog patterns"). Everything below was measured locally with synthetic data; no external
application, appliance or pilot was used.

## What changed

| Area | Change |
| --- | --- |
| Portuguese readings | `reading_terms`: a curated, local PT→EN concept vocabulary (≈280 entries, exact forms or `prefix*`; no translation service, no model). A listed Portuguese word is read only through its concepts, so its crude stem cannot become a false friend (`lateral` → `later`). English words are never captured by a Portuguese key (unit test over every pattern's English text). |
| Negation and doubt | Clause-scoped, EN and PT: clauses split at punctuation and contrastive conjunctions (`but`, `mas`, `porém`, `embora`, …). A clause with a denial (`no`, `not`, `não`, `sem`, `nenhum`, `indisponível`, contractions such as `aren't`) or doubt (`maybe`, `talvez`, `possivelmente`) adds no evidence; Portuguese `no` ("no painel") is not a denial in a Portuguese clause. Negative capabilities are never inferred. |
| Evidence anchoring | The anchor is the reading of a covered surface that shares the most distinctive stems with the pattern (newest first on ties), not the newest reading; no supporting reading on the same target, no anchor; the supporting reading is cited when it is not the anchor (≤ 2 citations). |
| Truncation | The retrieval text keeps the newest readings (1,000 characters, each reading ≤ 250), instead of clipping the newest text away. Locale cues and presumed capabilities now read every accent-folded word, not the first 32 tokens of the query (this blocked C16 and dev D15). |
| Usefulness after EVIDENCE_ONLY | The evidence-only steps quote the pattern's documented expectation as the comparison basis ("Compare the cited reading with the documented expectation: …"); still no authored exploration and no step that starts with an unauthorized operation (authorization matrix test, compact and detail, EN and PT). |
| Budgets | A conditional catalog offer reached 505 B and a five-item shortlist 2,908 B, past the R2 limits (450 / 2,500). `brief()` now cuts `check`, then `title`, only when an item would exceed 450 B. Over 2,500 B the shortlist response first leaves out the context's open questions (`discover`, then `unknown`; the facts stay, as on a save-only call) and only then its lowest-ranked offers (before they are recorded as offered). Main already exceeded the shortlist ceiling (dev D01 2,510 B; the TASK-074 shared-data journey 2,529 B). |
| Diagnosability | `hypothesis_planner.PLANNER_TRACE` (None by default; development only) records retrieved → strong → anchored → dropped (reason) → candidate, with pattern ids, scores and stems only. No MCP tool, no telemetry. |

No pattern was added or translated; no public contract field changed; thresholds stay at score 75,
two shared stems, top 3.

## Portuguese diagnosis (C11, C15, C16)

Funnel trace of each TASK-080B Portuguese context against an English equivalent
(`contexts_c080b_pairs.json`), on the code received in #95:

| Context | Where PT and EN diverged | Cause | Now |
| --- | --- | --- | --- |
| C11 UI-011 | strong match: PT shared only `dialo`, EN `dialo, secon` | `segundo` had no concept | UI-011 first, PT and EN |
| C15 RULE-003 | neither language: never a strong match | the only fact is a requirement with no observed operation, and it states whole-quantity volume pricing, RULE-003's own exclusion | correct abstention in both |
| C16 DATA-021 | PT strong and anchored, then dropped by the locale gate; EN not strong (`shar` only) | locale cues were English only and limited to the first 32 tokens; English language names had no concept | DATA-021 first, PT and EN |

## Reclassification of the 19 TASK-080B contexts

| Context | Class | First offer (limit 1, final) | Note |
| --- | --- | --- | --- |
| C01 | CATALOG_EXPECTED | RULE-009 ready | |
| C02 | CONDITIONAL_EXPECTED | domain; STATE-014 conditional second | `parent_lifecycle_operation` not evidenced |
| C03 | CATALOG_EXPECTED | DATA-020 ready | |
| C04 | INSUFFICIENT_INFORMATION | none | one structural reading, no symptom |
| C05 | EITHER_ACCEPTABLE | domain; SEARCH-001 (direct) second | SEARCH-007 recipe is on `search_field` |
| C06 | EITHER_ACCEPTABLE | STATE-001 ready | STATE-007 fits the requirement better but needs an observed reopen or approval (only `read` was observed); not forced |
| C07 | ABSTAIN_EXPECTED | none | |
| C08 | CATALOG_EXPECTED | TIME-001 ready | |
| C09 | DYNAMIC_PREFERRED | domain | only `saving` is shared with RACE-007 |
| C10 | CATALOG_EXPECTED | INPUT-002 ready | |
| C11 | CATALOG_EXPECTED | UI-011 ready | new |
| C12 | ABSTAIN_EXPECTED | none | |
| C13 | ABSTAIN_EXPECTED | none | |
| C14 | ABSTAIN_EXPECTED | none | |
| C15 | INSUFFICIENT_INFORMATION | none | see above |
| C16 | CATALOG_EXPECTED | DATA-021 ready | new |
| C17 | CONDITIONAL_EXPECTED | domain; SEARCH-007 conditional second | `read` not observed on the filter |
| C18 | DYNAMIC_PREFERRED | domain | STATE-004's recipe needs an operation the plan does not authorize |
| C19 | CATALOG_EXPECTED | DATA-020 ready | |

## Independent evaluation

`contexts_dev.json` (22) and `contexts_holdout.json` (26) were written by a separate agent that did
not read the planner, the scoring code, earlier evaluations or the planner docs, with expectations
registered before any run: 15 PT/EN pairs (7 dev, 8 holdout, never split), 22 pt, 22 en, 4 mixed;
classes CATALOG 18, CONDITIONAL 4, ABSTAIN 13, EITHER 5, DYNAMIC 4, INSUFFICIENT 4. Development
changes were checked on dev only; the holdout was run once, on the final code, for each version.
`funnel.py` scores the first three offers (results in `evaluation/task081b/results/`).

"Catalog-expected" means CATALOG_EXPECTED or CONDITIONAL_EXPECTED. Precision is over contexts with
a catalog offer: an expected pattern offered and no forbidden one.

| Metric | Main after #94 | #95 received | #95 final |
| --- | --- | --- | --- |
| Dev hit@1 | 0/12 | 2/12 | 3/12 |
| Dev hit@3 | 0/12 | 4/12 | 7/12 |
| Dev precision | 0/1 | 4/8 | 7/8 |
| Dev incompatible offers | 0/22 | 1/22 | 0/22 |
| Dev correct abstentions | 7/7 | 4/7 | 7/7 |
| Dev pair parity | 7/7 (all misses) | 4/7 | 7/7 |
| Dev hit@3 en / pt | 0/5 / 0/6 | 4/5 / 0/6 | 3/5 / 4/6 |
| Holdout hit@1 | 0/10 | 4/10 | 5/10 |
| Holdout hit@3 | 0/10 | 7/10 | 8/10 |
| Holdout precision | 0/2 | 10/15 | 11/15 |
| Holdout incompatible offers | 0/26 | 0/26 | 1/26 |
| Holdout correct abstentions | 6/6 | 3/6 | 4/6 |
| Holdout pair parity | 8/8 (all misses) | 7/8 | 8/8 |
| Holdout hit@3 en / pt | 0/4 / 0/5 | 4/4 / 3/5 | 4/4 / 4/5 |
| C11/C15/C16 + EN twins hit@1 | 0/6 | 1/6 | 4/6 (C15 pair correctly abstains) |
| C01–C19 catalog first offer | 0/19 | 6/19 | 8/19 |

Holdout misses, reported and not tuned (H20 and H26 were fixed later in [TASK-081C](TASK_081C_REVIEW.md) and are known regressions since):

* H26 (pt, abstain trap): STATE-015 offered although the reading documents its exclusion ("sem
  versões separadas"); the exclusion reaches the offer only as a "Stop if this exception applies"
  prerequisite. Exclusions are not yet matched against stated requirements.
* H20 (en, abstain trap): RECOV-013 offered third from the words of a template named "Refund
  request" in an area that states it has no payments.
* H17 (pt, conditional): TIME-010 not offered; the per-occurrence evidence is in a doubted clause
  ("talvez"), which the clause rule now discards by design.
* H24 (mixed, catalog): DATA-015 not offered; RULE-011 offered second.

### Threshold sensitivity (dev only)

| Variant | hit@1 | hit@3 | precision | incompatible | abstentions |
| --- | --- | --- | --- | --- | --- |
| base (75 / 2 / top 3 / 1,000) | 3/12 | 7/12 | 7/8 | 0/22 | 7/7 |
| score 65 | 3/12 | 7/12 | 7/9 | 0/22 | 6/7 |
| score 85 | 3/12 | 4/12 | 4/5 | 0/22 | 7/7 |
| 1 shared stem | 4/12 | 7/12 | 8/18 | 2/22 | 2/7 |
| 3 shared stems | 1/12 | 3/12 | 3/4 | 0/22 | 7/7 |
| top 1 | 3/12 | 6/12 | 6/8 | 0/22 | 7/7 |
| top 5 | 4/12 | 7/12 | 7/8 | 0/22 | 7/7 |
| text 500 / 1,500 | 3/12 | 7/12 | 7/8 | 0/22 | 7/7 |

The base sits on the front: one shared stem buys one hit@1 for ten false offers; top 5 gains one
hit@1 on 22 contexts, too little to change without more data.

## Budgets

The 450 B per-candidate figure is the R2 section 7 limit ("One candidate ≤ 450", in
[CONTEXT_BUDGETS.md](CONTEXT_BUDGETS.md), canonical copy supplied by the maintainer during R5, checked
by `evaluation/phase-r5/budgets.py`); it is a contract limit, not a TASK-080B choice.

| Measure (final) | Max | Limit |
| --- | --- | --- |
| explore_next limit 0 | 837 B | — |
| explore_next limit 1 | 1,617 B | 2,500 |
| explore_next limit 3 / 5 | 2,290 / 2,263 B | 2,500 |
| One offer, ready / conditional / Portuguese | 414 / 438 / 410 B | 450 |
| Detail | 2,120 B | 3,500 |
| record_outcomes after a limit-1 shortlist | 284 B | 700 |
| start / finish (stdio capture) | 686 / 950 B | 1,500 / 4,000 |

No measured context lost an offer to the ceiling: where a response passed 2,500 B, leaving out the
context questions was enough. Schema, Skill and fixed-scenario payload sizes
(`measure_budgets.py`) are identical to main.

## Reproduce

```bash
uv run --locked python evaluation/task081b/funnel.py evaluation/task081b/contexts_dev.json --trace
uv run --locked python evaluation/task080b/capture_routine3.py --output evaluation/task081b/routine3-capture.json
CAPTURE_LIMIT=5 uv run --locked python evaluation/task080b/capture_routine3.py --output evaluation/task081b/routine3-capture-limit5.json
uv run --locked python evaluation/task080b/capture_routine3.py --contexts evaluation/task081b/contexts_c080b_pairs.json --output evaluation/task081b/routine3-capture-pt-en.json
uv run --locked python evaluation/task081b/summarize_budgets.py
```

To measure another checkout, put its `src` first on `PYTHONPATH` (main and the received #95 head
were measured that way).
