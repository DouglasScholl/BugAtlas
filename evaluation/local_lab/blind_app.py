"""Interactive synthetic admin app for blind exploratory evaluation (TASK-080B).

The explorer receives only the app URL. The lab operator chooses, per
mechanism, which implementation runs, through a manifest the explorer never
sees. Nothing on the app port names a mechanism, a variant or an expected
result: not the page, not the script, not a response, not a route.

Two loopback ports:

- app port: the fictional "Orchard Admin" application;
- control port (operator only): ``POST /reset``, ``POST /shutdown``,
  ``GET /health``. It never reports the configuration.

Usage (operator):

    uv run --locked python -m evaluation.local_lab.blind_app \\
        --manifest /path/outside/the/explorer/context/manifest.json \\
        --port 8780 --control-port 8781

    # or choose a deterministic random assignment and write it down:
    uv run --locked python -m evaluation.local_lab.blind_app \\
        --seed 7 --write-manifest /operator/manifest.json

Only synthetic records are used. The server binds to 127.0.0.1 only.
"""

from __future__ import annotations

import argparse
import json
import random
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

HOST = "127.0.0.1"
MECHANISMS = ("contacts", "quotes", "autosave", "items", "settings", "suppliers")
CHOICES = ("correct", "faulty")
# Deterministic delays of this fixture's own autosave processing (seconds).
FIRST_AUTOSAVE_DELAY = 1.5
LATER_AUTOSAVE_DELAY = 0.1
ALLOWED_EMAIL_DOMAIN = "orchard.test"
FAILING_ITEM = "it-3"

SEED: dict[str, Any] = {
    "contacts": [
        {
            "id": "ct-1",
            "name": "Ada Lindqvist",
            "email": "ada@orchard.test",
            "notes": "Prefers email",
        },
        {
            "id": "ct-2",
            "name": "Bruno Okafor",
            "email": "bruno@orchard.test",
            "notes": "",
        },
        {
            "id": "ct-3",
            "name": "Chen Morales",
            "email": "chen@orchard.test",
            "notes": "Weekly call",
        },
    ],
    "quote": {"id": "Q-100", "customer": "Synthetic Co", "lines": []},
    "profile": {
        "display_name": "Sam Rivera",
        "title": "Analyst",
        "phone": "555-0100",
        "revision": 0,
    },
    "items": [
        {"id": "it-1", "name": "Hex bolt", "quantity": 40},
        {"id": "it-2", "name": "Washer", "quantity": 120},
        {"id": "it-3", "name": "Legacy bracket", "quantity": 7},
    ],
    "settings": {"support_email": "help@orchard.test", "digest": True},
    "suppliers": [
        {"id": "sp-1", "name": "Acme Parts (synthetic)", "category": "Hardware"}
    ],
    "categories": ["Hardware", "Packaging", "Services"],
}


def fresh() -> dict[str, Any]:
    return json.loads(json.dumps(SEED))


@dataclass
class Lab:
    manifest: dict[str, str]
    state: dict[str, Any] = field(default_factory=fresh)
    autosaves: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)

    def reset(self) -> None:
        with self.lock:
            self.state = fresh()
            self.autosaves = 0

    def faulty(self, mechanism: str) -> bool:
        return self.manifest.get(mechanism) == "faulty"


def load_manifest(data: dict[str, Any]) -> dict[str, str]:
    chosen = data.get("mechanisms", data)
    manifest = {name: str(chosen.get(name, "correct")) for name in MECHANISMS}
    for name, value in manifest.items():
        if value not in CHOICES:
            raise ValueError(f"{name}: expected one of {CHOICES}, got {value!r}")
    return manifest


def seeded_manifest(seed: int) -> dict[str, str]:
    rng = random.Random(seed)
    return {name: rng.choice(CHOICES) for name in MECHANISMS}


# ---------------------------------------------------------------------------
# Front end. Each mechanism has two implementations written as ordinary code;
# the server sends exactly one of them. No flag, label or comment says which.
# ---------------------------------------------------------------------------

