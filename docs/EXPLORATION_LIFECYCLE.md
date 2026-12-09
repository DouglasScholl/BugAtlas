# Exploration lifecycle

Phase 09.4.8.4 (IMP-032/034) keeps session status, investigation outcomes, opportunity
coverage and product discovery as separate views. The high-level MCP workflow continues
to use the existing adaptive planner and four workflow tools.

## Lifecycle meanings

| Field | Meaning |
| --- | --- |
| Session completion | `session.status` and `lifecycle.session_completed` describe whether this session was deliberately completed or cancelled. |
| Investigation completion | `registered_investigations`, `resolved_investigations` and `unresolved_investigations` describe recorded investigations only. Deferred and blocked work remains visible. |
| Registered-opportunity exhaustion | `registered_opportunities_exhausted` means there is no currently unexplored registered opportunity. It says nothing about functionality absent from the register. |
| Functional discovery | `functional_discovery` reports `incomplete` when authorized target context still needs discovery, `authorized` when more observation is in scope but current context gives no specific discovery gap, and `blocked` when no authorized target/operation is available. It never expands authorization. |
| Incomplete discovery | Unobserved targets, missing relationships, open questions and observed functionality without a matching registered opportunity remain gaps or discovery cues. Product-wide completeness is always unknown. |
| Remaining effort | Existing budget meters preserve configured limits, agent-reported interaction counts, and `null` where a limit is unknown. BugAtlas does not observe external browser calls. |
| Termination | `termination_reason` distinguishes no registered actionable work, further authorized discovery, exhausted budget, authorization block, blocked investigations, diminishing returns, and agent-selected completion. |

An empty seed set or a completed investigation set never implies that the product was
fully explored. `product_exploration_complete` is explicitly `false`; unknown features
are represented as uncertainty. A completed session can still have acknowledged gaps.

## Discovery and adaptation

When the registered shortlist is absent or does not use the available context, the
existing planner response and checkpoint can recommend a discovery pass. Deterministic
signals include missing observations for an authorized target, open context questions,
multiple observations without a recorded relationship, newly observed functionality
without a matching opportunity, deferred or blocked work, untested states/dimensions,
and configured remaining effort. These signals guide an observation or mapping step;
they do not invent a feature, requirement, oracle, target, or operation.

The planner still ranks grounded investigations, variations, relationship coverage,
reproduction candidates and effort together. Outcome lineage suppresses completed or
unchanged candidate follow-ups; a new observation or changed prerequisite can make a
follow-up useful again. Discovery guidance is bounded to the existing authorized scope.
`discover_components` permits recording a newly seen component only on that target;
`discover_conditions` permits a newly observed functional condition only when explicitly
enabled for that target. Conditions remain bounded to its listed operations and components,
except that component discovery can be enabled independently. Explicit exclusions always
win. Empty condition allowlists remain non-wildcard for existing sessions. New targets,
operations, privileges, and environments are not authorized by either discovery flag.
Authorization manifests include enabled condition discovery; disabled is the unchanged
legacy default. Context updates, observations, checkpoints, resume, handoff, and imports
preserve the fixed policy.

When an opportunity is out of scope, its structured `authorization_diagnostic` identifies
the first applicable boundary (target, component, operation, condition, explicit exclusion,
disabled discovery, or ambiguous authorization). It contains a reason code only and does
not echo the rejected input. An observation can make a condition actionable only under
the saved discovery policy; the observation itself never grants permission. Natural-language
condition labels are not a reliable semantic security boundary. Operators must authorize
the policy with the possible limits of labels in mind and obtain explicit added scope for
another target, operation, privilege, or environment.

Repeated calls with unchanged inputs are not new evidence. Agents should add meaningful
observations/outcomes before requesting a fresh shortlist. If enough context exists and
another pass has little expected value, the planner may recommend diminishing returns.
No agent has to consume all configured interactions or continue unproductive testing.

## Cross-batch observation references

`explore_next` returns at most twelve recent `observation_references`, each containing a
stable session-owned ID and a compact subject/kind/provenance summary. In a later batch,
include that ID in `relationships[].observation_ids` alongside IDs or keys for new
observations. The earlier observation itself does not need to be resubmitted. Batch-local
`observation_keys` remain batch-local.

