# Context budgets (R2 section 7)

These are the authoritative R2 section 7 criteria for the routine profile and its Skills, as
supplied by the maintainer during R5 (the original R2 document is not in the repository, so this
page is their canonical copy). Decisions are in
[ADR 0042](decisions/0042-methodology-skill-and-routine-adapter.md); measurements are in
[evaluation/phase-r5](../evaluation/phase-r5/README.md); the contract is
[ROUTINE_MCP_CONTRACT.md](ROUTINE_MCP_CONTRACT.md).

## Limits

All limits are UTF-8 bytes of compact JSON unless stated. Tokens are not a unit here.

| Area | Limit |
| --- | --- |
| Five tools, input schemas plus descriptions (R3/R4 accounting) | total ≤ 9,000; each tool ≤ 2,900 (2,800 before TASK-068); `get_catalog_info` ≤ 300 |
| Output schemas | ≤ 6,400 (6,000 before TASK-068; see [ADR 0045](decisions/0045-product-recovery-tolerant-contract-and-domain-knowledge.md)) |
| Server instructions | ≤ 600 |
| `qa-exploration` `SKILL.md` | ≤ 6,000 |
| `bugatlas-routine` `SKILL.md` | ≤ 3,000 |
| Both `SKILL.md` combined | ≤ 9,000 |
| Each on-demand reference | ≤ 8,000 (and any stricter limit proven by R2 is kept; none other is known) |
| Shortlist response | ≤ 2,500; default size 3, maximum 5 |
| One candidate | ≤ 450 |
| `explore_next` detail | ≤ 3,500 |
| `start_exploration` | ≤ 1,500, or ≤ 3,500 with a shortlist |
| `record_outcomes` | ≤ 700 + 250 per item after the first |
| `finish_exploration` | ≤ 4,000; lists ≤ 10 items with total counts kept |
| Advanced checkpoint | ≤ 8,000 |
| Advanced report | paginated |
| Error | ≤ 1,200, including a corrected example |
| Fixed overhead (start, finish, optional catalog) | ≤ 3 calls and ≤ 8,000 B |
| Variable overhead | on average ≤ 1.5 calls and ≤ 3,500 B of requests plus responses per executed investigation |

Accounting: schema size is the compact JSON of each `inputSchema` plus the raw UTF-8 description
(R3/R4). The whole `tools/list` JSON is a separate figure (15,755 B, SHA-256
`fb5f262c…a9054`; it was 15,293 B at `e69fbd8` and grew by the optional `scope_offset` argument
and the optional output fields).

## Response dimensions

A response is reported in separate columns that are never treated as equivalent:

| Column | What it is |
| --- | --- |
| domain | compact JSON of `structuredContent`; the full payload |
| delivered text | the text block the agent receives as fallback (a projection, see below) |
| content array | compact JSON of `result.content` (blocks, with JSON string escaping) |
| content array, wire | the same array without null members |
| envelope | the whole SDK `CallToolResult`; framing, repeats the payload twice, not a budget dimension |

Every response limit is checked against **delivered text and content array separately**, and the
test fails if either exceeds it. Domain and envelope are reported only. Calls counted in the
overhead limits use request plus delivered text, and request plus content array, separately.

## Delivered text projection

For the five routine tools in the `routine` and `full` profiles, the delivered text is compact
JSON of `structuredContent` with these members left out. `structuredContent` is never changed.

- Members whose value is `null`. Absent and `null` mean the same in this contract.
- `replayed` and `over_budget` when `false`. They are present, as `true`, whenever they apply.
- `note` of `record_outcomes`: a constant. Its content is in the server instructions
  (evidence status is label association; BugAtlas never opens or inspects artifacts), and the
  structured payload still carries it.
- `follows` of a follow-up candidate when it equals the enclosing outcome's `candidate`.

Evidence status, IDs, attempts, counts, gaps and authorization fields are never left out. Other
tools in `full` only lose the SDK's `indent=2`. The `legacy` profile keeps the SDK text exactly.
Validation errors list at most as many diagnostics as fit in 1,100 B, keep the first one, and
report `details_truncated: true` with `details_omitted` (the number left out).

