"""The benchmark of run_evals.py when the new version comes back on paper. Needs contract-diff[scans]."""

import io
import json
import random
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from run_evals import cosmetic, material, pool, render

from contract_diff.compare import compare
from contract_diff.extract import read_text


def paper(text: str, file: Path, r: random.Random) -> None:
    """Prints the text and scans it a little crooked, with blur and compression."""
    font = ImageFont.truetype("LiberationSerif-Regular.ttf", 30)
    image, y = Image.new("RGB", (1654, 2339), "white"), 140
    draw = ImageDraw.Draw(image)
    for paragraph in text.split("\n"):
        line = ""
        for word in [*paragraph.split(), None]:
            if word is None or font.getlength(f"{line} {word}") > 1330:
                draw.text((160, y), line, font=font, fill=(20, 20, 30))
                y, line = y + 44, word or ""
            else:
                line = f"{line} {word}".strip()
    image = image.rotate(r.uniform(-2, 2), Image.Resampling.BICUBIC, fillcolor="white")
    out = io.BytesIO()
    image.filter(ImageFilter.GaussianBlur(0.8)).save(out, "JPEG", quality=60)
    Image.open(out).save(file, resolution=200)


def main(pairs: int) -> dict:
    r, caught, false_high, wrong = random.Random(7), 0, 0, []
    with tempfile.TemporaryDirectory() as folder:
        for _ in range(pairs):
            base = pool(r)
            new = list(base)
            changed, expect = material(r, new)
            new, numbered, _ = cosmetic(r, new)
            paper(render(new, numbered), Path(folder) / "new.pdf", r)
            hit = False
            for ch in compare(render(base), read_text(Path(folder) / "new.pdf")):
                on_target = (ch.new or ch.old).title.upper() == changed
                if expect in ("added", "removed"):
                    ok = on_target and ch.kind == expect
                else:
                    ok = on_target and ch.severity == "high" and any(n.startswith(expect) for n in ch.notes)
                hit = hit or ok
                if ch.severity == "high" and not on_target:
                    false_high += 1
                    wrong.append([ch.label, ch.notes])
            caught += hit
            if not hit:
                wrong.append(["missed", changed, expect])
    return {"pairs": pairs, "caught": caught, "false_review_flags": false_high, "wrong": wrong}


if __name__ == "__main__":
    result = main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    Path(__file__).with_name("results_scans.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1) + "\n", "utf-8"
    )
