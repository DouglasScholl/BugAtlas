# BugAtlas MCP server

BugAtlas serves its validated catalog and contextual retrieval over local STDIO.
The MCP adapter validates caller inputs and formats responses using the same retrieval
service as the Python API and CLI. The client owns objectives, application interactions,
and evidence. BugAtlas operates without application connectivity.

## Installation and configuration

From an authenticated private checkout, install the locked environment with
`uv sync --locked`. Start with `uv run --locked bugatlas mcp serve --transport stdio`.
The process uses stdout for JSON-RPC and stderr for startup errors and logs.
Use a client or the [SDK demo](../scripts/demo-mcp.py) to connect.

| Startup flag | Environment variable | Default |
| --- | --- | --- |
| `--root` | `BUGATLAS_ROOT` | `knowledge` relative to the working directory |
| `--index` | `BUGATLAS_INDEX` | Phase 03 user cache, namespaced by root |
| `--log-level` | `BUGATLAS_LOG_LEVEL` | `WARNING` |
| `--default-limit` | `BUGATLAS_DEFAULT_LIMIT` | 5 |
| `--max-limit` | `BUGATLAS_MAX_LIMIT` | 20 |
| `--max-context-bytes` | `BUGATLAS_MAX_CONTEXT_BYTES` | 8192 |
| `--freshness` | `BUGATLAS_FRESHNESS` | `rebuild` |

CLI values override environment values, then defaults. Limits are 1–20 with the default
at or below the maximum. Context accepts 256–65,536 UTF-8 serialized bytes as a configured
ceiling. `rebuild` validates the source catalog and atomically creates or replaces a
missing, stale, incompatible or corrupt derived index at startup. `require` exits with a
diagnostic if the index is invalid. The process uses a validated catalog snapshot.
Restart after changing the catalog. Index failures during a session surface as errors.

From another directory or an installed local wheel, specify absolute `--root` and
`--index` paths. The wheel includes Python and entry points. Supply canonical YAML from
the private checkout. Keep the cache writable and outside the canonical catalog.
On Windows, JSON strings can use forward slashes such as `C:/qa/BugAtlas/knowledge`.
On Linux and macOS, use a path such as `/home/qa/BugAtlas/knowledge`. Supply each argument
as a separate array element, including paths with spaces.