## Results (Windows, CPython 3.12, MCP Python SDK in process, fictional data)

Same fixture (the documented representative flow), before (`e69fbd8`) and after, per call:

| Call | domain | delivered text | content array | envelope |
| --- | --- | --- | --- | --- |
| `start_exploration` | 647 → 647 | 837 → 617 | 989 → 731 | 1,697 → 1,439 |
| `explore_next` observe | 608 → 608 | 804 → 522 | 969 → 640 | 1,638 → 1,309 |
| `explore_next` detail | 1,363 → 1,363 | 1,589 → 1,285 | 1,770 → 1,415 | 3,194 → 2,839 |
| `record_outcomes` 2 items, 1 follow-up | 997 → 910 | 1,258 → 656 | **1,445 → 782** | 2,503 → 1,753 |
| `record_outcomes` 1 item | 413 → 362 | 511 → 179 | 625 → 259 | 1,099 → 682 |
| `finish_exploration` | 787 → 787 | 962 → 771 | 1,120 → 893 | 1,968 → 1,741 |

The 1,445 B figure is the content array of the two-item `record_outcomes` response before R5.
Its text was 1,258 B and its domain payload 997 B. Their ceiling is 950 B. The text was
indented JSON (the SDK default) and repeated a constant evidence note and a 47-character
follow-up title prefix. After R5 the same fixture is 910 / 656 / 782 B, so every agent-facing
surface is below 950 B; the envelope (1,753 B) is not a budget surface. A single outcome with a
finding and a follow-up is 698 / 575 / 689 B (domain / text / content array) against 700. The
domain payload was 760 B, then 710 B after the structured payload dropped its `null` members, and
698 B after the constant evidence note became "Label only; BugAtlas did not open or inspect
artifacts." (the server instructions keep the full statement). The margin is 2 B.

Other measured cases (delivered text / content array): `explore_next` that saves 15 keyed
observations (with a one-item shortlist) 1,146 / 1,320, default shortlist (3) 1,039 / 1,195 and
limit-5 shortlist (five genuine candidates of 293–316 B, limit 450) 1,650 / 1,858 (limit 2,500); candidate 321 (450);
`start_exploration` for three targets 1,072 / 1,210 (1,500; this tool returns no shortlist);
batches of 1, 3, 5 and 10 outcomes 145 / 221, 369 / 473, 605 / 737 and 1,196 / 1,400 (limits
700, 1,200, 1,700 and 2,950); `finish_exploration` after 12 suspected defects 2,697 / 2,977 with
10 listed items and the totals ("12 suspected", "12 findings") in `report`; validation error with
10 invalid items 814 / 950, authorization error 430 / 518, unknown candidate 384 / 476 and
incomplete start 561 / 689 (limit 1,200; each carries a corrected `example`; for `candidate_unknown` and `authorization_ambiguous_target` it names the field to set and how to obtain the real value, never an ID or label to copy); advanced checkpoint
on the three-target, 20-investigation session 7,034 / 7,664 (limit 8,000; 5,433 / 5,963 on the
small one). Fixed overhead is 3 calls and 2,722 B
(3,106 B by content array). Variable overhead is 1.33 calls and 1,367 B (1,519 B) per
investigation in the representative flow and 0.45 calls and 922 B (987 B) in the extreme flow.
Static: inputs plus descriptions 8,919 B of 9,000 (`start_exploration` 2,757, `explore_next` 2,792
of 2,800, `record_outcomes` 2,782, `finish_exploration` 471, `get_catalog_info` 117; it was 8,821 B
before `scope_offset`), output schemas 5,933 B of 6,000 (5,569 B before), instructions 537 B of
600, `SKILL.md` 3,813 + 2,595 = 6,408 B, largest reference 5,330 B of 8,000.

## Advanced checkpoint (`full` profile only)

