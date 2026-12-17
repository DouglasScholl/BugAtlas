# Where to investigate — matched evaluation (TASK-074)

Fictional inventories only. No pilot data, appliance, Vault or operator text.

## Files

- `dev.json` — six development cases (the task's cases 1 to 5, case 2 in two variants).
- `reserved.json` — seven cases not used during development: another domain in English,
  Portuguese synonyms, permuted labels with reordered input, negative controls, inferred-only
  support, operator focus and mixed vocabulary.
- `criteria.json` — evaluator answers, kept apart from the agent-side inputs and committed
  (`cb4649d`) before the reserved cases were first run.
- `evaluate.py` — runs every case through three arms with the same inputs and scores them.
- `results-first-run.json` — the first run, kept unchanged. `results.json` — after the fix below.

```text
python evaluation/area-planning/evaluate.py --cases all --base <baseline checkout> --out results.json
```

## Arms

| Arm | Code | Path |
| --- | --- | --- |
| `before_explore` | baseline `a136e3f` | one session with every area in the plan, facts sent as observations, first `explore_next` offers |
| `after_explore` | this branch | the same path |
| `after_survey` | this branch, `--area-survey` | one `survey_areas` call with the same inventory |

## Rubric and denominators

- **Top-1 relevant**: the first suggested area is in the case's `relevant` set. Denominator: the
  ten cases with a non-empty `relevant` set.
- **Correct abstention**: no functional claim (no non-basic option, no candidate) where the
  criteria say a question is the right answer. Denominator: three cases.
- **Trivial in top 3**: suggestions on areas marked trivial (covered or low value), over all
  top-3 slots filled.
- **False positives**: suggestions on forbidden areas, `ready` claims on areas whose only
  support is inferred or uncertain, and functional claims where abstention is expected.
- **Calls and bytes**: tool calls and response bytes until the first suggestion list
  (structured content, UTF-8). Bytes are not tokens.
- **Calls to first useful suggestion**: mean calls in cases whose top 3 holds a relevant area.

## Results (13 cases: 6 dev, 7 reserved)

| Metric | before_explore | after_explore | after_survey (first run) | after_survey |
| --- | --- | --- | --- | --- |
| Top-1 relevant | 4/10 | 4/10 | 10/10 | 10/10 |
| Relevant area anywhere in top 3 | 4/10 | 4/10 | 10/10 | 10/10 |
| Correct abstentions | 2/3 | 2/3 | 3/3 | 3/3 |
| Trivial in top 3 | 2/10 | 2/10 | 6/31 | 1/25 |
| False positives | 1 | 1 | 1 | 0 |
| Refusals | 0 | 0 | 0 | 0 |
| Calls | 26 | 26 | 13 | 13 |
| Response bytes | 23,338 | 23,330 | 29,116 | 26,357 |
| Distinct areas in top 3 (mean) | 0.54 | 0.54 | 2.08 | 1.54 |
| Calls to first useful suggestion | 2.0 | 2.0 | 1.0 | 1.0 |

Split: before 2/4 dev and 2/6 reserved top-1 relevant; survey 4/4 dev and 6/6 reserved.

The explore path returns no candidate in 8 of 13 cases: with read-only plans the facts alone
anchor nothing, so the old path cannot say where to look (it is not designed to). Where it
answers, it concentrates (`stk` three times in `res-7`, `not` twice in `res-2`) or repeats a
covered area (`pol` in `dev-2` and `dev-2b`). `after_explore` equals `before_explore` here; its
changes concern evidence, details and coverage within a session (see below).

**First reserved run.** The survey padded the list with basic checks of trivial areas (6 of 31
slots) and kept `apr` in `dev-5` ready although its prerequisite was "not clear". The fix: a
basic check is shown only when nothing more informative is viable, and then once next to the
question; "não está claro"/"not clear" mark uncertainty. The padding was revealed by the
reserved cases, so for that property they are no longer unseen; both runs are kept.

**Misses.** `res-2` (synonyms) now lists only `not`: "janelas de atendimento" shown on a
"tela de confirmação" is not recognized as a multi-part composition, so `age` falls back to a
basic check and is not shown. The lexicon was not extended for it. `res-4` shows one basic
check together with the question (counted as one trivial slot).

## Other before/after controls (same tests on both checkouts)

| Test | baseline | this branch |
| --- | --- | --- |
| `tests/unit/test_domain_inference_support.py` | 2 failed (education, content_documents false positives), 5 passed | 7 passed |
| `tests/integration/test_semantic_coverage_stdio.py` | 3 failed (reworded check returns before/after restart; equal counts with another set not reopened; reworded reading), 2 passed | 5 passed |
| `tests/integration/test_area_survey_stdio.py` (`also_targets`, multi-step, read-only) | 3 failed (`[]` asks to add items; generic multi-step reason; read-only detail with a creating step) | passed |

The read-only audit over the transversal scenarios with plans forced to `read` found 2 of 45
details with a creating step on the baseline and 0 of 40 on this branch (fewer details because
single-phrase domain inferences no longer produce offers).

## Limitations

- Lexical recognition (Portuguese and English stems). Paraphrases can be missed (`res-2`) and
  unrelated phrases admitted; every option lists the facts it used.
- The survey only knows the inventory the agent sends. A thin or biased inventory gives a thin
  or biased ranking; it then asks rather than invents.
- 13 cases, one evaluator, deterministic runs: no variance, no agent in the loop. These numbers
  say what the tool returns for given inputs, not what an agent will do or find.
- No live product, so no claim about defects found.

## Future A/B/C/D matrix

Keep the attribution labels of the recovery protocol: A (agent alone), B (agent with private
documentation), C (Atlas suggestions), D (Atlas with documentation). For a pilot, log the
agent's intended area before each survey or offer; count a choice for C or D only when the
survey or offer changed that intent, and classify each executed investigation as reordering
(it was already intended), deepening (a follow-up of the same flow) or additional (neither).
See `pilot-evaluation.md`.
