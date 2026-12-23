"""Deterministic domain understanding from session records.

The catalog's ``knowledge/domains`` files describe reusable functional
knowledge: what a kind of application is for, which capabilities deliver its
value, and which rules, dependencies, invariants and states commonly fail.
This module only *reads* that knowledge against the session's own words:

* ``classify`` lists domains the agent declared or that the session text
  signals (two or more distinct signals). Unknown declared domains are kept
  and reported; they never cause a rejection. ``universal`` always applies.
* ``groundings`` pairs a domain rule with saved observations that mention the
  capability (and the rule's own signals when it has them). A rule with no
  such observation produces no hypothesis: nothing is invented.
* ``brief`` summarizes purpose, capabilities seen, open questions and
  capabilities still to discover, separating observed facts from unknowns.

No model calls, no network, no randomness.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal

from .evidence_quality import Quality, assess, is_empty, number, stability
from .knowledge.models import Domain, DomainCapability, DomainRule
from .reading_terms import clause_affirms, clauses
from .restrictions import lexicon, operation_terms, words

DECLARED_PREFIX = "Declared domains:"
MIN_SIGNALS = 2
MAX_ACTIVE = 7
CHANGE_OPERATIONS = frozenset(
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
        "retry",
        "synchronize",
        "apply",
        "assign",
        "configure",
        "edit_draft",
    }
)
_USABLE = frozenset({"observed", "stated_requirement", "inferred"})


def fold(text: object) -> str:
    """Lowercase, accent-free, punctuation-free text padded with spaces."""
    value = str(text or "")
    # The same signals are folded for every fact; long texts are not kept in memory.
    return _short_fold(value) if len(value) <= 200 else _fold(value)


def _fold(text: str) -> str:
    value = unicodedata.normalize("NFKD", text).encode("ascii", "ignore")
    words = re.sub(r"[^a-z0-9]+", " ", value.decode().casefold()).split()
    return " " + " ".join(words) + " "


_short_fold = lru_cache(maxsize=4096)(_fold)


def hits(folded: str, signals: Iterable[str]) -> tuple[str, ...]:
    """Signals present in folded text as whole words (simple plurals included)."""
    found: list[str] = []
    for signal in signals:
        phrase = fold(signal).strip()
        if phrase and any(
            f" {form} " in folded for form in (phrase, phrase + "s", phrase + "es")
        ):
            found.append(signal)
    return tuple(dict.fromkeys(found))


@dataclass(frozen=True)
class Evidence:
    """One reason for a label: ``kind`` is entity, capability, relation or term.

    ``records`` are the observation ids that show it; empty means the text that
    framed the session (charter, context) and nothing observed.
    """

    kind: str
    label: str
    records: tuple[str, ...] = ()
    phrases: tuple[str, ...] = ()


@dataclass(frozen=True)
class DomainMatch:
    domain: Domain
    origin: Literal["declared", "inferred", "composed", "universal"]
    signals: tuple[str, ...]
    confidence: str = ""
    evidence: tuple[Evidence, ...] = ()
    ambiguous_with: tuple[str, ...] = ()

    def label(self) -> str:
        if self.origin == "universal":
            return self.domain.id
        shown = ", ".join(self.signals[:3])
        kind = (
            f"{self.origin}\u00b7{self.confidence}" if self.confidence else self.origin
        )
        tail = f" ~{'/'.join(self.ambiguous_with[:2])}" if self.ambiguous_with else ""
        return f"{self.domain.id} ({kind}{': ' + shown if shown else ''}{tail})"

    @property
    def active(self) -> bool:
        return self.origin != "universal"


def declared_in(texts: Iterable[str]) -> tuple[str, ...]:
    """Domains declared by the agent ("Declared domains: a, b."); the latest wins."""
    latest: tuple[str, ...] = ()
    for text in texts:
        text = str(text)
        at = text.rfind(DECLARED_PREFIX)
        if at < 0:
            continue
        names = text[at + len(DECLARED_PREFIX) :].split(".")[0]
        latest = tuple(item.strip() for item in names.split(",") if item.strip())
    return latest


def concepts(signals: Iterable[str]) -> tuple[str, ...]:
    """Distinct concepts among matched signals: 'order' and 'orders' count once."""
    kept: list[str] = []
    for signal in signals:
        word = fold(signal).strip()
        if not any(
            word in {other, other + "s", other + "es"}
            or other in {word, word + "s", word + "es"}
            for other in (fold(item).strip() for item in kept)
        ):
            kept.append(signal)
    return tuple(kept)


def _key(value: str) -> str:
    return fold(value).strip().replace(" ", "_")


def resolve_domain(name: str, domains: tuple[Domain, ...]) -> Domain | None:
    key = _key(name)
    for domain in domains:
        if key in {domain.id, _key(domain.label), *domain.aliases}:
            return domain
    return None


def classify(
    texts: Iterable[str],
    declared: tuple[str, ...],
    domains: tuple[Domain, ...],
) -> tuple[tuple[DomainMatch, ...], tuple[str, ...]]:
    """Active domains (declared first, then inferred) and unknown declared names."""
    folded = fold(" ".join(texts))
    active: list[DomainMatch] = []
    unknown: list[str] = []
    for name in declared:
        found = resolve_domain(name, domains)
        if found is None:
            unknown.append(name)
        elif found.id != "universal" and all(
            item.domain.id != found.id for item in active
        ):
            active.append(
                DomainMatch(found, "declared", concepts(hits(folded, found.signals)))
            )
    inferred = sorted(
        (
            (len(signals), domain.id, DomainMatch(domain, "inferred", signals))
            for domain in domains
            if domain.id != "universal"
            and domain.status == "active"
            and all(item.domain.id != domain.id for item in active)
            and len(signals := concepts(hits(folded, domain.signals))) >= MIN_SIGNALS
        ),
        key=lambda row: (-row[0], row[1]),
    )
    active.extend(row[2] for row in inferred[:3])
    # Overlapping domains: an active domain pulls in the shared domains it names
    # (a tracker also runs workflows, a SaaS also has tenants), at most once each.
    for match in tuple(active):
        for name in match.domain.includes:
            shared = resolve_domain(name, domains)
            if (
                shared is not None
                and shared.status == "active"
                and shared.id != "universal"
                and len(active) < MAX_ACTIVE
                and all(item.domain.id != shared.id for item in active)
            ):
                active.append(DomainMatch(shared, "composed", (match.domain.id,)))
    universal = next((d for d in domains if d.id == "universal"), None)
    if universal is not None:
        active.append(DomainMatch(universal, "universal", ()))
    return tuple(active), tuple(dict.fromkeys(unknown))


def observation_text(record: Any) -> str:
    item = record.observation
    parts = (
        item.subject,
        item.detail,
        item.value if isinstance(item.value, str) else None,
        item.state,
        item.entity_id,
        item.attribute,
        item.component,
        item.operation,
        item.condition,
    )
    return " ".join(str(part) for part in parts if part)


# A date control is itself about dates. Generic names (form, table, update) say
# where a fact was read, not what it shows.
_TELLING_COMPONENTS = frozenset({"date_picker"})
_DATE = re.compile(r"(?<![\d/.-])\d{1,4}([/.-])\d{1,2}(?:\1\d{1,4})?(?![\d/.-])")


def reading_text(record: Any) -> str:
    """The reading's own words once: a long text is stored whole in `detail`,
    with its shortened beginning repeated in `subject`."""
    subject, detail = record.observation.subject, record.observation.detail
    if detail and " ".join(detail.split()).startswith(
        " ".join(subject.split()).rstrip("….").rstrip()
    ):
        return str(detail)
    return f"{subject} {detail or ''}".strip()


def evidence_text(record: Any) -> str:
    """What a reading says, without the component and operation it was filed under."""
    item = record.observation
    parts = (
        reading_text(record),
        item.value if isinstance(item.value, str) else None,
        item.state,
        item.entity_id,
        item.attribute,
        item.condition,
        item.component if item.component in _TELLING_COMPONENTS else None,
    )
    return " ".join(str(part) for part in parts if part)


def dates_agree(records: Iterable[Any]) -> bool:
    """The readings already compare dates (two or more) and all are the same."""
    dates: list[str] = []
    for record in records:
        own = [found.group() for found in _DATE.finditer(reading_text(record))]
        # A value that restates a date of the same reading is not a second date.
        value = str(record.observation.value or "")
        restated = [found.group() for found in _DATE.finditer(value)]
        dates += own + [date for date in restated if date not in own]
    return len(dates) > 1 and len(set(dates)) == 1


def _anchored(record: Any) -> bool:
    item = record.observation
    return bool(
        item.target
        and item.component
        and item.operation
        and item.provenance in _USABLE
        and item.capability_status not in {"absent", "out_of_scope"}
    )


def _triple(record: Any) -> tuple[str, str, str, str]:
    item = record.observation
    return (
        item.target or "",
        _key(item.component or ""),
        _key(item.operation or ""),
        _key(item.condition or ""),
    )


_MUTATING = re.compile(
    r"\b(change|changes|changing|remove|removing|delete|adding|create|creating|"
    r"add(?= (?:a|an|the|new|another|one|more|to|it|them)\b)|"
    r"edit|editing|update|updating|apply|applying|assign|reassign|cancel|refund|"
    r"submit|save|configure|set|enable|disable|import|rename|move|book|reply|reopen|"
    r"close|merge|escalate|revoke|grant|lock|unlock|reset|pay|charge|retry|restore|"
    r"reboot|restart|toggle|send|approve|reject|post|void|transfer|"
    r"reorder|reorders|reordering|enter|trigger|attempt|drag|upload|insert|replace|"
    r"prepare|place|checkout|generate traffic)\b",
    re.IGNORECASE,
)


def mutates(step: str) -> bool:
    """Whether a procedure step or variation asks for a change to data or state."""
    return bool(_MUTATING.search(step))


# Operations whose absence from the authorized set removes the steps that name them.
# Change verbs (create, update, submit) keep their own read-only handling, and
# "remove" is ambiguous (filters, items) so only an explicit veto acts on it.
_GATED = frozenset(
    {"import", "export", "send", "approve", "reject", "restore", "cancel"}
)
_AMBIGUOUS = frozenset({"remove", "removing", "removal", "remover", "remova"})
_BRANCH = re.compile(r"\s*[;,]?\s*\b(?:otherwise|else)\b[\s,]*", re.IGNORECASE)


def veto_terms(keys: Iterable[str]) -> frozenset[str]:
    """Vetoed operation keys plus the canonical operations their words name."""
    found: set[str] = set()
    for key in keys:
        found.add(key.casefold().strip())
        found |= operation_terms(key)
    return frozenset(found)


def _named(
    text: str, vetoed: frozenset[str], allowed: frozenset[str] | None
) -> set[str]:
    """Operations a text asks for that the session does not authorize."""
    found: set[str] = set()
    for word in words(text):
        term = lexicon(word)
        if term is None:
            continue
        if (
            term in vetoed
            or word in vetoed
            or (
                allowed is not None
                and term in _GATED
                and term not in allowed
                and word not in _AMBIGUOUS
            )
        ):
            found.add(term)
    return found


def authorized_text(
    text: str, vetoed: frozenset[str], allowed: frozenset[str] | None
) -> str | None:
    """The text without any branch that needs a vetoed or unauthorized operation.

    A conditional step keeps its alternative ("... otherwise inspect the file"),
    an enumeration loses only the unauthorized item, and anything else that still
    names the operation is dropped (``None``). Nothing is ever added or widened.
    """
    if not _named(text, vetoed, allowed):
        return text
    branch = _BRANCH.search(text)
    if branch is not None:
        tail = text[branch.end() :].strip()
        if tail and not _named(tail, vetoed, allowed):
            return tail[0].upper() + tail[1:]
    trimmed = text
    for term in _named(text, vetoed, allowed):
        for word in {w for w in words(text) if lexicon(w) == term}:
            trimmed = re.sub(
                rf",\s*{re.escape(word)}\w*(?=\s*[,)])",
                "",
                trimmed,
                flags=re.IGNORECASE,
            )
    return trimmed if not _named(trimmed, vetoed, allowed) else None


def read_only_surface(records: tuple[Any, ...]) -> bool:
    """The cited surface performs no change operation."""
    return all(_triple(record)[2] not in CHANGE_OPERATIONS for record in records)


ORDER_WORDS = (
    "ordering",
    "displayed order",
    "rule order",
    "order of",
    "sort order",
    "priority",
    "precedence",
    "position",
    "rank",
    "ranked",
    "sequence",
    "first match",
    "sorted",
    "ordem das",
    "prioridade",
    "precedencia",
    "posicao",
)
REFERENCE_WORDS = (
    "reference",
    "references",
    "referenced",
    "refers",
    "linked",
    "link",
    "member",
    "members",
    "belongs",
    "assigned",
    "used by",
    "uses",
    "depends",
    "parent",
    "child",
    "vinculo",
    "vinculado",
    "membro",
    "referencia",
    "utilizacao",
    "usada em",
    "usado em",
    "vinculada",
    "pai",
    "filho",
)
SUMMARY_WORDS = (
    "total",
    "count",
    "counter",
    "badge",
    "summary",
    "sum",
    "subtotal",
    "contador",
    "soma",
    "resumo",
)
LISTING_WORDS = (
    "rows",
    "items",
    "records",
    "entries",
    "list",
    "lists",
    "tasks",
    "linhas",
)

_SUMMARY = re.compile(
    r"\b(?:total|count|counter|subtotal|badge|sum|soma|contador)\b\D{0,16}\d"
    r"|\b\d+ (?:items|rows|records|policies|tasks|entries|results|lists|linhas)\b"
)

# "no priority is visible" says the opposite of an ordering trait.
_NO_ORDER = re.compile(
    r"\b(?:no|without|not|nao|sem)\b(?: \w+){0,2} (?:priority|ordering|order|precedence|sequence|prioridade|ordem)\b"
)

_AMOUNT = re.compile(
    r"\b\d+(?:\.\d+)? ?(?:usd|eur|brl|gbp|percent)\b|\b(?:usd|eur|brl|gbp) \d"
)

NEEDS = {
    "ordering": "Observe how this surface decides precedence (first match, priority number or displayed order); without that, a shadowing or ordering check does not apply.",
    "summary_value": "Record the count or total this surface shows, with its filters.",
    "multiple_records": "Observe at least two existing records here; an empty or single-record view cannot show this.",
    "reference": "Observe which other surface or catalog this value refers to.",
    "state_values": "Record the state shown and the states the application documents.",
    "quantity": "Record the number or amount shown.",
    "identity": "Name the record (entity) the reading is about.",
    "settled": "A reading is still in flight (pending, processing or syncing): record the documented completion time or longest delay and read again after it before calling a difference a defect.",
}
BLOCKED = {
    "conflict_refused": "the application already refuses the conflicting value",
    "empty_collection": "the collection shows no record, so there is nothing to compare",
    "unsettled_read": "the only reading was taken while the view was loading",
}


IN_FLIGHT_WORDS = (
    "pending",
    "processing",
    "in progress",
    "queued",
    "syncing",
    "synchronizing",
    "scheduled",
    "running",
    "updating",
    "provisioning",
    "maintenance",
    "retrying",
    "waiting",
    "backlog",
    "pendente",
    "processando",
    "em andamento",
    "aguardando",
    "em manutencao",
)
# A wait is over only when the text says so, or when a stated duration is longer than a
# documented limit. A duration alone ("after 2 minutes") proves nothing: the window may be
# ten minutes, or unknown. Negated statements ("not overdue") prove nothing either.
_NEGATORS = r"(?:no longer|not|never|nao|nunca|sem|deixou de|nothing|none|yet|isn t|hasn t|wasn t|no)"
_EXPIRED = re.compile(
    r"\b(?:timed out|timeout reached|overdue|"
    r"(?:deadline|window|sla|timeout) (?:has |have )?(?:passed|elapsed|expired|missed|exceeded|breached|closed)|"
    r"(?:exceeded|past|beyond) (?:the |its )?(?:documented |expected |allowed |maximum |max )?"
    r"(?:delay|window|deadline|sla|timeout|limit)|"
    r"prazo (?:ja )?(?:vencido|expirado|excedido|estourado|esgotado|expirou|venceu|passou)|"
    r"(?:excedeu|estourou|passou d[oa]|alem d[oa]) (?:o |a )?prazo)\b"
)
_NEGATED = re.compile(rf"\b{_NEGATORS}\b(?: \w+){{0,2}} $")
_UNIT = (
    r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|h|days?|"
    r"segundos?|minutos?|horas?|dias?)"
)
_ONE = rf"(\d+(?:\.\d+)?) ?({_UNIT})\b"
_DURATION = re.compile(rf"\b{_ONE}(?:(?: and | e |,? )?{_ONE})*")
_PART = re.compile(_ONE)
_SECONDS = {
    "s": 1, "sec": 1, "second": 1, "segundo": 1, "min": 60, "minute": 60, "minuto": 60,
    "h": 3600, "hr": 3600, "hour": 3600, "hora": 3600, "day": 86400, "dia": 86400,
}  # fmt: skip
_LIMIT_CONTEXT = re.compile(
    r"(documented|expected|allowed|sla|up to|within|at most|maximum|max|typically|"
    r"limit|prazo|previsto|documentado|esperado|ate|no maximo|dentro de)\b"
)
_AGE_CONTEXT = re.compile(r"\b(after|for|since|ago|ha|apos|depois de|por|elapsed)\b")
_DECIMAL = re.compile(r"(\d)[.,](\d)")


def norm(text: object) -> str:
    """Like `fold`, but a decimal separator stays: `0,5 horas` is half an hour."""
    return fold(_DECIMAL.sub(r"\1decimalpoint\2", str(text or ""))).replace(
        "decimalpoint", "."
    )


def _seconds(match: re.Match[str]) -> float:
    """Total of one duration, so `1 hour 30 minutes` is ninety minutes, not one hour."""
    total = 0.0
    for part in _PART.finditer(match.group(0)):
        unit = part.group(2)
        unit = "hr" if unit == "hrs" else unit.rstrip("s") if unit != "s" else unit
        total += float(part.group(1)) * _SECONDS.get(unit, 0)
    return total


def _affirmed(pattern: re.Pattern[str], text: str) -> bool:
    """A match whose few preceding words do not negate it."""
    return any(
        not _NEGATED.search(text[: m.start()].rstrip() + " ")
        for m in pattern.finditer(text)
    )


def wait_elapsed(own: str, limits_text: str) -> bool:
    """Evidence that the documented wait is over: an explicit, non-negated statement, or a
    stated age longer than every documented limit. A duration with no limit proves nothing.
    Both texts come from `norm`."""
    if _affirmed(_EXPIRED, own):
        return True
    limits = [
        _seconds(m)
        for m in _DURATION.finditer(limits_text)
        if (c := _LIMIT_CONTEXT.search(limits_text[max(0, m.start() - 24) : m.start()]))
        and not _AGE_CONTEXT.search(
            limits_text[max(0, m.start() - 24) + c.end() : m.start()]
        )
    ]
    ages = [
        _seconds(m)
        for m in _DURATION.finditer(own)
        if _AGE_CONTEXT.search(own[max(0, m.start() - 24) : m.start()])
        and not _LIMIT_CONTEXT.search(own[max(0, m.start() - 12) : m.start()])
    ]
    return bool(limits and ages and max(ages) > max(limits))


def in_flight(record: Any, folded: str, cited: Iterable[Any] = ()) -> bool:
    """A reading that says work is still under way, unless the wait is shown to be over.

    `cited` are the readings cited with it: a documented limit may sit in any of them."""
    state = fold(record.observation.state or "")
    text = state + folded
    live = [
        word
        for word in hits(text, IN_FLIGHT_WORDS)
        if not _NEGATED.search(
            text[: text.find(f" {fold(word).strip()}")].rstrip() + " "
        )
    ]
    if not live:
        return False
    own = norm(observation_text(record))
    limits = norm(" ".join(observation_text(r) for r in (record, *cited)))
    return not wait_elapsed(own, limits)


def traits(records: tuple[Any, ...], texts: dict[str, str]) -> frozenset[str]:
    """What the cited evidence shows about its surface (observed, never assumed)."""
    found: set[str] = set()
    folded = " ".join(texts[r.id] for r in records)
    asserted = _NO_ORDER.sub(" ", folded)
    if hits(asserted, ORDER_WORDS) or any(
        _key(r.observation.operation or "") in {"reorder", "sort", "move"}
        for r in records
    ):
        found.add("ordering")
    if hits(folded, REFERENCE_WORDS):
        found.add("reference")
    if any(r.observation.state for r in records):
        found.add("state_values")
    if any(number(r.observation.value) is not None for r in records) or bool(
        _SUMMARY.search(folded) or _AMOUNT.search(folded)
    ):
        found.add("quantity")
    if any(r.observation.entity_id for r in records):
        found.add("identity")
    if not any(in_flight(r, texts[r.id], records) for r in records):
        found.add("settled")
    # A summary is a number: a count or total the surface states, not a word like "badge".
    if any(number(r.observation.value) is not None for r in records) or _SUMMARY.search(
        folded
    ):
        found.add("summary_value")
    if any(
        (number(r.observation.value) or 0) >= 2 and not is_empty(r) for r in records
    ) or (hits(folded, LISTING_WORDS) and not all(is_empty(r) for r in records)):
        found.add("multiple_records")
    return frozenset(found)


def blockers(records: tuple[Any, ...], quality: Quality) -> frozenset[str]:
    found: set[str] = set()
    if records and all(is_empty(r) for r in records):
        found.add(
            "unsettled_read"
            if all(r.id in quality.transient for r in records)
            else "empty_collection"
        )
    elif records and all(stability(r) == "transient" for r in records):
        found.add("unsettled_read")
    return frozenset(found)


_REFUSED = re.compile(
    r" (?:refus\w+|reject\w+|recus\w+|rejeit\w+|not allowed|not accepted|"
    r"nao (?:permit\w+|aceit\w+)|bloque\w+|impediu|impede) "
)
_CONFLICT = re.compile(
    r" (?:overlap\w*|duplicat\w+|conflict\w*|same (?:ip|address|subnet)|sobrep\w+|"
    r"duplicad\w+|conflit\w+|mesm[oa] (?:ip|endereco|sub rede|faixa)) "
)
_ACCEPTED = re.compile(
    r" (?:accept\w*|allow\w*|saved?|aceit\w+|permit\w+|salv\w+|gravou) "
)


def conflict_refused(text: str) -> bool:
    """One clause says the conflicting value itself was refused, and nothing was accepted.

    When in doubt the answer is no: an extra suggestion costs less than hiding one."""
    for clause in clauses(text):
        folded = fold(clause)
        if not _REFUSED.search(folded) or not _CONFLICT.search(folded):
            continue
        rest = _REFUSED.sub(" ", folded)
        if clause_affirms(rest) and not _ACCEPTED.search(rest):
            return True
    return False


def judge(
    rule: DomainRule, cited: tuple[Any, ...], texts: dict[str, str], quality: Quality
) -> tuple[Literal["ready", "needs", "blocked"], tuple[str, ...], str]:
    """Whether a rule can run on this evidence now, needs one more observation, or does not apply."""
    found = blockers(cited, quality)
    if any(conflict_refused(evidence_text(r)) for r in cited):
        found |= {"conflict_refused"}
    stopped = [name for name in rule.unless if name in found]
    if stopped:
        return "blocked", (), BLOCKED[stopped[0]]
    missing = tuple(
        NEEDS[name] for name in rule.requires if name not in traits(cited, texts)
    )
    if rule.operations:
        seen = {_key(r.observation.operation or "") for r in cited}
        if not seen & {_key(op) for op in rule.operations}:
            shown = ", ".join(sorted(x for x in seen if x)) or "none"
            ops = "/".join(rule.operations)
            missing += (
                f"This check needs an authorized {ops} operation on the surface "
                + f"(cited operation: {shown}); without it, nothing here changes data.",
            )
    return ("needs", missing, "") if missing else ("ready", (), "")


@dataclass(frozen=True)
class Grounding:
    """A domain rule tied to saved observations on one authorized surface."""

    domain: Domain
    capability: DomainCapability
    rule: DomainRule
    records: tuple[Any, ...]
    signals: tuple[str, ...]
    elsewhere: int  # matching observations on other surfaces (not cited)
    status: Literal["ready", "needs", "blocked"] = "ready"
    needs: tuple[str, ...] = ()  # the condition that is missing, in concrete words
    reason: str = ""  # why a blocked rule does not apply to this evidence
    interval: tuple[int, int, str] | None = None
    exercised: tuple[int, ...] = ()  # counts already observed for the interval

    @property
    def observed(self) -> bool:
        return any(r.observation.provenance == "observed" for r in self.records)

    @property
    def fact(self) -> str:
        return self.rule.fact or self.rule.id


SATISFIABLE = frozenset({"count_vs_items", "value_across_surfaces"})


# Only explicit, integral count intervals, never dates, decimal ranges or addresses.
_COUNT_INTERVAL = re.compile(
    r"(?<![\d./,:-])([0-9]{1,6})\s+(?:a|ate|to|through)\s+([0-9]{1,6})\s+([a-z]{2,40})\b"
)


def count_interval(record: Any) -> tuple[int, int, str] | None:
    """An explicit integral range a stated requirement gives for a count.

    Only a stated requirement qualifies (what the application or a document
    says), never an inference. The counted unit comes from the text; when an
    attribute is named it must agree with that unit, and it names the unit shown.
    """
    item = record.observation
    if item.provenance != "stated_requirement":
        return None
    text = item.detail or item.subject
    if re.search(r"\b(?:not|no longer|except|nao|exceto)\b", fold(text)):
        return None
    matches = _COUNT_INTERVAL.findall(
        unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    )
    if len(matches) != 1:
        return None
    lo, hi, unit = matches[0]
    if int(lo) >= int(hi):
        return None
    if item.attribute:
        if not hits(fold(item.attribute), (unit, unit.removesuffix("s"))):
            return None
        unit = fold(item.attribute).strip()[:40]
    return int(lo), int(hi), unit


def groundings(
    matches: tuple[DomainMatch, ...],
    records: tuple[Any, ...],
    satisfied: frozenset[str] = frozenset(),
) -> tuple[Grounding, ...]:
    """Every rule of an active domain whose capability appears in saved records.

    A reading a later capture replaced is not evidence. Each grounding says whether
    the rule can run now (``ready``), needs one more observation (``needs``, with
    the concrete missing condition) or does not apply (``blocked``, with the
    reason); a fact the saved readings already agree on (``satisfied``) is skipped.
    """
    quality = assess(records)
    records = quality.current(records)
    replaced = frozenset(older for older, _ in quality.changed)
    texts = {record.id: fold(evidence_text(record)) for record in records}
    intervals = {
        record.id: bounds for record in records if (bounds := count_interval(record))
    }
    found: list[Grounding] = []
    seen: set[tuple[str, tuple[str, ...]]] = set()
    for match in matches:
        for capability in match.domain.capabilities:
            if capability.id == "limits_and_capacity" and intervals:
                for rule in capability.rules:
                    if rule.fact != "limit_boundary":
                        continue
                    for record in records:
                        if record.id not in intervals or not _anchored(record):
                            continue
                        item = record.observation
                        same = [
                            other
                            for other in records
                            if _triple(other) == _triple(record)
                            and other.observation.entity_id == item.entity_id
                            and (
                                other.observation.attribute == item.attribute
                                # a requirement naming no attribute speaks for
                                # every reading of that entity on its surface
                                or not item.attribute
                            )
                            and other.observation.state == item.state
                            and other.observation.basis == item.basis
                        ]
                        if (
                            len({intervals[o.id] for o in same if o.id in intervals})
                            != 1
                        ):
                            continue
                        actual = [
                            o for o in same if o.observation.provenance == "observed"
                        ]
                        # Counts already read for this entity's attribute on any
                        # surface of the target: those values need no new test.
                        exercised = sorted(
                            {
                                int(value)
                                for other in records
                                if other.observation.provenance == "observed"
                                and other.observation.target == item.target
                                and other.observation.entity_id == item.entity_id
                                and fold(other.observation.attribute or "")
                                == fold(item.attribute or "")
                                and item.attribute
                                and (value := number(other.observation.value))
                                is not None
                                and value == int(value)
                            }
                        )
                        found.append(
                            Grounding(
                                match.domain,
                                capability,
                                rule,
                                (record, *actual[-1:]),
                                (intervals[record.id][2],),
                                0,
                                interval=intervals[record.id],
                                exercised=tuple(exercised),
                            )
                        )
            relevant = [
                record
                for record in records
                if _anchored(record) and hits(texts[record.id], capability.signals)
            ]
            if not relevant:
                continue
            for rule in capability.rules:
                pool = [
                    record
                    for record in relevant
                    if (not rule.signals or hits(texts[record.id], rule.signals))
                    and all(
                        hits(texts[record.id], group) for group in rule.signal_groups
                    )
                    # A wait that a later reading of the same entity already ended is history,
                    # not a state to read again.
                    and not ("settled" in rule.requires and record.id in replaced)
                ]
                if not pool:
                    continue
                by_surface: dict[tuple[str, str, str, str], list[Any]] = {}
                for record in pool:
                    by_surface.setdefault(_triple(record), []).append(record)
                if rule.affinity == "change" and not any(
                    surface[2] in CHANGE_OPERATIONS for surface in by_surface
                ):
                    # Testing it needs a change no observed surface performs.
                    continue

                def rank(
                    entry: tuple[tuple[str, str, str, str], list[Any]],
                    affinity: str = rule.affinity,
                ) -> tuple[int, int, int, str]:
                    surface, items = entry
                    change = surface[2] in CHANGE_OPERATIONS
                    fits = affinity == "any" or (affinity == "change") == change
                    latest = max(
                        max(r.created_revision, r.updated_revision) for r in items
                    )
                    return (-int(fits), -len(items), -latest, "|".join(surface))

                # A second entity on the same screen is a new question. Preserve
                # entity-local readings, even when another entity was already tested.
                surface, chosen = min(by_surface.items(), key=rank)
                per_entity: dict[str, list[Any]] = {}
                for reading in chosen:
                    identity = reading.observation.entity_id or ""
                    per_entity.setdefault(identity, []).append(reading)
                for cited in per_entity.values():
                    cited = sorted(
                        cited,
                        # Ties by content, not by session-specific IDs.
                        key=lambda r: (
                            -max(r.created_revision, r.updated_revision),
                            getattr(r, "fingerprint", "") or "",
                            r.id,
                        ),
                    )[:3]
                    words = tuple(
                        dict.fromkeys(
                            signal
                            for record in cited
                            for signal in hits(
                                texts[record.id], (*rule.signals, *capability.signals)
                            )
                        )
                    )
                    fact = rule.fact or rule.id
                    if fact in SATISFIABLE and all(r.id in satisfied for r in cited):
                        continue
                    if fact == "date_boundary" and dates_agree(cited):
                        continue
                    status, needs, reason = judge(rule, tuple(cited), texts, quality)
                    stated = any(
                        hits(fold(record.observation.state or ""), rule.signals)
                        for record in cited
                    )
                    if status == "needs" and len(concepts(words)) < 2 and not stated:
                        # One generic word is too little to ask for an extra observation;
                        # a state the reading itself records (not prose) is enough.
                        continue
                    # The same rule reached through two overlapping domains runs once.
                    signature = (rule.id, tuple(sorted(r.id for r in cited)))
                    if signature in seen:
                        continue
                    seen.add(signature)
                    found.append(
                        Grounding(
                            match.domain,
                            capability,
                            rule,
                            tuple(cited),
                            words,
                            len(pool) - len(by_surface[surface]),
                            status,
                            needs,
                            reason,
                        )
                    )
    return tuple(found)


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def brief(
    matches: tuple[DomainMatch, ...],
    unknown: tuple[str, ...],
    records: tuple[Any, ...],
    asked: Iterable[str] = (),
) -> dict[str, Any]:
    """What the session knows about the application and what to find out next.

    ``seen``: capabilities with saved observations (facts). ``unknown``: open
    questions about requirements for those capabilities (not facts).
    ``discover``: capabilities of an active domain with no observation yet,
    phrased conditionally, so nothing is asserted about the product.
    """
    texts = [fold(observation_text(record)) for record in records]
    done = set(asked)
    seen: list[str] = []
    questions: list[str] = []
    missing: list[str] = []
    for match in matches:
        for capability in match.domain.capabilities:
            observed = any(hits(text, capability.signals) for text in texts)
            if observed:
                seen.append(capability.label)
                questions.extend(q for q in capability.discover if q not in done)
            elif match.origin != "universal":
                missing.append(
                    f"If it offers {capability.label.lower()}, observe it: {capability.value}"
                )
    result: dict[str, Any] = {
        "domains": [match.label() for match in matches],
    }
    specific = [match for match in matches if match.origin != "universal"]
    if specific:
        result["purpose"] = _clip(specific[0].domain.purpose, 140)
    if unknown:
        result["unrecognized"] = [_clip(name, 30) for name in unknown[:3]]
    if seen:
        result["seen"] = list(dict.fromkeys(seen))[:5]
    if questions:
        result["unknown"] = [_clip(q, 130) for q in dict.fromkeys(questions)][:3]
    if missing:
        result["discover"] = [_clip(item, 150) for item in missing[:2]]
    return result