`get_session_checkpoint` in `full` is bounded to 8,000 B by `bugatlas.checkpoint_budget`.
`legacy` is untouched (no bound, SDK `indent=2` text). The decision uses the **final**
representation, including the `omitted`, `more` and `truncated` metadata it adds, and takes the
largest of three surfaces: the structured payload, the delivered text (without `null` members) and
the JSON-escaped text block of the content array. Escaping of accented or quoted text is therefore
counted, not estimated.

Whole list items are removed in a fixed order (recommendations, completed, gaps, findings, active)
until it fits. `scope`, `authorization_manifest` and `session` are never touched, and `truncated`
is set. `omitted` gives, for each list, the number removed and up to 12 of their IDs; `more` points
to `generate_session_report` (`detail`, `limit`, `offset` paginate investigations and findings),
`suggest_next_investigation` (recommendations) and `get_exploration_coverage` (every opportunity;
not paginated). The delivered text carries `omitted`, `more` and `truncated` too.

Scope projection: eight accepted targets with long labels and 16 conditions each make `scope`
alone 14,088 B, so the checkpoint was 16,978 B even with every list emptied. When the lists are
exhausted and it still does not fit, the checkpoint shows fewer targets (at least one), each
complete (its pairs, conditions and restrictions), keeps the scope-level exclusions, restrictions
and environment, and adds `scope_projection` (`complete: false`, `targets_total`,
`targets_shown`, `omitted_targets` with ID and label, and a note that omitted targets are neither
allowed nor denied by that view). `authorization_manifest.digest` is untouched and covers the full
scope. The full scope is read with `generate_session_report` (`checkpoint.scope`), which is not
bounded; a test reads it through the SDK and checks that shown and omitted targets partition the
real ones. Result on the three eight-target sessions: 6,930 / 6,384 / 6,112 B of delivered text
and 7,708 / 7,264 / 6,640 B of content array. If one target alone exceeds the ceiling the result
stays over it and says so; this is not a universal limit.

Exact-pair sessions (R3 defect, also at `e69fbd8`): the `full` output schema now declares
`allowed_pairs`, so `get_session_checkpoint` succeeds. Authorization checks were not changed, and
an unknown session is still rejected. The grant is read from `scope.targets[].allowed_pairs`
(for the documented Invoices fixture exactly `data_table` read, filter and `form` create, update,
with no cross product); the checkpoint also lists `components` and `operations` per target for
discovery, which are not the grant. The `legacy` profile still fails on the same session
(`Additional properties are not allowed ('allowed_pairs' was unexpected)`). That contract was not
changed in R5 and the failure is recorded here as a pre-existing defect for the gate decision.

## Optional read-only scope pages (`explore_next` with `scope_offset`)

This is a statement of what was verified: the static ceilings and the per-response ceilings pass on
the tested cases and the ordinary-flow averages pass; the optional-query stress case below exceeds
the average limits and is reported as observed.

The complete start authorization is returned when it fits (1,500 B, or 3,500 B with a
shortlist) on the structured payload, the delivered text and the content array. Otherwise
`authorization` is an explicitly partial summary: `partial: true`, the digest, `counts`
(`targets`, `listed`, `pairs`, `conditions`, `exclusions`) and a short guide, with `allowed`,
the excluded lists, `discovery` and `restrictions` absent (an empty list would read as "none"),
and `targets` listing as many label-to-ID references as fit. What is not listed is neither
permitted nor denied. The saved scope is untouched and every authorization check is unchanged.

`explore_next` with `scope_offset` (and only `session_id`) pages the exact saved document, the
one the authorization digest covers: `{"charter": ..., "scope": ...}`, hashed as sha256 of its
canonical JSON (sorted keys, no spaces, a `false` `discover_conditions` left out; see
`sessions.models.authorization_digest`). It is read-only (no revision, offer, investigation,
ranking or budget change; telemetry may record the call), optional, never needed to continue, and
fixed for the session (no operation changes the charter or scope, so a repeat returns the same
items, digest and `at`/`of`). A page has `digest`, `at`, `of`, `items` and `next` (absent on the
last page). An item is `{"p": path, "v": value}`: a scalar sets `p`; a list or a string is
appended to what `p` holds, and `"v": null` is kept on both channels (the only place where a
null member is not left out); lists are split in chunks of at most 500 B and long strings in pieces,
so one long label, condition or statement fits a page. Pages stay under 3,500 B on delivered text
and content array. Invalid or incompatible requests are rejected without any state change
(`scope_read_exclusive`, `scope_offset_out_of_range`, schema errors).

