# TASK-085 protocol: does the BugAtlas knowledge improve exploration?

Status: **triage approved** by the operator on 2026-12-23 with a total of US$ 40, which also
pays for the lab and the rehearsal. **Triage done: no arm passed** ([result](#triage-result)).

Rehearsal (known lab, 12 browser calls, not scored evidence): every arm got the intended
tools, K opened the notebook, both judges answered. A first attempt at I pointed at a missing
install and ran without BugAtlas; `run.py` now refuses that before spending, and `decide.py`
voids it.

## Arms

| Arm | What the agent gets besides Playwright |
| --- | --- |
| P | Nothing |
| I | The current product: `routine-3` server with the area survey, and its two Skills |
| K | One Skill with about 38 kB of catalog text (`build_notebook.py`) and a sentence telling it to read it |
| X | One sentence: list five checks you have not considered. No knowledge |

Same model, request, browser budget and lab in every arm. X is required: in the audit,
asking a strong model again gave almost as many new ideas as showing it the catalog.

## Before spending

1. Two new labs, written by someone who has not seen this catalog, with an answer key
   written before any run. The labs used in TASK-084 are known and serve only as rehearsal.
2. Record here the hashes of the labs, keys, notebook and this file.
3. The operator approves a total in US$. `--cap-usd` enforces it over runs, aborted runs
   and judges together. TASK-084 measured US$ 1.1 to 2.4 per run at list price.
4. One rehearsal per arm. Check that K opened the notebook and that P, K and X list no
   BugAtlas tool. `decide.py` stops if one does.

## Lab contract

A Python file started with `--port N --control-port M`, on loopback, with synthetic data.
The control port answers `GET /health` with `{"status": "ok", "history": ["audit"]}`
(collections that only grow), `POST /reset`, and `GET /state` with
`{collection: {id: record}}`. The agent never sees the control port. The key stays outside
this repository and the run folder.

## Scoring

Two judges from different models read each final report with tool names masked. A planted
defect counts only when both confirm it. Disagreements are listed for the operator and
count as not found. An aborted run is kept, shown and paid for, never averaged; repeat it
with `--suffix`.

## Decision, fixed before opening any score

- **Lab.** P must find 20% to 60% of the planted defects. A lab above 80% or at zero is
  discarded by `decide.py`, which stops unless one lab (triage) or two (confirmation) remain.
- **Triage.** Four rounds of each arm in one lab (16 runs, about US$ 40). It only chooses which
  arm to confirm. If I is below P by one defect or more, turn offers off by default at once.
- **Confirmation.** 20 runs per arm, half in each new lab (US$ 80 to 120). The arm must beat P by
  at least 1 defect with p < 0.10 (one-sided permutation within each lab). K must also beat X.

| Result | Decision |
| --- | --- |
| I beats P | Keep offers and improve them |
| K beats P and X | The notebook becomes the product; offers leave the default path |
| K beats P, not X | Move the question into the Skill and freeze the catalog |
| None passes, or no money to confirm | The product is record, memory and authorization |

## Triage, frozen before the first scored run

- Lab A: a fictional veterinary clinic, 12 planted defects and 6 controls, written by an isolated
  agent that was told not to read this repository. Its check script passed. The person running the
  comparison has not read the key.
- SHA-256 of the lab: `d88d025aa43255aaef193f558b6a58e543dc46399ad715923cab7bdf060c2cfa`; key:
  `fffe5be8cf625acfb1bfe7d41e05a2d7749dd027d170e97ce5682def36f49a65`; notebook text:
  `c51e395aad87eb303f60842f5139b6626cb646ca2a15501353dc5129d886340e`.
- BugAtlas `53e0081`. One strong model for every agent; judges from that model and a smaller one.
  Exact names stay with the operator's run records.
- Order: `schedule(4, 85)`, two runs at a time. 80 browser calls, at most US$ 3 per run.
- Already charged: US$ 3.77 of rehearsal and US$ 5 for the lab author. The second is an estimate:
  the session agent reports no cost.
- Money: runs stop at US$ 38.20, which leaves room for the judges. Round 4 starts only if four more
  runs at the average cost so far fit. Only complete rounds count for the decision.

## Triage result

16 of 16 runs finished, none aborted. [Every run](results/triage-A.json). The two judges agreed on
every planted defect; no control was reported as a defect.

| Arm | Defects per round (of 12) | Mean | Mean cost |
| --- | --- | --- | --- |
| P, browser only | 5, 5, 7, 5 | 5.50 | US$ 1.36 |
| I, BugAtlas | 5, 5, 6, 6 | 5.50 | US$ 1.90 |
| K, notebook | 5, 5, 6, 6 | 5.50 | US$ 1.56 |
| X, bare question | 4, 5, 5, 5 | 4.75 | US$ 1.43 |

- P found 46%, inside the 20% to 60% window, so the lab counts.
- By the rule fixed above, no arm goes to confirmation: the product is record, memory and
  authorization.
- BugAtlas made one suggestion per run. None was recorded as executed. It cost 40% more than the browser alone.
- Four runs per arm in one lab with one strong model cannot rule out a difference of about one
  defect. This says there is no sign of a gain worth paying to confirm, not that a gain is impossible.
- Charged: US$ 35.40 of 40, including the US$ 5 estimate for the lab author.

**Found on the way.** In all four I runs the first `record_outcomes` was refused, only because own
tests lacked `variations`. Three agents did not resend and closed the session: 14 of 18
results were lost. The field no longer refuses a batch. The 18 results now pass the field check;
no agent has been run with the fix.

## Commands

```bash
python -m evaluation.task085.build_notebook "$WORK/caderno"
python -m evaluation.task085.run --work "$WORK" --lab "$LAB" --lab-id A --round 1 --arm P --cap-usd 40 --run-usd 3
python -m evaluation.task085.judge --work "$WORK" --lab-id A --key "$KEY" --cap-usd 40 --call-usd 0.5 --models MODEL_A MODEL_B
python -m evaluation.task085.decide --work "$WORK" --stage triage
```

`run.py` needs `BLIND_MODEL`, `PLAYWRIGHT_MCP` and `CHROMIUM`. `run.schedule(rounds, seed)`
gives the order. Run on Linux: the browser budget hook uses `fcntl`.
