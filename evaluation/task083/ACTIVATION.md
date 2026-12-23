# Ativação A0–A3

Pedido neutro em português, sem citar o BugAtlas (A1 é o controle que cita),
25 chamadas de navegador por execução, laboratório `desk_app`, sem edição de
instruções globais. Métricas por execução em `results/activation-metrics.json`.

## Correção: seis das oito execuções foram contaminadas

O ambiente da A3 tinha as instruções do servidor alteradas. O instalador usa
hardlinks, então a alteração também entrou no ambiente "base", às 19:10:33. Os
servidores de `s1-A0` e `s1-A1` já estavam no ar (19:10:23 e 19:10:24). Todas as
outras execuções começaram depois. O que cada uma testou de fato:

| Execução | Previsto | O que rodou | Consultou pedindo sugestão | Chamadas de navegador antes |
|---|---|---|---|---|
| s1-A0 | base | base | não | – |
| s2-A0 | base | base + instruções da A3 | sim | 21 |
| s1-A1 | base, pedido cita o BugAtlas | igual ao previsto | sim | 17 |
| s2-A1 | base, pedido cita o BugAtlas | também com as instruções da A3 | sim | 10 |
| s1-A2 | gatilho na `qa-exploration` | gatilho + instruções da A3 | sim | 17 |
| s2-A2 | gatilho na `qa-exploration` | gatilho + instruções da A3 | sim | 11 |
| s1-A3, s2-A3 | descrição da `bugatlas-routine` + instruções | igual ao previsto | 1 de 2 | 13 |

O que ainda se pode dizer:

- A única execução limpa da base não consultou, como as quatro da TASK-082.
- Gatilho e instruções juntos: 2/2. Só com descrição e instruções: 1/2. Só com
  instruções: 1/1, tarde.
- **O gatilho sozinho, que é o que o produto entrega, não foi medido aqui.** O
  orçamento de oito execuções curtas acabou e não foi ampliado. A medição limpa
  é a das rodadas completas (grupos Ativação e Integrado), com os ambientes
  recriados sem hardlinks e comparados com o código arquivo por arquivo.

As seis ferramentas e as duas Skills estavam visíveis em todas as execuções. O
que faltava era o motivo para usar. Em todas as que consultaram, a sugestão
ainda era a do motor antigo.
