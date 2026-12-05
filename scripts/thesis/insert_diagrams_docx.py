from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph
from PIL import Image


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Báo cáo khóa luận - Hoàn chỉnh.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn chỉnh - Có sơ đồ.docx"
RENDERED = ROOT / ".tools" / "drawio" / "rendered"


MAIN_DIAGRAMS = [
    (
        "3.2.1. Tác nhân và ca sử dụng chính",
        "UseCase/use-case-overview.png",
        "3.1",
        "Sơ đồ Use Case tổng quát của hệ thống Cvision",
    ),
    (
        "3.3. Kiến trúc tổng thể và phân rã service",
        "C4/C1-Context Diagram, C2-Container Diagram.png",
        "3.2",
        "Sơ đồ bối cảnh và container của Cvision",
    ),
    (
        "3.3. Kiến trúc tổng thể và phân rã service",
        "C4/C3-Component Diagram.png",
        "3.3",
        "Sơ đồ component của hệ thống Cvision",
    ),
    (
        "3.5.2. Pipeline trích xuất có cấu trúc",
        "Activity/activity-document-processing.png",
        "3.4",
        "Activity xử lý và trích xuất CV/JD",
    ),
    (
        "3.5.2. Pipeline trích xuất có cấu trúc",
        "Sequences/sequence-document-processing.png",
        "3.5",
        "Sequence xử lý tài liệu và phát kết quả cv.parsed",
    ),
    (
        "3.6. Phương pháp matching và Skill Gap",
        "Activity/activity-cv-matching.png",
        "3.6",
        "Activity đối chiếu CV với JD hoặc nghề nghiệp",
    ),
    (
        "3.6.4. Tính score và sinh Skill Gap",
        "Sequences/sequence-cv-matching.png",
        "3.7",
        "Sequence matching CV với JD/nghề nghiệp và sinh evidence",
    ),
    (
        "3.8. Độ tin cậy, bảo mật và quản lý lỗi",
        "Activity/activity-workflow-orchestration.png",
        "3.8",
        "Activity điều phối workflow, retry và trạng thái job",
    ),
    (
        "3.8. Độ tin cậy, bảo mật và quản lý lỗi",
        "Sequences/sequence-workflow-orchestration.png",
        "3.9",
        "Sequence điều phối workflow bất đồng bộ",
    ),
]


def find_paragraph(doc, startswith):
    for paragraph in doc.paragraphs:
        if paragraph.text.strip().startswith(startswith):
            return paragraph
    raise ValueError(f"Không tìm thấy đoạn neo: {startswith}")


def insert_after(anchor, paragraph):
    anchor._p.addnext(paragraph._p)


def new_paragraph_after(anchor):
    paragraph = Paragraph(OxmlElement("w:p"), anchor._parent)
    insert_after(anchor, paragraph)
    return paragraph


def image_size(path, max_width_cm=15.2, max_height_cm=21.5):
    with Image.open(path) as image:
        width, height = image.size
    ratio = min(max_width_cm / width, max_height_cm / height)
    return Cm(width * ratio), Cm(height * ratio)


def add_figure_after(anchor, path, number, title):
    image_paragraph = new_paragraph_after(anchor)
    image_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    image_paragraph.paragraph_format.first_line_indent = Cm(0)
    image_paragraph.paragraph_format.space_before = Pt(6)
    image_paragraph.paragraph_format.space_after = Pt(3)
    image_paragraph.paragraph_format.keep_with_next = True
    run = image_paragraph.add_run()
    width, height = image_size(path)
    run.add_picture(str(path), width=width, height=height)

    caption = new_paragraph_after(image_paragraph)
    caption.style = "Caption"
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.first_line_indent = Cm(0)
    caption.paragraph_format.space_before = Pt(3)
    caption.paragraph_format.space_after = Pt(6)
    caption.paragraph_format.keep_with_next = True
    run = caption.add_run(f"Hình {number}: {title}")
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(12)
    run.italic = True
    return caption


def add_appendix_figure(doc, path, number, title, first=False):
    if not first:
        doc.add_page_break()
    image_paragraph = doc.add_paragraph()
    image_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    image_paragraph.paragraph_format.first_line_indent = Cm(0)
    image_paragraph.paragraph_format.space_before = Pt(6)
    image_paragraph.paragraph_format.space_after = Pt(3)
    image_paragraph.paragraph_format.keep_with_next = True
    run = image_paragraph.add_run()
    width, height = image_size(path)
    run.add_picture(str(path), width=width, height=height)
    caption = doc.add_paragraph(style="Caption")
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.first_line_indent = Cm(0)
    caption.paragraph_format.space_before = Pt(3)
    caption.paragraph_format.space_after = Pt(6)
    run = caption.add_run(f"Hình {number}: {title}")
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(12)
    run.italic = True


def title_from_file(relative):
    stem = Path(relative).stem.replace("_", " ").replace("-", " ")
    return stem[0].upper() + stem[1:]


def main():
    doc = Document(str(SOURCE))
    inserted = set()
    cursors = {}

    for anchor_text, relative, number, title in MAIN_DIAGRAMS:
        path = RENDERED / relative
        if not path.exists():
            raise FileNotFoundError(path)
        anchor = cursors.get(anchor_text) or find_paragraph(doc, anchor_text)
        anchor = add_figure_after(anchor, path, number, title)
        cursors[anchor_text] = anchor
        inserted.add(relative)

    doc.add_page_break()
    appendix = doc.add_paragraph(style="Heading 1")
    appendix.add_run("PHỤ LỤC E: TOÀN BỘ SƠ ĐỒ CHỨC NĂNG")
    note = doc.add_paragraph(style="Normal")
    note.paragraph_format.first_line_indent = Cm(1.27)
    note.add_run("Phụ lục này tập hợp toàn bộ sơ đồ trong thư mục Diagram của repository. Các sơ đồ lõi đã được trình bày tại Chương 3; các sơ đồ còn lại được giữ ở đây để phục vụ tra cứu thiết kế và đối chiếu mã nguồn.")

    all_paths = sorted(RENDERED.rglob("*.png"), key=lambda p: str(p.relative_to(RENDERED)).lower())
    appendix_index = 1
    for path in all_paths:
        relative = str(path.relative_to(RENDERED)).replace("\\", "/")
        if relative in inserted:
            continue
        add_appendix_figure(
            doc,
            path,
            f"PL.{appendix_index}",
            title_from_file(relative),
            first=appendix_index == 1,
        )
        appendix_index += 1

    doc.save(str(OUTPUT))
    print(str(OUTPUT).encode("ascii", "backslashreplace").decode())


if __name__ == "__main__":
    main()
