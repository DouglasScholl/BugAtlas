# Protocolo de colaboração

1. **Inicialização.** Siga [AGENTS.md](../../AGENTS.md). Abra o estado do Git, o resumo do projeto, a tarefa e o handoff ou checkpoint pertinente. Carregue detalhes de módulos, padrões, ADRs, testes e memórias conforme a necessidade.
2. **Seleção e reserva.** Escolha trabalho `READY` com dependências atendidas. Confira responsável e escopo de arquivos, reserve no [quadro oficial](TASKS.md), anuncie a worktree e confirme a reserva antes de editar. Coordene mudanças compartilhadas e a ordem de integração.
3. **Planejamento.** Vincule critérios de aceitação às verificações, delimite os arquivos, alinhe interfaces e grave um checkpoint. Uma sessão pode cumprir vários papéis conforme [ROLES.md](ROLES.md).
4. **Implementação.** Trabalhe na branch da tarefa. Em paralelo, prefira uma worktree por branch. Grave checkpoints nas transições relevantes e faça commits atômicos após revisar, validar e atualizar os registros.
5. **Validação e integração.** Registre resultados observados no quadro e no checkpoint. Faça push, crie ou reutilize a PR e encaminhe a revisão. Siga as condições de [revisão e auto-merge](../../CONTRIBUTING.md#commits-e-pull-requests), com aprovação humana para mudanças críticas.
6. **Transferência.** Publique o contexto no Git ou no rastreador oficial e guarde um [handoff](HANDOFF.md) com commit, estado local e próxima ação. Confirme com o sucessor a referência de recuperação e atualize a reserva no registro canônico.
7. **Conflitos.** Pause a edição dos arquivos em conflito, compare a base e o diff das branches e coordene a solução com os responsáveis. Após conciliar, execute novamente os testes. Escale desacordos de escopo ou arquitetura ao mantenedor.
8. **Recuperação.** Confirme branch, worktree, HEAD e alterações locais. Compare o último checkpoint com o estado observado, recupere o último ponto confiável e registre divergências e validações pendentes. Se trabalho local estiver inacessível, coordene com o dono antes de refazê-lo.
9. **Encerramento.** Atualize tarefa, estado do projeto (se relevante), ADR e handoff conforme aplicável. Após merge confirmado, sincronize `main`, marque `DONE`, registre o SHA integrado e disponibilize a próxima prioridade.

Em sessões sequenciais, o sucessor assume a reserva após o handoff. Em sessões simultâneas, mantenha reservas distintas e alinhe mudanças em interfaces antes de implementá-las. Worktrees isolam arquivos locais, mas alterações incompatíveis ainda podem conflitar no merge.

## Fontes de verdade

| Informação | Fonte |
| --- | --- |
| Comportamento dos agentes | [AGENTS.md](../../AGENTS.md) |
| Requisitos e escopo | [PROJECT.md](../PROJECT.md) |
| Arquitetura atual | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Padrões técnicos | [STANDARDS.md](../STANDARDS.md) |
| Gerenciamento de tarefas | [TASKS.md](TASKS.md) ou o rastreador oficial |
| Resumo atual | [PROJECT_STATE.md](../PROJECT_STATE.md) |
| Transferência de contexto | [HANDOFF.md](HANDOFF.md) |
| Progresso intermediário | [CHECKPOINTS.md](CHECKPOINTS.md) |
| Conhecimento duradouro | [MEMORY.md](MEMORY.md) |
| Motivações e escolhas arquiteturais | [ADRs](../decisions/README.md) |
| Implementação existente | Código-fonte no commit de referência |
| Evidência de comportamento | Testes e resultados verificáveis no commit e ambiente registrados |

Se documentos e implementação divergirem, confirme a referência Git, investigue o histórico e as evidências, e reporte a divergência antes de mudanças relevantes. Combine qual correção é necessária. Use links para evitar cópias de dados e atualize o documento responsável.

## Integração futura com MCP

O fluxo funciona com Git e Markdown. Se houver um servidor MCP, ele poderá expor leituras sob demanda em `get_project_context`, `get_project_standards`, `get_current_task`, `get_last_checkpoint` e `get_project_summary`. As operações `claim_task`, `release_task`, `update_task_status`, `save_checkpoint`, `register_decision` e `handoff_task` podem escrever na fonte canônica.

Mantenha IDs, autoria, datas, referências Git e permissões consistentes entre clientes. Modele reserva como operação atômica condicionada ao estado atual e use controle de versão dos registros para impedir sobrescritas concorrentes. Preserve rastreabilidade e trate novas tentativas de escrita com o mesmo identificador de requisição como uma única operação.
