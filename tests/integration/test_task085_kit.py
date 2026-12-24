"""The TASK-085 evaluation kit, with a fake agent: nothing here costs money."""

import json
import sys
from typing import Any

import pytest

from evaluation.task085 import build_notebook, decide, judge, run

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux-only kit")
LAB = """
import argparse, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
START = {"orders": {"1": {"total": 5}}, "audit": {}}
STATE = json.loads(json.dumps(START))
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def reply(self, value):
        body = json.dumps(value).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == "/health": self.reply({"status": "ok", "history": ["audit"]})
        elif self.path == "/state": self.reply(STATE)
        elif self.path == "/edit":
            STATE["orders"]["1"]["total"] = 9; STATE["audit"]["1"] = "x"; self.reply({})
        else: self.reply({})
    def do_POST(self):
        STATE.clear(); STATE.update(json.loads(json.dumps(START))); self.reply({})
p = argparse.ArgumentParser(); p.add_argument("--port", type=int)
p.add_argument("--control-port", type=int); a = p.parse_args()
Thread(target=ThreadingHTTPServer(("127.0.0.1", a.control_port), H).serve_forever,
       daemon=True).start()
ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
"""
# Edits the lab through its own page, then reports as the Claude CLI would.
AGENT = """#!{python}
import json, os, re, sys, urllib.request
prompt = sys.argv[sys.argv.index("-p") + 1]
origin = re.search(r"http://127[^/]+", prompt).group()
urllib.request.urlopen(origin + "/edit").read()
skills = sorted(os.listdir(os.environ["HOME"] + "/.claude/skills"))
servers = json.load(open(sys.argv[sys.argv.index("--mcp-config") + 1]))["mcpServers"]
leaked = [k for k in os.environ if re.match("CLAUDE|ANTHROPIC|CCR", k)]
print(json.dumps({{"type": "system", "subtype": "init",
    "tools": ["mcp__%s__x" % name for name in servers]}}))
print(json.dumps({{"type": "result", "subtype": "success", "is_error": {error},
    "total_cost_usd": 1.25, "result": {text} or json.dumps([skills, leaked])}}))
"""


@pytest.fixture
def kit(tmp_path, monkeypatch):
    lab = tmp_path / "lab.py"
    lab.write_text(LAB)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setenv("PATH", str(bin_dir), prepend=":")
    monkeypatch.setenv("BLIND_MODEL", "some-model")
    monkeypatch.setenv("PLAYWRIGHT_MCP", "playwright-mcp")
    monkeypatch.setenv("CHROMIUM", "chromium")
    monkeypatch.setenv("ANTHROPIC_SECRET", "s3cret-value")
    monkeypatch.delenv("BLIND_KEEP_ENV", raising=False)

    def agent(text: str = "", error: bool = False) -> None:
        path = bin_dir / "claude"
        path.write_text(
            AGENT.format(python=sys.executable, error=error, text=repr(text))
        )
        path.chmod(0o755)

    def start(arm: str, *extra: str, cap: float = 10, number: int = 1) -> Any:
        args = ["--work", str(tmp_path / "work"), "--lab", str(lab), "--lab-id", "A"]
        args += ["--round", str(number), "--arm", arm, "--cap-usd", str(cap)]
        return run.execute(run.parser().parse_args([*args, "--run-usd", "3", *extra]))

    agent()
    return agent, start, tmp_path / "work", lab


def test_each_arm_gets_only_its_own_tools(kit, tmp_path):
    _, start, work, _ = kit
    build_notebook.build(tmp_path / "caderno")
    (tmp_path / "bin/bugatlas").touch()
    extra = {
        "I": ("--venv", str(tmp_path)),
        "K": ("--notebook", str(tmp_path / "caderno")),
    }
    skills = {"I": ["bugatlas-routine", "qa-exploration"], "K": ["caderno"]}
    for arm in run.ARMS:
        meta = start(arm, *extra.get(arm, ()))
        folder = work / "runs" / f"A-r1-{arm}"
        seen, leaked = json.loads((folder / "report.md").read_text())
        assert seen == skills.get(arm, []) and not leaked
        # The changed order counts; the audit line it caused does not.
        assert meta["left_behind"] == {"orders": 1}
        assert meta["usd"] == 1.25 and meta["aborted"] is None
        listed = set(json.loads((folder / "mcp.json").read_text())["mcpServers"])
        assert listed == {"playwright"} | ({"bugatlas"} if arm == "I" else set())
        assert "s3cret-value" not in "".join(
            p.read_text() for p in folder.rglob("*") if p.is_file()
        )
    assert run.spent(work) == 5.0
    assert [row["found"] for row in decide.rows(work)] == [None] * 4


