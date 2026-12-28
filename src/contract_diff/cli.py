import argparse
import json
import sys
from pathlib import Path

from .compare import compare
from .extract import read_text
from .report import markdown, page


def serve(folder: str) -> int:
    try:
        from .server import home, mcp
    except ModuleNotFoundError:
        print('the server needs one more package: pip install "contract-diff[mcp]"', file=sys.stderr)
        return 2
    home[0] = Path(folder)
    mcp.run()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["serve"]:
        return serve(argv[1] if len(argv) > 1 else ".")
    p = argparse.ArgumentParser(
        prog="contract-diff",
        description="Compare two versions of a contract.",
        epilog="contract-diff serve FOLDER answers the same questions to an assistant over MCP.",
    )
    p.add_argument("old", help="previous version (.pdf, .docx, .txt)")
    p.add_argument("new", help="new version")
    p.add_argument("-o", "--out", help="write an HTML (.html), Markdown (.md) or JSON (.json) report")
    p.add_argument("--summary", action="store_true", help="add a summary from a local Ollama model")
    p.add_argument("--model", default="qwen2.5:7b")
    p.add_argument("--fail-on", choices=["high", "medium", "low"], help="exit 1 if a change of this level or higher")
    a = p.parse_args(argv)
    try:
        changes = compare(read_text(a.old), read_text(a.new))
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    summary = None
    if a.summary:
        from .llm import summarize

        try:
            summary, dropped = summarize(changes, a.model)
            if dropped:
                print(f"{len(dropped)} summary lines dropped: no clause or numbers not in the text", file=sys.stderr)
        except OSError as e:
            print(f"summary skipped: {e}", file=sys.stderr)
    old_name, new_name = Path(a.old).name, Path(a.new).name
    if a.out and a.out.endswith(".html"):
        Path(a.out).write_text(page(changes, old_name, new_name, summary), encoding="utf-8")
    elif a.out and a.out.endswith(".json"):
        rows = [{"kind": c.kind, "severity": c.severity, "clause": c.label, "notes": c.notes} for c in changes]
        Path(a.out).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        text = markdown(changes, old_name, new_name, summary)
        Path(a.out).write_text(text, encoding="utf-8") if a.out else print(text)
    if a.out:
        print(f"{len(changes)} changes → {a.out}")
    levels = {"high": 0, "medium": 1, "low": 2}
    if a.fail_on and any(levels[c.severity] <= levels[a.fail_on] for c in changes):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
