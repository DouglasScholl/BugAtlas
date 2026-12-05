# Phase 09.4.3 — Exploratory intelligence refinement

## Scope and evidence

This phase investigates the generic pilot symptoms using fictional application
contexts and the existing local catalog. It does not establish that BugAtlas
outperforms a baseline agent or that it finds more real defects. No Almost Works
source, solution, or ground truth was accessed. The original pilot's raw rejected
requests and per-call context were unavailable, so exact causes for that run remain
unverified.

The reproducible before/after comparison is in
[`evaluation/intelligence/baseline.json`](../evaluation/intelligence/baseline.json)
and [`report.json`](../evaluation/intelligence/report.json). The frozen existing
retrieval reports are [`refinement-baseline.json`](../evaluation/retrieval-refinement-baseline.json)
and [`retrieval-refinement.json`](../evaluation/retrieval-refinement.json); the
existing hypothesis reports are [`refinement-baseline.json`](../evaluation/hypotheses/refinement-baseline.json)
and [`refinement-report.json`](../evaluation/hypotheses/refinement-report.json).
Fixtures and label policy are in [`cases.json`](../evaluation/intelligence/cases.json).
MCP workflow raw measurements are in [`mcp-workflow-baseline.json`](../evaluation/mcp-workflow-baseline.json)
and the revised [SDK transcript](../evaluation/mcp-stdio.json).
The baseline was run from Phase 09.4.2 commit `3029dd6` with its original taxonomy;
the revised version uses the updated taxonomy. Both used the same eight fictional
cases and relevance labels. No patterns or combination rules were added. The cases
cover storefront, helpdesk, CRM, inventory, administration, scheduling, CRUD, and
incomplete storefront context. Development labels are separate from held-out labels.
All labels are author judgments, not independent human review.

## Verified causes and changes

| Finding | Evidence and change |
| --- | --- |
| Common observed phrases were not consistently mapped to canonical facets, and hypothesis scope allowlists rejected new canonical facet values. | The Phase 09.4.2 storefront reproduced warnings for phrases such as “shopping cart”, “product catalog”, and “place order”. Three baseline hypothesis inputs failed with `Unknown scope value in components` when the new fixture used `shopping_cart` or `settings_page`. Aliases now normalize common phrases; two shared component concepts (`shopping_cart`, `settings_page`) are added to both source and packaged taxonomy. Ambiguous phrases remain free text with diagnostics and suggestions. |
| Unsupported positive facets could be lost to ranking and diagnostics were hard to act on. | Unsupported values now remain lexical terms, produce bounded concise diagnostics, and get a canonical suggestion only when confidence is high. Invalid structured scope remains distinct from unsupported descriptive terminology. |
| Ranking could give a weak domain match or broad lexical/risk signal too much influence. | Query-side normalization keeps unsupported values in denominators, explicit component/operation/domain conflicts are marked incompatible and heavily penalized, generic-web patterns are universal, and domain weight is smaller than component/operation/condition/lexical evidence. Exclusions remain controlling. |
| Hypothesis generation could return conditional leads without a clear discovery-first next step. | Missing prerequisites now carry a bounded penalty and the explanation names context discovery as the first action. The engine does not infer billing workflows from a storefront domain; unknown prerequisites remain explicit. |
| Skills did not consistently direct agents from happy-path checks to grounded deeper investigations. | All six skills now use a concise five-level investigation model and context/evidence discipline. The detailed guidance covers persistence, feature relationships, invariants, time and recovery without requiring every level. Workflow references advise adapting after each observation and stopping without a minimum defect count. |
| MCP discovery/retrieval/generation transitions were not as clear as they could be. | Existing tool descriptions now distinguish brief retrieval, optional detail, grounded generation and explanation. A measured three-call pattern avoids the six-call exploratory sequence in the demo; session clients can use checkpoint summaries rather than repeating unchanged retrieval. |

