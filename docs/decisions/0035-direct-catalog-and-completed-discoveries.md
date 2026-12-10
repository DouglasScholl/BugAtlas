# ADR 0035 — Direct catalog procedures and completed discoveries

Accepted for Phase 09.7, pending PR integration.

The combination-rule generator depends on an eligible authored conjunction. Session
planning now reuses target-grounded retrieval regardless of rule eligibility. An
optional `applicability.direct` on existing patterns records a reviewed primary
component, all required operations, the safe procedure and effort. The same
planner envelope carries applicability, source, oracle, evidence and authorization
constraints. Existing risk labels alone cannot establish safe operation scope. Use
authored capabilities where they are material to the mechanism.

Keep the stateless rule API and the default standard response profile. The session
planner can use the compact profile and reveal full selected detail on request.
Optional catalog IDs, planning diagnostics and `known_candidate_ids` extend the
existing contract. Records from older sessions remain readable. Replays of legacy
outcome requests preserve the original request digest.

Allow `completed_discovery` as a third outcome reference variant. It uses saved
same-target observations, evidence of an actual interaction, an executed variation
and a final outcome. The transaction registers and records the result at one
revision, including the provenance change in its activity record. Requests can mix
existing investigations and executed discoveries. Any failure rolls back the whole
batch. Older binaries cannot replay the new registration event during export import
validation. Retain the upgraded runtime for sessions that use this variant.

Use a build wrapper for approved private artifacts. It stages the exact Git tree
and embeds the commit and package version before the existing wheel build. The
guided installer checks that metadata and a separately approved SHA-256, uses the
existing Skill ownership rules and limits assisted configuration edits to its
own Codex TOML section.
