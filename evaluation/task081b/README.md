# TASK-081B evaluation

See [docs/TASK_081B_REVIEW.md](../../docs/TASK_081B_REVIEW.md).

| File | What |
| --- | --- |
| `contexts_dev.json`, `contexts_holdout.json` | Pre-registered synthetic contexts (22 + 26, 15 PT/EN pairs) written by a separate agent; the holdout was run once per version. |
| `contexts_c080b.json`, `contexts_c080b_pairs.json` | The 19 TASK-080B contexts, and C11/C15/C16 with English equivalents. |
| `funnel.py` | In-process scorer and development-only funnel trace. |
| `results/{main,recv,final}-*.json` | Main after #94, #95 as received (`81456e4`) and #95 final, limit 3; `final-*-l{0,1,5}.json` other limits. |
| `sensitivity-dev.json` | One-factor threshold sensitivity on dev. |
| `routine3-capture*.json` | Real stdio captures (limit 1, limit 5, PT/EN pairs). |
| `budgets-offers.json`, `summarize_budgets.py` | Offer, shortlist, detail and record sizes. |
| `budgets-main.json`, `budgets-final.json` | `evaluation/task080b/measure_budgets.py` on main and final (identical). |
