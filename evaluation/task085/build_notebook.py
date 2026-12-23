"""Write arm K's Skill: the catalog as a text the agent reads once and adapts.

python -m evaluation.task085.build_notebook DEST_DIRECTORY
"""

from __future__ import annotations

import sys
from pathlib import Path

from bugatlas.knowledge import load_catalog

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SKILL = """---
name: caderno
description: Mecanismos de defeito para escolher verificações que faltam em um teste exploratório. Use depois de conhecer as telas da aplicação.
---

Depois de conhecer as telas, leia [os mecanismos](references/mecanismos.md) uma vez.

Escolha até 5 mecanismos ligados a fatos que você já viu e que não planejava testar.
Escreva cada um como uma verificação concreta desta aplicação e execute os de maior risco.
Se nenhum servir, siga sem ele. Um mecanismo é uma hipótese, nunca um defeito observado.
"""


def one_line(text: str) -> str:
    return " ".join(text.split())


def build(destination: Path) -> int:
    """Return the size in bytes of the text the agent reads."""
    catalog = load_catalog(REPO / "knowledge")
    listed = (HERE / "notebook_skip.txt").read_text(encoding="utf-8").splitlines()
    skip = {line.strip() for line in listed if line.strip() and line[0] != "#"}
    known = {item.id for item in catalog.patterns} | {
        rule.id
        for domain in catalog.domains
        for capability in domain.capabilities
        for rule in capability.rules
    }
    if skip - known:
        raise ValueError(f"notebook_skip.txt names unknown IDs: {sorted(skip - known)}")
    lines = ["# Mecanismos", ""]
    for category in sorted(catalog.taxonomy.categories):
        chosen = [
            item
            for item in catalog.patterns
            if item.category == category
            and item.status == "active"
            and item.id not in skip
        ]
        if chosen:
            lines += [f"## {category.replace('_', ' ')}", ""]
            lines += [
                f"- **{item.name}.** {one_line(item.failure_mechanism)} "
                f"Sign: {one_line(item.signals[0])}"
                for item in chosen
            ]
            lines.append("")
    for domain in catalog.domains:
        rules = [
            rule
            for capability in domain.capabilities
            for rule in capability.rules
            if domain.status == "active" and rule.id not in skip
        ]
        if rules:
            lines += [f"## {domain.label}", ""]
            lines += [f"- {one_line(r.title)} {one_line(r.mechanism)}" for r in rules]
            lines.append("")
    text = "\n".join(lines)
    (destination / "references").mkdir(parents=True)
    (destination / "SKILL.md").write_text(SKILL, encoding="utf-8")
    (destination / "references/mecanismos.md").write_text(text, encoding="utf-8")
    return len(text.encode())


if __name__ == "__main__":
    print(f"{build(Path(sys.argv[1]))} bytes")
