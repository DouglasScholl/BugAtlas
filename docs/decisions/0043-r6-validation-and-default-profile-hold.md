# ADR 0043 — R6 validation outcome and holding the default profile

- Date — 2026-12-12.
- Status — `ACCEPTED` (merged by PR #59 at `069ed10`).

## Context

ADR 0042 allows `routine` to become the default server profile only when five conditions hold in one
change. R6 validated the integrated product and had to decide whether they hold.

## Decision

- Keep `legacy` as the default server and Skill profile. Evidence is in
  [evaluation/phase-r6](../../evaluation/phase-r6/README.md).
- The coordinated installer now exists (`--tool-profile`, `bugatlas profile set|show`): the server
  arguments, the Skills and the installation record change together, are verified as a pair and are
  restored together on failure; a rollback to a release without profiles returns both to `legacy`.
  Conditions 1, 2, 3 and 5 hold, shown with the real installer, a real bundle and the real Codex host.
  Condition 4 (real-agent acceptance) is not met: four real agent sessions were attempted and blocked before any executed investigation, so item 4 is blocked, not passed.
- The real user installation is a stale source checkout (`24df8dd`, `legacy`, six user-scope legacy
  Skills). Changing a default without a coordinated installer would leave routine Skills beside legacy
  ones, an unsupported pair. No global setting was changed.
- Declare `allowed_pairs` in the `legacy` output schemas so the legacy checkpoint reads exact-pair
  sessions. Output description only; authorization is untouched.
- Fix the six Windows baseline defects at the root (proxy exit status) or with portable equivalent
  assertions (slot name, localized OS error, POSIX modes, mypy ignore); no test was removed or skipped.

## Consequences

- Next step for a default change: a real agent session on the installed `routine` build (needs an
  authorized account), then change the default in one change with the installer. Not done.
- The benchmark collection store gets an owner-only ACL on Windows; the old mode assertion was replaced
  by a DACL assertion, not by a weaker one. Runtime stores still rely on inherited per-user ACLs on Windows.
- Context-budget limitations are unchanged and listed in `evaluation/phase-r6/README.md`.
- `legacy` checkpoints now return `allowed_pairs`; clients that validated the old closed schema see an
  additive optional member.

## References

[ADR 0042](0042-methodology-skill-and-routine-adapter.md) · [TASK-054](../agents/TASKS.md)
