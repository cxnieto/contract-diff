"""Runs the optional summary with a real local model and counts how many lines survive the check."""

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from run_evals import cosmetic, material, pool, render  # noqa: E402

from contract_diff.compare import compare  # noqa: E402
from contract_diff.llm import summarize  # noqa: E402

model = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:7b"
root = Path(__file__).resolve().parents[1] / "examples"
pairs = [((root / "lease_v1.txt").read_text(encoding="utf-8"), (root / "lease_v2.txt").read_text(encoding="utf-8"))]
r = random.Random(3)
for _ in range(9):
    base = pool(r)
    new = list(base)
    material(r, new)
    material(r, new)
    new, numbered, _ = cosmetic(r, new)
    pairs.append((render(base), render(new, numbered)))
kept_total = dropped_total = errors = 0
samples = []
for old, new in pairs:
    try:
        kept, dropped = summarize(compare(old, new), model)
    except OSError:
        errors += 1
        continue
    kept_total += len(kept)
    dropped_total += len(dropped)
    samples.append({"kept": kept, "dropped": dropped})
result = {"model": model, "pairs": len(pairs), "kept": kept_total, "dropped": dropped_total, "timeouts": errors}
print("RESULT " + json.dumps(result, ensure_ascii=False))
print("SAMPLES " + json.dumps(samples[:3], ensure_ascii=False))
