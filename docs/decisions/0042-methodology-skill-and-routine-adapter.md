# ADR 0042 — Methodology Skill, routine adapter and profile-aware Skill migration

- Date — 2026-12-12.
- Status — `ACCEPTED` for R5 (merged by PR #58). R6 implemented gate items 1, 2, 3 and 5; item 4 is open. The outcome is in [ADR 0043](0043-r6-validation-and-default-profile-hold.md).

## Context

Six Skills teach the legacy 26-tool workflow, so tool names, request IDs and revisions are
mixed with QA method. R3 added the five-tool `routine-2` profile and R4 the single
recommendation path. Routine agents need method that does not depend on any tool, plus a
small adapter for the five tools. `legacy` stays the default server profile in R5.

## Decision

- **Two new Skills.**
  - `qa-exploration` is methodology only, with no BugAtlas, MCP or tool names. Its
    `SKILL.md` is 3,813 B (ceiling 6,000 UTF-8 bytes) and five on-demand references carry
    the depth: relationships and invariants, choosing what to test, variation and depth,
    oracles and evidence, outcomes and stopping.
  - `bugatlas-routine` is the adapter, 2,595 B (ceiling 3,000 UTF-8 bytes), with one
    on-demand reference holding exact request shapes. It requires `contract: routine-2`.
- **The six existing Skills are not edited.** They remain the `legacy` profile, so their
  methodology is preserved byte for byte and installed legacy users are unaffected. Their
  knowledge is distilled into the `qa-exploration` references (tested by a concept check).
- **Profiles.** `bugatlas skills install --profile legacy|routine` (default `legacy`).
  Each profile owns a fixed set of Skills.
  - Installing a profile retires the other profile's Skills only when ownership is
    verified: a valid manifest naming BugAtlas and that Skill, every manifest hash equal to
    the file on disk, no extra file, no symlink. Retirement first copies the directory to
    `<skills>.bugatlas-backups/<run>/`.
  - A modified, extended, symlinked, unmanaged or unrelated directory is kept and reported
    as `kept:`. An unmanaged but recognized pre-manifest copy is retired only with
    `--migrate-legacy`.
  - Failures restore backed-up directories through the existing recovery path. A repeated
    install is a no-op. Returning to `legacy` retires the routine Skills the same way.
  - `uninstall` is unchanged and removes every owned Skill of both profiles.
  - The installer lifecycle still calls install without `--profile`, so it keeps `legacy`.
- **Examples are tested.** The five JSON examples are checked against the live `routine`
  input schemas and executed in order against a real in-process server.
- **Context is measured per channel and per surface.** The R2 section 7 limits are persisted
  in [CONTEXT_BUDGETS](../CONTEXT_BUDGETS.md). Schemas (R3/R4 accounting), Skill files and
  responses are separate; a response is reported as domain, delivered text, content array and
  envelope, and the limits are enforced on delivered text and content array separately by
  `tests/integration/test_routine_budgets.py`. Tokens were not observed.
- **Compact delivered text.** Measurements showed the SDK text was indented JSON, so the
  two-item `record_outcomes` fixture was 1,258 B as text and 1,445 B as a content array
  against 950 B. For the routine tools in `routine` and `full`, the text block is now
  compact JSON that omits null members, false `replayed`/`over_budget`, the constant evidence
  `note` (moved to the server instructions) and a redundant follow-up `follows`;
  `structuredContent` and the output schemas are unchanged. The fixture is 910 / 656 / 782 B.
  Validation errors cap their diagnostics by bytes and report `details_omitted`. `legacy` is
  untouched.

## R6 installation gate (coordinated default activation)

Do not make `routine` the default server profile until all of these hold, in one change:

1. The installer writes the server profile (`--tool-profile routine` or
   `BUGATLAS_TOOL_PROFILE`) and runs `skills install --profile routine` together, and
   rolls both back together.
2. A host test confirms both Skills are discovered and the adapter sees `routine-2`.
3. Migration from an installed legacy suite is exercised, including a locally edited
   Skill and a failed install.
4. R6 integrated validation, with real agents where available, accepts the default.
5. Rollback is documented and tested: remove the profile setting and run
   `skills install --profile legacy`.

Mismatched pairs are unsupported: routine Skills on a legacy server (the adapter stops at
`get_catalog_info`) and legacy Skills on a routine-only server (they call tools it does not
publish).

## Alternatives considered

- Rewrite the six Skills for `routine-2`. This breaks legacy users and loses knowledge.
- Install both profiles together. Overlapping descriptions would compete for activation.
- Switch the default now. It needs R6 evidence and the coordinated installer change.

## Consequences and limits

- Adding two required Skill directories raises the suite from six to eight.
- No agent was run with these Skills. Usability and token savings are not claimed.
- The advanced checkpoint is bounded to 8,000 B in the `full` profile only (7,664 B on the
  large session, decided on the final representation including its omission metadata and on
  every surface). `legacy` is unchanged. Omission is explicit (`truncated`, `omitted` with
  counts and IDs, `more`) and authorization data is never dropped; if the mandatory fields alone
  exceed the ceiling the result shows fewer complete targets with an explicit `scope_projection`
  (the full scope stays readable through the report). The maintainer approved an optional,
  read-only, paginated mode of the existing `explore_next` (`scope_offset`) instead of a sixth
  tool or a higher ceiling: `start_exploration` returns the complete authorization when it fits
  and an explicitly partial summary (digest, counts, guide) otherwise, and the pages return the
  exact charter and scope the digest covers, with enforcement unchanged and fail-closed. Not every
  budget passes in every flow: In the stress case of seven optional scope pages plus one executed investigation, 9 calls and 19,287 B (request plus delivered text; 21,533 B by content array) exceed the average limits of 1.5 calls and 3,500 B; the optional flow and its telemetry are kept, not excluded. The `full` output schema now declares
  `allowed_pairs`, which fixes the R3 exact-pair defect there without changing authorization.
  The `legacy` checkpoint failed on exact-pair sessions (pre-existing); fixed in R6. Validation errors carry a brief synthetic corrected `example`. See
  [CONTEXT_BUDGETS](../CONTEXT_BUDGETS.md).

## References

[ADR 0013](0013-safe-skill-migration-and-destination-defaults.md) ·
[ADR 0039](0039-routine-mcp-profile-and-flat-contracts.md) ·
[Routine contract](../ROUTINE_MCP_CONTRACT.md) · [TASK-053](../agents/TASKS.md#task-053--r5-skills-consolidation-and-profile-migration)
