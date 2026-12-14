# ADR 0044 — S1 · Smaller planning scope for routine exploration

- **PROPOSED** on 2026-12-14 · TASK-058 · analysis only, based on `5ff7dd57181783e9f7fdb873ff8a498394e6e8c1`.
- **Decision requested** — Keep the five tools. Replace the duplicate narrative and structured declaration in new, opt-in sessions with a closed list of planning boundaries. Preserve the session engine. Fix two independent defects first.
- The [current contract](../ROUTINE_MCP_CONTRACT.md) and ADRs 0023, 0039–0043 remain in force. No installer, default, Skill, runtime or acceptance change follows from this proposal.

## Implementation note · TASK-061

S2a and S2b integrated in #69 and #70. S3 implements only the explicit
[routine-3 profile](../ROUTINE_MCP_CONTRACT.md#start-with-routine-3-opt-in).
The [measurements](../../evaluation/phase-s3/README.md) meet S3 schema goals.
The S4 journey target and wide-scope overhead remain open. This authorization
does not extend to rollout, installation, Skills, pilots or a default change.

## Evidence and diagnosis

The operator reported eight rejected starts and zero executed investigations across three selected rounds. These are counts from a selected sample. We lack the original payloads and a denominator for broader success rates. TASK-056/057 document reconstructed cases. Keep these separate from [draft #60](https://github.com/DouglasScholl/BugAtlas/pull/60), including its December 14 failure before any MCP call. A host failure cannot measure contract usability.

[Routine models](../../src/bugatlas/routine_contract.py) require the agent to compress an instruction into one line, repeat each limiting clause exactly and translate it again into exclusions. [build_scope](../../src/bugatlas/routine_workflow.py) resolves the structured pairs, builds another vocabulary across targets and asks [assess](../../src/bugatlas/restrictions.py) to match words, clauses and objects in English or Portuguese. It can reject or add exclusions. An unrelated use of “catalog” can change a decision. A retry that rephrases a clause can break the literal match. A global operation exclusion cannot express “edit drafts here, read only there”. More lexical exceptions would preserve all three representations.

| Concern | routine-2 today | Proposed routine-3 |
| --- | --- | --- |
| Intent | Agent interprets, server reinterprets a statement | Agent resolves intent once, keeps the operator instruction outside the payload |
| Create | Objective plus nested scope, mandatory restrictions even when empty | Objective, environment and flat plan, optional structured exclusions |
| Scope validation | Literal matching, linguistic inference and structural intersection | One canonicalization and intersection before creating the session |
| Discovery | Optional context, seeds, observations and scope pages already exist | Defer narrative context, reuse the same observations and pages |
| Execution | Host and application tools control actions | Same controls on every action, independent of recommendations |
| Intelligence | Shared planner, value ranking, offers, evidence and gaps | Same path, fed incrementally by observed relationships and invariants |

## Proposed wire contract

Fictional equivalent inputs, first the accepted v2 request, then the proposed v3 request.

```json
{"objective":"Check invoices","scope":{"statement":"Read invoices. Do not delete.","environment":"Lab","targets":[{"label":"Invoices","allow":[{"component":"data_table","operations":["read"]}]}],"restrictions":[{"text":"Do not delete","excluded_operations":["delete"]}]}}
```

```json
{"objective":"Check invoices","environment":"Lab","plan":[{"target":"Invoices","component":"data_table","operations":["read"]}],"exclude":{"operations":["delete"]}}
```

| Tool | Input and modes | Result and invariant |
| --- | --- | --- |
| `get_catalog_info` | No arguments | Version, profile, contract and counts. Check once per connection. Unknown contract stops the adapter before writes. |
| `start_exploration` | Create with `objective, environment, plan`, optional `exclude, effort, request_id`. Resume with `session_id` and optional `authorization_digest` only. Reject mixed modes. | Session ID, revision, status, target map, digest, bounded scope summary and next step. Replay identical active creates. Resume validates persisted scope and digest before activation. |
| `explore_next` | `session_id` plus optional `observations, relations, focus, limit, exclude, revision, request_id`. Separate reads with only ID and `detail` or `scope_offset`. Here `exclude` filters candidate IDs only. | Saved IDs and ranked offers (default 3, max 5), missing observation if needed, or detail/page. Observation writes advance revision. An offer never registers work. |
| `record_outcomes` | `session_id, outcomes`, optional `revision, request_id`. Each item keeps outcome, summary and exactly one offered candidate or discovery grounded in saved observed IDs. | Atomic receipts, revision, evidence association and budget signals. Recheck scope, capacity, provenance and finding rules. Confirmed defects still require evidence. |
| `finish_exploration` | `session_id`, optional `summary, revision, acknowledge_active` | Persist completion, coverage, findings and gaps. Refuse active work unless acknowledged. Keep acknowledged work open as a gap. Replay completion safely. |

Each plan row requires one target label, one component and a nonempty operation list. Group by resolved target and preserve exact pairs. Keep the existing bounds of 8 targets, 16 component groups per target and 16 operations per group. Reject duplicate groups and ambiguous aliases. Optional `conditions`, `discover_components` and `discover_conditions` retain target semantics and must agree across its rows after defaults (empty, false, false). Reject disagreement instead of taking a union. A missing condition list permits only unconditioned work with discovery off. If a condition is mandatory for an action, listing it alone cannot enforce that requirement.

Optional `exclude` holds global `targets`, `operations` and `conditions` lists. Preserve explicit vetoes even when redundant with the positive list. Reject positive/negative collisions after normalization. For a local prohibition omit that pair only on that target. For example, allow read on both fictional lists and update only on Drafts. Never synthesize update on Archive. Unknown terms, empty plans, wildcards, unsupported fields and invalid limits fail before persistence. Keep bounded labels, sensitive-data filtering and URL/control-character rejection. Retain optional effort in investigations and minutes.

## Scope and progressive discovery

1. The agent checks every constraint against the proposed plan. If a rule depends on data ownership, a time window or a condition the model cannot enforce, omit the affected work or stop for clarification if no safe subset remains. Never hide a restriction in the objective. No automatic “read everything” fallback.
2. Compile rows once to existing `Target`, `SessionScope` and manifest machinery. Keep exact pairs whenever expansion would change eligibility or discovery is enabled. Preserve target resolution, denial precedence for historical data and `SessionScope.permits` across observations, planning, outcomes and import. Do not infer observed facts from allowed pairs.
3. Start with unknown context. If there is insufficient grounding, ask for one concrete observation on an allowed target. Batch observations and relations in the next ordinary call. Distinguish reports, inferences and unknowns. Feed the shared planner, rank by value and remaining effort, then adapt coverage from recorded outcomes. No mandatory context questionnaire, separate registration or new tool.
4. New components gain no operations. Condition discovery stays explicit and bounded by exclusions. Observations, labels, focus, relations and candidate details never expand rights. A partial projection grants nothing by omission. Read existing scope pages on demand, verify the digest before relying on reconstructed limits. A changed boundary requires a new session.
5. The host and interaction tool must independently permit each action. If either refuses or authorization is uncertain, stop that action. A digest checks consistency. It cannot certify consent. Evidence labels record associations only.

**Residual risk.** Removing the lexical cross-check loses a chance to catch an agent's omitted prohibition. The server cannot detect a rule it never receives. Require paired fictional instruction-to-plan tests and host-denial cases before rollout. Block adoption where execution depends on the lexical detector or where original wording must be audited inside BugAtlas. Keep v2 available there.

## What can shrink

- Replace v3 input `Scope → RoutineTarget → Allow` with one row model. Replace repeated `Restriction.text` and declarations with one optional exclusion object. Drop create-time `context` and duplicate narrative from v3. Keep the environment to separate labs and objective to guide ranking.
- Bypass only the v2 clause detector, stemming, object matching, inferred exclusions and quotation repair on the new path. Keep them isolated for v2 and any legacy consumers. Never remove `assess` globally or simply mark an unchecked v2 payload as assessed.
- Reuse existing resolution, structural checks and response projection. One diagnostic gives a stable code, schema-owned path, safe repair and omitted count. Never echo unknown keys or suggest deleting a veto. For a conflict, narrow the positive row or clarify. Preserve #67 redaction and the 950 B compact diagnostic target including escaped content.
- Keep the append-only offer sidecar, atomic writes, evidence checks, replay keys, revisions, catalog fingerprint and bounded reports. Each protects traceability or consistency. Avoid a second ranker, a generic policy language and a union of both starts in every schema.

## Migration and rollback

Keep `legacy` default and existing `routine` and `full` clients on v2. First test a paired version of server and adapter under explicit opt-in, advertising exactly one contract per server instance through the existing catalog. No extra tool or silent fallback. Keep v2 sessions on their original path, including their original statement, restrictions, inferred denials, manifest and replay keys. Never translate an old session by dropping prose. Resume on a mismatched client must point to the matching version without mutation.

For v3, propose a fixed, versioned planning-only charter marker generated by the server for the existing required charter field. Bind it and canonical scope in the existing digest, keep the objective separate and namespace new request keys by contract. The marker alone is forgeable. Isolate experimental stores (sessions and offers) by version and validate their origin before use. Retain manifest checks and reject cross-version imports. Never invent an operator quotation or backfill old records. Validate create, restart, export, import, reports and old-client refusal before considering shared storage. If safe separation cannot be proved, keep isolated stores and block release.

Rollback switches the adapter, server and store paths together to the preserved v2 set. Finish or export v3 work with the matching build. No in-place rewrite, automatic downgrade or deletion. Keep the installer repair from #66 and test restore with edited Skills. Any retirement of v2 or revision to ADRs 0023/0039/0042 requires a separate decision. Scripted results cannot satisfy ADR 0042 item 4.

## Sequence and acceptance

| Stage | Scope | Required evidence before proceeding |
| --- | --- | --- |
| S1 | Proposal only | Reproduce baseline, identify both P2s, compare equivalent examples, record risks and rollback. No product changes. |
| S2a | [Context compatibility](https://github.com/DouglasScholl/BugAtlas/pull/13#discussion_r4811382117) | Round-trip a checkpoint through CLI and MCP in patch and replacement modes. Accept optional literal `schema_version: "1.0"` as metadata only. Reject version-only, unknown version, null and extra keys without writes. Preserve omission, explicit replacement, Python model behavior, revision and replay. |
| S2b | [Registration capacity](https://github.com/DouglasScholl/BugAtlas/pull/9#discussion_r4756556346) | Test 99 and 100 records with absent, smaller, equal and larger budgets. At 100, zero suggestions needing registration from routine, legacy, fallback or checkpoints. Preserve closure of existing work. Reject a two-new-item batch at 99 atomically and recheck concurrent writes. |
| S3 | Opt-in contract and structural equivalence | All equivalent fixtures yield identical permitted surfaces and denials. Zero scope expansions, mutations on rejection or replay duplicates in negative/retry cases. Five tools, no new dependencies. Pass size targets below. |
| S4 | Progressive flow, adapter and rollback | All migration cases above pass, including tampered digest, stale revision, mixed profiles and missing manifest. Meet ordinary flow targets, report stress separately, retain gaps and evidence after restart. No default change. |

**Why this order.** At the base SHA, `ContextChange` accepts a Python `SessionContext` as replacement but its serialized form fails at `context.schema_version` with `extra_forbidden`. Fix that existing interchange boundary before relying on progressive updates. Routine observations still use their own path. Separately, `sessions/analysis.py` derives `registration_available` from the declared budget, while `sessions/service.py` also enforces the physical 100-row cap. Share a capacity predicate with shortlist and fallback paths before evaluating redesigned recommendations. Keep declared effort advisory for already executed work where currently allowed. The hard cap always applies. Both fixes can ship independently of v3.

## Measurements and proposed targets

At the base SHA the in-memory MCP SDK with temporary stores and [R5 accounting](../../evaluation/phase-r5/budgets.py) returned 117, 2,794, 2,792, 2,782 and 471 B of input schema plus description in table order. Total 8,956 B, output schemas 5,933 B. The historical R5 input total was 8,919 B. The v2 example above opened successfully. Only the v3 JSON size is measurable today.

| Metric | Baseline | Target |
| --- | --- | --- |
| Mandatory named keys, one row, no veto, counting containers once | 10 | 6 |
| Deepest required key path, ignoring array indices | 4 (`scope.targets.allow.operations`) | 2 (`plan.operations`) |
| Compact request above, UTF-8 | 271 B | 164 B (39.5% smaller) |
| Start input plus description / all five | 2,794 / 8,956 B | ≤1,800 / ≤8,000 B |
| First valid start | Selected failures only | 30/30 matched fictional cases accepted first try, including PT/EN, multiple targets and explicit vetoes |
| Invalid or ambiguous scope | Measure paired controls | 30/30 blocked before mutation, including ambiguous intent stopped by the agent. Report agent and server separately. |
| Through first recorded execution | Capture paired v2 baseline before S3 | ≥25% lower median request + delivered text bytes, p95 no higher, ≤4 ordinary calls including catalog, ≥27/30 eligible journeys with evidence |

Use compact JSON with no whitespace and unescaped Unicode. Freeze fixtures, catalog, host, model, Skills, budgets and seeds across both arms except the contract adapter. Count retries, detail, pages and failed calls. Report paired successes separately from failures and runs blocked before MCP. Record calls and bytes to first offer and first outcome, static schemas, instructions, loaded references, domain payload, delivered text, escaped content array and envelope separately. Report provider tokens only if observed. Keep all [context ceilings](../CONTEXT_BUDGETS.md), including ordinary variable averages ≤1.5 calls and ≤3,500 B per executed investigation. Repeat the R5 seven-page stress case (9 calls, 19,287 B request plus text) and report any miss explicitly. Track executed investigations, evidence, coverage and ranked quality on the same fixtures so a shorter empty run cannot win.

R6 remains blocked on real-agent acceptance. R7 remains suspended. Preserve #60 as a separate draft with its original attempts.

## S4 runtime decision · TASK-062

Explicit opt-in continues. Use `also_targets` for identical plans on named
targets. Expanding the one template before canonical validation avoids a
second permission model. Reject mixed templates. A focused read reuses
`scope_offset` with `focus` and retains all global vetoes. Only the full
document hashes to the manifest digest. Keep the full page reader for
verification. The compact handshake identifies the contract, catalog and
loaded source without claiming a checkout revision. See [S4 results](../../evaluation/phase-s4/README.md).
No migration, default change or pilot is implied.

## S4 adapter decision · TASK-063

Share one QA methodology and one version-aware adapter across the two
routine profiles. The selected pair, catalog and start schema must agree.
Keep the explicit rollback path and user edits. A failed managed switch
restores the prior configuration. The default remains legacy. Scripted
evidence is insufficient for practical acceptance or rollout.
