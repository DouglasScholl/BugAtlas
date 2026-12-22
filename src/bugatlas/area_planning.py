"""Choose where to investigate before a session's plan is closed (TASK-074).

``survey`` compares functional areas the agent already knows about: an
inventory of facts from authorized sources, the operator's effective
authorization for each area, earlier coverage and links between areas. It
returns a few ordered options, each with the flow to investigate, the plausible
functional consequence, the facts used, the expectation (or the gap), the
cheapest first observation and what would change the decision.

The function is pure and deterministic: no store, no session, no network. It
never grants anything. An area in the inventory gains no permission, and an
option is only a suggestion; ``start_exploration``'s plan stays the only
authorization. Recognition is lexical (Portuguese and English stems) and is
reported with the quoted facts it used, so a wrong match is visible.

The ranking reuses the exploratory value model's six weights and its effort
multiplier (``value_model.WEIGHTS``/``EFFORT_MULTIPLIER``); the factors are
computed per area flow instead of per anchored candidate, and effort is applied
once. Authorization is a hard filter, not a weight.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from .domain_intelligence import fold, hits
from .routine_contract import (
    AreaDeferral,
    AreaOption,
    SurveyArea,
    SurveyFact,
    SurveyLink,
    SurveyResult,
)
from .value_model import EFFORT_MULTIPLIER, WEIGHTS
from .vocabulary import families, verbs, words

Kind = Literal[
    "derived", "composition", "transition", "dependency", "boundary", "route", "basic"
]
Result = Literal[
    "passed", "confirmed", "suspected", "inconclusive", "blocked", "partial", "offered"
]
GRANTS = (
    "Advisory ranking: any authorized area, deferred ones included, may be chosen. "
    "Nothing was saved and no permission was granted; start_exploration's plan is "
    "the only authorization."
)
MAX_TEXT = 160


def _cues(*stems: str) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(stems) + r")")


# Concept groups: a flow needs distinct concepts, not repeated words.
_STATE = {
    "draft": _cues("rascunho", "draft"),
    "approve": _cues("aprova", "aprovad", "approv"),
    "cancel": _cues("cancel"),
    "transition": _cues("transic", "transit", "workflow", "fluxo de aprova"),
    "state": _cues("estado", "status", "state", "situac"),
    "reopen": _cues("reabr", "reopen"),
    "close": _cues("encerr", "fechad", "closed", "conclu"),
    "pending": _cues("pendent", "pending"),
    "submit": _cues("submet", "submit", "enviad para aprova"),
    "reject": _cues("rejeit", "reject", "recusad"),
    "publish": _cues("publica", "publish"),
}
_DERIVED = _cues(
    "calcul",
    "soma",
    "sum ",
    "somatori",
    "arredond",
    "round",
    "parcela",
    "installment",
    "imposto",
    "tax",
    "desconto",
    "discount",
    "saldo",
    "balance",
    "juros",
    "interest",
    "preco",
    "price",
    "valor",
    "amount",
    "subtotal",
    "percent",
    "rateio",
    "prorat",
    "media",
    "average",
    "frete",
    "shipping",
    "comiss",
    "commission",
    "pontua",
    "score",
)
_VIEWS = {
    "preview": _cues("previa", "preview", "pre visualiza"),
    "summary": _cues("resumo", "summary", "sumario"),
    "report": _cues("relatorio", "report", "extrato", "statement"),
    "dashboard": _cues("painel", "dashboard"),
    "export": _cues("export", "arquivo gerado", "generated file"),
    "consumer": _cues("consumidor", "consumer", "consome", "consumes"),
    "document": _cues("documento", "document", "nota fiscal", "invoice"),
    "other": _cues(
        "outra visao",
        "segunda visao",
        "another view",
        "second view",
        "outra tela",
        "another screen",
        "other screen",
        "two views",
        "duas visoes",
    ),
}
_INDEPENDENT = _cues(
    "independent",
    "dois documentos",
    "duas visoes",
    "two documents",
    "two views",
    "segunda",
    "second",
    "outra",
    "another",
    "vinculad",
    "linked",
)
_MANY = _cues(
    "varias",
    "varios",
    "multipl",
    "several",
    "many",
    "faixas",
    "intervalos",
    "intervals",
    "slots",
    "itens",
    "items",
    "linhas",
    "lines",
    "parcelas",
    "installments",
    "parcia",
    "partial",
    "repetid",
    "repeated",
    "duplic",
    "cada",
    "each",
)
_DEPENDENCY = _cues(
    "depend",
    "vincul",
    "referenc",
    "usad",
    "used by",
    "em uso",
    "in use",
    "associad",
    "associated",
    "relacionad",
    "related",
)
_BOUNDARY = _cues(
    "limite",
    "limit",
    "maximo",
    "maximum",
    "minimo",
    "minimum",
    "prazo",
    "deadline",
    "capacidade",
    "capacity",
    "quota",
    "cota",
    "vagas",
    r"de \d+ a \d+",
    r"between \d+ and \d+",
    r"ate \d+",
    r"up to \d+",
)
_ROUTES = _cues(
    "duas rotas",
    "two routes",
    "dois caminhos",
    "two paths",
    "mesmo cadastro",
    "same record",
    "mesmo registro",
    "same form",
    "outra rota",
    "another route",
    "atalho",
    "shortcut",
)
_DIVERGE = _cues(
    "difer", "diverg", "inconsist", "mismatch", "nao bate", "do not match", "distint"
)
_BASIC = _cues(
    "basic",
    "cadastro",
    "crud",
    "criacao",
    "criar",
    "create",
    "releitura",
    "reler",
    "reread",
    "read back",
    "contador",
    "counter",
    "rodape",
    "footer",
    "ordenac",
    "sort",
    "validac",
    "validation",
    "caracteres",
    "characters",
    "persist",
    "salvar",
    "save",
    "paginac",
    "pagination",
    "filtro",
    "filter",
    "seletor",
    "selector",
    "opcoes",
    "options",
    "obrigatori",
    "required field",
)
_DOCUMENTED = _cues(
    "regra documentada",
    "documentad",
    "documented",
    "requisito",
    "requirement",
    "especifica",
    "specification",
    "spec ",
    "politica",
    "policy",
    "contrato",
    "segundo a documentacao",
    "according to",
    "manual",
)
_HISTORY = _cues(
    "historico indica",
    "historico mostra",
    "historico registra",
    "history shows",
    "history indicates",
    "previous defect",
    "earlier defect",
    "defeito anterior",
    "bug anterior",
    "falha anterior",
    "ja falhou",
    "failed before",
    "regress",
    "incident",
    "ticket",
    "chamado",
)
_UNCERTAIN = _cues(
    "incert",
    "uncertain",
    "talvez",
    "maybe",
    "perhaps",
    "unknown",
    "desconhecid",
    "a confirmar",
    "to be confirmed",
    "unclear",
    "not clear",
    "nao esta claro",
    "nao e claro",
    "nao se sabe",
    "nao confirmad",
    "unconfirmed",
    "nao sei",
    "not sure",
    "se disponivel",
    "if available",
    "pode nao",
    "may not",
)
_COVERED = _cues(
    "ja foram verificad",
    "ja foi verificad",
    "ja verificad",
    "already verified",
    "already tested",
    "already checked",
    "already covered",
    "passou anteriormente",
    "passaram anteriormente",
    "passed before",
    "passed previously",
    "previously passed",
    "ja testad",
    "foi testad",
    "foram testad",
    "were verified",
    "was verified",
    "ja cobert",
    "ja foram cobert",
    "foram cobert",
    "were covered",
    "sem alteracoes",
    "without changes",
)
_SAME_VERSION = _cues(
    "mesma versao",
    "nesta versao",
    "same version",
    "this version",
    "versao atual",
    "current version",
)
_OTHER_VERSION = _cues(
    "versao anterior",
    "previous version",
    "older version",
    "outra versao",
    "earlier version",
)
_AUDIT = _cues(
    "historico", "history", "auditoria", "audit", "log de", "trilha", "timeline"
)
_EQUIVALENT_LINK = _cues(
    "same", "mesm", "equival", "alias", "rota", "route", "atalho", "shortcut"
)
_NEGATION = {
    "nao",
    "sem",
    "nenhum",
    "nenhuma",
    "no",
    "not",
    "without",
    "never",
    "nunca",
}
_READ_WORDS = frozenset(
    {
        "read",
        "view",
        "preview",
        "consult",
        "inspect",
        "search",
        "filter",
        "list",
        "open",
        "navigate",
        "sort",
        "refresh",
        "export",
        "ler",
        "consultar",
        "visualizar",
        "previa",
        "listar",
    }
)
_CHANGE_FAMILIES = frozenset(
    {
        "create",
        "update",
        "delete",
        "submit",
        "cancel",
        "approve",
        "reject",
        "import",
        "restore",
        "apply",
    }
)
_GOAL_STOP = frozenset(
    {
        "avaliar",
        "verificar",
        "testar",
        "evaluate",
        "check",
        "test",
        "functional",
        "funcional",
        "produto",
        "product",
        "sistema",
        "system",
        "explorar",
        "explore",
    }
)

_KIND_BASE: dict[Kind, float] = {
    "derived": 0.9,
    "transition": 0.9,
    "composition": 0.8,
    "dependency": 0.8,
    "boundary": 0.6,
    "route": 0.6,
    "basic": 0.4,
}
_LABEL: dict[Kind, str] = {
    "derived": "Derived values",
    "composition": "Multi-part composition across views",
    "transition": "State transitions",
    "dependency": "Dependent records",
    "boundary": "Documented limits",
    "route": "Divergence between routes",
    "basic": "Basic record checks",
}
_CONSEQUENCE: dict[Kind, str] = {
    "derived": "A wrong derived amount could reach a document or decision.",
    "composition": "A view could drop or duplicate parts of one record.",
    "transition": "A record could reach a forbidden state or contradict its history.",
    "dependency": "Dependents could go stale or orphaned after a change.",
    "boundary": "Values at a stated limit could be wrongly accepted or refused.",
    "route": "Two entry points could apply different rules.",
    "basic": "A failed save or read-back would undermine later flows.",
}
_CLAIM: dict[Kind, str] = {
    "derived": "the derived value agrees with its inputs and rule in every representation",
    "composition": "every part keeps its multiplicity in each view that shows the record",
    "transition": "each recorded transition follows an allowed path and the current state matches the last one",
    "dependency": "dependents follow the record they reference",
    "boundary": "both neighbors of the stated limit behave as stated",
    "route": "both routes apply the same rules to the same record",
    "basic": "saved values read back unchanged",
}
_READ_LOOK: dict[Kind, str] = {
    "derived": "Read one existing record in each representation; note inputs, rule and each result.",
    "composition": "Compare the parts of one multi-part record in each view; a name alone leaves composition unverified.",
    "transition": "Read one record's transition history; compare it with allowed steps and the current state.",
    "dependency": "Compare where one referenced record is listed as used with its usage indicator.",
    "boundary": "Read existing records at the stated limit; note how each is shown.",
    "route": "Open one record through both routes; compare fields, limits and rules.",
    "basic": "Read back a saved record only where it gates another flow.",
}
_CHANGE_LOOK: dict[Kind, str] = {
    "derived": "Vary one input of a fictional draft; compare each representation with the rule.",
    "composition": "Save a fictional record with two parts; compare each view.",
    "transition": "Try one allowed and one forbidden transition on a fictional draft; compare state and history.",
    "dependency": "Change a referenced fictional record; check each dependent.",
    "boundary": "Try both neighbors of the stated limit on a fictional draft.",
    "route": "Save through one route and reopen through the other.",
    "basic": "Save and reopen one fictional record only where it gates another flow.",
}
_CHANGE_FIRST = frozenset({"boundary"})
_WOULD_CHANGE: dict[Kind, str] = {
    "derived": "Hidden inputs or rule: ask. Agreement under varied inputs: move on.",
    "composition": "Names only: pick another option. A lost or extra part: vary deeper.",
    "transition": "No record in the needed states and no creation allowed: ask for one.",
    "dependency": "No visible dependent: record the gap and move on.",
    "boundary": "Limit stated nowhere: ask before judging.",
    "route": "Identical fields and rules: treat as one flow.",
    "basic": "Worth it only if it gates another flow or reproduces a failure.",
}


@dataclass(frozen=True)
class Prior:
    """Earlier coverage of one area flow (from memory or the current session)."""

    area: str
    kind: str | None
    result: Result
    version: Literal["same", "other", "unknown"] = "same"
    entity: str | None = None
    origin: Literal["memory", "session", "agent"] = "session"
    what: str | None = None


@dataclass
class _Fact:
    text: str
    source: str
    folded: str
    uncertain: bool
    covered: bool


@dataclass
class _Flow:
    area: SurveyArea
    group: str
    kind: Kind
    facts: list[_Fact]
    views: tuple[str, ...] = ()
    independent: bool = False
    documented: _Fact | None = None
    history: _Fact | None = None
    mechanism: str | None = None
    linked: bool = False
    state: Literal["ready", "conditional", "gap"] = "ready"
    needs: list[str] = field(default_factory=list)
    path: Literal["read", "change", "none"] = "read"
    covered: Prior | None = None
    area_facts: list[_Fact] = field(default_factory=list)
    effort: Literal["low", "medium", "high"] = "low"
    factors: dict[str, float] = field(default_factory=dict)
    priority: float = 0.0


def clip(text: str, limit: int = MAX_TEXT) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _negated(folded: str, start: int) -> bool:
    before = folded[:start].split()[-6:]
    return any(word in _NEGATION for word in before)


def _found(pattern: re.Pattern[str], folded: str) -> bool:
    return any(not _negated(folded, m.start()) for m in pattern.finditer(folded))


def _facts(area: SurveyArea) -> list[_Fact]:
    items: list[_Fact] = []
    for raw in area.facts:
        text, source = (
            (raw.text, raw.source) if isinstance(raw, SurveyFact) else (raw, "observed")
        )
        folded = fold(text)
        items.append(
            _Fact(
                text=text,
                source=source,
                folded=folded,
                uncertain=bool(_UNCERTAIN.search(folded)) or source == "inferred",
                covered=bool(_COVERED.search(folded)),
            )
        )
    return items


def kinds_of(text: str) -> tuple[Kind, ...]:
    """Flow kinds a text names (used for coverage statements and session records)."""
    folded = fold(text)
    found: list[Kind] = []
    states = {name for name, p in _STATE.items() if _found(p, folded)}
    views = {name for name, p in _VIEWS.items() if _found(p, folded)}
    if _found(_DERIVED, folded):
        found.append("derived")
    if _found(_MANY, folded) and views:
        found.append("composition")
    if len(states) >= 2 or "transition" in states:
        found.append("transition")
    if _found(_DEPENDENCY, folded):
        found.append("dependency")
    if _found(_BOUNDARY, folded):
        found.append("boundary")
    if _found(_ROUTES, folded) and _found(_DIVERGE, folded):
        found.append("route")
    if not found and _found(_BASIC, folded):
        found.append("basic")
    return tuple(found)


def _version(folded: str) -> Literal["same", "other", "unknown"]:
    if _SAME_VERSION.search(folded):
        return "same"
    if _OTHER_VERSION.search(folded):
        return "other"
    return "unknown"


def _flows(
    area: SurveyArea, group: str, facts: list[_Fact], linked: bool
) -> list[_Flow]:
    live = [f for f in facts if not f.covered]
    text = " ".join(f.folded for f in live)
    if not text.strip():
        return []
    states = {name for name, p in _STATE.items() if _found(p, text)}
    views = tuple(name for name, p in _VIEWS.items() if _found(p, text))
    many = _found(_MANY, text)
    # A word that names the area itself ("Anti-spam policy") is not a stated rule.
    own = set(fold(area.name).split())
    documented = next(
        (
            f
            for f in live
            if f.source == "document"
            or _found(
                _DOCUMENTED,
                " ".join(w for w in f.folded.split() if w not in own),
            )
        ),
        None,
    )
    history = next(
        (f for f in facts if f.source == "history" or _HISTORY.search(f.folded)),
        None,
    )
    independent = len(views) >= 2 or (bool(views) and _found(_INDEPENDENT, text))
    kinds: list[Kind] = []
    if _found(_DERIVED, text):
        kinds.append("derived")
    if many and views:
        kinds.append("composition")
    if len(states) >= 2 or "transition" in states:
        kinds.append("transition")
    if _found(_DEPENDENCY, text) and not (views and many and "composition" in kinds):
        kinds.append("dependency")
    if _found(_BOUNDARY, text):
        kinds.append("boundary")
    if _found(_ROUTES, text) and _found(_DIVERGE, text):
        kinds.append("route")
    if not kinds:
        kinds.append("basic")
    flows: list[_Flow] = []
    for kind in kinds:
        support = [
            f
            for f in live
            if kind in kinds_of(f.text)
            or (
                kind in {"derived", "composition", "transition"}
                and any(_found(p, f.folded) for p in _VIEWS.values())
            )
            or (kind == "transition" and _found(_AUDIT, f.folded))
        ] or live
        audit = kind == "transition" and any(_found(_AUDIT, f.folded) for f in support)
        flows.append(
            _Flow(
                area=area,
                group=group,
                kind=kind,
                facts=support,
                views=views if kind in {"derived", "composition"} else (),
                independent=(independent and kind in {"derived", "composition"})
                or audit,
                documented=documented
                if documented and (documented in support or kind != "basic")
                else None,
                history=history if history and kind != "basic" else None,
                linked=linked,
            )
        )
    return flows


def _operation_class(term: str) -> str:
    keys = words(term) | {term}
    if keys & _READ_WORDS:
        return "read"
    if families(term) & _CHANGE_FAMILIES or term in _CHANGE_FAMILIES:
        return "change"
    return "other"


def effective_operations(
    allowed: Iterable[str],
    vetoes: Iterable[str],
    canonical: Callable[[str], str],
    notes: list[str],
) -> tuple[str, ...]:
    """Allowed operations minus vetoes. A veto that only partly matches a grant
    (``apply_network`` versus ``apply``) is ambiguous: the grant is withheld and
    reported, never kept on the chance that the veto meant something narrower."""
    veto_keys = [canonical(v) for v in vetoes]
    kept: list[str] = []
    for raw in allowed:
        key = canonical(raw)
        if key in veto_keys:
            continue
        overlap = [
            v
            for v in veto_keys
            if words(key) <= words(v) or words(v) <= words(key) or verbs(v) & verbs(key)
        ]
        if overlap:
            notes.append(
                clip(
                    f"Veto '{overlap[0]}' partly matches '{key}': withheld here. A plan "
                    f"would not block '{key}' by that veto; clarify or leave it out.",
                    200,
                )
            )
            continue
        kept.append(key)
    return tuple(dict.fromkeys(kept))


def _classes(operations: Sequence[str]) -> set[str]:
    return {_operation_class(op) for op in operations}


# The change templates save or edit a fictional record: only these grant it.
_WRITE_FAMILIES = frozenset({"create", "update"})
_VERSION_RANK = {"same": 2, "unknown": 1, "other": 0}


def _writes(operations: Sequence[str]) -> bool:
    return any(
        families(op) & _WRITE_FAMILIES or op in _WRITE_FAMILIES for op in operations
    )


_RANK = {
    "suspected": 7,
    "inconclusive": 6,
    "confirmed": 5,
    "passed": 4,
    "blocked": 3,
    "partial": 2,
    "offered": 1,
}


def _match_prior(
    flow: _Flow, priors: Sequence[Prior]
) -> tuple[Prior | None, list[Prior]]:
    """The strongest earlier result for this area flow, and passes of the same
    kind in other areas (used for novelty). A prior bound to another entity of
    the same area is ignored: results are never inherited across entities."""
    name = fold(flow.area.name).strip()
    entity = fold(flow.area.entity).strip() if flow.area.entity else None
    best: Prior | None = None
    elsewhere: list[Prior] = []
    for prior in priors:
        same_area = fold(prior.area).strip() == name
        if not same_area:
            if prior.kind == flow.kind and prior.result in {"passed", "confirmed"}:
                elsewhere.append(prior)
            continue
        if prior.kind not in (flow.kind, None):
            continue
        prior_entity = fold(prior.entity).strip() if prior.entity else None
        if prior_entity and entity and prior_entity != entity:
            continue
        # Equal results: the requested version's coverage wins over another's.
        if best is None or (_RANK[prior.result], _VERSION_RANK[prior.version]) > (
            _RANK[best.result],
            _VERSION_RANK[best.version],
        ):
            best = prior
    return best, elsewhere


def _gain(prior: Prior | None, entity_known: bool) -> float:
    if prior is None or prior.result == "offered":
        return 1.0
    if prior.result in {"suspected", "inconclusive"}:
        return 1.0
    if prior.result == "blocked":
        return 0.6
    if prior.result == "partial":
        return 0.7
    if prior.kind is None:
        return 0.8
    same = prior.version == "same"
    if prior.result == "confirmed":
        return 0.2 if same else 0.8
    value = 0.15 if same else 0.7 if prior.version == "other" else 0.4
    if same and prior.entity is None and entity_known:
        value = 0.5  # covered for this area, entity unknown
    return value


def _assess(
    flow: _Flow,
    operations: tuple[str, ...],
    priors: Sequence[Prior],
    goal: set[str],
) -> None:
    classes = _classes(operations)
    # A change path needs an operation that saves or edits the record; delete,
    # submit or approve alone cannot carry the save-and-compare first look.
    has_read, has_change = "read" in classes, _writes(operations)
    if not operations:
        flow.state, flow.path = "gap", "none"
        flow.needs.append("No authorized operation is known for this area.")
    elif flow.kind in _CHANGE_FIRST and has_change:
        flow.path = "change"
    elif has_read:
        flow.path = "read"
    elif has_change:
        flow.path = "change"
    else:
        flow.state, flow.path = "gap", "none"
        flow.needs.append(
            "No authorized read, create or update for this flow: "
            + ", ".join(operations[:4])
        )
    if flow.kind in _CHANGE_FIRST and flow.path == "read":
        flow.state = "conditional" if flow.state == "ready" else flow.state
        flow.needs.append(
            "Only reads are allowed: existing records at the limit must exist."
        )
    uncertain = [f for f in flow.area_facts if f.uncertain]
    for fact in uncertain:
        if flow.state == "ready":
            flow.state = "conditional"
        flow.needs.append(f"Confirm first: {clip(fact.text, 120)}")
    prior, others = _match_prior(flow, priors)
    flow.covered = prior
    if prior and prior.result == "blocked":
        flow.state = "conditional" if flow.state == "ready" else flow.state
        flow.needs.append(
            "Blocked before"
            + (f" ({clip(prior.what, 80)})" if prior.what else "")
            + ": check that the precondition changed."
        )
    if all(f.source == "inferred" for f in flow.facts) and flow.state == "ready":
        flow.state = "conditional"
        flow.needs.append("Only inferred facts support it; observe one first.")
    area_words = {
        w for f in flow.area_facts for w in f.folded.split() if len(w) >= 4
    } | set(fold(flow.area.name).split())
    significance = _KIND_BASE[flow.kind]
    if flow.history:
        significance = max(significance, 0.85)
    if goal & area_words:
        significance += 0.1
    if flow.independent:
        grounding = 1.0
    elif flow.history or flow.linked:
        grounding = 0.8
    elif flow.mechanism:
        grounding = 0.7
    elif flow.kind == "basic":
        grounding = 0.3
    else:
        grounding = 0.5
    if flow.documented:
        oracle = 1.0
    elif flow.independent:
        oracle = 0.7
    elif flow.history or flow.mechanism:
        oracle = 0.6
    else:
        oracle = 0.3
    evidence = {"ready": 1.0, "conditional": 0.5, "gap": 0.0}[flow.state]
    similar = len({fold(p.area).strip() for p in others})
    flow.factors = {
        "significance": min(1.0, significance),
        "information_gain": _gain(prior, flow.area.entity is not None),
        "relational_grounding": grounding,
        "oracle_strength": oracle,
        "evidence": evidence,
        "novelty": 0.5**similar,
    }
    preconditions = len(flow.needs)
    if flow.path == "change" or preconditions == 1:
        flow.effort = "medium"
    if preconditions >= 2 or (flow.path == "change" and preconditions):
        flow.effort = "high"
    value = sum(WEIGHTS[key] * flow.factors[key] for key in WEIGHTS)
    flow.priority = round(100.0 * value * EFFORT_MULTIPLIER[flow.effort], 2)


def _signals(flow: _Flow) -> str:
    names = {
        "significance": "S",
        "information_gain": "G",
        "relational_grounding": "R",
        "oracle_strength": "O",
        "evidence": "E",
        "novelty": "N",
    }
    parts = " ".join(f"{names[k]}={flow.factors[k]:.2f}" for k in WEIGHTS)
    return f"{parts}; effort={flow.effort}; value={flow.priority:.1f}"


def _source_tag(fact: _Fact) -> str:
    return {
        "observed": "seen",
        "document": "doc",
        "operator": "operator",
        "history": "history",
        "inferred": "inferred",
    }.get(fact.source, fact.source)


def _why(flow: _Flow) -> str:
    reasons: list[str] = []
    prior = flow.covered
    if prior and prior.result in {"suspected", "inconclusive"}:
        reasons.append(f"unresolved {prior.result} result here: deepen before moving")
    elif prior and prior.result == "passed" and prior.version != "same":
        reasons.append("covered in another or unknown version")
    elif prior is None or prior.result == "offered":
        reasons.append("not covered yet")
    if flow.documented:
        reasons.append("stated rule")
    if flow.independent:
        reasons.append("independent views to compare")
    if flow.history:
        reasons.append("history names this mechanism")
    if flow.mechanism:
        reasons.append(f"catalog mechanism {flow.mechanism}")
    if flow.path == "read" and flow.kind != "basic":
        reasons.append("reads suffice")
    return clip("; ".join(reasons).capitalize() or "Best remaining value.", 220)


def _expected(flow: _Flow) -> str:
    if flow.documented:
        # The rule itself is in basis; repeating it here would read as a result.
        return "The stated rule in basis holds in every view; where it is silent, ask."
    if flow.independent and flow.kind == "transition":
        return "Current state equals the last recorded step; each step is allowed by the stated workflow (ask if none)."
    if flow.independent:
        return "Representations agree for one record at one time unless a difference is documented."
    if flow.history:
        return clip(
            f"History «{flow.history.text}» names a mechanism, not a requirement: confirm the rule before judging.",
            200,
        )
    return "Unknown: no stated rule. Ask or find it before judging."


def _option(flow: _Flow, in_plan: bool | None, prior_area: str | None) -> AreaOption:
    basis = tuple(
        clip(f"{_source_tag(f)}: {f.text}", 140)
        for f in [
            *flow.facts[:3],
            *(
                [flow.documented]
                if flow.documented and flow.documented not in flow.facts[:3]
                else []
            ),
            *(
                [flow.history]
                if flow.history and flow.history not in flow.facts[:3]
                else []
            ),
        ]
    )[:4]
    views = ", ".join(flow.views)
    flow_text = f"{_LABEL[flow.kind]} in {flow.area.name}" + (
        f" ({views})" if views else ""
    )
    look = (
        _READ_LOOK[flow.kind]
        if flow.path in {"read", "none"}
        else _CHANGE_LOOK[flow.kind]
    )
    return AreaOption(
        area=flow.area.id,
        name=flow.area.name,
        flow=clip(flow_text, 120),
        state=flow.state,
        why=_why(flow),
        consequence=_CONSEQUENCE[flow.kind],
        basis=basis,
        hypothesis=clip(f"{flow.area.name}: {_CLAIM[flow.kind]}.", 200),
        expected=_expected(flow),
        first_look=look,
        would_change=_WOULD_CHANGE[flow.kind],
        needs=clip(" ".join(dict.fromkeys(flow.needs)), 220) if flow.needs else None,
        in_plan=in_plan,
        prior=prior_area is not None and flow.area.id == prior_area,
        signals=_signals(flow),
    )


def _deferral(flow: _Flow | None, area: SurveyArea, reason: str | None) -> AreaDeferral:
    if reason:
        return AreaDeferral(
            area=area.id,
            why=clip(reason, 200),
            revisit="When the operator widens the focus.",
        )
    if flow is None:
        return AreaDeferral(
            area=area.id,
            why="No functional facts yet: only a name.",
            revisit=clip(
                f"After mapping {area.name}: its states, derived values and where its data appears elsewhere.",
                160,
            ),
        )
    prior = flow.covered
    if prior and prior.result in {"passed", "confirmed"} and prior.version == "same":
        what = f" ({clip(prior.what, 80)})" if prior.what else ""
        return AreaDeferral(
            area=area.id,
            why=clip(
                f"Covered: {flow.kind} {prior.result} in this version{what}.", 200
            ),
            revisit="If the version, the rule, the data or the entity changes.",
        )
    if prior and prior.result in {"passed", "confirmed"}:
        return AreaDeferral(
            area=area.id,
            why=clip(
                f"{prior.result.capitalize()} before (version {prior.version}); now {flow.kind}, value {flow.priority:.1f}.",
                200,
            ),
            revisit="If the version is new, or after the options above.",
        )
    if flow.state == "gap":
        return AreaDeferral(
            area=area.id,
            why=clip(f"Not authorized: {' '.join(flow.needs)}", 200),
            revisit="With the operator's explicit authorization.",
        )
    if flow.kind == "basic":
        return AreaDeferral(
            area=area.id,
            why="Its facts name no rule, relation, state or derived value yet; ranked below those that do.",
            revisit="When a fact names one, if they gate another flow, or a failure is reported.",
        )
    return AreaDeferral(
        area=area.id,
        why=clip(f"Lower value now ({flow.kind}, {flow.priority:.1f}).", 200),
        revisit="After the options above, or when new evidence appears.",
    )


def _groups(areas: Sequence[SurveyArea], links: Sequence[SurveyLink]) -> dict[str, str]:
    parent = {a.id: a.id for a in areas}

    def find(key: str) -> str:
        while parent[key] != key:
            key = parent[key]
        return key

    for link in links:
        a, b = link.between
        if a in parent and b in parent and _EQUIVALENT_LINK.search(fold(link.kind)):
            parent[find(b)] = find(a)
    return {a.id: find(a.id) for a in areas}


def survey(
    objective: str,
    areas: Sequence[SurveyArea],
    *,
    links: Sequence[SurveyLink] = (),
    vetoes: Sequence[str] = (),
    excluded_areas: Sequence[str] = (),
    focus: str | None = None,
    limit: int = 3,
    investigations: int | None = None,
    priors: Sequence[Prior] = (),
    canonical: Callable[[str], str] = lambda term: term,
    plan: dict[str, tuple[str, ...]] | None = None,
    intent: str | None = None,
    catalog: Sequence[tuple[str, Sequence[Sequence[str]]]] = (),
    memory_note: str | None = None,
) -> SurveyResult:
    """Rank area flows. ``plan`` maps area names to the saved session's
    operations (authoritative when given); ``catalog`` lists known mechanisms as
    (id, signal groups); ``priors`` carries earlier coverage."""
    notes: list[str] = []
    known_ids = {a.id for a in areas}
    excluded = {fold(x).strip() for x in excluded_areas}
    groups = _groups(areas, links)
    merged = [a for a in areas if groups[a.id] != a.id]
    if merged:
        notes.append(
            clip(
                "Treated as one flow (same record): "
                + ", ".join(f"{a.id}={groups[a.id]}" for a in merged)
                + ". Compare routes only if a difference is observed.",
                200,
            )
        )
    linked = {
        key
        for link in links
        if not _EQUIVALENT_LINK.search(fold(link.kind))
        for key in link.between
        if key in known_ids
    }
    goal = {w for w in fold(objective).split() if len(w) >= 4} - _GOAL_STOP
    if focus is not None and focus not in known_ids:
        notes.append(f"Focus '{clip(focus, 40)}' is not an area id; no focus applied.")
        focus = None
    plan_index = {fold(k).strip(): v for k, v in (plan or {}).items()}
    candidates: list[_Flow] = []
    best_of: dict[str, _Flow | None] = {}
    reasons: dict[str, str] = {}
    all_facts: dict[str, list[_Fact]] = {}
    agent_priors: list[Prior] = list(priors)
    for area in areas:
        facts = _facts(area)
        all_facts[area.id] = facts
        for fact in facts:
            if fact.covered:
                for kind in kinds_of(fact.text) or (None,):
                    agent_priors.append(
                        Prior(
                            area=area.name,
                            kind=kind,
                            result="passed",
                            version=_version(fact.folded),
                            origin="agent",
                            what=fact.text,
                        )
                    )
        for done in area.done:
            for kind in kinds_of(done.what) or (None,):
                agent_priors.append(
                    Prior(
                        area=area.name,
                        kind=kind,
                        result=done.result,
                        version=done.version,
                        entity=area.entity,
                        origin="agent",
                        what=done.what,
                    )
                )
    for area in areas:
        if fold(area.name).strip() in excluded:
            reasons[area.id] = "Excluded by the operator."
            best_of[area.id] = None
            continue
        if focus is not None and groups[area.id] != groups[focus]:
            reasons[area.id] = "Outside the operator's focus."
            best_of[area.id] = None
            continue
        flows = _flows(area, groups[area.id], all_facts[area.id], area.id in linked)
        saved = plan_index.get(fold(area.name).strip())
        # The saved plan is the ceiling; vetoes still narrow it, never widen it.
        operations = effective_operations(
            saved if saved is not None else area.allowed, vetoes, canonical, notes
        )
        for flow in flows:
            flow.area_facts = all_facts[area.id]
            text = " ".join(f.folded for f in flow.facts)
            for rule_id, groups_ in catalog:
                if groups_ and all(hits(text, g) for g in groups_):
                    flow.mechanism = rule_id
                    break
            _assess(flow, operations, agent_priors, goal)
            candidates.append(flow)
        best_of[area.id] = max(flows, key=lambda f: f.priority) if flows else None
    viable = sorted(
        (f for f in candidates if f.state != "gap"),
        key=lambda f: (-f.priority, f.area.id, f.kind),
    )
    gaps = sorted(
        (f for f in candidates if f.state == "gap"),
        key=lambda f: (-f.priority, f.area.id, f.kind),
    )
    if investigations is not None:
        limit = max(1, min(limit, investigations))
    chosen: list[_Flow] = []
    used: set[tuple[str, str]] = set()
    # A basic record check is never padding: it is shown only when nothing
    # more informative is viable, and then once, next to the question.
    if any(f.kind != "basic" for f in viable):
        viable = [f for f in viable if f.kind != "basic"]
    else:
        limit = min(limit, 1)
    for strict in (True, False):
        for flow in viable:
            if len(chosen) >= limit:
                break
            key = (flow.group, flow.kind)
            if key in used:
                continue
            if strict and (
                any(c.group == flow.group for c in chosen)
                or any(c.kind == flow.kind for c in chosen)
            ):
                continue
            chosen.append(flow)
            used.add(key)
    if not chosen:
        chosen = gaps[:limit]
    in_plan_known = plan is not None
    options = tuple(
        _option(
            f,
            (fold(f.area.name).strip() in plan_index) if in_plan_known else None,
            intent,
        )
        for f in chosen
    )
    if in_plan_known and options and options[0].in_plan is False:
        inside = next((o for o in options if o.in_plan), None)
        notes.append(
            clip(
                f"Best next area {options[0].name} is outside the saved plan; this session "
                "cannot be widened. Ask the operator and open a separate session for it"
                + (f", or continue with {inside.name}." if inside else "."),
                220,
            )
        )
    if intent is not None:
        position = next((i for i, o in enumerate(options, 1) if o.area == intent), None)
        notes.append(
            f"Your prior choice {clip(intent, 40)} ranks {position}."
            if position
            else f"Your prior choice {clip(intent, 40)} is not among the options; see deferred."
        )
    shown = {o.area for o in options}
    deferred: list[AreaDeferral] = []
    for area in areas:
        if area.id in shown or len(deferred) >= 8:
            continue
        if groups[area.id] != area.id and groups[area.id] in shown:
            deferred.append(
                AreaDeferral(
                    area=area.id,
                    why=f"Same record as {groups[area.id]}: one flow.",
                    revisit="If the routes show different fields or rules.",
                )
            )
            continue
        deferred.append(_deferral(best_of.get(area.id), area, reasons.get(area.id)))
    question = None
    informative = [f for f in candidates if f.kind != "basic"]
    if not informative:
        first = next((a for a in areas if focus is None or a.id == focus), areas[0])
        question = clip(
            f"For {first.name}: which states, calculated values or other views of the same "
            "data exist, and is there a documented rule?",
            200,
        )
    elif all(o.state != "ready" for o in options):
        needs = next((o.needs for o in options if o.needs), None)
        if needs:
            question = clip(f"Before starting: {needs}", 200)
    if memory_note:
        notes.append(memory_note)
    return SurveyResult(
        options=options,
        deferred=tuple(deferred),
        question=question,
        notes=tuple(dict.fromkeys(notes))[:5],
        grants=GRANTS,
    )
