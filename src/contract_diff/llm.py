"""Optional plain-language summary from a local model. Every line must point to a clause and use only real numbers."""

import json
import re
import urllib.request

from .clauses import normalize
from .compare import Change

PROMPT = """Eres asistente de un abogado.
Resume en español, en 3 a 6 viñetas cortas, qué cambió entre dos versiones de un contrato.
Reglas: cada viñeta empieza con la cláusula entre corchetes, por ejemplo [segunda]. Usa solo los cambios de abajo.
No inventes cifras. No des consejos legales. No digas a quién conviene.

Cambios:
{changes}
"""


def _describe(c: Change) -> str:
    old = (c.old.text[:400] if c.old else "(no existía)").replace("\n", " ")
    new = (c.new.text[:400] if c.new else "(se eliminó)").replace("\n", " ")
    return f"- [{(c.new or c.old).number}] {c.kind}: {'; '.join(c.notes)}\n  Antes: {old}\n  Ahora: {new}"


def verify(lines: list[str], changes: list[Change]) -> tuple[list[str], list[str]]:
    """Keep a line only if its clause exists and each number in it appears in that clause's texts."""
    by_number = {normalize((c.new or c.old).number): c for c in changes}
    kept, dropped = [], []
    for line in lines:
        m = re.match(r"\s*[-*•]?\s*\[([^\]]+)\]", line)
        change = by_number.get(normalize(m.group(1))) if m else None
        if not change:
            dropped.append(line)
            continue
        source = " ".join(x.text for x in (change.old, change.new) if x) + " " + " ".join(change.notes)
        source_digits = set(re.findall(r"\d+", source.replace(",", "")))
        numbers = set(re.findall(r"\d+", line[m.end() :].replace(",", "")))
        (kept if numbers <= source_digits else dropped).append(line.strip())
    return kept, dropped


def summarize(changes: list[Change], model: str = "qwen2.5:7b", host: str = "http://localhost:11434"):
    material = [c for c in changes if c.severity != "low"][:15]
    if not material:
        return [], []
    body = json.dumps(
        {
            "model": model,
            "prompt": PROMPT.format(changes="\n".join(_describe(c) for c in material)),
            "stream": False,
            "options": {"temperature": 0, "num_predict": 400},
        }
    ).encode()
    req = urllib.request.Request(f"{host}/api/generate", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        text = json.loads(r.read())["response"]
    lines = [line for line in text.splitlines() if line.strip().lstrip("-*• ").startswith("[")]
    return verify(lines, material)
