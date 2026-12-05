from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree


ROOT = Path(__file__).resolve().parents[2]
SOURCE = next(
    p for p in ROOT.glob("*.docx") if p.name.endswith(" - Đã hoàn thiện mục lục.docx")
)
OUTPUT = ROOT / f"{SOURCE.stem} - Đã đánh mục lục hình.docx"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML = "http://www.w3.org/XML/1998/namespace"
NS = {"w": W}


def qn(local):
    return f"{{{W}}}{local}"


def parse_xml(data):
    return etree.fromstring(data)


def xml_bytes(root):
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def set_attr(node, name, value):
    node.set(qn(name), str(value))


def ensure_child(parent, tag):
    node = parent.find(f"w:{tag}", NS)
    if node is None:
        node = etree.SubElement(parent, qn(tag))
    return node


def add_font(rpr, size=24, italic=False, bold=False):
    fonts = etree.SubElement(rpr, qn("rFonts"))
    for attr in ("ascii", "hAnsi", "eastAsia"):
        fonts.set(qn(attr), "Times New Roman")
    size_node = etree.SubElement(rpr, qn("sz"))
    set_attr(size_node, "val", size)
    if italic:
        etree.SubElement(rpr, qn("i"))
    if bold:
        etree.SubElement(rpr, qn("b"))


def build_caption_style(style_id, name, italic=False):
    style = etree.Element(qn("style"))
    style.set(qn("type"), "paragraph")
    style.set(qn("customStyle"), "1")
    style.set(qn("styleId"), style_id)
    name_node = etree.SubElement(style, qn("name"))
    set_attr(name_node, "val", name)
    based_on = etree.SubElement(style, qn("basedOn"))
    set_attr(based_on, "val", "Normal")
    qformat = etree.SubElement(style, qn("qFormat"))

    ppr = etree.SubElement(style, qn("pPr"))
    keep_next = etree.SubElement(ppr, qn("keepNext"))
    spacing = etree.SubElement(ppr, qn("spacing"))
    set_attr(spacing, "before", 60)
    set_attr(spacing, "after", 120)
    set_attr(spacing, "line", 276)
    set_attr(spacing, "lineRule", "auto")
    ind = etree.SubElement(ppr, qn("ind"))
    set_attr(ind, "firstLine", 0)
    jc = etree.SubElement(ppr, qn("jc"))
    set_attr(jc, "val", "center")

    rpr = etree.SubElement(style, qn("rPr"))
    add_font(rpr, size=24, italic=italic)
    return style


def fix_styles(data):
    styles = parse_xml(data)
    for style_id, name, italic in (
        ("FigureCaption", "Figure Caption", True),
        ("TableCaption", "Table Caption", False),
    ):
        old = styles.xpath(f"./w:style[@w:styleId='{style_id}']", namespaces=NS)
        if old:
            styles.remove(old[0])
        styles.append(build_caption_style(style_id, name, italic=italic))
    return xml_bytes(styles)


def paragraph_text(paragraph):
    return "".join(paragraph.xpath(".//w:t/text()", namespaces=NS))


def set_paragraph_style(paragraph, style_id):
    ppr = paragraph.find("w:pPr", NS)
    if ppr is None:
        ppr = etree.Element(qn("pPr"))
        paragraph.insert(0, ppr)
    pstyle = ppr.find("w:pStyle", NS)
    if pstyle is None:
        pstyle = etree.Element(qn("pStyle"))
        ppr.insert(0, pstyle)
    set_attr(pstyle, "val", style_id)


def add_toc_field(paragraph, instruction, fallback):
    ppr = paragraph.find("w:pPr", NS)
    if ppr is None:
        ppr = etree.Element(qn("pPr"))
        paragraph.insert(0, ppr)
    set_paragraph_style(paragraph, "TOC1")

    spacing = ppr.find("w:spacing", NS)
    if spacing is None:
        spacing = etree.SubElement(ppr, qn("spacing"))
    set_attr(spacing, "before", 0)
    set_attr(spacing, "after", 0)
    set_attr(spacing, "line", 276)
    set_attr(spacing, "lineRule", "auto")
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
    set_attr(tab, "val", "right")
    set_attr(tab, "leader", "dot")
    set_attr(tab, "pos", "8778")

    for child in list(paragraph):
        if child is not ppr:
            paragraph.remove(child)

    run_begin = etree.SubElement(paragraph, qn("r"))
    begin = etree.SubElement(run_begin, qn("fldChar"))
    set_attr(begin, "fldCharType", "begin")
    set_attr(begin, "dirty", "true")

    run_instr = etree.SubElement(paragraph, qn("r"))
    instr = etree.SubElement(run_instr, qn("instrText"))
    instr.set(f"{{{XML}}}space", "preserve")
    instr.text = f" {instruction} "

    run_sep = etree.SubElement(paragraph, qn("r"))
    separate = etree.SubElement(run_sep, qn("fldChar"))
    set_attr(separate, "fldCharType", "separate")

    run_text = etree.SubElement(paragraph, qn("r"))
    text = etree.SubElement(run_text, qn("t"))
    text.text = fallback

    run_end = etree.SubElement(paragraph, qn("r"))
    end = etree.SubElement(run_end, qn("fldChar"))
    set_attr(end, "fldCharType", "end")


def fix_document(data):
    document = parse_xml(data)
    body = document.find("w:body", NS)
    figure_count = 0
    table_count = 0
    figure_placeholder = None

    for paragraph in body.xpath("./w:p", namespaces=NS):
        text = paragraph_text(paragraph).strip()
        if text.startswith("Hình "):
            set_paragraph_style(paragraph, "FigureCaption")
            figure_count += 1
        elif text.startswith("Bảng "):
            set_paragraph_style(paragraph, "TableCaption")
            table_count += 1
        elif "CẦN CẬP NHẬT TỰ ĐỘNG SAU KHI BỔ SUNG HÌNH" in text:
            figure_placeholder = paragraph

    if figure_placeholder is None:
        raise ValueError("Không tìm thấy vị trí DANH MỤC HÌNH để chèn trường tự động.")
    if figure_count == 0:
        raise ValueError("Không tìm thấy chú thích hình bắt đầu bằng 'Hình '.")

    add_toc_field(
        figure_placeholder,
        r'TOC \h \z \t "Figure Caption,1"',
        "(Danh mục hình sẽ được cập nhật tự động khi mở Word.)",
    )
    return xml_bytes(document), figure_count, table_count


def fix_settings(data):
    settings = parse_xml(data)
    update = settings.find("w:updateFields", NS)
    if update is None:
        update = etree.SubElement(settings, qn("updateFields"))
    set_attr(update, "val", "true")
    return xml_bytes(settings)


def main():
    with ZipFile(SOURCE, "r") as zin:
        files = {name: zin.read(name) for name in zin.namelist()}

    files["word/styles.xml"] = fix_styles(files["word/styles.xml"])
    document, figure_count, table_count = fix_document(files["word/document.xml"])
    files["word/document.xml"] = document
    files["word/settings.xml"] = fix_settings(files["word/settings.xml"])

    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)

    print(f"{OUTPUT}")
    print(f"figure_captions={figure_count}; table_captions={table_count}")


if __name__ == "__main__":
    main()