These are causes in BugAtlas's generic pipeline reproduced from fictional inputs.
They are not proof of the exact sequence in the original pilot.

## Ranking and applicability

Pattern relevance now uses fixed query evidence weights: component 25, operation 25,
condition 15, lexical 15, domain 5, risk 5. Candidate values are compared against
all supplied query values, so a candidate cannot improve its score by omitting a
dimension. Explicit incompatibility receives −70; applicable +3; potentially
applicable −2; insufficient context −8; previously investigated −8; category and
tag matches +1 each. The final score is clipped to 0–100 and ties remain ID-stable.
The status and explanation expose the strongest contextual signals. Generic-web
patterns can apply across application domains; specific domain patterns need a
compatible declared context.

| Example, fictional storefront | Before | After |
| --- | --- | --- |
| `INT-DEV-001`: product catalog, search box, checkout form; search/filter/order | Eight normalization warnings; top five: `RULE-008`, `STATE-009`, `DATA-008`, `DATA-004`, `DATA-011`. | No normalization warnings; top five: `SEARCH-004`, `SEARCH-007`, `STATE-009`, `SEARCH-006`, `SEARCH-002`. |
| `INT-HOLD-006`: storefront with billing explicitly outside context; “refund console” added as an unknown facet | Nine warnings, including checkout/catalog/cart and billing terminology; top five included `RULE-003`, `SEARCH-007`, `RULE-001`, `RULE-002`, `STATE-009`. | Only `refund console` is reported as unsupported and preserved for lexical lookup; top five are `SEARCH-006`, `SEARCH-007`, `RULE-003`, `STATE-003`, `RULE-002`. No billing hypothesis is generated. |
| Top-five held-out results across eight new fictional cases | P@5 .10, recall@5 .278, MRR .139, nDCG@5 .172; applicability precision .80. | P@5 .133, recall@5 .556, MRR .297, nDCG@5 .348; applicability precision 1.00. |

The fixture-level values are author-labeled and small. On the existing 24-case
held-out retrieval set, hybrid P@5 stayed .175 and recall stayed .875; MRR moved
.637→.646 and nDCG .696→.704. Development hybrid P@5/recall/MRR/nDCG moved
.183/.917/.667/.730 to .167/.833/.639/.688. This development regression is
recorded rather than hidden. It calls for further independent review and tuning;
the new weights are not a universal relevance guarantee.

## Hypothesis selection

The hypothesis service remains bounded and deterministic, with the existing 32
rules. This phase changes prerequisite disclosure and grounding; it adds no rules
or LLM. Generation limits and scope constraints remain in force. Missing core
components/operations are discovery work; missing feature facts produce conditional
leads with explicit prerequisites. The objective may guide lexical retrieval but
does not create observed capabilities. Explicit exclusions are preserved.

The new fixture suite returned the same 4 development and 16 held-out hypotheses before
and after this change. It found no duplicate proposals or exclusion violations in either
version. The direct fixture evidence therefore does not show a count or diversity gain in
hypothesis generation; this phase improves prerequisites and agent guidance, with semantic
quality still awaiting independent review.

Example from the fictional storefront and helpdesk contexts:

- Before: an incomplete storefront phrase using `shopping_cart` could be rejected as
  `Unknown scope value in components`; the request could not reach generation.
- After: the same scope is accepted. The incomplete storefront case returns no
  unsupported billing hypothesis; it ends with zero proposals where its needed anchors
  are absent. Where the engine returns a conditional
  lead (the fictional helpdesk case has `facts.approved_second_session` missing), the
  result lists that prerequisite instead of treating it as observed. The agent can
  verify it before investigating the specific interaction.
- In the billing-excluded fixture, the storefront domain alone produces no billing
  hypothesis. Unknown billing functionality is not promoted to an application fact.

On the existing authored 30-case held-out hypothesis suite, the contextual engine
still returned 131 proposals with 1.0 compatibility precision and zero explicit
scope violations. Median compact bytes rose from 5,312.5 to 5,358; median local
latency changed from 11.782 to 11.553 ms in these runs. The output-size increase is
recorded as a regression, not a token cost. Author proxy
labels and structural checks are not independent semantic judgments.

