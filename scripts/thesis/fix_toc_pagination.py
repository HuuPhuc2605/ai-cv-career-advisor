from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree


ROOT = Path(__file__).resolve().parents[2]
SOURCE = next(ROOT.glob("*Activity đã sửa.docx"))
OUTPUT = ROOT / f"{SOURCE.stem} - Đã hoàn thiện mục lục.docx"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"w": W, "r": R}
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"


def qn(local):
    return f"{{{W}}}{local}"


def parse_xml(data):
    return etree.fromstring(data)


def xml_bytes(root):
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def child(parent, tag):
    return parent.find(f"w:{tag}", NS)


def ensure_child(parent, tag):
    node = child(parent, tag)
    if node is None:
        node = etree.SubElement(parent, qn(tag))
    return node


def set_attr(node, name, value):
    node.set(qn(name), str(value))


def set_style_outline(styles, style_id, level, size_half_points, italic=False):
    style = styles.xpath(f"./w:style[@w:styleId='{style_id}']", namespaces=NS)[0]
    ppr = ensure_child(style, "pPr")
    outline = ensure_child(ppr, "outlineLvl")
    set_attr(outline, "val", level)
    ind = ensure_child(ppr, "ind")
    set_attr(ind, "firstLine", 0)

    rpr = ensure_child(style, "rPr")
    rfonts = ensure_child(rpr, "rFonts")
    for attr in ("ascii", "hAnsi", "eastAsia"):
        rfonts.set(qn(f"{attr}"), "Times New Roman")
    size = ensure_child(rpr, "sz")
    set_attr(size, "val", size_half_points)
    if italic:
        if rpr.find("w:i", NS) is None:
            etree.SubElement(rpr, qn("i"))
    else:
        if rpr.find("w:i", NS) is not None:
            rpr.remove(rpr.find("w:i", NS))


def ensure_toc_style(styles, style_id, name, left_twips):
    style = styles.xpath(f"./w:style[@w:styleId='{style_id}']", namespaces=NS)
    if style:
        style = style[0]
    else:
        style = etree.SubElement(styles, qn("style"))
        style.set(qn("type"), "paragraph")
        style.set(qn("styleId"), style_id)
        name_node = etree.SubElement(style, qn("name"))
        name_node.set(qn("val"), name)
        based_on = etree.SubElement(style, qn("basedOn"))
        based_on.set(qn("val"), "Normal")

    name_node = ensure_child(style, "name")
    set_attr(name_node, "val", name)
    ppr = ensure_child(style, "pPr")
    spacing = ensure_child(ppr, "spacing")
    set_attr(spacing, "before", 0)
    set_attr(spacing, "after", 0)
    set_attr(spacing, "line", 276)
    set_attr(spacing, "lineRule", "auto")
    ind = ensure_child(ppr, "ind")
    set_attr(ind, "left", left_twips)
    set_attr(ind, "firstLine", 0)
    tabs = ensure_child(ppr, "tabs")
    for old in list(tabs):
        tabs.remove(old)
    tab = etree.SubElement(tabs, qn("tab"))
    tab.set(qn("val"), "right")
    tab.set(qn("leader"), "dot")
    tab.set(qn("pos"), "8778")
    rpr = ensure_child(style, "rPr")
    rfonts = ensure_child(rpr, "rFonts")
    for attr in ("ascii", "hAnsi", "eastAsia"):
        rfonts.set(qn(attr), "Times New Roman")
    size = ensure_child(rpr, "sz")
    set_attr(size, "val", 26)
    return style


def fix_styles(data):
    styles = parse_xml(data)
    set_style_outline(styles, "Heading11", 0, 28, italic=False)
    set_style_outline(styles, "Heading21", 1, 26, italic=False)
    set_style_outline(styles, "Heading3", 2, 26, italic=True)
    ensure_toc_style(styles, "TOC1", "toc 1", 0)
    ensure_toc_style(styles, "TOC2", "toc 2", 360)
    ensure_toc_style(styles, "TOC3", "toc 3", 720)
    return xml_bytes(styles)


def fix_settings(data):
    settings = parse_xml(data)
    update = settings.find("w:updateFields", NS)
    if update is None:
        update = etree.Element(qn("updateFields"))
        update.set(qn("val"), "true")
        settings.append(update)
    else:
        update.set(qn("val"), "true")
    return xml_bytes(settings)


