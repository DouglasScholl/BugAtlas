# Auditoria de usabilidade e contratos MCP — Phase 09.4.7.2

> **Atualização Phase 09.4.8.3:** a auditoria abaixo continua sendo a observação histórica
> pré-correção; consulte [MCP_CONTRACT_REGRESSION_BASELINE.md](MCP_CONTRACT_REGRESSION_BASELINE.md)
> e [SIMPLIFIED_MCP_WORKFLOW.md](SIMPLIFIED_MCP_WORKFLOW.md) para os contratos corrigidos,
> exemplos, evidências de regressão e limitações. IMP-029/030 foram endereçados sem alterar
> o envelope `request`, sem enfraquecer a sanitização e sem mexer nas garantias IMP-031.

**Base verificada:** `origin/main` em `55663980ef73ed18c4138770c354536d9747b00d` (merge do PR #28).
**Branch:** `docs/mcp-contract-audit`.
**Escopo:** diagnóstico; nenhum comportamento, schema público, Agent Skill ou padrão de conhecimento foi alterado.

## Resumo executivo

O terceiro piloto relatou um defeito funcional confirmado e muitos erros na rota MCP simplificada: `start_exploration` 0/5, `explore_next` 3/8, `record_outcomes` 0/4 e `finish_exploration` 1/1. Os contadores relatados (47 chamadas Playwright, 60 chamadas BugAtlas, 23–24 rejeições BugAtlas, cerca de 20 recuperações, duas sessões auxiliares canceladas) são evidência do piloto, mas não vieram acompanhados de payloads originais verificáveis. Não foram reconstruídos como traces do piloto.

A auditoria reproduziu requests **sintéticos** com o Python MCP SDK oficial `mcp==1.30.0`, sobre STDIO real, Linux CPython 3.12.14 e stores SQLite temporários. Os principais resultados são:

- A rejeição dos IDs com hífen, UUIDs e URLs é compatível com o contrato **low-level** `Target.id` (`^[a-z][a-z0-9_]{0,63}$`). No contrato high-level o valor é `label`, que é resolvido para um ID interno; `app` e `application` são aceitos. Uma confusão entre esses dois formatos é plausível, mas sem trace não se atribui a causa exata ao piloto.
- A validação de texto contém regras Pydantic após validação (`Text`/`Label`) que não aparecem no JSON Schema anunciado. Um `statement` com URL passa no schema MCP e é recusado pelo servidor. O normalizador retornou `the declared type and constraints`, sem explicar a regra.
- A auditoria **não reproduziu** a falha reportada em `explore_next`: no commit auditado, a omissão de `observations` e `observations: null` são schema-válidos e aceitos pelo servidor via STDIO. Sem versão/payload do piloto, isso permanece discrepância não explicada, possivelmente de host, versão ou forma de chamada.
- A referência `.playwright-mcp/page-1` falha no padrão de `EvidenceID`. O erro informa apenas que se esperava `string`, apesar de o problema ser o padrão. A referência sintética `page_1` é aceita.
- Um `candidate_id` com forma válida, mas sem investigação persistida correspondente na sessão, resulta em `investigation_not_found`. O serviço só resolve candidatos que já foram registrados como investigação naquela sessão; isso é mais restrito do que a descrição de workflow sugere para qualquer candidato retornado.
- Um `oracle_source` para finding confirmado é comparado por igualdade literal com a fonte salva na investigação. Reutilizar a string salva funciona; a paráfrase falha, mesmo sendo semanticamente equivalente. A restrição tem uma finalidade de proveniência, mas sua recuperação não é descrita com precisão suficiente.
- Há risco de preservação de autorização: texto livre de exclusão não é interpretado semanticamente. Em fixture sintético, `do not delete profile records` normalizou para `do_not_delete_profile_records`, enquanto a operação autorizada `delete profile` normalizou para `delete_profile`; o servidor persistiu a exclusão em texto, manteve a operação no allowlist e aceitou observação dessa operação.
- Recomendações e cobertura consideram superfícies/operações registradas, não funcionalidades desconhecidas no app. Com escopo declarado, mas sem superfície acionável registrada, o checkpoint sugeriu `stop`. Isso significa “sem oportunidade registrada acionável”, não “exploração do produto esgotada”.
- O contador `interactions` soma valores reportados pelo agente nas investigações. BugAtlas não observa diretamente Playwright. Portanto, 23 interações persistidas versus 47 chamadas de navegador não prova defeito no contador: pode refletir definições diferentes e/ou telemetria incompleta. Os traces necessários para separar as hipóteses não estão disponíveis.

Classificação geral: foram confirmados defeitos de contrato/diagnóstico (regras do validador ausentes do schema; erro de evidência sem orientação sobre padrão; descrição de elegibilidade de candidatos ambígua), uma falha de autorização por contrato insuficientemente estruturado (restrição narrativa não é uma barreira executável), e uma recomendação de parada limitada por denominador incompleto. Outros relatos do piloto são restrições intencionais ou continuam sem causa determinada. Nenhuma correção foi implementada nesta fase.

## Método e limites da evidência

Fixtures fictícias foram usadas exclusivamente para a auditoria, em diretório temporário, com processos filhos BugAtlas MCP e `ClientSession` do SDK oficial. Os scripts de reprodução ficaram em `/tmp` e não foram adicionados ao repositório. Cada request foi comparado com o `inputSchema` anunciado pelo servidor e com o resultado real; rejeições de escrita foram seguidas de leitura da revisão quando aplicável.

Comando de validação do código existente:

```sh
UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -q \
  tests/integration/test_exploration_workflow_stdio.py \
  tests/integration/test_session_stdio_regression.py \
  tests/integration/test_session_mcp.py \
  tests/integration/test_sessions.py
```

Resultado observado: **80 testes passaram** (30,37 s, CPython 3.12.14). As reproduções não usaram browser, Playwright, Almost Works, dados de sessão do usuário, desafio, solução ou ground truth. O teste selecionado é validação de diagnóstico; não é benchmark oficial nem prova de comportamento de um agente.

## Resultados de reprodução (payloads sintéticos)

| Caso reconstruído (sintético) | Schema MCP anunciado | Resultado do servidor | Estado após rejeição / correção | Tentativas representativas |
| --- | --- | --- | --- | --- |
| `start_exploration` com `mode="start"` sem objetivo/escopo/request ID | Válido: campos aparecem como opcionais e não há regra condicional no JSON Schema | Rejeitado; diagnóstico diz `expected: object`, sem explicar a combinação requerida | Nenhuma sessão criada; request mínimo completo aceito | 2 chamadas (rejeição + request completo) |
| `scope.statement="Autorizado somente para https://example.invalid"` | Válido: schema mostra string com comprimento 1–500 | Rejeitado pelo `AfterValidator(sanitized)`; diagnóstico cai em `the declared type and constraints` | Validação ocorre antes da escrita; request sem URL aceita | 2 chamadas |
| `Target.id="local-app"` / `target-1` / UUID / URL no contrato low-level | Inválido pela regex de `Key`; `app` e `application` são válidos | Pydantic rejeita valores fora da regex | Nenhuma escrita; trocar por slug como `application` aceita | 2 chamadas; a variação high-level por `label` evita exigir ID ao agente |
| `explore_next` omitindo `observations` e usando `observations: null` | Ambos válidos no JSON Schema gerado | Ambos aceitos; resposta retornada sem alteração de revisão | Sem mudança de estado nos dois requests; lote válido também foi aceito e avançou revisão | 1 chamada por caso |
| Observação com target inexistente | JSON Schema permite string | Rejeição de domínio `out_of_scope` | Revisão permaneceu intacta; usar target explicitamente autorizado é necessário | 1 rejeição; correção exige nova chamada |
| `Evidence.reference=".playwright-mcp/page-1"` em `record_test_result` | Inválido pela regex `^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$`; schema mostra apenas `type: string` ao resolver o diagnóstico | `invalid_arguments`; `expected: string` | Revisão ficou em 4; trocar por `page_1` foi aceito e avançou para revisão 5 | 2 chamadas (rejeição + corrigida) |
| `record_outcomes` com `candidate_id=HYP-000…000` não persistido | Válido: padrão e enum passam | `investigation_not_found: Use an investigation from this session.` | Revisão ficou em 4; não houve recibo/escrita | 1 rejeição; registrar e iniciar investigação requer chamadas de recuperação low-level antes da gravação |
| Finding confirmado com `oracle_source` parafraseado | Válido: qualquer `Text` de 1–500 passa no JSON Schema | `invalid_finding: A confirmed finding needs the confirmed outcome and its recorded oracle source.` | Revisão ficou em 5; reutilizar exatamente a fonte salva foi aceito, revisão 6 | 2 chamadas (rejeição + corrigida) |
| Escopo sintético com operação autorizada `delete profile`, declaração textual “não excluir” e exclusão `do not delete profile records` | Válido: os campos de exclusão anunciam texto livre até 100 caracteres | Aceito. A exclusão virou `do_not_delete_profile_records`, diferente de `delete_profile`; observação sobre `delete profile` persistiu | A sessão guardou a declaração, mas `scope.excluded_operations` não excluiu a operação | 1 chamada de início; observação inicial incluída e aceita |
| Sessão sintética sem superfícies/seeds explícitos, embora target declare componente e operações | Válido | Checkpoint recomendou `stop: No actionable in-scope opportunities remain...` | Denominador de oportunidades era zero; não se concluiu que o app estava explorado | 1 checkpoint |

A última reprodução usa deliberadamente um request internamente contraditório para provar o limite de enforcement, não para afirmar que foi o payload do piloto. Nenhuma dessas strings é um trace original.

## Caminho de contrato por categoria

### A. Inicialização de sessão e identificadores

**Contrato e normalização.** `start_exploration` aceita `ScopeTarget.label` como termo humano (1–100 caracteres), e transforma o label em `target_<hash>` por `_target_id`. Componentes, operações e condições passam por `_canonical`: `slug`, alias conhecido, conversão para caracteres ASCII seguros e limite de 64 caracteres. Uma única dupla componente/operação vira seed automaticamente; com listas maiores, seeds só são criadas a partir de `opportunities` explícitas ou superfícies/contexto posterior. A rota low-level `create_test_session` recebe `Target.id` como `Key`, em lower snake case com regex `^[a-z][a-z0-9_]{0,63}$`; hífen, URL e UUID não são IDs válidos ali, mas `app` e `application` são.

**Restrições verificadas.** `Text` (objetivo, charter/statement, resumo, observações textuais) tem 1–500 caracteres; `Label` low-level, incluindo `SessionScope.environment`, tem 1–100; `Term` high-level, incluindo `AuthorizedScope.environment` e labels, tem 1–100; `Key` tem regex acima; até 12 targets, 16 componentes/operações/condições por target e 30 oportunidades. O sanitizador rejeita CR/LF, controles, URLs por `://` e formatos de credencial nos tipos `Text`/`Label`. Embora `AuthorizedScope.environment` esteja anunciado como `Term`, `_scope` cria `SessionScope.environment` como `Label`, onde o mesmo sanitizador roda; `ScopeTarget.label` permanece um Term livre. O sanitizador interno não aparece no JSON Schema do MCP. O schema também não expressa o validador cruzado de `mode`: iniciar requer objetivo, escopo e `request_id`, e não aceita `resume_session_id`; retomar exige apenas modo e ID.

**Diagnóstico.** O ID interno é detalhe do modelo low-level; o high-level foi criado para que o agente use labels. Chamar os dois formatos de “target ID” no host/Skill pode provocar erro de uso. O tamanho e o sanitizador são limites implementados, porém parcialmente não anunciados. A aceitação com URL no schema e rejeição runtime é discrepância de schema. Não há evidência suficiente para saber se os 0/5 starts decorreram do host, de versão diferente, de payload incompleto, da sanitização ou de outra causa.

Referências: [workflow e normalização](../src/bugatlas/exploration_workflow.py#L72-L104), [validator de modo e campos](../src/bugatlas/exploration_workflow.py#L156-L190), [resolução de label e escopo](../src/bugatlas/exploration_workflow.py#L310-L400), [tipos e sanitização low-level](../src/bugatlas/sessions/models.py#L26-L71), [ferramenta de sessão](../src/bugatlas/session_mcp.py#L57-L64).

### B. Autorização, exclusões e descoberta de novos termos

`SessionScope.permits` só autoriza targets, componentes, operações e condições enumerados no scope estruturado e aplica exclusões se a chave normalizada coincidir. Componentes/operações desconhecidos não recebem autorização implícita: registrar uma observação fora do allowlist gera `out_of_scope`. Isso é uma restrição intencional e necessária; a correção apropriada não é desativar validação nem ampliar autorização automaticamente.

O limite é que `AuthorizedScope.statement` é salvo como `charter` descritivo, enquanto `excluded_operations`/`excluded_conditions` são normalizados como tokens. O servidor não interpreta a semântica de “não faça X”. A fixture confirmou que uma frase proibitiva e uma frase natural na lista podem coexistir com uma operação permitida. A rota low-level ainda tem `SessionScope.exclusions` narrativo, mas o adaptador high-level não o preenche com as exclusões declaradas; mesmo se preenchido, `permits` não interpreta essa prosa. Assim, a informação pode estar **registrada** e não ser **enforçada**.

A recuperação por uma nova inicialização é outro limite: as sessões são independentes, e o serviço não possui a mensagem original do usuário nem detecta que uma restrição foi omitida em uma sessão nova. Remover `excluded_operations` é possível como request novo; o servidor não tem origem de autorização externa para impedir a perda. Handoff e recuperação devem preservar o manifesto estruturado aprovado e solicitar confirmação do usuário quando target/operação novos forem necessários. Não transformar observação em autorização.

Referências: [permissões de escopo](../src/bugatlas/sessions/models.py#L170-L199), [normalização de exclusões](../src/bugatlas/exploration_workflow.py#L383-L400), [validação das observações](../src/bugatlas/sessions/service.py#L156-L186), [erro de target high-level](../src/bugatlas/exploration_workflow.py#L403-L411), [regras de autorização documentadas](SIMPLIFIED_MCP_WORKFLOW.md#contracts-and-recovery).

### C. Registro de outcomes, evidence e candidate IDs

`Evidence.reference` é um handle opaco de 1–80 caracteres ASCII alfanuméricos no início e depois alfanuméricos, `_` ou `-`. O formato `.playwright-mcp/page-...` viola o padrão; encurtar pode falhar se mantiver ponto, barra, espaço ou comprimento acima do limite. Cada outcome precisa de 1–8 observações (1–500 caracteres); lote tem 1–20 itens; cada item exige exatamente um de `investigation_id` (`INV-` + 32 hex) ou `candidate_id` (`HYP-` + 24 hex). O modelo cruza ainda `blocked_reason`, finding, classificação e outcome; confirmado requer finding completo com oracle, steps e evidence.

O adaptador de outcome passa o `candidate_id` ao serviço, que procura investigação persistida na mesma sessão por `spec.source.hypothesis_id`. Candidate de planner não registrado não basta. A descrição de workflow, porém, diz “persisted investigation or generated candidate” e a documentação high-level dá a entender que candidate retornado pode ser usado sem qualificar o registro. Candidatos sem superfície autorizada ficam como sugestão; candidates `ready` são auto-registrados apenas quando suas observações apontam sem ambiguidade para superfície já permitida. Essa diferença pode explicar parte de 0/4, mas o payload e o estado exatos do piloto não são conhecidos.

Referências: [modelos de evidence/outcome](../src/bugatlas/sessions/models.py#L50-L66) e [validador de outcome](../src/bugatlas/sessions/models.py#L510-L546), [candidato e registro no planner](../src/bugatlas/exploration_workflow.py#L598-L860), [lookup do serviço](../src/bugatlas/sessions/service.py#L1140-L1189), [resumo do contrato publicado](SIMPLIFIED_MCP_WORKFLOW.md#contracts-and-recovery).

### D. Observações, contexto e hipóteses

No contrato atual `ExploreNext.observations` é opcional e anulável; o método só grava um lote se o campo não é `None`. A reprodução SDK aceitou tanto omissão quanto `null`. Assim, rejeições do piloto não se explicam pelo contrato/implementação da revisão `5566398` com esses payloads reconstruídos. Resta conferir a versão do servidor, envelope `request`, schema efetivamente entregue pelo host e payload original, se forem disponibilizados.

Os contextos low-level usam estrutura diferente: `Surface.target`, `component`, `operation`, `condition`, `workflow`, `state` e `relationship` são `Key`; target espera o ID persistido (`target_<hash>` no high-level), e valores espaciais devem ser tokens snake case. Esses campos não têm conversor de labels equivalente a `_canonical` na rota `update_session_context`. Context patches aceitam `facts` apenas com chaves `Fact` enumeradas e valores `Origin` enumerados; texto descritivo deve ir em `summary`, `questions` ou observações. `generate_test_hypotheses.facts` também é mapa de `Fact` enumerado → `Origin`, não um mapa livre de notas. O schema anuncia enumerações e regex em vários desses campos, mas nem sempre as descrições dizem onde colocar prosa.

Relacionamentos aceitam `observation_keys` somente para observações no mesmo lote: o serviço rejeita keys não encontradas nesse lote. Também aceitam `observation_ids` de observações da mesma sessão; são verificados contra o conjunto persistido. A resposta high-level de exploração retorna contagens, não um catálogo de IDs, então criar relação entre batches por `observation_ids` é uma rota pouco descobrível. Uma relação anterior com key repetida é rejeitada por desenho local do contrato, mas a recuperação cross-batch não está orientada pela resposta.

Referências: [schema ExploreNext](../src/bugatlas/exploration_workflow.py#L190-L210), [campos high-level](../src/bugatlas/exploration_workflow.py#L107-L153), [superfícies e contexto](../src/bugatlas/sessions/models.py#L110-L245), [regras de chave de relacionamento](../src/bugatlas/sessions/observations.py#L60-L140), [referências no serviço](../src/bugatlas/sessions/service.py#L624-L655), [modelo de fatos](../src/bugatlas/knowledge/models.py#L124-L136), [consulta de hipóteses](../src/bugatlas/hypothesis_models.py#L15-L34).

### E. Finding e comparação de `oracle_source`

Para `confirmed_defect`, `record_finding` exige que a investigação já tenha resultado confirmado, que os handles do finding tenham sido previamente salvos e que `report.oracle_source == item.spec.oracle_source`. Isso preserva vínculo literal à proveniência aprovada para a investigação. A paráfrase é sintaticamente válida pelo JSON Schema (texto 1–500), mas falha na regra de serviço; a fonte idêntica salva é aceita. A mensagem informa “recorded oracle source”, mas não explicita “copie exatamente o valor salvo”; a resposta não devolve a fonte na ferramenta de gravação do finding, e o agente pode ter de recuperar a investigação por relatório/checkpoint.

Classificação: restrição implementada e semanticamente justificável, com dificuldade e orientação de recuperação insuficientes. Não é evidência de defeito no oracle em si.

Referências: [validação de finding](../src/bugatlas/sessions/service.py#L211-L237), [persistência](../src/bugatlas/sessions/service.py#L1314-L1341), [estrutura do finding](../src/bugatlas/sessions/models.py#L470-L509).

## Discrepâncias entre anunciado e aplicado

| Superfície | Anunciado | Aplicado | Classificação |
| --- | --- | --- | --- |
| `Text`/`Label` e campos que os usam | JSON Schema publica comprimento/tipo | Sanitizador adicional bloqueia URLs, credenciais, controles e quebras de linha | Schema incompleto; rejeição de URL reproduzida |
| `start_exploration` | Campos de modo aparecem opcionais no schema | `model_validator` exige combinações diferentes para start/resume | Constraint cruzada não anunciada; rejeição de modo-start vazio reproduzida |
| IDs low-level | Campo `Target.id` é string com regex Key | Só slug minúsculo/underscore, até 64 caracteres | Restrição anunciada no regex e docs incompleta quanto à diferença do high-level |
| `record_outcomes.candidate_id` | Padrão HYP é aceito; workflow refere candidate gerado | Serviço só encontra investigation já persistida no mesmo session | Discrepância semântica de descrição, reproduzida |
| Evidence handle | JSON Schema anuncia `string` + pattern | Pattern impede pontuação e caminho Playwright | Restrição anunciada no schema, mas normalizador omite pattern ao explicar |
| `oracle_source` | Texto 1–500 | Deve ser byte a byte igual à origem do registro para finding confirmado | Regra cruzada não anunciada no schema; reproduzida no serviço |
| `observations` de `explore_next` | Opcional e anulável | Aceita omissão e `null` em SDK/STDIO | Relato não reproduzido; causa não determinada |
| Exclusões narrativas | Texto declarado como autorização, termos aceitam frases | Enforcement compara tokens normalizados, sem interpretação de linguagem | Limite de enforcement/risco confirmado |

## Porque as mensagens não dão recuperação acionável

`BugAtlasMCP._expected_input` percorre o schema para recuperar `enum`, `const` e tipos. Não formata `pattern`, `minLength`, `maxLength`, `minimum`, `maximum`, `minItems`/`maxItems`, campos requeridos nem exemplos. O normalizador usa `ctx.expected` quando existe; para erros de regex, contexto pode conter `pattern`, não `expected`, então o fallback devolve só `string`. Para `AfterValidator`, Pydantic gera erro de valor sem regra estrutural recuperável do JSON Schema. Para `model_validator(mode="after")`, a localização fica no objeto pai, onde o schema diz apenas `object`; o código não usa a mensagem controlada do modelo para orientação.

A consequência foi observada: uma referência string com barras recebeu orientação “expected string”, e um `statement` que viola o sanitizador recebeu “the declared type and constraints”. O código inclui `retryable: true` e `state_changed: false` para esses erros pré-execução, mas erros de serviço como `investigation_not_found`, `out_of_scope` e `invalid_finding` são `ToolError` textuais com recuperação e estrutura variáveis. “Use uma vez e corrija” está nos Skills, mas sem detalhe exato da regex/constraint a correção exige tentativa adicional.

Referências: [normalizador MCP](../src/bugatlas/mcp_server.py#L158-L192), [serialização de ValidationError](../src/bugatlas/mcp_server.py#L194-L255), [tratamento workflow](../src/bugatlas/exploration_workflow.py#L508-L532), [tratamento session low-level](../src/bugatlas/session_mcp.py#L45-L55).

## Preservação de autorização

### O que o servidor consegue impor

- Um allowlist persistido de target IDs, componentes, operações e condições, quando corretamente fornecido.
- Exclusões de target/operação/condição que, após normalização, correspondem às chaves observadas.
- Rejeição de uma observação ou oportunidade fora do scope persistido, sem escrita (transações revertem a operação).
- Scopes fixos durante sessão; a rota de contexto não substitui nem amplia a autorização.

### O que fica registrado sem enforcement equivalente

- O texto de autorização/charter e proibições narrativas que não estão representados em exclusões estruturadas compatíveis.
- A origem da autorização: o servidor não tem acesso à mensagem original do usuário, nem compara a sessão nova com handoff ou sessão anterior.
- Browser calls e operações feitas fora de BugAtlas; o agente/host executa Playwright por fora e BugAtlas recebe relato.
- Funcionalidades novas não autorizadas: o erro `out_of_scope` impede a observação estruturada, mas o servidor não solicita nem recebe confirmação do usuário. Não se deve tornar isso permissivo.

### Diretrizes para correções futuras

Manter alvo e operações em allowlist explícito; representar proibições em forma de tokens/IDs inequívocos e verificar conflito entre allow e deny; preservar o manifesto original de autorização durante recuperação/handoff; ao descobrir funcionalidade fora do manifest, pausar e pedir autorização antes de criar sessão/escopo atualizado. Mensagens narrativas podem continuar como contexto, mas não contam como política executável. Critérios e testes ficam em IMP-031.

## Encerramento, exploração e contadores

São quatro conceitos diferentes:

1. **Conclusão da sessão:** status persistido como `completed`; `finish_exploration` só marca concluída sem itens não finalizados ou com `acknowledge_unresolved=true`. Pode ser escolha do agente, não prova de cobertura.
2. **Investigações concluídas:** investigações persistidas com status `finished`; mede apenas trabalho registrado.
3. **Exaustão da exploração:** não é calculável pelo sistema atual. O denominador de oportunidades parte de seeds e surfaces observadas/contextuais; não representa todas as features do app.
4. **Orçamento esgotado:** contadores de investigação, hipótese, tempo ativo e interação com limite configurado. Interação usada é soma dos deltas reportados; origem do medidor é `agent`. Não há sensor Playwright nem aplicação de teto de browser no servidor.

`recommend()` considera oportunidades conhecidas/registradas, investigações e perguntas pendentes. Se não houver sugestões, retorna stop. A simulação SDK produziu esse `stop` com nenhum surface registrado; o escopo declarava funções de target, mas nenhuma superfície concreta entrava no denominador. Portanto, a mensagem pode ser confundida com exaustão global, apesar de só dizer “in-scope opportunities”. O texto não apresenta a incerteza sobre descoberta incompleta.

O limite de 120 browser calls é instrução de operador/Skill e exige contagem independente de chamadas BugAtlas; BugAtlas não observa Playwright. `interactions` soma `Investigation.interactions`, atualizado pelos resultados e ferramenta low-level de contagem manual. Uma inspeção, chamada que não se ligou a uma investigation, chamada não informada ou chamada rejeitada pode aumentar o total Playwright sem incrementar o contador da sessão. 23 versus 47 é assim métrica com definições/telemetria possivelmente distintas; sem trace original, não se prova qual diferença ocorreu. Não afirmar automaticamente que é defeito nem que a telemetria está completa.

Referências: [budget counters](../src/bugatlas/sessions/analysis.py#L400-L424), [recomendações e stop](../src/bugatlas/sessions/analysis.py#L585-L719), [finish e acknowledge](../src/bugatlas/exploration_workflow.py#L878-L966), [limite browser no protocolo](THIRD_PILOT.md#operator-checklist), [limitação de observabilidade](SIMPLIFIED_MCP_WORKFLOW.md#compatibility-and-limits).

## Cobertura de testes existente e lacunas

A suíte já cobre caminhos importantes: SDK oficial em child process e STDIO, verificação de input/output schemas em fixtures, sessão persistida e retomada de processo, lote de outcome/idempotência/rollback, conflito de revisão, observação fora de escopo, resume explícito, target labels humanizados, aliases normalizados, findings com oracle e testes de segurança contra URL/credenciais. A suíte selecionada passou 80 testes na revisão auditada.

Ela não expôs os sintomas relatados porque a maior parte dos fluxos positivos usa payloads cuidadosamente estruturados e termos que já satisfazem a chave esperada: ex. IDs `storefront`, operações `read/update/submit`, superfícies com IDs canônicos, observações explicitamente ancoradas no target e evidências sintéticas curtas. Os testes validam a maioria desses argumentos contra o schema antes de chamar MCP, evitando explorar o que schema deixa passar mas Pydantic rejeita. As negativas existentes cobrem scope não autorizado, revisão desatualizada, lote inválido/atômico, valor com segredo e enum/limite; não cobrem a lista concreta de labels/URLs/UUIDs, sanitizer invisível ao schema, as regras cruzadas de `StartExploration`, erro de padrão de evidence, `candidate_id` não registrado, paraphrase de `oracle_source` pelo MCP, ou exclusão natural contraditória com allowlist.

Os exemplos de workflow são contextos de aplicação sintéticos completos: incluem target, componente, operação, entities/anchors, requisitos e evidence markers coerentes; os casos adaptativos dão relações/variações identificadas. Há testes de descoberta com contexto incompleto em camada de serviço/planner, mas não equivalentes de jornada MCP com desconhecidos reais, multi-target, surface ausente e eventual recovery. Os testes cobrem estrutura do contrato, não a taxa de sucesso de um agente.

Lacunas de testes agent-facing: matriz schema-valid/runtime-invalid e schema-invalid/runtime diagnostics; requests malformados/recovery único para cada erro observado; labels de target e entrada de URL/UUID por high/low-level tool; scopes em linguagem natural com conflito de allow/deny; target/componente recém-descoberto sem autoampliação; relação entre batches com lookup do ID; candidate visível mas ainda não registrado; evidence path; oracle parafraseado; stopping com funções não enumeradas e orçamento remanescente; e contagem separada de calls BugAtlas/Playwright com dado ausente explícito. Não adicionei esses testes durante a fase diagnóstica; os critérios para regressões futuras estão em IMP-029–034.

Referências: [workflow STDIO](../tests/integration/test_exploration_workflow_stdio.py#L98-L130), [rejeição out-of-scope](../tests/integration/test_exploration_workflow_stdio.py#L215-L245), [lifecycle low-level](../tests/integration/test_session_stdio_regression.py#L30-L115), [erros MCP](../tests/integration/test_session_mcp.py#L28-L75), [teste de findings](../tests/integration/test_sessions.py#L555-L590), [padrões de teste](TESTING.md#test-organization).

## Ações corretivas propostas (backlog, não implementação)

### IMP-029 — Inicialização high-level de sessão

- **Prioridade:** P1.
- **Achado:** a rota high-level resolve label; low-level pede `Key`. Schema não expressa o modo cruzado; termos e texto não distinguem constraint de identificador. Sessões sem seeds em scopes complexos não criam superfície automaticamente.
- **Módulos afetados:** `exploration_workflow.py`, `sessions/models.py`, MCP tool descriptions, `docs/MCP.md`, onboarding de MCP e workflow examples/contract tests.
- **Compatibilidade:** preferir evolução aditiva. Não mudar o formato `request` nem reinterpretar IDs antigos. Mudança em schema/response público exige versão/compatibilidade ou campos opcionais.
- **Critérios de aceite:** exemplo mínimo start e resume valida no schema e no servidor; diferenças entre `label` e ID técnico ficam explícitas; operação/target/campo obrigatório gera erro claro antes de escrita; scope multi-componente sem seeds retorna próximo passo de descoberta, sem inventar autorização; reject confirma estado inalterado.
- **Regressões necessárias:** SDK STDIO com `local-app`, `target-local-app`, `app`, `target-1`, URL e UUID nos campos corretos; casos start/resume cruzados; min/max/sanitizer; oportunidade implícita vs lista explícita; leitura da sessão depois de toda rejeição.

### IMP-030 — Validação acionável e recuperação

- **Prioridade:** P1.
- **Achado:** `expected` omite regex, bounds e regras Pydantic personalizadas; candidato não registrado e oracle exato têm recovery não suficientemente claro; erros de serviço variam de formato.
- **Módulos afetados:** `mcp_server.py`, `exploration_workflow.py`, `session_mcp.py`, contratos de sessão, MCP docs e testes SDK.
- **Compatibilidade:** manter erros existentes reconhecíveis/códigos de domínio e shape MCP sempre que possível; incluir detalhes/correções de forma aditiva; nunca refletir inputs sensíveis ou logs crus.
- **Critérios de aceite:** padrão/enum/limite e paths exatos aparecem como dicas seguras; regras cruzadas dizem quais campos combinar; mensagens de serviço indicam prerequisite e caminho de recuperação; rejected request sempre comprova sem mudança; chamadas corrigidas concluem sem retry loop.
- **Regressões necessárias:** pontos, barra e comprimentos de evidence; URL/credencial/newline; modo e campos condicionais; exclusividade candidate/investigation; blocked_reason; paráfrase e correspondência literal de oracle source; error output sem conteúdo sensível; SDK verifica estado antes/depois.

#### Resultado corretivo Phase 09.4.8.3

- O schema público agora expressa os requisitos condicionais de início/retomada e fornece
  exemplos mínimos. `label` high-level é texto humano; o `Target.id` low-level continua
  canônico e restrito por regex.
- Diagnósticos estruturados incluem paths seguros, tipo/enum/pattern/limites e regras
  condicionais conhecidas. Valores rejeitados e dados privados não são ecoados.
- Erros preservam categorias de validação, domínio, revisão e autorização. Apenas
  validações pré-execução reportam `state_changed: false`; outras falhas não afirmam esse
  fato sem garantia demonstrada.
- Candidate responses distinguem sugestão, aplicabilidade condicional, prontidão,
  registro e elegibilidade para outcome. Confirmados continuam ligados a `oracle_source`
  literal salvo, agora recuperável pela resposta high-level.
- `canonical_evidence_handle` gera um SHA-256 completo, determinístico e ligado à sessão
  sobre a string exata do locator, sem reescrevê-lo, abrir arquivos ou persisti-lo. A referência local deve ser guardada em local
  autorizado; o caminho não é incluído nos payloads.
- Regressões usam o SDK MCP oficial sobre STDIO e SQLite temporário. A falha relatada de
  observações omitidas/null continua sem reprodução e não foi alterada.

### IMP-031 — Preservação de autorização

- **Prioridade:** P0.
- **Achado:** texto não executável pode contradizer allowlist; escopo novo pode omitir restrições; erro de função recém-descoberta não fornece mecanismo de aprovação. Isso é risco verificado de enforcement, distinto de inferir o que o usuário pretendia no piloto.
- **Módulos afetados:** `exploration_workflow.py`, modelos/services de scope, handoff/import/export, error recovery, `docs/SESSIONS.md`, `docs/MCP.md`, Skills após autorização futura.
- **Compatibilidade:** preservar sessões/export antigos; não ampliar autorização por inferência; nenhuma permissão de browser passa para BugAtlas automaticamente. Se necessário, usar campo/versionamento aditivo e migração conservadora.
- **Critérios de aceite:** cada operação autorizada e proibida é estruturada e verificável; conflito allow/deny falha fechado; recuperações/handoff mantêm hash/manifesto do scope aprovado; novo target/operação exige autorização explícita; ferramenta nunca converte desconhecido em permitido; relatório distingue texto registrado de política aplicada.
- **Regressões necessárias:** operação de exclusão por canonical token bloqueada; frase natural contraditória não pode deixar operação destrutiva permitida sem resolução explícita; scope sem proibida após recovery mantém o scope anterior ou pede aprovação; alvo/componente novo falha sem mutação; dois processos preservam mesmo manifesto; compatibilidade de sessions anteriores.

### IMP-032 — Semântica de término

- **Prioridade:** P1.
- **Achado:** `stop` pode ser sugerido sem nenhuma superfície acionável; `finish_exploration` conclui sessão sem afirmar exaustão do produto. O sistema mistura “nenhuma oportunidade registrada pronta” com guidance de parada global.
- **Módulos afetados:** `sessions/analysis.py`, `exploration_workflow.py`, `Checkpoint`/`FinishResponse`, MCP/SESSIONS docs e tests.
- **Compatibilidade:** preservar status existentes e permitir que consumers antigos leiam responses. Texto/novos campos devem ser aditivos; sem mudança de lifecycle automática.
- **Critérios de aceite:** respostas nomeiam separadamente sessão concluída, investigação resolvida, budget esgotado e desconhecidos não explorados; nenhuma recomendação declara exaustão global a partir apenas de conjunto registrado vazio; término com gaps exige disposição/ack explícito e mantém gaps visíveis.
- **Regressões necessárias:** zero surfaces; todas registradas concluídas mas target com funções desconhecidas; escopo com oportunidade não investigada; budget de investigação/interações/tempo separadamente esgotado; complete vs unresolved e acknowledgment.

### IMP-033 — Contabilização de interações

- **Prioridade:** P1.
- **Achado:** `interactions` é auto-reportado e por investigation; não existe observação direta de Playwright. A divergência 23/47 é indeterminada sem traces, não prova defeito aritmético.
- **Módulos afetados:** `sessions/models.py`, `sessions/service.py`, budget analysis/reporting, benchmark client telemetry contract e docs de protocolo.
- **Compatibilidade:** manter contadores históricos como auto-reportados e identificados; adições de provenance/reconciliation devem aceitar ausência e não reinterpretar histórico como zero. Não implementar integração browser direta nesta auditoria.
- **Critérios de aceite:** report exibe separado Browser calls, BugAtlas MCP calls e per-investigation interaction reports, com fonte, período, status e missing/unknown; limite de 120 continua vindo do contador de browser aprovado; nenhuma métrica sugere que BugAtlas observou calls externos.
- **Regressões necessárias:** N BugAtlas vs M browser calls; chamadas de inspeção e falha incluídas; valores ausentes vs zero; delta sem investigation linkado; arredondamento/retry; consistency de import/export/report.

### IMP-034 — Descoberta de funcionalidade não registrada

- **Prioridade:** P1.
- **Achado:** coverage denominator é seeds/surfaces do contexto; funções não descobertas ou não registradas não entram. Checkpoint pode não recomendar discovery quando as oportunidades registradas acabaram ou estão ausentes.
- **Módulos afetados:** `exploration_workflow.py`, `sessions/analysis.py`, observações/contexto, coverage/report schema e guidance MCP.
- **Compatibilidade:** solução aditiva, deixando denominadores atuais explícitos e sem inventar surface ou autorização; métricas passadas não devem mudar significado em leitura.
- **Critérios de aceite:** quando há browser budget e contexto insuficiente, uma resposta oferece caminho de discovery/observação sem recomendar operações fora do scope; resultado separa “sem oportunidade registrada” de “exploração esgotada”; novos achados exigem aprovação para novo target/operação.
- **Regressões necessárias:** scope simples e múltiplo sem seeds; app com função nova autorizada ou não autorizada; budget remanescente e esgotado; descoberta de surface já permitido; bloqueio de surface novo; saída ao finish preserva unknowns.

## Incertezas restantes

- Payloads, IDs de versão do host MCP e sequência/revisão por chamada não foram fornecidos; nenhum caso de reprodução é o payload original.
- Não é possível atribuir os 0/5 starts, 0/4 outcomes, 23–24 rejeições ou cerca de 20 calls de recuperação a causas por contagem sem relação trace→request.
- A falha de `observations` não existe no comportamento atual reproduzido em `5566398` com o SDK oficial. Pode depender do host/client, envelope, revisão usada no piloto ou payload diferente.
- Não há evidência para determinar se `candidate_id` do piloto existia como investigação persistida, se encontrou outro resultado de planner, ou qual oracle string o finding tentou.
- 23 interações vs 47 browser calls pode ser diferenças de definição, telemetria incompleta ou mistura de ambas; não há trace Playwright para reconciliar.
- Não foi avaliado comportamento real de agente, configuração Codex, cliente host específico, Playwright visível, qualidade de descoberta ou taxa de defeitos.

## Referências principais

- [MCP tool guide](MCP.md#compact-exploration-workflow) · [workflow contract](SIMPLIFIED_MCP_WORKFLOW.md) · [session store](SESSIONS.md) · [pilot protocol](THIRD_PILOT.md)
- [Pydantic workflow models](../src/bugatlas/exploration_workflow.py) · [session contracts](../src/bugatlas/sessions/models.py) · [MCP error adapter](../src/bugatlas/mcp_server.py) · [session service](../src/bugatlas/sessions/service.py) · [coverage/recommendations](../src/bugatlas/sessions/analysis.py)
- [official SDK tests](../tests/integration/test_exploration_workflow_stdio.py) · [session MCP tests](../tests/integration/test_session_mcp.py) · [session service tests](../tests/integration/test_sessions.py)

## Follow-up — Phase 09.4.10.2 / IMP-035

O contrato de inicialização foi simplificado após a auditoria. O schema publicado agora
mantém um único objeto tipado e exemplos por modo, sem `allOf`/`if`/`then` para start e
resume. As validações de modo permanecem no servidor: start exige objetivo, scope
autorizado e `request_id`; resume exige o ID de sessão e opcionalmente o digest. Campos
desconhecidos, combinações contraditórias e violações de autorização seguem rejeitados.
Definições `Text`, `Label` e `Term` compartilham as regras sanitizadas por referências
JSON Schema.

Os schemas oficiais medidos por SDK diminuíram 52,7% no conjunto dos quatro tools de
alto nível. A representação exibida pelo Codex e os argumentos históricos do piloto
continuam indisponíveis; portanto, a hipótese de incompatibilidade do cliente não foi
confirmada, e a confiabilidade autônoma permanece sem demonstração. Evidência,
comparação e limitações estão no [baseline IMP-035](MCP_CONTRACT_REGRESSION_BASELINE.md#imp-035--mcp-client-compatible-initialization-contract).

## Follow-up — Phase 09.4.10.4 / IMP-038

Esta caracterização usa somente fixtures fictícias via MCP STDIO e SQLite temporário,
na `main` posterior ao merge do PR #39. Ela não reinterpreta as cinco rejeições
históricas de `explore_next`: os argumentos continuam indisponíveis. O servidor segue
aceitando observações omitidas ou nulas quando não há `request_id`.

Os testes confirmaram sinteticamente que `request_id` sem lote não-nulo é rejeitado e
que `expected_revision` sem lote era aceito mas ignorado. Também confirmaram uma
ambiguidade de efeito: sem observações, o padrão ainda pode registrar e iniciar
investigações prontas vinculadas a oportunidades autorizadas. Portanto, esse pedido não
é somente de leitura. Outro limite confirmado pelo caminho de execução é que a escrita
do lote e o planejamento/registro são operações separadas; uma falha posterior pode
ocorrer após a revisão avançar. O fluxo agora identifica a revisão commitada e instrui a
retomada sem reenviar o lote.

Relacionamentos sem referências foram exercitados por proveniência: proveniência
observada/declarada exige referências; uma inferência sem referências exige confiança e
continua sendo inferência. A recuperação de detalhes distingue formato inválido,
candidato desconhecido, obsoleto ou indisponível quando o estado salvo permite; IDs de
investigação e elegibilidade nunca são fabricados. Esses achados sintéticos não provam a
causa de nenhuma rejeição do Pilot 04. Veja o [baseline e medidas IMP-038](MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094104--imp-038-explore_next-contract-reliability).
