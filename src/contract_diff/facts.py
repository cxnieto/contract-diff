"""Pull the facts that matter out of a clause: money, percentages, dates, periods, duties and topics."""

import re
from dataclasses import dataclass

from .clauses import normalize

MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}  # fmt: skip
UNITS = {
    "dia": "days", "dias": "days", "day": "days", "days": "days",
    "semana": "weeks", "semanas": "weeks", "week": "weeks", "weeks": "weeks",
    "mes": "months", "meses": "months", "month": "months", "months": "months",
    "ano": "years", "anos": "years", "year": "years", "years": "years",
    "hora": "hours", "horas": "hours", "hour": "hours", "hours": "hours",
}  # fmt: skip
NUMBER = r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
MONEY = re.compile(rf"(?:b/\.?|usd|us\$|\$|balboas?)\s*({NUMBER})|({NUMBER})\s*(?:balboas|dolares|usd)\b")
PERCENT = re.compile(rf"({NUMBER})\s*(?:%|por ciento|percent)")
DATE_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
DATE_ES = re.compile(r"\b(\d{1,2}) de (\w+) (?:de|del) (\d{4})\b")
DATE_EN = re.compile(r"\b(\w+) (\d{1,2}), (\d{4})\b")
DURATION = re.compile(r"(?:\(|\b)(\d{1,4})\)?\s*(?:dias? (?:habiles|calendario|naturales) |business |calendar )?(\w+)")
MODALS = {
    "must": (
        "debera",
        "deberan",
        "se obliga",
        "se obligan",
        "esta obligado",
        "esta obligada",
        "tendra la obligacion",
        "se compromete",
        "shall",
        "must",
        "will be required",
        "agrees to",
    ),  # fmt: skip
    "may": ("podra", "podran", "tendra derecho", "may", "is entitled"),
    "must_not": (
        "no podra",
        "no podran",
        "queda prohibido",
        "queda prohibida",
        "se prohibe",
        "shall not",
        "may not",
        "must not",
    ),  # fmt: skip
}
NEGATION = re.compile(r"\b(no|nunca|ni|sin|not|never|without)\b")
TOPICS = {
    "auto_renewal": (
        "renovacion automatica",
        "se renovara automaticamente",
        "prorroga automatica",
        "automatically renew",
    ),
    "penalty": ("penalidad", "multa", "penalizacion", "clausula penal", "penalty", "liquidated damages"),
    "liability": ("responsabilidad", "indemniz", "liability", "indemnif"),
    "termination": (
        "terminacion",
        "rescision",
        "resolver el contrato",
        "dar por terminado",
        "termination",
        "terminate",
    ),
    "confidentiality": ("confidencial", "confidential"),
    "jurisdiction": ("jurisdiccion", "tribunales", "arbitraje", "jurisdiction", "arbitration", "governing law"),
    "exclusivity": ("exclusiv", "exclusive"),
    "interest": ("interes moratorio", "intereses", "interest"),
}


PARTY = re.compile(r"\b(?:EL|LA|LOS|LAS|THE)\s+[A-ZÁÉÍÓÚÑ]{3,}(?:\s+[A-ZÁÉÍÓÚÑ]{3,})?")


@dataclass(frozen=True)
class Facts:
    money: tuple[float, ...]
    percents: tuple[float, ...]
    dates: tuple[str, ...]
    durations: tuple[tuple[int, str], ...]
    modals: tuple[str, ...]
    negations: int
    topics: tuple[str, ...]
    duties: tuple[tuple[str, str], ...] = ()


def to_number(raw: str) -> float:
    """'1,500.00', '1.500,00', '1500' and '30' all become numbers."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", raw):
        return float(raw.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+,\d{1,2}", raw):
        return float(raw.replace(",", "."))
    return float(raw.replace(",", ""))


def _dates(text: str) -> list[str]:
    found = [f"{y}-{int(m):02d}-{int(d):02d}" for d, m, y in DATE_NUM.findall(text)]
    found += [f"{y}-{MONTHS[m]:02d}-{int(d):02d}" for d, m, y in DATE_ES.findall(text) if m in MONTHS]
    found += [f"{y}-{MONTHS[m]:02d}-{int(d):02d}" for m, d, y in DATE_EN.findall(text) if m in MONTHS]
    return found


def _modals(text: str) -> list[str]:
    found = []
    for phrase in MODALS["must_not"]:
        found += ["must_not"] * len(re.findall(rf"\b{phrase}\b", text))
        text = re.sub(rf"\b{phrase}\b", " ", text)
    for kind in ("must", "may"):
        for phrase in MODALS[kind]:
            found += [kind] * len(re.findall(rf"\b{phrase}\b", text))
    return sorted(found)


def duties(raw_text: str) -> list[tuple[str, str]]:
    """(party, duty) for sentences that name a party in capitals, e.g. ('EL PROVEEDOR', 'must')."""
    out = []
    for sentence in re.split(r"(?<=[.;])\s+", raw_text):
        parties = PARTY.findall(sentence)
        if parties:
            out += [(" ".join(parties[0].split()), m) for m in _modals(normalize(sentence))]
    return sorted(set(out))


def extract(raw_text: str) -> Facts:
    text = normalize(raw_text)
    money = [to_number(a or b) for a, b in MONEY.findall(text)]
    without_money = MONEY.sub(" ", text)
    percents = [to_number(n) for n in PERCENT.findall(without_money)]
    no_dates = DATE_NUM.sub(" ", DATE_ES.sub(" ", DATE_EN.sub(" ", without_money)))
    durations = [(int(n), UNITS[u]) for n, u in DURATION.findall(no_dates) if u in UNITS]
    return Facts(
        money=tuple(sorted(money)),
        percents=tuple(sorted(percents)),
        dates=tuple(sorted(_dates(text))),
        durations=tuple(sorted(set(durations))),
        modals=tuple(_modals(text)),
        negations=len(NEGATION.findall(text)),
        topics=tuple(sorted(k for k, words in TOPICS.items() if any(w in text for w in words))),
        duties=tuple(duties(raw_text)),
    )
