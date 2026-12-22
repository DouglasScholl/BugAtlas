# TASK-083 — reaching the agent, with suggestions worth the call

Base: `main` `e320359` (includes PR #96). Branch: `claude/festive-brown-ymeldw`.
Measured configuration: `aa95859` (`evaluation/task083/FREEZE.md`). Local
synthetic data only. The author of the change also wrote the development sets and
scored the runs; read the numbers with that bias in mind.

## Verdict

Suggestions built from symptom phrases were implemented, measured and **removed**
from this change at the owner's request, because they did not hold on unseen
wording. The sections below keep their results as evidence.

| Question | Answer |
|---|---|
| Does the agent now use BugAtlas unasked? | Yes: 4/4 full runs with the new trigger, 0/2 on base. Only 2 of the 4 asked for a suggestion |
| Does what is delivered suggest better than `main`? | **No.** It suggests far less: on the unseen set 12 offers against 71, useful in 1/20 rows against 6/20, undue 7 against 27 |
| Did a suggestion add anything new to a run? | **No.** One named a planted fault first, but it was already the agent's next step |
| Is the differential proven? | **No** |

## What is delivered

1. **Activation**: one sentence in `qa-exploration` tells when to use a connected
   planning tool (after the first telling observation, before going on). Server
   instructions are the ones on `main`.
2. **Silence** (`hypothesis_planner.py`, `fact_signs.py`, `knowledge/signs/`;
   routine-3 only): a domain rule needs a reason in the facts, not only its
   vocabulary. NET-001 needs overlapping networks that were accepted. A pattern found
   by shared words needs rare ones, and facts that are still open.
3. **Records**: the `record_outcomes` description and the Skill state that
   `variations` and `severity_rationale` are required. In all four runs with
   BugAtlas a missing one refused the whole batch.

Removed: `recipes.yaml`, `examples.yaml`, the scoring, the symptom offers and the
213 signs only they used. The code stays in the branch history (`fd17953`) for a later
comparison. `legacy`, `routine` and `routine-2` keep the former planner. Tools,
schemas, profiles, IDs, index format and byte ceilings are unchanged.

### Delivered version against `main`

Measured after the unseen set was opened, without tuning on it. Limit 3; the unseen
set over stdio, the others in process:

| Set | hit@3 `main` | hit@3 delivered | Silent `main` | Silent delivered |
|---|---|---|---|---|
| TASK-082 validation | 3/16 | 2/16 | 1/8 | 8/8 |
| TASK-083 development | 2/13 | 2/13 (NET-001 also offered, as a domain rule) | 5/12 | 12/12 |
| TASK-081 development | 7/12 | 5/12 | 1/7 | 6/7 |
| TASK-081 holdout | 8/10 | 6/10 | 1/6 | 6/6 |
| TASK-081C independent | 1/6 | 0/6 | 1/5 | 4/5 |
| **Unseen** | 4/20 | 1/20 | 5/15 | 9/15 |

On the unseen set the undue share is 7/12 (58%) against 27/71 (38%): fewer wrong
offers, but not a better ratio. At limit 1: useful 0/20 against 1/20, undue 7/11 against
12/33, rows with a forbidden pattern 3/42 in both. The filter buys silence and pays with
most of the few useful suggestions `main` had. Whether that is a good trade is a product
decision, not something these numbers settle.

# Evidence from the removed version

## Retrieval with symptoms (stdio, limit 3)

Development sets. Their answers were read while building, so they show fit, not
quality:

| Set | hit@3 base | hit@3 branch | Silent base | Silent branch |
|---|---|---|---|---|
| TASK-082 validation | 3/16 | 15/16 (hit@1 14/16) | 1/8 | 8/8 |
| TASK-083 development | 2/13 | 13/13 | 5/12 | 12/12 |
| TASK-081 development | 7/12 | 11/12 | 1/7 | 6/7 |
| TASK-081 holdout (in process) | 8/10 | 9/10 | 1/6 | 6/6 |
| TASK-081C independent (in process) | 1/6 | 4/6 | 1/5 | 4/5 |

Unseen set: 42 rows, written by agents without access to the repository, sealed by
hash, measured **once** per version:

| Metric | Base | Branch |
|---|---|---|
| hit@1 / hit@3 | 0/20 / 4/20 | 1/20 / 2/20 |
| Portuguese hit@3 / English hit@3 | 2/11 / 2/9 | 2/11 / 0/9 |
| useful@1 / useful@3 (declared equivalents) | 1/20 / 6/20 | 2/20 / 3/20 |
| Silent when it should be | 5/15 | 8/15 |
| Question rows handled | 2/6 | 5/6 |
| Undue offers / offers | 27/71 (38%) | 15/26 (58%) |
| Rows with a forbidden pattern | 10/42 | 7/42 |

At limit 1, which the Skill recommends (measured after opening the set): useful
1/20 → 2/20, undue 12/33 → 10/18, rows with a forbidden pattern 3/42 → 7/42.

Why it misses, over the 20 useful families without their translations: in 8 no
sign of the expected recipe was read, in 11 only some, in 1 all. Many need an
inference no phrase list makes: "10% off gives 378" implies that the fee was
discounted; "saved at 23:40, listed on the 15th" implies a time zone. The set is
open now, so it was **not** used to change retrieval.

Two sets written the same way as the examples gave a false comfort: `check2`,
read only as totals and used to choose thresholds, showed hit@1 25/52. Its rows
were written *for* a given pattern; the unseen rows were written as situations.

### What each part does (hit@3 | silent, known sets)

| Without | TASK-082 | TASK-083 dev |
|---|---|---|
| nothing | 15/16, 8/8 | 12/13, 12/12 |
| symptoms | 2/16, 8/8 | 2/13, 12/12 |
| the reason gate | 15/16, 3/8 | 12/13, 9/12 |
| the examples | 7/16, 8/8 | 7/13, 12/12 |

The examples column was the warning: half of the gain came from similarity to
example sentences. Removing the word fallback costs 4 valid TASK-081C cases and two
authorization-matrix tests, and saves one false offer, so it stays.

## Blind runs

Same neutral request in Portuguese, 80 browser calls, order drawn with seed 2083.
Three planted faults. Details in `evaluation/task083/results/full-runs.json`.

| Run | Planted faults reported | Flow used unasked | Asked for a suggestion | Cost (USD) |
|---|---|---|---|---|
| Base 1 / 2 | 3 / 3 | no / no (one catalog call) | – | 0.70 / 0.67 |
| Activation 1 / 2 | 2 / 2 | yes / yes | no / yes | 0.82 / 0.85 |
| Integrated 1 / 2 | 3 / 3 | yes / yes | yes / no | 1.06 / 0.78 |

- Mean cost with BugAtlas is 0.88 against 0.68: about 29% more, with no extra
  fault found. With n = 2 per group this shows no cause, only the absence of a
  visible gain.
- Integrated 1 received DATA-018, "compare the total after the rule is gone",
  before seeing that fault. The agent wrote that this was already its next step.
  Correct and redundant.
- Activation 2 received a generic filter check and did not follow it.
- The short A0–A3 runs are mostly unusable: the A3 instructions leaked into the
  base environment (`evaluation/task083/ACTIVATION.md`).

## Cost

Always-present text: 9004 → 9022 B. `qa-exploration` 5641 → 5895 B (ceiling 6000),
`bugatlas-routine` 2987 B (3000), `record_outcomes` 2899 B (2900). The median query
stays near one second; the first one also compiles the signs.

## Limitations

- Agent controls (no server, broken server, "browser only", unrelated task,
  read-only target) were **not run**: the budget of 8 short runs was spent, 6 of
  them contaminated. Only the Skill and server contracts are tested.
- The blind runs used `aa95859`, which still had the symptom suggestions. No agent has
  used the delivered version.
- The record change came after the runs, so no agent has tried it.
- Observability is what the tester writes down. BugAtlas reads no traffic: a 202, a
  204, an expected 422 and noise stay silent, and a false success
  or a silent failure counts as open, but no longer brings a suggestion by itself.
- `contexts_train`, `contexts_check` and `contexts_check2` needed extra text calls
  (≈1.33 USD in total), beyond the two or three planned.
- Some existing scenarios now carry facts that leave something open, because the old
  ones had nothing worth a suggestion (`test_agent_autonomy.py`,
  `test_contextual_contribution.py`, `test_routine_three*.py`). In
  `test_retrieval_trace.py` two expectations changed: step 13 gives the agent's own
  relation instead of the address overlap, and step 4 gives nothing.
- Windows and hosted CI were not verified.

## Recommendation

Do not grow phrase lists. Test retrieval by meaning in a separate, small experiment:
the same 130 patterns, the known sets for tuning, and a **new** sealed set of
situations, with `main`, this version and `fd17953` as comparisons. Until then,
`routine-3` is mostly a record keeper that rarely suggests.