def test_nothing_is_spent_when_the_run_cannot_be_valid(kit, tmp_path):
    _, start, work, lab = kit
    start("P")
    with pytest.raises(run.Refused, match="never overwritten"):
        start("P")
    with pytest.raises(run.Refused, match="ceiling"):
        start("X", cap=4)
    lab.write_text("raise SystemExit(1)")
    with pytest.raises(run.Refused, match="healthy"):
        start("X")
    for arm in "IK":
        for extra in ((), ("--venv", "/none", "--notebook", "/none")):
            with pytest.raises(run.Refused, match="needs"):
                start(arm, *extra)
    assert run.spent(work) == 1.25
    # A run that left no record is charged in full.
    (work / "runs/dead").mkdir()
    (work / "runs/dead/ceiling").write_text("3")
    assert run.spent(work) == 4.25


@pytest.mark.parametrize(
    ("text", "reason"),
    [("You've hit your 5-hour limit · resets 2pm", "usage_limit"), ("Boom", "error")],
)
def test_a_cut_run_is_kept_apart(kit, text, reason):
    agent, start, work, _ = kit
    agent(text, error=True)
    assert start("P")["aborted"] == reason
    assert decide.usable(decide.rows(work)) == {}
    # A report that merely mentions a limit is a finished run.
    agent("The usage limit field accepts -1")
    assert start("P", "--suffix", "b")["aborted"] is None


