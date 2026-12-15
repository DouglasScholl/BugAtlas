# Fase I3/I4: comparação antes/depois
Fixtures fictícias (`scenarios.py`); `before.json` capturado antes da mudança, `after.json` depois (`dump.py`). A comparação lê **conteúdo** (título, procedimento, oráculo). A pontuação é só contexto, não é evidência.

## totals_diverge: antes 3 → depois 2

### Antes
- **Explore whether the observed shared data relationship remains consistent.** (relationship, ready)
  - Procedimento: Exercise the observed shared data path with synthetic or otherwise authorized state. | Compare the cited values, states, or handoff result across the relationship endpoints. | Cover every related surface: depot/dashboard/read; depot/data_table/read.
  - Oráculo: Compare observed outputs or state across the cited relationship; do not classify a difference as a defect without a stated requirement.
- **Check data consistency across views for Parcel list total, Dashboard parcel total.** (invariant, context_discovery)
  - Procedimento: Compare equivalent reads across the cited views. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Read the same explicitly identified entity through each observed view and compare the same attribute after a documented save or refresh.
- **Check equivalent operation consistency for Parcel list total, Dashboard parcel total.** (invariant, context_discovery)
  - Procedimento: Perform the equivalent operations on comparable synthetic state and compare results. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Compare outcomes only for operations observed to express the same user intent on the same entity and condition.

### Depois
- **Investigate why Parcel list total and Dashboard parcel total show different values (120 vs 118).** (relationship, ready)
  - Procedimento: Start from the observed facts: "Parcel list total" (value 120); "Dashboard parcel total" (value 118). | Record the criteria, filters, period and refresh state each surface shows, using only what the application displays. | Reproduce both readings with controlled synthetic data whose expected count is known by construction, varying one criterion at a time. | Do not decide which value is correct without a stated requir
  - Oráculo: Both surfaces agree under the same visible criteria, or the application states why they differ. A difference is reportable only if a stated requirement or on-screen definition says they must agree.
- **Check data consistency across views for Parcel list total, Dashboard parcel total.** (invariant, context_discovery)
  - Procedimento: Start from the observed facts: "Parcel list total" (value 120); "Dashboard parcel total" (value 118). | Compare equivalent reads across the cited views. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Read the same explicitly identified entity through each observed view and compare the same attribute after a documented save or refresh.

## criteria_differ: antes 3 → depois 2

### Antes
- **Explore whether the observed shared data relationship remains consistent.** (relationship, ready)
  - Procedimento: Exercise the observed shared data path with synthetic or otherwise authorized state. | Compare the cited values, states, or handoff result across the relationship endpoints. | Cover every related surface: depot/dashboard/read; depot/report/read.
  - Oráculo: Compare observed outputs or state across the cited relationship; do not classify a difference as a defect without a stated requirement.
- **Check data consistency across views for Shipment report, Shipment dashboard.** (invariant, context_discovery)
  - Procedimento: Compare equivalent reads across the cited views. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Read the same explicitly identified entity through each observed view and compare the same attribute after a documented save or refresh.
- **Check equivalent operation consistency for Shipment report, Shipment dashboard.** (invariant, context_discovery)
  - Procedimento: Perform the equivalent operations on comparable synthetic state and compare results. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Compare outcomes only for operations observed to express the same user intent on the same entity and condition.

### Depois
- **Check whether Shipment report and Shipment dashboard apply different criteria to shared data.** (relationship, ready)
  - Procedimento: Start from the observed facts: "Shipment report" (detail: Counts only dispatched shipments); "Shipment dashboard" (detail: Counts every shipment created). | Identify the criteria each surface displays or documents (status, period, ownership) without assuming either is intended. | Use synthetic records that fall between the described criteria and observe how each surface treats them. | Record each treatment next to th
  - Oráculo: The same record is treated consistently on both surfaces, or the application states the criteria that differ. A difference is reportable only against a stated requirement.
- **Check data consistency across views for Shipment report, Shipment dashboard.** (invariant, context_discovery)
  - Procedimento: Start from the observed facts: "Shipment report" (detail: Counts only dispatched shipments); "Shipment dashboard" (detail: Counts every shipment created). | Compare equivalent reads across the cited views. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Read the same explicitly identified entity through each observed view and compare the same attribute after a documented save or refresh.

## states_inconsistent: antes 2 → depois 2

### Antes
- **Explore whether the observed state dependent operation relationship remains consistent.** (relationship, ready)
  - Procedimento: Exercise the observed state dependent operation path with synthetic or otherwise authorized state. | Compare the cited values, states, or handoff result across the relationship endpoints. | Cover every related surface: depot/data_table/read; depot/form/read.
  - Oráculo: Compare observed outputs or state across the cited relationship; do not classify a difference as a defect without a stated requirement.
- **Check state transitions for Parcel P1 on the detail page, Parcel P1 in the queue.** (invariant, context_discovery)
  - Procedimento: Exercise the cited operation from each observed source state. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Compare the attempted transition with an explicitly stated transition rule; observed transitions alone support exploratory comparison.

### Depois
- **Check why Parcel P1 on the detail page and Parcel P1 in the queue show different states.** (relationship, ready)
  - Procedimento: Start from the observed facts: "Parcel P1 on the detail page" (state delivered); "Parcel P1 in the queue" (state in_transit). | Reproduce the transition behind each observed state with synthetic data, recording every intermediate state. | Refresh each surface after the transition completes and compare the states shown.
  - Oráculo: After a completed transition every surface shows the same state, unless the application documents a delay or a per-view meaning.
