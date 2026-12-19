# Defect patterns

Find an entry by its primary category directory and stable ID. Secondary categories and applicability dimensions describe additional contexts independently of storage.

[DATA-001](data_integrity/DATA-001.yaml) separates a write acknowledgment from a durable read. [RACE-006](concurrency_timing/RACE-006.yaml) models competing decisions for the same slot. [SYNC-005](integration/SYNC-005.yaml) examines a cursor that advances beyond undelivered work.

Runtime observability adds two distinct resilience leads: [RECOV-009](resilience/RECOV-009.yaml) compares transport success with the application result and functional oracle; [RECOV-010](resilience/RECOV-010.yaml) covers an authorized operation that fails or remains incomplete without meaningful user feedback. They complement DATA-001's specific partial-persistence mechanism and existing retry/duplicate patterns; they do not treat a technical signal alone as a defect.

Phase 09.6.5 adds 12 functional QA hypotheses covering contract-bound validation, audit history, scoped mutations, recurring work, parent/dependent lifecycle, supported reporting groups, resource cleanup, owner-scoped identity, protected configuration, upgrade preservation, record visibility and no-op application. See the [catalog expansion and validation report](../../docs/KNOWLEDGE_CATALOG_EXPANSION.md). All new entries remain `needs_human_review`.

TASK-080 added specialized mechanisms such as [STATE-014](state_workflow/STATE-014.yaml), [UI-009](ui_accessibility/UI-009.yaml), [UI-010](ui_accessibility/UI-010.yaml) and [UI-011](ui_accessibility/UI-011.yaml), and recorded the decision for every earlier pattern in the [TASK-080 catalog notes](../../docs/KNOWLEDGE_TASK_080.md). New and changed entries remain `needs_human_review`.

Use the [pattern template](../schemas/pattern-template.yaml) and [schema guide](../schemas/README.md). [Review rubric](../../docs/KNOWLEDGE_REVIEW.md)
