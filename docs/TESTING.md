# Qualidade e testes

Preencha o comando, o ambiente, os dados de teste e a política de execução por tipo. Selecione o menor conjunto que cubra o risco e os critérios de aceitação.

| Tipo | Aplicação | Comando ou roteiro |
| --- | --- | --- |
| Unitário | Comportamentos isolados e limites. | A definir. |
| Integração | Contratos entre componentes ou serviços. | A definir. |
| Ponta a ponta | Jornadas críticas em ambiente representativo. | A definir. |
| Regressão | Reproduzir o defeito e confirmar sua correção. | A definir. |
| Segurança | Permissões, entradas, exposição de dados e dependências. | A definir. |
| Exploratório | Avaliar cenários ainda pouco conhecidos. | A definir. |

Associe cada critério a um teste ou evidência no [plano de testes](../templates/TEST_PLAN.md). Registre comando, data, referência Git, ambiente relevante, resultado e local da evidência sanitizada. Declare `não executado` e indique motivo e impacto quando houver bloqueio. Registre `aprovado` somente após executar e observar o resultado.

## Definition of Done

- [ ] Implementação concluída e critérios de aceitação atendidos.
- [ ] Testes pertinentes e verificações obrigatórias executados e aprovados.
- [ ] Ausência de regressões conhecidas e de problemas críticos de segurança.
- [ ] Diff revisado e documentação atualizada quando necessário.
- [ ] Integração confirmada e status da tarefa atualizado.
- [ ] Handoff registrado quando houver continuidade ou transferência.
