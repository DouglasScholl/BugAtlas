# Combination rules

A rule connects existing catalog ideas through one distinct functional failure mechanism. Each source file lives directly under this directory, with its stable ID as the filename. The loader checks the rule against the existing catalog and returns structured file and field diagnostics. Legacy catalogs without a rules directory retain pattern and heuristic retrieval.

## Author a rule

1. Search existing mechanisms and distinguish the new hypothesis by the behavior it would discriminate. Choose unused `COMB-<number>` and a stable mechanism slug. Reuse an existing rule if it expresses the same investigation.
2. Copy the [source template](../schemas/combination-rule-template.yaml). Set schema version 1.0, a semantic knowledge version, status and review status. Use canonical taxonomy IDs and actual pattern, heuristic and reference IDs.
3. Write a bounded ordinary functional QA investigation with a supplied or discoverable oracle. Use controlled synthetic records, explain what would make the symptom intentional, and state the permission and evidence prerequisites.
4. Validate the complete catalog and the rule subset. Add an evaluation fixture for the mechanism and an exclusion or boundary case when applicable. Record an independent semantic QA review before changing `needs_human_review`.

| Field | Contract |
| --- | --- |
| Identity | `id`, `name`, `category`, stable `mechanism`, `schema_version`, `knowledge_version`, `status`, `review_status` |
| Reasoning | `description` and `reasoning_principle` |
| Compatibility | `requires` is an all-of clause and must include components and operations. `optional_signals` adds supporting context. `prohibits` rejects if any nonempty all-of clause matches. Each clause accepts `components`, `operations`, `conditions`, `domains` and typed `facts`. |
| Variants | `conditions` declares one to four canonical proposed conditions. Each creates one candidate with the same required components and operations. |
| Sources | `patterns`, `heuristics` and `references` point to existing records. |
| Composition | `hypothesis` accepts only the placeholders `{components}`, `{operations}` and `{condition}`. Include at least one. Do not use expressions, attribute access, formatting conversions or nested templates. |
| Guidance | `investigation`, `oracle` (basis, check, uncertainty), `evidence`, `prerequisites`, `alternatives`, `impact`, `risk`, `safety`, and `cost` (low, medium, high or unknown) |

Facts are `approved_second_session`, `controlled_interruption`, `documented_rule`, `durable_read`, `editable_record`, `existing_record`, `feature_dependency`, `multiple_views`, `supported_configuration` and `synthetic_file`. They capture prerequisites that the taxonomy alone cannot establish. Use the request's facts, plus component and operation scope, to make unsupported or prohibited cases explicit. Rules use ordinary authorized product interfaces and yield planning prose.

The initial catalog contains 32 authored rules across 10 categories. All 32 carry `needs_human_review`. [Engine and constraints](../../docs/HEURISTIC_ENGINE.md) · [Evaluation fixtures](../../evaluation/hypotheses/README.md)

| Canonical category | Rules |
| --- | ---: |
| `business_logic` | 3 |
| `concurrency_timing` | 3 |
| `data_integrity` | 6 |
| `date_localization` | 4 |
| `file_handling` | 3 |
| `input_validation` | 2 |
| `resilience` | 3 |
| `search_filtering` | 4 |
| `state_workflow` | 3 |
| `ui_accessibility` | 1 |
