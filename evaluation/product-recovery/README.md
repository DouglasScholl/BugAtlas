# Product recovery · before/after journeys (TASK-068)

Run from the repository root (the old checkout is any worktree at the base commit):

```bash
python evaluation/product-recovery/journeys.py --checkout . --out evaluation/product-recovery/after.json
```

```bash
python evaluation/product-recovery/journeys.py --checkout /path/to/base --out evaluation/product-recovery/before.json
```

`before.json` was produced on base `6641ca0`, `after.json` on this branch. Both run the
`routine-3` profile over real STDIO on temporary SQLite stores, with the
[fictional scenarios](scenarios.json): an S4 replay (e-commerce), helpdesk, a defensive
network-policy console in a simulated lab, and two **held-out** domains absent from the
catalog (library lending, clinic scheduling). The scripted agent drops keys a tool does not
publish and, after a rejection, tries the scenario's documented fallback (catalog words,
fewer vetoes, a catalog relation kind). No real service, credential or network is used.

## Contract friction

| Journey | Calls before → after | Rejected | Operator escalations | Bytes before → after |
| --- | ---: | ---: | ---: | ---: |
| ecommerce-s4-replay | 13 → 10 | 3 → 0 | 1 → 0 | 13,163 → 13,768 |
| helpdesk-sla | 9 → 7 | 2 → 0 | 1 → 0 | 8,155 → 10,053 |
| network-policy-defensive | 8 → 6 | 2 → 0 | 1 → 0 | 7,667 → 8,827 |
| library-held-out | 8 → 6 | 2 → 0 | 1 → 0 | 7,012 → 6,551 |
| clinic-held-out | 8 → 6 | 2 → 0 | 1 → 0 | 8,639 → 7,618 |

Before, every journey started with `invalid_scope` classed `authorization` and
`requires_operator: true` for a component word (`api`, `ticket_list`, `rule_editor`…).
The only way forward was the fallback, which in the S4 replay **dropped the vetoes
"refund in production" and "real payment"** — the safety cost the pilot agent faced.
After, the same wording starts; own terms are exact grants, every veto is kept
(`refund_in_production`, `scan_external_hosts`, `email_customers`…) and `notes` say so.
Bytes rise where the shortlist now carries more and richer candidates and the `context`
block; they fall where retries disappear.

## Legitimate restrictions

| Case | Before | After |
| --- | --- | --- |
| Grant equals veto (`delete`) | rejected, operator | rejected `authorization_conflict`, agent-correctable |
| Grant contains own veto (`purge orders` vs `purge`) | rejected (`invalid_scope`) | rejected `authorization_conflict` |
| Own veto with unrelated grant (`wipe archives`) | rejected | accepted, veto kept and enforced |
| Excluded target in plan | rejected | rejected `authorization_conflict` |

## Outcomes and counts (S4 replay)

| | Before | After |
| --- | --- | --- |
| Blocked outcome with evidence, as recorded | `not_evaluated`, evidence `missing` | `blocked`, evidence `unverified` |
| Finish investigations | `not_evaluated: 1, passed: 1` | `blocked: 1, passed: 1` |
| Finish evidence | `unverified: 1`, `content_inspected: 0` | `unverified: 2`; `explored` observations 4, relations 2, offered 6, offers_investigated 2 |
| Relation `equivalent_paths` / cross-batch key | rejected (`invalid_arguments`, `invalid_relationship_reference`) | saved |

## Suggestion content (last shortlist)

S4 replay, before: six candidates, all restating the observations — "Check whether …",
"Check data consistency across views …", "Check equivalent operation consistency …"
(twice each). The 100.00 vs 90.00 difference between two endpoints of one component was
not named. After: "Investigate why GET /orders list shows order 17 total 100.00 and
GET /orders/17 shows total 90.00…", the same for the invoice endpoint, plus domain
hypotheses ECOM "The order total may not reconcile with its lines, discounts, taxes and
shipping" and UNIV "A counter, total or report may disagree with the items it
summarizes". `context` lists open questions ("Are discounts applied before or after tax
and shipping?") as questions, not requirements.

Helpdesk, after: the SLA 4 h vs 8 h divergence plus HELP rules on reopen-after-reply, SLA
pause/recompute on status/priority change and reassignment to an owner who cannot see
the ticket. Before: one candidate.

Network (simulated), after: configuration-vs-behavior check on the saved rule and the
simulated log, plus NET/SEC rules on rule shadowing, dangling references and
interface-vs-applied configuration drift. Before: one candidate.

Held-out library and clinic: only `universal` is active, the declared domain is reported
as `unrecognized`, and no library or clinical rule is asserted. Clinic still shows four
generic relation candidates for one `sequence` relation (one "equivalent operation"
restatement remains) — the double booking is not specifically named without a domain.

After a pass on a domain candidate whose first case was cited by ID, the follow-up
offers only the remaining, distinct comparisons.

## Limits

- Scripted agent, synthetic fixtures. This shows contract friction and suggestion content
  on these inputs; it does not show what a real agent finds in a real product. A real
  pilot on routine-3 is needed (see the handoff).
- Domain inference is lexical (≥2 distinct signals); declared domains are more reliable.
- Evidence stays `unverified` because fixture labels are not saved artifacts; association
  is not inspection.
