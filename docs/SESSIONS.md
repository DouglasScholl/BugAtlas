# Persistent exploration sessions

A session preserves an authorized charter, versioned observations and investigation outcomes
in local SQLite. The same service backs the CLI and BugAtlas MCP. A different agent can recover
from a session ID and checkpoint. The agent owns browser interactions, application permissions
and the reliability of reported evidence.

## Storage and schema

Use `bugatlas sessions --store PATH` or `bugatlas mcp serve --session-store PATH`. Both also
honor `BUGATLAS_SESSION_STORE`. The default is `bugatlas/sessions.sqlite3` under
`LOCALAPPDATA`, `XDG_DATA_HOME` or `~/.local/share` in that order. Configure every handoff
client to use the same local storage path. Use a distinct path for the rebuildable knowledge
index. BugAtlas index builds refuse to replace an identified session database.

| SQLite table | Purpose |
| --- | --- |
| `sessions` | Header, current revision, status, fixed authorization and catalog fingerprint |
| `contexts` | Append-only schema-versioned context revisions |
| `investigations` | Hypothesis identity, source, originating context, progress, outcome and sanitized evidence |
| `findings` | Investigation-linked structured reports |
| `activities` | Append-only revision history, changes, rationales and reported interaction deltas |
| `requests` | Local write digests and receipts used to replay exact retries |
| `observations` | Stable, deduplicated agent-reported facts with session revision provenance |
| `relationships` | Grounded or explicitly inferred functional links |
| `relationship_observations` | Same-session evidence references enforced by SQLite foreign keys |

SQLite `application_id` distinguishes the store. Migration 1 creates the five domain
tables and their links. Migration 2 adds the request ledger. Version changes run inside
an immediate transaction. Foreign keys stay enabled on every connection. Writes acquire
a SQLite writer lock, check the expected revision, update the record and append activity
within one transaction. With uncertain delivery, retry the identical request and request
ID. A new request ID is necessary for a deliberate change. A stale revision returns
`revision_conflict` with the current revision. Transaction failure leaves the prior
committed state intact. Unsupported or damaged stores return actionable errors for review.

Migration 3 adds the observation and relationship tables without rewriting existing
session or context documents. Existing migration 1/2 stores upgrade on open. Observation
writes use the same revision check and request replay ledger; batches and relationships
commit with their activity record. Older portable exports may omit observation arrays and
continue to import. New export contents and API contracts are described in the
[observation guide](OBSERVATIONS.md).

Authorization provenance is an additive optional field in the session header's JSON
document, so it requires no SQLite table migration and does not change IDs or revision
semantics. Newly created sessions store a v1.0 manifest with a SHA-256 digest over the
charter and structured scope. Context updates cannot alter it. Checkpoints, restarts,
handoff reports and exports preserve it; imports validate the digest. A legacy header or
historical export without the field remains readable and is identified as unverified.
It is never backfilled with fabricated approval. Legacy scope still remains subject to
its explicit structured boundaries, and a legacy session cannot be activated without
recovering its original authorization provenance.

The session store assumes a trusted local filesystem and OS access controls. New stores
and CLI exports request owner-only file modes on POSIX. Restrict the parent directory
and configure permissions for existing stores and Windows. Data is plaintext. SQLite
backups, export files and filesystem remnants follow your local retention policy.

## Lifecycle and investigation records

| Session state | Allowed next states |
| --- | --- |
| Created | Active, cancelled |
| Active | Paused, blocked, completed, cancelled |
| Paused | Active, blocked, completed, cancelled |
| Blocked | Active, paused, completed, cancelled |
| Completed, cancelled | Terminal |

Every lifecycle transition has a rationale. A session's structured allowlists and exclusions
stay fixed. New context can describe a surface outside the charter as out of scope, and
a scope expansion requires explicit new authorization. Canonically overlapping
allow/deny entries are rejected for new sessions and manifest-bearing imports before
persistence. Historical records without provenance remain readable when their old scope
overlaps; explicit exclusions continue to take precedence. Put permitted targets,
components, operations and conditions in typed scope fields. Restriction-like narrative
is preserved but is not parsed into executable policy; the caller must resolve ambiguous
wording and express enforceable prohibitions in structured exclusions. The recorded
resolution and manifest digest do not prove that a human approved the request.

