# Knowledge catalog

BugAtlas reads original, versioned YAML records for exploratory functional testing. A pattern describes a possible failure mechanism and the evidence that could confirm it. A heuristic helps choose what to investigate or compare. Both use controlled terms to describe the context in which their guidance can help.

| Path | Contents |
| --- | --- |
| [patterns](patterns/README.md) | One defect pattern per file, grouped by primary category. |
| [heuristics](heuristics/README.md) | One reusable reasoning strategy per file. |
| [taxonomy](taxonomy/README.md) | Versioned categories, controlled vocabularies and methodological references. |
| [domains](domains/README.md) | Guidance for optional business-domain annotations. |
| [rules](rules/README.md) | Authored combination mechanisms and contextual QA guidance. |
| [schemas](schemas/README.md) | Pattern, heuristic and taxonomy contracts with contribution templates. |

## Contribute

The current source catalog contains 130 patterns and 24 active heuristics under taxonomy version `1.0.0`. TASK-080 added 16 patterns and refined applicability, exclusions and investigation steps on existing entries. New and changed entries remain marked `needs_human_review`. No shared vocabulary changed, so the taxonomy version remains `1.0.0`.

1. Search the directory names and existing entry names for the proposed failure mechanism or reasoning strategy. Improve a related entry if the mechanism, oracle and investigation already match.
2. Choose the primary category and allocate an unused ID in its prefix. Allocate a `HEUR` ID for a heuristic. Use the exact ID as the filename with a `.yaml` extension.
3. Copy the corresponding template. Replace the illustrative values with concise, original guidance and identify the applicable contract, uncertainties, false positives and evidence. Pick controlled terms and add a source only where it supports the method used.
4. Run the commands below. Apply the [semantic review rubric](../docs/KNOWLEDGE_REVIEW.md) and include observed results and review evidence in the PR. Simulate failures with authorized controls and use fictitious data in examples.

From the repository root, run:

```sh
uv sync --locked
uv run bugatlas knowledge validate
uv run bugatlas knowledge stats
```

Both commands accept `--root /path/to/knowledge` after the subcommand. The default is `knowledge` relative to the working directory. Validation and statistics return exit code 0 for a valid catalog and 1 for catalog issues. CLI usage errors return 2. Errors include the file, a field path when available, and a diagnostic code. An invalid catalog produces no statistics.

The source catalog is managed in Git. The wheel contains the Python library and CLI. Point an installed CLI at a checkout or another catalog with the documented directory structure.

## Pattern and heuristic links

`compatible_categories` is advisory metadata for discovering additional heuristics. An explicit
`related_heuristics` link is a curated association. A future consumer should preserve that link
when the primary and secondary categories have no overlap, then apply the heuristic's own
applicability criteria to the product context. The loader validates ID existence and vocabulary
membership. Explain any explicit cross-category association in the PR with the pattern's contract
and the different observation or comparison the heuristic adds. See the
[Phase 02.1 review](../docs/KNOWLEDGE_REVIEW.md#phase-021-review) for examples.

## Lifecycle

New records use `active` and `needs_human_review`. Reviewers may record `human_reviewed` after an independent human QA review with evidence in Git or the PR. Material changes should reset the review status and increment the knowledge version. For example, increment the patch for wording corrections and the minor version for compatible improvements to applicability, strategy or oracle.

Keep stable IDs when an entry is deprecated. Record the reason and any successor in the PR, link the successor where relevant, and preserve old IDs for reports and links. When a new distinct mechanism replaces an earlier one, allocate a new ID. Never recycle an ID.

### Retired

TASK-084 read every entry and retired six. A retired pattern or heuristic keeps its file with `status: deprecated`: it can be read by ID and is not returned by searches. Domain rules and relations have no status, so they were removed and only this table remembers them.

| Entry | Reason |
| --- | --- |
| `HEUR-021` | Prioritizing by risk manages a session. It proposes no hypothesis, and no pattern links to it. |
| `HEUR-024` | Time-boxing manages a session. The objective and the stop condition already cover it, and no pattern links to it. |
| `UNIV-021` | Two reasons with the same text are a wording choice. Its own oracle accepted them as correct. |
| `analytics: state_across_views metric/metric` | A metric has a value, not a lifecycle state. Another analytics relation, `quantity_reconciliation`, compares displayed totals. |
| `cybersecurity: cascade_on_change security_policy/audit_entry` | An audit entry records a policy change and does not depend on it. `SEC-004` covers the check. |
| `saas: dangling_reference seat/tenant` | A user inside one tenant cannot observe a seat without a tenant. |

[Methodology and sources](../docs/EXPLORATORY_TESTING.md) · [Architecture](../docs/ARCHITECTURE.md) · [Contribution workflow](../CONTRIBUTING.md)
