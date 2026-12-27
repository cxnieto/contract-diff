"""Split a contract into clauses by its own headings."""

import re
import unicodedata
from dataclasses import dataclass

ORDINALS = (
    "primera segunda tercera cuarta quinta sexta septima octava novena decima undecima duodecima "
    "decimotercera decimocuarta decimoquinta decimosexta decimoseptima decimoctava decimonovena vigesima"
).split()
ORD = "|".join(ORDINALS)
HEADING = re.compile(
    rf"""^\s*(?:
        (?:cl[aá]usula|clausula|art[ií]culo|articulo|section|article|clause)\s+(?P<word>[\w.]+)
      | (?P<ord>{ORD})\s*[:.\-–]
      | (?P<num>\d{{1,2}}(?:\.\d{{1,2}})*)[.)]?\s+(?=[A-ZÁÉÍÓÚÑ])
    )""",
    re.IGNORECASE | re.VERBOSE,
)


@dataclass
class Clause:
    number: str
    title: str
    text: str
    position: int

    @property
    def key(self) -> str:
        return normalize(self.title)


def strip_accents(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch))


def normalize(text: str) -> str:
    plain = strip_accents(text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^\w%/.,$]+", " ", plain).split())


def _title(line: str, match: re.Match) -> str:
    rest = line[match.end() :].strip(" :.-–\t")
    head = re.split(r"[.:]\s", rest, maxsplit=1)[0]
    return head[:80] if len(head) <= 80 else ""


def split_clauses(text: str) -> list[Clause]:
    """Each heading starts a clause. Text before the first heading is the preamble."""
    lines = [line.rstrip() for line in text.replace("\r", "").split("\n")]
    clauses: list[Clause] = []
    current: list[str] = []
    number, title = "0", "Preámbulo"
    for line in lines:
        m = HEADING.match(strip_accents(line))
        # The pattern ignores capitals, so "30 días" at the start of a line looked like the heading of a clause 30.
        if m and m.group("num") and not line[m.end() : m.end() + 1].isupper():
            m = None
        if m and (m.group("word") or m.group("ord") or m.group("num")):
            body = " ".join(" ".join(current).split())
            if body:
                clauses.append(Clause(number, title, body, len(clauses)))
            group = next(g for g in ("word", "ord", "num") if m.group(g))
            number = line[m.start(group) : m.end(group)].strip(".").lower()
            title = _title(line, m)
            current = [line]
        else:
            current.append(line)
    body = " ".join(" ".join(current).split())
    if body:
        clauses.append(Clause(number, title, body, len(clauses)))
    if len(clauses) < 3:
        return _paragraphs(text)
    return clauses


def _paragraphs(text: str) -> list[Clause]:
    """No headings found: fall back to paragraphs separated by blank lines, named by their first words."""
    blocks = [" ".join(b.split()) for b in re.split(r"\n\s*\n", text.replace("\r", "")) if b.strip()]
    return [Clause(f"p{i + 1}", " ".join(b.split()[:4]), b, i) for i, b in enumerate(blocks)]
