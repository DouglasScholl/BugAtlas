# Retrospectiva técnica do Pilot 04

**Fase:** 09.4.10.1 — auditoria e planejamento
**Revisão BugAtlas:** `1c15e34a872c8b7eea1041b5431f9613c142e4e0`
**Sessão:** `SES-aee1ced99a3448c2b47d8ac270492d4e`
**Pré-flight:** `SES-4ce3d2343ad1475fa48691bca94542c4`
**Status:** somente análise e documentação; nenhum comportamento de runtime foi alterado.

## Escopo e método

Foram consultados o código e os contratos do BugAtlas na revisão acima, as instruções e os documentos de estado do repositório e os bancos locais de sessões e telemetria do Pilot 04. Os dois SQLite foram abertos com URI `mode=ro` e `PRAGMA query_only=ON`. Nenhum dado foi escrito. O estado persistido informa zero eventos truncados, zero falhas de gravação, 27 eventos e zero medições externas. O banco de sessões contém duas sessões, 20 observações e quatro relacionamentos para a sessão do piloto, e zero investigações e findings.

Não foram acessados o aplicativo-alvo, seu código, bancos, definições de defeitos ou ground truth. Não houve retomada de sessão nem uso de navegador. Os payloads originais das chamadas não estão retidos pela telemetria; portanto, os motivos de rejeições históricas só são atribuídos quando a evidência persistida e o contrato sustentam a conclusão. A inspeção de contratos e os testes sintéticos existentes descrevem o servidor atual nessa revisão, não reconstruções exatas de chamadas históricas.

## Resumo dos resultados

| Evidência | Resultado persistido ou fornecido |
| --- | ---: |
| Chamadas BugAtlas observadas no servidor durante o piloto | 24 |
| Chamadas aceitas / rejeitadas | 13 / 11 |
| Falhas de inicialização sem sessão | 4: três autônomas e uma assistida |
| Inicializações assistidas | uma falha e uma bem-sucedida |
| Chamadas Playwright reportadas pelo agente | 63 |
| Inconsistência funcional reproduzida e reportada pelo agente | 1 |
| Findings registrados / chamadas `record_outcomes` | 0 / 0 |
| Revisão e estado finais | revisão 9, `completed` |
| Oportunidade reportada como `out_of_scope` | 1 |

As 63 chamadas Playwright e a inconsistência são medidas ou relatos do agente, não eventos observados no banco de telemetria do servidor. A inconsistência não foi comparada a ground truth.

## Causas confirmadas, prováveis e perguntas abertas

### Causas confirmadas

- A condição registrada no contexto não consta na allowlist de condições autorizadas. `SessionScope.permits` exige que toda condição não nula apareça em `target.conditions`; lista vazia não é curinga.
- A descoberta de componentes estava habilitada, mas cobre componentes novos dentro das operações autorizadas. Ela não autoriza condições, operações ou alvos novos.
- O estado final persistido contém 20 observações e quatro relacionamentos, mas nenhuma investigação ou finding. Sem investigação persistida e em progresso, `record_outcomes` não tem um identificador elegível para registrar um resultado.
- O banco preservou 27 eventos sem indicação de truncamento ou falha de gravação. Vinte eventos do piloto têm associação à sessão; quatro falhas de `start_exploration` não têm sessão porque a sessão ainda não existia.
- Os 11 eventos rejeitados têm `response_bytes=NULL`. O contador e as requisições foram persistidos; o corpo de erro serializado pelo SDK fora do limite de despacho do BugAtlas não foi medido.
- A resposta final não incluiu resumo de telemetria embora os eventos estivessem persistidos: `finish_exploration` monta seu relatório sem anexar `TelemetrySummary`. O caminho de checkpoint/relatório de baixo nível faz essa anexação; o wrapper high-level de finalização não.

### Causas prováveis

- A incompatibilidade de inicialização pode estar na representação de schemas complexos pelo cliente Codex. `start_exploration` anuncia regras condicionais com `allOf`, `if`/`then`, `not` e `anyOf`, além de definições aninhadas. O padrão temporal — quatro inicializações rejeitadas, seguidas de uma inicialização assistida aceita — é compatível com dificuldade de construir o envelope ou os campos condicionais. É apenas uma hipótese: a telemetria salva nome, resultado e tamanho, não os argumentos nem a forma que o cliente tentou enviar.
- A condição de disponibilidade pode ter sido interpretada como descrição livre, e não como parte executável da superfície autorizada. O contrato exige que ela seja autorizada explicitamente, embora a mensagem de erro histórica disponível não esteja guardada para verificar se explicou isso.
- A ausência de um caminho high-level para transformar uma observação espontânea em investigação elegível provavelmente contribuiu para a lacuna entre reprodução observada e outcome. No código, a promoção automática ocorre somente quando as observações fundamentam um candidato em uma superfície já permitida.

