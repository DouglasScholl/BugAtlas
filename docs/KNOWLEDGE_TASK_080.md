# TASK-080 catalog decisions

This note records the implementation decision for every pattern and heuristic that existed before TASK-080, plus the new entries. Research labels are recommendations. A deviation is named in the decision column. New and changed records remain `needs_human_review`.

Catalog after this change: 130 patterns, 26 heuristics, taxonomy `1.0.0`. Historical IDs were preserved. No ID was reused for a different meaning.

## Original patterns

| ID | Research | Decision | Note |
| --- | --- | --- | --- |
| RULE-001 | GENERALIZE | GENERALIZE | Domains now include generic_web; rounding stage stays transversal. |
| RULE-002 | GENERALIZE | GENERALIZE | Precedence wording no longer requires commerce terms. |
| RULE-003 | SPECIALIZE | SPECIALIZE | Kept ecommerce; ordinary quantity wording is not enough. |
| RULE-004 | KEEP | KEEP | No functional catalog change. |
| RULE-005 | GENERALIZE | GENERALIZE | Effective population is no longer erp-only. |
| RULE-006 | GENERALIZE | KEEP+SPECIALIZE | Research asked to GENERALIZE. Kept ecommerce because the oracle is a historical amount; added an exclusion for ordinary settings edits. |
| RULE-007 | KEEP | KEEP | No functional catalog change. |
| RULE-008 | KEEP | IMPROVE | Conversion direction kept specialized; investigation steps tightened. |
| RULE-009 | GENERALIZE | SPECIALIZE | Research asked to GENERALIZE. Kept ecommerce and refund/reversal facts; configuration discard is excluded. |
| RULE-010 | KEEP | KEEP | No functional catalog change. |
| RULE-011 | KEEP | KEEP | No functional catalog change. |
| RULE-012 | IMPROVE | IMPROVE | Supported grouping failure rewritten with a clearer oracle. |
| RACE-001 | KEEP | IMPROVE | Late response enriched; ID kept. TASK-080B: ordinary UI steps first; holding a response is conditional, otherwise record "not exercised". |
| RACE-002 | MERGE | KEEP+LINK | Research asked to MERGE with RECOV-001. Repeated submit and lost-ack retry remain distinct; IDs preserved and cross-linked. |
| RACE-003 | KEEP | GENERALIZE | TASK-080B: `generic_web` domain added after the review cases. |
| RACE-004 | KEEP | KEEP | No functional catalog change. |
| RACE-005 | KEEP | KEEP | No functional catalog change. |
| RACE-006 | KEEP | KEEP | No functional catalog change. |
| RACE-007 | KEEP | IMPROVE | Autosave overwrite enriched for edits during a pending save. TASK-080B: same conditional wording as RACE-001. |
| RACE-008 | KEEP | KEEP | No functional catalog change. |
| DATA-001 | IMPROVE | IMPROVE | Partial persistence wording improved; RP-0041 folded here instead of a new ID. |
| DATA-002 | KEEP | KEEP | No functional catalog change. |
| DATA-003 | KEEP | IMPROVE | Restore child-link investigation enriched. |
| DATA-004 | IMPROVE | IMPROVE | Stale derived total trigger improved. |
| DATA-005 | KEEP | KEEP | No functional catalog change. |
| DATA-006 | KEEP | IMPROVE | History label investigation enriched. |
| DATA-007 | KEEP | KEEP | No functional catalog change. |
| DATA-008 | IMPROVE | IMPROVE | Clone sharing plus internal references after reopen. |
| DATA-009 | KEEP | KEEP | No functional catalog change. |
| DATA-010 | KEEP | IMPROVE | Snapshot comparison across views tightened. |
| DATA-011 | KEEP | KEEP | No functional catalog change. |
| DATA-012 | KEEP | KEEP | No functional catalog change. |
| DATA-013 | DOWNRANK | DOWNRANK | lower_priority; still available when audit history is in scope. |
| DATA-014 | IMPROVE | IMPROVE | Parent lifecycle provenance improved; independent child close moved to STATE-014. |
| DATA-015 | KEEP | KEEP | No functional catalog change. |
| DATA-016 | DOWNRANK | DOWNRANK | Upgrade preservation is rarely in budget; lower_priority. |
| TIME-001 | GENERALIZE | GENERALIZE | Local-day filter now includes generic_web. |
| TIME-002 | KEEP | KEEP | No functional catalog change. |
| TIME-003 | KEEP | KEEP | No functional catalog change. |
| TIME-004 | KEEP | IMPROVE | Weekly recurrence investigation tightened. |
| TIME-005 | KEEP | KEEP | No functional catalog change. |
| TIME-006 | KEEP | IMPROVE | Localized decimal parsing kept; wording improved. |
| TIME-007 | IMPROVE | IMPROVE | All-day date exclusions improved. |
| TIME-008 | KEEP | KEEP | No functional catalog change. |
| FILE-001 | KEEP | KEEP | No functional catalog change. |
| FILE-002 | DOWNRANK | DOWNRANK | Header mapping lower_priority when import is already described. |
| FILE-003 | KEEP | IMPROVE | Export/reimport identity cycle enriched. |
| FILE-004 | KEEP | KEEP | No functional catalog change. |
| FILE-005 | KEEP | KEEP | No functional catalog change. |
| INPUT-001 | DYNAMIC | DYNAMIC | Whitespace check kept as lower_priority; session limits can derive it. |
| INPUT-002 | KEEP | IMPROVE | Dependent field now asks for a durable reread after the parent changes. |
| INPUT-003 | KEEP | KEEP | No functional catalog change. |
| INPUT-004 | DYNAMIC | DYNAMIC | Boundary inclusivity lower_priority when the requirement is already observed. |
| INPUT-005 | KEEP | KEEP | No functional catalog change. |
| INPUT-006 | KEEP | KEEP | No functional catalog change. |
| INPUT-007 | KEEP | KEEP | No functional catalog change. |
| INPUT-008 | DYNAMIC | DYNAMIC | Stale validation error lower_priority as a conventional form check. |
| INPUT-009 | KEEP | KEEP | No functional catalog change. |
| INPUT-010 | KEEP | KEEP | No functional catalog change. |
| INPUT-011 | DOWNRANK | DOWNRANK | Invalid request vs server failure lower_priority. |
| SYNC-001 | KEEP | KEEP | No functional catalog change. |
| SYNC-002 | KEEP | KEEP | No functional catalog change. |
| SYNC-003 | KEEP | KEEP | No functional catalog change. |
| SYNC-004 | KEEP | KEEP | No functional catalog change. |
| SYNC-005 | KEEP | KEEP | No functional catalog change. |
| ROLE-001 | SPECIALIZE | SPECIALIZE | Requires a documented permission matrix and authorized roles. |
| ROLE-002 | SPECIALIZE | SPECIALIZE | Context switch only with authorized profiles. |
| ROLE-003 | KEEP | KEEP | No functional catalog change. |
| ROLE-004 | KEEP | KEEP | No functional catalog change. |
| ROLE-005 | SPECIALIZE | SPECIALIZE | Field redaction only with a matrix. |
| ROLE-006 | KEEP | KEEP | No functional catalog change. |
| ROLE-007 | SPECIALIZE | SPECIALIZE | Masking only; no secret extraction. |
| ROLE-008 | SPECIALIZE | SPECIALIZE | Read scope only with legitimate profiles and synthetic data. |
| RECOV-001 | MERGE | KEEP+LINK | See RACE-002. Lost acknowledgment remains a distinct retry mechanism. |
| RECOV-002 | KEEP | KEEP | No functional catalog change. |
| RECOV-003 | KEEP | KEEP | No functional catalog change. |
| RECOV-004 | KEEP | KEEP | No functional catalog change. |
| RECOV-005 | KEEP | KEEP | No functional catalog change. |
| RECOV-006 | KEEP | KEEP | No functional catalog change. |
| RECOV-007 | KEEP | KEEP | No functional catalog change. |
| RECOV-008 | KEEP | KEEP | No functional catalog change. |
| RECOV-009 | IMPROVE | IMPROVE | Transport success vs application result; optimistic UI without persistence included. |
| RECOV-010 | DYNAMIC | DYNAMIC | Missing feedback lower_priority as a conventional completion check. |
| RECOV-011 | INVESTIGATE | INVESTIGATE | Residual resources often unobservable; kept with lower_priority pending stronger evidence. |
| RECOV-012 | KEEP | KEEP | No functional catalog change. |
| SEARCH-001 | DOWNRANK | DOWNRANK | Visible filter vs query lower_priority. |
| SEARCH-002 | KEEP | KEEP | No functional catalog change. |
| SEARCH-003 | KEEP | KEEP | No functional catalog change. |
| SEARCH-004 | DYNAMIC | DYNAMIC | Union vs intersection lower_priority when filters are already described. |
| SEARCH-005 | KEEP | KEEP | No functional catalog change. |
| SEARCH-006 | KEEP | IMPROVE | Bulk selection after filter change enriched. |
| SEARCH-007 | GENERALIZE | GENERALIZE | Facet counts no longer ecommerce-only. |
| SEARCH-008 | KEEP | KEEP | No functional catalog change. |
| STATE-001 | DOWNRANK | DOWNRANK | Approval from a terminal state lower_priority when the state is visible. |
| STATE-002 | KEEP | KEEP | No functional catalog change. |
| STATE-003 | KEEP | KEEP | No functional catalog change. |
| STATE-004 | KEEP | KEEP | No functional catalog change. |
| STATE-005 | KEEP | KEEP | No functional catalog change. |
| STATE-006 | KEEP | KEEP | No functional catalog change. |
| STATE-007 | KEEP | IMPROVE | TASK-080B: `generic_web` domain added; the first step now requires a documented decision before reopening. A presumption gate keeps it away from contexts with no approval or review evidence. |
| STATE-008 | KEEP | KEEP | No functional catalog change. |
| STATE-009 | KEEP | KEEP | No functional catalog change. |
| STATE-010 | GENERALIZE | GENERALIZE | Cancel leaving downstream work is no longer saas-only. |
| STATE-011 | DOWNRANK | IMPROVE | Research asked to DOWNRANK. Nested dirty state kept at normal priority because silent loss of child edits is easy to miss. |
| STATE-012 | KEEP | KEEP | No functional catalog change. |
| STATE-013 | KEEP | KEEP | No functional catalog change. |
| UI-001 | DOWNRANK | DOWNRANK | Focus after modal lower_priority; accessibility coverage kept. |
| UI-002 | DOWNRANK | DOWNRANK | Focus in inactive background lower_priority. |
| UI-003 | DOWNRANK | DOWNRANK | Accessible name vs label lower_priority. |
| UI-004 | DOWNRANK | DOWNRANK | Unannounced async status lower_priority. |
| UI-005 | KEEP | KEEP | No functional catalog change. |
| UI-006 | DOWNRANK | DOWNRANK | Zoom concealing action lower_priority. |
| UI-007 | DOWNRANK | DOWNRANK | Color-only selection lower_priority. |
| UI-008 | KEEP | KEEP | No functional catalog change. |

