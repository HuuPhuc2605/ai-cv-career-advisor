from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp cuối đã rà soát - Có sơ đồ cập nhật.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp cuối - Đã sửa liên kết danh mục hình.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}
q = lambda name: f"{{{W_NS}}}{name}"


def paragraph_text(paragraph: etree._Element) -> str:
    return "".join(paragraph.xpath(".//w:t/text()", namespaces=NS))


def style_name(paragraph: etree._Element) -> str:
    node = paragraph.find("./w:pPr/w:pStyle", namespaces=NS)
    return node.get(q("val"), "") if node is not None else ""


def set_hyperlink_style(run: etree._Element) -> None:
    rpr = run.find("./w:rPr", namespaces=NS)
    if rpr is None:
        rpr = etree.Element(q("rPr"))
        run.insert(0, rpr)
    rstyle = rpr.find("./w:rStyle", namespaces=NS)
    if rstyle is None:
        rstyle = etree.Element(q("rStyle"))
        rpr.insert(0, rstyle)
    rstyle.set(q("val"), "Hyperlink")


def make_page_run(page: str) -> etree._Element:
    run = etree.Element(q("r"))
    tab = etree.SubElement(run, q("tab"))
    text = etree.SubElement(run, q("t"))
    text.text = page
    return run


def add_caption_bookmark(paragraph: etree._Element, name: str, bookmark_id: int) -> None:
    # Keep the caption formatting intact and place the bookmark around its content.
    for node in list(paragraph):
        if node.tag in {q("bookmarkStart"), q("bookmarkEnd")} and (
            node.get(q("name")) == name or node.get(q("id")) == str(bookmark_id)
        ):
            paragraph.remove(node)

    start = etree.Element(q("bookmarkStart"))
    start.set(q("id"), str(bookmark_id))
    start.set(q("name"), name)
    end = etree.Element(q("bookmarkEnd"))
    end.set(q("id"), str(bookmark_id))

    ppr = paragraph.find("./w:pPr", namespaces=NS)
    insert_at = 1 if ppr is not None else 0
    paragraph.insert(insert_at, start)
    paragraph.append(end)


def link_list_entry(paragraph: etree._Element, anchor: str, page: str) -> None:
    ppr = paragraph.find("./w:pPr", namespaces=NS)
    content = [deepcopy(node) for node in list(paragraph) if node is not ppr]

    # Remove current content and preserve paragraph properties.
    for node in list(paragraph):
        if node is not ppr:
            paragraph.remove(node)

    hyperlink = etree.Element(q("hyperlink"))
    hyperlink.set(q("anchor"), anchor)
    hyperlink.set(q("history"), "1")

    has_page = False
    for node in content:
        if node.tag == q("r"):
            text = "".join(node.xpath(".//w:t/text()", namespaces=NS))
            if text.strip() and not text.strip().isdigit():
                set_hyperlink_style(node)
            if text.strip() == page:
                has_page = True
        hyperlink.append(node)

    if not has_page:
        hyperlink.append(make_page_run(page))
    paragraph.append(hyperlink)


def main() -> None:
    if not SOURCE.exists():
        raise FileNotFoundError(SOURCE)

    with ZipFile(SOURCE, "r") as zin:
        document = etree.fromstring(zin.read("word/document.xml"))
        body_paragraphs = document.xpath(".//w:body/w:p", namespaces=NS)

        figure_specs = {
            "3.1": ("Figure_3_1", "18"),
            "3.2": ("Figure_3_2", "20"),
            "3.3": ("Figure_3_3", "20"),
        }

        used_ids = [
            int(node.get(q("id")))
            for node in document.xpath(".//w:bookmarkStart", namespaces=NS)
            if (node.get(q("id")) or "").isdigit()
        ]
        next_id = max(used_ids, default=0) + 1

        for number, (anchor, page) in figure_specs.items():
            caption_prefix = f"Hình {number}:"
            list_paragraph = next(
                paragraph
                for paragraph in body_paragraphs
                if style_name(paragraph) == "TOC1"
                and paragraph_text(paragraph).startswith(caption_prefix)
            )
            caption_paragraph = next(
                paragraph
                for paragraph in body_paragraphs
                if style_name(paragraph) == "FigureCaption"
                and paragraph_text(paragraph).startswith(caption_prefix)
            )

            add_caption_bookmark(caption_paragraph, anchor, next_id)
            next_id += 1
            link_list_entry(list_paragraph, anchor, page)

        new_document = etree.tostring(
            document,
            xml_declaration=True,
            encoding="UTF-8",
            standalone="yes",
        )

        with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = new_document if item.filename == "word/document.xml" else zin.read(item.filename)
                zout.writestr(item, data)

    print("Wrote output report")
    print("Linked: Hình 3.1 -> Figure_3_1 (18)")
    print("Linked: Hình 3.2 -> Figure_3_2 (20)")
    print("Linked: Hình 3.3 -> Figure_3_3 (20)")


if __name__ == "__main__":
    main()
