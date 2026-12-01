# Knowledge schemas

The [Pydantic models](../../src/bugatlas/knowledge/models.py) define schema `"1.0"` and expose JSON Schema through each model's `model_json_schema()`. Keep schema versions quoted in YAML. Each entry and the taxonomy also has a numeric `major.minor.patch` knowledge version for content changes. Unknown fields and unsupported schema versions fail validation.

## Defect pattern

| Field | Meaning |
| --- | --- |
| `id`, `name`, `schema_version`, `knowledge_version`, `status`, `review_status` | Stable identity, short human name, schema and content versions, lifecycle and human QA status. |
| `category`, `secondary_categories` | Exactly one primary taxonomy key and optional additional keys. |
| `description`, `failure_mechanism`, `impact` | Symptom in brief, plausible cause and potential user or system consequence. |
| `risk.default`, `risk.rationale` | Default triage priority and reasoning. Values are `low`, `medium`, `high` and `critical`. Assess actual severity from the application's impact, exposure, scope and safeguards. |
| `applicability.applies_when`, `applicability.does_not_apply_when` | Prerequisites and disqualifying conditions or counterexamples. |
| `applicability.components`, `operations`, `conditions`, `domains` | Independent controlled terms, with optional domains. |
| `signals`, `hypotheses`, `exploration` | Observable clues, testable explanations and small, bounded experiments. |
| `oracles[].basis`, `check`, `uncertainty` | Source or basis of an expected result, a comparison and what to resolve before concluding. |
| `expected_behavior` | A generic expectation conditional on the documented contract and scope. |
| `evidence`, `false_positives`, `safety` | Reproducible evidence, legitimate explanations and test constraints. |
| `related_patterns`, `related_heuristics`, `tags`, `references` | Pattern and heuristic links, free-form slugs and vocabulary citation IDs. |

Oracle bases are `documented_contract`, `independent_calculation`, `state_invariant`, `equivalent_operation` and `accessibility_standard`. Establish which contract or standard applies and capture the actual result before classifying a defect. If sources disagree or a required prerequisite is unknown, record the uncertainty and what evidence would resolve it.

[Pattern template](pattern-template.yaml) · [Complete example](../patterns/data_integrity/DATA-001.yaml)

## Heuristic

| Field | Meaning |
| --- | --- |
| `id`, `name`, `schema_version`, `knowledge_version`, `status`, `review_status` | Identity, short name, versions and status. |
| `description`, `reasoning_principle` | What the strategy does and why its comparisons can provide evidence. |
| `applicability`, `exploration_questions` | When to consider it and questions that guide adaptive exploration. |
| `compatible_categories`, `components`, `operations` | Controlled vocabulary keys for common use. |
| `examples`, `limitations`, `references` | Original fixture examples, conditions that weaken conclusions and source IDs. |

[Heuristic template](heuristic-template.yaml) · [Complete example](../heuristics/HEUR-019.yaml)

## Taxonomy and format changes

The taxonomy contains `schema_version`, `knowledge_version`, `categories`, `components`, `operations`, `conditions`, `domains` and `references`. [Taxonomy guide](../taxonomy/README.md)

Schema changes need an architecture decision and explicit loader support or migration for older records. Preserve stable IDs across format changes. The loader accepts one UTF-8 YAML document per file, up to 64 KiB, with string mapping keys. It rejects duplicate keys, custom object tags, YAML anchors and aliases. Use concise entries and quote strings YAML would interpret as numbers, dates or booleans. An error anywhere invalidates the catalog snapshot.

[Combination rule source template](combination-rule-template.yaml) · [Rule schema and contribution guide](../rules/README.md)
