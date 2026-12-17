# ADR 0051 — Area choice before the plan, coverage memory and equivalent checks

- Date — 2026-12-17
- Status — PROPOSED, TASK-074 pending independent review

## Context

Two tool-assisted pilots concentrated on the same simple modules. The routine tools rank candidates only after a plan exists, and only from observations on its targets, so nothing helped the agent choose *where* to look. Coverage was lost between pilots. Within a session a reworded check came back after it had run, `also_targets` read as mandatory, a multi-step result with complete data was rejected with a generic reason, one ambiguous word added a second domain, and a read-only detail could still contain a step that creates data.

## Decision

Add one opt-in, read-only tool, `survey_areas`, behind `--area-survey` (`BUGATLAS_AREA_SURVEY`) on `routine-3` only. The default five tools, their schemas and budgets do not change. `get_catalog_info` lists `area_survey` (and `coverage_memory`) as capabilities, so an adapter checks before use and falls back to its own choice.

`survey_areas` is a pure function of what the agent sends: areas with facts and sources, the operator's allowed operations, vetoes, links, focus, prior intent and budget. It reuses the value model's six weights and effort multiplier per area flow, treats authorization as a hard filter, withholds a grant that a veto only partly matches, keeps uncertain facts as conditions to confirm, merges equivalent routes into one flow and asks a question instead of inventing when the inventory is thin. It grants and saves nothing. With `session_id` it reads the saved plan as authoritative and explains when the best area is outside it; it never widens a session.

Coverage memory is a separate local SQLite file (`--coverage-memory`, owner-only, application id and schema version checked). It is written only by `finish_exploration` with an explicit `memory` key (project, product, environment, version) on a completed, non-synthetic session. It stores area labels, flow kinds, results and entity labels, never text, evidence or permissions; the identity is hashed. Replays add nothing, entries expire after 180 days, another version is reported as such and another entity's result is not inherited. Offers are stored as `offered`, never as coverage.

Within a session, a finished cross-view check covers a candidate that asks the same agreement question about the same entity on targets it already read. Counts are excluded: equal counts can hide different sets. Listed values are a multiset in the reading identity, so another set or a lost repeated member reopens the check with an explanation.

Diagnostics name the missing link of a rejected multi-step citation and tell the agent to keep the steps and link them. An inferred domain needs independent support (several records or a rich context) when a domain is declared. A read-only target's detail drops any step that changes data.

## Consequences

Lexical recognition can miss paraphrases; every option lists the facts it used, so a wrong match is visible. The survey's quality is bounded by the agent's inventory. The opt-in tool adds about 3.3 KB of schemas and a larger `finish_exploration` input; the default profile is unchanged. Rollback: run without the flags; the memory file can be deleted without affecting sessions. Plan agreement data is computed per call and never persisted.
