# Instalar o BugAtlas

O BugAtlas já vem com o próprio runtime. Você não precisa de Python, Git nem uv, e não edita
nenhum arquivo de configuração à mão. O instalador configura o comando `bugatlas` e as seis
Agent Skills do BugAtlas. Se o Codex estiver instalado, também adiciona o servidor MCP do
BugAtlas ao Codex. Suas configurações, outros servidores MCP e outras Skills são mantidos.

**Suportado:** Windows 10/11 (x64) e Linux x86_64 com glibc. O BugAtlas é privado: baixe-o
somente na página de release privada de `DouglasScholl/BugAtlas`, autenticado no GitHub.
Para macOS e instalações manuais, veja a [instalação avançada](ADVANCED_INSTALLATION.md)
(em inglês).

## Windows

1. Na página da release, baixe **`BugAtlas-Setup.exe`**.
2. Execute-o. O instalador não tem assinatura digital, então o Windows pode exibir *"O
   Windows protegeu o computador"*. Escolha **Mais informações → Executar assim mesmo**
   somente se o arquivo veio da release privada.
3. Clique em **Avançar** e **Instalar**. Uma janela de console mostra o que vai mudar.
   Digite `y` e pressione Enter.
4. Feche o Codex por completo (inclusive na bandeja do sistema) e abra-o de novo.

Não é preciso ser administrador. O BugAtlas é instalado em
`%LOCALAPPDATA%\Programs\BugAtlas`, e o comando `bugatlas` funciona em novos terminais.

## Linux

1. Na página da release, baixe **`bugatlas-install.sh`** e
   **`bugatlas-<versão>-linux-x86_64.tar.gz`** para a mesma pasta.
2. Nessa pasta, execute:

   ```sh
   sh bugatlas-install.sh
   ```

3. Revise o plano, digite `y` e pressione Enter.
4. Reinicie o Codex.

Se você já fez login no GitHub CLI (`gh auth login`), basta baixar o script: ele busca o
pacote sozinho. Antes de instalar, o script confere o SHA-256 do pacote com o valor
registrado na release. Não use `sudo`.

## Atualizar

```sh
bugatlas update
```

O comando mostra a versão instalada e a disponível e pede confirmação. Em seguida baixa a
atualização e confere o SHA-256 e a revisão de origem. A nova versão é testada com
armazenamento temporário antes de substituir a atual. Depois, reinicie o Codex. É preciso
ter o GitHub CLI com login. Sem ele, ou em um computador offline:

- **Windows:** baixe e execute o novo `BugAtlas-Setup.exe`.
- **Linux:** baixe o novo `bugatlas-install.sh` e o pacote e execute o script de novo.
- **Ambos:** baixe o pacote e o `bugatlas-release.json` para a mesma pasta e execute
  `bugatlas update --from <arquivo do pacote>`.

`bugatlas update --check` apenas verifica se há atualização. `bugatlas update --rollback`
volta para a versão anterior. O rollback é recusado se o banco de sessões já estiver em um
esquema que a versão antiga não lê, para que nenhuma sessão seja perdida.

## Reparar e verificar

```sh
bugatlas doctor
bugatlas repair
```

O `doctor` informa o pacote e a revisão, as Skills, a entrada do Codex, as permissões de
armazenamento e uma inicialização STDIO do servidor MCP configurado. Ele não vê o que
acontece dentro do Codex: confirme no próprio Codex que as ferramentas do BugAtlas
aparecem. O `repair` conclui execuções interrompidas e restaura Skills, o comando e a
entrada do Codex (pedindo confirmação antes). Ele também lista o que exige sua ação.

## Desinstalar

No Windows, use *Configurações → Aplicativos → BugAtlas → Desinstalar* ou
`bugatlas uninstall`. No Linux, use `bugatlas uninstall`. Isso remove o programa, o
comando, as Skills gerenciadas (seus arquivos editados ficam) e a entrada do Codex. O
histórico de sessões e os backups são mantidos. Executar de novo não causa problema.

## Migração de instalações antigas

O instalador detecta e migra instalações feitas com `uv tool`, configurações do Codex que
usam um checkout do código-fonte (o checkout não é alterado), a instalação guiada da Fase
09.7 e entradas do Codex escritas à mão. Os valores explícitos de `env` (como
`BUGATLAS_SESSION_STORE`), as flags extras e configurações como `startup_timeout_sec` são
mantidos. Skills antigas sem registro de propriedade recebem um backup antes de serem
substituídas. A instalação anterior só é removida depois que a nova é verificada; use
`--keep-previous` para mantê-la. Quando não é possível saber se uma entrada pertence ao
BugAtlas, o instalador para sem alterar nada e explica o motivo.

Para mensagens de erro comuns, veja a tabela de
[troubleshooting em inglês](INSTALLATION.md#troubleshooting). Cada execução fica registrada
em `logs/lifecycle.log`, na pasta do programa.
