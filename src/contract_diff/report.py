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


def page(changes: list[Change], old_name: str, new_name: str, summary: list[str] | None = None) -> str:
    counts = Counter(c.severity for c in changes)
    cards = []
    for c in changes:
        notes = "".join(f"<li>{html.escape(n)}</li>" for n in c.notes)
        cards.append(
            f'<article class="card {c.severity}"><header><span class="badge">{SEVERITY[c.severity]}</span>'
            f"<span class=kind>{KIND[c.kind]}</span><h2>Cláusula {html.escape(c.label)}</h2></header>"
            f"<ul>{notes}</ul>{_diff_html(c)}</article>"
        )
    badges = "".join(
        f"<span>{counts[k]} {label}</span>"
        for k, label in (("high", "para revisar"), ("medium", "de atención"), ("low", "menores"))
    )
    summary_html = ""
    if summary:
        items = "".join(f"<li>{html.escape(s.lstrip('-*• '))}</li>" for s in summary)
        summary_html = (
            '<section class="summary"><h2>Resumen</h2><p class=muted>Escrito por un modelo local y comprobado '
            "contra el texto: cada línea cita su cláusula y solo usa cifras que aparecen en ella.</p>"
            f"<ul>{items}</ul></section>"
        )
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cambios: {html.escape(old_name)} → {html.escape(new_name)}</title><style>{CSS}</style></head><body><main>
<h1>{html.escape(old_name)} → {html.escape(new_name)}</h1>
<p class=muted>Generado el {date.today():%d/%m/%Y} con contract-diff</p>
<div class=counts>{badges}</div>
{summary_html}{"".join(cards) or "<p>No hay cambios de contenido.</p>"}
<footer>{DISCLAIMER}</footer></main></body></html>"""
