from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

from docx import Document


ROOT = Path(__file__).resolve().parents[2]
REPORT = max(
    [p for p in ROOT.glob("*.docx") if p.name.lower() != "rubric.docx" and not p.name.startswith("~$")],
    key=lambda p: p.stat().st_mtime,
)


def main() -> None:
    doc = Document(REPORT)
    text_parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            text_parts.extend(cell.text for cell in row.cells)
    joined = "\n".join(text_parts)

    forbidden = [
        "not_bằng chứngd",
        "exact_điểm",
        "semantic_điểm",
        "final_điểm",
        "cảnh báos",
        "evaluator_matching.py",
        "cafold",
        "điểm điểm",
        "CVISION",
        "CVision AI",
        "Cvision",
        "SMTP/Email Provide",
        "[CẦN BỔ SUNG]",
    ]
    print(f"REPORT={REPORT.name}")
    for term in forbidden:
        print(f"FORBIDDEN {term!r}: {joined.count(term)}")
    print("FORMULA_MARKERS", joined.count("(2.1)"), joined.count("(3.1)"))
    print("FIGURE_CAPTIONS", sum(1 for p in doc.paragraphs if p.text.startswith("Hình ")))
    with ZipFile(REPORT) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
        print("TOC_VISIBLE_CONTENTS", "Contents</w:t>" in xml)
        print("OMML_COUNT", xml.count("oMath"))
        print("SECTION_COUNT", len(doc.sections))
        print("IMAGE_COUNT", len([name for name in archive.namelist() if name.startswith("word/media/")]))


if __name__ == "__main__":
    main()
