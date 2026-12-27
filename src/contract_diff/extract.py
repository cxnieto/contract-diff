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
        from docx import Document

        doc = Document(p)
        rows = [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
        return "\n".join([para.text for para in doc.paragraphs] + rows)
    if suffix in {".txt", ".md", ""}:
        return p.read_text(encoding="utf-8", errors="replace")
    raise ValueError(f"Unsupported file type: {suffix}")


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
