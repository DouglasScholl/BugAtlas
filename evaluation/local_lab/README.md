# Local functional lab

Disposable loopback applications for TASK-080 and TASK-080B validation. They use
only synthetic records, bind to `127.0.0.1`, and are not part of the distributed
product. The production catalog must not mention the lab, its routes or its
configurations.

There are two parts:

| Part | Purpose | Blind? |
| --- | --- | --- |
| `blind_app.py` | Interactive fictional admin app ("Orchard Admin") with six mechanisms an explorer must find through the interface. | Yes |
| `server.py` | 18 controlled scenarios run by scripted calls; regression of fixture behavior. | No: the page names the scenario and variant |

## Blind app (for exploratory comparisons)

> Operator material. Do not give this file, the repository or the manifest to an
> explorer. Give the explorer only the app URL and the charter.

### Mechanisms

Each mechanism has a correct and a faulty implementation, chosen per mechanism by
the operator's manifest. The app port carries no flag, label, route, header or
response field that names the choice.

| Key | Area in the app | Faulty behavior | Correct control | Related catalog record |
| --- | --- | --- | --- | --- |
| `contacts` | Contacts, shared edit panel | After editing one contact and cancelling, opening a contact with empty notes keeps the previous notes; saving writes them to the wrong record | Each contact opens with its own values | UI-009 |
| `quotes` | Quotes, editable line items | Removing a middle line shifts the remaining descriptions up; the shift is saved | Remaining lines keep their own text | DATA-020 |
| `autosave` | Profile, autosave | An edit made while the first save is still pending ("Saving…") is overwritten when the older save completes | The older save is ignored | RACE-007 |
| `items` | Inventory, edit "Legacy bracket" | The write fails with HTTP 500 (fixture rule for that item) but the UI says "Saved" and shows the new value until reload | The UI reports the failure | RECOV-009 |
| `settings` | Settings, support email | A non-company address is refused in an HTTP 200 body (`{"ok":false,"error":...}`); the UI says "Settings saved" | The UI shows the refusal | RECOV-009 |
| `suppliers` | Suppliers, nested dialogs | Escape in "Choose category" closes both dialogs and clears the draft name | Escape closes only the top dialog | UI-011 |

The autosave fixture delays its own first save after start or reset by 1.5 s and
later saves by 0.1 s, so the pending window is reachable by an ordinary second
edit. The item failure and the email rule hold in both configurations; only the
feedback differs.

### Run

```sh
# Choose an assignment and keep it away from the explorer:
uv run --locked python -m evaluation.local_lab.blind_app \
  --seed 7 --write-manifest ~/lab-private/manifest-7.json \
  --port 8780 --control-port 8781

# Or replay an existing manifest:
uv run --locked python -m evaluation.local_lab.blind_app \
  --manifest ~/lab-private/manifest-7.json --port 8780 --control-port 8781
```

A manifest is `{"mechanisms": {"contacts": "faulty", "quotes": "correct", ...}}`;
missing keys mean `correct`.

Operator controls (control port only; the app port answers 404):

```sh
curl -X POST http://127.0.0.1:8781/reset      # restore the synthetic seed
curl http://127.0.0.1:8781/health
curl -X POST http://127.0.0.1:8781/shutdown
```

Reset before every explorer run. Same manifest + reset = same starting state.

### Comparing runs

1. Fix the manifest, model, tool set, budget (for example 120 browser calls) and
   charter for every arm (Playwright only, BugAtlas after TASK-078, BugAtlas after
   TASK-080/080B).
2. Start each explorer in a fresh context with no repository access and no shared
   history; give it the app URL and the same charter.
3. Reset between runs.
4. After all runs, map each reported issue to a manifest key using the table
   above. Count per arm: faulty mechanisms found with reproducible evidence,
   reports on correct controls (false positives), and issues outside the table.
5. A scripted check that already knows the sequence (the browser checks below) is
   not an explorer and must not be reported as one.

### Checks

```sh
uv run --locked pytest tests/integration/test_blind_lab.py   # HTTP level
node evaluation/local_lab/browser/blind-lab.cjs              # browser, both configurations
```

The browser check needs Node 18+ and the `playwright` package with Chromium
(`npm install --no-save playwright && npx playwright install chromium`). It drives
each mechanism through the UI twice per configuration, correlates the HTTP 500 and
HTTP 200 bodies with the actions, rereads persisted state, and checks that the
page and responses carry no answer-key words.

## Controlled scenarios (`server.py`)

```sh
uv run --locked python evaluation/local_lab/server.py --port 8765
```

Open `http://127.0.0.1:8765/app?scenario=<name>&variant=defect`. This page names
the scenario and the variant and runs a scripted call; use it for fixture
regression, not for blind evaluation.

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
