from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree


ROOT = Path(__file__).resolve().parents[2]
SOURCE = next(p for p in ROOT.glob("*.docx") if p.name.endswith(" - Hoàn thiện.docx"))
OUTPUT = ROOT / f"{SOURCE.stem} - Bản nộp.docx"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}


def qn(local):
    return f"{{{W}}}{local}"


def main():
    with ZipFile(SOURCE, "r") as source:
        files = {name: source.read(name) for name in source.namelist()}
    settings = etree.fromstring(files["word/settings.xml"])
    update = settings.find("w:updateFields", NS)
    if update is None:
        update = etree.SubElement(settings, qn("updateFields"))
    update.set(qn("val"), "true")
    files["word/settings.xml"] = etree.tostring(
        settings, xml_declaration=True, encoding="UTF-8", standalone=True
    )
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as target:
        for name, data in files.items():
            target.writestr(name, data)
    print(OUTPUT)


if __name__ == "__main__":
    main()
