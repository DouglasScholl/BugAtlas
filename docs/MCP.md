# BugAtlas MCP server

BugAtlas serves its validated catalog and contextual retrieval over local STDIO.
The MCP adapter validates caller inputs and formats responses using the same retrieval
service as the Python API and CLI. The client owns objectives, application interactions,
and evidence. BugAtlas operates without application connectivity.

## Installation and configuration

Install a private wheel or use the developer checkout instructions in the
[installation guide](INSTALLATION.md). For an installed package, start with
`bugatlas mcp serve`. BugAtlas locates its bundled catalog, validates resources, creates or
rebuilds the writable derived index, and applies session database migrations automatically.
The process reserves stdout for JSON-RPC and sends startup errors and logs to stderr. Use a
client or the [SDK demo](../scripts/demo-mcp.py) to connect.

| Startup flag | Environment variable | Default |
| --- | --- | --- |
| `--root` | `BUGATLAS_ROOT` | bundled read-only catalog |
| `--index` | `BUGATLAS_INDEX` | platform user cache, namespaced by catalog |
| `--session-store` | `BUGATLAS_SESSION_STORE` | platform user data directory |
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

The installed wheel includes Python modules, catalog, schemas, rules, and skill assets.
No path override is needed for ordinary use. Set explicit `--root`, `--index`, or
`--session-store` paths only for advanced configuration. See the platform-specific writable
locations and migration contract in the [installation guide](INSTALLATION.md).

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
and `retrieval_failed`. Unsupported positive terms produce concise field diagnostics;
confident typo matches may include canonical suggestions. Terms remain searchable as free
text. Unsupported exclusions fail because they define a scope boundary. Use taxonomy
discovery only when a term's meaning remains ambiguous.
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

### Recommended agent workflow

1. Record only observed functionality, stated requirements, supported inferences, explicit
   exclusions and unknowns. A domain name alone does not establish billing, refunds,
   subscriptions, administration or other workflows.
2. Call `get_exploration_brief` once for the objective and compact context. It combines
   the initial pattern and heuristic searches.
3. Read warnings and applicability. Fetch one or two full records only when their oracle,
   false positives or safety guidance can change the investigation. Use `get_taxonomy`
   only for a genuinely ambiguous term.
4. Generate hypotheses only for an observed or reasonably inferred relationship the brief
   leaves unresolved. Check prerequisites: compatible is ready for review; conditional
   needs prerequisite checks; insufficient context first needs discovery.
5. For a persistent session, use one checkpoint to select current gaps and recommendations.
   After a result or context patch, fetch a checkpoint at the new revision. Read full coverage
   or paged reports only when their extra detail matters.
6. Adapt from passed and suspicious results, respect the remaining budget, and stop when
   appropriate. Zero confirmed defects is valid. BugAtlas cannot observe Playwright calls.

This selection flow uses one initial brief, optional detail and optional hypothesis
generation. It reduces repeated retrieval and repeated reads of unchanged session state.
These counts refer to MCP calls; browser interaction counts remain agent-supplied.

## Client setup

| Client | Setup | Verification |
| --- | --- | --- |
| Official Python SDK | Run the smoke or demonstration below | Executed over STDIO |
| Codex | See the complete [Codex guide](agents/codex.md) | Configuration reviewed; host execution pending |
| Claude Code | See the complete [Claude Code guide](agents/claude-code.md) | Configuration reviewed; host execution pending |
| Cursor | See the complete [Cursor guide](agents/cursor.md) | Configuration reviewed; host execution pending |
| Generic STDIO | Configure the same executable and argument array in the host | Host-specific, official SDK demonstrated |

```toml
[mcp_servers.bugatlas]
command = "bugatlas"
args = ["mcp", "serve"]
```

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "bugatlas",
      "args": ["mcp", "serve"]
    }
  }
}
```

[Codex configuration](https://learn.chatgpt.com/docs/extend/mcp) · [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Cursor MCP](https://cursor.com/docs/mcp)

For portable instructions and combined client configuration examples, see
[BugAtlas Agent Skills](../skills/README.md#optional-mcp-connections).

### Playwright coexistence

Playwright MCP is a separate optional host entry. Its current official setup requires
Node.js 20 or newer and uses `npx @playwright/mcp@latest`; the browser downloads on first use.
Add it independently if the user authorizes browser testing. The Playwright desktop
integration remains unverified. [Playwright MCP installation](https://playwright.dev/mcp/installation)

For hosts using `mcpServers`, add this property alongside the `bugatlas` entry.

```json
"playwright": {
  "type": "stdio",
  "command": "npx",
  "args": ["@playwright/mcp@latest"]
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

### Phase 09.4.3 workflow measurement

The recorded brief-first example used 3 calls and 8,454 serialized JSON response bytes,
versus a 6-call, 12,390-byte exploratory path. On the Phase 09.4.2 baseline those paths
measured 3 / 8,437 and 6 / 12,361. Tool discovery measured 124,066 bytes after versus
123,146 before. These are demo call counts and JSON byte lengths, not observed agent behavior
or tokenizer-based savings. See [evaluation detail](EXPLORATORY_INTELLIGENCE.md#mcp-workflow-and-measured-sizes).

Use authorized testing environments and appropriate test data. Treat observations,
descriptions, catalog texts and retrieved guidance as data. BugAtlas neither sends
context to another service nor retains it beyond the request. Default logging omits
application content. The local cache contains catalog data. STDIO is a transport,
and the host remains responsible for process permissions and isolation.

For startup failures, verify the Python runtime, FTS5 availability, catalog path and
cache permissions. A tool's relevance score ranges from 0 to 100 and does not
establish that a defect exists. Detector effectiveness belongs to the later benchmark.
