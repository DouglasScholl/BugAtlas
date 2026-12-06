<p align="center"><img src="assets/brand/readme-banner.png" alt="BugAtlas — Dê aos agentes de IA os instintos de um engenheiro de QA" width="100%"></p>

# BugAtlas

**Dê aos agentes de IA os instintos de um engenheiro de QA.**

BugAtlas é um mecanismo de conhecimento de código aberto para testes exploratórios de software com IA. Ele ajuda agentes a planejar e documentar investigações. Ele reúne padrões de defeitos, heurísticas, busca contextual, geração de hipóteses, Agent Skills portáveis, ferramentas MCP e sessões recuperáveis. Para interagir com um aplicativo, o agente pode usar um servidor de navegador separado, como Playwright MCP.

## O que ele resolve

Agentes que automatizam navegadores podem seguir o caminho feliz e deixar passar limites, mudanças de estado, problemas de persistência e combinações entre funcionalidades. BugAtlas sugere caminhos de investigação e ajuda a registrar evidências. A pessoa responsável define o escopo autorizado, fornece dados controlados e revisa as conclusões.

## Recursos

- 100 padrões de defeitos em 12 categorias e 25 heurísticas de teste reutilizáveis.
- Busca contextual explicável e geração de hipóteses delimitadas.
- Seis Agent Skills para exploração, análise de contexto, descoberta, investigação e relatórios.
- Servidor MCP local para conhecimento, hipóteses e sessões persistentes.
- Índice SQLite recriável e banco SQLite separado para sessões.

## Início rápido

O repositório do BugAtlas está **privado**. É necessário ter acesso ao GitHub, Git, Python 3.12 ou superior e uv. No PowerShell, Linux ou macOS:

```sh
git clone https://github.com/DouglasScholl/BugAtlas.git
cd BugAtlas
uv sync --locked
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas index build
```

Depois, configure BugAtlas MCP e, se necessário, Playwright MCP no seu agente. As skills devem ser copiadas por inteiro para a pasta de descoberta do cliente.

## Como instalar e começar

- [Como instalar](docs/SOURCE_CHECKOUT.md) — requisitos, Windows/Linux/macOS, instalação privada, skills, MCP e armazenamento.
- [Primeiros passos](docs/getting-started.md) — fluxo completo de uma sessão exploratória.
- [Integração com OpenAI Codex](docs/agents/codex.md) — configuração recomendada.
- [Outros clientes MCP](docs/agents/README.md) — Claude Code, Cursor e clientes genéricos.
- [Receitas de prompts](docs/prompt-cookbook.md) — exemplos para copiar e adaptar.
- [Demonstração Almost Works](docs/almost-works.md) — aplicativo fictício independente em Blind Mode.
- [Solução de problemas](docs/troubleshooting.md).

Não há instalação pelo PyPI ou outro registro público. O caminho atual usa o checkout privado do GitHub.

## Documentação e avaliação

[Arquitetura](docs/ARCHITECTURE.md) · [MCP](docs/MCP.md) · [Agent Skills](docs/AGENT_SKILLS.md) · [Sessões](docs/SESSIONS.md) · [Avaliação de recuperação](docs/RETRIEVAL_EVALUATION.md) · [Roteiro](docs/ROADMAP.md) · [Contribuição](CONTRIBUTING.md)

As avaliações incluídas são verificações locais e cenários escritos para o projeto; ainda não são um benchmark público da eficácia de agentes. O catálogo também precisa de revisão humana independente.

## Contribuir

Profissionais de QA podem propor padrões de defeitos, heurísticas e regras de combinação sem programar em Python pelo [formulário de contribuição de conhecimento](.github/ISSUE_TEMPLATE/knowledge.yml). Também há formulários para [relatar defeitos](.github/ISSUE_TEMPLATE/bug.yml) e [propor recursos](.github/ISSUE_TEMPLATE/feature.yml).

## Licença

O repositório contém a licença [MIT](LICENSE) e permanece privado.
