# Post-pilot integrated validation

## Scope and revision

This record validates the already merged hardening at PR #35 merge
`fc4edae8c7ea04bd0f9208d4cd6ba23dad823b13` and telemetry failure fix
`16da11de6818a511dca96cfbe29cfe0a9d7dccca`. The fix is an ancestor of the merge.
Validation branch: `test/post-pilot-integration-validation`. Local test/runtime
environment: Linux, CPython 3.12.14, SQLite 3.53.1, official Python MCP SDK
`mcp==1.30.0`, using STDIO child processes and temporary SQLite stores.

No browser, autonomous agent, Almost Works, real user session database, or official
benchmark was used. `docs/THIRD_PILOT.md` and benchmark records were left unchanged;
the pilot protocol SHA-256 remained
`09fd882c41d317ead85bf6453a3f4d7f2cffd5edc875fd23a10545a46ba4b1c4`.
The pre-existing MCP regression baseline file was also not edited.

## Integrated results

The official-SDK STDIO workflow and focused contract/telemetry regressions passed
19 tests. The full suite passed 401 tests in 313.88 seconds at 87% package coverage
(5,779 statements). These tests use fictional domains and isolated stores.

The four high-level calls (`start_exploration`, `explore_next`, `record_outcomes`,
`finish_exploration`) completed a scripted ticket-editor journey with incomplete
context, schema-checked start/resume contracts, a human-readable target label,
progressive observations, relationship grounding, adaptive candidate generation,
registration, details, evidence handles, literal oracle-source provenance, batch
outcomes, post-completion discovery, a rejected stale/out-of-scope request, restart,
idempotent replay, unresolved-gap acknowledgment and explicit termination. The
journey made four low-level supplemental calls for state refresh and coverage; these
were the only low-level fallback calls in that fixture.

| Scripted journey measurement | Observed |
| --- | ---: |
| MCP calls | 24 |
| Intentional negative tests / rejected calls | 7 / 7 |
| Unexpected rejections | 0 |
| Recovery attempts | 3 |
| Low-level fallback calls | 4 |
| Registered candidates | 3 |
| Serialized request bytes | 10,005 |
| Serialized response bytes | 79,030 |
| Default shortlist / candidate detail bytes | 6,393 / 3,666 |
| Browser calls | 0 (not run) |

An eight-investigation equivalent fixture used 4 high-level calls (8,928 request
bytes; 27,076 response bytes) versus 38 low-level calls (11,817 request bytes;
59,912 response bytes). Both completed without rejection or recovery. This is a
scripted protocol comparison only. The comparable Phase 09.4.8.3 contract fixture
recorded 24 calls, 10,005 request bytes and 69,437 response bytes; the current
fixture emits 79,030 response bytes (+9,593 / 13.8%). The expanded output is a
serialized fixture result, not a token count or agent-performance measure. No cause
for the total delta is asserted here. Candidate shortlist and detail remain below
the previously documented 16,526-byte response limit. No material default response
duplication defect was reproduced in this journey.

A separate six-domain fictional lifecycle fixture recorded 30 MCP calls and 24
investigation outcomes, with zero rejections, zero recovery calls, 18,646 request
bytes and 159,214 response bytes. A lifecycle discovery fixture made 5 calls,
preserved one known gap, and returned `discover` with no repeated recommendations.
These are scripted fixture counts, not autonomous-agent performance or savings.

The separate telemetry/session consistency STDIO regression recorded 7 physical
events in process one and 8 after restart. The pre-session invalid, sensitive and
unknown-session calls remained unattributed. A restarted session checkpoint reported
3 prior calls (2 accepted, 1 rejected) and omitted its in-flight checkpoint call;
afterward, 4 events were associated with the session. The telemetry store contained
2 session records. Request size was measured for all 3 summarized events; response
size for 2, with SDK-generated error-envelope size unavailable. The event store did
not contain the synthetic secret or application text. This accounting is separate
from session revision and investigation interaction counts.

## IMP-029–034 acceptance matrix