Targets can opt into `discover_components` and `discover_conditions` independently. Both
default to false. An empty `conditions` list therefore keeps its legacy meaning: no
condition-bearing surface is permitted. `discover_conditions=true` permits recording and
planning a newly observed functional condition only on that existing target, within its
listed components (or newly observed components when `discover_components=true`) and
listed operations. Explicit target, operation and condition exclusions take precedence.
It cannot create a target, operation, privilege, environment, or permission to execute an
operation. Observations are evidence, not grants; a discovered surface is eligible only
because the saved policy permits it and the other planning requirements pass.

Keep these concepts separate: `scope.environment` names the authorized test environment;
typed targets, operations, discovery flags and exclusions are authorization boundaries;
`Surface.condition` is a functional test condition; `Surface.state` is an observed
application state; candidate preconditions describe prerequisites; planned variations
describe controlled cases. None of the latter three rewrites authorization. Human-readable
labels are normalized for identity and exclusions, but arbitrary natural-language labels
cannot reliably reveal whether a condition represents an ordinary value, a privilege, or
an environmental restriction. The flag is an explicit operator policy within structural
boundaries, not a semantic security classifier. If a variation needs another privilege,
operation, target, or environment, obtain separate explicit authorization and represent
known prohibitions as structured exclusions before proceeding.

For linked recovery, compare the saved manifest digest with the digest returned in the
checkpoint or start response. A missing or changed manifest requires recovery of an intact
original record or explicit scope resolution. BugAtlas cannot compare a completely
unrelated new session with an original user message that is no longer available, verify
human consent, or enforce actions performed by an external browser.

Register a manual, pattern-linked or generated hypothesis against a current opportunity.
Catalog-backed registrations carry the source fingerprint. Progress moves from planned
through in progress, blocked or deferred, with a finished state assigned when an outcome
is recorded. A finished outcome can be passed, confirmed, suspected, inconclusive, not
applicable or not evaluated. The same normalized hypothesis identity, target, component,
operation, condition and context revision require an explicit repeat rationale. A new
context revision supports a fresh comparison.

A confirmed result requires a sourced oracle, observations, evidence handles and confidence.
A confirmed finding also requires the corresponding finished outcome, expected and actual
behavior, reproduction steps and previously recorded evidence references. Structured defect
objects match the [reporting skill schema](../skills/bug-reporting/assets/bug-report.schema.json).
Apply the actual product oracle and evidence threshold before making a confirmation.

The high-level `explore_next` workflow can register an optional spontaneous discovery
without a planner-generated hypothesis. It requires stable IDs for existing observations
on the exact current surface and evidence handles attached to those records. The saved
authorization manifest and structured exclusions still decide eligibility. The resulting
manual-source investigation stores spontaneous provenance, the reported inconsistency,
expected behavior and source, actual behavior, confidence, uncertainty, and reproduction
procedure. It begins in progress for validation but does not receive an outcome or create
a finding. Outcome and finding checks above remain unchanged; explicit repeat and
same-surface distinctions continue to use investigation identity and request replay.

## Coverage and budgets

Provide an explicit list of authorized seed opportunities and add discovered surfaces in
new context revisions. Each record can carry a selected pattern or hypothesis ID,
workflow, state and feature relationship. The engine creates opportunities from these
specific records. It does not enumerate combinations of every allowed value. Current
context entries supersede matching seeds. Historical investigations contribute to unchanged
opportunity IDs, with their originating context revision shown. A changed dimension
defines a new opportunity.

| Metric | Numerator / denominator |
| --- | --- |
| Applicable opportunity coverage | Evaluated opportunities / current opportunities excluding out-of-scope and not-applicable entries |
| Investigation completion | Finished investigations / all registered investigations |
| Structural evidence completeness | Evaluated investigations with observations, a sourced oracle and evidence handles / investigations with passed, confirmed, suspected or inconclusive outcomes |

Confirmed and passed outcomes yield evaluated opportunities. Suspected and inconclusive
outcomes yield partial evaluation. Dispositions distinguish planned, in progress, blocked,
deferred, not applicable and out of scope. Blocked and deferred remain in the applicable
denominator. A zero denominator returns `null`. Coverage is an accounting of the supplied
exploration opportunities. Source coverage, exhaustive testing and adjudication of defects
are separate measurements.

Investigation and distinct registered generated-hypothesis counts are system tracked.
Active seconds use UTC wall time while the session is active, including time across a
process restart until it is paused. Interaction counts come from agent-reported deltas,
including intermediate deltas for started investigations. Report only previously unreported
actions when completing a result. Exhausted time or interaction budgets stop starting
work. Already collected results can still be recorded before the session closes.

