# Contextual heuristic engine

Phase 06 proposes functional investigations from a local catalog and a bounded request. Pattern retrieval returns existing failure descriptions. Heuristic retrieval returns existing reasoning strategies. The engine combines authored rules, selected taxonomy dimensions and caller-supplied context into hypotheses with conditions, prerequisites and traceable sources. The caller decides whether an authorized investigation is appropriate and supplies any actual evidence. [Rule format](../knowledge/rules/README.md)

## Use the engine

```sh
uv sync --locked
uv run --locked bugatlas knowledge rules validate
uv run --locked bugatlas knowledge rules list --category search_filtering
uv run --locked bugatlas knowledge rules get COMB-001
uv run --locked bugatlas hypotheses generate --context examples/hypotheses/dependent.yaml
uv run --locked bugatlas hypotheses generate --context examples/hypotheses/configuration.yaml --detail detailed --format json
```

`hypotheses generate` accepts an existing flat retrieval context or a wrapped hypothesis request. In the wrapped form, `context` uses the Phase 03 query schema. The outer request holds the objective, facts, scope, generation and result limits, prior hypothesis IDs, preferred cost and detail level. CLI options override the corresponding outer fields. The CLI uses the local retrieval cache and rebuilds a missing or invalid index. Use `--root` to select a source catalog and `--index` for a writable cache location. Validation errors return 1 and argument usage errors return 2.

```python
from pathlib import Path

from bugatlas.heuristic_engine import (
    HeuristicEngine,
    evaluate_compatibility,
    normalize_rule_context,
)
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.knowledge.rules import validate_combination_rules
from bugatlas.retrieval import Retrieval

root = Path("knowledge")
retrieval = Retrieval(root, Path(".cache/bugatlas.sqlite3"))
if retrieval.get_index_status().state != "valid":
    retrieval.build_index()

validate_combination_rules(root, retrieval.catalog)
engine = HeuristicEngine(root, retrieval)
rule = engine.get_combination_rule("COMB-001")
rules = engine.list_combination_rules(category="input_validation")
query = HypothesisQuery.model_validate(
    {
        "objective": "Plan a check for an observed dependent category selector",
        "context": {"components": ["form", "dropdown"], "operations": ["update"]},
        "facts": {"feature_dependency": "observed", "editable_record": "specified"},
        "allowed_operations": ["update"],
        "limit": 3,
    }
)
normalized = normalize_rule_context(query, retrieval.catalog.taxonomy)
compatibility = evaluate_compatibility(rule, normalized, "dependent_values")
response = engine.generate_hypotheses(query)
if response.results:
    explanation = engine.explain_hypothesis(response.results[0].id, query)
```

The Python service accepts an existing `Retrieval` instance and its validated catalog. Each engine owns a rule snapshot. Reload the engine or restart MCP after editing rules. Rules do not participate in the existing catalog's FTS index. A rule edit alone does not require rebuilding that index.

## Context and compatibility

Rule components, operations, conditions and domains use the existing taxonomy. The request's `facts` field supplies a small typed set of product or fixture prerequisites, including field dependencies, an editable record, a documented rule, a durable read, comparable views and approved controlled fixtures. These facts provide evidence for applicability, while condition variants describe what to investigate. A labeled condition can be `observed`, `specified` or `inferred` through the inner `origins` mapping. An absent variant condition is `proposed` in provenance. Each fact can additionally be `unknown`, `unsupported` or `prohibited`. Plain structured facets default to `specified`. State and workflow markers are normalized short labels suitable for provenance. Use aliases for any record entity.

Compatibility is evaluated in order:

1. Reject conditions outside the authored variants. Intersect required values and the proposed condition with the caller's explicit exclusions and optional allowlists. A supplied empty allowlist authorizes no values for that dimension. A prohibited prerequisite also yields `out_of_scope`.
2. A required fact marked unsupported or a satisfied authored prohibited conjunction yields `incompatible`. All entries in a conjunction must be supplied as observed or specified, except the proposed condition can satisfy its own condition term. A conjunction that depends on inference is flagged for verification.
3. A missing required component or operation yields `insufficient_context`. Missing prerequisites, inferred requirements or a plausibly prohibited conjunction yield `conditional`.
4. Supplied required signals otherwise yield `compatible`. Compatibility describes the request. The agent independently confirms product facts, applicable oracle and actual user authorization.

