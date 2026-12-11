# ADR 0040 — Candidate offers and atomic outcome registration

- Date — 2026-12-11.
- Status — `ACCEPTED` for R3, pending PR review.

## Context

In v1, `explore_next` registered recommended candidates as planned investigations. Planning
therefore consumed the investigation budget, created work nobody executed, and could block
finalization. A separate registration or claim round trip would add calls without
improving integrity.

## Problem

- Planning must not mutate the session.
- What was offered must stay traceable and immutable.
- Executed work must be recorded atomically, keeping every historical attempt.

## Alternatives considered

- Keep registering at planning. This violates D3 and the budget semantics.
- Add an offer table to the session store (schema v4). Older binaries could no longer open
  the store, and rollback would need either a migration or falsified metadata.
- Keep no offer record. The oracle and surface of an offered ID could then not be checked
  when its outcome is recorded.

## Decision and rationale

- **Offers live in a sidecar SQLite file**, `offers.sqlite3`, beside the session store.
  Configure it with `--offer-store`, `BUGATLAS_OFFER_STORE` or `ServerConfig.offer_store`.
  - Rows are append-only, enforced by a trigger.
  - Each row stores the candidate content, surface and oracle source, keyed by content
    digest.
  - A repeated offer with different content adds a version; it never replaces an earlier
    one.
  - Writing an offer is a cache write: it does not change the session revision, and the
    response says nothing was registered.
- **`record_outcomes` registers and closes in one transaction.**
  - `SessionService.routine_write` runs under `BEGIN IMMEDIATE`. In that transaction it
    checks the replay ledger, the optional revision and the terminal status. It then
    re-validates authorization and evidence for each item.
  - Each new candidate is recorded with the existing `investigation_registered` and
    `investigation_progressed` activities, followed by one `outcomes_recorded` activity.
    The existing bundle validator therefore needs no change, and older binaries validate
    routine sessions.
  - Each registered candidate uses two extra revisions.
  - The final UPDATE is a compare-and-set on the revision read inside the transaction.
- **History is kept.**
  - A second outcome for the same candidate creates attempt N, with a recorded repeat
    rationale.
  - Findings are never removed.
  - An investigation that another writer left in progress is closed rather than
    duplicated.
- **Oracle check.** The oracle source must match the offered oracle; otherwise the
  outcome is rejected with `oracle_source_mismatch`.
- **Follow-ups.** A suspected defect returns a follow-up candidate that includes its
  oracle (D11), and that follow-up is offered too.
- **Finish (D4).** `finish_exploration` reports four separate gap lists: active,
  blocked, suspected-unverified and offered-not-executed. If another writer still has
  planned or in-progress work, it returns `active_work_pending` without changing state,
  unless `acknowledge_active` is true.

## Consequences and impact

- Planning costs no budget and no revision. Offered but unexecuted work appears in the
  finish gaps.
- Removing the offer file removes the offer history only. Sessions remain valid, and
  outcomes for unknown IDs are rejected with `candidate_unknown`.
- Transaction serialization alone does not prove the absence of lost updates. The
  compare-and-set on the revision, the replay ledger and the
  two-process STDIO tests provide that evidence. The tests cover identical and different
  concurrent outcomes, observation enrichment, an outcome racing finish, and active work
  owned by an advanced client.

## References

- [ADR 0039](0039-routine-mcp-profile-and-flat-contracts.md)
- [ADR 0029](0029-spontaneous-investigation-registration.md)
- [Routine contract and migration](../ROUTINE_MCP_CONTRACT.md)
- `tests/integration/test_routine_stdio.py`