def mark_toc_dirty(document):
    for instr in document.xpath(".//w:instrText", namespaces=NS):
        if "TOC" not in (instr.text or ""):
            continue
        paragraph = instr.getparent()
        while paragraph is not None and paragraph.tag != qn("p"):
            paragraph = paragraph.getparent()
        if paragraph is None:
            continue
        begin = paragraph.xpath(".//w:fldChar[@w:fldCharType='begin']", namespaces=NS)
        if begin:
            begin[0].set(qn("dirty"), "true")


def fix_sections(document):
    sections = document.xpath(".//w:sectPr", namespaces=NS)
    if len(sections) != 3:
        raise ValueError(f"Expected 3 sections, found {len(sections)}")
    formats = [None, ("lowerRoman", "1"), ("decimal", "1")]
    for section, spec in zip(sections, formats):
        for old in section.findall("w:pgNumType", NS):
            section.remove(old)
        if spec is not None:
            fmt, start = spec
            pg = etree.SubElement(section, qn("pgNumType"))
            pg.set(qn("fmt"), fmt)
            pg.set(qn("start"), start)


def fix_document(data):
    document = parse_xml(data)
    mark_toc_dirty(document)
    fix_sections(document)
    return xml_bytes(document)


def fix_footer(data, show_page):
    footer = parse_xml(data)
    paragraphs = footer.xpath("./w:p", namespaces=NS)
    if not paragraphs:
        paragraphs = [etree.SubElement(footer, qn("p"))]
    paragraph = paragraphs[0]
    ppr = paragraph.find("w:pPr", NS)
    if ppr is None:
        ppr = etree.Element(qn("pPr"))
        paragraph.insert(0, ppr)
    jc = ppr.find("w:jc", NS)
    if jc is None:
        jc = etree.SubElement(ppr, qn("jc"))
    jc.set(qn("val"), "center")

    for p in paragraphs:
        for run in p.xpath("./w:r", namespaces=NS):
            rpr = run.find("w:rPr", NS)
            if rpr is None:
                rpr = etree.Element(qn("rPr"))
                run.insert(0, rpr)
            fonts = rpr.find("w:rFonts", NS)
            if fonts is None:
                fonts = etree.SubElement(rpr, qn("rFonts"))
            for attr in ("ascii", "hAnsi", "eastAsia"):
                fonts.set(qn(attr), "Times New Roman")
            size = rpr.find("w:sz", NS)
            if size is None:
                size = etree.SubElement(rpr, qn("sz"))
            size.set(qn("val"), "24")

    has_page = bool(footer.xpath(".//w:instrText[contains(., 'PAGE')]", namespaces=NS))
    if show_page and not has_page:
        run = etree.SubElement(paragraph, qn("r"))
        rpr = etree.SubElement(run, qn("rPr"))
        fonts = etree.SubElement(rpr, qn("rFonts"))
        for attr in ("ascii", "hAnsi", "eastAsia"):
            fonts.set(qn(attr), "Times New Roman")
        size = etree.SubElement(rpr, qn("sz"))
        size.set(qn("val"), "24")
        begin = etree.SubElement(run, qn("fldChar"))
        begin.set(qn("fldCharType"), "begin")
        run2 = etree.SubElement(paragraph, qn("r"))
        instr = etree.SubElement(run2, qn("instrText"))
        instr.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        instr.text = " PAGE "
        run3 = etree.SubElement(paragraph, qn("r"))
        separate = etree.SubElement(run3, qn("fldChar"))
        separate.set(qn("fldCharType"), "separate")
        run4 = etree.SubElement(paragraph, qn("r"))
        text = etree.SubElement(run4, qn("t"))
        text.text = "1"
        run5 = etree.SubElement(paragraph, qn("r"))
        end = etree.SubElement(run5, qn("fldChar"))
        end.set(qn("fldCharType"), "end")
    if not show_page:
        for node in list(footer.xpath(".//w:instrText[contains(., 'PAGE')]/..", namespaces=NS)):
            parent = node.getparent()
            if parent is not None:
                parent.remove(node)
    return xml_bytes(footer)


def main():
    with ZipFile(SOURCE, "r") as zin:
        files = {name: zin.read(name) for name in zin.namelist()}

    files["word/styles.xml"] = fix_styles(files["word/styles.xml"])
    files["word/settings.xml"] = fix_settings(files["word/settings.xml"])
    files["word/document.xml"] = fix_document(files["word/document.xml"])
    files["word/footer1.xml"] = fix_footer(files["word/footer1.xml"], False)
    files["word/footer2.xml"] = fix_footer(files["word/footer2.xml"], True)
    files["word/footer3.xml"] = fix_footer(files["word/footer3.xml"], True)

    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)
    print(OUTPUT)


if __name__ == "__main__":
    main()
