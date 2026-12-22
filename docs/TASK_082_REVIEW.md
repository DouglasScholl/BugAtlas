# TASK-082 — the routine-3 flow after Pilot 07A

Base: `main` `eb6c2d4`. Branch: `claude/gallant-mendel-scyu6d`. All reproduction
uses local synthetic data. The Pilot 07A transcript is private and was not
copied. `evaluation/task082/pilot07a.py` is a labelled approximation of its 19
calls, and `pilot07a_map.md` maps them call by call. The author of these tests
also wrote the fixes, so read the metrics with that bias in mind.

## Diagnosis (confirmed on base before fixing)

| Hypothesis | Evidence on base | Status |
|---|---|---|
| H1: an omitted `limit` means 3 | `explore_next` default; limits baseline | confirmed; the public default is kept |
| H2: the loaded Skill had no record contract | `qa-exploration` cannot name tools (test-enforced), and only `bugatlas-routine` had the rules | confirmed → rules moved into the tool descriptions |
| H3: "create differs from create" | `_unsupported` printed component and operation but not condition | confirmed (#8) |
| H4: false pending results | reconciliation keys include title, expected and variations, so a reduced resend never matched | confirmed (#11): 4 pending at closing (pilot: 3) |
| H5: 8 "untouched" areas | mixed cleanup, support-only, observed-only and tested-but-open surfaces | confirmed; most were display problems; the lost #11 evidence was real |
| H6: "Address overlap" | the trace shows domain rule NET-001 ranked first on the newest surface (the block list); the others were cut by `limit`, none by bytes | explained; not a retrieval defect. The offer lacked its origin and motivating fact |
| Survey | "Anti-spam *policy*" was read as a documented policy, so the option claimed a stated rule and its `expected` repeated the fact | confirmed |

## Changes

1. **Contract in the descriptions** (`mcp_server.py`, `routine_contract.py`):
   `explore_next`, `record_outcomes` and `finish_exploration` state the
   essential rules within the historical byte ceilings (8200 / 2900 / 7000 B,
   not raised). `qa-exploration` gains one generic sentence; `bugatlas-routine`
   and `own-tests.md` teach `corrects` and `cleanup`.
2. **Errors** (`sessions/service.py`, `diagnostics.py`): citation 0 names the
   differing coordinate (condition included) and keeps the legacy wording.
   `invalid_discovery_evidence` becomes retryable (nothing was saved).
3. **Correction** (`routine_workflow.py`, `sessions/offers.py`): a refusal
   returns per-item `pending` refs (`PND-…`). `corrects` ties a corrected
   resend to its rejection, after checking session, pending state, target,
   operation and uniqueness, before anything is written. It never reconciles
   by title. #15 stays invalid.
4. **Closing**: every open area states its reason. `cleanup: true` surfaces
   are named apart and are not gaps; a delete is never assumed to be cleanup.
   Optional offers never cause `completed_with_gaps`. A real suspicion keeps
   it.
5. **Offers**: `basis` (origin, knowledge ID, motivating fact) and a labelled
   `area`, within 450 B per offer and 2500 B per shortlist. The fact yields
   first, then the origin, before an offer is cut. Output schemas end below
   base (6879 vs 6969 B with the survey).
6. **Survey**: area-name words are no rule cue, `expected` no longer echoes the
   fact, and basic deferrals say what is missing.
7. **Trace** (`retrieval_trace.py`): `BUGATLAS_RETRIEVAL_TRACE` is off by
   default. Responses are byte-identical with it on or off.

No catalog bonus, no new pattern and no ranking change. The trace did not
prove a novelty or repetition defect on the dev sets, so retrieval was left
as it is.

## Tests

- `tests/integration/test_pilot07a_replay.py` (19): historical refusals stay
  refused; condition message; per-item states; corrected resends keep evidence
  and leave nothing pending; correct trail; uncorrected resend stays pending;
  stdio = memory; `corrects` validation (unknown, other operation, twice,
  other session, resolved); title similarity never reconciles; lost-response
  retry; restart; closing reasons; delete is not cleanup; an ignored offer
  keeps `completed`; survey separation. 10 of the first 15 failed on base and
  the 5 regression guards passed there.
- `tests/integration/test_retrieval_trace.py` (4): trace off by default and
  byte-neutral; file only when asked, with no observation text; Address
  overlap explained; offer basis and readable area.
- Existing budget and contract tests are unchanged. Two legacy expectations
  briefly failed during development (the `unexplored` status word and the
  closing-line shape) and were fixed by restoring the legacy output, not by
  editing the tests.

## Deterministic evaluation (`evaluation/task082/results/`)

| Set | Metric | Base | Branch |
|---|---|---|---|
| Validation (29 new contexts, frozen; V25 amended before measuring the branch), limit 1 | hit@1 / hit@3 | 3/16 / 3/16 | 3/16 / 3/16 |
| | correct abstentions | 5/8 | 5/8 |
| | incompatible | 1/29 | 1/29 |
| | offer bytes max / median / p95 | 440 / 349 / 413 | 440 / 407 / 438 |
| Validation, limit 3 | hit@3 | 3/16 | 3/16 |
| | response bytes median / p95 | 1118 / 2000 | 1294 / 2161 |
| TASK-081 holdout, limit 3 | hit@1 / hit@3 / abstentions / incompatible | 5/10, 8/10, 6/6, 0/26 | identical |
| TASK-081 dev, limit 3 | hit@1 / hit@3 / abstentions | 3/12, 7/12, 7/7 | identical |
| Pilot limits baseline (6 steps × 5 limits) | offers per cell | — | same as base at every cell |

Reading: **retrieval quality did not change.** That is expected, since no
ranking change was proven necessary. The validation set shows the catalog
still misses most new contexts (hit@3 3/16), and 7 of 8 abstention contexts
still get some offer (domain or dynamic). That gap remains open. The gain is in
recoverability and explanation. Offers cost about 60 B more at the median.

## Diagnosis of the misses (no product change)

Details are in `evaluation/task082/RETRIEVAL_DIAGNOSIS.md`, reproducible with
`evaluation/task082/diagnose.py`.

- Of 21 expected patterns in the 13 misses:
  - 17 were never retrieved. 15 of them share no stem with the facts: the facts
    use symptom words, the patterns use mechanism words.
  - 4 were retrieved on structure alone, with 0 shared stems, and the anchor
    gate stopped them as designed.
  - 0 were lost to `limit` or the byte ceilings.
- Portuguese contexts: 0/6 hits, against 3/10 in English.
- The 3 wrong abstentions passed the gate on two generic, unweighted stems
  (`user`/`docum`, `mov`/`view`, `retur`/`valid`, the last a false cognate),
  and a negated fact did not veto them.
- Follow-ups listed there (IDF weighting, symptom aliases, PT glossary,
  negation veto) all change ranking and stay out of this PR.

## Blind agents

All 8 runs (two rounds A–D) are complete, with details in
`evaluation/task082/BLIND_RUNS.md`. The result is unfavourable and kept as is:
**in the 4 runs with BugAtlas connected (C, D), the agent made 0 BugAtlas
calls.** It read only `qa-exploration` and explored with Playwright.

- Manifest hits: A 6/6, B 5/6, C 5/6, D 4/6. That is noise at n=2, and it does
  not measure BugAtlas.
- Runs found 1–2 valid extra defects outside the manifest: stale inventory
  form (7/8) and silent 422 on supplier create (8/8).
- No confirmed false positive.
- Cost: 0.72–1.47 USD and 160–287 s per run.

What this PR's changes can claim is therefore limited to the deterministic
evaluation above. The activation gap is a separate follow-up: an explicit
mention of the tool, an MCP instruction pointing to the Skill, and a harder
lab.

## Limitations

- The pilot replay is an approximation; refusal kinds and transitions match,
  but contents are invented.
- Validation contexts were written by the implementer (bias declared in
  `PROTOCOL.md`); V25 needed one documented amendment.
- `corrects` depends on the agent sending it; without it, behaviour is as
  before (pending stays pending), which is correct but still noisy.
