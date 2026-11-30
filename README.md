# Template para desenvolvimento multiagente

O agente é substituível. O conhecimento do projeto permanece no repositório. Use este template para alternar entre Codex, Claude Code, Cursor, Gemini CLI, GitHub Copilot e outras ferramentas, ou trabalhar em paralelo com branches isoladas.

## Inicialize um projeto

1. No GitHub, abra o template e selecione **Use this template → Create a new repository**. Confira proprietário e visibilidade antes de criar. Clone o repositório gerado e confirme `main` como branch padrão.
2. Escolha linguagem, framework, ferramentas e comandos do projeto. Documente problema, público, escopo e sucesso em [PROJECT.md](docs/PROJECT.md) e preencha [ARCHITECTURE.md](docs/ARCHITECTURE.md), [STANDARDS.md](docs/STANDARDS.md) e [PROJECT_STATE.md](docs/PROJECT_STATE.md).
3. Defina prioridades em [ROADMAP.md](docs/ROADMAP.md), crie as primeiras tarefas com o [modelo](templates/TASK.md) e registre-as no [quadro](docs/agents/TASKS.md). Descreva o vocabulário específico em [GLOSSARY.md](docs/GLOSSARY.md).
4. Defina as verificações em [TESTING.md](docs/TESTING.md), os cuidados em [SECURITY.md](docs/SECURITY.md) e habilite as configurações de [integração](CONTRIBUTING.md#configuração-no-github). Confirme a identidade Git autorizada e as permissões do autor e do revisor.
5. Abra o repositório na ferramenta e peça a leitura de [AGENTS.md](AGENTS.md). Os arquivos [Claude](CLAUDE.md), [Gemini](GEMINI.md), [Cursor](.cursor/rules/project.mdc) e [Copilot](.github/copilot-instructions.md) apontam para as mesmas instruções. Verifique se a ferramenta carregou as instruções e solicite leitura explícita quando necessário.
6. Selecione uma tarefa `READY`, reserve-a, crie a branch e comece pelo [protocolo](docs/agents/PROTOCOL.md). Após cada etapa funcional, registre um checkpoint e faça commit. Conclua com push, PR, revisão, verificações e auto-merge quando as condições estiverem satisfeitas.

## Retome ou paralelize o trabalho

Para substituir um agente, abra a tarefa, confirme a branch e o commit de referência, compare `git status` com o [handoff](docs/agents/HANDOFF.md) e leia o [checkpoint](docs/agents/CHECKPOINTS.md) mais recente que ainda corresponda ao estado. Depois de verificar alterações locais, retome pela próxima ação registrada.

Para trabalhar em paralelo, atribua tarefas distintas, combine a ordem de integração e use [Git Worktrees](CONTRIBUTING.md#git-worktrees). Use um responsável por tarefa e combine quem edita arquivos compartilhados. Com concorrência real, adote um [rastreador único](docs/agents/TASKS.md#migração-do-quadro).

## Estrutura

- Raiz e `.cursor/` contêm instruções, contribuição, segurança, histórico e configuração editorial.
- `.github/` contém formulários de issues, modelo de PR, instruções do Copilot e validação.
- `docs/` descreve projeto, estado, padrões, arquitetura, segurança e testes. `docs/agents/` guarda o contexto operacional e `docs/decisions/` reúne os ADRs.
- `templates/` oferece modelos reutilizáveis. `scripts/` contém o [validador](scripts/README.md). `src/` e `tests/` são pontos de partida para a estrutura escolhida pelo projeto.

## Prompts reutilizáveis

| Situação | Prompt |
| --- | --- |
| Inicializar | Leia AGENTS.md, transforme este briefing em requisitos verificáveis e preencha os documentos iniciais e o quadro. |
| Iniciar tarefa | Assuma TASK-001 se estiver READY e sem responsável. Verifique Git e dependências, reserve a tarefa e registre o plano. |
| Recuperar | Retome TASK-001 pela branch e pelo último handoff ou checkpoint. Confira o estado local e execute a próxima ação autorizada. |
| Revisar | Revise o diff e o commit atual de TASK-001 segundo os critérios, padrões, arquitetura, riscos e regressões. Registre evidências e achados. |
| Testar | Execute as verificações pertinentes a TASK-001. Registre comandos, resultados e o motivo de qualquer verificação pendente. |
| Registrar ADR | Use o modelo de ADR para registrar contexto, opções consideradas, decisão, consequências e referências. |
| Encerrar sessão | Atualize tarefa e handoff com estado do Git, arquivos, evidências e próxima ação. Distinga implementação, validação e integração. |
| Transferir | Registre checkpoint e handoff de TASK-001 e confirme com o sucessor a referência Git, os riscos e a próxima ação. |
| Auditar | Confira a hierarquia de fontes, valide a estrutura e aponte divergências com exemplos verificáveis. |

## Referências das ferramentas

[Codex](https://developers.openai.com/codex/guides/agents-md/) · [Claude Code](https://docs.anthropic.com/en/docs/claude-code/memory) · [Gemini CLI](https://geminicli.com/docs/cli/gemini-md/) · [Cursor](https://cursor.com/docs/rules) · [GitHub Copilot](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions)
