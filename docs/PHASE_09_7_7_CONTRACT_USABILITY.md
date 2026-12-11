# Phase 09.7.7 — Contract usability and target resolution

Baseline: `main` at `0580f63b21c46c6c781745412685735ef5d40581`. Task:
[TASK-049](agents/TASKS.md#task-049--contract-usability-and-target-resolution). Decision:
[ADR 0037](decisions/0037-shared-target-reference-resolution.md).

The exploratory engine, catalog, retrieval and ranking are unchanged. This phase fixes the
contract between an agent and the existing runtime.

## Confirmed root causes

| Reported failure | Cause | Status |
| --- | --- | --- |
| 9. Returned canonical target ID rejected (`authorization_unknown_target`) | `_observations` built `target_by_id` but validated `target` only against `slug(label)`. A `target_…` ID never matched. Reproduced against the baseline over STDIO. | Fixed |
| 4. Observation array rejected with `expected: null` | `observations` accepted only the batch object. The diagnostic lookup ignored the `$ref` option in `anyOf` and reported only `null`. | Fixed |
| 7. `request_id` rejected on a planning-only call | An explicit validator rejected it. Planning registrations already use candidate-derived idempotency keys. | Fixed: accepted and ignored |
| 10. Component name used as target | Component names are not targets. | Kept as rejection, now with `valid_references` |
| 5. Descriptive low-level surface values | `Surface` fields require canonical keys. Descriptions did not say where those keys come from. | Descriptions improved; labels' key forms resolve |
| Low-level surfaces later classified `target_not_authorized` | `update_session_context` accepted out-of-scope surfaces silently. Classification appeared only in coverage and finalization. | Fixed: `scope_diagnostics` in the receipt |
| 1, 2, 6. URL environment, unsupported fields, unknown fact keys | Caller used fields the contract does not define. | Kept as rejection; descriptions clarified |
| 3. `authorization_ambiguous` | Restriction words in the statement without `restriction_resolution` and structured exclusions. | Rejection preserved; recovery guidance now names the exact fields |

## Unresolved historical causes

- **8. Human-readable label rejected.** The original values are unavailable. The baseline
  accepts the exact and case/spacing-normalized label (see `baseline.json`). A likely cause
  is punctuation or accents that the baseline `slug` kept. That cause is not proven. The
  corrected resolver accepts those forms when the match is unambiguous.
- **Empty historical shortlist.** No observation reached the persisted planning context, so
  it is not evidence of a retrieval defect.

## Contract corrections

- `start_exploration` start and resume return `targets` (canonical `id`, label, canonical
  components, operations, conditions, `discover_components`, `discover_conditions`) and the
  structured exclusions. Guidance names `targets[].id` and the next `expected_revision`.
- `explore_next.observations` and `start_exploration.initial_observations` accept a bare
  observation array. It is normalized to the batch object before validation. The request
  digest, revision guard, atomicity and idempotency are unchanged. The schema advertises
  both forms.
- Diagnostics for a nullable object report `null or object`. Target errors list up to 12
  `valid_references` in `id (label)` form, drawn only from the authorized scope.
- `explore_next` ignores `request_id` when there is no observation batch or discovery.
- `update_session_context` resolves target keys and aliases. It returns `scope_diagnostics`
  for each submitted surface that remains out of scope. Such surfaces are never eligible
  investigations.
- An observation with an explicitly excluded condition is rejected as
  `authorization_prohibited`, like an excluded operation.
- `get_catalog_info.source_revision` reports the build's committed revision, or
  `unavailable` when the package carries no source metadata.
- Descriptions and examples cover environment labels, target labels, the authorization
  statement, structured exclusions, `restriction_resolution`, initial observations,
  components, operations and discovery policies.

## Target resolution behavior

One resolver (`bugatlas.sessions.references.TargetResolver`) serves workflow observations,
spontaneous discovery and low-level context updates. It accepts:

1. the exact canonical target ID returned by BugAtlas;
2. the exact authorized label;
3. their normalized form (case, accents, spacing and punctuation folded), when unambiguous.

If a reference matches different targets through an ID, label or normalized form, it is
`authorization_ambiguous_target`. An unmatched reference is `authorization_unknown_target`.
Both errors include `valid_references`. The resolver never fuzzy-matches or creates a
target. New sessions whose normalized labels collide are rejected as `invalid_scope`.
Existing sessions load unchanged: the authorization digest, fixed charter and exclusions are
not touched. The low-level context path keeps exact legacy IDs first.

Components, operations and conditions use one `canonical_term` function at initialization,
observation persistence, context updates, discovery and opportunity generation. Outcome
recording reuses the canonical coordinates saved with the observations. Only aliases listed in the shared vocabulary apply. Non-English or custom labels
(`Tabela de remessas`, `Filtrar`) keep their own keys and are not translated. The new
aliases `clear_filter(s)` and `reset_filter(s)` map to `filter`: they reset read-only view
state. Bare `clear` and `reset` stay unmapped because they can mean persistent deletion or
restoration. In context updates, an alias applies only when it lands on a key already
authorized for that target. Component and condition discovery policies are unchanged.

## Before and after SDK reproduction

`evaluation/phase-09-7-7/reproduce_target_references.py` runs a fictional three-target
session over an MCP SDK STDIO client.

| Attempt | Baseline `0580f63` | Corrected |
| --- | --- | --- |
| `start` returns target mapping | no | yes |
| Observation target = returned canonical ID | `authorization_unknown_target` | accepted |
| Exact label | accepted | accepted |
| Normalized label | accepted | accepted |
| Component name as target | `authorization_unknown_target` | `authorization_unknown_target` |
| Bare observation array | `invalid_value (expected: null)` | accepted |
| Planning-only `request_id` | `invalid_combination` | accepted |

Raw outputs: [baseline](../evaluation/phase-09-7-7/baseline.json),
[corrected](../evaluation/phase-09-7-7/corrected.json).

## Observation persistence and catalog contribution

`tests/integration/test_contract_usability_stdio.py` exercises a fictional shipment
ledger. It has three separately authorized targets: a data table with search, filter, sort
and pagination; a read-only detail view; and a non-persistent help dialog
(`edit_draft`/`discard_draft`). The fixture also has a custom component label, exclusions
for a target, operations and a condition, and authorized and unauthorized conditions. The
test uses an MCP SDK STDIO client and validates every request and response against the
discovered schemas.

- The first `start_exploration` attempt succeeds with a bare `initial_observations` array.
- One observation batch uses the returned ID, the exact label and a lower-case label across
  two targets. It also includes a `clear filters` observation. Five observations are
  persisted on the canonical target IDs, and the authorization digest is unchanged.
- The batch reaches the catalog planner. The compact shortlist registered catalog patterns
  `SEARCH-005` and `SEARCH-001` as `registered_in_progress` investigations.
- A synthetic `passed` outcome is recorded for one investigation. The session finishes as
  `completed`, and resume returns the same target mapping and digest.
- Low-level context resolves `shipment_ledger`/`table`/`paginate` to the canonical surface.
  It reports `billing_settings` as `out_of_scope` (`target_not_authorized`) immediately.

## Authorization regression results

Each case below is rejected. The session revision is verified unchanged after each one:

| Case | Result |
| --- | --- |
| Unknown target (`Billing settings`) | `authorization_unknown_target`, `requires_operator`, `valid_references` |
| Component name as target (`data_table`) | `authorization_unknown_target` |
| Prohibited operation (`export`) | `authorization_prohibited` |
| Unauthorized operation (`update`) | `authorization_operation` |
| Batch with one valid and one unknown target | rejected at `observations.1.target`; nothing persisted |
| Malformed `observations` (string) | `expected` names `object`, not only `null` |
| Colliding labels at start (`Shipment ledger`/`shipment-ledger`) | `invalid_scope`; no session created |

Unit tests cover ambiguous ID/label collisions in legacy scopes, unknown references with
bounded hints, vocabulary without implicit translation, and resolved context surfaces. A
resolved surface never widens scope, and excluded conditions stay excluded.

## Rejected request counts

| Run | Calls | Rejected | Intentional |
| --- | --- | --- | --- |
| Corrected SDK acceptance (`test_contract_usability_stdio`) | 22 | 7 | 7 |
| Historical real-agent run (reported) | n/a | 10 | 0 |

The SDK run establishes technical correctness only. It is not an autonomous-agent usability
measure.

## Schema size

Input schemas for the four workflow tools grew from 36,298 to 39,401 UTF-8 bytes (+8.5%).
The growth comes from the requested descriptions, examples and array shorthand.
Fingerprints are in `evaluation/phase-09-7-7/schema-fingerprints.json`; the regression
ceiling moved from 38,000 to 40,000 bytes.

## Real-agent validation (pending)

Practical usability is **not** proven until Luna runs the prompt below. Record each
BugAtlas call, rejected request and administrative call (`get_test_session`, checkpoints,
schema or document lookups).

```text
You are testing a fictional application that you are explicitly authorized to explore:
<fictional app URL kept outside BugAtlas>. Use Playwright for the browser and BugAtlas for
planning. Authorization (copy it unchanged into BugAtlas): "Functional exploration of the
fictional inventory app. Read, search, filter and sort the product list and open product
details. Do not create, edit, delete or export records."

1. Start one BugAtlas exploration with that authorization.
2. Use Playwright to observe the product list's filtering.
3. Save what you observed in BugAtlas, referencing the target BugAtlas returned.
4. Ask BugAtlas for guidance, perform one suggested investigation in the browser, and record
   its actual result.
5. Finish the session and report: BugAtlas calls, rejected calls, administrative calls, and
   whether any recommendation came from the BugAtlas catalog.
```

Acceptance: the first start attempt succeeds, the observation persists by a returned
reference, a catalog-grounded recommendation is received, an executed investigation is
recorded and the session completes. No manually authored payload is provided to the agent.

## Local validation

Linux, CPython 3.12. Full suite: 524 passed and 1 failed (82% coverage, 436.85 s). The
failure was the old assertion that rejected a planning-only `request_id`. That test now
asserts the new behavior. After the final edits, the affected files pass (177 tests):
contract regression, workflow, sessions, Skills, Phase 09.7 STDIO, the new STDIO acceptance
and resolver unit tests. Ruff, formatting, strict Mypy and Skill validation (6) passed.
GitHub Actions is disabled, so there is no hosted evidence.
