"""Spanish amounts in words, as contracts write them: 'mil quinientos balboas (B/. 1,500.00)'."""

import re

from .clauses import normalize
from .facts import NUMBER, to_number

SMALL = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21,
    "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
    "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
    "doscientos": 200, "doscientas": 200, "trescientos": 300, "trescientas": 300, "cuatrocientos": 400,
    "cuatrocientas": 400, "quinientos": 500, "quinientas": 500, "seiscientos": 600, "seiscientas": 600,
    "setecientos": 700, "setecientas": 700, "ochocientos": 800, "ochocientas": 800, "novecientos": 900,
    "novecientas": 900,
}  # fmt: skip
SCALES = {"mil": 1_000, "millon": 1_000_000, "millones": 1_000_000}
WORD = "|".join(sorted(SMALL.keys() | SCALES.keys() | {"y"}, key=len, reverse=True))
PAIR = re.compile(
    rf"\b((?:(?:{WORD})\s+)*(?:{WORD}))\s+(?:balboas?|dolares)(?:\s+con\s+\d{{2}}/100)?\s*(?:b/\.?|us\$|\$|usd)?\s*({NUMBER})"
)


def words_to_number(words: str) -> int | None:
    total = current = 0
    seen = False
    for w in words.split():
        if w == "y":
            continue
        if w in SMALL:
            current += SMALL[w]
            seen = True
        elif w in SCALES:
            current = max(current, 1) * SCALES[w]
            if SCALES[w] >= 1_000_000:
                total += current
                current = 0
            seen = True
        else:
            return None
    return total + current if seen else None


def mismatches(text: str) -> list[str]:
    """Amounts whose words and digits disagree, e.g. 'mil seiscientos balboas (B/. 1,500.00)'."""
    out = []
    for words, digits in PAIR.findall(normalize(text)):
        said = words_to_number(words)
        written = to_number(digits)
        if said is not None and abs(said - int(written)) >= 1:
            out.append(f"El monto en letras ({said:,}) no coincide con el número ({written:,.2f})")
    return out
