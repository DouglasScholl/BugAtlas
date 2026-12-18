# Local functional lab

Disposable loopback application for TASK-080 validation. It uses only synthetic
records, binds to `127.0.0.1`, and is not part of the distributed product.

```sh
uv run --locked python evaluation/local_lab/server.py --port 8765
```

Open `http://127.0.0.1:8765/`. Each scenario has a `correct` control and a
`defect` variant selected with `?variant=defect`. Reset restores the synthetic
seed.

The production catalog must not mention this lab, its routes, or its variants.

Each scenario has a correct control and a defect variant:

| Scenario | Defect variant |
| --- | --- |
| `form` | Second record keeps the first record's note |
| `depend` | Child value stays incompatible after the parent changes |
| `reorder` | Row action uses the old position |
| `rows` | Removing the middle row shifts remaining values |
| `autosave` | Later edit is overwritten by the earlier save |
| `dialog` | Escape closes the nested dialog and discards the parent draft |
| `optimistic` | Toggle stays visually on after a failed save |
| `http500` | Interface says Saved while the write returns 500 |
| `http200err` | Interface says Saved while the body reports failure |
| `http202` | Accepted work stays pending until completion |
| `http204` | Successful write with no body |
| `validate` | Expected HTTP 422 validation |
| `bulk` | Partial apply reported as complete |
| `cascade` | Reopening the parent restores an independently closed child |
| `stale` | Older response replaces the newer title |
| `console-noise` | Unrelated console error with a successful read |
| `console-fail` | Console error tied to a failed save |
| default record read | Correct read with no inconsistency |

Reset with `POST /api/reset`. Bind only to loopback.
