# Instalar o BugAtlas

O BugAtlas requer Python 3.12 ou superior. A wheel inclui o catálogo completo de conhecimento
e as seis Agent Skills. Ao iniciar, o programa localiza esses recursos no pacote instalado,
cria o índice SQLite FTS5 derivado no cache do usuário quando necessário e abre o banco
persistente de sessões no diretório de dados. O servidor MCP principal não exige clone do
repositório nem instalação do Playwright.

## Instalação privada atual

O repositório é privado e ainda não há pacote publicado. Uma pessoa com acesso pode criar os
artefatos com `uv build`; a CI guarda a wheel e o arquivo de código-fonte como
`bugatlas-distributions-<commit>` por 30 dias. Baixe o artefato autenticado no GitHub privado,
extraia a wheel e instale:

```powershell
uv tool install --from "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl" bugatlas
bugatlas doctor
bugatlas mcp serve
```

O ambiente isolado do uv instala as dependências de execução declaradas. Para outras formas de
instalação do mesmo arquivo local:

```powershell
python -m pip install "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
pipx install "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
uvx --from "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl" bugatlas doctor
```

Substitua por `bugatlas-0.1.0.dev0.tar.gz` para instalar a distribuição de código-fonte.
Essas opções não exigem clone. Para desenvolvimento no repositório, continue usando
`uv sync --locked` e `uv run bugatlas ...`.

Somente após uma publicação aprovada, os comandos planejados para o índice público serão:

```powershell
uv tool install bugatlas
uvx bugatlas mcp serve
```

Eles ainda não funcionam pelo PyPI. A consulta JSON do PyPI para `bugatlas` retornou HTTP 404
em 04/12/2026; isso não reserva o nome nem garante disponibilidade futura. Confira novamente
antes do lançamento.

## Configuração MCP

Após instalar com `uv tool install`, confirme que `bugatlas` está no `PATH`. No Codex, adicione
o bloco abaixo a `~/.codex/config.toml`, preservando as configurações existentes:

```toml
[mcp_servers.bugatlas]
command = "bugatlas"
args = ["mcp", "serve"]
```

No Windows, prefira o comando pelo `PATH`. Se precisar usar um caminho absoluto no TOML,
use barras `/`, por exemplo `"C:/Users/Ana Silva/AppData/Roaming/uv/tools/bugatlas/Scripts/bugatlas.exe"`.