## Heuristics

| ID | Research | Decision |
| --- | --- | --- |
| HEUR-001 | KEEP | KEEP |
| HEUR-002 | IMPROVE | IMPROVE: one-variable comparison now notes interaction effects. |
| HEUR-003 | KEEP | KEEP |
| HEUR-004 | KEEP | KEEP |
| HEUR-005 | KEEP | KEEP |
| HEUR-006 | KEEP | KEEP |
| HEUR-007 | DYNAMIC | IMPROVE: boundary sampling stays, with the observed unit named. Not removed, because the session does not always store the neighbor values. |
| HEUR-008 | KEEP | KEEP |
| HEUR-009 | KEEP | KEEP |
| HEUR-010 | KEEP | KEEP |
| HEUR-011 | KEEP | KEEP |
| HEUR-012 | IMPROVE | IMPROVE: asks for one concrete pair of factors. |
| HEUR-013 | KEEP | KEEP |
| HEUR-014 | KEEP | KEEP |
| HEUR-015 | KEEP | KEEP |
| HEUR-016 | KEEP | KEEP |
| HEUR-017 | KEEP | KEEP |
| HEUR-018 | KEEP | KEEP |
| HEUR-019 | KEEP | KEEP |
| HEUR-020 | KEEP | KEEP |
| HEUR-021 | IMPROVE | IMPROVE: prioritize by consequence in this application, without pushing registration work. |
| HEUR-022 | KEEP | KEEP |
| HEUR-023 | KEEP | KEEP |
| HEUR-024 | KEEP | KEEP |
| HEUR-025 | SPECIALIZE | SPECIALIZE: only with documented roles and authorized synthetic accounts. |
| HEUR-026 | KEEP | KEEP |