### Perguntas abertas

- Qual foi a forma exata dos quatro requests de inicialização rejeitados e qual campo ou regra cada um violou?
- O cliente Codex da execução representou fielmente o schema publicado? Qual versão do host/SDK e qual envelope foram usados?
- Quais argumentos exatos acompanharam os cinco `explore_next` rejeitados? A evidência atual não associa cada chamada aos relatos de referências vazias, detalhes de candidato ou campos de revisão/request ID.
- O cliente enviou `request_id` junto de `observations` omitido ou nulo? Isso seria rejeitado pelo validador atual, mas não pode ser afirmado para o histórico.
- O host pode fornecer o tamanho final de respostas de erro sem guardar conteúdo sensível?

## 1. Contrato de inicialização

### Schemas e representação do cliente

O contrato high-level usa o envelope `request`. No modo `start`, exige `objective`, `scope` e `request_id`; no modo `resume`, exige `resume_session_id` e aceita apenas o modo e o digest de autorização opcional. O JSON Schema anuncia a condição com `allOf` e regras `if`/`then`/`not`/`anyOf`. O objeto inclui ainda estruturas aninhadas para escopo, alvos e observações. O cliente também precisa obedecer às restrições do servidor após a validação estrutural.

Quatro eventos `start_exploration` rejeitados não têm associação à sessão. Três correspondem às falhas autônomas e um à falha assistida relatadas; o evento seguinte é o início assistido bem-sucedido. Como a telemetria não guarda argumentos, o evento não permite identificar se o request estava sem envelope, usou campos high-level como se fossem low-level, ou violou outra validação. Logo, o comportamento do schema/servidor é confirmado; incompatibilidade específica do Codex é suspeita, não causa comprovada.

### Campos de autorização high-level e low-level

O high-level recebe `scope.statement`, `scope.environment` e `targets[].label`. O adaptador converte `statement` em charter e normaliza labels de alvo, componentes, operações e condições para IDs canônicos. O modelo low-level persiste `charter`, `scope.environment` e `targets[].id`; a resolução narrativa usa `restriction_resolution` no high-level e `narrative_resolution` no modelo de sessão. Os nomes e níveis de abstração não são intercambiáveis. A resposta de high-level fornece exemplos, mas uma representação de ferramenta que não siga o schema pode ainda mandar um ID baixo no campo de label ou usar a forma low-level de autorização.

O manifesto de autorização é `request_recorded`; seu digest preserva o conteúdo submetido, mas não é assinatura nem prova de aprovação humana. A retrospectiva não propõe inferir autorização a partir de contexto, relatos ou comportamento do cliente.

### Sanitização e diagnóstico para URL em `scope.environment`

O campo high-level `environment` usa o tipo `Term`, que passa pelo validador `sanitized`. O contrato também descreve texto sem URL, credenciais ou caracteres de controle. `scope.statement` usa validação sanitizada equivalente. O servidor não deve ecoar o valor rejeitado.

Para a violação do sanitizador, o diagnóstico high-level cai na mensagem genérica de valor incompatível com o contrato e em `the declared type and constraints`; não identifica que uma URL foi proibida nem aponta uma forma segura de corrigir `scope.environment`. A sanitização restritiva é comportamento confirmado; falta de diagnóstico acionável é confirmada no caminho de erro observado/documentado. A correção deve explicar a categoria da regra, com campo e sugestão segura, sem repetir o texto rejeitado.

## 2. Autorização e elegibilidade da oportunidade

O contexto persistido na revisão 2 contém esta superfície, reportada como `out_of_scope` pelo agente:

| Campo | Valor persistido |
| --- | --- |
| `target` | `target_0c22bbb21816` |
| `component` | `visible_business_workflows` |
| `operation` | `filter` |
| `condition` | `poltronas_availability_available_vs_unavailable` |
| `state` | `available_includes_unavailable_product` |
| `relationship` | `availability_filter_matches_displayed_stock` |
| `workflow`, `hypothesis_id` | `null` |
| `disposition` | `unexplored` |

O alvo persistido tem os mesmos `target`, `component` e operação na allowlist; `discover_components=true`; `conditions=[]`. Portanto, não foi uma divergência de normalização de componente ou operação. A falha exata é a condição não estar autorizada: `permits` aceita superfície condicionada somente quando a condição aparece em `target.conditions`. `[]` permite apenas superfície sem condição (`condition=None`). A oportunidade foi preservada no contexto, mas não passa pela checagem de elegibilidade.

