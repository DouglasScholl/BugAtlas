# Quadro de tarefas

Fonte inicial de gerenciamento. Aloque IDs sequenciais como `TASK-001` e `TASK-002` em coordenação com os responsáveis. Adicione um registro por tarefa usando o [modelo completo](../../templates/TASK.md), neste arquivo ou em arquivo individual ligado abaixo.

| ID | Título | Prioridade | Status | Responsável | Branch ou worktree | Atualização |
| --- | --- | --- | --- | --- | --- | --- |

## Estados

| Status | Significado |
| --- | --- |
| `BACKLOG` | Precisa de preparação ou priorização. |
| `READY` | Escopo e critérios claros. Dependências atendidas. |
| `IN_PROGRESS` | Reservada e em implementação. |
| `BLOCKED` | Precisa de uma ação ou dependência para avançar. |
| `TESTING` | Em validação técnica ou funcional. |
| `REVIEW` | Em revisão ou aguardando integração após validação. |
| `DONE` | Validada e integrada conforme a [Definition of Done](../TESTING.md#definition-of-done). |
| `CANCELLED` | Encerrada por decisão registrada. |

Antes de assumir, leia a versão mais recente da fonte, confirme que não há responsável ativo e registre responsável, branch ou worktree, data e `IN_PROGRESS`. Em caso de bloqueio, registre causa e próxima ação. Para liberar uma reserva, documente o estado e coordene a retomada com o sucessor.

Markdown não oferece reserva atômica. Enquanto usado, combine a ordem de reservas com um Orchestrator. Quando agentes concorrerem de fato, adote um rastreador com controle de concorrência adequado e confirme a exclusividade antes de começar.

## Migração do quadro

1. Escolha um único rastreador, como GitHub Issues ou Jira, e defina a política de atribuição e transições. Onde atribuições concorrentes puderem sobrescrever umas às outras, use um coordenador único ou um mecanismo que confirme a reserva condicionalmente.
2. Migre registros ativos com responsáveis, estados, critérios e links. Preserve o mapeamento entre `TASK-xxx` e o identificador externo.
3. Arquive o quadro local como histórico e substitua seu conteúdo ativo por um link ao rastreador. A partir da data da migração, atualize estados e responsáveis apenas nele. Handoffs, checkpoints e commits podem referenciar o ID.