- **Check state transitions for Parcel P1 on the detail page, Parcel P1 in the queue.** (invariant, context_discovery)
  - Procedimento: Start from the observed facts: "Parcel P1 on the detail page" (state delivered); "Parcel P1 in the queue" (state in_transit). | Exercise the cited operation from each observed source state. | Record the before state, action, after state, and sanitized evidence references. | Report an unexpected difference as a finding only when the stated oracle supports it.
  - Oráculo: Compare the attempted transition with an explicitly stated transition rule; observed transitions alone support exploratory comparison.

## similar_components: antes 1 → depois 2

### Antes
- **Check whether displayed filters diverge from applied query.** (catalog, ready)
  - Procedimento: Using existing authorized rows, apply a filter with identifiable matches and nonmatches. | Compare the active criterion with returned rows, then clear it and verify the baseline returns after settling.
  - Oráculo: Every displayed active filter agrees with the effective result predicate.

### Depois
- **Compare data table filter across 2 contexts whose observed behavior differs.** (relationship, ready)
  - Procedimento: Start from the observed facts: "Parcel filter by status" (detail: Filter keeps the page number); "Invoice filter by status" (detail: Filter resets to page one). | Run the same steps in each context with equivalent synthetic data. | Record each result next to the observed behavior quoted above.
  - Oráculo: Equivalent input gives equivalent results in each context, unless a context states a different rule.
- **Check whether displayed filters diverge from applied query. (observed: "Parcel filter by status")** (catalog, ready)
  - Procedimento: Start from the observed context: "Parcel filter by status" (detail: Filter keeps the page number). | Using existing authorized rows, apply a filter with identifiable matches and nonmatches. | Compare the active criterion with returned rows, then clear it and verify the baseline returns after settling.
  - Oráculo: Every displayed active filter agrees with the effective result predicate. Baseline observed: "Parcel filter by status" (detail: Filter keeps the page number); the expected value is unknown unless a requirement is cited.

## simple_consistent: antes 2 → depois 2

### Antes
- **Check whether displayed filters diverge from applied query.** (catalog, ready)
  - Procedimento: Using existing authorized rows, apply a filter with identifiable matches and nonmatches. | Compare the active criterion with returned rows, then clear it and verify the baseline returns after settling.
  - Oráculo: Every displayed active filter agrees with the effective result predicate.
- **Check whether null sort direction violates placement policy.** (catalog, ready)
  - Procedimento: Use existing fixture rows containing missing, zero and nonzero values, and verify the documented placement policy. | Sort in both directions and compare null placement and visible row identities with that policy.
  - Oráculo: Compare each direction against the declared null positioning independently of numeric comparison.

### Depois
- **Check whether displayed filters diverge from applied query. (observed: "Parcel filter by status")** (catalog, ready)
  - Procedimento: Start from the observed context: "Parcel filter by status" (detail: Rows match the chosen status). | Using existing authorized rows, apply a filter with identifiable matches and nonmatches. | Compare the active criterion with returned rows, then clear it and verify the baseline returns after settling.
  - Oráculo: Every displayed active filter agrees with the effective result predicate. Baseline observed: "Parcel filter by status" (detail: Rows match the chosen status); the expected value is unknown unless a requirement is cited.
- **Check whether null sort direction violates placement policy. (observed: "Parcel sort by date")** (catalog, ready)
  - Procedimento: Start from the observed context: "Parcel sort by date" (detail: Rows follow the date order). | Use existing fixture rows containing missing, zero and nonzero values, and verify the documented placement policy. | Sort in both directions and compare null placement and visible row identities with that policy.
  - Oráculo: Compare each direction against the declared null positioning independently of numeric comparison. Baseline observed: "Parcel sort by date" (detail: Rows follow the date order); the expected value is unknown unless a requirement is cited.

## Leitura

| Cenário | Antes | Depois |
|---|---|---|
| 1 totais divergentes | receitas genéricas de "consistência" | hipótese cita os dois valores observados (120 vs 118); não decide qual está certo |
| 2 critérios distintos | genérica | cita as duas descrições; requisito marcado como desconhecido |
| 3 estados | genérica | cita os dois estados da mesma entidade; invariante de transição mantida como complemento |
| 4 componentes parecidos | 1 receita de catálogo | contraste entre contextos + checagem básica mantida e contextualizada |
| 5 sistema simples | 2 receitas | nenhuma contradição inventada; só checagens básicas, com a linha de base observada e valor esperado "desconhecido" |

Diversidade: títulos e procedimentos distintos em todos os cenários (testado). Redundância: restatements `equivalent_operations` e candidatos relacionais genéricos cobertos por uma divergência são suprimidos; `view_consistency` e invariantes de estado ficam como complementos.

## Orçamentos

Todos mantidos. Único ajuste: o *brief* da shortlist (título 120→105 chars, check 180→165) porque o texto contextual levou o limite 5 a 2567 B (>2500) e dois briefs a 455 B (>450). O detalhe completo não foi encurtado. Schemas de saída 5989/6000 (inalterado); `test_routine_budgets` passa.
