# TASK-081C evaluation

See [docs/TASK_081C_REVIEW.md](../../docs/TASK_081C_REVIEW.md).

| File | What |
| --- | --- |
| `contexts_independent.json` | 12 new contexts by a separate agent, committed before their only run. |
| `results/final-{dev,holdout,c080b,c080b_pairs}.json` | `evaluation/task081b/funnel.py`, limit 3, with trace; `-l{0,1,5}` other limits. |
| `results/independent.json` | The single run of the independent contexts. |
| `results/stdio-h20-h26-l{0,1,3,5}.json` | Real stdio captures of H20 and H26 (`capture_routine3.py --contexts`). |
| `results/stdio-c01-c19.json` | Real stdio capture of C01–C19, limit 1. |
