import sys
from pathlib import Path

IMAGES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def read_text(path: str | Path) -> str:
    """Plain text from a .pdf, .docx, .txt or .md file. Scans and photos need contract-diff[scans]."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        text = "\n".join(page.extract_text() or "" for page in PdfReader(p).pages)
        if not text.strip():
            return _scan(p)
        return text
    if suffix in IMAGES:
        return _scan(p)
    if suffix == ".docx":
        return _docx(p)
    if suffix in {".txt", ".md", ""}:
        return p.read_text(encoding="utf-8", errors="replace")
    raise ValueError(f"Unsupported file type: {suffix}")


def _docx(path: Path) -> str:
    """Paragraphs and tables in the order of the page. Tracked changes are read as if they were accepted."""
    from docx import Document
    from docx.oxml.ns import qn

    body = Document(path).element.body
    paragraph, removed = qn("w:p"), {qn("w:del"), qn("w:moveFrom")}
    skip = removed | {"{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"}
    marks = {qn("w:tab"): "\t", qn("w:br"): "\n", qn("w:cr"): "\n", qn("w:noBreakHyphen"): "-"}

    def pieces(node):
        for child in node:
            if child.tag in skip or child.tag == paragraph:
                continue
            if child.tag == qn("w:t"):
                yield child.text or ""
            elif child.tag in marks and node.tag == qn("w:r"):
                yield marks[child.tag]
            else:
                yield from pieces(child)

    if next(body.iter(*removed, qn("w:ins")), None) is not None:
        print(f"{path.name} has tracked changes: they are read as if they were accepted", file=sys.stderr)
    hidden = {p for tag in skip for old in body.iter(tag) for p in old.iter(paragraph)}
    return "\n".join("".join(pieces(p)) for p in body.iter(paragraph) if p not in hidden)


def _scan(path: Path) -> str:
    try:
        from legible import read
    except ImportError as e:
        raise ValueError(f"{path.name} is a scan. To read it: pip install contract-diff[scans]") from e
    scan = read(path)
    if scan.sure < 0.8:
        raise ValueError(f"{path.name} is a scan that can't be read well enough to compare ({scan.sure:.0%} sure)")
    print(f"{path.name} is a scan: compare the numbers with the paper before you rely on them", file=sys.stderr)
    return scan.text