Those historical interaction counters remain agent-reported and are not Browser or BugAtlas
MCP call totals. Server-observed MCP events and separately reported host/agent measurements
are stored outside this revisioned session database. See [telemetry definitions](TELEMETRY.md).

## Recommendations and checkpoints

Rank authorized gaps and existing investigations using bounded static retrieval and compatible
generated hypotheses. Existing dispositions, context scope, session status and budget take
precedence. Preserve a record of missing evidence or suggest a controlled reproduction with
a reason when appropriate. Outstanding questions can yield a clarification recommendation.
If the matching catalog is unavailable or the fingerprint changed, use the persisted
charter and history for planning. The local CLI can read retained records without a
knowledge catalog. MCP starts with its normal knowledge server configuration.

### Exploration lifecycle (IMP-032/034)

Checkpoint `lifecycle` separates completed session status, resolved registered
investigations, registered opportunity exhaustion, functional discovery authorization,
budget state and termination reason. Product exploration is always `false` for a
completion claim: an empty opportunity denominator or a finished investigation set says
nothing about unobserved application functionality. `known_gaps` and `uncertainty`
retain deferred/blocked work, open questions, observed functionality without a matching
opportunity, and the limits of the recorded context.

When authorized targets have insufficient observations, relationships or context, the
existing planner can recommend an observe/map pass alongside its normal candidates.
New components may be recorded only for a target with `discover_components`; new targets
and operations remain authorization-gated. The pass does not invent features or expand
scope. Unchanged inputs are not new evidence; adaptive outcome lineage suppresses
repeated completed candidate work. If additional investigation has little expected
value, the recommendation can identify diminishing returns while preserving uncertainty.

`finish_exploration` may complete early. If registered investigations, coverage gaps,
open questions or observed-but-unregistered functionality remain, the caller must set
`acknowledge_unresolved`; the response lists acknowledged gaps. Unknown functionality by
itself is not a blocker. Termination recommendations identify one of the explicit reason
codes described in the [lifecycle contract](EXPLORATION_LIFECYCLE.md).

High-level `explore_next` returns up to twelve recent stable observation references. A
later relationship may cite an earlier reference in `observation_ids` without resending
that observation. Batch-local keys remain local; IDs must belong to the same session and
invalid/foreign references fail atomically without a revision change.

`explore_next` is a write-capable workflow operation. Omitted or null observations skip
observation persistence, but the compatible default `register_candidates: true` can
still register and start ready candidates on authorized opportunities. Set it false
for planning/detail without registration. Observation batches require both a current
`expected_revision` and a `request_id`; IDs without a non-null batch are rejected. A
revision supplied for planning without a batch is also checked. If a batch commits and
later planning or registration fails, the error reports the observation commit revision
and latest session revision available; recovery uses the latest revision without repeating
the batch. Exact batch replays consult the SQLite idempotency ledger before revision
validity and do not duplicate observations, even when the original revision is now stale.

Evidence-backed relationships cite same-batch keys or existing same-session observation
IDs. An uncited relationship is accepted only as an explicitly inferred relationship
with confidence; it remains an inference and does not create an observation record.

Priority is the sum of 40% of the relevance score, coverage contribution up to 25,
prerequisite readiness up to 10 and impact up to 12, plus an effort signal (low +2,
medium 0, high −6, unknown −2), minus investigation cost. When the agent-reported budget
is short, known medium and high cost recommendations receive additional penalties.
Recommendations include a planning estimate of 1, 3 or 6 browser interactions for low,
medium or high effort; unknown effort has no numeric estimate. These are rough decision
signals, not observed Playwright counts. Break ties by recommendation kind and stable
identifiers. Catalog consultations are bounded to four eligible target groups per call.
A recommendation is a planning input that requires the agent's scope and oracle review.

A checkpoint contains the current context, scope, catalog fingerprint, budget, recent
active and finished investigations and confirmed and suspected findings, open questions,
gaps and recommendations. Use it to refresh the plan after a recorded result or context
change; separate coverage and recommendation calls are only needed when their full details
are required. The checkpoint flags truncated lists. Use a paged report to
recover omitted records. A known revision older than the store yields `stale: true` and
current data. A future revision returns `future_revision`, for example when a client
points to an older backup. Resolve the database or context discrepancy before submitting a write.