## Group A candidates

| Candidate | Decision |
| --- | --- |
| RP-0002 | New STATE-014 |
| RP-0005 | New STATE-015 |
| RP-0008 | New TIME-009 |
| RP-0013 | New DATA-017 |
| RP-0016 | New DATA-018 |
| RP-0020 | New RULE-013 |
| RP-0027 | New SEARCH-009; cost is higher because a second context is required. |
| RP-0029 | New DATA-019 |
| RP-0038 | New RECOV-013 |
| RP-0041 | Enriched DATA-001; no new ID. |
| RP-0042 | New DATA-020 |
| RP-0048 | New DATA-021 |
| RP-0056 | New TIME-010 |
| RP-0060 | New TIME-011, scheduling only. |

## Group B

Each of the 22 group B candidates was reviewed against the named catalog record. Enrichment was applied only when the existing mechanism matched. A KEEP decision means the current record already covered the candidate.

| Candidate | Catalog | Decision |
| --- | --- | --- |
| RP-0001 | DATA-014 | IMPROVE. Parent lifecycle wording covers residual dependents. |
| RP-0003 | DATA-008 | IMPROVE. Clone wording includes internal references after reopen. |
| RP-0009 | TIME-007 | IMPROVE. All-day and civil-date exclusions tightened. |
| RP-0010 | FILE-003 | IMPROVE. Export and reimport identity cycle added. |
| RP-0011 | RULE-005 | GENERALIZE. Effective population is no longer erp-only. |
| RP-0014 | DATA-003 | IMPROVE. Restore child-link investigation tightened. DATA-009 already covers promised metadata. |
| RP-0017 | STATE-010 | GENERALIZE. Cancel leaving downstream work is no longer saas-only. |
| RP-0018 | DATA-004 | IMPROVE. Stale derived total trigger rewritten. |
| RP-0019 | DATA-001 | IMPROVE. Partial persistence wording covers form and server divergence. |
| RP-0021 | DATA-002 | KEEP. Partial update already preserves omitted fields. |
| RP-0026 | RULE-005 | GENERALIZE. Cancelled or reopened rows stay inside the population rule. |
| RP-0030 | INPUT-002 | IMPROVE. Dependent field now asks for a durable reread. Hidden conditional submit stays with this record. |
| RP-0031 | SEARCH-006 | IMPROVE. Bulk selection after a filter change was already the mechanism and was enriched. |
| RP-0032 | INPUT-003 | KEEP. Null and zero already remain distinct. |
| RP-0033 | TIME-001 | GENERALIZE. Local-day filter now includes generic_web. |
| RP-0034 | DATA-010 | IMPROVE. Snapshot comparison across views tightened. |
| RP-0036 | DATA-006 | IMPROVE. History label investigation now asks for the event-time value. |
| RP-0040 | TIME-006 | IMPROVE. Localized decimal parsing wording improved. |
| RP-0046 | none | Deferred. Preview changing state or showing a stale version had no matching record and was not given a new ID in this change. |
| RP-0050 | RACE-001 | IMPROVE. Late response wording covers a newer result replaced by an older one. |
| RP-0051 | RACE-005 | KEEP. Overlapping job runs already cover an exceeded active-run limit. |
| RP-0052 | DATA-010 | IMPROVE. Displayed state versus executor state stays a snapshot comparison. |

