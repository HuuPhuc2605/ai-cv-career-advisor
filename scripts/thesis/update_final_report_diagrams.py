from __future__ import annotations

import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp cuối đã rà soát.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp cuối đã rà soát - Có sơ đồ cập nhật.docx"
RENDERED = ROOT / "Diagram" / "rendered"
FINAL = RENDERED / "final"


DIAGRAM_IMAGES = {
    "word/media/image2.png": FINAL / "use-case-overview.png",
    "word/media/image3.png": FINAL / "C1-Context Diagram, C2-Container Diagram.png",
    "word/media/image5.png": RENDERED / "activity-document-processing.png",
    "word/media/image6.png": RENDERED / "sequence-document-processing.png",
    "word/media/image7.png": RENDERED / "activity-cv-matching.png",
    "word/media/image8.png": RENDERED / "sequence-cv-matching.png",
    "word/media/image9.png": RENDERED / "activity-workflow-orchestration.png",
    "word/media/image10.png": RENDERED / "sequence-workflow-orchestration.png",
    "word/media/image11.png": RENDERED / "activity-account-management.png",
    "word/media/image12.png": RENDERED / "activity-admin-audit.png",
    "word/media/image13.png": RENDERED / "activity-advisor-chat.png",
    "word/media/image14.png": RENDERED / "activity-authentication.png",
    "word/media/image15.png": RENDERED / "activity-cv-builder-export.png",
    "word/media/image16.png": RENDERED / "activity-data-deletion.png",
    "word/media/image17.png": RENDERED / "activity-github-evidence.png",
    "word/media/image18.png": RENDERED / "activity-github-link.png",
    "word/media/image19.png": RENDERED / "activity-history.png",
    "word/media/image20.png": RENDERED / "activity-public-demo.png",
    "word/media/image21.png": RENDERED / "sequence-account-management.png",
    "word/media/image22.png": RENDERED / "sequence-admin-audit.png",
    "word/media/image23.png": RENDERED / "sequence-advisor-chat.png",
    "word/media/image24.png": RENDERED / "sequence-authentication.png",
    "word/media/image25.png": RENDERED / "sequence-cv-builder-export.png",
    "word/media/image26.png": RENDERED / "sequence-data-deletion.png",
    "word/media/image27.png": RENDERED / "sequence-github-evidence.png",
    "word/media/image28.png": RENDERED / "sequence-github-link.png",
    "word/media/image29.png": RENDERED / "sequence-history.png",
    "word/media/image30.png": RENDERED / "sequence-public-demo.png",
}


def main() -> None:
    if not INPUT.exists():
        raise FileNotFoundError(INPUT)
    replacements = {name: path.read_bytes() for name, path in DIAGRAM_IMAGES.items()}
    with ZipFile(INPUT, "r") as zin, ZipFile(OUTPUT, "w", ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            zout.writestr(info, replacements.get(info.filename, zin.read(info.filename)))
    print(f"Updated {len(replacements)} embedded diagram images")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()