An explicitly supplied domain that conflicts with a rule's required domain is `incompatible`.
`compatible` means ready for agent review of the oracle and scope; `conditional` means
check the listed prerequisites; `insufficient_context` means establish the missing core
feature or operation before investigating the specific interaction. These statuses do not
prove a business rule or defect. Missing context can still yield a useful discovery lead.

Observed capabilities and permission are distinct inputs. Use `context.excluded_components` and `context.excluded_operations`, plus the outer `excluded_conditions` and `allowed_components`, `allowed_operations` and `allowed_conditions`. Exclusions take precedence. The response includes applied scope, missing context, and at most 12 rejected combinations with reasons.

Application descriptions, observations and free-text constraints are excluded from generation ranking and composition. The explicit objective and retrieval text are tokenized for non-executable local lookup. Only whitelisted canonical testing labels interpolate into statements. State and workflow markers that pass the short label check are returned as supplied provenance. Provide sanitized context rather than sensitive identifiers.

## Bounded generation and ranking

The engine scans active rules for an overlapping component. If no components were supplied, an overlapping operation can anchor a candidate. Explicitly excluded anchors can still yield diagnostic rejections. Ignore unanchored rules, so a text-only request returns a request for more context. Sort eligible rules by whether any variant fits declared scope, required-anchor coverage, category preference and rule ID. Sort each rule's variants by scope, observed or supplied condition membership, and canonical name. Examine the first variant per rule before earlier rules can take a second turn. Variant selection takes at most four passes. The catalog supports up to 2,048 rules and four variants each.

Only accepted candidates consult two compact retrieval lists scored by the existing pattern and heuristic rankers, up to 20 matches of each. The best matched source in each list makes a bounded contribution. The scores use a 0–100 relevance scale.

| Signal | Points |
| --- | --- |
| Required component and operation coverage | 40 times the matched fraction, with observed or specified values weighted 1, inferred values 0.5, and missing values 0 |
| Compatibility | 20 compatible, 12 conditional, 4 insufficient context |
| Pattern and heuristic | 14 and 10 times the respective largest explicitly linked retrieval scores divided by 100 |
| Relationship or testing condition | 6 for a supplied dependency, comparable views or supported configuration, otherwise 3 for a supplied applicable condition or domain |
| Category preference | 4 for a preferred category |
| Oracle readiness | 6 for a supplied documented rule or durable read |

Round contributions and relevance to four decimals. Priority is relevance minus 18 for an investigated ID, minus a cost preference distance of 4 points per low, medium or high step, and minus 6 for each missing authored prerequisite up to 24. A mismatch involving unknown cost uses 4. Priority floors at zero. Sort by descending priority, descending relevance, rule ID and hypothesis ID. Potential business impact and the rule's planning cost remain separate fields. Relevance expresses context fit. No evidence confidence is assigned.

The detailed result lists those prerequisites; an `insufficient_context` result says context
discovery comes first. A proposed condition is marked as proposed and never presented as an
observed feature. Explicit domain conflicts and prohibited facts are rejected before ranking.

Deduplicate by a SHA-256 fingerprint truncated to 24 hex digits, using the failure mechanism, sorted required components and operations, proposed condition, normalized entity alias, and normalized state or workflow labels. Aliases and context ordering do not change these keys. Keep the highest-ranked instance of structurally equivalent candidates. Distinct conditions and mechanisms survive. Equivalent prose with different authored mechanism identifiers requires editorial review.

Keep the generated shortlist within `max_generated`. Optional diversification preserves the first ranked item, then subtracts the largest overlap with any selected item. Overlap adds 3 for the same category, 3 for the same mechanism, 2 for the same condition, and 1 each for overlapping components, operations, heuristics or cost. Use the strict rank tie-break for adjusted ties. A single preferred category or `diversify: false` keeps strict rank. Cost is an authored estimate of effort, not measured time.

Defaults are 60 examined, 30 generated and 5 returned. Python and CLI ceilings are 200, 100 and 50 respectively. MCP also applies its configured maximum of at most 20 returned and its existing input size ceiling. Responses cap the combined serialized hypothesis records at 192 KiB, independently of metadata and the bounded rejection sample. The engine reports examined, accepted, rejected, duplicates, generated and returned counts and the applicable limits. The index is reused. No covering array or exhaustive combination guarantee is implemented.

## Observation-driven planner