## Group C

| Candidate | Decision |
| --- | --- |
| RP-0007 | Stayed with TIME-004. TIME-004 investigation was tightened; no monthly-recurrence ID was added. |
| RP-0039 | Stayed with specialized RULE-008. Conversion direction remains specialized. |
| RP-0049 | Implemented as the SEARCH-007 generalization. |
| RP-0053 | Stayed with RULE-005. Inventory wording was not split into a new ID. |
| RP-0054 | Stayed with ecommerce RULE-002. The generalized precedence record still covers the mechanism when commerce facts are present. |

Group E conventional checks were not added as new patterns. Group F holds were not implemented: RP-0004, RP-0006, RP-0025, RP-0028, RP-0037, RP-0044, RP-0045, RP-0055, RP-0058, RP-0059.

## UI/UX mechanisms

| Mechanism | Decision |
| --- | --- |
| UI-01 residual form state | New UI-009 |
| UI-02 stale row action | New UI-010 |
| UI-03 recycled dialog target | Covered by UI-010 confirmation step |
| UI-04 edit during autosave | Enriched RACE-007 |
| UI-05 stale rename response | Enriched RACE-001 |
| UI-06 incompatible dependent field | Enriched INPUT-002 |
| UI-07 confirmation target changed | Covered by UI-010 |
| UI-08 leave with pending edits | Enriched STATE-011 |
| UI-09 nested Escape | New UI-011 |
| UI-10 optimistic state without persistence | Enriched RECOV-009 |

No new pattern depends only on E3, E4 or E5 evidence. Production records do not name the local lab.

TASK-080B review findings, metrics and limits are in [TASK_080B_REVIEW.md](TASK_080B_REVIEW.md). STATE-014 also requires the `hierarchical_relationships` capability.
