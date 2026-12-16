# ADR 0048 — Evidence-based domain classification and relation planning

- Date — 2026-12-16.
- Status — `PROPOSED` (task TASK-071; awaiting independent review of the final head).

## Context

Domain knowledge (ADR 0045, TASK-069) was selected by signal words: two distinct words of a
domain classified the session, the label carried no reason, and the catalog covered few
families. Relations between entities (a mailbox without its user, an invoice that disagrees
with its delivery) were only found when two observations already contradicted each other.

## Decision

- **Catalog.** A domain may list `entities` (id, label, aliases), `relations` (a reusable
  pattern between two of its entities) and, in `universal`, `relation_patterns` written once
  with `{a}` and `{b}` placeholders. Nine domains were added (email and collaboration,
  CRM/ERP, billing and subscriptions, procurement and contracts, logistics, education,
  administrative health, content and documents, analytics) and ten existing ones gained
  entities and relations. Validation rejects unknown patterns and entities and a
  single-entity mismatch. Cross-cutting knowledge (identity, finance, inventory, SaaS) is
  shared through `includes`, never copied.
- **Classification** (`domain_classification.classify_evidence`). Deterministic, no model
  call. Evidence: entities named, capabilities seen (two distinct signals), relations
  between two observed entities, domain terms. A phrase several domains list weighs a third.
  An inferred label needs two distinct concepts and a weighted score of 2; one word never
  classifies. Confidence is `strong` (a relation or score >= 4), `moderate`,
  `tentative` (charter or context only, nothing observed) or `unconfirmed` (declared with no
  evidence). Observations that are absent, out of scope or of other provenance are not
  evidence. Labels are multiple; labels with no evidence of their own are marked
  `ambiguous`. No label clears the threshold: the result is `insufficient`, with the reason.
  The result is recomputed from all records on each call.
- **Brief.** The existing `context.domains` strings carry `origin·confidence` and the first
  evidence. The brief is re-emitted when a label or its confidence changes. No output schema
  grows (the five tools stay at their published size).
- **Planning** (`_relation_candidates`). For each active label the planner offers the
  relations whose two entities were both observed. A check that needs a documented
  requirement is `conditional` until a `stated_requirement` observation is cited. Value and
  state readings on both ends rank first. One check per pattern and footprint of cited
  observations; at most three. Vetoes, allowed operations and read-only surfaces apply to
  the steps like any domain rule. Candidates read only current readings and live relationships. Their `fact_key` is built with `make_fact_key` over the cited records and targets (the same relation on another target is another check); `deduplication_context` keeps the readable `relation:pattern:a:b`. Candidates state, separately, the observed facts, the
  requirement and the hypothesis.
- **Framing.** Charter, context and target labels frame the session; observations enter only as usable records, so absent or out-of-scope ones cannot return as framing.
- **Authorization.** Classification only selects catalog knowledge. It reads neither scope
  nor vetoes and cannot widen them; each candidate says so in its constraints.

## Consequences

- Positive: each label can be justified; unknown and thin evidence are visible; relation
  checks are concrete and reuse six patterns across all domains.
- Cost: briefs grow a few bytes per label (see the evaluation); the weights are heuristic.
- Not claimed: effectiveness on real systems. Fixtures are fictional and written by the
  author; the reserved set was run once and not used to tune.