Phase 09.4.6.3 composes this unchanged catalog generator with cited relationship and
invariant-derived candidates. Use the reusable [invariant and hypothesis planner](HYPOTHESIS_PLANNER.md)
when session observations should inform a bounded experiment list. It retains catalog
hypothesis IDs and results while adding evidence references, oracle provenance, uncertainty,
variation plans and authorization constraints. A session helper reads the charter, scope and
observation records at one revision and intersects the query with that scope. No public MCP
tools were added in this phase.

## Progressive disclosure and MCP

Compact hypotheses expose IDs, statement, applicability, concise rationale, dimensions, cost, scores and linked source IDs. Detailed results add the compatibility signals and missing prerequisites, oracle, expected evidence, investigation, risk, alternatives, safety and ranking contributions. Use the existing detail tools for complete pattern and heuristic entries. Three new read-only MCP tools are available with the source rule catalog. [MCP tool contracts](MCP.md#contextual-hypothesis-tools)

Pass the original request and catalog revision to explain a returned ID. An ID alone cannot reconstruct a hypothesis. An explain call does not persist context or imply that the investigation was executed. The four relevant Agent Skills use generation for unresolved cross-feature questions. They retain earlier catalog or methodology paths when the new tools are unavailable. [Agent tool selection](../skills/bug-discovery/references/bugatlas-mcp.md)

## Executed examples

The supplied contexts use fictional fixtures. The CLI actually generated the recorded plans. No target application interactions were used.

| Input | What the result demonstrates |
| --- | --- |
| [Dependent choice](../examples/hypotheses/dependent.yaml) | COMB-001 composes an edit and a dependent choice using an observed relationship and specified editable fixture. The detail links INPUT-002, DATA-001, HEUR-010 and HEUR-005 and includes a product-contract oracle. |
| [Configuration and existing records](../examples/hypotheses/configuration.yaml) | COMB-002 is conditional when the policy is unknown and asks which historical or current configuration applies. The oracle requires verifying which configuration version governs the record. |
| [Filter and update](../examples/hypotheses/filter-update.yaml) | COMB-003 proposes comparing membership after changing a field, with a documented refresh window as an alternative to immediate consistency. |
| [Incomplete form context](../examples/hypotheses/incomplete.yaml) | Candidate statements are plans. Missing operations and dependency facts appear explicitly, and an unseen condition has proposed provenance. |
| Dependent choice with `--exclude-condition dependent_values` | COMB-001 is rejected as out of scope even though the condition was in the positive and allowed lists. |

[Actual CLI records with full provenance, statistics and rejection](../evaluation/hypotheses/examples.json)

## Methodology sources

- Exploratory charters, error guessing and risk-based testing inform the choice of failure mechanisms, evidence and budget. Rule matches suggest questions. Relevance, impact, and allowed action remain separate. [Exploratory Testing Explained](https://www.satisfice.com/download/exploratory-testing-explained) · [Session-Based Test Management](https://www.satisfice.com/download/session-based-test-management) · [ISTQB CTFL](https://www.istqb.org/certifications/certified-tester-foundation-level-ctfl-v4-0/)
- Decision tables inform explicit required and prohibited conjunctions. Boundary value analysis and state transition testing inform conditions and oracles for date limits, time, ordering, and lifecycle decisions. The engine consumes compact state and workflow labels. A formal application model, state graph traversal and coverage analysis are outside this implementation. [ISTQB CTFL](https://www.istqb.org/certifications/certified-tester-foundation-level-ctfl-v4-0/) · [ISTQB Model-Based Tester](https://www.istqb.org/certifications/certified-tester-model-based-tester-ct-mbt/)
- Combinatorial and pairwise testing inform compact authored combinations and explicit constraints. The engine evaluates a bounded set of authored variants by conjunction and scope, with neither t-way coverage measurement nor a general constraint solver. [NIST SP 800-142](https://csrc.nist.gov/pubs/sp/800/142/final)
- Metamorphic testing informs comparing equivalent operations and checking preserved or predictably changed values. Oracle research informs the distinction between an observable result and the product-specific rule for judging it. [Metamorphic testing survey](https://eprints.whiterose.ac.uk/id/eprint/110335/) · [Oracle problem survey](https://doi.org/10.1109/TSE.2014.2372785)

Evaluation uses author-labeled controlled fixtures. Independent semantic review, usefulness, oracle quality in real products and defect-discovery effectiveness remain open. [Evaluation results and limits](../evaluation/hypotheses/README.md)
