"""Hand-written cases that a planted-change generator does not produce. Some are known misses."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from contract_diff.compare import compare  # noqa: E402

HEAD = "CONTRATO DE SERVICIOS\nEntre las partes se acuerda lo siguiente.\n"
BASE = [
    "PRIMERA: OBJETO. EL PROVEEDOR prestará servicios de soporte técnico a LA EMPRESA.",
    "SEGUNDA: PRECIO. LA EMPRESA pagará MIL QUINIENTOS BALBOAS CON 00/100 (B/. 1,500.00) al mes.",
    "TERCERA: PAGO. Las facturas se pagarán dentro de los treinta (30) días siguientes a su recibo.",
    "CUARTA: RESPONSABILIDAD. La responsabilidad de EL PROVEEDOR no excederá el monto pagado en los últimos 12 meses.",
    "QUINTA: TERMINACIÓN. LA EMPRESA podrá terminar el contrato con aviso de 60 días.",
    "SEXTA: CONFIDENCIALIDAD. EL PROVEEDOR deberá guardar reserva de la información de LA EMPRESA.",
]


def doc(clauses: list[str]) -> str:
    return HEAD + "\n".join(clauses)


def edit(i: int, old: str, new: str) -> list[str]:
    c = list(BASE)
    c[i] = c[i].replace(old, new)
    return c


CASES = [
    (
        "two facts changed in one clause",
        edit(2, "treinta (30) días siguientes", "quince (15) días hábiles siguientes"),
        lambda ch: any("Plazo" in n for c in ch for n in c.notes),
    ),
    (
        "same amount, other number format",
        edit(1, "1,500.00", "1500"),
        lambda ch: not any(c.severity == "high" for c in ch),
    ),
    (
        "amount in words disagrees with digits",
        edit(1, "MIL QUINIENTOS", "MIL SEISCIENTOS"),
        lambda ch: any(c.kind == "inconsistent" for c in ch),
    ),
    (
        "liability cap removed by deleting a sentence",
        edit(3, "no excederá el monto pagado en los últimos 12 meses", "será la que determine la ley"),
        lambda ch: any(c.severity == "high" and "RESPONSABILIDAD" in c.label for c in ch),
    ),
    (
        "permission becomes duty",
        edit(4, "podrá terminar", "deberá terminar"),
        lambda ch: any("Deberes" in n for c in ch for n in c.notes),
    ),
    (
        "clause split in two",
        BASE[:4]
        + [
            "QUINTA: TERMINACIÓN. LA EMPRESA podrá terminar el contrato.",
            "SEXTA: AVISO. El aviso de terminación será de 60 días.",
            BASE[5].replace("SEXTA", "SÉPTIMA"),
        ],
        lambda ch: any(c.kind == "added" and "AVISO" in c.label for c in ch),
    ),
    (
        "heavy rewording, same meaning",
        edit(
            0,
            "EL PROVEEDOR prestará servicios de soporte técnico a LA EMPRESA",
            "LA EMPRESA recibirá de EL PROVEEDOR asistencia técnica y soporte",
        ),
        lambda ch: not any(c.severity == "high" for c in ch),
    ),
    (
        "deadline moved to another clause",
        [
            BASE[0],
            BASE[1],
            "TERCERA: PAGO. Las facturas se pagarán contra recibo.",
            BASE[3],
            BASE[4],
            BASE[5] + " Las facturas tienen 30 días para pagarse.",
        ],
        lambda ch: (
            any("Plazo quitado" in n for c in ch for n in c.notes)
            and any("Plazo nuevo" in n for c in ch for n in c.notes)
        ),
    ),
    (
        "duty moved to the other party",
        edit(
            5,
            "EL PROVEEDOR deberá guardar reserva de la información de LA EMPRESA",
            "LA EMPRESA deberá guardar reserva de la información de EL PROVEEDOR",
        ),
        lambda ch: any("de parte" in n for c in ch for n in c.notes),
    ),
    (
        "amount written only in words changed",
        edit(1, "MIL QUINIENTOS BALBOAS CON 00/100 (B/. 1,500.00)", "MIL SEISCIENTOS BALBOAS"),
        lambda ch: any("Monto" in n for c in ch for n in c.notes),
    ),
    (
        "duty word swapped for a synonym",
        edit(5, "deberá guardar", "tendrá la obligación de guardar"),
        lambda ch: not any(c.severity == "high" for c in ch),
    ),
]


def run() -> dict:
    rows = []
    for name, new, check in CASES:
        ok = bool(check(compare(doc(BASE), doc(new))))
        rows.append({"case": name, "pass": ok})
    return {"passed": sum(r["pass"] for r in rows), "total": len(rows), "cases": rows}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=1))
