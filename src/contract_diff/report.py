"""Markdown and a self-contained HTML page for the comparison."""

import html
from collections import Counter
from datetime import date
from importlib.resources import files

from .compare import Change, word_diff

DISCLAIMER = "Herramienta de apoyo. No es asesoría legal: lee siempre las dos versiones completas."
KIND = {
    "modified": "Modificada",
    "added": "Nueva",
    "removed": "Eliminada",
    "moved": "Movida",
    "renumbered": "Renumerada",
    "inconsistent": "Incoherente",
}
CSS = files(__package__).joinpath("report.css").read_text(encoding="utf-8")
SEVERITY = {"high": "Revisar", "medium": "Atención", "low": "Menor"}


def markdown(changes: list[Change], old_name: str, new_name: str, summary: list[str] | None = None) -> str:
    counts = Counter(c.severity for c in changes)
    out = [
        f"# Cambios entre {old_name} y {new_name}",
        "",
        f"{counts['high']} para revisar · {counts['medium']} de atención · {counts['low']} menores",
        "",
    ]
    if summary:
        out += ["## Resumen (modelo local, verificado contra el texto)", "", *summary, ""]
    for c in changes:
        out += [f"## {SEVERITY[c.severity]} · {KIND[c.kind]} · cláusula {c.label}", ""]
        out += [f"- {n}" for n in c.notes]
        if c.kind == "modified":
            diff = "".join(
                t if op == "=" else f"~~{t.strip()}~~ " if op == "-" else f"**{t.strip()}** "
                for op, t in word_diff(c.old.text, c.new.text)
            )
            out += ["", f"> {diff}"]
        out.append("")
    out.append(DISCLAIMER)
    return "\n".join(out)


def _diff_html(c: Change) -> str:
    if c.kind != "modified":
        return f'<p class="text">{html.escape((c.new or c.old).text)}</p>'
    parts = []
    for op, t in word_diff(c.old.text, c.new.text):
        e = html.escape(t)
        parts.append(e if op == "=" else f"<del>{e}</del>" if op == "-" else f"<ins>{e}</ins>")
    return f'<p class="text">{"".join(parts)}</p>'


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def page(changes: list[Change], old_name: str, new_name: str, summary: list[str] | None = None) -> str:
    # What was found about one clause goes together, next to its text.
    clauses: dict[str, list[Change]] = {}
    for c in changes:
        clauses.setdefault(c.label, []).append(c)
    rows = []
    for label, some in clauses.items():
        first = some[0]
        notes = "".join(f"<li>{html.escape(n)}</li>" for c in some for n in c.notes)
        shown = next((c for c in some if c.kind == "modified"), first)
        side = {"removed": " gone", "added": " fresh"}.get(shown.kind, "")
        rows.append(
            f'<article class="clause {first.severity}{side}"><div class="margin">'
            f"<strong>{SEVERITY[first.severity]}</strong>"
            f"<ul>{notes or f'<li>{KIND[shown.kind]}</li>'}</ul></div>"
            f'<div class="body"><h2>Cláusula {html.escape(label)}: {KIND[shown.kind].lower()}</h2>'
            f"{_diff_html(shown)}</div></article>"
        )
    review = sum(some[0].severity == "high" for some in clauses.values())
    title = _count(review, "cláusula por revisar", "cláusulas por revisar") if review else "Nada urgente por revisar"
    others = len(clauses) - review
    more = f", y {_count(others, 'cambio más', 'cambios más')}" if others else ""
    body = "".join(rows) or "<p class=none>Las dos versiones dicen lo mismo.</p>"
    summary_html = ""
    if summary:
        items = "".join(f"<li>{html.escape(s.lstrip('-*• '))}</li>" for s in summary)
        summary_html = (
            '<section class="summary"><h2>Resumen</h2><p class=muted>Lo escribió un modelo en esta computadora. '
            "Cada línea nombra su cláusula y solo usa cifras que aparecen en ella.</p>"
            f"<ul>{items}</ul></section>"
        )
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}: {html.escape(old_name)} y {html.escape(new_name)}</title><style>{CSS}</style></head><body><main>
<h1>{title}{more}</h1>
<p class=muted>Qué cambió de {html.escape(old_name)} a {html.escape(new_name)}.
Comparado el {date.today():%d/%m/%Y}.</p>
<p class=key>Así se ve lo que
<del>se quitó</del> y lo que <ins>se agregó</ins>. Al lado va por qué importa.</p>
<div class=paper>{summary_html}{body}</div>
<footer>{DISCLAIMER}</footer></main></body></html>"""
