"""Planted-change benchmark: 120 contract pairs with known edits. Measures what is caught and what is a false alarm."""

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from contract_diff.compare import compare  # noqa: E402

ORD = (
    "PRIMERA SEGUNDA TERCERA CUARTA QUINTA SEXTA SÉPTIMA OCTAVA NOVENA DÉCIMA UNDÉCIMA DUODÉCIMA DECIMOTERCERA".split()
)
WORDS = "cinco diez quince veinte treinta sesenta noventa".split()
NUMS = [5, 10, 15, 20, 30, 60, 90]


def pool(r: random.Random) -> list[tuple[str, str]]:
    rent = r.choice([850, 1200, 1500, 2300, 4750])
    n = r.randrange(len(NUMS))
    late = r.choice([2, 5, 10])
    months = r.choice([6, 12, 24])
    day = r.randint(1, 28)
    return [
        (
            "OBJETO",
            "EL ARRENDADOR da en arrendamiento a EL ARRENDATARIO el local ubicado en Calle 50, ciudad de Panamá.",
        ),
        ("CANON", f"EL ARRENDATARIO deberá pagar la suma de B/. {rent:,.2f} mensuales por adelantado."),
        ("PLAZO DE PAGO", f"El pago se hará dentro de los primeros {WORDS[n]} ({NUMS[n]}) días de cada mes."),
        ("RECARGO", f"Todo atraso causará un recargo del {late}% sobre el canon del mes."),
        ("DURACIÓN", f"El contrato tendrá una duración de {months} meses contados desde el {day} de marzo de 2026."),
        ("DEPÓSITO", f"EL ARRENDATARIO entrega un depósito de garantía de B/. {rent:,.2f}."),
        ("SUBARRIENDO", "EL ARRENDATARIO no podrá subarrendar ni ceder el local sin permiso escrito."),
        ("MEJORAS", "Las mejoras que haga EL ARRENDATARIO quedarán a beneficio del inmueble."),
        ("REPARACIONES", "EL ARRENDADOR deberá hacer las reparaciones mayores del local."),
        ("TERMINACIÓN", "Cualquiera de las partes podrá dar por terminado el contrato con aviso escrito de 30 días."),
        ("CONFIDENCIALIDAD", "Las partes mantendrán confidencial la información de este contrato."),
        ("JURISDICCIÓN", "Las partes se someten a los tribunales de la ciudad de Panamá."),
    ]


def render(clauses: list[tuple[str, str]], numbered: bool = False) -> str:
    head = "CONTRATO DE ARRENDAMIENTO COMERCIAL\nEntre los suscritos se celebra el presente contrato.\n"
    lines = [f"{i + 1}. {t}. {b}" if numbered else f"{ORD[i]}: {t}. {b}" for i, (t, b) in enumerate(clauses)]
    return head + "\n".join(lines)


