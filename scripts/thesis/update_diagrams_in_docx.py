from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Sơ đồ đã kiểm tra - Bản nộp.docx"
RENDERED = ROOT / "Diagram" / "rendered"


DIAGRAM_IMAGES = {
    5: "activity-document-processing",
    6: "sequence-document-processing",
    7: "activity-cv-matching",
    8: "sequence-cv-matching",
    9: "activity-workflow-orchestration",
    10: "sequence-workflow-orchestration",
    11: "activity-account-management",
    12: "activity-admin-audit",
    13: "activity-advisor-chat",
    14: "activity-authentication",
    15: "activity-cv-builder-export",
    16: "activity-data-deletion",
    17: "activity-github-evidence",
    18: "activity-github-link",
    19: "activity-history",
    20: "activity-public-demo",
    21: "sequence-account-management",
    22: "sequence-admin-audit",
    23: "sequence-advisor-chat",
    24: "sequence-authentication",
    25: "sequence-cv-builder-export",
    26: "sequence-data-deletion",
    27: "sequence-github-evidence",
    28: "sequence-github-link",
    29: "sequence-history",
    30: "sequence-public-demo",
}


def main() -> None:
    if not INPUT.exists():
        raise FileNotFoundError(INPUT)
    replacements = {
        f"word/media/image{number}.png": (RENDERED / f"{stem}.png").read_bytes()
        for number, stem in DIAGRAM_IMAGES.items()
    }
    with ZipFile(INPUT, "r") as zin, ZipFile(OUTPUT, "w", ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = replacements.get(info.filename, zin.read(info.filename))
            zout.writestr(info, data)
    print(f"Updated {len(replacements)} diagram images")


if __name__ == "__main__":
    main()
