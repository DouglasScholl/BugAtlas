# Defect adjudication workflow

Freeze and digest eligible evaluator-only ground truth before the first formal run. It
must identify the applicable requirements, defect identity, expected/observed oracle
criteria and acceptable confirmation evidence. Keep that record external to the
repository and all agent-accessible systems. Do not change eligibility after seeing
arm results. Corrections for an objectively wrong frozen record require a dated
protocol deviation, independent approval and a sensitivity note; preserve the original
version and report the effect on every arm.

## Review sequence

1. **Prepare evidence.** A custodian who does not score findings exports sanitized raw
   reports, investigation records, artifacts and traces. Remove arm labels and model
   identifiers where practical. Assign opaque run and finding IDs. Keep the join key in
   a separate restricted location.
2. **Assess the claim.** Reviewers compare observed behavior with an applicable
   requirement or documented oracle. Check reproduction steps, environment, role,
   state, evidence provenance and whether a permitted action caused the behavior.
   Unsupported expectations do not establish a defect. A confirmed defect requires
   repeatable or otherwise sufficient evidence under its relevant conditions.
3. **Classify independently.** Two reviewers independently choose confirmed known,
   confirmed novel, false positive, inconclusive or duplicate finding, and write a
   rationale citing evidence and requirement references. Store each initial choice in
   the versioned reviewer ledger (`reviewer-ledger.v1.schema.json`). Hide the arm where
   practical. Record whether blinding succeeded and a non-empty limitation note even when
   reviewers believe blinding succeeded.
4. **Match only after confirmation.** A confirmed finding is compared with eligible
   frozen defect records using its mechanism, affected behavior, conditions and expected
   outcome. Confirmation alone never creates a known-defect match. Leave the known match
   not applicable for novel, false-positive, inconclusive and duplicate decisions.
5. **Resolve differences.** Reviewers discuss disagreements against the frozen criteria
   and evidence. A third independent reviewer records a separate decision and resolves
   unresolved cases. Preserve both initial decisions, the third review when used, the
   final decision, reviewer IDs, rationale, evidence and resolver. If evidence cannot
   decide, retain `inconclusive`; do not force consensus by guessing.
6. **Validate and lock.** A data custodian checks references, duplicate relationships,
   one-match-per-known-defect-per-run and metric consistency. Lock the adjudication set
   before revealing arm labels or producing arm comparisons.

## Matching, duplicate symptoms and novel defects

Matching uses the underlying failure mechanism and contract violation, not title or
surface symptom similarity alone. Several symptoms, screens or reports may map to one
underlying defect. Within one run, the underlying eligible known defect is counted at
most once. Additional reports are linked as duplicate findings to the primary finding
and contribute to the duplicate count, never another known-defect hit. Across arms, the
same known defect can be found independently and counts once in each run.

For uncertain matches, record the candidate match and uncertainty in reviewer notes,
then resolve against frozen criteria. If unresolved, adjudicate the finding as
inconclusive and leave `matched_defect_id` not applicable. Do not count partial evidence
as a confirmed match. If a claim is confirmed but does not match an eligible known
defect, classify it as novel only after independent validation against requirements,
reproduction and evidence. Group multiple symptoms of the same novel mechanism and count
that novel defect once per run. Novel-defect identity and grouping rationale belong in
the restricted adjudication record.

False positives include claims contradicted by the applicable requirement or not
reproducible after a reasonable evidence-based check. If the oracle or environment
cannot resolve the claim, retain it as inconclusive instead. Reviewers must not use an
LLM's unreviewed judgment as ground truth. Automated tools may organize records but do
not make the final defect decision.

## Required record

For each submitted finding, retain decision, whether confirmed, known-match ID only for
confirmed known findings, duplicate parent when applicable, reviewer IDs, blind status,
disagreement status, rationale, cited evidence IDs and resolver or an explicit
not-applicable reason. Preserve source reports unchanged. Corrections are appended as
new adjudication versions; never overwrite the raw report or prior reviewer record.

The local `append-adjudication` operation stores each finalized correction in an
append-only JSONL history and links it to the preceding decision for that finding. Use
the latest decision per finding for evaluation while retaining all prior versions. The
reviewer ledger likewise retains superseded entries and validates the active revision
chain. Automated validation checks record consistency; it does not establish reviewer
independence or the factual correctness of a decision.
