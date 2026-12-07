# Defect patterns

Find an entry by its primary category directory and stable ID. Secondary categories and applicability dimensions describe additional contexts independently of storage.

[DATA-001](data_integrity/DATA-001.yaml) separates a write acknowledgment from a durable read. [RACE-006](concurrency_timing/RACE-006.yaml) models competing decisions for the same slot. [SYNC-005](integration/SYNC-005.yaml) examines a cursor that advances beyond undelivered work.

Runtime observability adds two distinct resilience leads: [RECOV-009](resilience/RECOV-009.yaml) compares transport success with the application result and functional oracle; [RECOV-010](resilience/RECOV-010.yaml) covers an authorized operation that fails or remains incomplete without meaningful user feedback. They complement DATA-001's specific partial-persistence mechanism and existing retry/duplicate patterns; they do not treat a technical signal alone as a defect.

Use the [pattern template](../schemas/pattern-template.yaml) and [schema guide](../schemas/README.md). [Review rubric](../../docs/KNOWLEDGE_REVIEW.md)
