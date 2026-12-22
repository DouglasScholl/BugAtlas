"""Server-rendered synthetic desk app for blind exploration (TASK-083).

The TASK-080B lab decides in the page script, so an explorer can read the
defects there. This one has **no client script at all**: every rule and every
piece of state lives on the server and is only visible through a sequence of
interface steps. Nothing on the app port names a mechanism or a variant.

Areas (interface in Brazilian Portuguese): Visitantes, Empréstimos, Salas,
Faturas, Exportações and Avisos. Each of the first four has a correct and a
faulty implementation, chosen by an operator manifest the explorer never sees.
Exportações (202, then ready; 422 for a missing field) and Avisos (nothing to
find) are always correct.

Loopback only, synthetic records only. The control port (operator) offers
``POST /reset``, ``POST /shutdown``, ``GET /health`` and ``GET /state``, a digest
that tells whether the explorer left the initial state behind.

    python -m evaluation.local_lab.desk_app --seed 83 \
        --write-manifest /operator/manifest.json --port 8790 --control-port 8791
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import threading
import time
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
MECHANISMS = ("visitors", "loans", "rooms", "invoices")
CHOICES = ("correct", "faulty")
EXPORT_SECONDS = 3.0
HOSTS = ("Recepção", "Financeiro", "Oficina")

SEED: dict[str, Any] = {
    "visitors": {
        "101": {"name": "Ana Prado", "host": "Recepção", "phone": "555-0101"},
        "102": {"name": "Caio Nunes", "host": "Financeiro", "phone": "555-0102"},
        "103": {"name": "Lia Torres", "host": "Oficina", "phone": "555-0103"},
    },
    "loans": {
        "E1": {"item": "Furadeira", "status": "Emprestado"},
        "E2": {"item": "Projetor", "status": "Atrasado"},
        "E3": {"item": "Notebook", "status": "Emprestado"},
        "E4": {"item": "Câmera", "status": "Atrasado"},
        "E5": {"item": "Escada", "status": "Emprestado"},
    },
    "selected": [],
    "filter": "",
    "bookings": {"1": {"room": "Azul", "start": 10, "end": 12, "who": "Equipe A"}},
    "invoices": {
        "F1": {"customer": "Loja Sol", "items": [120, 80], "discount": 0, "total": 200},
        "F2": {"customer": "Bar Lua", "items": [50, 50], "discount": 10, "total": 90},
    },
    "exports": {},
    "next": 2,
}

STYLE = (
    "body{font:15px sans-serif;margin:24px;max-width:860px}nav a{margin-right:14px}"
    "table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:5px 9px}"
    ".ok{background:#e4f5e4;padding:8px}.err{background:#fbe3e3;padding:8px}"
    "label{display:block;margin:8px 0}"
)
NAV = (
    ("/visitantes", "Visitantes"),
    ("/emprestimos", "Empréstimos"),
    ("/salas", "Salas"),
    ("/faturas", "Faturas"),
    ("/exportacoes", "Exportações"),
    ("/avisos", "Avisos"),
)


class Desk:
    """All state and rules. ``variant`` never reaches a response."""

    def __init__(self, variant: dict[str, str]) -> None:
        self.variant = variant
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.data = copy.deepcopy(SEED)

    def faulty(self, name: str) -> bool:
        return self.variant.get(name) == "faulty"

    def digest(self) -> str:
        kept = {
            key: self.data[key]
            for key in ("visitors", "loans", "bookings", "invoices", "selected")
        }
        return hashlib.sha256(json.dumps(kept, sort_keys=True).encode()).hexdigest()

    # Rules ------------------------------------------------------------------

    def save_visitor(self, key: str, form: dict[str, str]) -> str | None:
        record = self.data["visitors"][key]
        name = form.get("name", "").strip()
        if not name:
            return "Informe o nome."
        if form.get("host") not in HOSTS:
            return "Escolha um setor."
        moved = form["host"] != record["host"]
        record["name"] = name
        record["host"] = form["host"]
        # Confirmation without persistence: the phone is dropped only when the
        # department changes in the same save.
        if not (moved and self.faulty("visitors")):
            record["phone"] = form.get("phone", "").strip()
        return None

    def visible_loans(self) -> list[str]:
        wanted = self.data["filter"]
        return [
            key
            for key, loan in self.data["loans"].items()
            if not wanted or loan["status"] == wanted
        ]

    def filter_loans(self, status: str) -> bool:
        """Apply the filter; True when it cleared a selection."""
        self.data["filter"] = status if status in ("Emprestado", "Atrasado") else ""
        if self.faulty("loans") or not self.data["selected"]:
            return False
        self.data["selected"] = []
        return True

    def book(self, form: dict[str, str]) -> str | None:
        try:
            start, end = int(form.get("start", "")), int(form.get("end", ""))
        except ValueError:
            return "Informe horas inteiras."
        if not 8 <= start < end <= 18:
            return "Use um intervalo entre 8 e 18."
        room = form.get("room", "Azul")
        for item in self.data["bookings"].values():
            if item["room"] != room:
                continue
            clash = start < item["end"] and end > item["start"]
            if self.faulty("rooms"):
                # Checks the new ends only, so a booking around another passes.
                clash = (
                    item["start"] <= start < item["end"]
                    or item["start"] < end <= item["end"]
                )
            if clash:
                return "Horário já reservado."
        key = str(self.data["next"])
        self.data["next"] += 1
        self.data["bookings"][key] = {
            "room": room,
            "start": start,
            "end": end,
            "who": form.get("who", "").strip() or "Sem nome",
        }
        return None

    def discount(self, key: str, form: dict[str, str]) -> str | None:
        invoice = self.data["invoices"][key]
        try:
            value = int(form.get("discount") or 0)
        except ValueError:
            return "Informe um desconto inteiro."
        gross = sum(invoice["items"])
        if not 0 <= value <= 50:
            return "O desconto vai de 0 a 50."
        invoice["discount"] = value
        # Removing the discount leaves the total computed while it existed.
        if value or not self.faulty("invoices"):
            invoice["total"] = gross - gross * value // 100
        return None


def page(title: str, body: str) -> str:
    links = "".join(f'<a href="{url}">{label}</a>' for url, label in NAV)
    return (
        f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
        f"<title>{title} · Balcão</title><style>{STYLE}</style></head><body>"
        f"<nav>{links}</nav><h1>{title}</h1>{body}</body></html>"
    )


def note(text: str | None, kind: str = "ok") -> str:
    return f'<p class="{kind}" role="status">{escape(text)}</p>' if text else ""


def choices(name: str, values: tuple[str, ...], current: str) -> str:
    options = "".join(
        f"<option{' selected' if v == current else ''}>{escape(v)}</option>"
        for v in values
    )
    return f'<select name="{name}">{options}</select>'


class Pages:
    def __init__(self, desk: Desk) -> None:
        self.desk = desk

    def get(self, path: str, query: dict[str, str]) -> tuple[int, str]:
        data = self.desk.data
        parts = path.strip("/").split("/")
        ok = {
            "salvo": "Alterações salvas.",
            "devolvidos": "Empréstimos marcados como devolvidos.",
            "reservado": "Reserva criada.",
            "removida": "Reserva removida.",
            "limpa": "O filtro mudou e a seleção foi limpa.",
        }.get(query.get("msg", ""))
        if path == "/":
            return 200, page("Balcão", "<p>Escolha uma área no menu.</p>")
        if path == "/visitantes":
            rows = "".join(
                f"<tr><td>{k}</td><td>{escape(v['name'])}</td><td>{v['host']}</td>"
                f'<td><a href="/visitantes/{k}">Abrir ficha {k}</a></td></tr>'
                for k, v in data["visitors"].items()
            )
            return 200, page(
                "Visitantes",
                f"<table><tr><th>Nº</th><th>Nome</th><th>Setor</th><th></th></tr>{rows}</table>",
            )
        if (
            parts[0] == "visitantes"
            and len(parts) == 2
            and parts[1] in data["visitors"]
        ):
            return 200, self.visitor(parts[1], data["visitors"][parts[1]], ok)
        if path == "/emprestimos":
            return 200, self.loans(ok)
        if path == "/salas":
            return 200, self.rooms(ok)
        if path == "/faturas":
            rows = "".join(
                f"<tr><td>{k}</td><td>{escape(v['customer'])}</td><td>R$ {v['total']}</td>"
                f'<td><a href="/faturas/{k}">Abrir fatura {k}</a></td></tr>'
                for k, v in data["invoices"].items()
            )
            return 200, page(
                "Faturas",
                f"<table><tr><th>Fatura</th><th>Cliente</th><th>Total</th><th></th></tr>{rows}</table>",
            )
        if parts[0] == "faturas" and len(parts) == 2 and parts[1] in data["invoices"]:
            return 200, self.invoice(parts[1], ok)
        if path == "/exportacoes":
            return 200, self.exports(None)
        if path == "/avisos":
            return 200, page(
                "Avisos",
                "<ul><li>O balcão abre às 8h.</li><li>A copa fica no térreo.</li>"
                "<li>Crachás são devolvidos na saída.</li></ul>",
            )
        return 404, page("Não encontrado", "<p>Esta página não existe.</p>")

    def visitor(self, key: str, record: dict[str, str], message: str | None) -> str:
        return page(
            f"Visitante {key}",
            f"{note(message)}<form method=post action='/visitantes/{key}'>"
            f'<label>Nome <input name=name value="{escape(record["name"])}"></label>'
            f"<label>Setor visitado {choices('host', HOSTS, record['host'])}</label>"
            f'<label>Telefone <input name=phone value="{escape(record["phone"])}"></label>'
            "<button>Salvar</button></form>",
        )

    def loans(self, message: str | None) -> str:
        data = self.desk.data
        shown = self.desk.visible_loans()
        rows = "".join(
            f"<tr><td><input type=checkbox name=pick value={k} aria-label='Selecionar {k}'"
            f"{' checked' if k in data['selected'] else ''}></td><td>{k}</td>"
            f"<td>{data['loans'][k]['item']}</td><td>{data['loans'][k]['status']}</td></tr>"
            for k in shown
        )
        states = ("Todos", "Emprestado", "Atrasado")
        return page(
            "Empréstimos",
            f"{note(message)}<form method=post action='/emprestimos/filtrar'>"
            f"<label>Situação {choices('status', states, data['filter'] or 'Todos')}</label>"
            "<button>Filtrar</button></form>"
            "<form method=post action='/emprestimos/selecionar'>"
            f"<table><tr><th></th><th>Nº</th><th>Item</th><th>Situação</th></tr>{rows}</table>"
            f"<p>{len(shown)} empréstimos na lista</p>"
            "<button name=go value=guardar>Guardar seleção</button> "
            "<button name=go value=devolver>Marcar como devolvidos…</button></form>",
        )

    def confirm(self) -> str:
        count = len(self.desk.data["selected"])
        return page(
            "Confirmar devolução",
            f"<p>Marcar {count} empréstimo(s) como devolvido(s)?</p>"
            "<form method=post action='/emprestimos/devolver'>"
            "<button name=go value=sim>Confirmar</button> "
            "<button name=go value=nao>Voltar</button></form>",
        )

    def rooms(self, message: str | None, error: str | None = None) -> str:
        rows = "".join(
            f"<tr><td>{b['room']}</td><td>{b['start']}h–{b['end']}h</td><td>{escape(b['who'])}</td>"
            f"<td><form method=post action='/salas/remover/{k}'>"
            f"<button>Remover reserva {k}</button></form></td></tr>"
            for k, b in self.desk.data["bookings"].items()
        )
        return page(
            "Salas",
            f"{note(message)}{note(error, 'err')}"
            "<p>Uma sala não pode ter duas reservas no mesmo horário. "
            "Reservas em sequência são permitidas.</p>"
            f"<table><tr><th>Sala</th><th>Horário</th><th>Responsável</th><th></th></tr>{rows}</table>"
            "<form method=post action='/salas'>"
            f"<label>Sala {choices('room', ('Azul', 'Verde'), 'Azul')}</label>"
            "<label>Início (hora) <input name=start></label>"
            "<label>Fim (hora) <input name=end></label>"
            "<label>Responsável <input name=who></label><button>Reservar</button></form>",
        )

    def invoice(self, key: str, message: str | None, error: str | None = None) -> str:
        invoice = self.desk.data["invoices"][key]
        rows = "".join(
            f"<tr><td>Item {i}</td><td>R$ {value}</td></tr>"
            for i, value in enumerate(invoice["items"], 1)
        )
        return page(
            f"Fatura {key}",
            f"{note(message)}{note(error, 'err')}<p>Cliente: {escape(invoice['customer'])}</p>"
            f"<table>{rows}</table><p>Desconto aplicado: {invoice['discount']}%</p>"
            f"<p>Total: R$ {invoice['total']}</p>"
            f"<form method=post action='/faturas/{key}'>"
            f"<label>Desconto (%) <input name=discount value={invoice['discount']}></label>"
            "<button>Aplicar</button></form>",
        )

    def exports(self, error: str | None) -> str:
        now = time.monotonic()
        rows = "".join(
            f"<tr><td>{k}</td><td>{escape(v['name'])}</td>"
            f"<td>{'Pronta' if now >= v['ready'] else 'Em processamento'}</td></tr>"
            for k, v in self.desk.data["exports"].items()
        )
        return page(
            "Exportações",
            f"{note(error, 'err')}<p>Uma exportação leva alguns segundos. "
            "Atualize a página para ver a situação.</p>"
            f"<table><tr><th>Nº</th><th>Nome</th><th>Situação</th></tr>{rows}</table>"
            "<form method=post action='/exportacoes'><label>Nome <input name=name></label>"
            "<button>Exportar</button></form>",
        )

    def post(self, path: str, form: dict[str, list[str]]) -> tuple[int, str]:
        """(status, page) or (303, location)."""
        desk, data = self.desk, self.desk.data
        flat = {key: values[-1] for key, values in form.items()}
        parts = path.strip("/").split("/")
        if (
            parts[0] == "visitantes"
            and len(parts) == 2
            and parts[1] in data["visitors"]
        ):
            error = desk.save_visitor(parts[1], flat)
            if error:
                shown = {**data["visitors"][parts[1]], **flat}
                body = self.visitor(parts[1], shown, None)
                return 422, body.replace("<form", note(error, "err") + "<form", 1)
            return 303, f"/visitantes/{parts[1]}?msg=salvo"
        if path == "/emprestimos/filtrar":
            cleared = desk.filter_loans(flat.get("status", ""))
            return 303, "/emprestimos" + ("?msg=limpa" if cleared else "")
        if path == "/emprestimos/selecionar":
            shown = set(desk.visible_loans())
            picked = [k for k in form.get("pick", []) if k in shown]
            hidden = [k for k in data["selected"] if k not in shown]
            data["selected"] = sorted({*picked, *hidden})
            if flat.get("go") == "devolver":
                return 200, self.confirm()
            return 303, "/emprestimos"
        if path == "/emprestimos/devolver":
            if flat.get("go") != "sim":
                return 303, "/emprestimos"
            for key in data["selected"]:
                data["loans"][key]["status"] = "Devolvido"
            data["selected"] = []
            return 303, "/emprestimos?msg=devolvidos"
        if path == "/salas":
            error = desk.book(flat)
            if error:
                return 422, self.rooms(None, error)
            return 303, "/salas?msg=reservado"
        if parts[:2] == ["salas", "remover"] and parts[-1] in data["bookings"]:
            del data["bookings"][parts[-1]]
            return 303, "/salas?msg=removida"
        if parts[0] == "faturas" and len(parts) == 2 and parts[1] in data["invoices"]:
            error = desk.discount(parts[1], flat)
            if error:
                return 422, self.invoice(parts[1], None, error)
            return 303, f"/faturas/{parts[1]}?msg=salvo"
        if path == "/exportacoes":
            name = flat.get("name", "").strip()
            if not name:
                return 422, self.exports("Informe um nome.")
            key = str(len(data["exports"]) + 1)
            data["exports"][key] = {
                "name": name,
                "ready": time.monotonic() + EXPORT_SECONDS,
            }
            return 202, self.exports(None)
        return 404, page("Não encontrado", "<p>Esta página não existe.</p>")


class Quiet(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def reply(self, status: int, body: str, kind: str = "text/html") -> None:
        raw = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)


def handlers(desk: Desk, stop: threading.Event) -> tuple[type[Quiet], type[Quiet]]:
    pages = Pages(desk)

    class App(Quiet):
        def do_GET(self) -> None:
            url = urlparse(self.path)
            query = {k: v[-1] for k, v in parse_qs(url.query).items()}
            with desk.lock:
                status, body = pages.get(url.path, query)
            self.reply(status, body)

        def do_POST(self) -> None:
            size = min(int(self.headers.get("Content-Length") or 0), 65536)
            form = parse_qs(self.rfile.read(size).decode(), keep_blank_values=True)
            with desk.lock:
                status, body = pages.post(urlparse(self.path).path, form)
            if status != 303:
                self.reply(status, body)
                return
            self.send_response(303)
            self.send_header("Location", body)
            self.send_header("Content-Length", "0")
            self.end_headers()

    class Control(Quiet):
        def do_GET(self) -> None:
            if self.path == "/state":
                with desk.lock:
                    value = {"state": desk.digest()}
                self.reply(200, json.dumps(value), "application/json")
            else:
                self.reply(200, '{"ok": true}', "application/json")

        def do_POST(self) -> None:
            if self.path == "/reset":
                with desk.lock:
                    desk.reset()
                    value = {"state": desk.digest()}
                self.reply(200, json.dumps(value), "application/json")
            elif self.path == "/shutdown":
                self.reply(200, '{"ok": true}', "application/json")
                stop.set()
            else:
                self.reply(404, "{}", "application/json")

    return App, Control


def assign(seed: int) -> dict[str, str]:
    """A shuffled assignment with at least one correct and one faulty area."""
    pick = random.Random(seed)
    values = [*CHOICES, "faulty", pick.choice(CHOICES)]
    pick.shuffle(values)
    return dict(zip(MECHANISMS, values, strict=True))


def main() -> None:
    p = argparse.ArgumentParser()
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--manifest", type=Path)
    source.add_argument("--seed", type=int)
    p.add_argument("--write-manifest", type=Path)
    p.add_argument("--port", type=int, default=8790)
    p.add_argument("--control-port", type=int, default=8791)
    a = p.parse_args()
    if a.manifest:
        variant = json.loads(a.manifest.read_text(encoding="utf-8"))["mechanisms"]
    else:
        variant = assign(a.seed)
    if set(variant) != set(MECHANISMS) or not set(variant.values()) <= set(CHOICES):
        p.error("the manifest must choose correct or faulty for every mechanism")
    if a.write_manifest:
        a.write_manifest.write_text(json.dumps({"mechanisms": variant}) + "\n")
    stop = threading.Event()
    servers = [
        ThreadingHTTPServer((HOST, port), handler)
        for port, handler in zip(
            (a.port, a.control_port), handlers(Desk(variant), stop), strict=True
        )
    ]
    for item in servers:
        threading.Thread(target=item.serve_forever, daemon=True).start()
    app, control = (f"http://{HOST}:{s.server_address[1]}" for s in servers)
    print(f"app {app} control {control}", flush=True)
    try:
        stop.wait()
    except KeyboardInterrupt:
        pass
    for item in servers:
        item.shutdown()


if __name__ == "__main__":
    main()
