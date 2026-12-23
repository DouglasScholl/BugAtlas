# Routine MCP contract (`routine-2` and opt-in `routine-3`)

The routine profile lets an agent investigate an application without administering
BugAtlas. It has five tools.

## Profiles and activation

| Profile | Tools | Use |
| --- | --- | --- |
| `legacy` (default) | 26 v1 tools | Installed Skills (v1). Unchanged. |
| `routine-3` | 5 | Explicit S3 planning contract with isolated stores. |
| `routine` | 5 | Routine-2. Default activation is deferred until the R6 installation gate (R5 Skills are shipped). |
| `full` | 26: routine 5 + 21 advanced session/catalog tools | Advanced clients, detailed reports and administration. |

```bash
bugatlas mcp serve --tool-profile routine
```

```bash
BUGATLAS_TOOL_PROFILE=routine bugatlas mcp serve
```

For routine and full the offer cache defaults to `offers.sqlite3` beside the session store. Override it with
`--offer-store` or `BUGATLAS_OFFER_STORE`. It must be a different file from the session,
index and telemetry stores. `get_catalog_info` reports the active `tool_profile` and
`contract`.

To switch back, remove the flag or the environment variable. The legacy profile is
selected again and no data changes.

## Tools

| Tool | Purpose | Session effect |
| --- | --- | --- |
| `get_catalog_info` | Version, profile, contract, catalog counts. | None |
| `start_exploration` | Create or resume a session from an objective and structured scope. A retry replays. | Creates or activates. |
| `explore_next` | Save observations and relations, offer up to 5 candidates, or show a candidate's `detail`. | Saving observations advances the revision. Offers are a cache write only. |
| `record_outcomes` | Record executed candidate or discovery work. Registration and closure happen in one transaction. | One atomic write. |
| `finish_exploration` | Complete the session and report gaps. | Completes it, or returns `active_work_pending`. |

`revision` and `request_id` are optional everywhere. When they are omitted, the server
derives an idempotency key from the tool, the session and the payload.

### Start with routine-3 (opt-in)

