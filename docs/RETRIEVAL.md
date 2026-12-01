# Contextual retrieval

Use retrieval to select investigations and reasoning strategies from the validated catalog.
Scores describe retrieval relevance. A high score supplies no evidence that a defect exists.
The service is local and can serve as the application boundary for a future MCP adapter.

## Python and CLI

```python
from pathlib import Path

from bugatlas.context import Query
from bugatlas.retrieval import Retrieval

engine = Retrieval(Path("knowledge"), Path(".cache/bugatlas.sqlite3"))
engine.build_index()
query = Query(
    components=("form",),
    operations=("update",),
    text="a field disappears after reopening",
)
matches = engine.search_patterns(query)
if matches.results:
    pattern = engine.get_pattern(matches.results[0].id)
    linked = engine.get_related_knowledge(pattern.id)
heuristics = engine.search_heuristics(Query(text="compare durable state"))
```

```sh
uv run --locked bugatlas index build
uv run --locked bugatlas index status
uv run --locked bugatlas index validate
uv run --locked bugatlas knowledge search --context examples/contexts/helpdesk.yaml --format json
uv run --locked bugatlas knowledge search --component form --operation edit --detail detailed
uv run --locked bugatlas knowledge search --type heuristic --query "state transitions"
uv run --locked bugatlas knowledge get DATA-001
uv run --locked bugatlas knowledge related TIME-001
```

Compact output is the default. Detailed output adds matched facets, lexical signals,
unknown facets, score contributions and first-stage investigation guidance. Retrieve the
full, validated record by ID as needed. Python exposes typed results, diagnostics and
index states. Invalid catalog, input, missing IDs and index failures use
`CatalogValidationError`, `SearchInputError` or Pydantic validation errors,
`EntryNotFoundError` and the retrieval `IndexError`, respectively. CLI errors print to stderr.

## Context and index

The typed [context](../src/bugatlas/context.py) describes an application, structured facets,
free-text observations, workflow, current state and business constraints. Callers can
label field origins as observed, specified, inferred or unknown. Explicitly unknown
positive facets do not influence structured matching. Attach a query directly or use the
[helpdesk example](../examples/contexts/helpdesk.yaml). Bounds are 1–50 results, 40 values
per text list and 32 unique lexical tokens. Explicit CLI fields override the corresponding
context file fields. The catalog's identifiers remain canonical. Maintain synonyms in
the per-dimension alias table and add a normalization test. The same aliases contribute
searchable text for canonical facets. Unknown positive taxonomy values are reported.
Unknown exclusions are rejected. Conflicting inputs favor exclusions.

YAML remains canonical. The index stores IDs and types, facet rows, directed relationship
rows, indexed descriptions and selected searchable text, along with format, catalog schema,
creation time and a deterministic catalog/configuration fingerprint. The builder validates
the catalog, writes a disposable database in the destination directory, checks it and
replaces the index atomically. Search checks freshness and readers reopen the database
read-only. Rebuild if the index is stale, missing, incompatible or corrupt. If Python's
SQLite build lacks FTS5, install an FTS5-enabled interpreter.

Use `--root` and `--index` to run from another working directory. The default root remains
`knowledge` relative to the working directory. The default index is namespaced by the root
path in LOCALAPPDATA, XDG_CACHE_HOME or the user's cache directory. The wheel supplies the
Python engine and CLI. Supply the YAML catalog separately. A future distribution may
declare a packaged catalog as an additional source while keeping generated indexes writable.

## Selection and explanation

Structured mode retrieves by facets and tags. Lexical mode searches quoted literal
tokens with FTS5 BM25. Hybrid takes both candidate sets. Explicit component or operation
exclusions take precedence across every mode. Missing signals can yield insufficient
context. A partial structured or lexical signal yields potential applicability. A match
on both component and operation supports applicability within the observable facets.
Product-specific criteria and restrictions still need confirmation. The service uses
no external classification or execution of retrieved prose.

The score is 100 times the weighted mean of available evidence. Component, operation,
condition, lexical, domain and risk weights are 25, 20, 20, 20, 10 and 5. Facets use the
fraction of query values matched. A missing facet on either side is omitted from the
weighted mean. An FTS match at zero-based ordinal `r` among `n` matches receives
`(n-r)/n`, with tied BM25 values sharing the first ordinal. A lexical miss contributes zero
when that mode has tokens. The lexical baseline reports only the normalized FTS rank,
with the shared exclusions applied. A supplied risk preference contributes 1 on an exact match
and 0 otherwise for patterns. Adjustments are +5 for applicability, −5 for insufficient
context, +3 for a matching category, +5 for a matching tag and −10 for a previously
investigated ID. The returned breakdown incorporates clipping to 0–100. Ties use stable IDs.

Diversification preserves the top result and subtracts up to ten selection points for
facet overlap, shared primary category, mechanism overlap and direct relationships.
An explicit single-category preference suppresses category penalties. Use
`--no-diversify` to keep relevance order. Related results distinguish explicit forward
or reverse links from inferred links based on at least two matching facet dimensions.
Explicit links take precedence and can cross categories. Traversal is bounded to two
levels and deduplicated by entry ID.

## Evaluation

Run `uv run --locked python scripts/evaluate-retrieval.py --scale --output evaluation/results.json`.
The [evaluation cases](../evaluation/queries.json) contain stable IDs, split, query,
rationale, expected knowledge, graded judgments and applicable exclusions. Add a realistic
scenario and a rationale for the label. Use actual IDs and maintain the development/held-out
boundary. The initial author-generated labels await independent QA review.

The comparison uses identical contexts and catalog entries at K=5 and K=10, with strict
rank order. Precision uses K as denominator. Recall uses all judged relevant IDs. MRR is
the mean inverse rank of the first relevant result, with zero for misses. nDCG uses
exponential gain and logarithmic discount relative to the ideal order. Unjudged entries
are scored as zero, which penalizes plausible alternatives. The report includes the
fraction of queries with an exclusion violation, duplicate rate within results and mean
category count. It also records environment, cold build time, cache size, three timed warm
calls per case and compact, detailed and full serialized byte counts. CI runs a small
smoke sample and makes no wall-clock performance assertions.
