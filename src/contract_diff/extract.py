from pathlib import Path


def read_text(path: str | Path) -> str:
    """Plain text from a .pdf, .docx, .txt or .md file."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        text = "\n".join(page.extract_text() or "" for page in PdfReader(p).pages)
        if not text.strip():
            raise ValueError(f"{p.name} has no text layer (scanned PDF). Run OCR first.")
        return text
    if suffix == ".docx":
        from docx import Document

        doc = Document(p)
        rows = [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
        return "\n".join([para.text for para in doc.paragraphs] + rows)
    if suffix in {".txt", ".md", ""}:
        return p.read_text(encoding="utf-8", errors="replace")
    raise ValueError(f"Unsupported file type: {suffix}")