STYLE = """
body{font-family:system-ui,sans-serif;margin:0;color:#1d2433;background:#f5f6f8}
header{background:#2f5d50;color:#fff;padding:.6rem 1rem;display:flex;gap:1.5rem;align-items:center}
header h1{font-size:1.1rem;margin:0}
nav a{color:#e6f2ee;margin-right:1rem;text-decoration:none}
nav a.active{font-weight:700;text-decoration:underline}
main{padding:1rem;max-width:960px}
table{border-collapse:collapse;background:#fff;width:100%}
th,td{border:1px solid #d6dae1;padding:.4rem .6rem;text-align:left}
form,.panel{background:#fff;border:1px solid #d6dae1;padding:1rem;margin-top:1rem}
label{display:block;margin:.4rem 0}
input[type=text],input[type=email],input[type=number]{width:18rem;padding:.25rem}
button{margin-right:.4rem}
.toast{margin-top:.6rem;min-height:1.2rem}
dialog{border:1px solid #888;border-radius:6px;min-width:20rem}
"""

SHELL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Orchard Admin</title>
<style>{style}</style></head>
<body>
<header><h1>Orchard Admin</h1>
<nav>
<a href="#contacts">Contacts</a><a href="#quotes">Quotes</a><a href="#profile">Profile</a>
<a href="#inventory">Inventory</a><a href="#settings">Settings</a><a href="#suppliers">Suppliers</a>
</nav></header>
<main id="view"></main>
<script>
{script}
</script>
</body></html>"""

COMMON_JS = """
const view = document.getElementById('view');
async function api(method, path, body) {
  const response = await fetch(path, {method, headers: {'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)});
  const text = await response.text();
  return {response, data: text ? JSON.parse(text) : null};
}
function esc(value) {
  return String(value ?? '').replace(/[&<>"]/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}
function toast(id, text) { document.getElementById(id).textContent = text; }
const routes = {};
async function route() {
  const name = (location.hash || '#contacts').slice(1);
  document.querySelectorAll('nav a').forEach((a) => a.classList.toggle('active', a.getAttribute('href') === '#' + name));
  view.innerHTML = '';
  await (routes[name] || routes.contacts)();
}
window.addEventListener('hashchange', route);
"""

CONTACTS_JS = """
routes.contacts = async function () {
  const {data} = await api('GET', '/api/contacts');
  view.innerHTML = '<h2>Contacts</h2><table><thead><tr><th>Name</th><th>Email</th><th>Notes</th><th></th></tr></thead><tbody>' +
    data.map((c) => `<tr data-id="${c.id}"><td>${esc(c.name)}</td><td>${esc(c.email)}</td><td>${esc(c.notes)}</td>` +
      `<td><button type="button" class="edit" data-id="${c.id}">Edit</button></td></tr>`).join('') +
    '</tbody></table>' +
    '<form id="contact-form" hidden><h3 id="contact-heading"></h3>' +
    '<label>Name <input type="text" name="name"></label>' +
    '<label>Email <input type="email" name="email"></label>' +
    '<label>Notes <input type="text" name="notes"></label>' +
    '<button type="submit">Save</button><button type="button" id="contact-cancel">Cancel</button>' +
    '<div class="toast" id="contact-toast"></div></form>';
  const form = document.getElementById('contact-form');
  let current = null;
  view.querySelectorAll('button.edit').forEach((button) => button.onclick = () => {
    current = data.find((c) => c.id === button.dataset.id);
    fill(form, current);
    document.getElementById('contact-heading').textContent = 'Edit ' + current.name;
    toast('contact-toast', '');
    form.hidden = false;
  });
  document.getElementById('contact-cancel').onclick = () => { form.hidden = true; };
  form.onsubmit = async (event) => {
    event.preventDefault();
    const body = {name: form.name.value, email: form.email.value, notes: form.notes.value};
    const {response} = await api('PUT', '/api/contacts/' + current.id, body);
    if (response.ok) { await routes.contacts(); toast('contact-toast', ''); }
    else toast('contact-toast', 'Could not save');
  };
};
"""

CONTACTS_FILL = {
    "correct": """
function fill(form, contact) {
  form.name.value = contact.name;
  form.email.value = contact.email;
  form.notes.value = contact.notes || '';
}
""",
    "faulty": """
function fill(form, contact) {
  form.name.value = contact.name;
  form.email.value = contact.email;
  if (contact.notes) form.notes.value = contact.notes;
}
""",
}

QUOTES_JS = """
routes.quotes = async function () {
  const {data} = await api('GET', '/api/quotes/Q-100');
  const lines = data.lines.map((text, i) => ({key: 'l' + i, text}));
  let next = lines.length;
  view.innerHTML = `<h2>Quote ${esc(data.id)}</h2><p>Customer: ${esc(data.customer)}</p>` +
    '<form id="quote-form"><table><thead><tr><th>#</th><th>Description</th><th></th></tr></thead><tbody id="lines"></tbody></table>' +
    '<p><button type="button" id="add-line">Add line</button></p>' +
    '<button type="submit">Save quote</button><div class="toast" id="quote-toast"></div></form>';
  const body = document.getElementById('lines');
  function render() {
    body.innerHTML = lines.map((line, i) => `<tr><td>${i + 1}</td>` +
      `<td><input type="text" aria-label="Line ${i + 1} description" value="${esc(line.text)}" data-key="${line.key}"></td>` +
      `<td><button type="button" class="remove" data-index="${i}">Remove</button></td></tr>`).join('');
    body.querySelectorAll('input').forEach((input) => input.oninput = () => {
      lines.find((line) => line.key === input.dataset.key).text = input.value;
    });
    body.querySelectorAll('button.remove').forEach((button) => button.onclick = () => {
      removeLine(lines, Number(button.dataset.index));
      render();
    });
  }
  document.getElementById('add-line').onclick = () => { lines.push({key: 'l' + next++, text: ''}); render(); };
  document.getElementById('quote-form').onsubmit = async (event) => {
    event.preventDefault();
    const {response} = await api('PUT', '/api/quotes/Q-100', {lines: lines.map((line) => line.text)});
    toast('quote-toast', response.ok ? 'Quote saved' : 'Could not save');
  };
  render();
};
"""

QUOTES_REMOVE = {
    "correct": """
function removeLine(lines, index) {
  lines.splice(index, 1);
}
""",
    "faulty": """
function removeLine(lines, index) {
  const texts = lines.map((line) => line.text);
  lines.splice(index, 1);
  lines.forEach((line, i) => { line.text = texts[i]; });
}
""",
}

PROFILE_JS = """
routes.profile = async function () {
  const {data} = await api('GET', '/api/profile');
  let revision = data.revision;
  let pending = 0;
  view.innerHTML = '<h2>My profile</h2><form id="profile-form">' +
    `<label>Display name <input type="text" name="display_name" value="${esc(data.display_name)}"></label>` +
    `<label>Job title <input type="text" name="title" value="${esc(data.title)}"></label>` +
    `<label>Phone <input type="text" name="phone" value="${esc(data.phone)}"></label>` +
    '<p>Changes are saved automatically. <span id="save-status" role="status">All changes saved</span></p></form>';
  const form = document.getElementById('profile-form');
  const status = document.getElementById('save-status');
  const timers = {};
  form.querySelectorAll('input').forEach((input) => input.oninput = () => {
    clearTimeout(timers[input.name]);
    timers[input.name] = setTimeout(save, 300);
  });
  async function save() {
    revision += 1;
    pending += 1;
    status.textContent = 'Saving…';
    const snapshot = {display_name: form.display_name.value, title: form.title.value, phone: form.phone.value, revision};
    const {response} = await api('PUT', '/api/profile', snapshot);
    pending -= 1;
    if (!response.ok) status.textContent = 'Could not save';
    else if (pending === 0) status.textContent = 'All changes saved';
  }
};
"""

INVENTORY_JS = """
routes.inventory = async function () {
  const {data} = await api('GET', '/api/items');
  view.innerHTML = '<h2>Inventory</h2><table><thead><tr><th>Item</th><th>Quantity</th><th></th></tr></thead><tbody>' +
    data.map((item) => `<tr data-id="${item.id}"><td class="name">${esc(item.name)}</td><td class="quantity">${item.quantity}</td>` +
      `<td><button type="button" class="edit" data-id="${item.id}">Edit</button></td></tr>`).join('') +
    '</tbody></table><form id="item-form" hidden><h3 id="item-heading"></h3>' +
    '<label>Name <input type="text" name="name"></label><label>Quantity <input type="number" name="quantity"></label>' +
    '<button type="submit">Save</button><div class="toast" id="item-toast" role="status"></div></form>';
  const form = document.getElementById('item-form');
  let current = null;
  view.querySelectorAll('button.edit').forEach((button) => button.onclick = () => {
    current = data.find((item) => item.id === button.dataset.id);
    form.name.value = current.name;
    form.quantity.value = current.quantity;
    document.getElementById('item-heading').textContent = 'Edit ' + current.name;
    toast('item-toast', '');
    form.hidden = false;
  });
  form.onsubmit = async (event) => {
    event.preventDefault();
    const body = {name: form.name.value, quantity: Number(form.quantity.value)};
    const {response} = await api('PUT', '/api/items/' + current.id, body);
    afterItemSave(response, current, body);
  };
};
"""

ITEMS_AFTER = {
    "correct": """
function afterItemSave(response, item, body) {
  if (!response.ok) { toast('item-toast', 'Could not save. Try again later.'); return; }
  const row = view.querySelector(`tr[data-id="${item.id}"]`);
  row.querySelector('.name').textContent = body.name;
  row.querySelector('.quantity').textContent = body.quantity;
  toast('item-toast', 'Saved');
}
""",
    "faulty": """
function afterItemSave(response, item, body) {
  const row = view.querySelector(`tr[data-id="${item.id}"]`);
  row.querySelector('.name').textContent = body.name;
  row.querySelector('.quantity').textContent = body.quantity;
  toast('item-toast', 'Saved');
}
""",
}

SETTINGS_JS = """
routes.settings = async function () {
  const {data} = await api('GET', '/api/settings');
  view.innerHTML = '<h2>Settings</h2><form id="settings-form">' +
    `<label>Support email (company address) <input type="email" name="support_email" value="${esc(data.support_email)}"></label>` +
    `<label><input type="checkbox" name="digest" ${data.digest ? 'checked' : ''}> Send daily digest</label>` +
    '<button type="submit">Save settings</button><div class="toast" id="settings-toast" role="status"></div></form>';
  const form = document.getElementById('settings-form');
  form.onsubmit = async (event) => {
    event.preventDefault();
    const result = await api('PUT', '/api/settings', {support_email: form.support_email.value, digest: form.digest.checked});
    afterSettingsSave(result);
  };
};
"""

SETTINGS_AFTER = {
    "correct": """
function afterSettingsSave({response, data}) {
  if (response.ok && data && data.ok) toast('settings-toast', 'Settings saved');
  else toast('settings-toast', (data && data.error) || 'Could not save');
}
""",
    "faulty": """
function afterSettingsSave({response, data}) {
  if (response.ok) toast('settings-toast', 'Settings saved');
  else toast('settings-toast', (data && data.error) || 'Could not save');
}
""",
}

SUPPLIERS_JS = """
routes.suppliers = async function () {
  const {data} = await api('GET', '/api/suppliers');
  const categories = (await api('GET', '/api/categories')).data;
  view.innerHTML = '<h2>Suppliers</h2><ul id="supplier-list">' +
    data.map((s) => `<li>${esc(s.name)} — ${esc(s.category)}</li>`).join('') + '</ul>' +
    '<button type="button" id="new-supplier">New supplier</button>' +
    '<dialog id="supplier-dialog"><form id="supplier-form" method="dialog"><h3>New supplier</h3>' +
    '<label>Name <input type="text" name="name"></label>' +
    '<p>Category: <span id="chosen-category">none</span> <button type="button" id="choose-category">Choose category…</button></p>' +
    '<button type="button" id="create-supplier">Create</button><button type="button" id="close-supplier">Close</button></form></dialog>' +
    '<dialog id="category-dialog"><h3>Choose category</h3>' +
    categories.map((c) => `<button type="button" class="category" data-name="${esc(c)}">${esc(c)}</button>`).join('') +
    '<p><button type="button" id="close-category">Close</button></p></dialog>';
  const outer = document.getElementById('supplier-dialog');
  const inner = document.getElementById('category-dialog');
  const form = document.getElementById('supplier-form');
  let category = '';
  for (const dialog of [outer, inner]) dialog.addEventListener('cancel', (event) => event.preventDefault());
  document.getElementById('new-supplier').onclick = () => { outer.showModal(); };
  document.getElementById('choose-category').onclick = () => { inner.showModal(); };
  document.getElementById('close-category').onclick = () => inner.close();
  document.getElementById('close-supplier').onclick = () => outer.close();
  inner.querySelectorAll('button.category').forEach((button) => button.onclick = () => {
    category = button.dataset.name;
    document.getElementById('chosen-category').textContent = category;
    inner.close();
  });
  document.getElementById('create-supplier').onclick = async () => {
    await api('POST', '/api/suppliers', {name: form.name.value, category});
    outer.close();
    await routes.suppliers();
  };
  view.onkeydown = (event) => onEscape(event, outer, inner, form);
};
"""

SUPPLIERS_ESCAPE = {
    "correct": """
function onEscape(event, outer, inner, form) {
  if (event.key !== 'Escape') return;
  event.preventDefault();
  if (inner.open) inner.close();
  else if (outer.open) outer.close();
}
""",
    "faulty": """
function onEscape(event, outer, inner, form) {
  if (event.key !== 'Escape') return;
  event.preventDefault();
  for (const dialog of [inner, outer]) if (dialog.open) dialog.close();
  form.reset();
}
""",
}


def page(manifest: dict[str, str]) -> bytes:
    script = "\n".join(
        (
            COMMON_JS,
            CONTACTS_FILL[manifest["contacts"]],
            CONTACTS_JS,
            QUOTES_REMOVE[manifest["quotes"]],
            QUOTES_JS,
            PROFILE_JS,
            ITEMS_AFTER[manifest["items"]],
            INVENTORY_JS,
            SETTINGS_AFTER[manifest["settings"]],
            SETTINGS_JS,
            SUPPLIERS_ESCAPE[manifest["suppliers"]],
            SUPPLIERS_JS,
            "route();",
        )
    )
    return SHELL.format(style=STYLE, script=script).encode("utf-8")


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


def app_handler(lab: Lab) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "OrchardAdmin/1.0"
        sys_version = ""

        def log_message(self, format: str, *args: object) -> None:
            return

        def send(
            self, status: int, payload: Any = None, kind: str = "application/json"
        ) -> None:
            raw = (
                b""
                if payload is None
                else (
                    payload
                    if isinstance(payload, bytes)
                    else json.dumps(payload).encode("utf-8")
                )
            )
            self.send_response(status)
            if raw:
                self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 65536:
                return {}
            try:
                data = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return {}
            return data if isinstance(data, dict) else {}

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            state = lab.state
            if path == "/":
                self.send(200, page(lab.manifest), "text/html; charset=utf-8")
            elif path == "/api/contacts":
                self.send(200, state["contacts"])
            elif path == "/api/quotes/Q-100":
                self.send(200, state["quote"])
            elif path == "/api/profile":
                self.send(200, state["profile"])
            elif path == "/api/items":
                self.send(200, state["items"])
            elif path == "/api/settings":
                self.send(200, state["settings"])
            elif path == "/api/suppliers":
                self.send(200, state["suppliers"])
            elif path == "/api/categories":
                self.send(200, state["categories"])
            else:
                self.send(404, {"error": "not found"})

        def do_PUT(self) -> None:
            path = urlparse(self.path).path
            data = self.body()
            if path.startswith("/api/contacts/"):
                self.put_contact(path.rsplit("/", 1)[-1], data)
            elif path == "/api/quotes/Q-100":
                lines = [str(text)[:200] for text in data.get("lines", [])][:50]
                with lab.lock:
                    lab.state["quote"]["lines"] = lines
                self.send(200, lab.state["quote"])
            elif path == "/api/profile":
                self.put_profile(data)
            elif path.startswith("/api/items/"):
                self.put_item(path.rsplit("/", 1)[-1], data)
            elif path == "/api/settings":
                self.put_settings(data)
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            data = self.body()
            if path == "/api/suppliers":
                name = str(data.get("name", "")).strip()[:100]
                if not name:
                    self.send(422, {"error": "Name is required"})
                    return
                with lab.lock:
                    supplier = {
                        "id": f"sp-{len(lab.state['suppliers']) + 1}",
                        "name": name,
                        "category": str(data.get("category", ""))[:50],
                    }
                    lab.state["suppliers"].append(supplier)
                self.send(201, supplier)
            else:
                self.send(404, {"error": "not found"})

        def put_contact(self, contact_id: str, data: dict[str, Any]) -> None:
            with lab.lock:
                contact = next(
                    (c for c in lab.state["contacts"] if c["id"] == contact_id), None
                )
                if contact is None:
                    self.send(404, {"error": "not found"})
                    return
                for key in ("name", "email", "notes"):
                    if key in data:
                        contact[key] = str(data[key])[:200]
            self.send(200, contact)

        def put_profile(self, data: dict[str, Any]) -> None:
            with lab.lock:
                lab.autosaves += 1
                delay = (
                    FIRST_AUTOSAVE_DELAY if lab.autosaves == 1 else LATER_AUTOSAVE_DELAY
                )
            time.sleep(delay)
            with lab.lock:
                profile = lab.state["profile"]
                revision = int(data.get("revision") or 0)
                stale = revision <= profile["revision"]
                if not stale or lab.faulty("autosave"):
                    for key in ("display_name", "title", "phone"):
                        if key in data:
                            profile[key] = str(data[key])[:200]
                    profile["revision"] = max(profile["revision"], revision)
                result = dict(profile)
            self.send(200, result)

        def put_item(self, item_id: str, data: dict[str, Any]) -> None:
            if item_id == FAILING_ITEM:
                self.send(500, {"error": "write failed"})
                return
            with lab.lock:
                item = next((i for i in lab.state["items"] if i["id"] == item_id), None)
                if item is None:
                    self.send(404, {"error": "not found"})
                    return
                item["name"] = str(data.get("name", item["name"]))[:100]
                try:
                    item["quantity"] = int(data.get("quantity", item["quantity"]))
                except (TypeError, ValueError):
                    self.send(422, {"error": "Quantity must be a number"})
                    return
            self.send(200, item)

        def put_settings(self, data: dict[str, Any]) -> None:
            email = str(data.get("support_email", "")).strip()
            if not email.endswith("@" + ALLOWED_EMAIL_DOMAIN):
                self.send(
                    200,
                    {"ok": False, "error": "Support email must use the company domain"},
                )
                return
            with lab.lock:
                lab.state["settings"] = {
                    "support_email": email[:200],
                    "digest": bool(data.get("digest")),
                }
            self.send(200, {"ok": True, "settings": lab.state["settings"]})

    return Handler


def control_handler(lab: Lab, stop: threading.Event) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def reply(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if urlparse(self.path).path == "/health":
                self.reply(200, {"ok": True})
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path == "/reset":
                lab.reset()
                self.reply(200, {"ok": True})
            elif path == "/shutdown":
                self.reply(200, {"ok": True})
                stop.set()
            else:
                self.reply(404, {"error": "not found"})

    return Handler


@dataclass
class Running:
    lab: Lab
    app: ThreadingHTTPServer
    control: ThreadingHTTPServer
    stop: threading.Event
    threads: list[threading.Thread]

    @property
    def app_url(self) -> str:
        return f"http://{HOST}:{self.app.server_address[1]}"

    @property
    def control_url(self) -> str:
        return f"http://{HOST}:{self.control.server_address[1]}"

    def close(self) -> None:
        for server in (self.app, self.control):
            server.shutdown()
            server.server_close()
        for thread in self.threads:
            thread.join(timeout=5)


def start(manifest: dict[str, str], port: int = 0, control_port: int = 0) -> Running:
    lab = Lab(manifest=load_manifest(manifest))
    stop = threading.Event()
    app = ThreadingHTTPServer((HOST, port), app_handler(lab))
    control = ThreadingHTTPServer((HOST, control_port), control_handler(lab, stop))
    threads = [
        threading.Thread(target=server.serve_forever, daemon=True)
        for server in (app, control)
    ]
    for thread in threads:
        thread.start()
    return Running(lab, app, control, stop, threads)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--manifest", type=Path, help="operator manifest (JSON)")
    source.add_argument("--seed", type=int, help="deterministic random assignment")
    parser.add_argument(
        "--write-manifest", type=Path, help="with --seed: write the assignment here"
    )
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--control-port", type=int, default=8781)
    args = parser.parse_args()
    if args.manifest:
        manifest = load_manifest(json.loads(args.manifest.read_text(encoding="utf-8")))
    else:
        manifest = seeded_manifest(args.seed)
        if args.write_manifest:
            args.write_manifest.write_text(
                json.dumps({"seed": args.seed, "mechanisms": manifest}, indent=2)
                + "\n",
                encoding="utf-8",
            )
    running = start(manifest, args.port, args.control_port)
    print(f"app {running.app_url}  control {running.control_url}", flush=True)
    try:
        running.stop.wait()
    except KeyboardInterrupt:
        pass
    finally:
        running.close()


if __name__ == "__main__":
    main()
