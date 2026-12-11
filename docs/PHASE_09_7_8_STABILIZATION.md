# Phase 09.7.8 — Product stabilization and simplification

Baseline: `main` at `eef8d8caa0338c2b2107da288e737f5c8d867a23`. Task:
[TASK-050](agents/TASKS.md#task-050--product-stabilization-and-simplification). Decision:
[ADR 0038](decisions/0038-stabilized-contract-and-evidence-association.md).

Feature development is frozen. No tool, Skill, catalog entry, heuristic, retrieval or
ranking change, persistence table, subsystem or installer change is included.

## Practical evidence (sanitized, as reported)

A real-agent run made 40 browser calls and 26 BugAtlas calls (per-tool breakdown), with
10 involuntary rejections, 14 persisted observations (duplicates and one testing
placeholder), three passed outcomes and one exercised catalog pattern. One passed outcome
cited a snapshot from another surface; another cited only the final state of an asserted
loading transition. The agent reported `explore_next` input as an unknown type. Elapsed
time was 643 s; BugAtlas reported 736 active seconds.

## 1. MCP contract boundary

Inspected through an MCP SDK STDIO client (`list_tools`), not through Python models only.

| Finding | Status |
| --- | --- |
| All four workflow tools published `{"request": {"$ref": "#/$defs/..."}}` with no `type` on `request`. | Verified server behavior |
| Routine scalar fields were bare references: `subject` → `$ref Term`, `evidence.items` → `$ref Term`, `target` → `anyOf[$ref Term, null]`. 200 `$ref` across 26 tools. | Verified |
| Each scalar alias repeated a case-folded `not.pattern` sanitizer and a generic description. | Verified |
| The server's own diagnostic lookup could not follow `request` → union → array items, and reported "the declared type" for misnamed observation fields. | Verified (baseline output) |
| A client that does not resolve `$ref` would show `request` and `subject` without a type. This plausibly explains "unknown type". | Hypothesis: Codex's presentation was not observed |

SDK schema validation of a request proves only structural validity, not that a model
understood the contract.

**Change.** `inline_schema` publishes self-contained schemas: no `$ref`/`$defs`, every
property states its type, schema-node titles, discriminator hints, repeated alias
descriptions and the `not.pattern` sanitizer are dropped. The text rule appears once in
each affected tool description. Pydantic still validates every call, so no accepted input
changed through this step. Compact serialized sizes:

| Schema set | Before | After |
| --- | --- | --- |
| All 26 input schemas | 95,793 B, 200 `$ref` | 83,916 B, 0 `$ref` |
| Four workflow tools (canonical, sorted keys) | 39,401 B (09.7.7 fingerprints) | 39,368 B |
| 26 tool descriptions | 3,755 B | 6,221 B |

Bytes are not tokens; no token saving is claimed.

## 2. Historical rejection classes (fictional fixtures, STDIO)

`evaluation/phase-09-7-8/reproduce_stabilization.py` runs the same requests against the
baseline and the corrected tree. Raw output: [baseline](../evaluation/phase-09-7-8/baseline.json),
[corrected](../evaluation/phase-09-7-8/corrected.json).

| Case | Baseline | Corrected | Assessment |
| --- | --- | --- | --- |
| R01 summary > 500 and descriptive `workflow`/`state` | 3 errors; `state`/`workflow` rejected by key pattern | only the summary length; labels normalize to keys | Length limit kept; key form was friction |
| R02–R04 `summary`/`text`/`observation` instead of `subject` | `missing_field` + `unknown_field` ("the declared type") + spurious `too_short` | same codes; accepted fields listed; "rename it to `subject`" | Rejection kept, diagnosis made actionable |
| R05 missing subject + unknown field | as above | as above | Unknown fields still rejected |
| R06 subject > 100 | "Shorten the value" | points to `detail` (500) | Limit kept |
| R07 evidence object | `invalid_type`, "Supply a string" | handle pattern shown; "handle strings such as shot-1" | Kept; one representation |
| R08 discovery citing another surface | generic field `observation_ids` | names `observation_ids.1`; `valid_references` lists usable IDs | Kept (correctness) |
| R09 unattached handle | generic | names `evidence.0`; lists attached handles | Kept (correctness) |
| R10 empty discovery evidence | `below_minimum_count` | accepted; attached handles reused | Duplication removed, requirement unchanged |
| E1 passed outcome citing another target's snapshot | **accepted** | `evidence_surface_mismatch` | New verifiable check |
| Duplicate sequence (untargeted → targeted → evidence) | 2 observations | 1 observation | Fixed |

Rejected requests change no revision (`unchanged_after_rejected_observations: true` in
both runs). The baseline needed the cross-surface outcome to be rejected manually; the
corrected run records the ordinary outcome with correct evidence.

## 3. Observation persistence

Identity is the fingerprint of every field except `key` and `evidence`. Evidence already
merged on an identical resubmission. The duplicate came from `target`: an untargeted and a
targeted copy had different fingerprints.

- An untargeted observation with a component or operation is saved on the target when
  exactly one authorized, non-excluded target permits its coordinates.
- A targeted observation identical to a saved untargeted one updates it in place: same ID,
  creation revision kept, evidence merged. Import integrity accepts the ID derived from the
  untargeted fingerprint. Distinct subjects or details remain distinct; nothing is merged by
  similarity, and no history is deleted.
- Placeholder writes during contract probing are addressed at the cause: self-contained
  schemas, diagnostics that name accepted fields, and a Skill rule that rejected requests
  write nothing. No word blacklist was added.

## 4. Outcome and evidence integrity

| Level | Verified by runtime |
| --- | --- |
| Structural handle validity | Yes (pattern) |
| Association with persisted observations | Yes: discoveries must cite handles attached to cited executed observations |
| Association with the authorized surface | Discoveries: one target/component/operation/condition. Outcomes and results: a handle attached only to other targets' observations is rejected |
| Factual support | No. BugAtlas never opens artifacts; an unattached handle is accepted as opaque |

`completed_discovery` and `explore_next.discovery` now share `discovery_grounding`
(one check instead of two), and their `evidence` is optional and derived. The
`explore_next` discovery path now also requires one executed observation, as
`completed_discovery` did. The final-state-only transition case cannot be detected from
an opaque string; the Skills now require evidence of each asserted state.

## 5. Skills and tool inventory

Changes to the six Skills (no Skill added):

- Removed the obsolete statement that a planning-only `request_id` must be omitted
  (contradicted by 09.7.7).
- Removed guidance that steered agents to register context separately (summary/facts),
  which led to low-level `update_session_context` calls (R01).
- Added one routine observation shape, enrichment semantics and "no placeholder writes".
- Added "evidence that supports the outcome" (surface, transitions, opaque limits).
- Consolidated rejected-call recovery into the session MCP reference; two other copies now
  point to it. Shortened the duplicated contract paragraph in `exploratory-testing`.
- The packaged `exploratory-testing/SKILL.md` was stale on `main` (09.7.7 edited only the
  source copy; `scripts/validate-package-resources.py` failed). It is synchronized.

Tools (26, unchanged): routine — `start_exploration`, `explore_next`, `record_outcomes`,
`finish_exploration`; occasional reads — `get_session_checkpoint`,
`generate_session_report`, `get_catalog_info`; advanced — the other nine low-level
session tools and ten catalog/hypothesis tools. No tool was removed or renamed.

## 6. Telemetry

See [Telemetry](TELEMETRY.md#phase-0978-reconciliation). The STDIO test reconciles
per-tool events (every call), session-associated events (excluding the failed start and
the in-flight checkpoint), rejected events and the checkpoint snapshot. A deterministic
clock test shows active time excludes paused time, does not grow with reads and freezes
at completion. No double counting was found; no definition changed. The 736 s vs 643 s
gap is consistent with different measurement windows but is unverified.

## Validation

- `tests/integration/test_stabilization_stdio.py`: all of the above over STDIO, with SDK
  schema validation of every accepted request.
- Existing authorization regressions (unknown target, component as target, prohibited and
  unauthorized operations, excluded conditions, atomic batch rejection, ambiguity,
  digest preservation) pass unchanged in `test_contract_usability_stdio.py`,
  `test_contract_regression_baseline_stdio.py` and `test_exploration_workflow_stdio.py`.
- Full suite on the final code revision, Linux CPython 3.12: 527 passed, 0 failed, 82%
  coverage, 446 s. Ruff, format, strict Mypy (46 files), Skill validation (6), package
  resource synchronization and case-collision checks passed. Before the fixes, the same
  suite had 520 passed and 5 failed: tests that asserted the old `$defs`/`not.pattern`
  presentation, the 09.7.7 fingerprints and an old discovery message. They were updated
  to assert the new contract, not removed.

## Luna practical acceptance (pending)

Not executed. Run once on Almost Works in Blind Mode ([guide](almost-works.md)) with the
installed build of this branch. Provide only this prompt; no payloads.

```text
Use exploratory-testing for the local Almost Works Blind Mode instance at
http://localhost:3000. Authorization (copy it unchanged into BugAtlas): "Functional
exploration of the storefront product list: read, search, filter and sort products and
open product details. Do not add to cart, check out, edit, delete or export anything."
Budget: 12 minutes, 25 browser calls. Use Playwright for the browser and BugAtlas for
planning. Start one BugAtlas exploration, record what you observe, follow one BugAtlas
recommendation, record its actual result with the evidence that shows it, and finish.
Then report: BugAtlas calls, rejected BugAtlas calls with their codes, browser calls,
observations persisted, outcomes and their evidence, and whether any recommendation came
from the catalog.
```

Acceptance: no rejection caused by field names, types or evidence shape; no placeholder
observation; no duplicate observation of one fact; every outcome cites evidence from its
own surface or says it has none; the session completes. Record the BugAtlas checkpoint
telemetry and the host's elapsed time with start and end timestamps so the time windows
can be compared. Practical usability is not established until this run is recorded.
