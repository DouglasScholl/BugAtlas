# Relatório de prontidão prática — Fase 09.6.7

## Decisão

A implementação integrada no merge `8ef76060431eca7e05400f187f1a466b3a8eb3f` está pronta para uma verificação de configuração conduzida pelo operador. Isso **não** comprova compatibilidade com o Codex Desktop nem melhora real na descoberta de defeitos. Este relatório não autoriza iniciar o Pilot 05 ou o benchmark formal.

## Prontidão técnica verificada

O checkout Linux foi sincronizado com `origin/main` no SHA exato do merge acima. Com CPython 3.12.14, a suíte completa passou: **453 testes em 333,13 segundos, com 89% de cobertura**. Passaram também: validação do catálogo (114 padrões, 26 heurísticas), 32 regras, seis Skills, 52 cenários de Skill em 11 dimensões, sincronização dos recursos do pacote e smoke de hipóteses; Ruff, formatação (296 arquivos), Mypy estrito (47 arquivos), validação do template e varredura de colisões de maiúsculas/minúsculas em 724 caminhos. O smoke STDIO com o SDK MCP oficial 1.30.0 passou.

Os scripts existentes construíram e validaram uma wheel de 445.856 bytes e um arquivo fonte de 290.362 bytes. O smoke isolado fora do checkout passou para ambos, incluindo doctor, índice, sessões, Skills, MCP/SDK, `uv tool install` e `uvx`. Para repetir a validação das distribuições, na raiz do checkout com o ambiente de desenvolvimento instalado, execute:

```sh
uv build --clear --out-dir dist
python scripts/validate-distributions.py
python scripts/smoke-distributions.py
```

