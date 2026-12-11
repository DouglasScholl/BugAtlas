# Fase 09.7 — Recuperação da efetividade e da usabilidade

Base verificada em `main`: `a404bcdb13cb3b28bd5866abf5a4981e7c596757`.
Avaliação feita com contextos fictícios próprios, sem acesso a sistemas
corporativos ou a gabaritos ocultos. A entrega está no [PR privado #50](https://github.com/DouglasScholl/BugAtlas/pull/50).

## Causas confirmadas

- No baseline, `HeuristicEngine._generate` encontra variantes de regras e
  verifica a compatibilidade antes de pontuar padrões e heurísticas. Sem
  variantes elegíveis, o planejador deixa de receber qualquer hipótese de
  catálogo. A busca independente ainda pode retornar padrões relevantes.
- A montagem de contexto para `explore_next` persistia observações e as
  disponibilizava para relações e invariantes. Os componentes e operações
  dessas observações não alimentavam as facetas por alvo. O ranqueamento de
  regras descartava observações e a descrição do aplicativo.
- A validação tratava `Read-only functional testing.` como uma restrição
  narrativa ambígua mesmo quando o único alvo autorizava somente ordenação.
  `scope.exclusions` não fazia parte da entrada de alto nível. A combinação
  de resultado inconclusivo com `finding` já era inválida e carecia de
  uma orientação específica para o campo.
- O fluxo anterior precisava de uma chamada para registrar uma descoberta
  espontânea antes de gravar o resultado. O pacote normal usava uma versão
  estática, e as verificações executadas pela CLI não mediam a conexão real
  do cliente.

As chamadas e os contextos originais das execuções práticas não estavam
disponíveis. Quais filtros, permissões do processo, condições, normalizações
ou pré-requisitos explicaram cada resposta vazia histórica continua em aberto.
A duração observada nessas execuções inclui outras fontes de espera e
coordenação. Ela não permite atribuir toda a diferença ao BugAtlas.

## Implementação

A lista do planejador combina procedimentos diretos de padrões, regras
compostas, relações e invariantes. O contexto persistido por alvo alimenta a
busca e separa disponibilidade, relevância e autorização. O gate avalia
evidência observada, documentada, inferida, ausente, desconhecida e fora do
escopo. O procedimento direto traz o ID estável do padrão, os pré-requisitos,
as operações autorizadas, o esforço, o oráculo, a incerteza e a evidência
esperada. Heurísticas associadas acrescentam raciocínio ao detalhe do
padrão. Os identificadores planejados ou executados pelo agente podem ser
omitidos da lista com `known_candidate_ids`. A execução de um invariante
específico de pai e filho dispensa a sugestão genérica sobre o mesmo vínculo
quando ambas estão prontas.

Os códigos de lista vazia distinguem `no_relevant_knowledge`,
`no_eligible_combination_rules`, `missing_application_context`,
`incompatible_capabilities`, `authorization_exclusions`,
`previously_investigated`, `budget_restrictions` e `taxonomy_normalization`.
A orientação é limitada a três itens e pode pedir uma observação dentro do
escopo atual.

A inicialização curta preserva declaração explícita e escopo estruturado.
Restrições narrativas mais complexas ainda exigem resolução. Os diagnósticos
identificam campos e índices de observações e resultados sem repetir o
conteúdo rejeitado. Uma descoberta independente executada pode ser registrada
com seu resultado no mesmo lote e revisão, com evidência previamente
persistida. Os lotes mantêm idempotência e reversão completa em falhas. O resultado de
uma investigação já executada pode ser salvo após esgotar o tempo ou as
interações. O orçamento continua bloqueando novas investigações.
Um resultado inconclusivo pode registrar evidência e incerteza sem criar
um defeito. A cobertura distingue inventário conhecido, interação observada,
investigação concluída, variação executada e resultado.

O instalador confirma o plano antes de gravar, usa um ambiente isolado, checa
o hash aprovado e a revisão embutida, instala as seis Skills pelo mecanismo
existente e pode gerenciar uma entrada do Codex. A CLI, a sondagem STDIO e a
descoberta real do cliente são verificações separadas. A instalação manual
permanece disponível. As Skills orientam o agente a agrupar observações e
resultados em momentos de decisão e a usar o MCP da aplicação para interação
autorizada e evidência. O perfil compacto é opt-in no contrato e recomendado
nas Skills, preservando o comportamento padrão dos clientes anteriores.

## Revisão da aplicabilidade do catálogo

Revisão de elegibilidade para contribuição direta por família. Os 103
registros sem procedimento direto continuam disponíveis na busca e nas
combinações que já os referenciam. A presença de uma faceta de leitura
no catálogo não é suficiente para autorizar toda a exploração original.

| Família | Padrões examinados | Procedimentos diretos selecionados | Condições de uso ou de exclusão |
| --- | ---: | --- | --- |
| Entrada e validação | 11 | — | Vários caminhos precisam de submissão, criação ou preparação autorizada. |
| Integridade | 16 | — | Mudanças persistentes, versionamento, histórico e restauração exigem contexto próprio. |
| Estado e fluxo | 13 | STATE-004, STATE-012 | Rascunho sem persistência explícita e inspeção de retomada sem avançar o fluxo. |
| Concorrência | 8 | — | Temporização, edição concorrente e atrasos controlados requerem controles apropriados. |
| Busca e filtros | 8 | SEARCH-001–005, SEARCH-007 | Reaproveitar linhas existentes. Seleção em massa e remoção exigem caminhos e evidência adicionais. |
| Regras de negócio | 12 | — | Domínios, cálculos, regras explícitas e preparação de dados dependem do produto. |
| Papéis | 8 | ROLE-006 | Prévia concedida ao papel atual. A troca de identidade e outros fluxos precisam de autorização própria. |
| Recuperação | 12 | RECOV-004 | Inspecionar indisponibilidade já observada e fazer uma atualização autorizada. |
| Interface e acessibilidade | 8 | UI-008 | Comparar as rotas autorizadas para o mesmo detalhe de leitura. |
| Data e localidade | 8 | — | Fuso, relógio, configuração ou dados preparados precisam de evidência contextual. |
| Arquivos | 5 | — | Importação, exportação e fixtures de arquivo exigem escopo específico. |
| Integração | 5 | — | Adesão a controles de sincronização e de efeitos externos exige contexto explícito. |

O catálogo mantém 114 padrões, 26 heurísticas e 32 regras. As seis Skills
foram atualizadas. Os dois novos termos de operação, `edit_draft` e
`discard_draft`, descrevem interação explicitamente não persistente.
`edit` permanece um alias de `update`; cancelar um fluxo persistente
continua separado de descartar um rascunho.

## Comparação reproduzível pelo SDK

Execute a partir da raiz, com as dependências travadas instaladas:

```sh
git worktree add --detach /tmp/bugatlas-base a404bcdb13cb3b28bd5866abf5a4981e7c596757
uv run --locked python tests/integration/test_phase_09_7_stdio.py /tmp/bugatlas-base /tmp/bugatlas-comparacao.json
uv run --locked pytest tests/integration/test_phase_09_7_stdio.py
```

O [conjunto de fixtures](../evaluation/phase-09-7/fixtures.json) inclui treze
contextos e os padrões esperados. O [registro SDK](../evaluation/phase-09-7/sdk-evidence.json)
preserva argumentos, respostas estruturadas, erros e tempos. As métricas de
bytes são calculadas antes de retirar do arquivo a cópia textual redundante do
SDK. Os tempos são de ida e volta, incluindo transporte, e a medição de
planejamento inclui a persistência das observações. São uma amostra local,
sujeita à carga e ao cache. A captura atual usa o runtime `b3a827e` e o
mesmo conjunto de pedidos de detalhe nos dois braços. O fluxo equivalente de resultado começa em
`start_exploration` e termina na retomada após reiniciar o processo.

| Medida | Base | Corrigido |
| --- | ---: | ---: |
| Candidatos nos 13 cenários | 2 | 11 |
| Padrões diretos relevantes | 0 | 10 |
| Listas vazias | 12 | 3 |
| Listas vazias com código de diagnóstico | 0 | 3 |
| Listas incompatíveis nas três fixtures negativas | 0 | 0 |
| IDs duplicados | 0 | 0 |
| Sugestões redundantes no caso pai e filho | 1 | 0 |
| Falha na inicialização restrita | 1 | 0 |
| Chamadas para registro manual e resultado | 2 | 1 |
| Chamadas do fluxo equivalente com retomada | 6 | 5 |
| Bytes de argumentos no fluxo equivalente | 2.029 | 1.795 |
| Bytes do resultado SDK no fluxo equivalente | 33.109 | 34.632 |
| Bytes de argumentos em todas as chamadas medidas | 14.216 | 13.982 |
| Bytes de resultado SDK em todas as chamadas medidas | 225.017 | 250.350 |
| Mediana da recuperação pelo SDK, ms | 68,7 | 72,6 |
| Mediana da observação e do planejamento pelo SDK, ms | 200,1 | 253,1 |

O teste de aceitação também percorre registro gerado, lote misto, falha
e reversão de lote, repetição idempotente, resultado inconclusivo,
finalização, retomada e cobertura de inventário. Não se mediram tokens nem
descoberta autônoma de defeitos. O total de sugestões diretas é contribuição
do planejador no cenário, com utilização por agentes ainda pendente.

## Instalação e limites de validação

A instalação guiada reúne ambiente, pacote, Skills e configuração assistida
em um comando com confirmação. A rota manual depende de instalar o pacote,
preview e gravação das Skills, e edição da configuração. Ambas exigem
verificação no cliente real.

No Linux, o ciclo guiado foi exercitado em diretórios isolados com dois wheels
privados da mesma versão e revisões diferentes. Foram verificados instalação
limpa, repetição, atualização, reparo, remoção repetida, rejeição de hash
incorreto, preservação de entrada TOML e Skill independentes, e conteúdo
dos backups. A primeira tentativa da sondagem revelou que o SDK não propagava
as variáveis de armazenamento. A etapa agora usa diretórios descartáveis
durante a instalação e propaga a configuração relevante durante o diagnóstico.
O ciclo foi repetido com sucesso. A distribuição padrão foi instalada
fora do checkout a partir de wheel e sdist, incluindo `uv tool install`
e `uvx`. Passaram também os sete testes do SDK contra o wheel instalado e
52 testes focados de planejamento, autorização, contratos e sessão. Em um
teste de diagnóstico separado, a CLI recebeu um caminho de dados inválido e
reportou erro de diretório e banco. Um processo MCP com caminhos próprios
persistiu e retomou a sessão pelo SDK.

## Regressão e revisão

A suíte integral Linux iniciou no commit `854fb05` e passou com 454 testes e
87% de cobertura. A rodada focada após a otimização do snapshot passou com
52 testes. A rodada de sessões e MCP após a correção da revisão passou com
97 testes, incluindo o novo teste de gravação após o prazo. Passaram Ruff,
formatação, Mypy estrito, catálogo, regras, Skills e fixtures, recursos
empacotados, índice, recuperação, hipóteses, demos SDK e validações de
contratos fictícios. A validação de distribuição incluiu wheel, sdist,
instalação fora do checkout e os sete testes SDK contra o wheel instalado.

O [comentário automatizado no PR](https://github.com/DouglasScholl/BugAtlas/pull/50#discussion_r4877668499)
identificou que `completed_discovery` aplicava o orçamento de execução a
um resultado já executado. O teste reproduziu a rejeição e confirmou a
correção no commit `b3a827e`. O mesmo teste confirma que um lote misto é
gravado e que o orçamento ainda bloqueia novas investigações. O GitHub
ainda não apresentou checks hospedados nem aprovação independente.

Consulte o [roteiro local](PHASE_09_7_LOCAL_ACCEPTANCE.md) para Windows, Codex
Desktop e os pares Luna/Sol. O diagnóstico local deve medir utilização real,
qualidade de investigação, defeitos distintos, falsos positivos, interações e
esforço. Pilot 05 permanece pendente e o benchmark formal permanece NO-GO.