Isso mantém autorização explícita. A saída segura é explicar a condição ausente e pedir ao responsável pela autorização uma atualização explícita do escopo, se essa condição estiver de fato coberta. Não adicionar allowlist implícita, não tratar descoberta de componentes como autorização de condição e não ampliar para todas as condições.

## 3. Ciclo de descoberta exploratória

Observações e relacionamentos registram evidência relatada; por si sós não são investigações nem findings. O planner só pode promover um candidato pronto quando as observações de origem identificam uma superfície autorizada única. `_candidate_surface` cruza a tupla alvo/componente/operação/condição com seeds ou superfícies de contexto que passam por `SessionScope.permits`. A superfície do filtro não passa por causa da condição ausente. Assim, ela não pode gerar uma investigação registrada e elegível por esse caminho.

O registro de outcome requer uma investigação persistida e em andamento (ou um candidato que a resposta marque `outcome_eligible=true`). A sessão terminou com zero investigações, zero findings e nenhuma chamada `record_outcomes`. Isso explica por que o agente conseguiu relatar uma reprodução, mas não podia registrar um outcome via fluxo high-level. O relatório também mostra que concluir a sessão foi possível com a limitação reconhecida; conclusão não converte a observação em resultado.

Fluxo seguro a considerar: (1) salvar a descoberta como observação com evidência sanitizada, proveniência, confiança e estado `suspected`/desconhecido; (2) separar a proposta de superfície da autorização existente; (3) solicitar atualização explícita de escopo quando necessária; (4) depois da autorização, criar investigação vinculada à superfície, com oracle, fonte, procedimento e evidências; (5) validar a reprodução na investigação; (6) gravar outcome com revisão e request ID idempotente. O fluxo deve manter suspeita e confirmação distintas, sem consulta ou inferência de ground truth.

## 4. Contrato de `explore_next`

O piloto tem cinco eventos rejeitados `explore_next`, mas os argumentos não foram retidos; portanto, nenhum evento histórico é associado a um caso específico abaixo.

| Caso reportado | Comportamento que o contrato/código permite confirmar | Limite da conclusão |
| --- | --- | --- |
| Referências de relacionamento vazias | `RelationshipDraft` aceita arrays vazios estruturalmente. Um relacionamento sem IDs/keys só passa como `inferred` com `confidence`; proveniência observada/declarada exige referências. | Não sabemos qual combinação foi enviada no piloto. |
| Pedido de detalhe de candidato | Detalhe usa o mesmo `explore_next`, com `detail_candidate_id` dentro de `request`; o ID precisa ter forma `HYP-` + 24 hex e estar no plano atual ou ser um follow-up registrado recuperável. Detalhe não aceita candidato arbitrário. | Não há payload para saber se o ID, envelope ou estado do candidato causou rejeição. |
| `observations` omitido ou `null` | Ambos são aceitos como leitura/no-op no contrato testado, desde que não venha `request_id`. | Um `request_id` com observações omitidas/nulas viola o validador e pode explicar uma rejeição; não está provado que ocorreu historicamente. |
| Revisão e request ID | Ao enviar um lote de observações, `expected_revision` e `request_id` são ambos obrigatórios. Sem lote, `request_id` deve ser omitido; revisão é opcional. | Não podemos saber se a rejeição veio de omissão, combinação indevida ou revisão obsoleta. |

Um candidato ausente do plano atual e não recuperável como follow-up registrado resulta em `candidate_not_found`; revisão de escrita obsoleta resulta em conflito de revisão. São diagnósticos diferentes e devem permanecer assim. O roadmap propõe testes STDIO em SQLite temporário para cada combinação, incluindo escrita aceita/rejeitada, detalhe atual e obsoleto, proveniência de relacionamento e idempotência. Não se afirma reprodução histórica exata.

## 5. Telemetria

### Reconciliação

| Grupo de eventos | Chamadas | Aceitas | Rejeitadas | Request bytes | Response bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pré-flight, eventos 1–3 | 3 | 3 | 0 | 378 | 15.954 |
| Pilot 04 sem sessão, eventos 4–7 | 4 | 0 | 4 | 7.667 | indisponível |
| Pilot 04 associadas à sessão, eventos 8–27 | 20 | 13 | 7 | 21.479 | 174.708 |
| Pilot 04 total, eventos 4–27 | 24 | 13 | 11 | 29.146 | 174.708 |