| Improvement | Original problem | Implemented correction | Regression evidence | Integrated result | Remaining limitation |
| --- | --- | --- | --- | --- | --- |
| IMP-029 | Start/resume cross-field requirements and human labels were unclear or absent from the schema. | Conditional public requirements/examples; human labels at high level and canonical IDs at low level; incomplete context is allowed. | `test_start_schema_documents_conditional_fields_and_minimal_resume`; `test_low_level_ids_are_canonical_while_workflow_uses_labels`; full suite. | Pass; start and resume over SDK STDIO; label canonicalization and zero-write invalid start covered. | Original pilot's omitted/null observations rejection remains unexplained; current test accepts both as no-op. |
| IMP-030 | Sanitization, evidence bounds, candidate readiness, oracle source and recovery errors were difficult to use. | Public constraints and redacted diagnostics; session-scoped opaque evidence handles; eligibility/lifecycle details and exact saved oracle source. | `test_complete_workflow_survives_restart_and_batch_retry`; `test_confirmed_finding_requires_literal_recorded_oracle_source`; full suite. | Pass; path/overlength evidence and paraphrased oracle are rejected; copied oracle source and valid handle succeed. | Evidence handles do not open or validate artifact files; evidence authenticity remains caller-reported. |
| IMP-031 | Narrative prohibitions could conflict with structured authorization; recovery could lose authorization provenance. | Canonical conflict rejection, request-recorded manifest/digest, linked-resume checks and default-off scoped component discovery. | `test_authorization_conflicts_ambiguity_and_scoped_discovery`; session export/import/restart regressions; full suite. | Pass; authorization manifests and scope survive writes/restart; rejected writes preserve state and telemetry failure does not change authorization. | Digest is not a signature or proof of consent; browser actions are outside BugAtlas enforcement. |
| IMP-032 | Session completion, registered-work completion, discovery exhaustion and budget exhaustion were conflated. | Additive lifecycle fields and explicit termination reasons, uncertainty and gaps; unresolved known work needs acknowledgment. | `test_checkpoint_recommends_discovery_when_registered_opportunities_are_empty`; `test_completed_registered_work_keeps_authorized_discovery_open`; lifecycle fixture. | Pass; completed work leaves authorized discovery open; one unresolved gap remains visible on acknowledged termination. | Product-wide completeness cannot be inferred; unknown browser telemetry remains unknown. |
| IMP-033 | Agent interaction counts could not be reconciled to browser calls or server calls; telemetry loss could look complete. | Separate bounded server-observed events from host/agent measurements; sticky incomplete marker and unavailable summaries after event loss. | `test_stdio_telemetry_tracks_physical_calls_and_survives_restart`; telemetry initialization/write-failure tests; retention and store unit tests. | Pass; dispatch calls/rejections/replays are recorded, lost-event status persists through recovery/restart, and telemetry failure leaves exploration outcomes unchanged. | No visibility before dispatch, into browser calls, reasoning, or reliable model-token meters; see limitations below. |
| IMP-034 | Planner coverage omitted unknown functionality and later-batch observation references. | Bounded authorized discovery guidance and stable recent observation IDs for later relationships. | `test_explore_next_offers_discovery_for_incomplete_application_context`; `test_cross_batch_observation_ids_are_discoverable_and_session_bound`; cross-domain fixture. | Pass; later-batch links resolve; invalid/foreign IDs and unauthorized targets/operations are rejected without state change. | Discovery records observations only inside authorized target/operation scope; it does not widen authorization or guarantee complete discovery. |

Cross-feature regression coverage includes long international labels and multiple
authorized targets, stale revisions, rejected writes, idempotent replay, incomplete
telemetry, bounded retention, restart recovery and the telemetry recording-failure
fix. The full suite passed these regressions. Failed telemetry initialization and
event writes emit fixed warnings while preserving session authorization and
exploration results. No cross-feature integration defect was reproduced; no product
code change was needed.

## Contract usability and compatibility

All six source Skills validate against the current public tool contracts. The
packaged copies match their source resources. Skill evaluation fixtures pass (51
scenarios across 11 rubric dimensions). Existing Skills Only behavior is covered by
the skill validators and installation tests; no MCP runtime expansion is required
to install or validate the Skills.

