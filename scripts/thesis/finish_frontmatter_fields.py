from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree


ROOT = Path(__file__).resolve().parents[2]
SOURCE = next(p for p in ROOT.glob("*.docx") if p.name.endswith(" - Bổ sung bìa và phần mở đầu.docx"))
OUTPUT = ROOT / f"{SOURCE.stem} - Hoàn thiện.docx"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML = "http://www.w3.org/XML/1998/namespace"
NS = {"w": W}


def qn(local):
    return f"{{{W}}}{local}"


def parse(data):
    return etree.fromstring(data)


def dump(root):
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def set_attr(node, name, value):
    node.set(qn(name), str(value))


def text_of(paragraph):
    return "".join(paragraph.xpath(".//w:t/text()", namespaces=NS))


def set_style(paragraph, style_id):
    ppr = paragraph.find("w:pPr", NS)
    if ppr is None:
        ppr = etree.Element(qn("pPr"))
        paragraph.insert(0, ppr)
    pstyle = ppr.find("w:pStyle", NS)
    if pstyle is None:
        pstyle = etree.Element(qn("pStyle"))
        ppr.insert(0, pstyle)
    set_attr(pstyle, "val", style_id)


def add_table_field(paragraph):
    ppr = paragraph.find("w:pPr", NS)
    if ppr is None:
        ppr = etree.Element(qn("pPr"))
        paragraph.insert(0, ppr)
    set_style(paragraph, "TOC1")

    spacing = ppr.find("w:spacing", NS)
    if spacing is None:
        spacing = etree.SubElement(ppr, qn("spacing"))
    for name, value in (("before", 0), ("after", 0), ("line", 276), ("lineRule", "auto")):
        set_attr(spacing, name, value)
    ind = ppr.find("w:ind", NS)
    if ind is None:
        ind = etree.SubElement(ppr, qn("ind"))
    set_attr(ind, "firstLine", 0)
    tabs = ppr.find("w:tabs", NS)
    if tabs is None:
        tabs = etree.SubElement(ppr, qn("tabs"))
    for old in list(tabs):
        tabs.remove(old)
    tab = etree.SubElement(tabs, qn("tab"))
    for name, value in (("val", "right"), ("leader", "dot"), ("pos", "8778")):
        set_attr(tab, name, value)

    for child in list(paragraph):
        if child is not ppr:
            paragraph.remove(child)

    begin_run = etree.SubElement(paragraph, qn("r"))
    begin = etree.SubElement(begin_run, qn("fldChar"))
    set_attr(begin, "fldCharType", "begin")
    set_attr(begin, "dirty", "true")

    instr_run = etree.SubElement(paragraph, qn("r"))
    instr = etree.SubElement(instr_run, qn("instrText"))
    instr.set(f"{{{XML}}}space", "preserve")
    instr.text = r' TOC \h \z \t "Table Caption,1" '

    separate_run = etree.SubElement(paragraph, qn("r"))
    separate = etree.SubElement(separate_run, qn("fldChar"))
    set_attr(separate, "fldCharType", "separate")

    text_run = etree.SubElement(paragraph, qn("r"))
    text = etree.SubElement(text_run, qn("t"))
    text.text = "(Danh mục bảng sẽ được cập nhật tự động khi mở Word.)"

    end_run = etree.SubElement(paragraph, qn("r"))
    end = etree.SubElement(end_run, qn("fldChar"))
    set_attr(end, "fldCharType", "end")


def fix_document(data):
    document = parse(data)
    placeholder = None
    for paragraph in document.xpath(".//w:body/w:p", namespaces=NS):
        if "CẦN CẬP NHẬT TỰ ĐỘNG SAU KHI BỔ SUNG BẢNG" in text_of(paragraph):
            placeholder = paragraph
            break
    if placeholder is None:
        raise ValueError("Không tìm thấy placeholder DANH MỤC BẢNG.")
    add_table_field(placeholder)
    return dump(document)


def fix_settings(data):
    settings = parse(data)
    update = settings.find("w:updateFields", NS)
    if update is None:
        update = etree.SubElement(settings, qn("updateFields"))
    set_attr(update, "val", "true")
    return dump(settings)


def main():
    with ZipFile(SOURCE, "r") as source:
        files = {name: source.read(name) for name in source.namelist()}
    files["word/document.xml"] = fix_document(files["word/document.xml"])
    files["word/settings.xml"] = fix_settings(files["word/settings.xml"])
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as target:
        for name, data in files.items():
            target.writestr(name, data)
    print(OUTPUT)


if __name__ == "__main__":
    main()
