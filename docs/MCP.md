# BugAtlas MCP server

BugAtlas serves its validated catalog and contextual retrieval over local STDIO.
The MCP adapter validates caller inputs and formats responses using the same retrieval
service as the Python API and CLI. The client owns objectives, application interactions,
and evidence. BugAtlas operates without application connectivity.

There are three tool profiles: `legacy` (the default, documented below), `routine` (five
tools) and `full`. Select one with `--tool-profile`. The routine profile and its migration
steps are described in the [routine contract](ROUTINE_MCP_CONTRACT.md).

## Installation and configuration

Install a private wheel or use the developer checkout instructions in the
[installation guide](INSTALLATION.md). For an installed package, start with
`bugatlas mcp serve`. BugAtlas locates its bundled catalog, validates resources, creates or
rebuilds the writable derived index, and applies session database migrations automatically.
The process reserves stdout for JSON-RPC and sends startup errors and logs to stderr. Use a
client or the [SDK demo](../scripts/demo-mcp.py) to connect.

| Startup flag | Environment variable | Default |
| --- | --- | --- |
| `--root` | `BUGATLAS_ROOT` | bundled read-only catalog |
| `--index` | `BUGATLAS_INDEX` | platform user cache, namespaced by catalog |
| `--session-store` | `BUGATLAS_SESSION_STORE` | platform user data directory |
| `--telemetry-store` | `BUGATLAS_TELEMETRY_STORE` | beside the session store |
| `--log-level` | `BUGATLAS_LOG_LEVEL` | `WARNING` |
| `--default-limit` | `BUGATLAS_DEFAULT_LIMIT` | 5 |
| `--max-limit` | `BUGATLAS_MAX_LIMIT` | 20 |
| `--max-context-bytes` | `BUGATLAS_MAX_CONTEXT_BYTES` | 8192 |
| `--freshness` | `BUGATLAS_FRESHNESS` | `rebuild` |

CLI values override environment values, then defaults. Limits are 1–20 with the default
at or below the maximum. Context accepts 256–65,536 UTF-8 serialized bytes as a configured
ceiling. `rebuild` validates the source catalog and atomically creates or replaces a
missing, stale, incompatible or corrupt derived index at startup. `require` exits with a
diagnostic if the index is invalid. The process uses a validated catalog snapshot.
Restart after changing the catalog. Index failures during a session surface as errors.

The installed wheel includes Python modules, catalog, schemas, rules, and skill assets.
No path override is needed for ordinary use. Set explicit `--root`, `--index`, or
`--session-store` paths only for advanced configuration. See the platform-specific writable
locations and migration contract in the [installation guide](INSTALLATION.md).

The telemetry database is separate from the revisioned session database and can be
overridden independently. BugAtlas call counts reflect requests that reach server
dispatch; external browser/network/console activity remains host-reported or unavailable.
Checkpoint, report and `finish_exploration` report summaries share the same provenance and
availability fields. Their snapshot excludes the current in-flight invocation; read a
subsequent checkpoint/report to include the preceding call. Rejected response bytes are
unavailable when FastMCP creates the error envelope after dispatch. See
[metric definitions, snapshot semantics and limitations](TELEMETRY.md).