Measured (`evaluation/phase-r5/budgets.py`), delivered text / content array:

| Eight accepted targets | full start | start now | pages | page max |
| --- | --- | --- | --- | --- |
| identical grants | 1,635 / 1,833 | 873 / 1,005 (partial) | 2 | 2,845 / 3,311 |
| exact pairs | 2,003 / 2,233 | 873 / 1,005 (partial) | 3 | 2,791 / 3,301 |
| long labels, 16 conditions each | 3,155 / 3,385 | 1,288 / 1,412 (partial) | 7 | 2,985 / 3,293 |

Every case is rebuilt from its pages and compared field by field with the persisted document, and
the rebuilt document hashes to the stored digest (also for a scope of 100-character labels and
conditions and a 1,990-character statement full of accents, quotes and backslashes).

Optional-query overhead, long-label session (all seven pages counted, nothing hidden):

| | calls | request | delivered text | content array | structured | envelope |
| --- | --- | --- | --- | --- | --- | --- |
| all pages | 7 | 496 | 17,761 | 19,819 | 17,880 | 38,126 |

- Isolated reconstruction executes zero investigations, so there is no per-investigation
  average (denominator zero); the totals above are the cost.
- The same session then executes one investigation (observe, record). All seven pages are in
  the numerator: 9 variable calls and 19,287 B (request plus text; 21,533 B by content array) for
  one investigation, against 1.5 calls and 3,500 B. That exceeds the average. It is the worst
  case, reported as observed; the pages are optional and the ordinary flows stay at 1.33 calls
  and 1,367 B (representative) and 0.45 calls and 922 B (extreme), and 3 fixed calls.

## Not met and not measured

- **Advanced report**: paginated with `limit`, `offset` and `has_more`, verified over three pages
  with no repeated investigation. Each page repeats the checkpoint, so a page is 17–31 KB at limit
  5. R2 gives no number for it.
- **Mandatory data above the checkpoint ceiling**: see "Limit" above.
- **Tokens**: not observed; none is reported.

## Reproduce

```sh
uv run python evaluation/phase-r5/budgets.py evaluation/phase-r5/budgets.json
uv run pytest tests/integration/test_routine_budgets.py tests/integration/test_routine_skill_contracts.py
```

## S4 measurements

See the [three-arm comparison](../evaluation/phase-s4/README.md) for the
opt-in v3 catalog, start, Skills and focused pages. The existing ceilings
still apply. The seven-page stress and the single-result focused journey
exceed average overhead limits.

## TASK-068 revision

Measured on this branch: routine-2 inputs 8,941 B (8,961 before), `record_outcomes` 2,836,
outputs 6,284 B (5,989 before); routine-3 inputs 8,052 B, start 1,973 B, outputs 5,825 B.
The added bytes are `notes`, `saved.skipped`, `context`, `explored` and the `variations`
hint. In the scripted journeys each removed rejection saved one call and its retry
(see [evaluation](../evaluation/product-recovery/README.md)); bytes are not tokens.


## TASK-074 revision

Default routine-3 inputs 8,165 B (8,171 before; start 1,967 B), outputs 5,825 B, unchanged
tools. Opt-in `--area-survey --coverage-memory`: six tools, inputs 11,491 B (`survey_areas`
2,806 B, `finish_exploration` 977 B, `get_catalog_info` 106 B), outputs 6,854 B. The opt-in
ceilings are 2,900 B per tool, 11,600 B in total and 7,000 B of outputs
(`test_opt_in_area_survey_cost_and_default_unchanged`). A three-option survey answer is
about 2.7 to 3.3 KB. See [ADR 0051](decisions/0051-area-choice-before-the-plan.md).
