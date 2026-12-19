"""Loopback-only synthetic lab for functional and observability checks."""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
SEED: dict[str, Any] = {
    "records": {
        "r1": {
            "id": "r1",
            "name": "Alpha",
            "note": "one",
            "parent": "p1",
            "child": "c1",
        },
        "r2": {
            "id": "r2",
            "name": "Beta",
            "note": "two",
            "parent": "p2",
            "child": "c2",
        },
        "r3": {
            "id": "r3",
            "name": "Gamma",
            "note": "three",
            "parent": "p1",
            "child": "c3",
        },
    },
    "rows": [
        {"id": "a", "value": "A1"},
        {"id": "b", "value": "B2"},
        {"id": "c", "value": "C3"},
    ],
    "order": ["a", "b", "c"],
    "draft": {"title": "Draft", "saved_title": "Draft"},
    "parent": {"id": "p1", "state": "open"},
    "children": {
        "k1": {"id": "k1", "state": "open", "closed_by": None},
        "k2": {"id": "k2", "state": "open", "closed_by": None},
    },
    "job": {"state": "idle", "result": None},
    "toggle": False,
    "console_noise": True,
}


def clone_seed() -> dict[str, Any]:
    return json.loads(json.dumps(SEED))


STATE = clone_seed()


def html_page(scenario: str, variant: str) -> bytes:
    defect = variant == "defect"
    body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Local lab</title></head>
