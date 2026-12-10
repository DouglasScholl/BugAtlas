# Observation and relationship engine

Phase 09.4.6.2 adds a domain-independent, session-scoped record of what an agent
reports about an application. It is an input model for later systematic variation and
invariant work. It does not run browser actions, decide whether an observation is true,
or generate hypotheses.

## Reporting a compact batch

`bugatlas.sessions.observations.ObservationBatch` accepts one to 30 observations and up
to 50 relationship drafts in one revision-checked write. Each item uses familiar labels;
agents do not supply internal record IDs. A batch-local `key` is optional and only helps
another item in that batch cite a new observation. Omit fields that are not known.

```json
{
  "expected_revision": 7,
  "request_id": "tickets-observations-02",
  "observations": [
    {
      "key": "editor",
      "kind": "attribute",
      "subject": "Ticket title",
      "target": "ticket_editor",
      "entity_id": "ticket-19",
      "attribute": "title",
      "value": "Network outage",
      "provenance": "observed",
      "evidence": ["reopen-check-3"]
    },
    {
      "key": "dashboard",
      "kind": "entity",
      "subject": "Ticket row",
      "target": "support_dashboard",
      "entity_id": "ticket-19",
      "provenance": "observed"
    }
  ],
  "relationships": [
    {
      "kind": "workflow_transfer",
      "observation_keys": ["editor", "dashboard"],
      "description": "The ticket is shown after reopening the queue.",
      "provenance": "observed"
    }
  ]
}
```

The Python service entry point is `SessionService.record_observations(session_id, batch)`.
Agents can submit the same compact JSON through
`bugatlas sessions --store PATH observe SESSION_ID --file observations.json`. Read records
with `observations` and `relationships`, or get a revision-consistent bounded recovery
view with `observation-summary`. The existing public MCP inventory is unchanged; the
service is ready for a later high-level MCP workflow.

The fictional payload-size fixture serializes five observations and one relationship to
1,843 UTF-8 bytes, including one revision and request ID for the whole batch. A simple
report-and-recover interaction needs a session revision read, one batch write, and one
compact-summary read; individual observations do not need separate writes or storage IDs.

## Observation fields

`kind` describes the record shape: feature, component, entity, attribute, operation, value,
constraint, state, transition, derived value, condition or free-form note. `subject` is
required; other application terminology is open text, not a taxonomy enum. Optional
structured anchors include target, component, condition, entity and parent entity IDs,
attribute, operation, state and scalar value. They support deterministic joins without asking the reporter to
classify every sentence.

`provenance` distinguishes `observed`, `stated_requirement`, `inferred`, `hypothesis`,
`unknown` and `excluded`. Confidence records the agent's uncertainty and is required for
inferred observations and relationships; it does not turn a hypothesis into a fact.
Contradictory claims remain separate records,
with their own provenance and evidence. Missing details stay missing. `evidence` stores
sanitized handles supplied by the agent; BugAtlas does not open or interpret those files.

For `kind="feature"`, optional `capability_status` distinguishes observed, documented,
inferred, absent, unknown and out-of-scope capabilities. The feature subject is an
open-vocabulary capability label; target is required context for interpreting it. Inferred
capability status requires confidence. Use `absent` only when a capability was checked or a
documented requirement confirms its absence; omit the field while it remains unknown.
`out_of_scope` records a scope restriction and does not assert product functionality. A
session observation records reported evidence, not a verified fact or permission to act.

Input variation data is attached only when observed or useful: named dimensions, supported
values, boundary markers and values, equivalence classes with optional rationale, and
operation sequences. These structures make future combinatorial exploration possible
without generating combinations in this phase. Values are generic scalars; no domain or
benchmark values are built in.

## Relationship semantics

Relationship kinds cover shared data, parent-child records, dependent attributes, derived
calculations, state-dependent operations, cross-feature persistence, configuration
dependence, workflow transfer, business constraints and operation sequences. A supplied
relationship must cite observation IDs or batch-local observation keys, unless its
provenance is explicitly `inferred`. Inferred records also require a confidence value.
The service resolves batch keys to stable observation IDs in the same transaction.

Deterministic discovery is deliberately narrow:

- A `shared_data` relationship is inferred when the same explicit `entity_id` appears in
  observations attached to more than one target. It cites one stable representative
  observation from each target and uses medium confidence. It does not assert persistence
  or equivalent behavior.
- A `parent_child` relationship is recorded when a structured `parent_entity_id` matches
  another observation's `entity_id`. It cites the child and a matching parent observation.
  Unknown and excluded children are ignored; the relationship keeps the least certain
  provenance and confidence among its cited observations.
- Other relationships are recorded only when supplied by the agent. Domain labels or
  words that happen to appear together never create an edge.

Unknown and excluded observations are not used to discover links. A relationship's
references are enforced as same-session SQLite foreign keys. The stored provenance,
confidence, evidence references and observation IDs make each proposed link auditable.

## Persistence and compatibility

SQLite migration 3 adds `observations`, `relationships` and
`relationship_observations` to the existing session store. Migration runs in the existing
immediate transaction with foreign keys enabled. Prior migration 1 and 2 stores are
upgraded on open. Existing session and context records retain their format. Exports from
before this extension omit the optional observation arrays and still import; new exports
carry observation/relationship documents, stable fingerprints, revision metadata and
links. Import validates the records, their fingerprints, session revisions and references
before commit.

Observation writes use the existing session revision check, exact-request replay ledger and
single transaction. Repeating identical content has the same stable ID; evidence handles
are merged up to the per-record bound. Conflicting values have different fingerprints and
remain visible. Failed batches roll back observations, relationships, activity and receipts
together. Records survive process restart and can be recovered from the same SQLite store.
Each session is bounded to 1,200 observations and 1,200 relationships; exports retain the
existing 4 MiB size cap. Inputs, strings, references and lists have model-level limits.

Stable IDs are deterministic hashes of the session ID and normalized structured record
content. Revisions retain first-created and last-updated session revisions. Relationships
are deduplicated using their kind, cited observation IDs, description, provenance and
confidence. A context revision is not changed by observation writes; the session revision
and append-only activity history record them independently.

## Limits and follow-up

The requester's three supplied pilots were: BugAtlas pilot 1, 58 browser calls and 19
BugAtlas calls with zero confirmed defects; BugAtlas pilot 2, 58 browser calls and 70
BugAtlas calls across eight completed investigations with zero confirmed defects and two
hypothesis attempts returning no ready hypotheses; and a control without BugAtlas, 60
browser calls with zero confirmed defects. These observations suggest limited exploratory
depth, input variation and workflow overhead, but do not establish comparative
effectiveness.

The model records what the agent reported, not what the application did. It cannot verify
evidence handles, settle contradictory facts, establish business correctness, or measure
whether exploration found more defects. The supplied pilot counts and outcomes are
descriptive evidence only; they do not establish comparative effectiveness. Structural
tests verify contracts and persistence, not defect discovery.

Backlog items for later work:

- Adaptive planning based on investigation history and recorded outcomes is implemented
  in Phase 09.4.6.5. See [adaptive ranking and coverage](HYPOTHESIS_PLANNER.md#adaptive-planning-and-recorded-variation-outcomes-phase-09465).
- Browser visibility investigation: determine what useful rendered, network, storage and
  accessibility information agents can safely report through existing authorized tools.
- Clearer authorization for synthetic state-changing operations, including setup and
  cleanup boundaries, before recommending or invoking them.

See [ADR 0014](decisions/0014-observation-relationship-engine.md),
[sessions](SESSIONS.md) and the [roadmap](ROADMAP.md).
