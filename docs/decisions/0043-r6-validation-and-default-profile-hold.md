# ADR 0043 — R6 validation outcome and holding the default profile

- Date — 2026-12-12.
- Status — `ACCEPTED`, pending review.

## Context

ADR 0042 allows `routine` to become the default server profile only when five conditions hold in one
change. R6 validated the integrated product and had to decide whether they hold.

## Decision

- Keep `legacy` as the default server and Skill profile. Evidence is in
  [evaluation/phase-r6](../../evaluation/phase-r6/README.md).
- Condition 1 (installer writes profile and Skills together and rolls both back) does not exist, and
  condition 4 (real-agent acceptance) could not be run. Conditions 2, 3 and 5 are shown only for an
  isolated host config and the Skills CLI.
- The real user installation is a stale source checkout (`24df8dd`, `legacy`, six user-scope legacy
  Skills). Changing a default without a coordinated installer would leave routine Skills beside legacy
  ones, an unsupported pair. No global setting was changed.
- Declare `allowed_pairs` in the `legacy` output schemas so the legacy checkpoint reads exact-pair
  sessions. Output description only; authorization is untouched.
- Fix the six Windows baseline defects at the root (proxy exit status) or with portable equivalent
  assertions (slot name, localized OS error, POSIX modes, mypy ignore); no test was removed or skipped.

## Consequences

- Next step for a default change: implement the coordinated installer change (profile + Skills, joint
  rollback), then run a real agent session with the installed build. Not started (R7 not begun).
- `legacy` checkpoints now return `allowed_pairs`; clients that validated the old closed schema see an
  additive optional member.

## References

[ADR 0042](0042-methodology-skill-and-routine-adapter.md) · [TASK-054](../agents/TASKS.md)