## Taxonomy behavior

Existing canonical dimensions are reused for cart, catalog, search/filter, checkout,
orders, inventory, forms, records, workflows and dashboards. Two common reusable
components (`shopping_cart`, `settings_page`) were added because these represent
distinct observed interface surfaces. Aliases include terms such as `basket`,
`product_list`, `search_box`, `checkout_form`, `place_order`, `create_record`, and
`admin_settings`. Ambiguous “add to cart” is not silently assigned an operation.
Unsupported positive values are retained as lexical context and diagnostics contain
the unknown value plus a confident suggestion when one exists. Unsupported negative
scope remains a validation error because exclusions define a safety boundary.

## MCP workflow and measured sizes

Recommended selection flow:

1. Use one brief context/retrieval call with observed features, objective, exclusions,
   and unknowns. Supply incremental facts as they become known.
2. Read full knowledge only for a promising returned ID.
3. Generate a bounded hypothesis from observed or specified anchors and explicit
   prerequisites.
4. Explain only when the source or compatibility reason is unclear.
5. After an investigation, record the evidence/outcome and checkpoint the session.
6. Re-query only if observations changed context, exclusions, history, or remaining
   uncertainty. Reuse the checkpoint and prior scenario IDs otherwise.

`scripts/demo-mcp.py --smoke` measured six calls / 12,390 JSON response bytes for
the exploratory path and three calls / 8,454 bytes for the recommended path after
changes. The Phase 09.4.2 baseline values were six / 12,361 and three / 8,437.
The slightly larger outputs are a small regression; reduced calls result from the
workflow choice, not shorter individual payloads. MCP tool discovery was 124,066
bytes after, versus 123,146 before. These counts use serialized JSON byte length,
not a tokenizer, and neither measures actual token use nor autonomous-agent call
behavior. Browser interaction cost estimates (`low` 1, `medium` 3, `high` 6) are
planning signals only; BugAtlas does not observe independent Playwright activity.

## Investigation depth and budget

Skills describe five planning levels: isolated function; boundaries/persistence;
feature interactions; documented invariants/equivalent operations; temporal,
interrupted and recovery behavior. The agent chooses levels supported by context,
oracle, authorization and time. Once a basic path works, select a small number of
meaningful deeper hypotheses, estimate interaction effort, reserve time for focused
validation/reporting, and adapt after evidence. There is no universal budget split
or minimum number of bugs. A suspicious signal calls for focused confirmation, not
an immediate defect claim.

## Evaluation, regressions, and limits

The reproducible reports include precision@5, recall@5, MRR, nDCG@5, applicability,
exclusions, duplicate hypotheses, prerequisites, serialized bytes and local latency.
The 44-case existing evaluation also records hypothesis compatibility, scope,
mechanism diversity and output size. Results are measured by scripts; relevance and
mechanism labels are deterministic fixture inputs but judgments authored by this
project. Human semantic review remains pending. Latency is single-run local evidence.
No actual browser executions, model behavior, independent baseline agent, or real
bug detection was measured. Fixture assertions about grounding are structural proxies
and can miss semantic unsupported assumptions.

Observed regressions: the existing retrieval development metrics declined slightly;
the existing hypothesis suite's median compact output bytes increased slightly;
the MCP recommended response flow grew 17 bytes and tool discovery grew 920 bytes.
Held-out existing retrieval metrics were flat to slightly higher, and the new
fictional held-out suite improved on its authored labels. Keep these tradeoffs visible
and request independent review before treating the result as calibrated quality.

Remaining limitations include catalog semantic review, small hand-authored fixture
sets, no independent label review, no real agent trials, no direct browser-cost
measurements, limited business-rule modeling, and no assurance that lexical/alias
coverage captures every application's terminology.