<body>
<h1>Local functional lab</h1>
<p>Scenario {scenario}; variant {variant}.</p>
<main id="app"></main>
<script>
const scenario = {json.dumps(scenario)};
const defect = {str(defect).lower()};
const app = document.getElementById('app');
async function api(path, options) {{
  const response = await fetch(path, options);
  const text = await response.text();
  let data = null;
  try {{ data = text ? JSON.parse(text) : null; }} catch (err) {{ data = {{raw: text}}; }}
  return {{status: response.status, data}};
}}
function show(value) {{ app.textContent = typeof value === 'string' ? value : JSON.stringify(value); }}
async function run() {{
  if (scenario === 'form') {{
    const first = await api('/api/records/r1');
    const second = await api('/api/records/r2?reuse=' + (defect ? '1' : '0'));
    show(second.data);
  }} else if (scenario === 'depend') {{
    show((await api('/api/depend?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'reorder') {{
    show((await api('/api/reorder?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'rows') {{
    show((await api('/api/rows/remove-middle?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'autosave') {{
    show((await api('/api/autosave?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'dialog') {{
    app.innerHTML = '<div id="parent-dialog"><label>Parent draft <input id="parent-draft" value="kept draft"></label><button id="open-nested" type="button">Open nested</button></div><div id="nested-dialog" hidden><p>Nested prompt</p><button id="close-nested" type="button">Close nested</button></div><p id="dialog-status"></p>';
    const parent = document.getElementById('parent-dialog');
    const nested = document.getElementById('nested-dialog');
    const status = document.getElementById('dialog-status');
    document.getElementById('open-nested').onclick = () => {{ nested.hidden = false; }};
    document.getElementById('close-nested').onclick = () => {{ nested.hidden = true; }};
    document.addEventListener('keydown', (event) => {{
      if (event.key !== 'Escape' || nested.hidden) return;
      nested.hidden = true;
      if (defect) {{
        parent.hidden = true;
        document.getElementById('parent-draft').value = '';
        status.textContent = 'parent draft discarded';
      }} else {{
        status.textContent = 'parent draft kept';
      }}
    }});
  }} else if (scenario === 'optimistic') {{
    show((await api('/api/toggle?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'http500') {{
    const result = await api('/api/save?mode=http500', {{method:'POST'}});
    show({{message: defect ? 'Saved' : 'Save failed', status: result.status}});
  }} else if (scenario === 'http200err') {{
    const result = await api('/api/save?mode=http200err', {{method:'POST'}});
    show({{message: defect ? 'Saved' : result.data.error, status: result.status, body: result.data}});
  }} else if (scenario === 'http202') {{
    const result = await api('/api/jobs', {{method:'POST'}});
    show(result);
  }} else if (scenario === 'http204') {{
    const result = await api('/api/save?mode=http204', {{method:'POST'}});
    show({{status: result.status, state: (await api('/api/records/r1')).data}});
  }} else if (scenario === 'validate') {{
    show(await api('/api/save?mode=validate', {{method:'POST'}}));
  }} else if (scenario === 'bulk') {{
    show((await api('/api/bulk?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'cascade') {{
    show((await api('/api/cascade?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'stale') {{
    show((await api('/api/stale?defect=' + (defect ? '1' : '0'), {{method:'POST'}})).data);
  }} else if (scenario === 'console-noise') {{
    console.error('unrelated widget warning');
    show((await api('/api/records/r1')).data);
  }} else if (scenario === 'console-fail') {{
    const result = await api('/api/save?mode=console', {{method:'POST'}});
    if (defect) console.error('save handler failed');
    show(result);
  }} else {{
    show((await api('/api/records/r1')).data);
  }}
}}
run();
</script>
</body></html>"""
    return body.encode("utf-8")


class LabHandler(BaseHTTPRequestHandler):
    server_version = "BugAtlasLocalLab/1.0"

    def log_message(self, format: str, *args: object) -> None:
        return

    def _json(self, status: int, payload: Any) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if parsed.path == "/":
            page = (
                "<!doctype html><html><body><h1>Local functional lab</h1>"
                "<p>Synthetic loopback fixture.</p></body></html>"
            )
            raw = page.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        if parsed.path == "/app":
            scenario = query.get("scenario", ["record"])[0]
            variant = query.get("variant", ["correct"])[0]
            raw = html_page(scenario, variant)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        if parsed.path == "/api/state":
            self._json(200, STATE)
            return
        if parsed.path.startswith("/api/records/"):
            record_id = parsed.path.rsplit("/", 1)[-1]
            record = dict(STATE["records"][record_id])
            if query.get("reuse", ["0"])[0] == "1" and record_id == "r2":
                record["note"] = STATE["records"]["r1"]["note"]
            self._json(200, record)
            return
        if parsed.path == "/api/jobs":
            self._json(200, STATE["job"])
            return
        self._json(404, {"error": "unknown"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        defect = query.get("defect", ["0"])[0] == "1"
        if parsed.path == "/api/reset":
            STATE.clear()
            STATE.update(clone_seed())
            self._json(200, {"ok": True})
            return
        if parsed.path == "/api/depend":
            parent = "p2"
            child = "c1" if defect else "c2"
            STATE["records"]["r1"]["parent"] = parent
            STATE["records"]["r1"]["child"] = child
            self._json(200, STATE["records"]["r1"])
            return
        if parsed.path == "/api/reorder":
            STATE["order"] = ["c", "b", "a"]
            chosen = STATE["order"][0]
            affected = "a" if defect else chosen
            self._json(200, {"visible": chosen, "affected": affected})
            return
        if parsed.path == "/api/rows/remove-middle":
            rows = [dict(row) for row in STATE["rows"] if row["id"] != "b"]
            if defect:
                rows[1]["value"] = "B2"
            STATE["rows"] = rows
            self._json(200, {"rows": rows})
            return
        if parsed.path == "/api/autosave":
            STATE["draft"]["title"] = "Second"
            if defect:
                STATE["draft"]["saved_title"] = "First"
            else:
                STATE["draft"]["saved_title"] = "Second"
            self._json(200, STATE["draft"])
            return
        if parsed.path == "/api/toggle":
            if defect:
                self._json(200, {"visible": True, "saved": False})
            else:
                STATE["toggle"] = True
                self._json(200, {"visible": True, "saved": True})
            return
        if parsed.path == "/api/save":
            mode = query.get("mode", ["ok"])[0]
            if mode == "http500":
                self._json(500, {"error": "write failed"})
                return
            if mode == "http200err":
                self._json(200, {"ok": False, "error": "functional failure"})
                return
            if mode == "http204":
                STATE["records"]["r1"]["note"] = "saved"
                self.send_response(204)
                self.end_headers()
                return
            if mode == "validate":
                self._json(422, {"error": "name is required"})
                return
            if mode == "console":
                self._json(500, {"error": "save failed"})
                return
            STATE["records"]["r1"]["note"] = "saved"
            self._json(200, {"ok": True})
            return
        if parsed.path == "/api/jobs":
            STATE["job"] = {"state": "pending", "result": None}
            self._json(202, STATE["job"])
            return
        if parsed.path == "/api/jobs/complete":
            STATE["job"] = {"state": "done", "result": "imported"}
            self._json(200, STATE["job"])
            return
        if parsed.path == "/api/bulk":
            if defect:
                STATE["records"]["r1"]["note"] = "bulk"
                self._json(
                    200,
                    {
                        "ok": True,
                        "applied": ["r1"],
                        "failed": ["r2"],
                        "reported": "all saved",
                    },
                )
            else:
                STATE["records"]["r1"]["note"] = "bulk"
                STATE["records"]["r2"]["note"] = "bulk"
                self._json(200, {"ok": True, "applied": ["r1", "r2"], "failed": []})
            return
        if parsed.path == "/api/cascade":
            STATE["children"]["k1"] = {
                "id": "k1",
                "state": "closed",
                "closed_by": "self",
            }
            STATE["parent"]["state"] = "closed"
            STATE["children"]["k2"] = {
                "id": "k2",
                "state": "closed",
                "closed_by": "parent",
            }
            STATE["parent"]["state"] = "open"
            if defect:
                STATE["children"]["k1"]["state"] = "open"
            self._json(200, {"parent": STATE["parent"], "children": STATE["children"]})
            return
        if parsed.path == "/api/stale":
            STATE["draft"]["title"] = "Newer" if not defect else "Older"
            self._json(200, STATE["draft"])
            return
        self._json(404, {"error": "unknown"})


def serve(port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((HOST, port), LabHandler)
    return server


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = serve(args.port)
    print(f"listening on http://{HOST}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
