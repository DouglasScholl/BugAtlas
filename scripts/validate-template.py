#!/usr/bin/env python3
"""Verificações locais da estrutura do template e das evidências de PR."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

REQUIRED = """
AGENTS.md CLAUDE.md GEMINI.md README.md CONTRIBUTING.md CHANGELOG.md SECURITY.md
.gitignore .editorconfig .cursor/rules/project.mdc
.github/copilot-instructions.md .github/PULL_REQUEST_TEMPLATE.md
.github/ISSUE_TEMPLATE/feature.yml .github/ISSUE_TEMPLATE/bug.yml
.github/ISSUE_TEMPLATE/task.yml .github/workflows/validate-template.yml
docs/PROJECT.md docs/ARCHITECTURE.md docs/STANDARDS.md docs/PROJECT_STATE.md
docs/ROADMAP.md docs/TESTING.md docs/SECURITY.md docs/GLOSSARY.md
docs/decisions/README.md docs/decisions/TEMPLATE.md
docs/agents/PROTOCOL.md docs/agents/ROLES.md docs/agents/HANDOFF.md
docs/agents/TASKS.md docs/agents/CHECKPOINTS.md docs/agents/MEMORY.md
templates/TASK.md templates/HANDOFF.md templates/CHECKPOINT.md
templates/ADR.md templates/TEST_PLAN.md scripts/README.md
scripts/validate-template.py
""".split()
VALIDATOR = "scripts/validate-template.py"
ADAPTERS = {
    "CLAUDE.md": "@AGENTS.md",
    "GEMINI.md": "@./AGENTS.md",
    ".cursor/rules/project.mdc": "alwaysApply: true",
    ".github/copilot-instructions.md": "../AGENTS.md",
}
VALID_TYPES = "feat|fix|refactor|docs|test|chore|perf|style|ci|build|revert"
PR_SECTIONS = ("Tarefa", "Alterações", "Critérios de aceitação", "Verificações", "Riscos e contexto")
ATTESTATIONS = (
    "Revisei o escopo e inspecionei o diff em busca de dados sensíveis.",
    "Registrei os resultados reais das verificações pertinentes.",
)
CHECKBOXES = {
    f"- [{mark}] {item}" for mark in ("x", "X", " ") for item in ATTESTATIONS
}
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
INLINE_LINK = re.compile(r"\]\(\s*(<[^>]+>|[^\s()]+)")
REFERENCE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(<[^>]+>|\S+)")
INLINE_CODE = re.compile(r"(`+).*?\1")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def markdown_lines(source, name, errors, *, count_code=False):
    fence = None
    for number, line in enumerate(COMMENT.sub(
        lambda match: "\n" * match[0].count("\n"), source
    ).splitlines(), 1):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = None
            elif count_code and line.strip():
                yield number, "    " + line
        elif marker:
            fence = marker[1]
        elif count_code or not line.startswith(("    ", "\t")):
            yield number, line
    if fence:
        errors.append(f"{name}: bloco de código sem fechamento")


def anchors(lines):
    used = set()
    occurrences = Counter()
    for _, line in lines:
        if match := HEADING.match(line):
            title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", match[1])
            slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
            anchor = slug
            while anchor in used:
                occurrences[slug] += 1
                anchor = f"{slug}-{occurrences[slug]}"
            used.add(anchor)
        used.update(re.findall(r'<a\s+(?:id|name)=["\']([^"\']+)', line))
    return used


def verify_links(root, documents, errors):
    document_anchors = {name: anchors(lines) for name, lines in documents.items()}
    for name, lines in documents.items():
        for number, line in lines:
            line = INLINE_CODE.sub("", line)
            for match in [*INLINE_LINK.finditer(line), *REFERENCE.finditer(line)]:
                link = match[1].strip("<>")
                try:
                    url = urlsplit(link)
                    if url.scheme or url.netloc:
                        continue
                    base = root if url.path.startswith("/") else (root / name).parent
                    target = (base / unquote(url.path).lstrip("/")).resolve() if url.path else root / name
                    if not target.is_relative_to(root) or not target.exists():
                        raise ValueError("destino inexistente ou externo à raiz")
                    known = document_anchors.get(target.relative_to(root).as_posix())
                    if url.fragment and known is not None and unquote(url.fragment) not in known:
                        raise ValueError("âncora inexistente")
                except (OSError, RuntimeError, ValueError) as error:
                    errors.append(f"{name}:{number}: {link!r}: {error}")


def validate_structure(root):
    errors = []
    documents = {}
    configs = {}
    listed = subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    paths = {os.fsdecode(name) for name in listed.split(b"\0") if name}
    for name in sorted(paths.union(REQUIRED)):
        path = root / name
        if name not in REQUIRED and path.suffix.lower() not in {".md", ".mdc"}:
            continue
        if not path.is_file() or path.resolve() != path:
            errors.append(f"{name}: arquivo esperado ausente ou indireto")
            continue
        if name == VALIDATOR:
            if not path.stat().st_size:
                errors.append(f"{name}: arquivo obrigatório vazio")
            continue
        try:
            raw = path.read_bytes()
            source = raw.decode("utf-8")
        except (OSError, UnicodeError) as error:
            errors.append(f"{name}: leitura UTF-8 falhou: {error}")
            continue
        if (name in REQUIRED and not source.strip()) or raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"{name}: use conteúdo UTF-8 sem BOM")
        if raw and (not raw.endswith(b"\n") or b"\r" in raw):
            errors.append(f"{name}: use final de linha LF e newline final")
        for number, line in enumerate(source.splitlines(), 1):
            if line.endswith((" ", "\t")):
                errors.append(f"{name}:{number}: espaço no fim da linha")
        if path.suffix.lower() in {".md", ".mdc"}:
            documents[name] = list(markdown_lines(source, name, errors))
        if name in REQUIRED:
            configs[name] = source

    for name, expected in ADAPTERS.items():
        if expected not in configs.get(name, "") or "AGENTS.md" not in configs.get(name, ""):
            errors.append(f"{name}: verifique o formato e a referência a AGENTS.md")
    cursor = configs.get(".cursor/rules/project.mdc", "")
    if not cursor.startswith("---\n") or "\n---\n" not in cursor[4:]:
        errors.append(".cursor/rules/project.mdc: cabeçalho de configuração ausente")
    for name in REQUIRED:
        if name.startswith(".github/ISSUE_TEMPLATE/"):
            verify_keys(name, configs, ("name", "description", "body"), errors)
    workflow = ".github/workflows/validate-template.yml"
    verify_keys(workflow, configs, ("name", "on", "permissions", "jobs"), errors)
    verify_links(root, documents, errors)
    return errors


def verify_keys(name, configs, keys, errors):
    for key in keys:
        if not re.search(rf'^(?:{key}|"{key}"|\'{key}\'):', configs.get(name, ""), re.MULTILINE):
            errors.append(f"{name}: chave obrigatória ausente: {key}")


def validate_pull_request(event):
    errors = []
    title = event["title"]
    if not re.fullmatch(rf"(?:{VALID_TYPES})\([a-zA-Z0-9_./-]+\)!?: \S.*", title):
        errors.append("PR: use Conventional Commits com escopo no título")
    body = event.get("body") or ""
    sections = {}
    section = ""
    for _, line in markdown_lines(body, "PR", errors, count_code=True):
        if line.startswith("## "):
            section = line[3:].strip()
        else:
            sections.setdefault(section, []).append(line)
    for heading in PR_SECTIONS:
        content = sections.get(heading, [])
        if not any(line.strip() and line.strip() not in CHECKBOXES for line in content):
            errors.append(f"PR: preencha a seção {heading!r}")
    task = " ".join(sections.get("Tarefa", []))
    if not re.search(r"\b[A-Z][A-Z0-9]+-[0-9]+\b|#[1-9][0-9]*\b|https://\S+/issues/[1-9][0-9]*\b", task):
        errors.append("PR: informe um identificador de tarefa ou issue")
    declarations = set(sections.get("Riscos e contexto", []))
    for item in ATTESTATIONS:
        if f"- [x] {item}" not in declarations and f"- [X] {item}" not in declarations:
            errors.append(f"PR: confirme a declaração {item!r}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("."))
    parser.add_argument("--pull-request", type=Path, help="JSON do evento pull_request")
    args = parser.parse_args()
    if args.pull_request:
        event = json.loads(args.pull_request.read_text(encoding="utf-8"))
        errors = validate_pull_request(event["pull_request"])
    else:
        errors = validate_structure(args.root.resolve())
    if errors:
        for error in errors:
            print(f"Falha: {error}")
        return 1
    print("Validação concluída.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
