# TASK-082 evaluation protocol (frozen before the first validation run)

Committed before any engine change and before `contexts_validation.json` was run.
Authored by the same agent that implements TASK-082: an author-bias limitation that
the results must state.

## Sets

| Set | File | Use |
| --- | --- | --- |
| Historical regressions | `evaluation/task081b/contexts_{dev,holdout}.json`, `evaluation/task081c/contexts_independent.json` | Known; may guide fixes; never evidence of generalization. |
| Pilot 07A reconstruction | `tests/integration/test_pilot07a_replay.py` + `pilot07a_map.md` | Development. Approximations are labelled. |
| Validation (unseen) | `contexts_validation.json` (29 contexts) | Run once on the base and once on the final branch. Not used for tuning. If a fix is later made because of a validation row, that row becomes development and is reported as such. |

Validation mix: 15 catalog-expected, 1 conditional, 8 abstention-expected, 3
ambiguous, 2 question-better; 15 EN / 14 PT; one translation pair (V07/V08) counted
as a pair, not two independent contexts. No context names the expected mechanism to
the engine; expected/acceptable/forbidden IDs come from the reviewed catalog text,
never from engine output.

## Procedure

`evaluate.py --root <tree> --contexts <file> --limit {1,3}`: each context starts a
fresh routine-3 session (temporary stores, same build, same flags), saves its facts
with one `explore_next` call and reads `detail` for every offer. Base = `eb6c2d4`
(git worktree, its own locked venv); branch = final SHA. Same contexts, limits and
Python.

## Metrics (numerator/denominator always published)

- hit@1, hit@3 on catalog/conditional-expected rows (expected IDs).
- relevance: offered catalog IDs within expected ∪ acceptable, over rows with a
  catalog offer.
- correct abstentions: abstention rows with no catalog offer and no write-only
  offer; undue abstention: catalog-expected rows with no offer at all.
- incompatible: forbidden ID offered (rows).
- repetitions: same pattern or same title offered twice in one response.
- origin of the first offer (catalog / recipe / dynamic / none).
- outside the cut: strong (traced) expected IDs that were not offered.
- dynamic offers (no catalog ID) are adjudicated by hand against `useful_mechanism`
  as useful / redundant / irrelevant / unsafe, in `results/adjudication.md`.
- bytes (UTF-8) of response and detail: max, median, p95 when n >= 20.

A gain is claimed only if useful offers rise on validation without more
incompatibilities or undue offers on abstention rows. Volume is not success.

## Blind agents (groups A–D)

See `BLIND_RUNS.md`. Two rounds, order randomized per round, no product change
between rounds, first round kept whatever it shows.

## Amendments

- After the first base run, V25's plan gained `filter` (a fact used it, so the
  routine refused the call: an authoring error, recorded in
  `results/validation-base-l{1,3}.json`). Facts and expectations are unchanged;
  the base was re-run on the amended file (`validation-base-amended-l*.json`).