O último comando instala cada arquivo em ambientes virtuais localizados fora do checkout e roda os smokes do pacote, inclusive o handshake MCP com o SDK oficial. A instalação e reinstalação isoladas via uv passaram no Linux; o `doctor` passou com caminhos temporários graváveis; a simulação, instalação e reinstalação das seis Skills passaram em destino temporário. Os demais comandos e resultados exatos constam em [TASK-046](agents/TASKS.md#task-046--integrated-validation-and-practical-readiness).

Esses testes comprovam o protocolo do servidor, não o comportamento do cliente. A configuração MCP ainda precisa ser verificada em uma instalação real do Codex Desktop.

O caminho suportado é a wheel privada da revisão validada ou um checkout privado para desenvolvimento. Os guias existentes em [inglês](INSTALLATION.md) e [português](INSTALACAO.md) documentam Linux e Windows PowerShell. Esta tarefa executou apenas Linux. Windows, carregamento pelo Codex Desktop e conexão Playwright MCP no host dependem do ambiente do operador.

## Checklist do operador

1. No Linux ou Windows, use Python 3.12+, acesso Git ao repositório privado e uv 0.13.9+. Use a wheel de um artefato de distribuição bem-sucedido da revisão validada, se disponível. Nesta tarefa não havia execução/artefato hospedado para o SHA do merge; se não houver artefato, faça checkout desse SHA privado e construa com `uv sync --locked` e `uv build --clear --out-dir dist`.

   Atualização no Linux com wheel baixada:

   ```sh
   uv tool install --reinstall --from "$HOME/Downloads/bugatlas-0.1.0.dev0-py3-none-any.whl" bugatlas
   bugatlas doctor
   ```

   Atualização no Windows PowerShell com wheel baixada:

   ```powershell
   $wheel = "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
   uv tool install --force --from $wheel bugatlas
   bugatlas doctor
   ```

   Para um checkout de desenvolvimento, use `uv sync --locked` e `uv run --locked bugatlas doctor`.

2. Para instalar ou atualizar as seis Skills, use os comandos da modalidade instalada.

   Wheel privada:

   ```sh
   bugatlas skills list
   bugatlas skills install --client codex --dry-run
   bugatlas skills install --client codex
   ```

   Checkout de desenvolvimento:

   ```sh
   uv run --locked bugatlas skills list
   uv run --locked bugatlas skills install --client codex --dry-run
   uv run --locked bugatlas skills install --client codex
   ```

   Confira o destino e as alterações mostradas. Repita a instalação após atualizar o BugAtlas; o instalador gerencia arquivos próprios e preserva edições locais.
3. Preserve as demais entradas da configuração MCP do Codex Desktop. Para a wheel privada instalada, use o executável `bugatlas` no `PATH` ou seu caminho absoluto, conforme o [guia de instalação](INSTALLATION.md). Para o checkout de desenvolvimento, use o executável `uv` e substitua o exemplo pelo caminho absoluto do checkout:

   ```toml
   [mcp_servers.bugatlas]
   command = "uv"
   args = ["--directory", "/home/usuario/src/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio"]
   ```

   Esse é o modo já documentado no [guia Codex](agents/codex.md). Reinicie o Codex após salvar a configuração.

   Para a wheel privada, a entrada MCP documentada é:

   ```toml
   [mcp_servers.bugatlas]
   command = "bugatlas"
   args = ["mcp", "serve"]
   ```

   Consulte o [guia Codex](agents/codex.md) para a localização da configuração. No Windows, prefira caminho absoluto com barras `/` quando necessário.
4. Verifique a instalação no terminal com `bugatlas doctor --format json` para a wheel ou `uv run --locked bugatlas doctor --format json` para o checkout. Depois reinicie o Codex e confira, em uma sessão real, que as ferramentas MCP BugAtlas esperadas aparecem. O Codex inicia o servidor STDIO pela configuração; só essa sessão real comprova a conectividade do cliente.
5. Siga o [guia de início](getting-started.md) para autorizar um alvo fictício ou descartável, definir escopo e exclusões, conta de teste, condição de parada e orçamento de interações com o browser. Inicie uma sessão, explore apenas comportamento visível, registre evidências e resultados sanitizados, gere e revise o relatório.
6. Recolha o relatório e o ID/revisão da sessão. Mantenha a telemetria local de chamadas MCP observadas pelo servidor separada das contagens de browser informadas pelo host e das medidas informadas pelo agente; registre métricas ausentes como indisponíveis. Consulte [Telemetria](TELEMETRY.md) e o [guia de contabilização do browser](../benchmark/browser_accounting/README.md). Guarde relatórios brutos e logs de contabilização em armazenamento aprovado pelo operador, fora do espaço legível pelo agente avaliado.

## Comparação diagnóstica prática

O protocolo futuro de quatro execuções está em [`benchmark/PRACTICAL_DIAGNOSTIC.md`](../benchmark/PRACTICAL_DIAGNOSTIC.md). Ele usa o app fictício Almost Works em Blind Mode, sem revelar materiais do desafio, e mantém equivalentes revisão do app, estado inicial, objetivo, conta, modelo, browser e orçamento. Nenhum ensaio de agente foi executado nesta tarefa Cloud. O diagnóstico permanece separado do benchmark formal congelado e não altera protocolo, ground truth, limites ou critérios de prontidão.

## Defeitos bloqueadores, limitações e gates

**Defeitos técnicos bloqueadores:** nenhum encontrado nos testes Linux concluídos de regressão, protocolo, catálogo, Skills, pacote e distribuição. **Gates do operador:** instalação/atualização Windows, carregamento MCP no Codex Desktop e compatibilidade real do proxy com Playwright MCP ainda não foram verificados localmente; devem ser concluídos antes de iniciar o Pilot 05.

Limitações conhecidas que não bloqueiam os checks técnicos:

- Os metadados de aplicabilidade contextual cobrem atualmente os 12 padrões adicionados recentemente; os demais registros ainda não possuem esses metadados.
- Cenários fictícios mediram aumentos de 31,5–44,3% no tamanho serializado das respostas. São contagens de bytes, não medições de tokenizer nem uso real de tokens.
- A revisão semântica humana independente do catálogo ainda está pendente.
- Avaliações sintéticas não demonstram melhoria na descoberta de defeitos no mundo real.
- Execução local no Windows e compatibilidade do Codex Desktop/Playwright MCP ainda exigem verificação do operador.

Os caminhos padrão de cache e dados deste ambiente eram somente leitura. A instalação e o `doctor` passaram após configurar caminhos graváveis no workspace e em diretórios temporários. Isso é uma limitação do ambiente de execução, não evidência de defeito de instalação do produto. Nenhum comando Windows foi executado nesta tarefa Cloud. O Pilot 05 continua **PENDENTE** até o operador concluir as verificações do cliente real e do contador independente descritas no [gate de prontidão](PILOT_05_READINESS.md). O benchmark formal continua **NO-GO** sob as salvaguardas existentes, incluindo ground truth externo congelado, adjudicação independente, controles e revisão independente.

## Congelamento de desenvolvimento

Após esta fase, priorize testes práticos e corrija apenas falhas ou ineficiências medidas durante o uso. Adie Inspector, interface gráfica, Knowledge Packs, orquestração multiagente, monitoramento contínuo e extensões arquiteturais especulativas. Não adicione padrões ao catálogo, ferramentas MCP, Skills, planners ou dependências de runtime sem evidência prática.
