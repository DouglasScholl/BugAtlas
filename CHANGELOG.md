# Changelog

## Unreleased

- Deterministic suggestions: ties between equally scored candidates, duplicate choice and the order of cited facts no longer follow session-specific IDs, so the same facts give the same shortlist in every session. This removes the intermittent `test_complete_workflow_survives_restart_and_batch_retry` failure (a finished candidate's detail was sometimes unrecoverable), and that test no longer picks from a set.
- Contextual contribution (TASK-078, routine-2/3): Skills present a `limit: 1` look riding on a needed save as part of the flow while running stays optional; `limit: 0` saves are silent and carry no context questions. Session-derived suggestions improved without catalog changes: stated count ranges are read without `attribute`, exercised values are not asked again, an own passing test closes the boundary, edits are no longer reported as value conflicts, titles use target labels, `detail.cites` lists the facts used. Lower administration cost: verified absence supports results, actionable citation errors with surface `valid_references`, batch refusals list every out-of-scope item, partial starts list as many targets as fit, aggregated veto notes, readable `areas_untouched`, `gaps.unresolved_results` and count-only consultation counters in `explored`. New optional fields only; no tool or profile change; catalog fingerprint unchanged. Synthetic fixtures only: no practical efficacy claimed.
- Agent autonomy (routine-2 and routine-3): area ranks, offers and follow-ups are advisory. `explore_next` accepts `limit: 0` to save observations without offers; `saved.ids` also lists unkeyed executed steps by position so own discoveries can cite them; unexecuted offers alone no longer make `finish_exploration` report `completed_with_gaps` (still counted in `gaps.offered_not_executed` and named in the report). `qa-exploration` gains "Your judgment leads"; `bugatlas-routine` is rewritten around optional suggestions with a new `references/own-tests.md`. Authorization, vetoes and evidence checks are unchanged. No tool, field or profile added or removed; catalog untouched. Fictional fixtures only: no practical efficacy claimed.
- Transversal intelligence (TASK-072, ADR 0049): nine mechanism rules (async completion, recovery, dependency state, copy freshness, limits, expiry, migration references, configuration effect, partial batch outcome) with `refs` to existing patterns and a `settled` guard, cross-target relation candidates, an opening-context note in `start_exploration` `notes`. Tools and schemas unchanged. Fictional fixtures only: no practical efficacy claimed.
- Domain classification (TASK-071, ADR 0048): nine new domains, entities and relations for ten existing ones and six reusable relation patterns; evidence-based multilabel classification (declared vs inferred, confidence, per-label evidence, insufficient or unknown evidence, re-evaluated on every call) and relation checks between observed entities offered as observed fact, requirement or hypothesis. Classification never changes authorization. The five tools and their schemas are unchanged. Fictional fixtures only: no practical efficacy claimed.

- Post-diagnosis fixes (TASK-070, ADR 0047): a follow-up repeating a suspicion keeps one finding and one gap (notes preserved even for several follow-ups in one batch), vetoed or unauthorized operations leave procedures and variations, a discovery accepts the outcome's evidence label, and relations without an entity get a `fact_key`. No schema or tool change.

- Exploratory intelligence for routine-3 (TASK-069, ADR 0046): optional `entity`, `attribute` and `basis` on observations, evidence quality and fact-based memory (stale suspicions dropped, closed work not repeated, one candidate per fact), applicability-gated and composable domain knowledge (project management, workflow automation, SaaS, inventory), specific cross-field diagnostics, and a fictional before/after evaluation. Practical efficacy is not shown.

- R6: fix the six Windows baseline defects, let the `legacy` checkpoint read exact-pair sessions, and add installed-package validation and a Codex host probe (`evaluation/phase-r6`). Add `bugatlas install --tool-profile` and `bugatlas profile show|set` to change the server profile and Skills together with joint rollback, and an owner-only ACL for the benchmark collection store on Windows. The default profile stays `legacy`.

- Add the `qa-exploration` methodology Skill and the `bugatlas-routine` adapter, and `bugatlas skills install --profile legacy|routine` with ownership-verified, backed-up migration. The default stays `legacy`.
- Stabilize the MCP contract: self-contained tool schemas, actionable diagnostics, observation enrichment without duplicates, derived discovery evidence and rejection of evidence attached only to another target.
- Package the full knowledge catalog and Agent Skills with the runtime wheel and source archive.
- Add platform-aware writable storage, zero-configuration MCP startup, `bugatlas doctor`, and
  explicit-destination skill installation and removal.
- Add private multi-platform distribution builds and isolated artifact smoke checks. No public
  packages or releases have been created.
- Document private installation, MCP setup, upgrades, storage and uninstall in English and
  Brazilian Portuguese.
- Established the BugAtlas Python source package and development environment.
- Added the Phase 01 smoke test, quality checks and Python GitHub Actions workflow.
- Documented the architecture, testing methodology, roadmap and agent handoff workflow.