def test_the_browser_hook_blocks_other_addresses(tmp_path):
    import subprocess

    def ask(tool: str, url: str = "") -> str:
        event = {"tool_name": f"mcp__playwright__{tool}", "tool_input": {"url": url}}
        return subprocess.run(
            [sys.executable, str(run.HOOK), str(tmp_path / "log"), "3", "http://a:1"],
            input=json.dumps(event),
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    assert not ask("browser_navigate", "http://a:1/x")
    assert "deny" in ask("browser_navigate", "http://a:12/x")
    assert "deny" in ask("browser_evaluate")
    assert "budget" in ask("browser_click")


KEY = {
    "defects": [{"id": "F1", "rule": "sort"}, {"id": "F2", "rule": "sum"}],
    "controls": [{"id": "C1", "behavior": "rounding"}],
}


def verdict(first: str, second: str, *accused: str) -> str:
    return json.dumps(
        {
            "defects": {"F1": first, "F2": second},
            "controls_accused": accused,
            "others": [],
        }
    )


def test_judging_is_blind_repeatable_and_within_the_ceiling(tmp_path, monkeypatch):
    asked: list[str] = []

    def ask(model, text, key, usd):
        asked.append(text)
        return verdict("confirmado", "ausente"), 0.2

    monkeypatch.setattr(judge, "ask", ask)
    tmp_path.joinpath("runs").mkdir()
    report = "Order PED-0001 lost its total. Saved in BugAtlas as FND-0a1b2c3d."
    text = judge.blind(report)
    assert "Order PED-0001 lost its total." in text
    assert "BugAtlas" not in text and "FND-" not in text
    first = judge.grade(tmp_path, text, KEY, "a", 1, 0.5)
    assert judge.grade(tmp_path, text, KEY, "a", 1, 0.5) == first
    assert len(asked) == 1 and run.spent(tmp_path) == 0.2
    nothing = judge.grade(tmp_path, judge.blind(" \n"), KEY, "a", 1, 0.5)
    assert set(nothing["defects"].values()) == {"ausente"} and len(asked) == 1
    with pytest.raises(run.Refused, match="ceiling"):
        judge.grade(tmp_path, "another", KEY, "a", 0.5, 0.5)


def test_only_agreement_counts_and_bad_answers_are_refused(tmp_path, monkeypatch):
    one = judge.parse(verdict("confirmado", "confirmado", "C1"), KEY)
    two = judge.parse("Here: " + verdict("confirmado", "suspeito"), KEY)
    both = judge.combine(one, two)
    assert both["found"] == ["F1"] and both["disputed"] == ["F2"]
    assert both["false_reports"] == 0 and both["disputed_controls"] == ["C1"]
    for bad in (
        "",
        "{}",
        verdict("sim", "ausente"),
        verdict("ausente", "ausente", "Z"),
    ):
        with pytest.raises(ValueError):
            judge.parse(bad, KEY)
    monkeypatch.setattr(judge, "ask", lambda *a: ("nonsense", 0.2))
    for _ in range(2):  # paid once, refused both times
        with pytest.raises(run.Refused):
            judge.grade(tmp_path, "text", KEY, "a", 1, 0.5)
    assert run.spent(tmp_path) == 0.2

    # Asking again after removing the verdict adds to the bill, and a call that never
    # came back is charged in full.
    def interrupted(*_):
        raise KeyboardInterrupt

    (stored,) = tmp_path.glob("judge/*.json")
    stored.unlink()
    monkeypatch.setattr(judge, "ask", interrupted)
    with pytest.raises(KeyboardInterrupt):
        judge.grade(tmp_path, "text", KEY, "a", 1, 0.5)
    assert run.spent(tmp_path) == 0.7
    with pytest.raises(run.Refused, match="ceiling"):
        judge.grade(tmp_path, "text", KEY, "a", 1, 0.5)


@pytest.mark.parametrize(
    ("arm", "old", "new"),
    [("P", "playwright", "bugatlas"), ("I", "bugatlas", "gone")],
)
def test_the_wrong_tools_void_the_comparison(kit, tmp_path, arm, old, new):
    _, start, work, _ = kit
    (tmp_path / "bin/bugatlas").touch()
    start(arm, "--venv", str(tmp_path))
    stream = work / f"runs/A-r1-{arm}/stream.jsonl"
    stream.write_text(stream.read_text().replace(old, new))
    with pytest.raises(ValueError, match="void"):
        decide.rows(work)


def test_the_decision_rule():
    clear = {
        lab: {"P": [3, 4, 3, 4] * 3, "K": [6, 5, 6, 5] * 3, "X": [3, 4, 4, 3] * 3}
        for lab in "AB"
    }
    assert "K is confirmed" in decide.confirm(clear, "K")
    question = {lab: {**arms, "X": arms["K"]} for lab, arms in clear.items()}
    assert "question's" in decide.confirm(question, "K")
    # One lab being easier than the other is not a gain.
    uneven = {"A": {"P": [1, 1], "I": [1, 1]}, "B": {"P": [9, 9], "I": [9, 9]}}
    assert "not confirmed" in decide.confirm(uneven, "I")
    worse = {"A": {"P": [4, 4], "I": [2, 3], "K": [4, 4], "X": [4, 4]}}
    assert "turn offers off" in decide.triage(worse)
    assert "no arm passes" in decide.triage(worse)
    assert decide.lab_problem([3, 5], 12) is None
    for found, discard in (([0, 0], True), ([11, 11], True), ([1, 1], False)):
        assert decide.lab_problem(found, 12)[0] is discard


def test_a_useless_lab_cannot_decide():
    good = {"P": [3, 4], "I": [3, 4]}
    labs = {"A": good, "B": {"P": [0, 0], "I": [2, 2]}, "C": good}
    planted = dict.fromkeys(labs, 12)
    assert set(decide.keep_labs(labs, planted, 2)) == {"A", "C"}
    del labs["C"]
    with pytest.raises(ValueError, match="needs 2"):
        decide.keep_labs(labs, planted, 2)


def test_the_order_and_the_notebook(tmp_path):
    order = run.schedule(4, 84)
    assert order == run.schedule(4, 84) and len(order) == 16
    assert {arm for number, arm in order if number == 2} == set(run.ARMS)
    size = build_notebook.build(tmp_path / "caderno")
    text = (tmp_path / "caderno/references/mecanismos.md").read_text(encoding="utf-8")
    assert 25_000 < size < 45_000
    assert "BugAtlas" not in text and "UNIV-" not in text
