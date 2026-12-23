<p align="center"><img src="assets/brand/readme-banner.png" alt="BugAtlas — Dê aos agentes de IA os instintos de um engenheiro de QA" width="100%"></p>

# BugAtlas

**Dê aos agentes de IA os instintos de um engenheiro de QA.**

BugAtlas é um mecanismo de conhecimento de código aberto para testes exploratórios de software com IA. Ele ajuda agentes a planejar e documentar investigações. Ele reúne padrões de defeitos, heurísticas, busca contextual, geração de hipóteses, Agent Skills portáveis, ferramentas MCP e sessões recuperáveis. Para interagir com um aplicativo, o agente pode usar um servidor de navegador separado, como Playwright MCP.

## O que ele resolve

Agentes que automatizam navegadores podem seguir o caminho feliz e deixar passar limites, mudanças de estado, problemas de persistência e combinações entre funcionalidades. BugAtlas sugere caminhos de investigação e ajuda a registrar evidências. A pessoa responsável define o escopo autorizado, fornece dados controlados e revisa as conclusões.

## Recursos

- 130 padrões de defeitos em 12 categorias, 26 heurísticas de teste reutilizáveis, 32 regras de combinação e 93 regras de domínio.
- Busca contextual explicável e geração de hipóteses delimitadas.
- Seis Agent Skills para exploração, análise de contexto, descoberta, investigação e relatórios.
- Servidor MCP local para conhecimento, hipóteses e sessões persistentes.
- Índice SQLite recriável e banco SQLite separado para sessões.

## Início rápido

O BugAtlas é distribuído de forma privada e traz o próprio runtime: não é preciso Python,
Git nem uv. Na página da release privada, baixe e execute:

- **Windows:** `BugAtlas-Setup.exe`
- **Linux:** `bugatlas-install.sh` (com o pacote `bugatlas-<versão>-linux-x86_64.tar.gz` na
  mesma pasta) e depois `sh bugatlas-install.sh`

Confirme o plano exibido e reinicie o Codex. Depois, use `bugatlas update`,
`bugatlas repair`, `bugatlas doctor` e `bugatlas uninstall`.

## Como instalar e começar

- [Como instalar](docs/INSTALACAO.md) — Windows, Linux, atualização, reparo, desinstalação e migração.
- [Primeiros passos](docs/getting-started.md) — fluxo completo de uma sessão exploratória.
- [Integração com OpenAI Codex](docs/agents/codex.md) — configuração recomendada.
- [Outros clientes MCP](docs/agents/README.md) — Claude Code, Cursor e clientes genéricos.
- [Receitas de prompts](docs/prompt-cookbook.md) — exemplos para copiar e adaptar.
- [Demonstração Almost Works](docs/almost-works.md) — aplicativo fictício independente em Blind Mode.
- [Solução de problemas](docs/troubleshooting.md).

Não há instalação pelo PyPI ou outro registro público. Checkout do código-fonte e instalação manual estão na [instalação avançada](docs/ADVANCED_INSTALLATION.md).

## Documentação e avaliação

[Arquitetura](docs/ARCHITECTURE.md) · [MCP](docs/MCP.md) · [Agent Skills](docs/AGENT_SKILLS.md) · [Sessões](docs/SESSIONS.md) · [Avaliação de recuperação](docs/RETRIEVAL_EVALUATION.md) · [Contribuição](CONTRIBUTING.md)

As avaliações incluídas são verificações locais e cenários escritos para o projeto; ainda não são um benchmark público da eficácia de agentes. O catálogo também precisa de revisão humana independente.

## Contribuir

Profissionais de QA podem propor padrões de defeitos, heurísticas e regras de combinação sem programar em Python pelo [formulário de contribuição de conhecimento](.github/ISSUE_TEMPLATE/knowledge.yml). Também há formulários para [relatar defeitos](.github/ISSUE_TEMPLATE/bug.yml) e [propor recursos](.github/ISSUE_TEMPLATE/feature.yml).

## Licença

O repositório contém a licença [MIT](LICENSE) e permanece privado.
