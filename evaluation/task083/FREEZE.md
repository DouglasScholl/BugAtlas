# Congelamento

A configuração avaliada é a do commit que criou este arquivo. Depois dele:

- o conjunto inédito (`contexts_unseen.json`, `unseen.sha256`) é medido uma única
  vez nesta versão, com `evaluate.py --sealed`;
- as rodadas completas usam pacotes montados a partir dele (Integrado), da `main`
  (Base) e da `main` com as Skills novas (Ativação).

`contexts_train.json`, `contexts_check.json` e `contexts_check2.json` foram usados
para construir ou escolher limiares. São desenvolvimento, não validação.

A versão entregue é posterior: retirou as sugestões por sintomas a pedido do dono. Ela foi
medida no conjunto já aberto (`results/unseen-without-symptoms.json`), sem ajuste.
