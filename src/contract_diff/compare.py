"""Pair the clauses of two versions and describe every change in plain words."""

import difflib
import re
from collections import Counter
from dataclasses import dataclass, field

from .clauses import HEADING, Clause, normalize, split_clauses, strip_accents
from .facts import Facts, extract
from .numwords import mismatches

HIGH_TOPICS = {"auto_renewal", "penalty", "liability", "exclusivity", "jurisdiction"}
TOPIC_NAMES = {
    "auto_renewal": "renovación automática",
    "penalty": "penalidad o multa",
    "liability": "responsabilidad o indemnización",
    "termination": "terminación",
    "confidentiality": "confidencialidad",
    "jurisdiction": "jurisdicción o arbitraje",
    "exclusivity": "exclusividad",
    "interest": "intereses",
}
MODAL_NAMES = {"must": "obligación (deberá)", "may": "permiso (podrá)", "must_not": "prohibición (no podrá)"}
VERB = {"must": "deberá", "may": "podrá", "must_not": "no podrá"}
UNIT_NAMES = {
    "days": "días",
    "business_days": "días hábiles",
    "weeks": "semanas",
    "months": "meses",
    "years": "años",
    "hours": "horas",
}
RANK = {"high": 0, "medium": 1, "low": 2}
KINDS_WITH_TEXT = {"modified", "added", "removed", "inconsistent"}


@dataclass
class Change:
    kind: str
    severity: str
    old: Clause | None
    new: Clause | None
    notes: list[str] = field(default_factory=list)
    similarity: float = 1.0

    @property
    def label(self) -> str:
        c = self.new or self.old
        return f"{c.number} {c.title}".strip()


def body(clause: Clause) -> str:
    m = HEADING.match(strip_accents(clause.text))
    return normalize(clause.text[m.end() :] if m else clause.text)


def similarity(a: str, b: str) -> float:
    sa, sb = a.split(), b.split()
    if not sa or not sb:
        return 0.0
    m = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    return m.ratio() if m.quick_ratio() > 0.3 else 0.0


def align(old: list[Clause], new: list[Clause]) -> list[tuple[Clause | None, Clause | None, float]]:
    """Exact body match first, then same title, then the most similar text above 0.45."""
    ob, nb = [body(c) for c in old], [body(c) for c in new]
    pairs: dict[int, tuple[int, float]] = {}
    used: set[int] = set()
    for i, text in enumerate(ob):
        j = next((j for j, t in enumerate(nb) if j not in used and t == text), None)
        if j is not None:
            pairs[i] = (j, 1.0)
            used.add(j)
    for i, c in enumerate(old):
        if i in pairs or not c.key:
            continue
        j = next((j for j, n in enumerate(new) if j not in used and n.key == c.key), None)
        if j is not None and similarity(ob[i], nb[j]) > 0.2:
            pairs[i] = (j, similarity(ob[i], nb[j]))
            used.add(j)
    scores = sorted(
        (
            (similarity(ob[i], nb[j]), i, j)
            for i in range(len(old))
            if i not in pairs
            for j in range(len(new))
            if j not in used
        ),
        reverse=True,
    )
    for s, i, j in scores:
        if s < 0.45:
            break
        if i not in pairs and j not in used:
            pairs[i] = (j, s)
            used.add(j)
    out = [(old[i], new[j], s) for i, (j, s) in pairs.items()]
    out += [(c, None, 0.0) for i, c in enumerate(old) if i not in pairs]
    out += [(None, c, 0.0) for j, c in enumerate(new) if j not in used]
    return out


def _moved(pairs) -> set[int]:
    """Clauses whose order changed: those outside the longest run that kept its order."""
    matched = sorted((o.position, n.position) for o, n, _ in pairs if o and n)
    seq = [n for _, n in matched]
    best: list[list[int]] = []
    for x in seq:
        run = max((r for r in best if r[-1] < x), key=len, default=[])
        best.append(run + [x])
    keep = set(max(best, key=len, default=[]))
    return {n for n in seq if n not in keep}


def _fmt(v: float) -> str:
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def _list_change(name: str, a: tuple, b: tuple, fmt) -> list[str]:
    if a == b:
        return []
    gone = list((Counter(a) - Counter(b)).elements())
    came = list((Counter(b) - Counter(a)).elements())
    if len(gone) == 1 and len(came) == 1:
        note = f"{name}: {fmt(gone[0])} → {fmt(came[0])}"
        if isinstance(gone[0], float) and gone[0]:
            note += f" ({(came[0] - gone[0]) / gone[0]:+.0%})"
        return [note]
    parts = []
    if gone:
        parts.append(f"{name} quitado: {', '.join(fmt(x) for x in gone)}")
    if came:
        parts.append(f"{name} nuevo: {', '.join(fmt(x) for x in came)}")
    return parts


