# Padrões técnicos

Defina os padrões conforme o ecossistema escolhido. Registre comandos reais assim que configurados.

| Tópico | Convenção a definir |
| --- | --- |
| Nomenclatura | Formatos por tipo de símbolo, arquivo, módulo e interface. |
| Organização | Fronteiras, visibilidade, reutilização e regras de dependência. |
| Erros | Classes ou códigos, propagação, contexto seguro e comportamento de recuperação. |
| Logging | Estrutura, níveis, destino, correlação e filtragem de dados sensíveis. |
| Documentação | Contratos públicos, exemplos e manutenção no mesmo diff da mudança. |
| Dependências | Origem, versão, lockfile quando aplicável, atualização e justificativa. |
| Testes | Localização, nomes, dados de teste, comandos e critérios de cobertura do projeto. |
| Qualidade | Formatação, análise estática, revisão, verificações obrigatórias e evidências. |

Preserve as convenções do repositório. Justifique exceções no contexto da tarefa e registre um ADR quando afetarem a arquitetura.

## Commits

Use `<type>(<scope>): <description>` em inglês, de forma concisa e no imperativo. Tipos permitidos: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `style`, `ci`, `build` e `revert`. Exemplo: `fix(api): handle invalid request parameters`. Associe a tarefa no corpo ou em um trailer como `Refs: TASK-001`.

Use commits atômicos e a identidade Git autorizada. Siga o [fluxo automático de commit, PR, revisão e merge](../CONTRIBUTING.md#commits-e-pull-requests).