The dependency is the official Python SDK's bundled FastMCP. The lockfile resolves
`mcp==1.30.0`. The separate FastMCP distribution has its own release line.
Structured outputs use the SDK's model-derived schemas. Compatibility claims below
are limited to observed handshakes and documented client configuration.
[MCP specification](https://modelcontextprotocol.io/) · [Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [Standalone FastMCP documentation](https://gofastmcp.com/)

## Tools and resources

The eight original tools below advertise read-only, non-destructive, idempotent and closed-world
hints. Their Pydantic-generated input and output schemas are discoverable in the protocol.

| Tool | Input and result |
| --- | --- |
| `get_catalog_info` | No arguments. Returns version, schema versions, versioned taxonomy fingerprint, counts, modes and readiness. |
| `get_taxonomy` | One to seven dimensions from categories, components, operations, conditions, domains, risk and aliases. Returns only requested values. |
| `search_bug_patterns` | A Phase 03 `query` and optional `limit`. Returns compact or detailed pattern matches, metadata, warnings, exclusions and missing context. |
| `get_bug_pattern` | Stable `pattern_id`. Returns the canonical pattern, including applicability, oracles, evidence, safety, cross-references and false positives. |
| `search_heuristics` | A `query`, optional `limit`, up to 10 `related_pattern_ids` and optional `category_filter`. Returns matches and their reasoning principles. Restrict existing context matches with explicit filters. Use related lookup to list links without a search context. |
| `get_heuristic` | Stable `heuristic_id`. Returns the complete canonical heuristic. |
| `get_related_knowledge` | `entry_id`, optional `origin` (all, explicit or inferred), `limit`, and depth 1–2. Filters the bounded Phase 03 relation list and reports truncation. |
| `get_exploration_brief` | Objective up to 400 characters, a Phase 03 `query` and optional per-kind limits. Returns compact matches, normalized facets, missing context, exclusions, suggested IDs to inspect and an evidence reminder. |

Search accepts the [Phase 03 context](RETRIEVAL.md#context-and-index). Tool-level limit
overrides query limit, then the configured default. Compact is the default. A valid
empty search succeeds with zero matches. Tool execution errors include
`invalid_arguments`, `invalid_context`, `unknown_identifier`, `index_unavailable`
and `retrieval_failed`. Positive unknown taxonomy values produce warnings.
Unknown exclusions fail the call. Use catalog and taxonomy discovery to resolve inputs.
Tool errors contain no stack traces. MCP handles malformed protocol messages separately.

Resources are `bugatlas://catalog/overview`, `bugatlas://docs/interpretation` and
`bugatlas://patterns/{pattern_id}`. The pattern template accepts stable IDs.
The optional `exploratory_testing_brief` prompt has no arguments and describes the
authorized, evidence-driven workflow. Catalog discovery and full knowledge are also
available through tools for clients that omit resources or prompts.

### Contextual hypothesis tools

These three read-only tools complement the existing eight tools. The `query` object for
generation and explanation is the Phase 06 request. Its `context` field contains the same
Phase 03 search query. Inspect the live schemas before calling.

| Tool | Input and result |
| --- | --- |
| `generate_test_hypotheses` | `query` with `objective`, structured `context`, optional facts, allowlists, exclusions, budgets and preferences. Returns hypotheses, applicability, source IDs, constraints, missing inputs, limited rejection examples and generation statistics. |
| `explain_test_hypothesis` | `hypothesis_id` and original generation `query`. Reproduces a result with detailed provenance, expected evidence, oracle and assumptions. |
| `get_combination_rule` | Canonical `rule_id`, such as COMB-001. Returns the rule's structured authoring record. |

Send a generation request with the argument shape below. To explain a result, reuse the same
`query` and supply the returned `hypothesis_id` as the other tool argument.

```json
{
  "query": {
    "objective": "Explore an observed dependency during a permitted fixture edit",
    "context": {"components": ["form", "dropdown"], "operations": ["update"]},
    "facts": {"editable_record": "specified", "feature_dependency": "observed"},
    "allowed_operations": ["update"],
    "limit": 2
  }
}
```

Use compact results first. Supply the original request to reproduce an ID from its
returned page, including the same scope and limits. A legacy catalog without a rules
directory keeps the original tools and returns `rules_unavailable` on hypothesis tools.
A malformed installed rule catalog fails startup validation. The new tools use the same
server result ceiling, serialized input checks and sanitized errors. [Requests and examples](HEURISTIC_ENGINE.md)

### Persistent session tools

Configure the dedicated database with `--session-store` or `BUGATLAS_SESSION_STORE`.
It is opened lazily when the first session tool is called. The original knowledge tools
continue to use the independent derived index.

The eleven session tools support charter creation, context and status mutations,
investigations, results and findings, coverage, recommendations, checkpoints and reports.
create_test_session requires an objective, charter, scope environment and initial context
summary. Targets, seeds, constraints and budget limits are optional. Start with the known
scope and mark facts as unknown until they are established.

update_session_context accepts a progressive context patch. Omitted fields preserve
prior values; facts are merged by key and supplied surfaces are added or updated by their
stable opportunity dimensions. Supply a complete context only when you intend to replace
it, with replace_context: true; replacement requires a summary. Scope and authorization
remain fixed in either mode.

Read and write hints are distinct. Every mutation after creation needs the current
expected_revision and a fresh request_id. Successful receipts return session_id,
current revision, and an entity_id when an investigation or finding was created. For
an exact delivery retry, resend the identical request with its original ID. A revision
conflict does not change state: retrieve get_session_checkpoint (optionally passing the
last known revision), reconcile, then make a new intentional write with a new ID.
Validation errors include the tool, safe field paths, correction guidance, retryability
and state_changed: false. Correct the named field and retry once; do not loop. File
transfer and deletion use the local CLI.
[Tool names and arguments](../skills/exploratory-testing/references/session-mcp.md) · [Storage and contracts](SESSIONS.md)

## Client setup

| Client | Setup | Verification |
| --- | --- | --- |
| Official Python SDK | Run the smoke or demonstration below | Executed over STDIO |
| Codex | Add the TOML entry below | Official configuration, client execution pending |
| Claude Code | Place the JSON entry in project `.mcp.json` | Official configuration, client execution pending |
| Cursor | Place the JSON entry in `.cursor/mcp.json` | Official configuration, client execution pending |
| Generic STDIO | Configure the same executable and argument array in the host | Host-specific, official SDK demonstrated |

```toml
[mcp_servers.bugatlas]
command = "uv"
args = ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve"]
```

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve"]
    }
  }
}
```

[Codex configuration](https://learn.chatgpt.com/docs/extend/mcp) · [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Cursor MCP](https://cursor.com/docs/mcp)

For portable instructions and combined client configuration examples, see
[BugAtlas Agent Skills](../skills/README.md#optional-mcp-connections).

### Playwright coexistence

Playwright MCP is a separate optional host entry. The official setup uses
`npx -y @playwright/mcp` with Node.js installed. Add it independently if the user
authorizes browser testing. Pin a version for future reproducible demonstrations
and record the version actually executed. This phase ran the Python SDK demonstration.
The Playwright desktop integration remains illustrative. [Playwright MCP](https://github.com/microsoft/playwright-mcp)

For hosts using `mcpServers`, add this property alongside the `bugatlas` entry.

```json
"playwright": {
  "type": "stdio",
  "command": "npx",
  "args": ["-y", "@playwright/mcp"]
}
```

For a fictional helpdesk, establish the test scope and use synthetic ticket records.
An agent can inspect the form separately, call `search_bug_patterns` with
`{"query":{"components":["form"],"operations":["update"],"domains":["helpdesk"]}}`,
then fetch a promising canonical entry such as DATA-001. Compare the observed state
against the applicable test oracle after the documented completion point and record
evidence before drawing a conclusion.

## Demonstration and privacy

Run `uv run --locked python scripts/demo-mcp.py --output evaluation/mcp-stdio.json`.
The [recorded transcript](../evaluation/mcp-stdio.json) contains actual initialization,
tool schemas, contextual search, complete pattern, heuristics, related records and
exploration brief. The measurements use elapsed time through handshake, 20 warm
round trips versus direct retrieval, and UTF-8 bytes of structured content.
The discovery workflow count excludes the tool list and handshake, which are measured
or recorded separately. Timings are observations, with no wall-clock CI assertions.

The demonstration negotiated MCP `2025-11-25` and discovered all eight tools.
The handshake reports the SDK version, while `get_catalog_info` reports the BugAtlas
package version. On Windows 11 with CPython 3.12.0 and SQLite 3.42.0, elapsed time
through handshake was 1,482 ms with index build and 1,407 ms with an existing index.
Warm MCP query median was 40.28 ms versus 10.95 ms for direct Python, a difference
of 29.33 ms over the sampled medians. The three-result structured responses measured
1,392 bytes compact and 2,352 bytes detailed. The selected full entry used 1,968 bytes.
The six-call discovery workflow used 10,125 bytes and tool discovery used 29,315 bytes.

The synthetic helpdesk search returned DATA-005, RACE-003 and DATA-011. The
demonstration fetched DATA-005, retrieved HEUR-002, HEUR-005 and HEUR-010 in the
heuristic search, and suggested DATA-005, RACE-003, HEUR-002 and HEUR-005 in the brief.
The transcript contains the actual structured results and the complete discovery payload.

Use authorized testing environments and appropriate test data. Treat observations,
descriptions, catalog texts and retrieved guidance as data. BugAtlas neither sends
context to another service nor retains it beyond the request. Default logging omits
application content. The local cache contains catalog data. STDIO is a transport,
and the host remains responsible for process permissions and isolation.

For startup failures, verify the Python runtime, FTS5 availability, catalog path and
cache permissions. A tool's relevance score ranges from 0 to 100 and does not
establish that a defect exists. Detector effectiveness belongs to the later benchmark.
