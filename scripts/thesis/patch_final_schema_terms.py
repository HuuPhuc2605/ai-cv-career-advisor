from __future__ import annotations

from pathlib import Path

from docx import Document


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp cuối đã rà soát - Có sơ đồ cập nhật.docx"


def main() -> None:
    doc = Document(REPORT)
    changed = 0
    for paragraph in doc.paragraphs:
        if "responsibilities, bằng chứng, sourceSegments" in paragraph.text:
            paragraph.text = paragraph.text.replace("responsibilities, bằng chứng, sourceSegments", "responsibilities, evidence, sourceSegments")
            changed += 1
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    if "responsibilities, bằng chứng, sourceSegments" in paragraph.text:
                        paragraph.text = paragraph.text.replace("responsibilities, bằng chứng, sourceSegments", "responsibilities, evidence, sourceSegments")
                        changed += 1
    doc.save(REPORT)
    print(f"changed={changed}")


if __name__ == "__main__":
    main()
