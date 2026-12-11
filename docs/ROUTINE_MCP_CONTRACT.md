# Routine MCP contract (R3, `routine-2`)

The routine profile lets an agent investigate an application without administering
BugAtlas. It has five tools. Decisions are recorded in
[ADR 0039](decisions/0039-routine-mcp-profile-and-flat-contracts.md) and
[ADR 0040](decisions/0040-candidate-offer-lifecycle.md).

## Profiles and activation

| Profile | Tools | Use |
| --- | --- | --- |
| `legacy` (default) | 26 v1 tools | Installed Skills (v1). Unchanged. |
| `routine` | 5 | New contract. Default activation is deferred until R5 Skills and R6 validation. |
| `full` | 26: routine 5 + 21 advanced session/catalog tools | Advanced clients, detailed reports and administration. |

```bash
bugatlas mcp serve --tool-profile routine
```

```bash
BUGATLAS_TOOL_PROFILE=routine bugatlas mcp serve
```

The offer cache defaults to `offers.sqlite3` beside the session store. Override it with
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

### Start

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
- Each item quotes the operator's words, which must appear in `statement`.
- The server rejects the scope, with an `authorization` class, when:
  - the statement contains a restriction phrase that no item declares
    (`restriction_undeclared`);
  - an item excludes something the scope allows (`restriction_conflict`);
  - the text expresses a restriction the structure cannot represent
    (`restriction_unverifiable`).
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
- `saved.ids` maps each `key` to its observation ID.
- Candidates are offered, not registered, and the revision does not change.
- `{"detail": "<candidate id>"}` returns steps, oracle, authorization constraints and
  uncertainty.

### Record

```json
{"session_id": "SES-…",
 "outcomes": [
   {"candidate": "CAND-…", "outcome": "suspected_defect",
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
  for a suspected defect, a `follow_up` candidate that carries its oracle.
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

When another writer still has planned or in-progress work, the result is
`active_work_pending` and nothing changes, unless `close_active` is true.

## Guarantees

- **Authorization**
  - Fail-closed: unresolved, contradictory, unsupported or ambiguous scope is rejected
    before any write.
  - Exact component–operation pairs are never widened to a Cartesian product.
  - Read-only scopes reject mutating operations.
- **Integrity**
  - Rejected requests leave the session unchanged and report `state_changed: false`.
  - Errors carry a class (`authorization`, `integrity` or `mechanical`), a `fix` and
    `valid_references`.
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
  - A label bound to another surface is rejected with `evidence_surface_mismatch`.
  - `associated` means the label is attached to an observation on the same surface.
    `unverified` means it was attached but not on that surface's executed observations.
    `missing` means the label was never attached.
  - BugAtlas never inspects artifact content.

## Compatibility and migration

- **Store.** The store schema version is unchanged (`user_version` 3). The offer cache is
  a separate file.
- **Pre-R3 binaries.** Validated with commit `5e5a0f3` (`evaluation/phase-r3/rollback.json`):
  - They read, report, export and finish routine sessions with a Cartesian scope and a
    statement of 500 characters or less.
  - They refuse sessions with exact pairs or a longer statement, with
    `invalid_session_data` (fail-closed). Downgrade only after finishing or exporting such
    sessions with an R3 binary.
- **Skills.** Installed Skills use v1 tools. Keep `legacy` for them, or use `full` for
  mixed clients.
- **Untested hosts.** The compact output schemas were validated with the MCP Python SDK
  1.30 client only. Codex, Claude Code, Cursor and other hosts are untested.
- **Explicit null.** Optional fields are advertised without null branches. Omit them
  instead of sending `null`.

## Measurements (R3)

These are scripted measurements over the official SDK with STDIO and fictional fixtures.
They are bytes, not tokens, and they say nothing about agent usability. Sources are
`evaluation/phase-r3/measure_r3.py` and `measurements.json`.

**Published schemas**

| | Tools | Input + descriptions | Output schemas | Instructions |
| --- | --- | --- | --- | --- |
| Legacy, 5 routine-named v1 tools | 5 | 41,299 B | 62,466 B | — |
| Legacy, whole profile | 26 | 90,138 B | 181,257 B | 755 B |
| Routine | 5 | 8,763 B | 5,569 B | 368 B |

**Scenario**

- 10 calls: 4 fixed (catalog, start, start retry, finish) and 6 variable.
- 2 replays, 3 executed investigations, 1 blocked and 2 offers not executed.
- Final status: `completed_with_gaps`.
- Largest response: 1,812 B.

**Natural v2 corpus (R01–R10)**

- 15 calls, of which 4 were rejected: 2 authorization and 2 integrity.
- 0 mechanical rejections, and no rejected request changed state.