Run `bugatlas mcp serve --tool-profile routine-3` or set
`BUGATLAS_TOOL_PROFILE=routine-3`. Use a client that checks both
`tool_profile` and `contract` for `routine-3` before writes. Stop on a
mismatch. The installer checks that the start schema offers `also_targets`; a start
omits it unless it copies one target's plan.
[Managed activation](INSTALLATION.md#choosing-the-server-profile-and-skills) remains opt-in.

```json
{"objective":"Check Invoices in lab 0","environment":"Lab","plan":[{"target":"Invoices","component":"data_table","operations":["filter"]}]}
```

The agent translates the operator's instructions. Keep only work whose limits
can be represented. Clarify if no safe subset remains. A restriction in
`objective` has no effect on eligibility. The host and interaction tool must
permit each action independently. An omitted prohibition cannot be detected
from the plan. Keep v2 where the original statement or lexical checks are required.

- Supply one row per target and component, up to eight targets and sixteen
  components each. Use catalog keys or explicit aliases. List only the
  operations allowed on that component. Omit a pair to deny it locally.
- `also_targets` is optional and normally omitted; never send `[]`. For
  identical limits only, add `"also_targets":["Orders","Bookings"]` to
  a one-target create. This repeats **every** pair, condition and discovery
  flag on each named target. Global vetoes apply everywhere. Supply explicit
  rows instead when any limit differs. Never infer common grants.
- Optional `conditions` and `discover_conditions` hold for the component of their
  own row and for no other. When a target's rows differ, an observation that names
  a condition must also name its component. `discover_components` on any row applies
  to the whole target (`notes` says so). Discovery defaults off. Newly observed components gain no operations. A condition veto still applies
  during discovery. Operations and conditions each allow up to sixteen entries
  per row, and a target up to sixteen different conditions.
- Preserve global vetoes in `exclude`, for example
  `{"targets":["Archive"],"operations":["delete"],"conditions":["stale_state"]}`.
  Resolve conflicts by narrowing the plan. Never drop a veto to retry.
  Optional `effort` accepts 1–100 investigations and 1–480 minutes.
  Supply a stable `request_id` for explicit create retries.
- Resume with only `session_id` and optionally the saved `authorization_digest`.
  A changed boundary requires a new session. Verify partial scope with
  `explore_next` and `scope_offset`. The digest includes `planning_contract`
  alongside charter and scope. It checks consistency and cannot prove consent.
  There is no narrative restrictions list in the v3 response.
- Save observations and relations with `explore_next`. Its `exclude` filters
  candidate IDs only. Outcomes, revisions, offer history and finish use the
  same engine as v2. See the shared sections below.

For a large partial start, expect one example target at most. Never infer
permission from a summary. Keep the exact plan and digest together. For a
specific target, send `session_id`, `scope_offset: 0` and `focus` with the
label or ID. Repeat the same focus with each returned offset until no next
page remains. This read returns that target, its seeds and all global limits.
Check `target_id` and `full_digest` on every page. Only the unfocused read
reconstructs the whole document and can verify its digest. If the saved plan
or provenance is uncertain, recover the full scope before proceeding.

The v3 catalog returns profile, contract, version, counts, fingerprint,
`provenance` and `source_revision`. Only a verified packaged installation
reports a SHA. Editable, modified or unknown sources report `unavailable`.
See [scope and limits of the check](../evaluation/phase-s4/README.md#provenance).

The default data directory has a separate `routine-3/sessions.sqlite3` and
adjacent `offers-routine-3.sqlite3`. If overriding `--session-store` or
`--offer-store` (including inherited environment settings), use fresh distinct
paths for this profile. Store identifiers and the session marker prevent
cross-profile reuse. To roll back, stop the server and restore the previous
profile, client and original paths. Keep v3 data for resumption under v3.
There is no automatic conversion or retry against another profile.

Use the matching CLI to list, show, report, export or delete. `--tool-profile
routine-3` selects the default v3 database; use `--store V3_DB` for another path.
Replace `SESSION_ID` with the returned ID. Use `--offset` to continue a paginated
report. Every other CLI action refuses a v3 store, and the full MCP profile cannot
open one.

```bash
bugatlas sessions --tool-profile routine-3 list
bugatlas sessions --tool-profile routine-3 report SESSION_ID --detail detailed
bugatlas sessions --store V3_DB export SESSION_ID --file lab-export.json
```

#### Deleting a session

`show` gives the current revision. The ID is repeated to confirm.

```bash
bugatlas sessions --tool-profile routine-3 delete SESSION_ID --revision REVISION --confirm SESSION_ID
```

This removes the session and its rows in the suggestion cache, which keeps facts of
the session, and rewrites both files so that no deleted text stays in them. If the
cache is not beside the session database, nothing is deleted: name it with
`--offer-store PATH` before `delete`, or add `--sessions-only` to leave it. Not
removed: exports you made, telemetry rows (counts, sizes and the session ID, no text)
and coverage memory saved on request (area labels and results, see
`coverage_memory.py`). Backups and disk snapshots are outside BugAtlas.

### Start with routine-2 (routine and full)

```json
{"objective": "Explorar filtro e cálculo de faturas",
 "scope": {
   "statement": "Pode testar Faturas: listar, filtrar, criar e editar rascunhos. Não exclua faturas.",
   "environment": "Homologação fictícia",
   "targets": [{"label": "Faturas",
     "allow": [{"component": "data_table", "operations": ["read", "filter"]},
               {"component": "form", "operations": ["create", "update"]}],
     "discover_conditions": true}],
   "restrictions": [{"text": "Não exclua faturas", "excluded_operations": ["delete"]}]},
 "effort": {"investigations": 4}}
```

- `restrictions` is required. Use `[]` only when the statement contains no restriction.
- Put the authorization in `scope.statement` on one line (up to 2,000 characters).
  Replace line breaks with spaces and keep every permission and prohibition.
  Use a short label for the environment (100 characters maximum). Omit URLs
  from all fields. Ask the operator if this would lose a boundary.
- Repeat each restricting clause exactly from the normalized statement in
  `restrictions[].text` and declare its exclusions. Never drop a restriction to retry.
- The server rejects the scope, with an `authorization` class, when:
  - the statement contains a restriction phrase that no item declares
    (`restriction_undeclared`);
  - an item excludes something the scope allows (`restriction_conflict`);
  - the text expresses a restriction the structure cannot represent
    (`restriction_unverifiable`).
- An exclusion counts for a clause only if it uses the clause's own words.
  - Every identifying word of a prohibition must be covered by declared exclusions.
    Generic verbs and nouns such as "touch", "run", "use", "page" and "data" do not
    count. One shared word never proves the whole clause: "Never run against production
    environment" needs `production`, not `run`.
  - An unrelated exclusion never proves a restriction.
  - A prohibition is a conflict when it names an allowed operation. That includes:
    - a synonym, such as "remove" or "purge" for `delete`;
    - an inflected or passive form, such as "edited" or "must not be deleted";
    - a compound key, such as `edit_draft` for "edit" or `delete_user` for "delete";
    - the leading verb of a key, such as `purge_records` for "purge".
  - A prohibition that names an allowed component, condition or target is also a
    conflict. A shared head noun is not enough when each side has its own qualifier:
    prohibiting the known-defects catalog does not prohibit the product catalog.
    A shorter name with no qualifier of its own still conflicts ("the catalog"
    against "product catalog"). Another object in the same clause is not a
    qualifier: "catalogs or invoices" still conflicts with an allowed inventory
    catalog. `consultar` and `consulte` do not name an operation;
    `consulta` still means `read`.
  - A prohibition that names an operation may name at most one allowed target, as
    the operation's object ("Do not delete invoices") or the clause's subject
    ("Invoices must not be deleted"). A target reached by another verb ("Never delete
    or open the Billing page"), a second allowed target, or an allowed component or
    condition is a conflict or `restriction_unverifiable`. When the clause names an
    allowed target, every other word must be the operation, a cue or a declared
    qualifier ("Do not delete invoices in production" needs `production`), whatever
    the word order: "Never touch or delete the Billing page" is rejected. Without an
    allowed target, words that name nothing in the allow-list are accepted, because
    excluding the operation everywhere is at least as strict.
  - Declaring `purge` as excluded while `purge_records` or `bulk_purge` stays allowed
    is a conflict. So is excluding a partial target label ("billing") while the full
    target ("Billing page") stays allowed.
  - An excluded target or condition that names an allowed component is a conflict,
    because the component would stay allowed.
  - A limit that names operations also limits the targets and components it names:
    "Only read invoices" conflicts with an allowed Orders target.
    Every action a compound operation key names must fit the limit: "Only read"
    conflicts with an allowed `read_and_delete`.
  - An excluded operation that the scope never allows ("browse") narrows nothing, so it
    never proves a prohibition of an allowed target.
  - A limit ("only…", "somente…") that cannot be expressed as operations or targets stays
    `restriction_unverifiable`, including a target limit that carries another limit
    ("Only Drafts with sandbox accounts").
- Commas split a clause only before another cue: "Do not delete, export or import
  invoices" is one prohibition, while "Never delete anything, only Drafts" is a
  prohibition and a limit. A clause with both kinds of cue is checked both ways.
- "and no …", "e não …" and "nem …" start a new clause.
- Common forms such as "shouldn't", "mustn't", "not permitted", "refrain", "off-limits",
  "stay away", "evitar" and "menos" are cues.
- A clause that starts with "No …" is a restriction cue in either language. In English
  statements, "no X" anywhere is also a cue. In Portuguese, "no" is the contraction
  "em + o" and is a cue only before an action. "so" counts as a limit ("só") unless the
  statement reads as English.
- The EN/PT detector is supplemental. It can only reject; passing it does not prove that
  every restriction was represented.
- The response returns `session_id`, `targets` (label → ID) and `authorization`: allowed
  pairs, exclusions, digest, and the declared and detected restrictions.

### Explore

```json
{"session_id": "SES-…",
 "observations": [
   "A lista mostra 20 faturas por página",
   {"text": "Filtro por status Rascunho", "component": "data_table", "operation": "filter",
    "key": "filtro", "evidence": ["lista-filtro.png"]},
   {"text": "Imposto de 12% sobre o valor com desconto", "component": "form",
    "operation": "update", "source": "requirement", "key": "req"}],
 "relations": [{"kind": "derived_calculation", "between": ["filtro", "req"], "source": "requirement"}],
 "limit": 3}
```

- A plain string is saved as a note with unknown provenance. It never becomes an executed
  interaction, capability or requirement.
- A structured observation defaults to `observed`. `inferred` requires `confidence`.
  `absent: true` records a missing feature.
- With a single authorized target, the target is derived from the scope. With several
  targets, the observation must name one; otherwise it is rejected with
  `authorization_ambiguous_target`, together with `valid_references`.
- `saved.ids` maps each `key` to its observation ID (and unkeyed executed steps by position; see Agent autonomy).
- Optional `entity`, `attribute` and `basis` (TASK-069). `entity` and `attribute` name what the
  value is about ("Rule VMLan", "policy grid rows"); record a re-read of the same thing under the
  same entity and attribute so a later capture can replace an earlier one. `basis` carries the
  context of the reading: filters, period, currency, and whether it was taken while loading or
  after the response ("loading", "load completed", "filter status Open"). It is evidence
  context, not an authorization `condition`; it never widens scope. A filtered and an unfiltered
  count are different questions, not a contradiction. Atlas does not claim to have inspected
  artifact content from references alone.
- A later reading of the same entity, attribute and view replaces an earlier one that was
  taken while loading or was empty without a stated stabilization. Contradictory settled
  readings are both kept. A result recorded before the later reading is not deleted; it is
  reopened only when the new reading differs.
- Candidate IDs are `HYP-…`. Candidates are offered, not registered, and the revision does not change.
- Candidates are ranked by the exploratory value model (ADR 0041).
  - The order is the same one checkpoints use.
  - Unsupported conditional candidates follow executable work.
  - At most one basic catalog check appears in the first three while other work exists.
- `deferred` counts candidates not shown:
  - `more`: candidates beyond `limit`;
  - `basic_checks`: basic checks among them;
  - `unanchored`: candidates without one authorized surface;
  - `excluded`: candidates the caller listed to exclude.
- `{"detail": "<candidate id>"}` returns steps, oracle, authorization constraints and
  uncertainty.
- `{"detail": "blocked"}` (optionally with `exclude`) or the ID of a candidate with no
  authorized surface returns a read-only detail: `area` is `unanchored` and `blocked`
  holds the specific `reason` and the `rationale`. Nothing is offered, so the
  candidate cannot be recorded, and the scope is not widened.

### Record

```json
{"session_id": "SES-…",
 "outcomes": [
   {"candidate": "HYP-…", "outcome": "suspected_defect",
    "summary": "Filtro Rascunho mostrou uma fatura Emitida na página 2",
    "variations": ["página 2"], "confidence": "medium",
    "evidence": [{"ref": "lista-filtro.png", "shows": "fatura Emitida na lista filtrada"}],
    "finding": {"title": "Filtro inclui outro status", "steps": ["Filtre por Rascunho", "Abra a página 2"],
                "confidence_rationale": "Uma ocorrência"}},
   {"discovery": {"component": "data_table", "operation": "filter", "title": "Contador difere das linhas",
                  "expected": "Contador reflete as linhas", "expected_source": "Rótulo do contador",
                  "observation_ids": ["OBS-…"]},
    "outcome": "inconclusive", "summary": "Uma vez em três", "variations": ["Rascunho"]}]}
```

- Outcome values are `passed`, `suspected_defect`, `confirmed_defect`, `blocked` and
  `inconclusive`.
  - `blocked` requires `blocked_reason`.
  - `confirmed_defect` requires `evidence`, `finding` and `finding.reproducibility`.
  - A `finding` requires a defect outcome and `confidence`.
- Authorization is re-validated for every item, and the whole batch is all-or-nothing.
- Each item returns its `investigation`, `attempt`, `evidence` status, `finding` and,
  for a suspected defect, a `follow_up` candidate that carries its oracle basis. Its
  `check` is the fixed label "Same as parent; see detail." (the parent's oracle,
  unchanged); read the full text with `detail` on the follow-up's ID.
- `over_budget: true` means the advisory effort estimate was exceeded. It does not
  authorize further work beyond mandatory limits.

### Finish

```json
{"session_id": "SES-…"}
```

The response has:

- `status`: `completed`, `completed_with_gaps` or `active_work_pending`;
- separate counts for executed and blocked work;
- `gaps`: active, blocked, suspected-unverified, offered-not-executed and untouched areas;
- evidence counts, with `content_inspected: 0`.

When planned or in-progress work exists (for example, started by an advanced client),
the result is `active_work_pending` and nothing changes. With `acknowledge_active: true`
the session is completed anyway. The active work is not closed: it stays recorded and is
reported in `gaps.active`.

A suspected defect stays in `gaps.suspected_unverified` until one of these happens:

- a follow-up candidate passes or confirms it;
- a later attempt of the same candidate confirms it;
- (routine contracts) a later result with `follows: "INV-…"` passes or confirms it. `follows` names a
  saved investigation of the same session and target, directly or through a chain. A suspicion
  recorded after that result is open again. `follows` never changes the earlier result.

An own test identical to a saved one needs `follows`; otherwise `duplicate_investigation` returns the
saved ID in `valid_references`.

A later passing retry of the same candidate does not resolve the suspicion.

### TASK-084 additions (routine-3)

- Resuming with `session_id` adds `resume`, up to 1,500 B beyond the usual opening: `results`
  (count), the last 8 `observations` (`OBS-… Target: text`), `open` (unsettled suspicions and
  unfinished work, `INV-…`), `findings` (`FND-…`), `pending` (`PND-…`) and `omitted` counts.
  The scope and its digest do not change.
- An explicit `request_id` of `explore_next` and `record_outcomes` is unique per session. Receipts
  saved under the earlier store-wide key still replay in their session.
- One evidence `ref` repeated in a result is saved once, with its texts joined; above 500
  characters the result is refused, never cut.
- `notes` says when the objective reads as a prohibition of an operation the plan allows. It is a
  note only: the plan and `exclude` decide.

### TASK-068 additions (routine-3)

- Unknown components, operations and conditions are kept as exact own grants; unknown vetoes
  are kept and enforced. `notes` reports normalizations and kept terms. A grant that equals,
  contains or (for own terms) shares a family and object with a veto is
  `authorization_conflict`: remove the grant.
- `domains` (optional, ≤4, any words) guides suggestions only; unknown names are kept.
- Relation `kind` takes any wording; `between` takes earlier-batch keys or `OBS-` IDs;
  unusable references are listed in `saved.skipped`.
- `context` (after saves that change active domains): `domains`, `purpose`, `seen`,
  `unknown`, `discover`, `unrecognized`. Facts only in `seen`.
- `detail.variations` shows each case's comparison; cite case IDs in
  `record_outcomes.variations`.
- `blocked` outcomes report `blocked`; finish adds `explored` and drops `content_inspected`.

### TASK-074 additions (routine-3, opt-in)

- `--area-survey` (or `BUGATLAS_AREA_SURVEY=1`) adds the read-only `survey_areas` tool and lists
  `area_survey` in `get_catalog_info.capabilities`. It ranks the areas the agent describes
  (facts with sources, the operator's allowed operations, vetoes, links, focus, prior `intent`,
  budget) and returns up to five options with flow, consequence, `basis`, expectation, first
  observation, what would change the decision, `deferred` areas and a `question` when the
  inventory is too thin. It creates no session and grants nothing. With `session_id` the saved
  plan is authoritative and an option outside it is reported, never added.
- `--coverage-memory PATH` (or `BUGATLAS_COVERAGE_MEMORY`, requires the survey; no default path) keeps a local
  owner-only SQLite memory. `finish_exploration` accepts `memory` (project, product,
  environment, version) to store a sanitized summary of a completed, non-synthetic session and
  reports it in `memory`; `survey_areas` accepts the same key to recall it. Replays add
  nothing; entries expire after 180 days.
- In every routine-3 server: a finished cross-view agreement check suppresses rewordings of the
  same question for the same entity on targets it read, until a later reading differs (listed
  values compare as a multiset); a rejected multi-step citation names the missing link; a
  read-only target's `detail` shows no step that changes data. `explored.offers_investigated`
  counts offers with any recorded result (blocked included); `executed` counts finished
  investigations; a declined offer is simply not recorded and stays `offered_not_executed`.

### Agent autonomy (routine-2 and routine-3)

Every functional suggestion is advisory: `survey_areas` ranks, `explore_next` candidates,
`follow_up` candidates and `context` questions. The agent may run, adapt, combine, defer or
ignore them, and may test its own in-scope hypotheses first. Authorization does not change:
the saved plan, exclusions and vetoes bind every outcome, suggested or not.

- `explore_next` accepts `limit: 0`: observations and relations are saved and nothing is
  offered (`candidates` is empty and no offer is stored). Use it while following an own line of
  investigation; ask for offers only when a fresh view may help.
- `saved.ids` maps each `key` to its observation ID, and also lists the ID of every
  *unkeyed* executed step (a structured observed observation with component and operation)
  under its position in the batch (`"0"`, `"1"`, …), after the keys. Plain notes stay unlisted.
  A replay returns the same IDs.
- An own test is recorded as a `discovery` citing saved observed IDs (no candidate ID). It
  needs an evidence label (on the outcome or on the cited steps), should list `variations`
  (without them it is saved as `Variations not reported`, with a note) and cannot be
  `blocked`; supporting steps on another surface need the same `entity` or an observed
  relation. A skipped offer is never recorded.
- `finish_exploration` keeps `gaps.offered_not_executed` and `explored.offered` /
  `offers_investigated` / `independent_discoveries`, but unexecuted offers alone no longer
  make the status `completed_with_gaps`; the report names them as "optional offer(s) not
  executed: suggestions, not pending work". Active, blocked or unverified work, unreconciled
  rejections and untouched areas still produce `completed_with_gaps`.
- `survey_areas.grants` states that the ranking is advisory and grants nothing.

### Contextual contribution (routine-2 and routine-3, TASK-078)

Consulting is part of the flow, evaluating a suggestion is encouraged, running it stays
optional. Nothing here changes authorization, the catalog or the default profile.

- `limit: 1` on a save the agent makes anyway returns at most one suggestion grounded on the
  session's facts, with no extra call. `limit: 0` still returns no offer and, since TASK-078,
  no `context.unknown` / `context.discover` questions either (only `domains` / `seen`).
- A candidate's `detail` lists `cites`: the saved IDs it starts from, requirements first.
- A stated requirement (`source: requirement`) giving an integral range ("1 to 10 time
  slots") yields a boundary suggestion even without `attribute`; with `attribute` it must
  agree with the unit and names it. Counts already observed for that entity and attribute are
  shown as `Seen: …; untested: …` and not asked again; an own discovery that cites the
  requirement and passes closes it. A plain observed note is never read as a requirement.
- A value written by an observed change and read back afterwards is not offered as a
  conflict; a later reading that disagrees is still flagged as a stale display.
- Titles name targets by label, never by internal target ID.
- Citations: an observation saved with `absent: true`, `entity`, target, component and
  operation is a verified absence and can support a result (for example the read after a
  delete); `absent` without those coordinates still only records a missing capability. A
  stated requirement is cited on its own operation, never as an executed step. Refusals name the citation at fault, what the result needs, and
  `valid_references` lists saved interaction IDs on the result's surface.
- A discovery may omit `target` when its first citation names one.
- A batch refused for authorization lists every item outside the recorded scope ("Observation(s)
  1, 2 …; nothing was saved", `state_changed: false`) and `valid_references` gives that
  target's allowed `component: operations` pairs.
- `start_exploration` lists as many targets as fit the start budget when the scope is partial
  (previously one); a custom veto sharing a family with planned work gets one note per veto.
- `finish_exploration.gaps.unresolved_results` names unreconciled rejected results by title and
  error; `areas_untouched` reads `OPP-…: Target/component operation unexplored: N
  observation(s), no recorded test` (or `not observed`). `explored` adds `queries`,
  `queries_empty`, `save_only`, `rejected_calls` and `rejected_results` when non-zero (scope
  pages and detail reads stay read-only and uncounted): counts only, stored with the offers, no content, no
  external telemetry. A session that never asked differs from one whose questions found
  nothing.
- Persistence: two tables in the offer store (`unresolved_labels`, `consultations`) are created
  on demand; older stores keep working without migration.

Fixtures and flows: `evaluation/phase-contribution/` (synthetic; not evidence of agent behavior).

### Correction, closing and offer basis (routine-2 and routine-3, TASK-082)

- Tool descriptions carry the rules a client needs when no companion Skill is loaded:
  `limit` 1 / 0 / omitted (3), `source: observed` for a seen relation, cite the executed step
  first on its exact surface and condition, and resend a refused result with `corrects`. The
  historical schema ceilings are unchanged (8200 B inputs+descriptions, 2900 B per tool,
  7000 B outputs with the survey).
- `invalid_discovery_evidence` names what differs between citation 0 and the result
  (operation, target, entity or **condition**, e.g. `condition differs (citation boundary,
  result none)`), keeps the legacy wording, and is `retryable: true` (nothing was saved).
- Missing or conflicting fields refuse the batch as `incomplete_outcomes`: `missing` and `conflicts` map each
  field or conflict to its item indexes (`{"evidence": [0, 2]}`), all at once, and `pending` has one bare `PND-<12 hex>` per result, up to 1,800 B.
  A corrected resend with the same title and surface clears it even without `corrects`; one
  that had no candidate or discovery needs `corrects`. Wrong types and unknown
  fields stay `invalid_arguments` and leave nothing pending.
- A refused `record_outcomes` returns `pending`: one line per item, `PND-<12 hex> #i invalid`
  for the item at fault, `#i valid, not saved` for earlier items of the atomic batch and
  `#i not checked` for later ones (`not saved` when the error names no item). `outcomes[i].corrects: "PND-…"` ties a corrected resend to that rejection: it must
  belong to this session, still be pending, name the same target, and appear
  once per batch; otherwise `invalid_correction` refuses the call before anything is
  written. Operation, title, text, variations and citations may change; the new operation must be in scope. Without `corrects`, only an
  identical resend (or a lost-response replay) clears the rejection; title similarity never
  does. The ref is an opaque digest prefix; refs survive a restart.
- `observations[i].cleanup: true` marks a step that only restores the agent's own change.
  At closing, a surface whose every observation is marked cleanup is not a gap: it is counted
  in `explored.cleanup_only` and named in the report. A deletion is never assumed to be
  cleanup.
- `areas_untouched` lines keep their shape (`OPP-…: Target/component operation unexplored:`)
  and now give the reason: `tested (<result>); open until followed up`, `N observation(s),
  only support for INV-…; no own result`, `N observation(s), no recorded test`, or
  `not observed`. Closing lines for unresolved results keep the legacy `title (error)` shape.
- Offers (`candidates[]`) add `basis`: short origin (`catalog RACE-002`, `domain NET-001`,
  `your relation`) and, when the title does not already quote it, the saved fact the offer
  starts from (`; from: "…"`). `area` names the target label instead of its hashed ID. Under
  the 2500 B shortlist ceiling the fact yields first, then the lowest-ranked offers; the
  origin and its ID are never cut. Each offer stays within 450 B. Follow-ups omit `basis` (their parent's).
- `survey_areas`: words that name the area itself ("Anti-spam *policy*") are not a stated
  rule; a real stated rule stays in `basis` and `expected` points to it rather than quoting
  it. Basic-only deferrals say what their facts lack.
- Retrieval trace (development only, off by default): `BUGATLAS_RETRIEVAL_TRACE=<file>`
  appends one JSON line per `explore_next` query with the planner funnel, the ranked anchored
  list (ID, source, knowledge IDs, surface, position), the guidance-scope and limit cuts and
  the byte cut. Observation text is never copied. Responses are byte-identical with it on or
  off.

Recording `candidate` or `discovery` is bookkeeping of the path used, not proof of who had the
idea. The agent reports the origin it knows (own, suggested, complemented, adapted, unknown).
Examples: `skills/bugatlas-routine/references/own-tests.md`.

## Guarantees

- **Authorization**
  - Fail-closed: unresolved, contradictory, unsupported or ambiguous scope is rejected
    before any write.
  - Exact component–operation pairs are never widened to a Cartesian product.
  - Read-only scopes reject mutating operations.
- **Integrity**
  - Rejected requests leave the session unchanged and report `state_changed: false`.
  - A failure after a write committed returns `partial_response` with
    `state_changed: true`, the committed revision and `retryable: true`. Replay the
    identical request to read its result. A changed payload would record the work again.
  - Errors carry a class (`authorization`, `integrity` or `mechanical`), guidance in `details` or `fix` when space permits and optional `valid_references`.
- **Concurrency**
  - Every write runs under `BEGIN IMMEDIATE`, followed by a compare-and-set on the
    revision.
  - Identical concurrent requests produce one write and one replay.
  - Different outcomes for the same candidate produce attempts 2, 3 and so on; earlier
    findings are kept.
  - An outcome that races finish either lands before completion or is rejected with
    `session_closed`.
  - A start retry before the client knows the session ID replays the same session. A new
    start after that session is completed creates an independent session.
- **Evidence**
  - A label matches `^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$`: no path separators, no `..`, no
    spaces.
  - Handles are computed by the server.
  - Observations bind a label to their target. A label already bound to another target
    is rejected with `evidence_surface_mismatch`.
  - An outcome's label must be bound to one of its surfaces: the candidate or discovery
    surface, or the surfaces of the observations it cites. A label bound only to other
    surfaces is rejected.
  - A label attached to an untargeted note binds nothing.
  - One label may be attached to several components of the same target, for example one
    screenshot that shows a list and a form. That records the agent's assertion; it is
    not a verification.
  - Status values:
    - `missing`: no evidence was cited;
    - `unverified`: a cited label is not attached to any targeted saved observation;
    - `associated`: every cited label is attached to a saved observation on an allowed
      surface.
  - Association is bookkeeping, not factual verification. BugAtlas never inspects
    artifact content.
- **Discoveries**
  - Cite the primary surface first. Supporting observations on another surface
    require executed readings, scope permission and an observed relationship
    joining the two observation IDs, or the same entity on the same target.
    Unrelated evidence fails with `invalid_discovery_evidence`. Presence in a
    selector alone cannot establish saved use.
- **Planning and reconciliation**
  - A mechanism without a direct recipe can prompt evidence review on a matching
    observed authorized pair. A conditional range does not authorize editing.
    Guidance omitted for scope may appear under `outside_guidance_scope` in deferred counts.
  - `finish_exploration.explored` separates `offers_investigated` and
    `independent_discoveries`. Neither establishes who originated the idea.
    A failed transactional outcome write can leave a digest in the offer cache.
    While pending, `unresolved_results` reports the count and a terminal session
    has gaps. Check receipts before correcting rejected items. Keep the
    candidate or discovery surface, expected behavior, expected source and
    ordered `variations` stable. Use distinct case identifiers in `variations`
    for different investigations, especially when their readings are invalid.
    Valid observation sets distinguish separate readings. Missing or rejected
    observation IDs can be replaced. Title, summary and evidence can change.
    Each committed revision reconciles at most once, including after restart.
    Older cache digests support exact retries only. No result is replayed automatically.
    Missing cache data and errors before the write path may leave no marker.
    Reconcile a separate ledger before finishing.

## Compatibility and migration

- **Store.** The store schema version is unchanged (`user_version` 3). The offer cache is
  a separate file.
- **Pre-R3 binaries and v2 stores only.** Validated with commit `5e5a0f3` (`evaluation/phase-r3/rollback.json`):
  - They read, report, export and finish routine sessions with a Cartesian scope, no
    component discovery, and a statement of 500 characters or less.
  - They refuse sessions with exact pairs (which component discovery always stores) or a
    longer statement, with
    `invalid_session_data` (fail-closed). Downgrade only after finishing or exporting such
    sessions with an R3 binary.
- **Skills (R5).** The packaged `legacy` Skill set uses v1 tools; keep `legacy` for it, or
  use `full` for mixed clients. The `routine` Skill set is `qa-exploration` (methodology)
  plus `bugatlas-routine` (shared adapter). Install it with
  `bugatlas skills install --client <client> --profile routine` for v2 or
  `--profile routine-3` for v3. This Skills-only command does not configure
  the server. Verify the selected pair on connection. Return with
  `--profile legacy`. Owned, unmodified Skills of the other profile are backed up and
  retired; edited or unrelated ones are kept. Mismatched Skill and server profiles are
  unsupported. The default server profile stays `legacy` until real-agent validation and coordinated rollback checks pass.
- **Untested hosts.** The compact output schemas were validated with the MCP Python SDK
  1.30 client only. Codex, Claude Code, Cursor and other hosts are untested.
- **Explicit null and defaults.** Optional fields are advertised without null branches
  and without `default` keywords. Defaults are stated in the field descriptions, for
  example that `source` defaults to `observed`. Omit optional fields instead of sending
  `null`.
- **Legacy `record_outcomes` by `candidate_id`.** When a candidate already has an
  in-progress investigation, the outcome now closes that investigation. Before R3 it
  failed with `invalid_transition` when an older finished attempt also existed.
- **Offer versions.** `record_outcomes` records the latest offered version of a candidate
  ID. If that ID was offered again with different content, the earlier versions are kept,
  but the outcome is attached to the latest one.

## Delivered text and context budgets (R5)

For the routine tools in the `routine` and `full` profiles the text block is compact JSON, and
it leaves out null members, false `replayed`/`over_budget`, `note` and a redundant follow-up
`follows`. `structuredContent` is complete and unchanged. Validation errors keep the first
diagnostic and report `details_omitted`. The server instructions state that evidence status is
label association only. The limits, the response columns and the results are in
[CONTEXT_BUDGETS.md](CONTEXT_BUDGETS.md). `legacy` text is unchanged. Structured payloads of the routine tools also omit `null` members.
`start_exploration` returns the complete authorization when it fits 1,500 B (3,500 B with a
shortlist); otherwise `authorization.partial` is true with the digest and `counts`, and
`allowed`, the excluded lists, `discovery` and `restrictions` are absent: unlisted is neither
permitted nor denied. `explore_next` with `scope_offset` (with `session_id` and optional v3 target `focus`) pages the
saved document read-only (charter, scope and v3 planning marker when present); see [CONTEXT_BUDGETS](CONTEXT_BUDGETS.md) for the
item format, the digest it hashes to and the measurements. Validation errors may include a synthetic corrected `example` when space permits. Under the 950-byte diagnostic limit, distinct codes and field paths take priority over repeated causes and explanatory prose. In
`full`, `get_session_checkpoint` is bounded to 8,000 B: lists are cut and declared in `omitted`
(count and up to 12 IDs), `more` and `truncated`; authorization data is never cut. If the scope
alone does not fit, fewer targets are shown with `scope_projection` (counts, omitted target IDs and
labels, no authorization implied); `generate_session_report` returns the full scope. Its
output schema declares `allowed_pairs`, so exact-pair sessions can be read. R6 declares the same
member in the `legacy` output schemas (output description only; scope and enforcement unchanged),
so the `legacy` checkpoint reads exact-pair sessions too.

## Measurements (R3)

These are scripted measurements over the official SDK with STDIO and fictional fixtures.
They are bytes, not tokens, and they say nothing about agent usability. Sources are
`evaluation/phase-r3/measure_r3.py` and `measurements.json`.

**Published schemas**

| | Tools | Input + descriptions | Output schemas | Instructions |
| --- | --- | --- | --- | --- |
| Legacy, 5 routine-named v1 tools | 5 | 41,299 B | 62,466 B | — |
| Legacy, whole profile | 26 | 90,138 B | 181,257 B | 755 B |
| Routine (R3) | 5 | 8,821 B | 5,569 B | 368 B |
| Routine (R5, with `scope_offset`) | 5 | 8,919 B | 5,933 B | 537 B |

**Scenario**

- 10 calls: 4 fixed (catalog, start, start retry, finish) and 6 variable.
- 2 replays, 3 executed investigations, 1 blocked and 2 offers not executed.
- Final status: `completed_with_gaps`.
- Largest response: 1,812 B.

**Natural v2 corpus (R01–R10)**

- 15 calls, of which 4 were rejected: 2 authorization and 2 integrity.
- 0 mechanical rejections, and no rejected request changed state.