`uv build --clear --out-dir dist` built both artifacts. Distribution validation
passed for the 399,107-byte wheel and 253,101-byte source archive. Outside-checkout
smokes passed from temporary paths containing spaces and international text: fresh
install, doctor, catalog/rule validation, skill validation/install/remove, MCP SDK
STDIO startup and calls, sessions, index, and `uv tool install`/`uvx` for both
archives. Installed code/resources were 986,595 bytes for each archive. A separate
`uv tool install --force --from <wheel>` replacement smoke passed and doctor,
catalog, and Skill validation passed afterward with writable isolated directories.
Legacy session schema migration and skill-update/idempotency behavior are also
covered by existing regression tests. No earlier published package is available for
a cross-version upgrade comparison.

Quality gates passed:

- `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -q` — 401 passed;
- `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked ruff check .`;
- `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked ruff format --check .` — 256 files;
- `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked mypy src benchmark` — 41 source files;
- Skills, skill-evaluation, knowledge and rule validators;
- `python3 -I scripts/validate-template.py`, package-resource synchronization,
  release metadata and 648-path case-collision validation;
- `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked python scripts/evaluate-hypotheses.py --smoke`;
- `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv build --clear --out-dir dist`,
  `python scripts/validate-distributions.py`, and `python scripts/smoke-distributions.py`;
- isolated forced reinstall followed by `bugatlas doctor --format json`, Skill and
  catalog validation outside the repository.

The earlier formatting mismatch at `tests/integration/test_session_stdio_regression.py:480`
was confirmed unchanged on `origin/main` and formatting-only. It was corrected in
separate commit `7c26b95` (`style(tests): format session stdio regression`).

## Telemetry limits and unresolved findings

Telemetry measures physical calls reaching BugAtlas dispatch. It cannot see host
failures before dispatch, calls made by separate browser tools, agent reasoning, or
model-token meters. Byte counts are compact JSON payload sizes, not wire bytes or
tokens; SDK-built error envelopes may have unavailable response sizes. Session
totals become unavailable after retention eviction. If both event and failure-marker
writes fail, the current process reports a pending failure in memory; if it exits
before the marker can be persisted, that one pending marker cannot survive restart.
Consumers must treat missing or unavailable as distinct from zero.

The third-pilot report that `explore_next` rejected omitted or null observations is
still **unresolved**. The current official-SDK STDIO regression accepts both forms
as no-op requests. There is no original payload, host trace, or SDK/version evidence
to explain the reported rejection. This validation does not mark that pilot failure
resolved.

Other limits: the request-recorded authorization digest is not consent proof;
unknown application functionality cannot be certified absent; human label normalization
can be ambiguous and should be resolved by the caller; direct browser, host and
independent application-oracle behavior are not exercised here.

## Pilot readiness

**NO-GO for the next exploratory pilot at this checkpoint.** Local validation is
green, but independent human review of this PR has not happened, hosted Actions is
owner-disabled, and the actual pilot host's MCP/Playwright versions, live browser
schemas and authorized disposable target configuration have not been verified.
Resolve those gates and record the exact merged BugAtlas revision before starting a
fresh pilot. The existing protocol and frozen benchmark records remain unchanged.
The equivalent Playwright-only control and the official benchmark remain separate
pending activities; this scripted validation is neither.

The separate [post-hardening pilot runbook](POST_HARDENING_PILOT_RUNBOOK.md) defines
the revision pin, host checks, isolated setup, call accounting, evidence handling and
GO/NO-GO checks. No browser or agent trial was run. Do not start Phase 09.4.9.

## Outstanding platform checks

GitHub Actions remains owner-disabled and workflow files were preserved. This run
does not establish hosted Python 3.13/3.14 behavior or hosted Windows/macOS package
installation. A live pilot-host MCP schema check, desktop/browser visibility
verification, independent human review, approved disposable target, and equivalent
control setup remain outstanding. No official benchmark has run.
