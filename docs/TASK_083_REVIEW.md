# TASK-083 — reaching the agent, with suggestions worth the call

Base: `main` `e320359` (includes PR #96). Branch: `claude/festive-brown-ymeldw`.
Configuration of the sealed measurement and the blind runs: `aa95859`
(`evaluation/task083/FREEZE.md`). Local
synthetic data only. The author of the change also wrote the development sets and
scored the runs; read the numbers with that bias in mind.

## Verdict

This change makes agents **consult** BugAtlas. It does not make BugAtlas suggest
better: two attempts at that were measured and removed at the owner's request.

| Question | Answer |
|---|---|
| Does the agent now use BugAtlas unasked? | Yes: 4/4 full runs with the new trigger, 0/2 on base. Only 2 of the 4 asked for a suggestion |
| Does it find more defects? | **Not shown.** The two runs of the configuration delivered here found 2 and 2 of 3 planted faults; base found 3 and 3 |
| Are the suggestions better than on `main`? | **No, they are the same**: 2775 of 2775 answers equal |
| Is the differential proven? | **No** |

# Part 1: what is delivered

1. **Activation.** A short section in `qa-exploration` says to look for a connected
   planning tool, save the first telling observation there and ask for one
   suggestion.
2. **Record fields.** The `record_outcomes` description, `bugatlas-routine` and
   `own-tests.md` state the fields whose absence refuses a whole batch. This refused
   every result in the four blind runs that recorded. The rules did not change.
3. **Evaluation.** The lab `desk_app.py`, the bounded blind runner, the sealed-set
   evaluator, `compare.py`, the context sets and every result, favourable or not.

Retrieval, eligibility, ranking and offers are those of `main`: the files that
implement them, and the whole catalog, are byte-identical to `e320359`. In
`src/bugatlas`, only `mcp_server.py` and `routine_contract.py` differ, in the text
that describes `record_outcomes`.

## Equivalence with `main`

`evaluation/task083/compare.py` ran both trees over 11 sets (TASK-080B, 081, 081C, 082
and 083) at limits 0, 1, 3, 5 and omitted, and compared the whole answer, the detail of
each offer and the retrieval trace. Session IDs and timings are left out.

- 555 contexts, 2775 answers: **all equal** (`results/equivalence.json`).
- Five answers are the same refusal: context I03 of TASK-081C reports an operation
  outside its plan, at each limit.
- The training sets name no target, so the server would refuse them. The script gives
  them one; equal refusals would have proved nothing.
- Control: `main` against itself, with and without the script's speed shortcut, is
  also equal (36 answers). Against the silence version it reports 26 of 29 different,
  so it does see changes.
- The 45 search queries of TASK-080B give identical reports apart from elapsed time.
- The run used `0f1680a`. Later commits change no Python file in `src` and nothing in
  `knowledge`.

There is no residual difference to explain in retrieval. What does differ is the text a
client reads: the tool description and the Skills.

## Not kept, and why

- **Scope check that ignored the subject of a note without operation.** Added during
  the task as a fix. Its test passes on restored `main`: the problem only appeared
  together with the silence filter. On `main` it changes none of 55 answers (TASK-082
  and TASK-083 development, limit 3), and it touches an authorization check.
- **Faster YAML parser.** It only paid for loading the sign files.
- **Expectations changed in six existing test files.** All are again those of `main`.
  `test_contextual_offers.py` and `test_fact_signs.py` tested only the filter and are
  gone.

## Validation of what is kept

- Activation: the trigger measured in the blind runs is the one delivered, word for
  word. The contract tests cover size, neutrality (no product name) and the case
  without a server.
- Records: `test_the_stated_record_fields_are_the_ones_the_server_requires` sends a
  batch without `variations`, without `severity_rationale` and without `confidence`.
  Each is refused naming the field, nothing is saved, and the corrected batch is
  accepted. No agent has used the new text.

# Part 2: experiments that were removed

| Version | Commit | Idea | Unseen set, limit 3: useful / silent / undue |
|---|---|---|---|
| `main` (delivered) | `e320359` | – | 6/20, 5/15, 27/71 |
| Symptoms | `aa95859`, fixed in `fd17953` | Phrases in PT and EN point to a pattern | 3/20, 8/15, 15/26 |
| Silence | `c998107` | Offer only with a surprise in the facts | 1/20, 9/15, 7/12 |

At limit 1, the setting the Skill recommends: `main` 1/20, symptoms 2/20, silence 0/20.
The code of both stays in the history of PR #97.

## Silence filter

| Set | hit@3 `main` | hit@3 silence | Silent `main` | Silent silence |
|---|---|---|---|---|
| TASK-082 validation | 3/16 | 2/16 | 1/8 | 8/8 |
| TASK-083 development | 2/13 | 2/13 | 5/12 | 12/12 |
| TASK-081 development | 7/12 | 5/12 | 1/7 | 6/7 |
| TASK-081 holdout | 8/10 | 6/10 | 1/6 | 6/6 |
| TASK-081C independent | 1/6 | 0/6 | 1/5 | 4/5 |
| **Unseen** (opened before this measurement) | 4/20 | 1/20 | 5/15 | 9/15 |

## Why more selective meant less useful

On the unseen set the filter kept 1 of the 7 useful offers of `main` (14%), 5 of the 31
other offers on the same kind of row (16%) and 4 of the 22 offers on rows that should be
silent (18%). It removed about the same share of everything. That is a smaller volume,
not a better choice. Four causes, each with its evidence:

1. **It recognized wording, not meaning.** All six useful offers it cut answered facts
   that state a contradiction without a word of surprise: "chose 12/05, the receipt
   came out as 13/05"; "12 students found" above an empty table. A person infers the
   surprise. A phrase list does not.
2. **The development sets shared their origin with the rules.** Cases were
   written by the author of the rules, or to order for a given pattern, and the
   phrases were then adjusted to them. Without the example sentences, TASK-082
   fell from 15/16 to 7/16. The sets measured memory of a style. Situations written by
   others gave 2/20.
3. **The ranking has little signal to cut by.** `main` has no exact hit in first place
   (0/20) and 4/20 in three. Its few hits come from offering several broad rules. All
   six that were cut are domain rules, five of them universal (`UNIV-*`), the kind that
   the filter was built to distrust. When the score does not separate good from bad,
   a stricter threshold removes both.
4. **The two measures were not weighed together.** Silence is easy to raise: offering
   nothing scores 15/15. Development showed 8/8 and 12/12 silent rows while useful
   rows were already falling (081: 7 to 5 and 8 to 6). The undue *share*, 38% to 58% on
   the unseen set, shows the loss at once.

With 20 useful rows these are indications, not precise rates.

## Symptom suggestions (stdio, limit 3)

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
- "Integrated" used the removed symptom version; "Activation" is `main` plus the
  trigger, which is what this change delivers.
- Integrated 1 received DATA-018, "compare the total after the rule is gone",
  before seeing that fault. The agent wrote that this was already its next step.
  Correct and redundant.
- Activation 2 received a generic filter check and did not follow it.
- The short A0–A3 runs are mostly unusable: the A3 instructions leaked into the
  base environment (`evaluation/task083/ACTIVATION.md`).

## Cost

Always-present text: 9004 → 9022 B. `qa-exploration` 5641 → 5895 B (ceiling 6000),
`bugatlas-routine` 2987 B (3000), `record_outcomes` 2899 B (2900). Query time is that of
`main`.

# Limitations

- **No benefit in defects found is shown.** With n = 2 per group the runs cannot show
  harm either. Using BugAtlas took browser budget and about 29% more money.
- Known defects of `main` remain. It answers 10 of 15 unseen rows that ask for silence,
  puts no exact pattern first in the unseen set, and offers NET-001 or universal
  checks on an address or an ordinary save alone.
- Agent controls (no server, broken server, "browser only", unrelated task,
  read-only target) were **not run**: the budget of 8 short runs was spent, 6 of
  them contaminated. Only the Skill and server contracts are tested.
- The record text came after the runs, so no agent has tried it.
- The unseen set is open. It can no longer serve as unseen evidence.
- The author of the change wrote the development sets and scored the runs.
- `contexts_train`, `contexts_check` and `contexts_check2` needed extra text calls
  (≈1.33 USD in total), beyond the two or three planned.
- Windows and hosted CI were not verified.

# For the next investigation

- Baseline: this change, whose retrieval is `main`. `compare.py` shows any drift.
- Start from a **new** sealed set written as situations by others, and look at useful
  rows, silent rows and undue share together, at limit 1 and 3.
- First question: can any score separate the useful offers from the others? If not,
  filters only trade volume.
