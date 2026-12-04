<p align="center"><img src="assets/brand/readme-banner.png" alt="BugAtlas — Dê aos agentes de IA os instintos de um engenheiro de QA" width="100%"></p>

# BugAtlas

**Dê aos agentes de IA os instintos de um engenheiro de QA.** Um mecanismo de conhecimento de código aberto para testes exploratórios de software com IA.

O BugAtlas complementa a automação de navegador com padrões de defeitos, heurísticas de QA, recuperação contextual, hipóteses explicáveis e cobertura de sessões. O agente decide o que investigar; o BugAtlas oferece inteligência exploratória; o Playwright executa ações no navegador.

## Início rápido

O BugAtlas é executado atualmente a partir do repositório privado. Com Python 3.12 ou superior e [uv](https://docs.astral.sh/uv/getting-started/installation/) instalados, use um checkout autenticado:

```sh
uv sync --locked
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas knowledge search --context examples/contexts/helpdesk.yaml
uv run --locked bugatlas mcp serve --transport stdio
```

## Como funciona

```mermaid
flowchart LR
    Skills[BugAtlas Agent Skills] --> Agent[Agente de IA - coordena decisões]
    Agent <-->|buscas, hipóteses e sessões| MCP[BugAtlas MCP]
    MCP --> Catalog[Catálogo de conhecimento]
    Catalog --> Retrieval[Mecanismo de recuperação]
    Catalog --> Heuristics[Mecanismo de heurísticas]
    MCP <--> Retrieval
    MCP <--> Heuristics
    MCP <--> Sessions[Sessões e cobertura]
    Agent <-->|ações e observações| PW[Playwright MCP - automação de navegador]
    PW <--> AUT[Aplicação em teste]
```

**O BugAtlas oferece inteligência exploratória. O Playwright oferece automação de navegador. O agente coordena os dois.**

## Recursos

- Catálogo YAML versionado de padrões de defeitos, heurísticas e regras de combinação.
- Recuperação contextual estruturada, lexical e híbrida, com explicações.
- Hipóteses limitadas e contextualizadas, com referências às fontes.
- Ferramentas MCP locais por STDIO e seis Agent Skills portáveis.
- Sessões locais persistentes, cobertura com escopo, recomendações e relatórios.

## Demonstração

O fluxo demonstrativo no README em inglês é **ilustrativo**. Os exemplos MCP e de sessões são fixtures reais, sanitizadas e baseadas em contexto fictício. Não documentam execução de navegador nem um defeito descoberto. Veja as [notas da demonstração](docs/DEMO.md), o [guia de arquitetura](docs/ARCHITECTURE.md), a [configuração MCP](docs/MCP.md), o [guia das skills](skills/README.md) e as [sessões](docs/SESSIONS.md).

## Contribuir

É possível propor padrões de defeitos, heurísticas e regras de combinação sem programar em Python. Comece pelo [guia de contribuição](CONTRIBUTING.md) e use o [formulário de contribuições de conhecimento](.github/ISSUE_TEMPLATE/knowledge.yml). Também há formulários para [relatar defeitos](.github/ISSUE_TEMPLATE/bug.yml) e [propor recursos](.github/ISSUE_TEMPLATE/feature.yml). Confira as demais instruções no [README em inglês](README.md).

[Licença MIT](LICENSE) · [Estado do projeto](docs/PROJECT_STATE.md) · [Roteiro](docs/ROADMAP.md)
