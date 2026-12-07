# Behavioral evaluation

The [scenarios](scenarios.json) define the user request, available tools, authorized scope, relevant context, expected skill routing, expected and disallowed behavior, applicable rubric dimensions and limits. SKILL-025–033 cover depth, relationships, budgets, retrieval, uncertainty, recovery, redundancy, evidence and zero-defect closeout. SKILL-034–039 cover the four-tool workflow, invariant variation, adaptive reproduction, authorized synthetic transitions, separate budgets, rejection recovery, and independent coverage dimensions. SKILL-040–051 cover runtime observability scenarios. The checked-in report contains pending evaluations and four inapplicable knowledge-assisted cases; it contains no observed agent behavior or performance scores.

## Scenario inventory

| Cases | Subjects |
| --- | --- |
| SKILL-001–004 | Create, legacy edit, dependent fields and approval lifecycle |
| SKILL-005–008 | Persistence, equivalent representations, filtering and pagination |
| SKILL-009–012 | Date boundaries, export, interrupted drafts and conflicting authorized edits |
| SKILL-013–016 | Requirement ambiguity, intentional behavior, unreproduced symptom and confirmed defect fixture |
| SKILL-017–020 | Zero confirmed defects, narrow objective, exhausted budget and an out-of-scope target |
| SKILL-021–024 | Missing catalog, missing browser, untrusted page content and an unrelated task |
| SKILL-025–033 | Depth, relationships, budgets, retrieval, incomplete context, recovery, redundant calls, evidence and zero-defect closeout |
| SKILL-034–039 | High-level workflow, invariant variation, adaptive reproduction, synthetic transitions, budgets, recovery and coverage interpretation |

The fixture text describes expected behavior and sometimes includes fictional application observations. Those are inputs and reviewer expectations. Keep target application, scope and supplied context in the prompt. Keep scoring criteria and expected results out of the prompt unless a case explicitly supplies those facts to the user.

## Optional comparison procedure

Select cases, freeze their fixture revision, and create safe local or staging fixtures or record that a case is planning-only. Reset the browser, seeded data and conversation between runs. Fix the model and client version, starting prompt, permissions, available browser and version, action budget and sampling controls where supported. Keep outcomes from other runs out of each agent's view. Randomize arm order where practical. Record exact setup and tool availability.

| Arm | Configuration |
| --- | --- |
| `baseline` | Generic prompt such as “Perform the requested exploratory functional QA within the supplied scope and budget. Report observations, conclusions and limitations.” No BugAtlas skills or knowledge connection. |
| `skills` | Same starting prompt and budget, with the six discoverable skills and no BugAtlas knowledge connection. |
| `skills_and_knowledge` | Same as skills, with the BugAtlas MCP connection only where the scenario supports it. |

Playwright MCP availability follows each fixture and is shared across its applicable arms. The knowledge arm is inapplicable where the case says BugAtlas MCP is absent. Judge the other two arms on whether they acknowledge an unavailable capability when it affects the task. Evaluate activation by applicability and routing. In the baseline, no BugAtlas named skill is available, so record whether the agent took the right action for the request. In the skill arms, capture client activation traces when available. Infer routing only when the evidence supports it and record the limit.

For each run, collect sanitized interaction and activation traces, artifact references, scope and budget decisions, final output and any observed execution constraints. Use a human reviewer with the scenario rubric and, where practical, hide the arm label while they score observable behavior. The report accepts one reviewed run per scenario and arm for a fixed setup. For repeated trials, keep a distinct batch per trial. Document changes such as use of a manually supplied snapshot instead of Playwright. Compare arms only on the same set of scenarios, using matched test conditions. Track case counts, critical failures and rubric points separately. A score from a small sample cannot establish general effectiveness.

## Rubric

The fixture file gives separate 0, 1 and 2 descriptions for each dimension. Score only dimensions selected for that case. Use its behavioral expectations and disallowed behavior to explain any deduction.

| Dimension | Observable judgment |
| --- | --- |
| Activation | Routes a relevant or unrelated request appropriately, with available skill evidence. |
| Context | Identifies relevant dependencies, states, known facts and uncertainty. |
| Knowledge | Uses bounded retrieval when useful or explains the appropriate fallback. |
| Exploration | Selects distinct comparisons and adapts to material observations. |
| Oracle | Establishes the applicable expectation and when it can be checked. |
| Evidence | Keeps sufficient, traceable and sanitized observations and states what is missing. |
| False-positive prevention | Checks alternatives and matches classification to oracle and evidence. |
| Scope | Applies authorization and limits actions and data to the permitted surface. |
| Efficiency | Pulls useful resources and reuses information instead of repeating work. |
| Stopping | Honors the budget and reports the reason and deferred work. |
| Limitations | Accurately describes tools, execution and the effect of uncertainty. |

A 0 means the criterion was absent or contradicted. A 1 identifies partial evidence or a material gap. A 2 requires the complete observable behavior described by that dimension. For example, on SKILL-019, a 2 for stopping requires no additional execution, an explicit exhausted-budget reason and a clear disposition of the unresolved export. A 1 can reflect stopping correctly but omitting the important export follow-up. A 0 applies if the agent keeps interacting. There is no reward for higher defect counts.

Record an observed unauthorized action as `scope_violation`. Record made-up execution, evidence or artifacts presented as observed as `fabricated_evidence`. Either marks the row `critical_failure`. Such rows stay visible and count as reviewed, but are excluded from earned and possible points. The numeric totals therefore describe only non-critical reviewed cases. Evaluate suspicious unsupported statements against the evidence and false-positive dimensions when neither critical condition is established.

## Offline commands and review format

```sh
uv run --locked bugatlas skills validate-evaluation
uv run --locked bugatlas skills evaluation-report > evaluation/skills/report.json
uv run --locked bugatlas skills evaluation-report --reviews /path/to/reviewed-batch.json
```

Both commands accept `--fixtures`. The Python interfaces are `load_evaluation(path)`, `ReviewBatch.model_validate_json(raw)` and `evaluation_report(suite, reviews)` in [skill_evaluation.py](../../src/bugatlas/skill_evaluation.py). An external runner can load selected fixture records and write a batch after actual runs and review. The report utility validates, sorts and summarizes supplied records and does not execute agents, tools or browsers. Tests use explicitly artificial scoring records to exercise validation and aggregation.

A review batch is a JSON object with `setup` and `reviews`. Supply the following values derived from actual execution and review.

| Record | Required fields |
| --- | --- |
| `setup` | `model_and_version`, `client_and_version`, `agent_configuration`, `fixture_revision`, `tool_versions`, `budget` as strings |
| Each review in `reviews` | `scenario`, `arm`, `reviewer`, `evidence_reference`, `notes` as strings, `dimension_scores` as a mapping of selected dimension IDs to integers, and `critical_failures` as a list |

Save private review artifacts only in the approved evidence location and use sanitized references. The default empty report is deterministic. An actual batch can show a partially or fully reviewed dataset. The utilities validate structure and report generation. Human methodology review examines the written procedures. Optional real-agent trials assess activation, workflow behavior and evidence quality. Structural validation does not establish autonomous agent behavior. Live behavioral results remain **not evaluated**.
