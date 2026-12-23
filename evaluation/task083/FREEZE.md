# Congelamento

A configuração avaliada é a do commit que criou este arquivo. Depois dele:

- o conjunto inédito (`contexts_unseen.json`, `unseen.sha256`) é medido uma única
  vez nesta versão, com `evaluate.py --sealed`;
- as rodadas completas usam pacotes montados a partir dele (Integrado), da `main`
  (Base) e da `main` com as Skills novas (Ativação).

`contexts_train.json`, `contexts_check.json` e `contexts_check2.json` foram usados
para construir ou escolher limiares. São desenvolvimento, não validação.

Depois da medição, os dois mecanismos experimentais saíram a pedido do dono:

| Versão | Commit | Resultado no conjunto inédito |
| --- | --- | --- |
| `main` (também é a recuperação entregue) | `e320359` | `results/unseen-base-sealed.json` |
| Sugestões por sintoma, configuração congelada | `aa95859` | `results/unseen-integrated.json` |
| Filtro de silêncio, medido com o conjunto já aberto | `c998107` | `results/unseen-without-symptoms.json` |

A igualdade entre a versão entregue e a `main` está em `results/equivalence.json`.