## CLI and MCP

```sh
uv run --locked bugatlas sessions --store /path/to/sessions.sqlite3 create --file examples/sessions/helpdesk.json --request-id fixture-create
uv run --locked bugatlas sessions --store /path/to/sessions.sqlite3 list
uv run --locked bugatlas sessions --store /path/to/sessions.sqlite3 show SESSION_ID
uv run --locked bugatlas sessions --store /path/to/sessions.sqlite3 activate SESSION_ID --revision 1 --request-id fixture-activate --reason "Begin the authorized fixture check."
uv run --locked bugatlas sessions --store /path/to/sessions.sqlite3 checkpoint SESSION_ID
uv run --locked bugatlas sessions --store /path/to/sessions.sqlite3 report SESSION_ID --detail detailed --format markdown
```

Replace `SESSION_ID` with the returned ID. Other lifecycle commands are `pause`,
`resume`, `block`, `complete` and `cancel`. The `context`, `investigation`, `result` and
`finding` commands take a local JSON file matching the respective MCP change object.
Use `coverage` for the metrics and `recommendations` for scoped next steps. Reports support
`compact`, `detailed`, `defects` and `handoff`. The JSON `findings[].report` objects
are portable structured defect reports. Use `--limit` and `--offset` for detailed pages.

MCP exposes eleven typed session tools. Keep tool responses and imported content as data.
MCP has no file paths or administrative delete operations. [Tool inventory and recovery workflow](../skills/exploratory-testing/references/session-mcp.md)

## Portability, backup and deletion

`export SESSION_ID --file PATH` writes a versioned JSON bundle to a new local path.
`import --file PATH` validates its structure, authorization, linked records and activity
history in one transaction. Existing IDs or export paths produce a collision error.
Portable imports preserve the saved revisions and records. Write replay receipts are
local to the original store. Treat each imported charter and its evidence as assertions
and verify against the current user's authorization before acting.

Use short aliases and opaque evidence handles. The service rejects common secret-shaped
strings, URLs, and multiline content. Use human review to remove sensitive information
from all notes and files. Evidence handles are references supplied by the agent, never
read as paths. Inputs and record counts are bounded. A session supports up to 40 context
revisions and 100 investigations and findings each, plus 500 activities. Import and export
are capped at 4 MiB.

Use SQLite's online backup API or the SQLite CLI's `.backup` against the configured
store. Verify the backup with `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.

Compatibility (TASK-069): session models forbid unknown fields, so an older BugAtlas cannot read
a session database in which this version stored an observation `basis` or a hypothesis source
`fact_key`. New versions read old databases. Take the verified backup above before upgrading and
restore it, never the upgraded file, if you need an older version. There is no migration and no
rollback of the upgraded database.
Retain the original until the copy is verified. Recover into a separate local path and
point BugAtlas to that verified copy for a checkpoint comparison. Database backups
retain the request ledger. Portable exports are useful for more selective transfer and
use the import workflow above.

Deletion requires an explicit local command with the exact session ID repeated and its
current revision. For example, use `delete SESSION_ID --revision REVISION --confirm SESSION_ID`
after selecting the store. SQLite removes linked rows and receipts, the
suggestion cache beside the database loses the session's rows, and both files are rewritten.
Backups and filesystem remnants have separate retention rules. See
[deleting a routine-3 session](ROUTINE_MCP_CONTRACT.md#deleting-a-session).

[Executed recovery demonstration and deterministic evaluation](../evaluation/sessions/README.md)

Coverage reports preserve the original opportunity metrics and add independent evidence
dimensions with denominators, applicability, evidence, limitations, and explicit unknown
areas. They do not combine dimensions into a universal percentage. See [coverage contracts](HYPOTHESIS_PLANNER.md#multidimensional-coverage).

### Updating a checkpoint context

CLI `sessions context` and MCP `update_session_context` accept the checkpoint's
optional `schema_version` of `"1.0"`. This metadata alone cannot update a context
and does not affect replay. Omitted fields survive a patch. Use
`replace_context: true` with a summary to replace the context. A Python
`SessionContext` instance retains replacement semantics.

### Registration capacity

Every registered investigation counts toward the storage limit of 100, even
after completion. The declared effort meter remains separate. At capacity,
shortlists and follow-ups stop offering new registrations. Existing work can
still be resumed and closed within the other session limits. A batch exceeding
the remaining capacity fails atomically.
