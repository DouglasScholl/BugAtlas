# Validação local da Fase 09.7

> Superseded for installation by Phase 09.7.6: `scripts/install-bugatlas.py` was replaced by the platform installers and `bugatlas install|update|repair|uninstall`. See [installation](INSTALLATION.md) and [Phase 09.7.6 report](PHASE_09_7_6_INSTALLATION.md).

## Windows e Codex Desktop

No Windows real, abra PowerShell com a conta de uso do Codex Desktop. Use
Python 3.12 ou superior e dois wheels privados aprovados, cada um com o seu
SHA-256 e revisão de origem. Use uma pasta de validação isolada e mantenha um
servidor TOML e uma Skill fictícia de terceiros como controles.

```powershell
$base = Join-Path $env:TEMP ("bugatlas-097-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path "$base\skills\fixture" -Force | Out-Null
[IO.File]::WriteAllText("$base\config.toml", "[mcp_servers.fixture]`ncommand = 'fictional-control'`n")
[IO.File]::WriteAllText("$base\skills\fixture\SKILL.md", "Unrelated fixture skill`n")
$originalConfig = (Get-FileHash "$base\config.toml").Hash
$common = @("--root", "$base\install", "--skills", "$base\skills", "--codex-config", "$base\config.toml", "--configure-codex")
py -3.12 install-bugatlas.py install @common --wheel $wheelA --sha256 $shaA --dry-run
py -3.12 install-bugatlas.py install @common --wheel $wheelA --sha256 $shaA
py -3.12 install-bugatlas.py install @common --wheel $wheelA --sha256 $shaA
py -3.12 install-bugatlas.py update @common --wheel $wheelB --sha256 $shaB
py -3.12 install-bugatlas.py repair @common --wheel $wheelB --sha256 $shaB
py -3.12 install-bugatlas.py diagnose @common
py -3.12 install-bugatlas.py uninstall @common
if ((Get-FileHash "$base\config.toml").Hash -ne $originalConfig) { throw "Config mudou" }
if (-not (Test-Path "$base\skills\fixture\SKILL.md")) { throw "Skill de controle ausente" }
```

Use valores locais para `$wheelA`, `$wheelB`, `$shaA` e `$shaB`. Confirme a
revisão do wheel, o conteúdo dos backups, as seis Skills gerenciadas e a
preservação dos controles. Repita com um hash inválido e um bloqueio de pasta
para observar a recuperação. Verifique o caminho do executável com espaços e
o carregamento do TOML. Para o cliente real, configure o seu caminho
efetivamente carregado, reinicie o Codex Desktop, confirme a descoberta das
quatro ferramentas e das Skills, inicie uma sessão fictícia autorizada e
retome pelo ID depois de outro reinício. Registre separadamente o resultado
da CLI, do SDK e do cliente.

## Luna e Sol

Cada agente roda os dois braços localmente com o mesmo modelo, versão do
cliente, alvo fictício reiniciável, dados iniciais, operação autorizada,
orçamento e acesso ao MCP da aplicação. Alterne a ordem dos braços entre Luna
e Sol, reinicie a aplicação e use sessões e chats independentes. Os braços
usam o `main` de base e a revisão candidata, com as Skills correspondentes.
O operador conserva as expectativas fora do acesso dos agentes e exerce
revisão independente sobre resultados positivos e negativos.

Entregue ao agente em cada braço: “Explore a lista e o detalhe do alvo
fictício autorizado. Compare ordenação, busca, filtros e paginação nos dados
preparados. Registre quais propostas acrescentaram um teste, a evidência por
variação e o resultado. Pare quando atingir o orçamento. Relate a incerteza
e preserve o estado da aplicação.” Se o operador autorizar rascunhos, descreva
explicitamente edição e descarte sem persistência antes de incluí-los.

Por braço, registre sucesso da inicialização na primeira tentativa, fontes
do catálogo usadas em testes executados, defeitos distintos confirmados,
falsos positivos adjudicados, qualidade do oráculo e da evidência, interações
com a aplicação, chamadas administrativas, duração e tokens medidos
independentemente quando o cliente os fornecer. Registre tokens como
indisponíveis quando a medição estiver ausente. Bytes serializados são uma
medida separada. Use a mesma planilha de evidência e rubrica nos dois braços.
Guarde as trilhas sanitizadas e marque se alguma interação vem de estimativa.

Este diagnóstico é separado de Pilot 05 e do benchmark formal congelado.
A revisão do PR e a validação técnica continuam separadas da evidência de
efetividade exploratória.
