import json
import subprocess
import sys
from pathlib import Path

from docx import Document

from contract_diff.clauses import split_clauses
from contract_diff.cli import main
from contract_diff.compare import compare
from contract_diff.facts import extract, to_number
from contract_diff.llm import verify
from contract_diff.numwords import mismatches, words_to_number

EXAMPLES = Path(__file__).parents[1] / "examples"
OLD = (EXAMPLES / "lease_v1.txt").read_text(encoding="utf-8")
NEW = (EXAMPLES / "lease_v2.txt").read_text(encoding="utf-8")


def test_number_formats():
    assert to_number("1,500.00") == to_number("1.500,00") == to_number("1500") == 1500


def test_splits_spanish_ordinals_with_accents():
    titles = [c.title for c in split_clauses(OLD)]
    assert "DEPÓSITO" in titles and "JURISDICCIÓN" in titles


def test_paragraph_fallback_without_headings():
    clauses = split_clauses("Primer párrafo del acuerdo.\n\nSegundo párrafo.\n\nTercero.")
    assert [c.number for c in clauses] == ["p1", "p2", "p3"]


def test_facts():
    f = extract("EL ARRENDATARIO deberá pagar B/. 1,500.00 dentro de treinta (30) días desde el 1 de marzo de 2026.")
    assert f.money == (1500.0,) and f.durations == ((30, "days"),) and f.dates == ("2026-03-01",)
    assert f.duties == (("EL ARRENDATARIO", "must"),)


def test_lease_example_flags_what_matters():
    changes = compare(OLD, NEW)
    notes = " | ".join(n for c in changes for n in c.notes)
    assert "Monto: B/. 1,500 → B/. 1,650 (+10%)" in notes
    assert "renovación automática" in notes
    assert any(c.kind == "removed" and "DEPÓSITO" in c.label for c in changes)
    assert any(c.kind == "inconsistent" for c in changes)
    assert changes[0].severity == "high"


def test_renumbering_alone_is_minor():
    renumbered = OLD.replace("PRIMERA:", "1.").replace("SEGUNDA:", "2.")
    assert all(c.severity == "low" for c in compare(OLD, renumbered))


def test_negation_is_flagged():
    a = "PRIMERA: A. Texto.\nSEGUNDA: B. EL ARRENDATARIO podrá subarrendar.\nTERCERA: C. Fin."
    b = a.replace("podrá subarrendar", "no podrá subarrendar")
    (change,) = compare(a, b)
    assert change.severity == "high" and any("Negaciones" in n for n in change.notes)


def test_words_and_digits():
    assert words_to_number("dos mil trescientos cuarenta y cinco") == 2345
    assert mismatches("MIL SEISCIENTOS BALBOAS (B/. 1,500.00)")
    assert not mismatches("mil quinientos balboas (B/. 1,500.00)")


def test_summary_lines_are_checked_against_the_text():
    changes = compare(OLD, NEW)
    kept, dropped = verify(
        ["- [segunda] El canon sube de 1,500 a 1,650.", "- [segunda] El canon sube a 2,000.", "- [x] Inventado."],
        changes,
    )
    assert kept == ["- [segunda] El canon sube de 1,500 a 1,650."] and len(dropped) == 2


def test_cli_reports_and_docx(tmp_path):
    doc = Document()
    for line in NEW.splitlines():
        doc.add_paragraph(line)
    doc.save(tmp_path / "v2.docx")
    assert main([str(EXAMPLES / "lease_v1.txt"), str(tmp_path / "v2.docx"), "-o", str(tmp_path / "r.json")]) == 0
    rows = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert rows[0]["severity"] == "high"
    assert (
        main(
            [
                str(EXAMPLES / "lease_v1.txt"),
                str(EXAMPLES / "lease_v2.txt"),
                "--fail-on",
                "high",
                "-o",
                str(tmp_path / "r.html"),
            ]
        )
        == 1
    )
    assert "<del>" in (tmp_path / "r.html").read_text(encoding="utf-8")


def test_cli_bad_file(tmp_path, capsys):
    (tmp_path / "a.xyz").write_text("x")
    assert main([str(tmp_path / "a.xyz"), str(tmp_path / "a.xyz")]) == 2


def test_module_runs():
    out = subprocess.run([sys.executable, "-m", "contract_diff.cli", "-h"], capture_output=True, text=True)
    assert out.returncode == 0
