"""Word-level reading of session observations, in English and Brazilian Portuguese.

The planner compares what an agent wrote down with the catalog's English text.
This module turns a reading into comparable word stems, maps a closed list of
functional Portuguese terms onto the catalog's English concepts, and judges in
which clauses a reading affirms or denies something. It never rewrites stored
evidence: the expansions exist only inside the comparison.

Coverage is deliberately small and functional. Words that change meaning with
context (``cancelar`` an edit versus a purchase, for instance) map only to the
neutral operation word, never to a domain concept.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from .applicability import GENERIC_TOKENS


def fold(text: str) -> str:
    """Lowercase, accent-free text (``Formulário`` -> ``formulario``)."""
    value = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return value.casefold()


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", fold(text))


def stem(word: str) -> str:
    """A crude, deterministic stem: saved, saving and save meet at "sav"."""
    for suffix in ("ings", "ing", "ied", "ies", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if word.endswith("e") and len(word) > 3:
        word = word[:-1]
    return word[:5]


# Frequent words that say nothing about a mechanism (English and Portuguese).
PLAIN_STEMS = frozenset(
    stem(word)
    for word in [
        "click",
        "lets",
        "several",
        "various",
        "many",
        "open",
        "about",
        "after",
        "again",
        "also",
        "another",
        "before",
        "being",
        "both",
        "each",
        "every",
        "from",
        "have",
        "into",
        "just",
        "more",
        "most",
        "next",
        "only",
        "other",
        "over",
        "same",
        "shows",
        "side",
        "some",
        "such",
        "than",
        "that",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "under",
        "very",
        "when",
        "where",
        "which",
        "while",
        "with",
        "without",
        "would",
        "your",
        "antes",
        "apos",
        "cada",
        "como",
        "depois",
        "entre",
        "essa",
        "esse",
        "esta",
        "este",
        "isso",
        "mais",
        "mesma",
        "mesmo",
        "para",
        "pelo",
        "pela",
        "quando",
        "sobre",
        "tambem",
        "outra",
        "outro",
        "abre",
        "abrir",
        "clicar",
        "clique",
        "mostra",
        "mostrar",
        "exibe",
        "exibir",
        "apresenta",
        "apresentar",
        "possui",
        "possuir",
        "existe",
        "existir",
        "tela",
        "pagina",
        "sistema",
        "aplicacao",
        "usuario",
        "item",
        "itens",
    ]
)

# Portuguese term -> catalog concepts in English. A key is matched on the
# accent-folded word or, when it ends with "*", on its prefix. Only terms that
# name a functional concept are listed; generic verbs are not.
_PT_CONCEPTS: dict[str, str] = {
    # records, collections, structure
    "registro*": "record",
    "cadastro*": "record",
    "linha*": "row line",
    "coluna*": "column",
    "colecao": "collection",
    "colecoes": "collection",
    "lista*": "list",
    "listagem*": "list",
    "tabela*": "table",
    "formulario*": "form",
    "dialogo*": "dialog",
    "janela*": "dialog window",
    "modal": "modal dialog",
    "modais": "dialog",
    "aba": "tab",
    "abas": "tab",
    "painel*": "panel",
    "categoria*": "category",
    "etiqueta*": "tag label",
    "rotulo*": "label",
    "pai": "parent",
    "mae": "parent",
    "filho*": "child",
    "filha*": "child",
    "subtarefa*": "child subtask",
    "hierarquia*": "hierarchy parent child",
    "dependente*": "dependent",
    "vinculo*": "link",
    "vinculad*": "linked",
    "relacionamento*": "relationship",
    "intermediari*": "middle",
    "meio": "middle",
    "posicao*": "position",
    "ordem": "order",
    "restante*": "remaining",
    "identificacao*": "identity",
    "identificador*": "identity",
    "independente*": "independent",
    # changes and operations
    "remov*": "remove",
    "excluir": "delete",
    "excluid*": "delete",
    "exclusao": "delete",
    "exclusoes": "delete",
    "excluiu": "delete",
    "apag*": "delete",
    "duplic*": "duplicate",
    "copiar": "copy",
    "copiado": "copy",
    "copiada": "copy",
    "copiados": "copy",
    "copia": "copy",
    "copias": "copy",
    "copiou": "copy",
    "clon*": "clone",
    "editar": "edit",
    "editado": "edit",
    "editada": "edit",
    "editados": "edit",
    "editadas": "edit",
    "edicao": "edit",
    "edicoes": "edit",
    "editei": "edit",
    "editou": "edit",
    "editavel": "edit",
    "altera*": "change edit",
    "alterou": "change edit",
    "modific*": "change",
    "atualiz*": "update",
    "salv*": "save",
    "grav*": "save",
    "reabr*": "reopen",
    "reaberto*": "reopen",
    "reabertura*": "reopen",
    "restaur*": "restore",
    "encerr*": "close closed",
    "fechad*": "closed",
    "fechar": "close",
    "arquivad*": "archive",
    "arquivar": "archive",
    "arquivamento": "archive",
    "arquivo": "file",
    "arquivos": "file",
    "cancel*": "cancel",
    "descart*": "discard",
    "desfaz*": "undo",
    "reverte*": "revert",
    "mover": "move",
    "movid*": "move",
    "desloc*": "shift",
    "reorden*": "reorder",
    "importar": "import",
    "importacao": "import",
    "importad*": "import",
    "exportar": "export",
    "exportacao": "export",
    "exportad*": "export",
    "aplic*": "apply",
    "ativo": "active enable",
    "ativa": "active enable",
    "ativos": "active enable",
    "ativas": "active enable",
    "ativar": "active enable",
    "ativado": "active enable",
    "ativada": "active enable",
    "habilit*": "enable",
    "desativ*": "disable",
    "desabilit*": "disable",
    "aprov*": "approve approval",
    "reaprov*": "approve approval",
    "rejeit*": "reject",
    "reprov*": "reject",
    "revisao": "review revision",
    "revisoes": "review revision",
    "revisar": "review",
    "revisad*": "review",
    "revisor*": "reviewer",
    "publicar": "publish",
    "publicad*": "publish",
    "publicacao": "publish",
    "agendar": "schedule",
    "agendad*": "schedule",
    "agendament*": "schedule",
    "recorr*": "recurring",
    "repetir": "repeat",
    "repetido": "repeat",
    "repetida": "repeat",
    "repetidos": "repeat",
    "repetidas": "repeat",
    "repeticao": "repeat",
    "repete": "repeat",
    "lote*": "bulk",
    "massa": "bulk",
    "selecion*": "select",
    "selecao": "selection",
    "filtr*": "filter",
    "busca*": "search",
    "pesquis*": "search",
    "orden*": "sort order",
    "pagina": "page",
    "paginas": "page",
    "paginacao": "page",
    "navega*": "navigate",
    "volt*": "back return",
    "retorn*": "return",
    # state, versions, drafts
    "rascunho*": "draft",
    "pendente*": "pending",
    "versao": "version",
    "versoes": "version",
    "versionad*": "version",
    "historico*": "history",
    "auditoria*": "audit",
    "estado*": "state",
    "situacao*": "status",
    "anterior*": "previous",
    "antig*": "older",
    "obsoleto": "stale",
    "obsoleta": "stale",
    "desatualiz*": "stale",
    "automatic*": "automatic",
    "autosalv*": "autosave",
    "autosave*": "autosave",
    "concorr*": "concurrent",
    "simultane*": "concurrent",
    "sobrescrev*": "overwrite",
    "sobrepo*": "overwrite",
    "perd*": "lose lost",
    "mantem": "keep retain",
    "mantid*": "retain",
    "preserv*": "preserve",
    "herd*": "inherit",
    "padrao": "default",
    "manualmente": "manual",
    "substituir": "replace override",
    "substitui": "replace override",
    "substituiu": "replace override",
    "substituido": "replace override",
    "substituida": "replace override",
    "substituicao": "replace override",
    "sobrescrit*": "override",
    "recalcul*": "recalculate",
    "calcul*": "calculate",
    "deriv*": "derived",
    # values, counts, money, time
    "contador*": "count",
    "contage*": "count",
    "quantidade*": "quantity count",
    "soma*": "total sum",
    "faceta*": "facet",
    "valor*": "value",
    "campo*": "field",
    "itens": "item",
    "preco": "price",
    "precos": "price",
    "segundo": "second",
    "lateral": "sidebar",
    "laterais": "sidebar",
    "compartilh*": "share shared",
    "segunda": "second",
    "unitari*": "unit",
    "unidade*": "unit",
    "faixa*": "tier range",
    "desconto*": "discount",
    "cupom": "discount coupon",
    "reembols*": "refund",
    "estorn*": "refund reversal",
    "pagament*": "payment",
    "pago": "paid",
    "paga": "paid",
    "pedido*": "order",
    "carrinho*": "cart",
    "imposto*": "tax",
    "moeda*": "currency",
    "arredond*": "round",
    "decimal*": "decimal",
    "datas": "date",
    "hora*": "time hour",
    "horario*": "time",
    "fuso*": "zone time",
    "dia": "day",
    "dias": "day",
    "hoje": "today",
    "calendario*": "calendar",
    "prazo*": "deadline",
    "vencimento*": "due",
    "mensal*": "monthly",
    "semanal*": "weekly",
    # language and locale
    "traducao": "translation locale",
    "traducoes": "translation locale",
    "traduzid*": "translation locale",
    "idioma*": "language locale",
    "portugues": "language locale",
    # English language names: the catalog says "language", a reading names one.
    "english": "language locale",
    "portuguese": "language locale",
    "spanish": "language locale",
    "french": "language locale",
    "german": "language locale",
    "espanhol": "language locale",
    "frances": "language locale",
    "alemao": "language locale",
    "ingles": "language locale",
    "localiz*": "locale",
    # access and configuration
    "configuracao": "configuration",
    "configuracoes": "configuration",
    "configur*": "configure",
    "permissao": "permission",
    "permissoes": "permission",
    "perfil": "role profile",
    "papel": "role",
    "acesso*": "access",
    "proprietari*": "owner",
    "dono*": "owner",
    "senha*": "password secret",
    "segredo*": "secret",
    "notifica*": "notification",
    "relatorio*": "report",
    "agrupa*": "group",
    "grafico*": "chart",
    "indicador*": "indicator",
    "visualiz*": "view",
    "visivel": "visible",
    "ocult*": "hidden",
    "escond*": "hidden",
    "confirma*": "confirm confirmation",
    "erro*": "error",
    "falha*": "failure fail",
    "sucesso*": "success",
    "mensage*": "message",
    "aviso*": "warning",
    "escolh*": "select choose",
    "opcao": "option",
    "opcoes": "option",
    "obrigatori*": "required",
    "invalid*": "invalid",
    "limite*": "limit boundary",
    "maximo*": "maximum",
    "minimo*": "minimum",
    "vazio*": "empty",
    "nulo*": "null",
    "esc": "escape",
}

_EXACT: dict[str, tuple[str, ...]] = {}
_PREFIX: list[tuple[str, tuple[str, ...]]] = []
for _key, _value in _PT_CONCEPTS.items():
    _target = tuple(_value.split())
    if _key.endswith("*"):
        _PREFIX.append((_key[:-1], _target))
    else:
        _EXACT[_key] = _target
_PREFIX.sort(key=lambda item: -len(item[0]))


def concepts(word: str) -> tuple[str, ...]:
    """English catalog words for one accent-folded Portuguese word, if listed."""
    if word in _EXACT:
        return _EXACT[word]
    for prefix, target in _PREFIX:
        if word.startswith(prefix) and len(word) >= max(3, len(prefix)):
            return target
    return ()


def expand(text: str) -> str:
    """English concept words for the Portuguese terms in ``text``, space joined.

    Used only to widen retrieval and comparison; the reading itself is kept.
    """
    found: dict[str, None] = {}
    for word in words(text):
        for item in concepts(word):
            found.setdefault(item, None)
    return " ".join(found)


# Inflections of generic words ("changed", "values") are as generic as the word.
_GENERIC_STEMS = frozenset(stem(word) for word in GENERIC_TOKENS)


def stems(
    text: str, ignored: Iterable[str] = (), *, bilingual: bool = True
) -> frozenset[str]:
    """Distinctive word stems of ``text``, with Portuguese concepts added."""
    skip = frozenset(ignored)
    found = words(text)
    raw = [word for word in found if len(word) >= 4]
    if bilingual:
        # A listed Portuguese word is read only through its concepts: its own
        # crude stem can be a false friend ("lateral" -> "later"). Concepts are
        # curated catalog words, so a short one such as "row" (from "linhas")
        # counts as it does when an English reading says "rows".
        mapped = {word: concepts(word) for word in found}
        raw = [word for word in raw if not mapped[word]]
        raw += [item for word in found for item in mapped[word]]
    return frozenset(
        value
        for word in raw
        if word not in GENERIC_TOKENS
        and (value := stem(word)) not in skip
        and value not in PLAIN_STEMS
        and value not in _GENERIC_STEMS
    )


# Clause analysis for capability evidence.
_CLAUSE_BREAK = re.compile(
    r"[.;:!?]|,|\b(?:but|however|although|though|yet|whereas|while|mas|porem|"
    r"contudo|entretanto|todavia|embora|enquanto)\b"
)
_CONTRACTED = re.compile(
    r"n['\u2019]t\b|\b(?:isnt|arent|wasnt|werent|dont|doesnt|didnt|cant|wont|"
    r"hasnt|havent|hadnt|couldnt|shouldnt|wouldnt)\b"
)
# Words that deny, withhold or doubt what the clause names.
_DENIALS = frozenset(
    [
        "no",
        "not",
        "never",
        "none",
        "nothing",
        "neither",
        "nor",
        "cannot",
        "without",
        "unavailable",
        "disabled",
        "absent",
        "missing",
        "hidden",
        "lacks",
        "lack",
        "removed",
        "removida",
        "removido",
        "nao",
        "nem",
        "nunca",
        "nenhum",
        "nenhuma",
        "nada",
        "sem",
        "jamais",
        "indisponivel",
        "indisponiveis",
        "desabilitado",
        "desabilitada",
        "desabilitados",
        "desativado",
        "desativada",
        "ausente",
        "ausentes",
        "inexistente",
        "oculto",
        "oculta",
    ]
)
_DOUBTS = frozenset(
    [
        "maybe",
        "perhaps",
        "possibly",
        "might",
        "may",
        "unclear",
        "unknown",
        "unconfirmed",
        "whether",
        "talvez",
        "possivelmente",
        "provavelmente",
        "eventualmente",
        "incerto",
        "desconhecido",
        "duvida",
    ]
)


def clauses(text: str) -> list[str]:
    """Accent-folded clauses split at punctuation and contrastive conjunctions."""
    return [part.strip() for part in _CLAUSE_BREAK.split(fold(text)) if part.strip()]


def clause_affirms(clause: str) -> bool:
    """False when the clause denies, withholds or doubts what it names."""
    if _CONTRACTED.search(clause):
        return False
    tokens = set(re.findall(r"[a-z0-9]+", clause))
    denials = tokens & _DENIALS
    if denials == {"no"} and tokens & _PORTUGUESE_MARKERS:
        # Portuguese "no" is "in the" ("no painel"), not a denial.
        denials = set()
    return not (denials or tokens & _DOUBTS)


# Function words that mark a clause as Portuguese.
_PORTUGUESE_MARKERS = frozenset(
    [
        "o",
        "os",
        "as",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "em",
        "na",
        "nas",
        "nos",
        "por",
        "que",
        "um",
        "uma",
        "com",
        "para",
        "pelo",
        "pela",
        "mostra",
        "tem",
        "e",
    ]
)


def affirmed_stems(text: str) -> frozenset[str]:
    """Stems that appear in at least one affirmative clause of ``text``."""
    found: set[str] = set()
    for clause in clauses(text):
        if clause_affirms(clause):
            found |= stems(clause)
    return frozenset(found)


def names_capability(capability: str, text: str) -> bool:
    """True when one affirmative clause names every word of the capability.

    Words shorter than four letters are ignored; negative capabilities
    (``non_...``, ``no_...``, ``un...``) are never inferred from text.
    """
    if capability.startswith(("non_", "no_", "un")):
        return False
    wanted = {stem(word) for word in capability.split("_") if len(word) >= 4}
    if not wanted:
        return False
    return any(
        clause_affirms(clause) and wanted <= stems(clause) for clause in clauses(text)
    )
