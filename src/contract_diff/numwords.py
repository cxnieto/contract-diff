"""Numbers in words, as contracts write them: 'mil quinientos balboas (B/. 1,500.00)' or 'thirty days'."""

import re

from .clauses import normalize

NUMBER = r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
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
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}  # fmt: skip
SCALES = {
    "hundred": 100, "mil": 1_000, "thousand": 1_000, "millon": 1_000_000, "millones": 1_000_000, "million": 1_000_000,
}  # fmt: skip
WORD = "|".join(sorted(SMALL.keys() | SCALES.keys() | {"y", "and"}, key=len, reverse=True))
PAIR = re.compile(
    rf"\b((?:(?:{WORD})\s+)*(?:{WORD}))\s+(?:balboas?|dolares)(?:\s+con\s+\d{{2}}/100)?\s*(?:b/\.?|us\$|\$|usd)?\s*({NUMBER})"
)
COUNTED = re.compile(
    rf"\b((?:(?:{WORD})[\s-]+)*(?:{WORD}))\s+(?:de\s+)?"
    r"(balboas?|dolares|dollars|usd|por ciento|percent|(?:business |working |calendar )?"
    r"(?:dias?|semanas?|mes(?:es)?|anos?|horas?|days?|weeks?|months?|years?|hours?))\b"
    r"(?!\s*(?:con\s+\d{2}/100)?\s*\(?\s*(?:b/\.?|us\$|\$|usd)?\s*\d)"
)


def to_number(raw: str) -> float:
    """'1,500.00', '1.500,00', '1500' and '30' all become numbers."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", raw):
        return float(raw.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+,\d{1,2}", raw):
        return float(raw.replace(",", "."))
    return float(raw.replace(",", ""))


def words_to_number(words: str) -> int | None:
    total = current = 0
    seen = False
    for w in re.split(r"[\s-]+", words):
        if w in ("y", "and"):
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


def in_digits(text: str) -> str:
    """Normalized text with 'treinta dias' as '30 dias'. What already has its digits next to it stays as it is."""

    def digits(match: re.Match) -> str:
        value = words_to_number(match[1])
        unit = "usd" if match[2] == "dollars" else match[2]
        return match[0] if value is None else f"{value} {unit}"

    return COUNTED.sub(digits, text)


def mismatches(text: str) -> list[str]:
    """Amounts whose words and digits disagree, e.g. 'mil seiscientos balboas (B/. 1,500.00)'."""
    out = []
    for words, digits in PAIR.findall(normalize(text)):
        said = words_to_number(words)
        written = to_number(digits)
        if said is not None and abs(said - int(written)) >= 1:
            out.append(f"El monto en letras ({said:,}) no coincide con el número ({written:,.2f})")
    return out
