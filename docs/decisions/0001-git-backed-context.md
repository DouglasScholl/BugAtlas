# ADR 0001 — Git como base do contexto

- Data — 2026-11-24
- Status — `ACCEPTED`

## Contexto e problema

Sessões e ferramentas de agentes podem mudar durante uma tarefa. O projeto precisa recuperar contexto e identificar o estado exato do trabalho com as ferramentas que a equipe já utiliza.

## Alternativas consideradas

- Registrar o contexto em arquivos Markdown versionados.
- Exigir um rastreador externo ou um serviço MCP desde a inicialização.

## Decisão e justificativa

Adotar Markdown no Git como base portátil e separar requisitos, decisões e registros operacionais. Permitir que o rastreador externo substitua o quadro local quando for necessário coordenar reservas concorrentes.

## Consequências e impactos

Agentes podem ler o conjunto relevante por tarefa, recuperar referências e auditar mudanças. As equipes precisam registrar checkpoints durante a execução. Projetos com reserva concorrente exigem coordenação externa para reservar com exclusividade.

## Referências

[Protocolo](../agents/PROTOCOL.md) · [Quadro de tarefas](../agents/TASKS.md)
