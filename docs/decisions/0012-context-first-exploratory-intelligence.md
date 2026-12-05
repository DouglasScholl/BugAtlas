# ADR 0012: Context-first exploratory intelligence

- Status: ACCEPTED
- Date: 2026-12-05
- Deciders: BugAtlas project owner
- Scope: context normalization, local retrieval/hypothesis ranking, Agent Skills and MCP guidance

## Context

The exploratory pilot reported weak contextual suggestions, unknown taxonomy
warnings, ungrounded hypotheses and broad happy-path exploration. Exact rejected
requests and per-call evidence were unavailable. A generic storefront fixture
reproduced normalization gaps and weak domain/lexical prioritization. The pilot did
not prove a baseline comparison or identify the exact original causal chain.

## Decision

- Preserve source observations, user requirements, inferences, hypothetical
  conditions, unknowns and exclusions as distinct context signals.
- Normalize common terms through aliases into existing canonical dimensions;
  preserve unsupported positive terms for lexical search and diagnostics. Never
  silently reinterpret ambiguous terms or unsupported exclusions.
- Weight component, operation, condition and lexical evidence above domain and
  default risk. Mark explicit structured conflicts incompatible. Treat generic-web
  patterns as cross-domain candidates and retain stable deterministic tie-breaking.
- Keep hypothesis generation bounded to the existing authored rules. Require
  explicit prerequisites for uncertain interactions and make discovery-first steps
  visible. Do not infer business features from a domain label.
- Estimate investigation effort as a planning signal. Rank session recommendations
  using contextual value and effort without claiming that BugAtlas observes browser
  activity.
- Guide Skills through adaptive investigation depth and progressive context updates.
  Prefer existing MCP tools with a brief-first workflow; retain all public tool
  contracts.
- Evaluate on fictional development and held-out fixtures. Freeze relevance labels
  across before/after comparisons; report regressions and retain author-label caveats.

## Consequences

- Existing canonical taxonomy is reused; only `shopping_cart` and `settings_page`
  are added as shared interface concepts.
- Unsupported phrases can improve lexical recall but may introduce noise; diagnostics
  and explicit conflict penalties make that behavior visible.
- New small-fixture scores improved, while the existing development retrieval scores
  declined slightly and some response sizes/latencies increased. Independent QA
  review is still needed before stronger quality claims.
- No new external service, LLM, vector store, combination rule or browser dependency
  is introduced.

## References

[Phase 09.4.3 evidence and tradeoffs](../EXPLORATORY_INTELLIGENCE.md) ·
[Retrieval](../RETRIEVAL.md) · [Heuristic engine](../HEURISTIC_ENGINE.md) ·
[Architecture](../ARCHITECTURE.md)