Claude Code e Cursor usam declarações JSON para STDIO. Adicione o servidor aos itens já
existentes:

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "bugatlas",
      "args": ["mcp", "serve"]
    }
  }
}
```

Em um cliente MCP genérico, execute `bugatlas` com os argumentos `mcp` e `serve`. O BugAtlas
nunca edita os arquivos de configuração do cliente. A conexão real com Codex, Claude Code e
Cursor ainda não foi testada nesta etapa; a CI fará um handshake real com o SDK oficial MCP.

O Playwright MCP é independente e opcional. A instalação oficial requer Node.js 20 ou superior
e usa `npx @playwright/mcp@latest`; o navegador é baixado no primeiro uso. O núcleo do
BugAtlas não exige Node.js, Playwright ou chave de API.

## Instalar Agent Skills

Escolha e confira o destino antes da instalação. O comando mostra as operações e aceita
simulação:

```powershell
bugatlas skills list
bugatlas skills install --client codex --dry-run
bugatlas skills install --client codex
bugatlas skills uninstall --client codex --destination "$HOME\.agents\skills" --dry-run
bugatlas skills uninstall --client codex --destination "$HOME\.agents\skills"
```

Também são aceitos `claude-code`, `cursor` e `generic`. Destinos documentados: Codex, projeto
`.agents/skills/` ou usuário `~/.agents/skills/`; Claude Code, projeto `.claude/skills/` ou
usuário `~/.claude/skills/`; Cursor, projeto `.agents/skills/` ou `.cursor/skills/` e usuário
`~/.agents/skills/` ou `~/.cursor/skills/`. Inicie uma nova sessão no cliente após instalar.
Os arquivos seguem o padrão Agent Skills; a ativação específica nos clientes não foi testada.
O Codex usa `~/.agents/skills` como padrão. Para migrar skills antigas do BugAtlas sem
manifesto de propriedade, primeiro revise a simulação e depois autorize a migração:

```powershell
bugatlas skills install --client codex --migrate-legacy --dry-run
bugatlas skills install --client codex --migrate-legacy
```

As cópias reconhecidas são guardadas em `~/.agents/skills.bugatlas-backups/`. Diretórios com
conteúdo desconhecido ou propriedade incerta não são alterados. Consulte o guia de
[Instalação](INSTALLATION.md) para as etapas seguras de atualização no Windows.

Cada skill instalada inclui um manifesto oculto de propriedade. Repetir a instalação é seguro;
atualizações usam a versão do pacote, skills de terceiros não são substituídas e a remoção
apaga apenas arquivos inalterados registrados pelo BugAtlas. Alterações locais e arquivos
adicionais são mantidos. A configuração do cliente não é modificada.

## Diagnóstico e armazenamento

Execute `bugatlas doctor` ou `bugatlas doctor --format json`. O diagnóstico verifica
dependências, catálogo e regras empacotados, SQLite FTS5 e, se necessário, prepara o índice e
o esquema do banco de sessões. Valores de configuração não são exibidos. Para reconstruir o
índice manualmente, use `bugatlas index build`.

| Dados | Localização padrão |
| --- | --- |
| Configuração | Windows `%LOCALAPPDATA%\BugAtlas\config`; macOS `~/Library/Application Support/BugAtlas/config`; Linux `$XDG_CONFIG_HOME/bugatlas` ou `~/.config/bugatlas` |
| Cache do índice | Windows `%LOCALAPPDATA%\BugAtlas\cache\indexes`; macOS `~/Library/Caches/BugAtlas/indexes`; Linux `$XDG_CACHE_HOME/bugatlas/indexes` ou `~/.cache/bugatlas/indexes` |
| Banco de sessões | Windows `%LOCALAPPDATA%\BugAtlas\sessions.sqlite3`; macOS `~/Library/Application Support/BugAtlas/sessions.sqlite3`; Linux `$XDG_DATA_HOME/bugatlas/sessions.sqlite3` ou `~/.local/share/bugatlas/sessions.sqlite3` |
| Logs locais | Diretório `logs` na base de dados da plataforma |

Use `BUGATLAS_CONFIG_DIR`, `BUGATLAS_CACHE_DIR`, `BUGATLAS_DATA_DIR` ou `BUGATLAS_LOGS_DIR`
para alterar diretórios. `BUGATLAS_SESSION_STORE` define o arquivo do banco. `BUGATLAS_ROOT`
e `BUGATLAS_INDEX` alteram os caminhos de catálogo e índice. Os recursos instalados são
somente leitura; o índice derivado pode ser reconstruído.

O banco de sessões é dado persistente. Migrações compatíveis são aplicadas ao abrir o banco,
sem apagá-lo ou substituí-lo. Na primeira inicialização do macOS, um banco legado em
`~/.local/share/bugatlas/sessions.sqlite3` (ou equivalente de `XDG_DATA_HOME` ou
`LOCALAPPDATA`) é copiado com a API de backup do SQLite para Application Support. O original
permanece como cópia de segurança. Se houver bancos nas duas localizações sem um marcador de
migração concluída, a inicialização para com um erro de conflito. Faça backup e escolha um
arquivo com `BUGATLAS_SESSION_STORE`. Desinstalar o BugAtlas ou as skills não remove o histórico.

## Atualizar e desinstalar

Para atualizar a partir de uma wheel privada: `uv tool install --reinstall --from <wheel>
bugatlas`. Depois de publicado no PyPI, o comando planejado é `uv tool upgrade bugatlas`.
Para pipx, use `pipx upgrade bugatlas` quando instalado do índice, ou reinstale a wheel local.
Com pip, use `python -m pip install --upgrade <wheel>`. Atualize as skills repetindo o comando
`skills install`; ele detecta versões novas e mantém edições locais.

Use `uv tool uninstall bugatlas`, `pipx uninstall bugatlas` ou `python -m pip uninstall bugatlas`,
conforme o instalador. Remova as skills separadamente com `bugatlas skills uninstall --client
<cliente> --destination <diretório>`. Nenhum desses comandos exclui o banco de sessões ou o
cache. O cache pode ser removido e reconstruído. Para excluir o histórico, faça backup e apague
explicitamente o arquivo de banco documentado.

A wheel é Python puro. Linux e CPython 3.12 foram testados localmente. Windows e macOS estão
incluídos na matriz do GitHub Actions, mas aguardam os resultados hospedados. O requisito de
Python é 3.12 ou superior.

## Windows: Codex privado e Playwright MCP opcional

1. Instale Python 3.12+, [uv](https://docs.astral.sh/uv/getting-started/installation/) e, apenas
   para Playwright, Node.js 20+. Entre na conta GitHub com acesso ao repositório privado BugAtlas
   e baixe `bugatlas-distributions-<commit>` de uma execução bem-sucedida da CI. Extraia a wheel
   para Downloads.
2. No PowerShell:

   ```powershell
   $wheel = "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
   uv tool install --from $wheel bugatlas
   bugatlas doctor
   bugatlas skills install --client codex --dry-run
   bugatlas skills install --client codex
   ```

3. Abra `$HOME\.codex\config.toml` em um editor e adicione o bloco TOML do BugAtlas acima,
   sem remover o conteúdo existente. Se Node.js 20+ estiver instalado, adicione também:

   ```toml
   [mcp_servers.playwright]
   command = "npx"
   args = ["@playwright/mcp@latest"]
   ```

4. Reinicie o Codex e confira se as ferramentas do BugAtlas aparecem. O Playwright baixa o
   navegador no primeiro uso. Para remover as skills, rode
   `bugatlas skills uninstall --client codex`.

O servidor Playwright é separado; removê-lo não afeta o BugAtlas. O BugAtlas não altera a
configuração do Codex automaticamente.

## Preparação do lançamento

A CI cria e valida wheel e sdist e faz instalações isoladas. O workflow manual **Preparação
privada do lançamento** compara a versão solicitada com `pyproject.toml` e o changelog, executa
as verificações do repositório e salva os arquivos candidatos em um artefato privado temporário
do Actions. Ele não cria GitHub Release nem publica pacotes. A publicação no PyPI não está
configurada. Antes de um lançamento público, confira a disponibilidade do nome, escolha uma
versão semântica estável, revise changelog e licença, configure um ambiente GitHub protegido e
Trusted Publisher no PyPI e exija aprovação de uma pessoa responsável em cada publicação. Não
use credenciais de publicação de longa duração. O MCP Registry é um diretório público separado
e exige autorização e revisão próprias. As skills continuarão no pacote; não há envio preparado
para marketplace.

[Guia em inglês](INSTALLATION.md) · [Configuração MCP](MCP.md) ·
[Armazenamento de sessões](SESSIONS.md)

## Instalação guiada privada no Linux e Windows

Use Python 3.12 ou superior. Obtenha o script `install-bugatlas.py`, o wheel
privado e o hash SHA-256 pelo canal autorizado. Os mantenedores geram artefatos
com a revisão exata usando `python scripts/build-private-distribution.py
--revision HEAD --output private-dist` em um checkout com Git e uv.

```sh
python install-bugatlas.py install --wheel CAMINHO_DO_WHEEL --sha256 HASH_APROVADO --configure-codex
python install-bugatlas.py diagnose
```

No PowerShell, use `py -3.12` se necessário. Revise e confirme a prévia.
`--dry-run` mostra o plano sem gravar. `--wheelhouse` usa uma pasta aprovada de
dependências, sem consultar o índice. `update` aceita outro artefato. `repair`
reinstala a cópia aprovada já em uso. `uninstall` remove a instalação e as
entradas gerenciadas e preserva sessões e backups.

O diagnóstico da CLI verifica o ambiente do processo que o executou. A
sondagem STDIO verifica uma conexão independente. Abra o Codex após
reiniciar, confira as ferramentas e inicie e retome uma sessão fictícia para
verificar o processo conectado. Veja os detalhes no
[guia de instalação](INSTALLATION.md#guided-private-installation-for-linux-and-windows).
