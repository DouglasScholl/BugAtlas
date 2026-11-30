# Contribuição

Leia [AGENTS.md](AGENTS.md) e o [protocolo](docs/agents/PROTOCOL.md). Trabalhe numa branch por tarefa. Exemplos: `feature/TASK-001-description`, `fix/TASK-002-description`, `refactor/TASK-003-description` e `docs/TASK-004-description`.

## Commits e pull requests

1. A cada etapa funcional, revise o diff, execute as verificações pertinentes e atualize documentação, tarefa e checkpoint. Inspecione arquivos e saída com cuidado para evitar segredos. Use `git add -- <caminhos>` e confira `git diff --cached` antes do commit. Se houver staging de outra tarefa, separe o trabalho em uma worktree ou coordene o staging com o responsável.
2. Faça o commit automaticamente no escopo da tarefa autorizada. Use [Conventional Commits](docs/STANDARDS.md#commits), identidade Git já configurada e autorizada, sem trailers `Co-authored-by` nem assinaturas promocionais. Preserve identidade, assinaturas e registros de autoria.
3. Ao concluir a implementação, execute `git push -u origin <branch>`. Consulte `gh pr view` ou o GitHub para reutilizar a PR da branch. Se precisar criá-la, preencha o [modelo](.github/PULL_REQUEST_TEMPLATE.md), associe a tarefa e use um título em Conventional Commits. Via CLI, use `gh pr create --base main --head <branch> --title '<título>' --body-file <arquivo>`.
4. Encaminhe a PR e o SHA atual a um revisor automatizado autorizado. Se o projeto tiver uma conta revisora configurada, solicite revisão com `gh pr edit <pr> --add-reviewer <login-autorizado>`. Acompanhe `gh pr checks <pr> --required --watch` ou a aba de verificações. O workflow faz triagem estrutural e verifica os campos de evidência. O revisor avalia o diff, os critérios, os resultados, o escopo, a arquitetura, a qualidade, a segurança e as regressões. Quando exigida aprovação formal, o revisor usa identidade distinta, com a permissão apropriada. Mudanças críticas, destrutivas ou fora do escopo exigem decisão humana.
5. Depois da revisão, confirme que a PR está pronta, sem conflitos, com critérios atendidos, testes e CI aprovados, sem riscos críticos e em conformidade com a proteção de `main`. Confira a revisão e o SHA atuais com `gh pr view <pr> --json headRefOid,mergeStateStatus,reviewDecision,statusCheckRollup`. Use o GitHub ou `gh pr merge <pr> --auto --squash --match-head-commit <sha-revisado>` com a estratégia habilitada. Se aparecer novo commit, conflito ou falha, corrija dentro do escopo e repita as verificações e a revisão. Se alguma proteção ou recurso estiver indisponível, registre o bloqueio e mantenha a integração pendente até que haja uma via autorizada com as verificações e aprovações aplicáveis.
6. Confirme `MERGED` e registre o SHA integrado (`gh pr view <pr> --json state,mergeCommit`). Sincronize `main` com `git pull --ff-only` na worktree de `main`, atualize a tarefa para `DONE` e registre o handoff e a próxima prioridade. Com rastreador externo, atualize nele. Com quadro em Markdown, integre a atualização pós-merge em uma PR curta de manutenção, identificada como registro da tarefa original. A atualização mantém as verificações e a revisão, sem iniciar outro ciclo de conclusão para o mesmo item. Remova a worktree e a branch integradas quando seguro.

## Git Worktrees

```sh
git fetch origin
git worktree list
git worktree add -b feature/TASK-001-description ../project-task-001 origin/main
```

Cada worktree tem seus próprios arquivos e index e compartilha refs Git. Registre a associação tarefa/branch/worktree no quadro. Para retomar uma branch existente, confirme que ela não está em uso e use `git worktree add ../project-task-001 feature/TASK-001-description`.

Mantenha a base atual com `git fetch origin` e, na branch da tarefa, `git merge origin/main` quando necessário. Coordene conflitos com os donos dos arquivos e repita os testes. Revise o diff em relação a `origin/main` e integre pela PR. Após verificar que a worktree está limpa e a PR foi integrada, use `git worktree remove ../project-task-001`. Use `git branch -d <branch>` quando Git reconhecer a integração. Após squash, a recusa de `-d` é esperada. Preserve a branch local se a remoção exigir autorização adicional.

Exigem autorização explícita `git reset --hard`, `git push --force`, `git clean -fd`, remoção de alterações locais, exclusão de branches com trabalho não integrado e reescrita de histórico compartilhado. Limite commits e pushes à autorização da tarefa.

## Configuração no GitHub

- Após gerar o repositório, confirme `main`, visibilidade, Actions habilitado e a conta autorizada para push e PR. Defina o destino de relatos privados em [SECURITY.md](SECURITY.md).
- Proteja `main` com PR obrigatória, revisão independente, descarte de aprovações obsoletas, resolução de conversas, bloqueio de force-push e inclusão de administradores na regra. Após a primeira execução, configure os checks **Estrutura do template** e **Evidências da pull request**, além das verificações do projeto. Associe um responsável humano a mudanças críticas (por exemplo, via CODEOWNERS e revisão obrigatória onde houver suporte), incluindo mudanças em workflows, segurança e permissões.
- Em **Settings → General → Pull Requests**, habilite **Allow auto-merge** e a estratégia de merge adotada. Se habilitar a remoção automática de branches, confirme que a equipe já registrou a referência integrada.
- Considere os limites de Actions e os recursos disponíveis no plano. GitHub pode exigir Pro, Team ou Enterprise para proteção e auto-merge em repositórios privados. Quando as condições de proteção não puderem ser impostas, mantenha auto-merge desabilitado e encaminhe a integração para a revisão e autorização correspondentes.
- Configure o revisor sem depender de um fornecedor específico. Uma sessão revisora é suficiente para produzir parecer técnico. Para aprovação formal, use conta distinta e autorizada com acesso ao repositório. Configure isso nos repositórios derivados, pois o template copia arquivos e a governança depende das configurações de cada repositório.
- A validação da estrutura usa permissões de leitura. Autoria de commits, publicação, solicitação de revisão e auto-merge usam a identidade autorizada da sessão. Isso permite executar o fluxo sem segredos extras no CI.