Omitted or null `observations` means that no observation batch is written, but it does
not make the call read-only: the compatible default `register_candidates: true` can
persist and start ready candidates. Set that field to false for recommendations or
detail without registration. Detail uses a current-session shortlist ID in a separate
call and cannot be combined with an observation batch or explicit `remaining_budget`.
Observed, stated-requirement, hypothesis and unknown relationships need valid
observation references. An uncited relationship must be explicitly inferred with
confidence; it remains distinct from an observation.

The session service validates every ID against the current session inside the existing
transaction. Foreign or nonexistent IDs fail without revision changes. Stable identity,
session ownership, optimistic revision checks, request idempotency, atomic persistence
and restart behavior remain enforced.

## Recommendations and completion

Recommendations include `termination_reason`, `known_gaps` and `uncertainty`. Discovery
recommendations also return the complete authorized `discovery_targets` records needing
context, including stable IDs, labels, allowed components/operations and per-target
component-discovery flags. This keeps `reason` within its 500-character limit without
truncating identity or scope details. Reasons
include `no_registered_actionable_opportunities`, `further_authorized_discovery`,
`budget_exhausted`, `authorization_prevents_progress`, `investigation_blocked`,
`diminishing_returns`, `agent_selected` and `session_cancelled`. `session_completed` is
true only for completed sessions; `session_terminated` also covers cancellation. The
uncertainty text identifies that unregistered product functionality may remain. A budget
limit of `null` stays unknown;
it is not interpreted as zero or as unlimited external browser calls.

`finish_exploration` can deliberately complete early, even when unknown functionality may
exist. It requires `acknowledge_unresolved=true` when registered investigations, known
opportunity gaps, open questions or observed-but-unregistered functionality remain. The
response includes the acknowledged gap list and the report retains deferred/blocked
investigations, findings, discovery limitations, budget information, and the explicit
termination assessment.

These fields and guidance are additive. Existing session statuses, recommendation kinds,
coverage denominators, authorization manifests and MCP request envelopes remain
compatible. This phase adds no browser-call accounting, browser integration, external
LLM, knowledge catalog content, or autonomous-agent evaluation.

## Telemetry snapshots

`finish_exploration`, `get_session_checkpoint` and `generate_session_report` attach the
same bounded server-observed summary when they return a checkpoint. The summary reports
the persisted session revision unchanged and identifies that it was built before the
current call's telemetry event is persisted. The in-flight invocation is excluded; a
later checkpoint/report read can include it. Rejected response bytes remain unavailable
with an explicit SDK-boundary reason. The event counts physical BugAtlas dispatch calls,
including idempotent replay, and does not count the internal session operations used to
build the report. See the [telemetry contract](TELEMETRY.md).
# Spontaneous discovery registration (IMP-037)

`explore_next` accepts an optional `discovery` object for a functional
inconsistency that has no planner-generated candidate. First save an observation
with `explore_next` and retain its stable observation ID. Then submit the
discovery with that ID, the authorized target/component/operation/condition,
expected behavior and its source, actual behavior, evidence handles already
attached to the cited observation, confidence, uncertainty, and a reproduction
procedure. Set `expected_revision` and a stable `request_id`; set
`register_candidates: false` if the call should handle only this discovery.

The server checks the persisted authorization manifest, current opportunity,
structured exclusions and exact observation surface. The observation's evidence
handles must contain every cited handle. A registration is stored as a manual
source investigation with spontaneous-discovery provenance and starts in
progress. It does not record an outcome or create a finding. Reproduce the issue
against the saved oracle, then use `record_outcomes`; only the existing outcome,
evidence, oracle and finding checks can produce a finding.

Retry the exact request after a lost response. The stable request digest returns
the same investigation ID, including after a session restart. New request IDs
for the same inconsistency are rejected as duplicates. Different reported
inconsistencies on one functional surface retain distinct identities. Existing
planner candidates and requests without `discovery` keep their prior behavior.
If a later planner pass matches the same normalized inconsistency, oracle, opportunity
and at least one cited observation, it reuses that investigation; a shared surface alone
does not cause a merge. If registration commits but starting it fails, the diagnostic
reports its persisted status and latest revision, and the original request ID recovers it.