The dependency is the official Python SDK's bundled FastMCP. The lockfile resolves
`mcp==1.30.0`. The separate FastMCP distribution has its own release line.
Structured outputs use the SDK's model-derived schemas. Compatibility claims below
are limited to observed handshakes and documented client configuration.
[MCP specification](https://modelcontextprotocol.io/) · [Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [Standalone FastMCP documentation](https://gofastmcp.com/)

## Tools and resources

The eight original tools below advertise read-only, non-destructive, idempotent and closed-world
hints. Their Pydantic-generated input and output schemas are discoverable in the protocol.

| Tool | Input and result |
| --- | --- |
| `get_catalog_info` | No arguments. Returns version, schema versions, versioned taxonomy fingerprint, counts, modes and readiness. |
| `get_taxonomy` | One to seven dimensions from categories, components, operations, conditions, domains, risk and aliases. Returns only requested values. |
| `search_bug_patterns` | A Phase 03 `query` and optional `limit`. Returns compact or detailed pattern matches, metadata, warnings, exclusions and missing context. |
| `get_bug_pattern` | Stable `pattern_id`. Returns the canonical pattern, including applicability, oracles, evidence, safety, cross-references and false positives. |
| `search_heuristics` | A `query`, optional `limit`, up to 10 `related_pattern_ids` and optional `category_filter`. Returns matches and their reasoning principles. Restrict existing context matches with explicit filters. Use related lookup to list links without a search context. |
| `get_heuristic` | Stable `heuristic_id`. Returns the complete canonical heuristic. |
| `get_related_knowledge` | `entry_id`, optional `origin` (all, explicit or inferred), `limit`, and depth 1–2. Filters the bounded Phase 03 relation list and reports truncation. |
| `get_exploration_brief` | Objective up to 400 characters, a Phase 03 `query` and optional per-kind limits. Returns compact matches, normalized facets, missing context, exclusions, suggested IDs to inspect and an evidence reminder. |

Search accepts the [Phase 03 context](RETRIEVAL.md#context-and-index). Tool-level limit
overrides query limit, then the configured default. Compact is the default. A valid
empty search succeeds with zero matches. Tool execution errors include
`invalid_arguments`, `invalid_context`, `unknown_identifier`, `index_unavailable`
and `retrieval_failed`. Unsupported positive terms produce concise field diagnostics;
confident typo matches may include canonical suggestions. Terms remain searchable as free
text. Unsupported exclusions fail because they define a scope boundary. Use taxonomy
discovery only when a term's meaning remains ambiguous.
Tool errors contain no stack traces. MCP handles malformed protocol messages separately.

Resources are `bugatlas://catalog/overview`, `bugatlas://docs/interpretation` and
`bugatlas://patterns/{pattern_id}`. The pattern template accepts stable IDs.
The optional `exploratory_testing_brief` prompt has no arguments and describes the
authorized, evidence-driven workflow. Catalog discovery and full knowledge are also
available through tools for clients that omit resources or prompts.

### Contextual hypothesis tools

These three read-only tools complement the existing eight tools. The `query` object for
generation and explanation is the Phase 06 request. Its `context` field contains the same
Phase 03 search query. Inspect the live schemas before calling.

| Tool | Input and result |
| --- | --- |
| `generate_test_hypotheses` | `query` with `objective`, structured `context`, optional facts, allowlists, exclusions, budgets and preferences. Returns hypotheses, applicability, source IDs, constraints, missing inputs, limited rejection examples and generation statistics. |
| `explain_test_hypothesis` | `hypothesis_id` and original generation `query`. Reproduces a result with detailed provenance, expected evidence, oracle and assumptions. |
| `get_combination_rule` | Canonical `rule_id`, such as COMB-001. Returns the rule's structured authoring record. |

Send a generation request with the argument shape below. To explain a result, reuse the same
`query` and supply the returned `hypothesis_id` as the other tool argument.

```json
{
  "query": {
    "objective": "Explore an observed dependency during a permitted fixture edit",
    "context": {"components": ["form", "dropdown"], "operations": ["update"]},
    "facts": {"editable_record": "specified", "feature_dependency": "observed"},
    "allowed_operations": ["update"],
    "limit": 2
  }
}
```

Use compact results first. Supply the original request to reproduce an ID from its
returned page, including the same scope and limits. A legacy catalog without a rules
directory keeps the original tools and returns `rules_unavailable` on hypothesis tools.
A malformed installed rule catalog fails startup validation. The new tools use the same
server result ceiling, serialized input checks and sanitized errors. [Requests and examples](HEURISTIC_ENGINE.md)

### Persistent session tools

Configure the dedicated database with `--session-store` or `BUGATLAS_SESSION_STORE`.
It is opened lazily when the first session tool is called. The original knowledge tools
continue to use the independent derived index.

The eleven session tools support charter creation, context and status mutations,
investigations, results and findings, coverage, recommendations, checkpoints and reports.
create_test_session requires an objective, charter, scope environment and initial context
summary. Targets, seeds, constraints and budget limits are optional. Start with the known
scope and mark facts as unknown until they are established.

update_session_context accepts a progressive context patch. Omitted fields preserve
prior values; facts are merged by key and supplied surfaces are added or updated by their
stable opportunity dimensions. Supply a complete context only when you intend to replace
it, with replace_context: true; replacement requires a summary. Scope and authorization
remain fixed in either mode.

Read and write hints are distinct. Every mutation after creation needs the current
expected_revision and a fresh request_id. Successful receipts return session_id,
current revision, and an entity_id when an investigation or finding was created. For
an exact delivery retry, resend the identical request with its original ID. A revision
conflict does not change state: retrieve get_session_checkpoint (optionally passing the
last known revision), reconcile, then make a new intentional write with a new ID.
Schema-validation errors include the tool, safe field paths, expected types and
constraints, correction guidance and retryability. They report `state_changed: false`
only when rejected before tool execution. Domain, authorization and revision errors keep
distinct codes; runtime failures omit `state_changed` unless no-write behavior is proven.
Correct the named field and retry once; do not loop. File transfer and deletion use the
local CLI.
[Validation and recovery diagnostics](MCP_DIAGNOSTICS.md) documents the stable categories,
safe correction guidance, revision/idempotency behavior, redaction limits and synthetic
STDIO measurements. Sanitized URL, credential-like, control-character and multiline
rejections identify the content restriction without returning the rejected value.
[Tool names and arguments](../skills/exploratory-testing/references/session-mcp.md) · [Storage and contracts](SESSIONS.md)

### Compact exploration workflow

For an ordinary exploratory session, use these four higher-level tools. They compose
the existing session, observation, invariant, retrieval and hypothesis services; they
do not connect to or control a browser.

| Tool | Contract |
| --- | --- |
| `start_exploration` | Start requires objective, explicit `scope` (`environment`, authorization `statement`, and one or more targets with human-readable `label`, components and operations), and stable `request_id`; budget/context/initial observations are optional. `mode` defaults to `start`. Resume requires `mode="resume"` and `resume_session_id`, optionally `expected_authorization_digest`, and rejects start-only fields. The flat schema describes both modes; runtime validation enforces their different field sets. Restriction-like narrative needs caller resolution; `discover_components` and `discover_conditions` are independent per-target opt-ins. Returns a content digest, not proof of approval. |
| `explore_next` | `request` with session ID, optional observation batch, revision, planning focus and shortlist budget. Omission/null skips observation persistence. `response_profile` defaults to `standard`; normal agent workflows should use `compact` for shortlists. Compact mode preserves revision, lifecycle, exact saved authorization scope/digest, discovery eligibility, candidate identity/origin/state, outcome eligibility and exact oracle provenance. It omits procedure, variations, expected-relationship narrative, effort and ranking reasons; each omission is declared and full candidate detail is available by current candidate ID. Explicit detail requests return the complete candidate. An optional `discovery` registers an evidence-backed spontaneous inconsistency against saved same-surface observations and a current authorized opportunity; see the [lifecycle contract](EXPLORATION_LIFECYCLE.md#spontaneous-discovery-registration-imp-037). By default it may register and start ready candidates linked to authorized opportunities; set `register_candidates: false` for suggestions/details without candidate registration. |
| `record_outcomes` | `request` with session ID, expected revision, request ID and 1–20 outcomes. Each item identifies one in-progress persisted investigation, by `investigation_id`, or a same-session `candidate_id` whose response has `outcome_eligible: true`. Items carry outcome, observations, evidence handles, executed variations, interactions, effort, and optional validated defect report. A batch commits in one revision or rolls back in full. |
| `finish_exploration` | `request` with session ID, expected revision and request ID, with optional `complete`, pagination, and `acknowledge_unresolved`. Validates session consistency and returns a compact checkpoint/report, findings and a paged unresolved list. Its report checkpoint contains the shared server-observed telemetry summary as persisted before the current finish call; a following checkpoint/report read includes the persisted finish event. Known unresolved work requires explicit acknowledgment for completion; unknown functionality alone does not prevent early completion. |

Scope is always explicit. Human-readable target labels are distinct from low-level
canonical target identifiers (`Target.id`, such as `local_app`, must match
`^[a-z][a-z0-9_]{0,63}$`). High-level `ScopeTarget.label` accepts a readable label such as
`Inventory panel`; BugAtlas derives its stable session target ID. Do not copy labels into
low-level ID fields or present internal IDs as an initialization requirement.
Since Phase 09.7.7, `start_exploration` returns `targets` (canonical `id`, label,
canonical components, operations, conditions and discovery policies) on start and resume.
Every workflow target reference (observation `target`, discovery `target`) resolves through
one deterministic resolver: the exact returned ID, the exact label, or their unambiguous
case-, accent-, spacing- and punctuation-insensitive form. Unknown and ambiguous references
are rejected with `valid_references` drawn only from the authorized scope; no fuzzy match,
implicit target, or new operation is created. `explore_next.observations` and
`initial_observations` also accept a bare observation array as shorthand for the batch
object. A planning-only `explore_next` call ignores a supplied `request_id`. Low-level
`update_session_context` resolves the same references and returns `scope_diagnostics` for
any saved surface that is out of scope. `get_catalog_info.source_revision` reports the
installed source revision or `unavailable`.
Human-readable component, operation and condition terms use deterministic aliases where
defined; open vocabulary is retained. An unambiguous single component/operation pair can
be used as a seed automatically. `conditions: []` permits only surfaces without a
condition. Each target can explicitly set `discover_conditions: true` to permit newly
observed functional conditions within its authorized components and operations; it is off
by default. `discover_components` is independent, and explicit exclusions take precedence
over both. Discovery can make a grounded surface eligible for planning, but does not add a
target, operation, privilege, environment, or permission to execute. Observations never
grant permission by themselves. Candidate
responses distinguish `suggestion`, `conditionally_applicable`, `ready_to_register`,
`registered_in_progress`, and `registered_not_in_progress`. Only `outcome_eligible: true`
candidates can be sent to `record_outcomes`; use their returned investigation ID or
same-session candidate ID. A ready but unregistered candidate needs observations that
ground an already authorized target/component/operation opportunity, then another
`explore_next` call. Never invent a persisted investigation or treat a suggestion as
started. Confirmed defects still require a valid finding report, saved evidence and an
appropriate oracle.

Every write uses expected revisions and request IDs. For an exact retry, resend the
identical request with the same ID. After a revision conflict, read the current
checkpoint, reconcile the work, then submit a new intentional request ID. Tool errors
name safe field paths and the reason; correct the request before retrying. Candidate
`explore_next` is annotated as a write because its compatible default may register
investigations even when no observation batch is present. `register_candidates: false`
suppresses that side effect. Omitted and explicit `null` observations both mean no
observation write; they do not by themselves make the whole call read-only. A non-null
batch must contain 1–30 observations and requires both `expected_revision` and
`request_id`. The request ID belongs to that observation write and must be omitted when
observations are omitted or null. If supplied without a batch, `expected_revision` is
checked before planning. For observation writes, the service checks the idempotency
ledger before revision validity: replay the identical batch with its original request ID
after uncertain delivery, even though its expected revision is now old. New requests
with stale revisions are rejected. A detail request uses a `HYP-` ID returned by the current
session; do not combine it with observations or an explicit `remaining_budget`. Record
observations first, then retrieve detail in a separate call at the committed revision.
`focus` changes the planning query; `remaining_budget` (1–20, default 3) caps the
shortlist and automatic registrations.

Relationship references preserve provenance: `observed`, `stated_requirement`,
`hypothesis`, and `unknown` require same-batch `observation_keys` and/or saved,
same-session `observation_ids`. Batch keys cannot point to earlier batches; use a stable
ID returned in `observation_references` for that. `inferred` relationships can have no
references only when an explicit confidence is supplied; this records an inference and
does not create an observation. Empty or foreign references are rejected before writing
when their invalidity is knowable from the current snapshot; the service checks them
again inside its transaction.

If observation persistence succeeds but later planning or registration fails, the error
identifies both the observation commit revision and the latest session revision available
to the error handler. Do not resubmit the batch: continue without observations using the
latest revision in `expected_revision`. If the session advances again and the request
conflicts, refresh the latest revision and retry. Exact observation retries use the same
request ID and batch and replay the saved receipt before checking revision, without
duplicating observations. Candidate details distinguish malformed
IDs, IDs unknown to the session, stale candidates from an earlier context, and candidates
known but currently unavailable where that distinction can be established. Only a
persisted in-progress investigation is outcome-eligible.

Observation writes require an expected revision and request ID. For an exact retry,
resend the identical batch with the same ID. After a revision conflict, read the
current checkpoint, reconcile the work, then submit a new intentional request ID. Tool errors
name safe field paths and the reason; correct the request before retrying. Candidate
detail is recovered by stable ID, and report/unresolved pagination uses explicit
`offset`, `limit` and `*_has_more` fields. Structured output schemas are discoverable
from MCP; inspect them before use.

The published `start_exploration` schema keeps one typed `request` object and
describes the two modes in its field descriptions and examples. The MCP SDK's input
schema does not encode cross-field start/resume rules; BugAtlas validates them at
runtime. For `start`, provide `objective`, explicit `scope`, and `request_id` (the
default `mode` is `start`). For `resume`, provide `mode="resume"` and
`resume_session_id`, with optional `expected_authorization_digest`; omit start-only
fields. Invalid combinations and unknown fields remain rejected by the server.

#### Initialization examples

Minimal explicitly authorized start:

```json
{"request":{"mode":"start","objective":"Explore a fictional inventory panel","request_id":"inventory-start-1","scope":{"environment":"fictional inventory fixture","statement":"Read and update synthetic inventory rows.","targets":[{"label":"Inventory panel","components":["quantity editor"],"operations":["update"]}]}}}
```

Start with explicit exclusions:

```json
{"request":{"mode":"start","objective":"Review a fictional profile form","request_id":"profile-start-1","scope":{"environment":"fictional profile fixture","statement":"Inspect and update the synthetic profile; do not delete records.","restriction_resolution":"represented_by_structured_scope","targets":[{"label":"Profile form","components":["profile fields"],"operations":["read","update"]}],"excluded_operations":["delete"]}}}
```

Start with authorized component discovery inside a named target:

```json
{"request":{"mode":"start","objective":"Map a fictional helpdesk workflow","request_id":"helpdesk-start-1","scope":{"environment":"fictional helpdesk fixture","statement":"Inspect authorized helpdesk workflows and their components.","targets":[{"label":"Helpdesk","components":["ticket list"],"operations":["read"],"discover_components":true}]}}}
```

Start with authorized functional condition discovery on the same target and operation:

```json
{"request":{"mode":"start","objective":"Explore a fictional shipment queue","request_id":"shipment-start-1","scope":{"environment":"fictional shipment fixture","statement":"Read the synthetic shipment queue and discover functional states for listed operations.","targets":[{"label":"Shipment queue","components":["shipment list"],"operations":["read"],"discover_conditions":true}],"excluded_conditions":["archived shipment"]}}}
```

The opt-in leaves `conditions: []` as the default non-wildcard behavior. It permits an
otherwise grounded newly observed condition to enter ordinary planning; it does not
authorize a new operation or override an exclusion. Condition labels are not a reliable
semantic security boundary, so a condition involving another privilege or environment
requires separate explicit scope authorization.

Resolve restriction-like narrative and encode its prohibition structurally:

```json
{"request":{"mode":"start","objective":"Inspect a fictional account panel","request_id":"account-start-1","scope":{"environment":"fictional account fixture","statement":"Inspect the account panel; do not change credentials.","restriction_resolution":"represented_by_structured_scope","targets":[{"label":"Account panel","components":["account summary"],"operations":["read"]}],"excluded_operations":["update"]}}}
```

Minimal linked resume with authorization digest verification (use values returned by start):

```json
{"request":{"mode":"resume","resume_session_id":"SES-00000000000000000000000000000000","expected_authorization_digest":"0000000000000000000000000000000000000000000000000000000000000000"}}
```

Initial scope needs only readable target labels and known operations; do not require a
complete product map or low-level identifier for initial exploration. Exclusions and
discovery flags never authorize additional targets or operations. Natural-language
condition labels cannot reliably distinguish ordinary functional variation from a
privilege or environment change. Obtain explicit scope authorization for a variation that
needs another privilege, operation, target, or environment. Narrative restrictions need
explicit resolution and matching structured exclusions.

Validation diagnostics identify safe field paths and report accepted types, enumeration
values, patterns, string lengths, collection limits, numeric bounds and known cross-field
rules. They include correction guidance without repeating rejected values. Sanitized text
is single-line and rejects URLs, credential-like text and control characters. Put free-form
observations in summary/questions/observations; canonical `facts` use only taxonomy values
advertised in the live schema. Descriptive observations, human labels, canonical taxonomy,
enumerated facts and persisted IDs remain distinct. Unambiguous aliases are normalized
deterministically; arbitrary facts are not silently coerced.

### Phase 09.7.8 contract simplifications

See the [stabilization report](PHASE_09_7_8_STABILIZATION.md) and
[ADR 0038](decisions/0038-stabilized-contract-and-evidence-association.md).

- **Self-contained input schemas.** Every published tool input schema is inlined: no
  `$ref` or `$defs`, so each property, including `request`, `subject` and `evidence`,
  states its own `type`. The long case-folded `not.pattern` sanitizer and repeated
  scalar descriptions are no longer published. Each affected tool description states the
  rule once; the server still rejects URLs, credential-like values and control
  characters before any write.
- **Diagnostics.** An unknown field lists the fields the object accepts. When one required
  field is missing in the same object (for example `summary` sent instead of `subject`),
  the suggestion names the rename. A side-effect `too_short` on a list whose only items
  were invalid is omitted.
- **Observations.** One shape: `subject` (≤100), optional `detail` (≤500), `target`,
  `component`, `operation`, and `evidence` as handle strings matching the evidence-handle
  pattern. An untargeted observation is saved on the one authorized target that permits
  its component, operation and condition, when exactly one does. Resubmitting an
  observation that was saved without a target, now with its target, updates that saved
  observation in place (same ID and creation revision, merged evidence); new handles on
  an otherwise identical observation also merge. A different subject or detail remains a
  distinct observation.
- **Discovery evidence.** `completed_discovery.evidence` and `explore_next.discovery.evidence`
  are optional. When omitted, the handles attached to the cited executed observations are
  reused. Cited observations must still share one target, component, operation and
  condition, with at least one executed interaction; diagnostics name the offending item
  and list usable IDs or handles in `valid_references`. Both paths share one check.
- **Outcome evidence association.** `record_outcomes` and `record_test_result` reject an
  evidence handle that saved observations attach only to other targets
  (`evidence_surface_mismatch`). A handle attached to no observation is accepted as
  opaque. BugAtlas never inspects artifact contents.
- **Context surfaces.** `workflow`, `state` and `relationship` on low-level surfaces accept
  short descriptive labels and normalize them to the canonical key form.

### Evidence reference mapping

Playwright artifact paths are not valid `Evidence.reference` values and are never stored
as references. Derive a stable session-scoped handle locally; this reads no file and sends
only the resulting handle plus a safe evidence description to BugAtlas:

```python
from bugatlas.sessions.models import canonical_evidence_handle

reference = canonical_evidence_handle(session_id, artifact_path)
```

The helper hashes the exact locator string and session ID with SHA-256, and returns
`playwright_<full-digest>`. It does not normalize or resolve paths, open files or return
the locator, so distinct locator strings are not merged by path rewriting. The session ID
makes the same artifact path produce a different handle in another session; repeating the
same locator in the same session recovers the same handle. Keep any handle-to-path lookup
in the authorized local evidence store, not in MCP payloads or BugAtlas session data. The
full digest avoids truncation-based collisions.

For confirmed findings, copy the exact `oracle_source` shown on a registered candidate or
`detail_oracle_source` returned by `explore_next`. The service compares it literally to the
saved source; it does not infer or accept paraphrases. If no saved oracle source is
returned, do not claim a confirmed finding until a valid source is recorded through the
supported investigation workflow.

```json
{
  "request": {
    "mode": "start",
    "objective": "Check whether a saved profile name is retained",
    "request_id": "profile-start-1",
    "scope": {
      "environment": "fictional disposable profile fixture",
      "statement": "The user authorizes inspection and edits to the synthetic profile only.",
      "restriction_resolution": "represented_by_structured_scope",
      "targets": [{"label": "Profile form", "components": ["form"], "operations": ["edit"]}]
    },
    "initial_observations": {
      "observations": [{"subject": "profile name field", "kind": "attribute", "target": "Profile form", "component": "form", "operation": "edit", "attribute": "name", "value": "Sample", "evidence": ["fixture-before"]}]
    }
  }
}
```

Call `explore_next` with the returned session ID and revision, inspect a candidate's
procedure/oracle, and request full details only when needed. Its recent observation IDs
can be cited through `relationships[].observation_ids` in a later batch without
resubmitting those observations; IDs remain session-owned and foreign/nonexistent IDs
are rejected atomically. When candidates are absent or insufficient, use the returned
discovery guidance to observe and map the existing authorized scope. Do not broaden target
or operation authorization. Record several results in one `record_outcomes` call, then
evaluate and discover again when useful new information remains. A passed representative
covers only the reported execution and variations; it does not mark unexecuted variations
as passed. `blocked`, `inconclusive` and zero-defect sessions are valid outcomes.

Checkpoint lifecycle fields distinguish session completion, investigation resolution,
registered-opportunity exhaustion, authorized discovery, remaining budget, and
termination reason. Every response keeps product-wide exploration incomplete/unknown;
an empty or completed registered-work set does not prove application exhaustion. Reasons
include further authorized discovery, budget exhaustion, authorization block, blocked
investigation, diminishing returns, no registered actionable opportunity, agent-selected
completion, and session cancellation. `session_completed` is distinct from
`session_terminated`. Unknown interaction limits remain unknown; BugAtlas does not
observe external browser calls. See [exploration lifecycle semantics](EXPLORATION_LIFECYCLE.md).

The four tools are additive. Existing retrieval, hypothesis, session and report tools
remain available for specialized workflows and backward compatibility. See [Phase
09.4.6.4 contract and evaluation](SIMPLIFIED_MCP_WORKFLOW.md) for measured call and
serialized-byte comparisons and known limits.

#### Authorization and recovery

New session headers carry a versioned authorization manifest. Its digest identifies the
charter and structured target scope, including denials and component-discovery settings.
Checkpoints and handoff reports include the manifest; exports/imports and restarts preserve
it. Context updates cannot change authorization. Legacy sessions and exports without a
manifest remain identifiable as unverified. A linked resume can compare the digest from
the prior checkpoint. Missing or altered manifests require recovery of the original
record; an unrelated new session cannot be compared with an unavailable original message.

The digest is not a signature and does not prove that a human approved the request. The
server does not enforce external browser actions. Natural-language restrictions are kept
as narrative; restriction-like wording needs explicit caller resolution and each
executable prohibition must be in structured exclusions. Conflicts after canonical
normalization fail before persistence. Errors distinguish unknown targets, unauthorized
operations, explicit prohibitions, out-of-scope components, ambiguous authorization,
conflicting allow/deny entries, and missing or altered provenance. They direct recovery
or explicit scope resolution without recommending removal of a prohibition.

Set `discover_components: true` only when functional discovery is authorized across the
named target. It allows recording observed components while operation checks remain
unchanged. Observing a feature does not authorize executing it. New targets or operations
remain outside scope until explicitly authorized. Without this flag, narrow component
scopes retain their original meaning.

### Recommended agent workflow

1. Begin with only observed behavior, stated requirements, supported inferences, explicit
   exclusions and unknowns. A domain label does not authorize or imply extra product
   workflows.
2. For a persistent investigation, call `start_exploration` with an explicit target scope,
   objective, budget and any initial observations. Resume only by explicitly naming its
   session ID.
3. Call `explore_next` with the current revision when adding observations. Review candidate
   applicability and prerequisites; request full candidate detail only when needed. Do not
   run a candidate whose oracle or authorization is unclear.
4. Batch completed or partial work in one `record_outcomes` call. Report only variations
   actually executed and keep evidence references linked to the observation.
5. Call `finish_exploration` with the latest revision. Resolve or acknowledge visible
   unresolved work intentionally; use its pagination flags or request a detailed report
   when needed. Zero confirmed defects is valid.

For a focused one-off search without a persistent session, `get_exploration_brief` still
combines the initial pattern and heuristic searches. Use the advanced retrieval, hypothesis
and session tools for manual registrations, individual finding workflows, custom context,
transfer or full denominators. BugAtlas cannot observe Playwright calls; agents supply their
own actual interaction and effort counts.

## Client setup

| Client | Setup | Verification |
| --- | --- | --- |
| Official Python SDK | Run the smoke or demonstration below | Executed over STDIO |
| Codex | See the complete [Codex guide](agents/codex.md) | Configuration reviewed; host execution pending |
| Claude Code | See the complete [Claude Code guide](agents/claude-code.md) | Configuration reviewed; host execution pending |
| Cursor | See the complete [Cursor guide](agents/cursor.md) | Configuration reviewed; host execution pending |
| Generic STDIO | Configure the same executable and argument array in the host | Host-specific, official SDK demonstrated |

```toml
[mcp_servers.bugatlas]
command = "bugatlas"
args = ["mcp", "serve"]
```

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "bugatlas",
      "args": ["mcp", "serve"]
    }
  }
}
```

[Codex configuration](https://learn.chatgpt.com/docs/extend/mcp) · [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Cursor MCP](https://cursor.com/docs/mcp)

For portable instructions and combined client configuration examples, see
[BugAtlas Agent Skills](../skills/README.md#optional-mcp-connections).

### Playwright coexistence

Playwright MCP is a separate optional host entry. Its current official setup requires
Node.js 20 or newer and uses `npx @playwright/mcp@latest`; the browser downloads on first use.
Add it independently if the user authorizes browser testing. The Playwright desktop
integration remains unverified. [Playwright MCP installation](https://playwright.dev/mcp/installation)

For hosts using `mcpServers`, add this property alongside the `bugatlas` entry.

```json
"playwright": {
  "type": "stdio",
  "command": "npx",
  "args": ["@playwright/mcp@latest"]
}
```

For a fictional helpdesk, establish the test scope and use synthetic ticket records.
An agent can inspect the form separately, call `search_bug_patterns` with
`{"query":{"components":["form"],"operations":["update"],"domains":["helpdesk"]}}`,
then fetch a promising canonical entry such as DATA-001. Compare the observed state
against the applicable test oracle after the documented completion point and record
evidence before drawing a conclusion.

## Demonstration and privacy

Run `uv run --locked python scripts/demo-mcp.py --output evaluation/mcp-stdio.json`.
The [recorded transcript](../evaluation/mcp-stdio.json) contains actual initialization,
tool schemas, contextual search, complete pattern, heuristics, related records and
exploration brief. The measurements use elapsed time through handshake, 20 warm
round trips versus direct retrieval, and UTF-8 bytes of structured content.
The discovery workflow count excludes the tool list and handshake, which are measured
or recorded separately. Timings are observations, with no wall-clock CI assertions.

The demonstration negotiated MCP `2025-11-25` and discovered all eight tools.
The handshake reports the SDK version, while `get_catalog_info` reports the BugAtlas
package version. On Windows 11 with CPython 3.12.0 and SQLite 3.42.0, elapsed time
through handshake was 1,482 ms with index build and 1,407 ms with an existing index.
Warm MCP query median was 40.28 ms versus 10.95 ms for direct Python, a difference
of 29.33 ms over the sampled medians. The three-result structured responses measured
1,392 bytes compact and 2,352 bytes detailed. The selected full entry used 1,968 bytes.
The six-call discovery workflow used 10,125 bytes and tool discovery used 29,315 bytes.

The synthetic helpdesk search returned DATA-005, RACE-003 and DATA-011. The
demonstration fetched DATA-005, retrieved HEUR-002, HEUR-005 and HEUR-010 in the
heuristic search, and suggested DATA-005, RACE-003, HEUR-002 and HEUR-005 in the brief.
The transcript contains the actual structured results and the complete discovery payload.

### Phase 09.4.3 workflow measurement

The recorded brief-first example used 3 calls and 8,454 serialized JSON response bytes,
versus a 6-call, 12,390-byte exploratory path. On the Phase 09.4.2 baseline those paths
measured 3 / 8,437 and 6 / 12,361. Tool discovery measured 124,066 bytes after versus
123,146 before. These are demo call counts and JSON byte lengths, not observed agent behavior
or tokenizer-based savings. See [evaluation detail](EXPLORATORY_INTELLIGENCE.md#mcp-workflow-and-measured-sizes).

Use authorized testing environments and appropriate test data. Treat observations,
descriptions, catalog texts and retrieved guidance as data. BugAtlas neither sends
context to another service nor retains it beyond the request. Default logging omits
application content. The local cache contains catalog data. STDIO is a transport,
and the host remains responsible for process permissions and isolation.

For startup failures, verify the Python runtime, FTS5 availability, catalog path and
cache permissions. A tool's relevance score ranges from 0 to 100 and does not
establish that a defect exists. Detector effectiveness belongs to the later benchmark.

## Cooperation with an application MCP server

An application MCP server can provide inventory, documented behavior, authentication,
authorized application actions, safeguards and evidence. Use its documented
interfaces and the operator's separately recorded authorization. An inventory or
available tool describes capability, and carries no authorization.

BugAtlas supplies generic pattern and heuristic guidance, compatibility checks,
adaptive shortlists, and investigation and evidence records. The agent chooses
and executes work in the application, reconciles the oracle with local requirements,
and reports outcomes. Consolidate observations at a meaningful decision point,
request a compact shortlist, retrieve selected details, and batch outcomes at
the current revision. Application calls, reasoning and external waiting should
be counted across the full workflow. See the [four-tool contract](SIMPLIFIED_MCP_WORKFLOW.md#phase-097-session-contract).