Os três eventos de pré-flight pertencem à sessão auxiliar `SES-4ce3d2343ad1475fa48691bca94542c4`; não são chamadas do piloto. Quatro inicializações rejeitadas ocorreram antes de existir sessão. Os 20 eventos associados cobrem 13 aceitos e sete rejeitados. Os 11 rejeitados do piloto, incluindo os quatro não atribuídos, não têm tamanho de resposta. Os eventos 1–27 somam 16 aceitos e 11 rejeitados, sem truncamento/falha de armazenamento. A tabela `reports` tem zero linhas: medições de host/agente não foram gravadas ali.

O relatório high-level final não expõe `TelemetrySummary` porque `finish_exploration` constrói `FinishResponse.report` sem enriquecer o checkpoint. O armazenamento estava íntegro. Para comparação, os wrappers MCP de checkpoint/relatório de sessão anexam o resumo. A correção deve usar um helper comum para que todos os caminhos documentados de relatório exponham o mesmo status e a mesma origem.

### Tamanhos de respostas rejeitadas

O despacho calcula `request_bytes` antes de executar o handler. Quando há exceção, grava `response_bytes=NULL`; o SDK monta o envelope de erro fora dessa fronteira. `NULL` significa não medido, não zero. O comportamento é consistente com a implementação de telemetria e explica os 11 valores ausentes; não indica falha de gravação. Uma melhoria pode medir apenas um envelope sanitizado disponível dentro do servidor ou manter explicitamente indisponível com motivo e contagem. Não reter requests, mensagens que revelem entrada, nem conteúdo bruto de respostas.

As 63 chamadas de navegador são uma medida relatada pelo agente, não inferida das 24 chamadas BugAtlas. O evento server-observed não mede Playwright nem tokens do modelo.

## 6. Eficiência das respostas

Os requests do piloto totalizam 29.146 bytes e as respostas de sucesso, 174.708 bytes. É uma razão serializada aproximada de 6,0 para 1, considerando apenas respostas medidas; não é razão de tokens, custo, latência nem qualidade. Como os corpos não foram guardados, não é possível contar duplicação exata de campos em cada resposta. Eventos aceitos de `explore_next` chegam a aproximadamente 20,9 kB; checkpoints a 13,7–14,4 kB; respostas finais a 23,8–24,2 kB. Isso aponta quais respostas devem ser medidas em fixtures futuras.

O shortlist carrega identificador e estado, mas também procedimento, oracle, pré-requisitos, até oito variações e sinais de seleção. O pedido de detalhe recupera informação de candidato novamente. Checkpoints e finalização repetem contexto, gaps, ciclo, recomendações, findings e resumo. Parte dessa repetição é útil para retomada independente; reduzir indiscriminadamente poderia omitir autorização, revisão, elegibilidade, evidência ou incerteza necessária para uma decisão segura.

Direção de eficiência: manter no shortlist apenas identidade, estado/ciclo, elegibilidade, resumo de aplicabilidade, bloqueios e esforço; recuperar procedimento completo, variações, oracle e fontes por detalhe quando selecionado. Em checkpoints, preservar revisão e status de autorização, investigações ativas/pendentes, lacunas reconhecidas, orçamento/terminação e estado de telemetria; paginar e resumir recomendações estáveis. Evitar repetir relatório completo dentro do resultado final quando uma resposta compacta mais referência de recuperação atender ao fluxo. Comparar bytes JSON e conteúdo obrigatório em jornadas sintéticas equivalentes, sem declarar economia de tokens.

## 7. Roadmap de remediação

As propostas abaixo são novas melhorias IMP-035–042; IMP-029–034 permanecem preservadas como trabalho anterior. Prioridades e dependências são de planejamento. Nenhuma proposta autoriza ampliar escopo automaticamente.

