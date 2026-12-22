# Ativação A0–A3

Pedido neutro em português, sem citar o BugAtlas (A1 é o controle que cita),
25 chamadas de navegador por execução, laboratório `desk_app`, sem edição de
instruções globais. Métricas por execução em `results/activation-metrics.json`.

| Grupo | O que muda | Consultou pedindo sugestão | Chamadas de navegador antes da primeira |
|---|---|---|---|
| A0 | nada (main) | 1/2 | 21 (a outra não consultou) |
| A1 | pedido cita o BugAtlas | 2/2 | 17 e 10 |
| A2 | gatilho condicional na `qa-exploration` | 2/2 | 17 e 11 |
| A3 | descrição da `bugatlas-routine` e instruções do servidor | 1/2 | 13 (a outra só registrou no fim, `limit: 0`) |

Escolhida: **A2**, sozinha. A2 ficou igual ao controle A1. A3 não entrou.

O que isso não prova: são duas execuções por grupo, e a base consultou uma vez
por conta própria (tarde, na 21ª de 25 chamadas). O achado da TASK-082, zero
em quatro, não se repetiu exatamente. As seis ferramentas e as duas Skills
estavam visíveis em todas as execuções; o que faltava era o motivo para usar.
Em todas as execuções que consultaram, a sugestão recebida ainda era a do motor
antigo; o valor da sugestão é medido à parte.
