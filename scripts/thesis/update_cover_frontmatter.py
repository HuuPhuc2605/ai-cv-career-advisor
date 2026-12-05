from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


ROOT = Path(__file__).resolve().parents[2]
SOURCE = next(p for p in ROOT.glob("*.docx") if p.name.endswith(" - Đã đánh mục lục hình.docx"))
OUTPUT = ROOT / f"{SOURCE.stem} - Bổ sung bìa và phần mở đầu.docx"


def clear_paragraph(paragraph):
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)


def set_run_font(run, size=13, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic


def set_text(paragraph, text, size=13, bold=False, italic=False, alignment=None):
    clear_paragraph(paragraph)
    if alignment is not None:
        paragraph.alignment = alignment
    paragraph.paragraph_format.first_line_indent = Cm(0)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0
    run = paragraph.add_run(text)
    set_run_font(run, size=size, bold=bold, italic=italic)
    return paragraph


def set_body(paragraph, text, first_line=True):
    clear_paragraph(paragraph)
    paragraph.style = "Normal"
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Cm(1.27 if first_line else 0)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.line_spacing = 1.5
    run = paragraph.add_run(text)
    set_run_font(run, size=13)
    return paragraph


def insert_body_before(target, text, first_line=True):
    paragraph = target.insert_paragraph_before(style="Normal")
    return set_body(paragraph, text, first_line=first_line)


def add_page_border(section):
    sect_pr = section._sectPr
    old = sect_pr.find(qn("w:pgBorders"))
    if old is not None:
        sect_pr.remove(old)
    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    for edge in ("top", "left", "bottom", "right"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "double")
        node.set(qn("w:sz"), "12")
        node.set(qn("w:space"), "24")
        node.set(qn("w:color"), "000000")
        borders.append(node)
    pg_mar = sect_pr.find(qn("w:pgMar"))
    if pg_mar is None:
        sect_pr.append(borders)
    else:
        sect_pr.insert(list(sect_pr).index(pg_mar) + 1, borders)


def remove_page_border(section):
    borders = section._sectPr.find(qn("w:pgBorders"))
    if borders is not None:
        section._sectPr.remove(borders)


def main():
    doc = Document(SOURCE)
    paragraphs = doc.paragraphs

    # Cover page.
    set_text(paragraphs[0], "TRƯỜNG ĐẠI HỌC CÔNG NGHIỆP TP. HỒ CHÍ MINH", size=14, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[1], "KHOA CÔNG NGHỆ THÔNG TIN", size=14, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[2], "", size=13, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[8], "BÁO CÁO KHÓA LUẬN TỐT NGHIỆP", size=16, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[9], "HỆ THỐNG PHÂN TÍCH CV VÀ GỢI Ý NGHỀ NGHIỆP BẰNG AI", size=16, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[10], "(CVISION)", size=14, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[16], "Sinh viên thực hiện:", size=13, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[17], "Lê Hữu Phúc – 22713601", size=13, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[18], "Lê Văn Trọng Tín – 22690071", size=13, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[19], "Giảng viên hướng dẫn: TS. Nguyễn Trọng Tiến", size=13, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[22], "TP. HỒ CHÍ MINH, [CẦN BỔ SUNG NĂM]", size=13, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)

    # Inner cover.
    set_text(paragraphs[24], "TRANG PHỤ BÌA", size=14, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[25], "HỆ THỐNG PHÂN TÍCH CV VÀ GỢI Ý NGHỀ NGHIỆP BẰNG AI", size=16, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[26], "(CVISION)", size=14, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[27], "Ngành: Kỹ thuật phần mềm", size=13, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    set_text(paragraphs[28], "Sinh viên thực hiện: Lê Hữu Phúc – 22713601; Lê Văn Trọng Tín – 22690071", size=13, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    section_break = paragraphs[29]
    inner_advisor = insert_body_before(section_break, "Giảng viên hướng dẫn: TS. Nguyễn Trọng Tiến", first_line=False)
    inner_advisor.alignment = WD_ALIGN_PARAGRAPH.CENTER
    inner_date = insert_body_before(section_break, "TP. HỒ CHÍ MINH, [CẦN BỔ SUNG NĂM]", first_line=False)
    inner_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    inner_date.runs[0].bold = True

    # Front matter content.
    set_body(
        paragraphs[31],
        "Nhóm tác giả xin trân trọng cảm ơn Trường Đại học Công nghiệp Thành phố Hồ Chí Minh và Khoa Công nghệ Thông tin đã tạo điều kiện học tập, nghiên cứu và thực hiện khóa luận tốt nghiệp với đề tài “Hệ thống phân tích CV và gợi ý nghề nghiệp bằng AI (Cvision)”.",
    )
    thank_target = paragraphs[32]
    insert_body_before(
        thank_target,
        "Nhóm xin bày tỏ lòng biết ơn sâu sắc đến TS. Nguyễn Trọng Tiến, giảng viên hướng dẫn, vì những định hướng chuyên môn, góp ý về phương pháp, kiến trúc hệ thống và cách trình bày kết quả trong suốt quá trình thực hiện đề tài.",
    )
    insert_body_before(
        thank_target,
        "Nhóm cũng cảm ơn gia đình, bạn bè và các cá nhân đã động viên, hỗ trợ trong quá trình học tập và hoàn thiện sản phẩm. Do giới hạn về thời gian, nguồn lực và kinh nghiệm nghiên cứu, báo cáo khó tránh khỏi thiếu sót; nhóm kính mong nhận được những ý kiến đóng góp để tiếp tục hoàn thiện đề tài.",
    )

    set_body(
        paragraphs[33],
        "Trong bối cảnh thị trường lao động thay đổi nhanh và yêu cầu tuyển dụng ngày càng chú trọng đến kỹ năng, người học và người mới tốt nghiệp thường gặp khó khăn khi tự đánh giá mức độ phù hợp giữa hồ sơ cá nhân với nghề nghiệp hoặc vị trí tuyển dụng. CV chứa nhiều thông tin có giá trị nhưng thường được trình bày dưới dạng văn bản tự do, không đồng nhất về cấu trúc, cách gọi kỹ năng và mức độ chi tiết. Vì vậy, việc xây dựng một công cụ có khả năng chuyển đổi CV thành dữ liệu có cấu trúc, đối chiếu với yêu cầu nghề nghiệp và giải thích khoảng cách kỹ năng có ý nghĩa thực tiễn.",
    )
    opening_target = paragraphs[34]
    insert_body_before(
        opening_target,
        "Khóa luận trình bày quá trình phân tích, thiết kế, hiện thực và đánh giá Cvision — hệ thống phân tích CV và gợi ý nghề nghiệp bằng AI. Phạm vi lõi của đề tài tập trung vào bốn nhóm chức năng: phân tích CV, đối chiếu CV với nghề nghiệp tham chiếu hoặc mô tả công việc, gợi ý nghề nghiệp và phân tích Skill Gap. Báo cáo phân biệt giữa chức năng đã hiện thực, thiết kế dự kiến và kết quả đã được kiểm chứng để hạn chế các kết luận vượt quá bằng chứng.",
    )
    insert_body_before(
        opening_target,
        "Báo cáo được tổ chức thành năm chương. Chương 1 trình bày vấn đề, mục tiêu, phạm vi và phương pháp thực hiện; Chương 2 trình bày cơ sở lý luận và tổng quan các hướng tiếp cận liên quan; Chương 3 trình bày phương pháp, yêu cầu và thiết kế hệ thống; Chương 4 trình bày kết quả và thảo luận; Chương 5 trình bày kết luận, hạn chế và kiến nghị. Phần tài liệu tham khảo và phụ lục cung cấp các nguồn trích dẫn, hướng dẫn tái lập, hợp đồng dữ liệu, ma trận kiểm thử và các sơ đồ liên quan.",
    )

    set_body(
        paragraphs[35],
        "Đề tài xây dựng Cvision — hệ thống phân tích CV và gợi ý nghề nghiệp bằng trí tuệ nhân tạo, hướng đến người học và người mới tốt nghiệp cần một công cụ hỗ trợ tự đánh giá năng lực. Hệ thống tiếp nhận CV ở định dạng PDF/DOCX, trích xuất thông tin thành dữ liệu có cấu trúc, chuẩn hóa kỹ năng, đối chiếu hồ sơ với nghề nghiệp tham chiếu hoặc Job Description, từ đó cung cấp gợi ý nghề nghiệp, mức độ phù hợp, bằng chứng liên quan và các kỹ năng còn thiếu.",
    )
    summary_target = paragraphs[36]
    insert_body_before(
        summary_target,
        "Khóa luận sử dụng phương pháp kết hợp giữa kỹ nghệ phần mềm và thực nghiệm hệ thống, gồm phân tích yêu cầu, thiết kế kiến trúc phân tách service, xây dựng pipeline xử lý tài liệu, kết hợp exact match, semantic matching và kiểm tra theo luật, sau đó kiểm thử theo các lớp chức năng, tích hợp và độ tin cậy. Kết quả hiện thực và các ca kiểm thử đã có được trình bày trong Chương 4; các chỉ số đánh giá định lượng trên tập CV/JD có gán nhãn chưa được xác định trong bản thảo này và được ghi rõ là [CẦN BỔ SUNG].",
    )
    keywords = summary_target.insert_paragraph_before(style="Normal")
    set_body(keywords, "Từ khóa: phân tích CV; gợi ý nghề nghiệp; trí tuệ nhân tạo; Skill Gap; semantic matching; kỹ nghệ phần mềm.", first_line=False)

    # Heading 1 is always started on a new page according to the requested format.
    for style_name in ("Heading 11",):
        if style_name in doc.styles:
            doc.styles[style_name].paragraph_format.page_break_before = True

    add_page_border(doc.sections[0])
    for section in doc.sections[1:]:
        remove_page_border(section)

    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