| ID / ordem | Prioridade | Evidência e dependências | Critérios de aceitação | Regressões e riscos |
| --- | --- | --- | --- | --- |
| **IMP-035 — Schemas compatíveis com clientes** | Alta, primeira | Quatro falhas de início sem args; schema de inicialização usa condicionais compostas. Depende de trace/schema versionado do cliente aprovado; pode começar com análise sintética do schema. | Documentar e validar a forma exata de chamadas e schemas publicados nos clientes suportados; preservar requisitos de start/resume, envelope e autorização; rejeição explica a combinação faltante. | Testes JSON Schema + MCP STDIO em clientes/SDKs representativos. Risco: simplificar o schema e perder uma restrição; a validação autoritativa deve continuar no servidor. |
| **IMP-036 — Descoberta explícita de condições autorizadas** | Alta, segunda | A superfície persistida usa condição fora de `conditions=[]`; componente e operação já coincidem. Sem dependência de runtime anterior; coordenar interface com IMP-035/038. | Explicar que lista vazia não autoriza condição; fornecer caminho para o responsável incluir condições precisas no escopo; condicionar descoberta continua limitada à allowlist explícita e ao alvo. | Fixtures para condição nula/autorizada/não autorizada, exclusão e recuperação. Risco: tratar “descobrir condições” como permissão aberta; proibir modo irrestrito implícito. |
| **IMP-037 — Registrar investigação espontânea** | Alta, depois de 036/038 | 20 observações, 4 relacionamentos, nenhuma investigação/finding e sem outcome elegível. Depende de elegibilidade autorizada e identificadores estáveis. | Oferecer fluxo high-level para descoberta ad hoc que preserve proveniência, evidência, oracle e validação; fora de escopo permanece proposta não acionável até atualização explícita; suspeita não vira finding confirmado automaticamente. | Testes STDIO/SQLite de permissão, ciclo de investigação, revisão/idempotência, evidência opaca, recovery e finding com fonte literal. Risco: confundir hipótese com autorização ou ground truth. |
| **IMP-038 — Confiabilidade do contrato `explore_next`** | Alta, paralela a 035 | Cinco rejeições do piloto sem args; relatos cobrem referências, detalhe, null/omissão e revisão/request ID. Depende da coleta segura de contrato; não depende de reconstruir requests privados. | Tornar combinações válidas e inválidas explícitas; distinguir detalhe de escrita; conservar comportamento no-op de omissão/nulo e as regras de revisão/idempotência; resultado de candidato não atual continua específico. | Casos STDIO sintéticos para referências vazias por proveniência, candidato válido/ausente/obsoleto, observações omitidas/nulas, IDs de request e revisão ausentes/obsoletos; confirmar ausência de escrita nas rejeições. Risco: afrouxar validação cruzada. |
| **IMP-039 — Diagnósticos acionáveis de sanitização** | Média, após 035/038 | URL em `scope.environment` cai em mensagem genérica apesar de regra sanitizada conhecida. | Retornar categoria segura da restrição, nome do campo e orientação para substituir URL por rótulo local, sem ecoar valor, log, credencial ou entrada. | Testes para environment/statement com URL, credenciais e controles; verificar redação/ausência de segredo e zero escrita. Risco: vazamento por mensagem de erro. |
| **IMP-040 — Consistência de telemetria** | Alta, em paralelo a 037 | Eventos persistidos íntegros, mas resumo ausente no report high-level; todos os 11 tamanhos de rejeição ausentes por desenho de fronteira. | Compartilhar o resumo entre checkpoint, relatório e finish; status/proveniência/NULL consistentes; medir resposta rejeitada somente se serialização segura estiver disponível, caso contrário registrar motivo indisponível. | Testes em STDIO para atribuídas/não atribuídas, rejeitadas, finish/checkpoint, perda e retenção; nenhuma entrada bruta persistida. Risco: alegar completude ou duplicar/recontar evento em voo. |
| **IMP-041 — Eficiência sem perda de contexto** | Média, depois de 037/038/040 | Respostas aceitas somam 174.708 bytes; maiores respostas observadas são shortlist, checkpoint e finish; corpos não disponíveis para prova de duplicação. | Definir orçamentos por tipo de resposta, deslocar dados longos para detalhe/paginação, manter campos para autorização, elegibilidade, revisão, evidência, incerteza e retomada; relatar somente bytes serializados medidos. | Comparação sintética pareada de conteúdo obrigatório, bytes e recuperação após restart. Risco: reduzir contexto necessário ou confundir bytes com tokens. |
| **IMP-042 — Validação integrada no cliente real** | Alta, última | A causa de incompatibilidade é suspeita até haver cliente/versão/esquema reais. Depende de 035–041 e de autorização para ambiente descartável. | Executar inicialização, exploração, descoberta espontânea autorizada, outcomes, telemetria e recovery no cliente/versão fixados; guardar versões e schemas públicos, nunca argumentos sensíveis; manter checklist de NO-GO se indisponível. | Regressão de contrato, jornada de fixture e validação de distribuição/CI disponíveis. Risco: variação entre versões; sem uso de aplicativo/ground truth não autorizado e sem alegação de CI/revisão não executados. |

## Estado da auditoria

Este documento propõe trabalho, não o implementa. Não altera as sessões originais nem o protocolo congelado. Validação local dos links e estrutura documental e revisão do diff devem ser registradas no checkpoint de TASK-034. CI hospedado e revisão independente só serão reportados se efetivamente ocorrerem.