def material(r: random.Random, c: list[tuple[str, str]]) -> tuple[str, str]:
    """Apply one change that must be flagged. Returns (clause title, expected note prefix)."""
    kind = r.choice(["money", "percent", "date", "duration", "modal", "negation", "topic", "added", "removed"])
    idx = {t: i for i, (t, _) in enumerate(c)}

    def edit(title, old, new):
        i = idx[title]
        c[i] = (title, c[i][1].replace(old, new, 1))

    if kind == "money":
        t, b = c[idx["CANON"]]
        old = b.split("B/. ")[1].split(" ")[0]
        new = f"{float(old.replace(',', '')) + r.choice([100, 250, -50]):,.2f}"
        edit("CANON", old, new)
        return "CANON", "Monto"
    if kind == "percent":
        b = c[idx["RECARGO"]][1]
        old = b.split("del ")[1].split("%")[0]
        edit("RECARGO", f"{old}%", f"{int(old) + 3}%")
        return "RECARGO", "Porcentaje"
    if kind == "date":
        b = c[idx["DURACIÓN"]][1]
        d = b.split("desde el ")[1].split(" ")[0]
        edit("DURACIÓN", f"el {d} de marzo", f"el {d} de abril")
        return "DURACIÓN", "Fecha"
    if kind == "duration":
        edit("TERMINACIÓN", "30 días", r.choice(["15 días", "60 días", "8 días"]))
        return "TERMINACIÓN", "Plazo"
    if kind == "modal":
        edit("REPARACIONES", "deberá hacer", "podrá hacer")
        return "REPARACIONES", "Deberes"
    if kind == "negation":
        edit("MEJORAS", "quedarán a beneficio", "no quedarán a beneficio")
        return "MEJORAS", "Negaciones"
    if kind == "topic":
        i = idx["DURACIÓN"]
        c[i] = (c[i][0], c[i][1] + " Al vencer se renovará automáticamente por un período igual.")
        return "DURACIÓN", "Tema nuevo"
    if kind == "added":
        c.insert(
            r.randint(1, len(c)),
            ("PENALIDAD", "Si EL ARRENDATARIO entrega tarde el local pagará una multa de B/. 500.00 por día."),
        )
        return "PENALIDAD", "added"
    removed = r.choice(["DEPÓSITO", "JURISDICCIÓN", "SUBARRIENDO"])
    del c[idx[removed]]
    return removed, "removed"


def cosmetic(r: random.Random, c: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], bool, str]:
    """A change that must not be flagged as 'Revisar'. Returns (clauses, numbered, name)."""
    kind = r.choice(["spaces", "renumber", "reorder", "reword", "none"])
    if kind == "spaces":
        return [(t, b.replace(" ", "  ").replace(". ", ".\n")) for t, b in c], False, kind
    if kind == "renumber":
        return c, True, kind
    if kind == "reorder":
        i, j = r.sample(range(7, len(c)), 2)
        c[i], c[j] = c[j], c[i]
        return c, False, kind
    if kind == "reword":
        i = next(i for i, (t, _) in enumerate(c) if t == "OBJETO")
        c[i] = (c[i][0], c[i][1].replace("ubicado en", "situado en"))
        return c, False, kind
    return c, False, kind


def run(pairs: int = 120, seed: int = 7) -> dict:
    r = random.Random(seed)
    caught = missed = false_high = cosmetic_pairs = 0
    misses: list[dict] = []
    per_kind: dict[str, list[int]] = {}
    for _ in range(pairs):
        base = pool(r)
        new = list(base)
        changed, expect = material(r, new)
        new, numbered, cos = cosmetic(r, new)
        changes = compare(render(base), render(new, numbered))
        hit = False
        for ch in changes:
            title = (ch.new or ch.old).title.upper()
            on_target = title == changed
            if expect in ("added", "removed"):
                ok = on_target and ch.kind == expect and ch.severity in ("high", "medium")
            else:
                ok = on_target and ch.severity == "high" and any(n.startswith(expect) for n in ch.notes)
            if ok:
                hit = True
            elif ch.severity == "high" and not on_target:
                false_high += 1
        per_kind.setdefault(expect, [0, 0])
        per_kind[expect][0] += hit
        per_kind[expect][1] += 1
        caught += hit
        missed += not hit
        cosmetic_pairs += cos != "none"
        if not hit:
            misses.append({"expected": expect, "clause": changed, "cosmetic": cos})
    return {
        "pairs": pairs,
        "caught": caught,
        "recall": round(caught / pairs, 3),
        "false_review_flags": false_high,
        "pairs_with_cosmetic_noise": cosmetic_pairs,
        "by_kind": {k: f"{a}/{b}" for k, (a, b) in sorted(per_kind.items())},
        "misses": misses[:10],
    }


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=1))
    out = Path(__file__).parent / "results.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    sys.exit(0 if result["recall"] >= 0.95 and result["false_review_flags"] == 0 else 1)