def fact_notes(a: Facts, b: Facts) -> tuple[list[str], str]:
    notes: list[str] = []
    notes += _list_change("Monto", a.money, b.money, lambda v: f"B/. {_fmt(v)}")
    notes += _list_change("Porcentaje", a.percents, b.percents, lambda v: f"{_fmt(v)}%")
    notes += _list_change("Fecha", a.dates, b.dates, str)
    notes += _list_change("Plazo", a.durations, b.durations, lambda d: f"{d[0]} {UNIT_NAMES[d[1]]}")
    if sorted(set(a.modals)) != sorted(set(b.modals)) or len(a.modals) != len(b.modals):
        old = ", ".join(MODAL_NAMES[m] for m in sorted(set(a.modals))) or "ninguna"
        new = ", ".join(MODAL_NAMES[m] for m in sorted(set(b.modals))) or "ninguna"
        notes.append(f"Deberes: {old} → {new}")
    elif set(a.duties) != set(b.duties) and {m for _, m in a.duties} == {m for _, m in b.duties}:
        old = ", ".join(f"{p} {VERB[m]}" for p, m in a.duties)
        new = ", ".join(f"{p} {VERB[m]}" for p, m in b.duties)
        notes.append(f"Deberes cambiaron de parte: {old} → {new}")
    if a.negations != b.negations:
        notes.append(f"Negaciones: {a.negations} → {b.negations}. Revisa si el sentido se invirtió")
    for t in sorted(set(b.topics) - set(a.topics)):
        notes.append(f"Tema nuevo: {TOPIC_NAMES[t]}")
    for t in sorted(set(a.topics) - set(b.topics)):
        notes.append(f"Tema quitado: {TOPIC_NAMES[t]}")
    material = notes != [] and any(not n.startswith("Tema") for n in notes)
    topics_high = bool((set(a.topics) ^ set(b.topics)) & HIGH_TOPICS)
    severity = "high" if material or topics_high else "medium" if notes else "low"
    return notes, severity


def _single_notes(c: Clause) -> tuple[list[str], str]:
    f = extract(c.text)
    notes = [f"Monto: B/. {_fmt(v)}" for v in f.money] + [f"Plazo: {d[0]} {UNIT_NAMES[d[1]]}" for d in f.durations]
    notes += [f"Tema: {TOPIC_NAMES[t]}" for t in f.topics]
    high = f.money or f.percents or set(f.topics) & HIGH_TOPICS
    return notes, "high" if high else "medium"


def compare(old_text: str, new_text: str) -> list[Change]:
    old, new = split_clauses(old_text), split_clauses(new_text)
    pairs = align(old, new)
    moved = _moved(pairs)
    changes: list[Change] = []
    for o, n, s in pairs:
        if o and n:
            if body(o) == body(n):
                if n.position in moved:
                    changes.append(Change("moved", "low", o, n, [f"Movida del lugar {o.position} al {n.position}"]))
                elif o.number != n.number:
                    changes.append(Change("renumbered", "low", o, n, [f"Número {o.number} → {n.number}"]))
                continue
            notes, severity = fact_notes(extract(o.text), extract(n.text))
            if not notes:
                notes = ["Cambió la redacción, sin cambios en montos, fechas, plazos ni deberes"]
            if n.position in moved:
                notes.append(f"Además se movió del lugar {o.position} al {n.position}")
            changes.append(Change("modified", severity, o, n, notes, s))
        elif o:
            notes, severity = _single_notes(o)
            changes.append(Change("removed", severity, o, None, notes, 0.0))
        else:
            notes, severity = _single_notes(n)
            changes.append(Change("added", severity, None, n, notes, 0.0))
    for n in new:
        for note in mismatches(n.text):
            changes.append(Change("inconsistent", "high", None, n, [note], 0.0))
    changes.sort(key=lambda c: (RANK[c.severity], (c.new or c.old).position))
    return changes


def word_diff(old: str, new: str) -> list[tuple[str, str]]:
    """Token-level diff as (op, text) with op in {'=', '-', '+'}."""
    a, b = re.findall(r"\S+|\s+", old), re.findall(r"\S+|\s+", new)
    out: list[tuple[str, str]] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.append(("=", "".join(a[i1:i2])))
        else:
            if i2 > i1:
                out.append(("-", "".join(a[i1:i2])))
            if j2 > j1:
                out.append(("+", "".join(b[j1:j2])))
    return out
