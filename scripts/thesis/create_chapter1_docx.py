from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Báo cáo khóa luận.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn chỉnh.docx"


def set_cell_text(cell, text, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = align
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.paragraph_format.space_before = Pt(3)
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.paragraph_format.first_line_indent = Cm(0)
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(11)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_table_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")


def set_run_font(run, size=13, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.bold = bold
    run.italic = italic


def set_paragraph_format(paragraph, first_line=True, before=0, after=6, line=1.5):
    fmt = paragraph.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    fmt.line_spacing = line
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    fmt.first_line_indent = Cm(1.27) if first_line else Cm(0)


def add_body(doc, text):
    paragraph = doc.add_paragraph(style="Normal")
    set_paragraph_format(paragraph)
    run = paragraph.add_run(text)
    set_run_font(run)
    return paragraph


def add_bullet(doc, text):
    paragraph = doc.add_paragraph(style="Normal")
    fmt = paragraph.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    fmt.line_spacing = 1.5
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(6)
    fmt.left_indent = Cm(0.8)
    fmt.first_line_indent = Cm(-0.5)
    run = paragraph.add_run("– " + text)
    set_run_font(run)
    return paragraph


def add_heading(doc, text, level):
    paragraph = doc.add_paragraph(style=f"Heading {level}")
    paragraph.add_run(text)
    return paragraph


def add_centered_note(doc, text, size=13, bold=False, italic=False):
    paragraph = doc.add_paragraph(style="Normal")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.line_spacing = 1.5
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.first_line_indent = Cm(0)
    run = paragraph.add_run(text)
    set_run_font(run, size=size, bold=bold, italic=italic)
    return paragraph


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Cm(0)
    run = paragraph.add_run()
    set_run_font(run, size=12)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])


def set_page_number_format(section, fmt, start=1):
    sect_pr = section._sectPr
    pg_num = sect_pr.find(qn("w:pgNumType"))
    if pg_num is None:
        pg_num = OxmlElement("w:pgNumType")
        sect_pr.append(pg_num)
    pg_num.set(qn("w:fmt"), fmt)
    pg_num.set(qn("w:start"), str(start))


def clear_header_footer(section):
    for part in (section.header, section.footer):
        for paragraph in part.paragraphs:
            paragraph.text = ""
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.first_line_indent = Cm(0)


def set_section(section, number_format=None, start=1):
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(3.5)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.25)
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    clear_header_footer(section)
    if number_format:
        set_page_number_format(section, number_format, start)
        add_page_number(section.footer.paragraphs[0])


def add_toc_field(doc):
    paragraph = doc.add_paragraph(style="Normal")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.first_line_indent = Cm(0)
    paragraph.paragraph_format.line_spacing = 1.15
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run()
    set_run_font(run, size=13)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "[CẦN CẬP NHẬT MỤC LỤC TRONG WORD]"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, placeholder, end])


def add_hyperlink(paragraph, text, url):
    part = paragraph.part
    relationship = part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rstyle = OxmlElement("w:rStyle")
    rstyle.set(qn("w:val"), "Hyperlink")
    rpr.append(rstyle)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    run.append(t)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_reference(doc, number, text, url):
    paragraph = doc.add_paragraph(style="Normal")
    fmt = paragraph.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    fmt.line_spacing = 1.15
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(6)
    fmt.left_indent = Cm(1.0)
    fmt.first_line_indent = Cm(-1.0)
    run = paragraph.add_run(f"[{number}] {text} ")
    set_run_font(run, size=12)
    add_hyperlink(paragraph, url, url)
    return paragraph


def configure_styles(doc):
    styles = doc.styles
    for name in ("Heading 1", "Heading 2", "Heading 3"):
        try:
            styles[name]
        except KeyError:
            styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(13)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.first_line_indent = Cm(1.27)

    for name, size, bold, italic, align, before, after in [
        ("Heading 1", 14, True, False, WD_ALIGN_PARAGRAPH.CENTER, 12, 12),
        ("Heading 2", 13, True, False, WD_ALIGN_PARAGRAPH.LEFT, 6, 6),
        ("Heading 3", 13, True, True, WD_ALIGN_PARAGRAPH.LEFT, 6, 6),
    ]:
        style = styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.italic = italic
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.alignment = align
        style.paragraph_format.line_spacing = 1.5
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.first_line_indent = Cm(0)
        if name == "Heading 1":
            style.paragraph_format.page_break_before = True
        style.paragraph_format.keep_with_next = True

    if "Caption" not in styles:
        styles.add_style("Caption", WD_STYLE_TYPE.PARAGRAPH)
    caption = styles["Caption"]
    caption.font.name = "Times New Roman"
    caption._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    caption.font.size = Pt(12)
    caption.font.color.rgb = RGBColor(0, 0, 0)
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.line_spacing = 1.0
    caption.paragraph_format.space_before = Pt(3)
    caption.paragraph_format.space_after = Pt(3)
    caption.paragraph_format.first_line_indent = Cm(0)

    try:
        hyperlink = styles["Hyperlink"]
    except KeyError:
        hyperlink = styles.add_style("Hyperlink", WD_STYLE_TYPE.CHARACTER)
    hyperlink.font.name = "Times New Roman"
    hyperlink._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    hyperlink.font.size = Pt(12)
    hyperlink.font.color.rgb = RGBColor(0, 0, 255)
    hyperlink.font.underline = True


def add_table_caption(doc, number, title):
    paragraph = doc.add_paragraph(style="Caption")
    paragraph.paragraph_format.first_line_indent = Cm(0)
    label = paragraph.add_run(f"Bảng {number}: ")
    set_run_font(label, size=12, bold=True)
    caption = paragraph.add_run(title)
    set_run_font(caption, size=12)
    return paragraph


def add_scope_table(doc):
    add_table_caption(doc, "1.1", "Phạm vi chức năng lõi của đề tài")
    table = doc.add_table(rows=1, cols=3)
    table.autofit = True
    set_table_borders(table)
    headers = ["Nhóm chức năng", "Nội dung thực hiện", "Kết quả cần đánh giá"]
    for cell, text in zip(table.rows[0].cells, headers):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    rows = [
        ("Phân tích CV", "Tiếp nhận tệp CV, trích xuất nội dung và chuyển thành dữ liệu có cấu trúc.", "Độ đầy đủ, tính hợp lệ và bằng chứng nguồn."),
        ("Chuẩn hóa kỹ năng", "Chuẩn hóa tên kỹ năng, alias và liên kết kỹ năng với danh mục nghề nghiệp.", "Độ chính xác của ánh xạ kỹ năng."),
        ("Gợi ý nghề nghiệp", "So sánh hồ sơ với các nghề hoặc tiêu chí tham chiếu đã được xác nhận.", "Thứ hạng nghề và mức độ phù hợp."),
        ("Matching CV–JD", "Đối chiếu CV với JD cụ thể khi người dùng cung cấp JD.", "Kết quả đáp ứng theo từng yêu cầu."),
        ("Skill Gap", "Xác định kỹ năng có bằng chứng, liên quan nhưng chưa đủ và chưa thấy bằng chứng.", "Độ đúng của gap và khả năng giải thích."),
    ]
    for row in rows:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)
    return table


def add_front_matter(doc):
    add_centered_note(doc, "[TÊN TRƯỜNG]", size=14, bold=True)
    add_centered_note(doc, "[TÊN KHOA / BỘ MÔN]", size=14, bold=True)
    add_centered_note(doc, "[CẦN BỔ SUNG LOGO NẾU KHOA YÊU CẦU]", size=12, italic=True)
    for _ in range(5):
        doc.add_paragraph()
    add_centered_note(doc, "BÁO CÁO KHÓA LUẬN TỐT NGHIỆP", size=16, bold=True)
    add_centered_note(doc, "HỆ THỐNG PHÂN TÍCH CV VÀ GỢI Ý NGHỀ NGHIỆP BẰNG AI", size=15, bold=True)
    add_centered_note(doc, "(CVISION)", size=15, bold=True)
    for _ in range(5):
        doc.add_paragraph()
    add_centered_note(doc, "Sinh viên thực hiện: [CẦN BỔ SUNG]", size=13)
    add_centered_note(doc, "Mã số sinh viên: [CẦN BỔ SUNG]", size=13)
    add_centered_note(doc, "Giảng viên hướng dẫn: [CẦN BỔ SUNG]", size=13)
    for _ in range(3):
        doc.add_paragraph()
    add_centered_note(doc, "[ĐỊA ĐIỂM], 2026", size=13)
    doc.add_page_break()

    add_centered_note(doc, "TRANG PHỤ BÌA", size=14, bold=True)
    add_centered_note(doc, "HỆ THỐNG PHÂN TÍCH CV VÀ GỢI Ý NGHỀ NGHIỆP BẰNG AI", size=15, bold=True)
    add_centered_note(doc, "(CVISION)", size=15, bold=True)
    add_centered_note(doc, "Ngành: Kỹ thuật phần mềm", size=13)
    add_centered_note(doc, "[CÁC THÔNG TIN HÀNH CHÍNH CẦN BỔ SUNG THEO MẪU KHOA]", size=12, italic=True)


def add_section2_content(doc):
    doc.add_section(WD_SECTION.NEW_PAGE)
    section = doc.sections[1]
    set_section(section, "lowerRoman", 1)
    add_heading(doc, "LỜI CẢM ƠN", 1)
    add_body(doc, "[CẦN BỔ SUNG: lời cảm ơn giảng viên hướng dẫn, khoa, gia đình và các cá nhân đã hỗ trợ thực hiện đề tài.]")

    add_heading(doc, "LỜI MỞ ĐẦU", 1)
    add_body(doc, "Báo cáo này trình bày quá trình phân tích, thiết kế, hiện thực và đánh giá Cvision, một hệ thống hỗ trợ người học và người mới tốt nghiệp phân tích CV, đối chiếu năng lực với nghề nghiệp hoặc mô tả công việc, đồng thời nhận diện khoảng cách kỹ năng. Nội dung báo cáo phân biệt rõ giữa thiết kế, chức năng đã hiện thực và kết quả đã được kiểm chứng.")

    add_heading(doc, "TÓM TẮT", 1)
    add_body(doc, "[CẦN BỔ SUNG SAU KHI HOÀN THÀNH CÁC CHƯƠNG VÀ CÓ SỐ LIỆU ĐÁNH GIÁ. Tóm tắt cuối cùng phải nêu vấn đề, mục tiêu, phương pháp, kết quả định lượng và giới hạn.]")

    add_heading(doc, "MỤC LỤC", 1)
    add_toc_field(doc)

    add_heading(doc, "DANH MỤC HÌNH", 1)
    add_body(doc, "[CẦN CẬP NHẬT TỰ ĐỘNG SAU KHI BỔ SUNG HÌNH VÀ CAPTION.]")
    add_heading(doc, "DANH MỤC BẢNG", 1)
    add_body(doc, "[CẦN CẬP NHẬT TỰ ĐỘNG SAU KHI BỔ SUNG BẢNG VÀ CAPTION.]")
    add_heading(doc, "DANH MỤC TỪ VIẾT TẮT", 1)
    for term in [
        "AI — Artificial Intelligence — Trí tuệ nhân tạo",
        "CV — Curriculum Vitae — Hồ sơ xin việc",
        "JD — Job Description — Mô tả công việc",
        "NLP — Natural Language Processing — Xử lý ngôn ngữ tự nhiên",
        "LLM — Large Language Model — Mô hình ngôn ngữ lớn",
        "E5 — Mô hình embedding đa ngôn ngữ dùng cho biểu diễn văn bản",
        "API — Application Programming Interface — Giao diện lập trình ứng dụng",
        "E2E — End-to-End — Kiểm thử đầu cuối",
    ]:
        add_bullet(doc, term)


def add_chapter1(doc):
    doc.add_section(WD_SECTION.NEW_PAGE)
    section = doc.sections[2]
    set_section(section, "decimal", 1)
    add_heading(doc, "CHƯƠNG 1: MỞ ĐẦU", 1)

    add_heading(doc, "1.1. Đặt vấn đề", 2)
    add_body(doc, "CV là một nguồn thông tin quan trọng trong quá trình ứng tuyển, nhưng thường được trình bày dưới dạng văn bản tự do, không đồng nhất về cấu trúc, cách gọi kỹ năng và mức độ chi tiết. Người học hoặc người mới tốt nghiệp có thể liệt kê nhiều công nghệ trong CV nhưng vẫn khó xác định kỹ năng nào thực sự có bằng chứng, nghề nghiệp nào phù hợp và cần bổ sung năng lực nào trước khi ứng tuyển. Ở chiều ngược lại, nhà tuyển dụng thường mô tả yêu cầu bằng nhiều cách diễn đạt khác nhau, khiến việc đối chiếu thủ công giữa CV và Job Description (JD) mất thời gian và dễ phụ thuộc vào nhận định chủ quan.")
    add_body(doc, "Sự thay đổi nhanh của yêu cầu kỹ năng làm tăng nhu cầu về các công cụ hỗ trợ định hướng nghề nghiệp dựa trên dữ liệu. Báo cáo Future of Jobs 2025 của World Economic Forum cho thấy các kỹ năng cần thiết cho công việc tiếp tục biến động và việc phân tích chênh lệch giữa kỹ năng của người lao động với yêu cầu nghề nghiệp có thể hỗ trợ quá trình chuyển dịch nghề nghiệp [1]. Tuy nhiên, một hệ thống gợi ý nghề nghiệp không nên chỉ trả về một điểm tương đồng hoặc một danh sách nghề nghiệp thiếu giải thích. Kết quả cần cho biết tiêu chí nào được đáp ứng, bằng chứng nằm ở đâu trong CV và đâu là khoảng cách cần được kiểm tra hoặc bổ sung.")
    add_body(doc, "Từ vấn đề trên, đề tài xây dựng Cvision — hệ thống phân tích CV và gợi ý nghề nghiệp bằng AI. Hệ thống tiếp nhận CV, trích xuất dữ liệu có cấu trúc, chuẩn hóa kỹ năng, đối chiếu với nghề nghiệp tham chiếu hoặc JD cụ thể, sau đó cung cấp kết quả theo từng yêu cầu kèm bằng chứng và phân tích Skill Gap. Mục tiêu của đề tài không phải thay thế quyết định tuyển dụng, mà cung cấp một công cụ hỗ trợ người dùng hiểu rõ hơn hồ sơ hiện tại và đưa ra quyết định học tập, chuẩn bị CV hoặc lựa chọn nghề nghiệp có cơ sở hơn.")

    add_heading(doc, "1.2. Bối cảnh và tính cấp thiết", 2)
    add_body(doc, "Trong các hệ thống phân tích CV đơn giản, việc tìm kiếm thường dựa trên phép so khớp chuỗi hoặc từ khóa. Cách tiếp cận này có thể bỏ sót các trường hợp dùng từ đồng nghĩa, viết tắt, khác ngôn ngữ hoặc diễn đạt kỹ năng trong bối cảnh dự án. Một CV ghi “xây dựng RESTful service bằng Spring Boot” và một JD ghi “phát triển REST API với Java” có thể mô tả các năng lực liên quan nhưng không trùng hoàn toàn về mặt chuỗi ký tự. Vì vậy, hệ thống cần kết hợp chuẩn hóa kỹ năng, biểu diễn ngữ nghĩa và quy tắc kiểm tra điều kiện có bằng chứng.")
    add_body(doc, "Việc lựa chọn nguồn tham chiếu nghề nghiệp cũng ảnh hưởng trực tiếp đến chất lượng gợi ý. ESCO là một phân loại đa ngôn ngữ về kỹ năng, năng lực, trình độ và nghề nghiệp; phần nghề nghiệp tổ chức các khái niệm theo quan hệ phân cấp và liên kết với ISCO-08 [2]. Trong phạm vi Cvision, các nguồn nghề nghiệp hoặc JD mẫu phải được quản lý theo phiên bản và trạng thái kiểm duyệt. Một tiêu chí xuất hiện trong một JD cụ thể không mặc nhiên trở thành yêu cầu chung của toàn bộ nghề nghiệp.")
    add_body(doc, "Bên cạnh khả năng xử lý ngữ nghĩa, hệ thống phải hạn chế kết luận vượt quá bằng chứng. Điểm tương đồng cao giữa một đoạn CV và yêu cầu không đủ để khẳng định người dùng đã đạt một mức độ thành thạo hoặc đã có số năm kinh nghiệm cụ thể. Do đó, Cvision phân biệt giữa mức độ liên quan của văn bản và trạng thái đáp ứng yêu cầu; các điều kiện như thời lượng, chứng chỉ hoặc mức độ chuyên môn chỉ được kết luận khi có bằng chứng phù hợp. Đây là yêu cầu quan trọng để giảm diễn giải sai và tăng khả năng giải thích của hệ thống.")

    add_heading(doc, "1.3. Mục tiêu của đề tài", 2)
    add_heading(doc, "1.3.1. Mục tiêu tổng quát", 3)
    add_body(doc, "Xây dựng và đánh giá một hệ thống hỗ trợ phân tích CV và gợi ý nghề nghiệp bằng AI, có khả năng chuyển đổi CV thành dữ liệu có cấu trúc, đối chiếu hồ sơ với nghề nghiệp hoặc JD, xác định Skill Gap và cung cấp bằng chứng giải thích cho kết quả.")
    add_heading(doc, "1.3.2. Mục tiêu cụ thể", 3)
    for item in [
        "Phân tích yêu cầu và thiết kế một kiến trúc có thể tách biệt các trách nhiệm xử lý CV, điều phối quy trình và matching.",
        "Hiện thực luồng tiếp nhận CV PDF/DOCX, kiểm tra đầu vào và trích xuất các trường thông tin chính như học vấn, kinh nghiệm, dự án và kỹ năng.",
        "Chuẩn hóa kỹ năng và liên kết chúng với danh mục nghề nghiệp hoặc yêu cầu JD theo phiên bản nguồn.",
        "Hỗ trợ hai chế độ đối chiếu: CV với nghề nghiệp tham chiếu đã xác nhận và CV với JD cụ thể.",
        "Phân loại kết quả theo bằng chứng: đáp ứng, liên quan nhưng chưa đủ và chưa thấy bằng chứng; không đồng nhất điểm tương đồng với xác suất được tuyển.",
        "Xác định các kỹ năng còn thiếu hoặc chưa đủ bằng chứng, đồng thời hiển thị lý do và nguồn dẫn chứng.",
        "Thiết kế và thực hiện kiểm thử chức năng, kiểm thử tích hợp, kiểm thử quyền dữ liệu, kiểm thử độ tin cậy và đánh giá chất lượng AI.",
        "Đo lường hiệu năng bằng mã nguồn có thể tái lập; báo cáo rõ dữ liệu, môi trường, phiên bản và giới hạn của phép đo.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "1.4. Câu hỏi nghiên cứu và câu hỏi kỹ thuật", 2)
    add_body(doc, "Đề tài tập trung trả lời các câu hỏi sau:")
    for item in [
        "RQ1: Làm thế nào để trích xuất thông tin từ CV PDF/DOCX thành dữ liệu có cấu trúc mà vẫn giữ được vị trí và bằng chứng nguồn?",
        "RQ2: Làm thế nào để kết hợp chuẩn hóa kỹ năng, biểu diễn ngữ nghĩa và luật kiểm tra để đối chiếu CV với nghề nghiệp hoặc JD?",
        "RQ3: Làm thế nào để kết quả gợi ý nghề nghiệp và Skill Gap có thể giải thích, kiểm tra và không tạo ra kết luận vượt quá nội dung CV?",
        "RQ4: Kiến trúc và cơ chế xử lý nào giúp quy trình phân tích có khả năng retry, chống xử lý trùng và giữ đúng phiên bản đầu vào?",
        "RQ5: Cần sử dụng những chỉ số và bộ kiểm thử nào để đánh giá chất lượng, độ tin cậy và hiệu năng của hệ thống?",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "1.5. Đối tượng và phạm vi nghiên cứu", 2)
    add_heading(doc, "1.5.1. Đối tượng nghiên cứu", 3)
    add_body(doc, "Đối tượng nghiên cứu của đề tài là quy trình phân tích hồ sơ nghề nghiệp từ CV, chuẩn hóa kỹ năng, đối chiếu kỹ năng với yêu cầu nghề nghiệp hoặc JD và sinh kết quả Skill Gap có bằng chứng. Đối tượng sử dụng hướng tới sinh viên ngành công nghệ thông tin và người mới tốt nghiệp đang cần tham khảo vị trí phù hợp hoặc lập kế hoạch bổ sung kỹ năng.")
    add_heading(doc, "1.5.2. Phạm vi chức năng lõi", 3)
    add_body(doc, "Phạm vi lõi của khóa luận gồm bốn nhóm chức năng: phân tích CV; matching CV với nghề nghiệp tham chiếu hoặc JD; gợi ý nghề nghiệp; và phân tích Skill Gap. Hệ thống hỗ trợ CV/JD tiếng Việt và tiếng Anh theo thiết kế dự án, nhưng kết quả đánh giá chính thức chỉ được công bố cho các ngôn ngữ và bộ dữ liệu thực sự đã chạy kiểm chứng.")
    add_scope_table(doc)
    add_heading(doc, "1.5.3. Ngoài phạm vi", 3)
    for item in [
        "Không dùng kết quả của hệ thống để khẳng định chắc chắn khả năng được tuyển dụng hoặc thay thế quyết định của nhà tuyển dụng.",
        "Không tự tạo kinh nghiệm, kỹ năng, thành tích, số năm làm việc hoặc chứng chỉ không xuất hiện trong nguồn dữ liệu.",
        "Không đưa các tính năng Advisor Chatbot, GitHub/CV Builder và Admin vào kết quả cốt lõi nếu chưa có bộ kiểm thử và số liệu nghiệm thu riêng; các chức năng này chỉ được mô tả như hướng mở rộng hoặc phụ lục khi phù hợp.",
        "Không nghiên cứu OCR, tự động nộp hồ sơ, đa ngành nghề hoặc huấn luyện một mô hình ngôn ngữ lớn từ đầu.",
        "Không sử dụng CV thật hoặc dữ liệu cá nhân trong mã nguồn, log, bộ dữ liệu công khai hay minh họa nếu chưa có sự cho phép và ẩn danh phù hợp.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "1.6. Phương pháp thực hiện", 2)
    add_heading(doc, "1.6.1. Phân tích và thiết kế", 3)
    add_body(doc, "Đề tài sử dụng phương pháp kết hợp giữa kỹ nghệ phần mềm và thực nghiệm hệ thống. Trước hết, nhóm phân tích người dùng, yêu cầu và các ràng buộc về dữ liệu CV. Tiếp theo, hệ thống được phân rã theo trách nhiệm: Gateway và xác thực ở biên; Workflow điều phối trạng thái; Parser xử lý tài liệu; Matcher chuẩn hóa, đối chiếu và tính điểm; cơ sở dữ liệu lưu dữ liệu theo quyền sở hữu; object storage lưu tệp riêng tư. Các luồng chính được mô hình hóa bằng use case, activity, sequence và sơ đồ kiến trúc.")
    add_heading(doc, "1.6.2. Hiện thực hệ thống", 3)
    add_body(doc, "Pipeline phân tích gồm các bước kiểm tra tệp, đọc nội dung, gọi thành phần AI khi cần, chuẩn hóa dữ liệu, lưu kết quả theo phiên bản và phát sự kiện cho bước tiếp theo. Đối với matching, hệ thống dùng kết hợp đối chiếu chính xác hoặc alias, biểu diễn ngữ nghĩa bằng embedding và các luật kiểm tra điều kiện. Mô hình BERT là nền tảng quan trọng của nhiều hệ thống biểu diễn ngôn ngữ theo ngữ cảnh [3]. Trong thiết kế của đề tài, multilingual-e5-small được lựa chọn cho biểu diễn văn bản đa ngôn ngữ; tài liệu mô hình mô tả kích thước embedding 384 và yêu cầu tiền tố query/passage trong cách sử dụng [4].")
    add_body(doc, "Việc hiện thực phải giữ quan hệ giữa kết quả và phiên bản CV/JD đã xác nhận. Khi đầu vào thay đổi, hệ thống tạo phiên bản mới và không tái sử dụng kết quả của phiên bản cũ. Các bước xử lý nền sử dụng mã yêu cầu/idempotency, retry có giới hạn và cơ chế ngăn kết quả cũ ghi đè kết quả mới.")
    add_heading(doc, "1.6.3. Đánh giá hệ thống", 3)
    add_body(doc, "Đánh giá được chia thành ba lớp. Thứ nhất là đánh giá chức năng và tích hợp thông qua các ca thành công, lỗi đầu vào, quyền truy cập, xử lý trùng, retry và xóa dữ liệu. Thứ hai là đánh giá chất lượng AI bằng bộ dữ liệu có nhãn hoặc được người đánh giá kiểm tra, sử dụng các chỉ số phù hợp như Precision, Recall, F1, Macro-F1, Top-k và độ đúng của bằng chứng. Thứ ba là đo hiệu năng theo từng stage và toàn luồng, báo cáo median, p95, số lần retry và giới hạn môi trường. Các phép đo số liệu sẽ được thực hiện bằng code và lưu trong phụ lục hoặc thư mục nghiên cứu của dự án.")

    add_heading(doc, "1.7. Đóng góp của đề tài", 2)
    for item in [
        "Đề xuất một quy trình từ CV dạng tài liệu đến dữ liệu có cấu trúc, matching và Skill Gap trong cùng một hệ thống.",
        "Kết hợp biểu diễn ngữ nghĩa với quy tắc dựa trên bằng chứng để hạn chế việc dùng điểm tương đồng như một kết luận tuyệt đối.",
        "Thiết kế kết quả có nguồn dẫn chứng, phiên bản đầu vào và trạng thái kiểm tra, qua đó hỗ trợ khả năng giải thích và truy vết.",
        "Xây dựng kế hoạch đánh giá bao phủ chức năng, AI quality, độ tin cậy, quyền dữ liệu và hiệu năng thay vì chỉ kiểm tra hệ thống có chạy hay không.",
        "Cung cấp nền tảng có thể mở rộng cho các chức năng tư vấn nghề nghiệp, đối thoại và xây dựng CV trong các giai đoạn sau.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "1.8. Giới hạn của đề tài", 2)
    add_body(doc, "Chất lượng của kết quả phụ thuộc vào chất lượng CV, JD, danh mục nghề nghiệp và nhãn đánh giá. CV thiếu thông tin hoặc dùng cách diễn đạt quá ngắn có thể làm giảm khả năng xác định bằng chứng. Embedding có thể nhận diện mức độ liên quan nhưng không tự xác minh được mọi điều kiện như seniority, số năm kinh nghiệm hoặc mức độ thành thạo. Ngoài ra, hiệu năng phụ thuộc vào tài nguyên CPU, thời gian phản hồi của provider, hàng đợi, cơ sở dữ liệu và object storage. Vì vậy, báo cáo chỉ kết luận trong phạm vi dữ liệu, môi trường và phiên bản đã đo; không suy rộng thành cam kết chất lượng hoặc SLA cho mọi CV và mọi người dùng.")
    add_body(doc, "Các số liệu cuối cùng của đề tài hiện được đánh dấu [CẦN BỔ SUNG] cho đến khi chạy lại bằng code trên bộ dữ liệu và môi trường đã chốt. Việc giữ nhãn này nhằm tránh biến các con số trong tài liệu thiết kế, benchmark mô phỏng hoặc kết quả mock thành kết quả thực nghiệm chính thức.")

    add_heading(doc, "1.9. Cấu trúc báo cáo", 2)
    add_body(doc, "Báo cáo được tổ chức thành năm chương chính. Chương 1 trình bày bối cảnh, vấn đề, mục tiêu, phạm vi và phương pháp thực hiện. Chương 2 trình bày cơ sở lý luận, các kỹ thuật liên quan và tổng quan các hướng tiếp cận. Chương 3 mô tả phương pháp phân tích yêu cầu, thiết kế kiến trúc, thiết kế thuật toán và kế hoạch đánh giá. Chương 4 trình bày kết quả hiện thực, kết quả kiểm thử, số liệu chất lượng và hiệu năng, đồng thời thảo luận các giới hạn. Chương 5 tổng kết mức độ hoàn thành, đóng góp, hạn chế và kiến nghị phát triển. Các đặc tả chi tiết, bảng kiểm thử, dữ liệu đánh giá và mã nguồn đo lường được đặt trong phần phụ lục.")

    add_heading(doc, "1.10. Tiểu kết chương", 2)
    add_body(doc, "Chương này đã xác định vấn đề và nhu cầu xây dựng Cvision, một hệ thống hỗ trợ phân tích CV, gợi ý nghề nghiệp và nhận diện Skill Gap. Phạm vi lõi được giới hạn ở Parser, Matching, Career Recommendation và Skill Gap; các chức năng mở rộng không được dùng làm kết quả chính nếu thiếu bằng chứng kiểm chứng. Chương tiếp theo sẽ trình bày các khái niệm, mô hình và công trình liên quan làm cơ sở lựa chọn phương pháp kỹ thuật cho hệ thống.")


def add_chapter2(doc):
    add_heading(doc, "CHƯƠNG 2: CƠ SỞ LÝ LUẬN VÀ TỔNG QUAN", 1)

    add_heading(doc, "2.1. CV, JD và dữ liệu nghề nghiệp có cấu trúc", 2)
    add_body(doc, "CV (Curriculum Vitae) là tài liệu mô tả quá trình học tập, kinh nghiệm, dự án, kỹ năng và các thông tin liên quan của một cá nhân. Khác với một biểu mẫu dữ liệu thuần túy, CV thường có bố cục không đồng nhất, cách dùng tiêu đề khác nhau, nhiều dạng viết tắt và có thể kết hợp tiếng Việt với tiếng Anh. JD (Job Description) lại mô tả nhu cầu của một vị trí tuyển dụng, thường bao gồm trách nhiệm, kỹ năng bắt buộc, kỹ năng ưu tiên, trình độ và điều kiện kinh nghiệm. Vì vậy, hệ thống Cvision không nên xem CV hoặc JD chỉ là một chuỗi văn bản duy nhất; hệ thống cần chuyển chúng thành các đơn vị thông tin có loại, giá trị, vị trí nguồn và mức độ tin cậy.")
    add_body(doc, "Trong phạm vi đề tài, dữ liệu có cấu trúc được hiểu là biểu diễn trung gian có thể được kiểm tra và sử dụng lại bởi các bước phía sau. Một mục kỹ năng tối thiểu cần có tên hiển thị, tên chuẩn hóa, alias nếu có, nguồn xuất hiện và đoạn văn bằng chứng. Một mục kinh nghiệm nên gắn với chức danh, tổ chức, khoảng thời gian, mô tả công việc và các dự án liên quan; các trường chưa xác định không được tự động điền bằng suy đoán. Thiết kế này giúp tách ba khái niệm: thông tin đã trích xuất, thông tin đã chuẩn hóa và kết luận do bước matching sinh ra.")
    add_table_caption(doc, "2.1", "Các lớp dữ liệu trong quy trình phân tích CV")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Lớp dữ liệu", "Ví dụ", "Mục đích", "Ràng buộc"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("Văn bản nguồn", "Đoạn CV, tiêu đề mục, dòng kỹ năng", "Giữ nguyên ngữ cảnh và truy vết", "Không sửa nội dung gốc"),
        ("Thực thể trích xuất", "Tên kỹ năng, chức danh, dự án", "Tạo dữ liệu có cấu trúc", "Có loại thực thể và vị trí nguồn"),
        ("Thực thể chuẩn hóa", "JavaScript → JavaScript, JS", "Đối chiếu alias và taxonomy", "Có phiên bản quy tắc hoặc nguồn"),
        ("Kết quả phân tích", "Match, gap, nghề gợi ý", "Hỗ trợ quyết định của người dùng", "Không vượt quá bằng chứng CV/JD"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "2.2. Xử lý ngôn ngữ tự nhiên trong phân tích CV", 2)
    add_heading(doc, "2.2.1. Tiền xử lý và nhận diện thông tin", 3)
    add_body(doc, "Tiền xử lý văn bản có nhiệm vụ làm giảm khác biệt hình thức nhưng vẫn bảo toàn thông tin cần thiết. Các thao tác phù hợp với Cvision gồm chuẩn hóa khoảng trắng, bảo toàn dấu câu quan trọng, nhận diện tiêu đề mục, tách các đơn vị thời gian và nhận diện danh sách kỹ năng. Không nên xóa toàn bộ ký hiệu hoặc chuyển mọi văn bản về chữ thường trước khi xác định thực thể, vì các biểu diễn như C++, C#, .NET, Node.js và tên phiên bản có thể bị biến đổi sai.")
    add_body(doc, "Sau tiền xử lý, bài toán nhận diện thông tin có thể được mô hình hóa thành nhận diện thực thể, phân loại đoạn văn và trích xuất quan hệ. Ví dụ, một đoạn kinh nghiệm có thể chứa đồng thời chức danh, công nghệ, nhiệm vụ và kết quả dự án. Do đó, mỗi trường được trích xuất nên đi kèm span hoặc chỉ mục nguồn để giao diện có thể hiển thị lý do hệ thống đưa ra kết luận. Nếu không xác định được trường, hệ thống phải trả về trạng thái chưa xác định thay vì tạo dữ liệu thay thế.")

    add_heading(doc, "2.2.2. Transformer và cơ chế tự chú ý", 3)
    add_body(doc, "Transformer là kiến trúc biểu diễn chuỗi dựa chủ yếu trên cơ chế attention thay vì phụ thuộc vào xử lý tuần tự của mạng hồi quy. Trong một lớp self-attention, mỗi token được biểu diễn thông qua quan hệ với các token khác trong cùng ngữ cảnh. Ý tưởng này cho phép mô hình xem xét các từ ở xa nhau trong một câu và tạo biểu diễn phụ thuộc ngữ cảnh. Công trình Attention Is All You Need giới thiệu kiến trúc Transformer và là nền tảng cho nhiều mô hình ngôn ngữ hiện đại [5].")
    add_body(doc, "Trong Cvision, việc sử dụng mô hình Transformer không đồng nghĩa với việc mọi đầu ra của mô hình đều là kết luận nghiệp vụ. Mô hình chỉ cung cấp biểu diễn hoặc ứng viên trích xuất; các trường bắt buộc, kiểu dữ liệu, quan hệ thời gian và điều kiện matching vẫn cần được kiểm tra bằng schema và quy tắc ứng dụng. Đây là ranh giới cần duy trì giữa khả năng hiểu ngữ cảnh của mô hình và trách nhiệm kiểm chứng của hệ thống.")

    add_heading(doc, "2.2.3. BERT và biểu diễn ngữ cảnh", 3)
    add_body(doc, "BERT là mô hình biểu diễn ngôn ngữ được huấn luyện trước bằng hai hướng ngữ cảnh, qua đó mỗi token có thể được biểu diễn dựa trên phần văn bản đứng trước và sau nó. Công trình gốc mô tả cách tiền huấn luyện BERT và khả năng tinh chỉnh cho các nhiệm vụ xử lý ngôn ngữ tự nhiên [3]. Đối với phân tích CV, biểu diễn ngữ cảnh hữu ích khi cùng một từ có ý nghĩa khác nhau tùy đoạn văn, hoặc khi kỹ năng được diễn đạt trong câu mô tả dự án thay vì một danh sách từ khóa.")
    add_body(doc, "Hạn chế cần lưu ý là biểu diễn ngữ cảnh không tự bảo đảm độ đúng của trường dữ liệu. Một mô hình có thể nhận diện tốt quan hệ ngữ nghĩa nhưng vẫn nhầm lẫn giữa thời gian bắt đầu và thời gian kết thúc, giữa kỹ năng đã sử dụng và kỹ năng chỉ được nêu trong mục mục tiêu. Vì vậy, kết quả BERT hoặc mô hình tương tự phải được kết hợp với kiểm tra kiểu, kiểm tra phạm vi và bằng chứng nguồn.")

    add_heading(doc, "2.2.4. Sentence embedding và độ tương đồng ngữ nghĩa", 3)
    add_body(doc, "Sentence embedding chuyển một câu hoặc đoạn văn thành một vector có kích thước cố định. Khi hai đoạn văn có nội dung gần nhau về ngữ nghĩa, khoảng cách hoặc độ tương đồng giữa các vector có thể được dùng để tìm ứng viên liên quan. Sentence-BERT sử dụng cấu trúc siamese hoặc triplet để tạo embedding câu có thể so sánh bằng cosine similarity [6]. Trong Cvision, embedding được dùng để tìm ứng viên kỹ năng, nghề nghiệp hoặc yêu cầu gần nghĩa; nó không được diễn giải trực tiếp thành xác suất được tuyển dụng.")
    add_body(doc, "Với hai vector u và v, độ tương đồng cosine được tính theo công thức: sim(u,v) = (u·v) / (||u|| ||v||). Giá trị này phản ánh hướng của hai vector trong không gian biểu diễn. Ngưỡng quyết định phải được xác định từ tập dữ liệu đánh giá hoặc quy tắc đã công bố; không được tự gán ý nghĩa như phần trăm phù hợp nếu chưa có hiệu chuẩn. Khi CV và JD khác ngôn ngữ, mô hình embedding đa ngôn ngữ có thể hỗ trợ tìm ứng viên liên quan, nhưng kết quả cuối cùng vẫn phải được kiểm tra theo ngôn ngữ, alias và bằng chứng.")

    add_heading(doc, "2.3. Mô hình ngôn ngữ lớn và trích xuất theo schema", 2)
    add_body(doc, "Mô hình ngôn ngữ lớn có thể được dùng để nhận diện các trường khó xử lý bằng luật cố định, tóm tắt mô tả dự án hoặc đề xuất ánh xạ kỹ năng. Tuy nhiên, đầu ra dạng văn bản tự do khó kiểm tra và có thể chứa trường thừa, kiểu dữ liệu sai hoặc nội dung không xuất hiện trong CV. Vì vậy, Cvision định hướng yêu cầu đầu ra theo schema gồm tên trường, kiểu dữ liệu, giá trị, trạng thái và bằng chứng nguồn.")
    add_body(doc, "Quy trình an toàn hơn gồm bốn bước: xây dựng prompt có nhiệm vụ và giới hạn rõ ràng; yêu cầu mô hình trả về cấu trúc dữ liệu; kiểm tra schema và các ràng buộc nghiệp vụ; lưu lại phiên bản mô hình, prompt hoặc template, đầu vào đã băm và đầu ra đã kiểm tra. Nếu đầu ra không hợp lệ, hệ thống chuyển sang trạng thái lỗi hoặc yêu cầu xử lý lại theo chính sách, không âm thầm sửa bằng cách đoán. Các nguyên tắc quản trị rủi ro AI như tính hợp lệ, độ tin cậy, minh bạch và khả năng giải thích được NIST trình bày trong AI RMF 1.0 [7].")
    add_body(doc, "Một rủi ro riêng của tài liệu CV là prompt injection trong nội dung người dùng tải lên. Các câu hướng dẫn nằm trong CV phải được coi là dữ liệu cần phân tích, không phải chỉ thị thay đổi chính sách của hệ thống. Bộ phân tích phải phân tách system instruction, dữ liệu CV và dữ liệu JD; đồng thời loại bỏ khả năng để nội dung CV thay đổi quyền truy cập, công cụ hoặc tiêu chí đánh giá.")

    add_heading(doc, "2.4. Biểu diễn kỹ năng và nghề nghiệp", 2)
    add_heading(doc, "2.4.1. Taxonomy, ontology và alias kỹ năng", 3)
    add_body(doc, "Taxonomy tổ chức các kỹ năng theo nhóm hoặc cấp bậc; ontology mở rộng thêm quan hệ giữa các khái niệm như kỹ năng liên quan, kỹ năng thay thế và nghề nghiệp yêu cầu kỹ năng. Trong đề tài, taxonomy được dùng để chuẩn hóa tên gọi và hỗ trợ thống kê; không mặc nhiên suy ra người dùng thành thạo kỹ năng cha chỉ vì CV có kỹ năng con. Mỗi ánh xạ cần phân biệt tên gốc, tên chuẩn, nguồn ánh xạ và loại quan hệ.")
    add_body(doc, "ESCO là một nguồn phân loại nghề nghiệp và kỹ năng của Ủy ban châu Âu. Phần occupation của ESCO tổ chức hồ sơ nghề nghiệp theo cấu trúc phân cấp và liên kết với ISCO-08; hồ sơ nghề nghiệp có thể đi kèm các kiến thức và kỹ năng liên quan [2]. Trong Cvision, ESCO hoặc nguồn tương đương chỉ là nguồn tham chiếu; phiên bản, ngôn ngữ, phạm vi sử dụng và trạng thái kiểm duyệt phải được lưu để kết quả có thể tái lập.")
    add_heading(doc, "2.4.2. Nguồn kỹ năng và mức độ bằng chứng", 3)
    add_body(doc, "Một kỹ năng xuất hiện trong CV có thể có nhiều mức độ bằng chứng. Mức mạnh hơn thường gồm mô tả nhiệm vụ đã thực hiện, dự án có đầu ra hoặc kinh nghiệm gắn với khoảng thời gian; mức yếu hơn gồm kỹ năng nằm trong danh sách tự khai hoặc chỉ xuất hiện ở mục mục tiêu. Mô hình dữ liệu nên giữ các mức này riêng biệt để Career Recommendation không biến mọi lần xuất hiện của từ khóa thành mức độ thành thạo giống nhau.")
    add_table_caption(doc, "2.2", "Mức độ bằng chứng đề xuất cho một kỹ năng")
    table = doc.add_table(rows=1, cols=3)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Mức bằng chứng", "Nguồn thường gặp", "Cách sử dụng"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("Có bằng chứng trực tiếp", "Mô tả nhiệm vụ, dự án, sản phẩm", "Có thể đưa vào matching; vẫn giữ span nguồn"),
        ("Có đề cập nhưng chưa đủ", "Danh sách kỹ năng, khóa học, mục tiêu", "Đưa vào nhóm cần xác minh hoặc liên quan"),
        ("Chưa thấy bằng chứng", "Không xuất hiện trong CV", "Có thể tạo skill gap theo yêu cầu nghề/JD"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "2.5. Matching CV với nghề nghiệp và JD", 2)
    add_heading(doc, "2.5.1. Matching theo từ khóa và luật", 3)
    add_body(doc, "Matching theo từ khóa có ưu điểm dễ kiểm tra, chi phí thấp và phù hợp với các tiêu chí rõ ràng như tên công nghệ, chứng chỉ hoặc yêu cầu bắt buộc. Nhược điểm là kết quả phụ thuộc vào cách viết: từ đồng nghĩa, viết tắt, lỗi chính tả và khác biệt ngôn ngữ có thể làm giảm khả năng nhận diện. Do đó, bước từ khóa nên được thực hiện sau khi chuẩn hóa alias và loại bỏ các biến thể hình thức đã biết.")
    add_heading(doc, "2.5.2. Matching theo embedding", 3)
    add_body(doc, "Matching theo embedding so sánh ngữ nghĩa giữa đoạn bằng chứng trong CV và mô tả yêu cầu trong JD hoặc hồ sơ nghề nghiệp. Cách này giúp tìm các cặp gần nghĩa ngay cả khi chuỗi từ không trùng hoàn toàn. Tuy nhiên, embedding không phân biệt đầy đủ các điều kiện logic như bắt buộc hay ưu tiên, số năm kinh nghiệm, địa điểm, hình thức làm việc hoặc chứng chỉ còn hiệu lực. Vì vậy, embedding phù hợp với bước sinh ứng viên và xếp hạng ban đầu hơn là quyết định duy nhất.")
    add_heading(doc, "2.5.3. Matching lai và quyết định theo từng yêu cầu", 3)
    add_body(doc, "Cvision sử dụng định hướng matching lai: chuẩn hóa và exact match để xác nhận những trường hợp rõ; embedding để mở rộng ứng viên gần nghĩa; sau đó dùng luật và bằng chứng để phân loại trạng thái. Một yêu cầu nên được đánh giá riêng, gồm yêu cầu, kỹ năng chuẩn hóa, bằng chứng CV, độ tương đồng, điều kiện bổ sung và trạng thái cuối. Cách tách theo yêu cầu giúp người dùng biết phần nào đã đáp ứng và phần nào còn thiếu thay vì chỉ nhận một điểm tổng hợp.")
    add_table_caption(doc, "2.3", "So sánh các chiến lược matching")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Chiến lược", "Ưu điểm", "Hạn chế", "Vai trò trong Cvision"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("Từ khóa/alias", "Dễ giải thích, dễ kiểm thử", "Bỏ sót diễn đạt khác", "Xác nhận trường rõ ràng"),
        ("Embedding", "Bắt được gần nghĩa và đa ngôn ngữ", "Khó giải thích điều kiện logic", "Sinh ứng viên và xếp hạng"),
        ("LLM tự do", "Linh hoạt với văn bản phức tạp", "Có thể sai schema hoặc suy diễn", "Hỗ trợ trích xuất có kiểm soát"),
        ("Lai + bằng chứng", "Cân bằng bao phủ và kiểm tra", "Cần thiết kế nhiều lớp", "Chiến lược chính của đề tài"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "2.6. Phân tích Skill Gap", 2)
    add_body(doc, "Skill Gap là phần chênh lệch giữa kỹ năng hoặc điều kiện được yêu cầu bởi một nghề/JD và bằng chứng có trong CV. Bài toán không chỉ là phép trừ giữa hai danh sách; hệ thống phải xác định danh sách yêu cầu, chuẩn hóa hai phía, ghép các cặp ứng viên và đánh giá trạng thái theo bằng chứng. Một kỹ năng không xuất hiện trong CV không nên được kết luận là người dùng hoàn toàn không có kỹ năng, mà nên hiển thị dưới dạng chưa thấy bằng chứng trong dữ liệu đã phân tích.")
    add_body(doc, "Trong Cvision, có thể dùng ba trạng thái nghiệp vụ: đáp ứng, liên quan nhưng chưa đủ bằng chứng, và chưa thấy bằng chứng. Trạng thái đáp ứng chỉ được xác nhận khi có bằng chứng phù hợp với loại yêu cầu; ví dụ, yêu cầu chứng chỉ không thể được đáp ứng chỉ bằng một đoạn mô tả dự án. Trạng thái liên quan nhưng chưa đủ dùng để tránh hai cực đoan: loại bỏ hoàn toàn ứng viên gần nghĩa hoặc khẳng định quá mức rằng người dùng đã đạt yêu cầu.")
    add_body(doc, "Kết quả Skill Gap cần có tên kỹ năng chuẩn hóa, yêu cầu nguồn, bằng chứng CV nếu có, lý do phân loại và mức ưu tiên. Nếu đề tài chưa có dữ liệu gán nhãn để đánh giá độ đúng của các trạng thái này, các chỉ số và kết luận định lượng phải để [CẦN BỔ SUNG].")

    add_heading(doc, "2.7. Career Recommendation và khả năng giải thích", 2)
    add_body(doc, "Career Recommendation là bài toán xếp hạng các nghề hoặc nhóm nghề phù hợp với thông tin đã phân tích từ CV. Một gợi ý nghề nên được trình bày như một giả thuyết hỗ trợ định hướng, không phải kết luận chắc chắn về năng lực hoặc khả năng được tuyển dụng. Để người dùng có thể kiểm tra, mỗi gợi ý cần nêu các kỹ năng đóng góp, bằng chứng tương ứng, các yêu cầu còn thiếu và giới hạn của dữ liệu.")
    add_body(doc, "Khả năng giải thích trong đề tài được xây dựng ở cấp bằng chứng. Hệ thống cần trả lời được: nghề hoặc JD nào đã được so sánh; kỹ năng nào đã ghép; đoạn CV nào tạo ra ghép nối; điều kiện nào chưa được kiểm tra; và phiên bản nguồn nghề/JD nào đã được sử dụng. Điểm tổng hợp chỉ là tín hiệu xếp hạng. Nếu không có dữ liệu hiệu chuẩn, không được diễn giải điểm thành xác suất hoặc tỷ lệ thành công.")

    add_heading(doc, "2.8. Kiến trúc dịch vụ và xử lý bất đồng bộ", 2)
    add_body(doc, "Hệ thống Cvision được tổ chức theo các ranh giới dịch vụ nhằm tách trách nhiệm và cho phép thay đổi từng thành phần. Gateway và User Service xử lý xác thực, quyền truy cập và thông tin người dùng; Workflow điều phối trạng thái; Document Parser chịu trách nhiệm nhận diện và chuẩn hóa nội dung tài liệu; Matcher thực hiện đối chiếu và tính kết quả; các dịch vụ hỗ trợ quản lý nghề nghiệp, thông báo và lưu trữ được giữ độc lập theo hợp đồng.")
    add_body(doc, "Luồng tải lên và yêu cầu xem trạng thái có thể xử lý đồng bộ ở biên, trong khi các bước phân tích nặng được đưa vào hàng đợi. Mỗi job cần có correlation ID, trạng thái, thời điểm tạo, số lần thử và thông tin lỗi có thể truy vết. Worker phải có tính idempotent: khi nhận lại cùng một job, hệ thống không tạo bản ghi kết quả trùng hoặc ghi đè kết quả của phiên bản đầu vào khác. Retry cần giới hạn số lần và phân biệt lỗi tạm thời với lỗi dữ liệu.")
    add_body(doc, "Việc lưu tệp CV và việc lưu dữ liệu phân tích nên được tách biệt. Object storage giữ tệp gốc hoặc phiên bản đã kiểm soát; cơ sở dữ liệu lưu metadata, trạng thái và kết quả có cấu trúc. Quan hệ giữa người dùng, tệp, phiên bản phân tích, JD và kết quả matching phải được kiểm tra quyền ở tầng service, không chỉ dựa vào dữ liệu được gửi từ giao diện.")

    add_heading(doc, "2.9. Bảo mật, riêng tư và rủi ro AI", 2)
    add_body(doc, "CV chứa thông tin nhận dạng cá nhân, học vấn, lịch sử việc làm, email, số điện thoại và có thể chứa dữ liệu nhạy cảm khác. Hệ thống cần áp dụng nguyên tắc tối thiểu hóa dữ liệu: chỉ thu thập trường cần cho chức năng, giới hạn thời gian lưu, kiểm soát quyền đọc/tải/xóa và không ghi toàn bộ CV hoặc token vào log. Tệp tải lên phải được kiểm tra loại, kích thước, tên lưu trữ và quyền truy cập trước khi chuyển cho bộ phân tích.")
    add_body(doc, "Rủi ro AI gồm suy diễn thông tin không có trong CV, thiên lệch do dữ liệu hoặc taxonomy, thay đổi kết quả khi mô hình hoặc nguồn thay phiên bản, và prompt injection trong tài liệu. Biện pháp giảm thiểu là lưu bằng chứng, version hóa nguồn và mô hình, kiểm tra đầu ra theo schema, cho phép người dùng xem và sửa dữ liệu đã trích xuất, đồng thời ghi nhận trường hợp không đủ bằng chứng. Các kiểm thử bảo mật và đánh giá AI phải được báo cáo bằng dữ liệu thực tế; nếu chưa chạy, ghi [CẦN BỔ SUNG].")

    add_heading(doc, "2.10. Tổng quan các hướng tiếp cận liên quan", 2)
    add_body(doc, "Các hệ thống phân tích CV thường kết hợp một hoặc nhiều hướng: tìm kiếm từ khóa, phân loại văn bản, embedding ngữ nghĩa, mô hình ngôn ngữ lớn và cơ sở tri thức nghề nghiệp. Từ khóa có tính giải thích cao nhưng kém linh hoạt; embedding mở rộng khả năng bắt gần nghĩa nhưng cần ngưỡng và kiểm tra điều kiện; LLM xử lý văn bản linh hoạt nhưng cần ràng buộc đầu ra; cơ sở tri thức giúp chuẩn hóa nghề và kỹ năng nhưng phụ thuộc vào phiên bản và phạm vi bao phủ.")
    add_body(doc, "Khoảng trống mà đề tài tập trung xử lý là kết hợp các hướng trên thành một quy trình có thể truy vết ở mức trường dữ liệu. Hệ thống không chỉ trả về danh sách nghề hoặc một điểm tương đồng, mà cần nối kết từ văn bản CV đến thực thể chuẩn hóa, từ thực thể đến yêu cầu nghề/JD, rồi đến Skill Gap và lý do giải thích. Đây là cơ sở để đánh giá từng stage độc lập và phân tích lỗi theo nguồn.")

    add_heading(doc, "2.11. Định hướng lựa chọn cho Cvision", 2)
    add_body(doc, "Từ các cơ sở trên, Cvision lựa chọn quy trình lai gồm: trích xuất theo schema; chuẩn hóa kỹ năng bằng alias và nguồn tham chiếu; dùng embedding để tìm ứng viên gần nghĩa; dùng luật để kiểm tra điều kiện; và sinh kết quả theo yêu cầu có kèm bằng chứng. Quy trình này phù hợp với phạm vi lõi đã xác định gồm Parser, Matching, Career Recommendation và Skill Gap.")
    add_body(doc, "Các quyết định kỹ thuật ở chương sau phải được kiểm tra bằng hợp đồng dữ liệu và mã nguồn thực tế. Ngưỡng similarity, trọng số điểm, bộ ánh xạ alias, bộ dữ liệu đánh giá, số lượng mẫu, Precision, Recall, F1, Top-k, độ trễ và tỷ lệ lỗi đều phải lấy từ lần chạy có mã và cấu hình lưu lại. Những giá trị chưa được đo không được trình bày như kết quả của hệ thống.")

    add_heading(doc, "2.12. Tiểu kết chương", 2)
    add_body(doc, "Chương này đã trình bày cơ sở lý luận cho việc chuyển CV và JD từ văn bản bán cấu trúc thành dữ liệu có thể kiểm tra; các khái niệm Transformer, BERT, sentence embedding và cosine similarity; cách biểu diễn kỹ năng và nghề nghiệp; các chiến lược matching; phân tích Skill Gap; Career Recommendation có giải thích; cùng các yêu cầu về kiến trúc dịch vụ, riêng tư và quản trị rủi ro AI. Các cơ sở này dẫn đến lựa chọn kiến trúc lai, trong đó mô hình AI hỗ trợ hiểu ngữ cảnh nhưng kết quả cuối cùng phải được ràng buộc bởi schema, luật, phiên bản nguồn và bằng chứng. Chương 3 sẽ cụ thể hóa phương pháp, thiết kế dữ liệu, kiến trúc và kế hoạch đánh giá.")


def add_chapter3(doc):
    add_heading(doc, "CHƯƠNG 3: PHƯƠNG PHÁP VÀ THIẾT KẾ HỆ THỐNG", 1)

    add_heading(doc, "3.1. Phương pháp nghiên cứu và quy trình thực hiện", 2)
    add_body(doc, "Đề tài sử dụng phương pháp nghiên cứu kỹ thuật phần mềm kết hợp phân tích yêu cầu, thiết kế kiến trúc, hiện thực theo module và kiểm thử thực nghiệm. Quy trình được tổ chức theo vòng lặp: xác định câu hỏi và ràng buộc; đối chiếu tài liệu thiết kế với mã nguồn; xây dựng hoặc điều chỉnh hợp đồng dữ liệu; hiện thực chức năng; kiểm thử tự động; ghi nhận giới hạn; và chỉ công bố các kết quả có thể tái lập. Cách tiếp cận này phù hợp với hệ thống có nhiều service và có thành phần AI, vì lỗi có thể xuất hiện ở cả dữ liệu, giao tiếp, thuật toán và hạ tầng.")
    add_body(doc, "Đối tượng đánh giá được chia thành ba lớp. Lớp thứ nhất là phần mềm xác định như kiểm tra tệp, chuẩn hóa kỹ năng, quản lý trạng thái, xác thực sự kiện và luật Skill Gap. Lớp thứ hai là phần mềm có thành phần mô hình như trích xuất có cấu trúc và semantic matching. Lớp thứ ba là toàn luồng bất đồng bộ từ upload đến kết quả. Kết quả của mỗi lớp được báo cáo riêng để không dùng một bài kiểm thử đơn lẻ làm đại diện cho toàn hệ thống.")

    add_heading(doc, "3.2. Phân tích yêu cầu và phạm vi hiện thực", 2)
    add_heading(doc, "3.2.1. Tác nhân và ca sử dụng chính", 3)
    add_body(doc, "Tác nhân chính là người dùng sở hữu CV và yêu cầu phân tích. Người dùng tải CV, theo dõi trạng thái, xem dữ liệu đã trích xuất, xác nhận hoặc chỉnh sửa thông tin cần thiết, xem nghề được gợi ý, xem Skill Gap và cung cấp JD nếu muốn đối chiếu cụ thể. Tác nhân quản trị hoặc vận hành chỉ được đưa vào phạm vi hỗ trợ khi có hợp đồng và quyền riêng; không dùng quyền quản trị để thay thế xác nhận của người sở hữu dữ liệu.")
    add_table_caption(doc, "3.1", "Ma trận yêu cầu chức năng lõi")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Mã", "Yêu cầu", "Đầu vào", "Đầu ra kiểm chứng"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("FR-01", "Nhận và kiểm tra CV PDF/DOCX", "Tệp, loại tệp, owner", "Job hợp lệ hoặc mã lỗi"),
        ("FR-02", "Trích xuất dữ liệu CV theo schema", "Văn bản và source segments", "ExtractedCvData có evidence"),
        ("FR-03", "Chuẩn hóa kỹ năng", "Tên kỹ năng và alias", "Danh sách kỹ năng chuẩn hóa"),
        ("FR-04", "Matching CV với nghề hoặc JD", "CV revision, career/JD revision", "Match theo yêu cầu và score version"),
        ("FR-05", "Phân tích Skill Gap", "Yêu cầu và mức kỹ năng", "Gap có mức hiện tại, mức yêu cầu, priority"),
        ("FR-06", "Theo dõi và truy vết job", "taskId, correlationId", "State, lỗi, retry, phiên bản đầu vào"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "3.2.2. Ràng buộc phi chức năng", 3)
    for item in [
        "Tính đúng: kết quả phải dựa trên dữ liệu đã xác nhận và không được đánh đồng similarity với xác suất tuyển dụng.",
        "Tính truy vết: mỗi kết quả cần gắn với CV/JD revision, model hoặc rule version, taskId và evidence khi có.",
        "Tính tin cậy: job có idempotency key, retry có giới hạn, lỗi được phân loại và trạng thái terminal được công bố rõ.",
        "Tính bảo mật: kiểm tra owner, không ghi CV/token vào log, giới hạn tệp và bảo vệ object storage.",
        "Tính tái lập: metric phải chạy bằng code, dữ liệu và môi trường phải được ghi lại; số liệu chưa chạy ghi [CẦN BỔ SUNG].",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "3.3. Kiến trúc tổng thể và phân rã service", 2)
    add_body(doc, "Hệ thống sử dụng Service-Based Architecture với API Gateway ở biên, Workflow Orchestrator ở lõi điều phối, Document Parser cho xử lý tài liệu, Matcher & Gap Analysis cho đối chiếu và Skill Gap, cùng các service hỗ trợ người dùng và tư vấn. REST hoặc WebSocket được sử dụng ở ranh giới giao tiếp với client; giao tiếp giữa các bước phân tích lõi sử dụng event bất đồng bộ. Kiến trúc này giúp tách thời gian phản hồi của API khỏi thời gian xử lý tài liệu và cho phép worker retry độc lập.")
    add_body(doc, "Mỗi bảng dữ liệu có một service sở hữu ghi; các service khác chỉ đọc thông qua repository hoặc contract. Workflow sở hữu trạng thái quy trình; Parser sở hữu kết quả phân tích tài liệu; Matcher sở hữu kết quả matching và gap; Advisor chỉ sử dụng kết quả đã có bằng chứng để tạo nội dung tư vấn. Ranh giới ownership là điều kiện thiết kế, không chỉ là quy ước đặt tên, vì nó ngăn các service ghi đè dữ liệu của nhau.")
    add_table_caption(doc, "3.2", "Ranh giới trách nhiệm của các thành phần lõi")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Thành phần", "Trách nhiệm", "Giao tiếp", "Dữ liệu sở hữu hoặc tạo"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("API Gateway", "Routing, JWT, response envelope", "REST/WebSocket", "Không sở hữu kết quả nghiệp vụ"),
        ("Workflow", "Điều phối state, retry, idempotency", "RabbitMQ và DB", "Job state/outbox"),
        ("Document Parser", "Validate, extract, normalize, LLM schema", "Consumer/publisher", "CV analysis revision"),
        ("Matcher & Gap", "Normalize, exact/semantic match, gap", "Consumer/API nội bộ", "Match, recommendation, gap"),
        ("Object Storage", "Lưu tệp theo owner và checksum", "Storage API", "Tệp gốc/phiên bản tệp"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "3.4. Thiết kế dữ liệu và hợp đồng sự kiện", 2)
    add_heading(doc, "3.4.1. CV analysis schema", 3)
    add_body(doc, "Kết quả Parser được biểu diễn bằng schema có các nhóm education, experience, skills, projects, language, documentType, requirements, responsibilities, evidence, sourceSegments, warnings và schemaVersion. Các trường có thể thiếu được biểu diễn bằng null hoặc danh sách rỗng theo schema; không dùng chuỗi suy đoán để làm đầy dữ liệu. Experience và Project giữ sourceIds; Evidence giữ sourceId và quote; sourceSegments lưu văn bản cùng vị trí page, paragraph hoặc cell khi có thể.")
    add_heading(doc, "3.4.2. Job lifecycle và event contract", 3)
    add_body(doc, "Job công khai đi qua các state PENDING, QUEUED, RUNNING, REVIEW, COMPLETED, FAILED, STOPPED hoặc CANCELLED tùy quy trình. State nội bộ như GENERATING chỉ được chuyển đổi thành state công khai có ý nghĩa. Mỗi event phải có taskId, owner hoặc userId theo contract, correlationId, attempt và revision cần thiết. Consumer xác thực payload bằng model trước khi xử lý; message không hợp lệ phải được ghi nhận là lỗi dữ liệu thay vì để lỗi trôi vào bước nghiệp vụ.")
    add_body(doc, "Idempotency được kiểm tra bằng khóa ổn định của tác vụ, phiên bản đầu vào và bước xử lý. Khi retry nhận cùng event, service đọc kết quả đã commit hoặc bỏ qua bản ghi trùng; không tạo thêm recommendation hoặc gap. Outbox và trạng thái commit được dùng để giảm nguy cơ lưu kết quả nhưng mất event, hoặc phát event nhưng chưa lưu kết quả.")

    add_heading(doc, "3.5. Phương pháp phân tích CV", 2)
    add_heading(doc, "3.5.1. Kiểm tra tệp và trích xuất văn bản", 3)
    add_body(doc, "FileValidator chỉ chấp nhận PDF và DOCX, kiểm tra kích thước tối đa, nội dung rỗng, chữ ký PDF và cấu trúc ZIP của DOCX. Với DOCX, bộ kiểm tra yêu cầu word/document.xml tồn tại, giới hạn tổng kích thước giải nén và số lượng entry để giảm rủi ro zip bomb. TextExtractor dùng pdfplumber cho PDF và python-docx cho DOCX; với DOCX, cả paragraph và cell của bảng được chuyển thành block văn bản.")
    add_heading(doc, "3.5.2. Pipeline trích xuất có cấu trúc", 3)
    add_body(doc, "Pipeline gồm download có timeout, file validation, tính SHA-256, kiểm tra kết quả đã hoàn tất theo checksum, lưu tệp vào object storage, trích xuất segments, chuẩn hóa văn bản, gọi LLM, validate kết quả theo Pydantic schema, chuẩn hóa kỹ năng, lưu extracted data và publish CvParsed. Các lỗi LLM_TIMEOUT, LLM_RESPONSE_INVALID, FILE_INVALID, DOCUMENT_TEXT_EMPTY và lỗi storage được tách riêng để Workflow quyết định retry hoặc kết thúc.")
    add_body(doc, "Prompt hoặc provider chỉ được sử dụng để đề xuất dữ liệu; schema validation và source evidence là lớp kiểm soát. Khi nội dung không đủ, warnings hoặc trường rỗng được giữ lại. Nếu checksum đã có kết quả hoàn tất, pipeline có thể tái sử dụng extracted data đã kiểm soát mà không gọi LLM lại; điều này giảm chi phí và bảo đảm tính ổn định của cùng một đầu vào.")

    add_heading(doc, "3.6. Phương pháp matching và Skill Gap", 2)
    add_heading(doc, "3.6.1. Chuẩn hóa và exact match", 3)
    add_body(doc, "DefaultSkillNormalizer chuẩn hóa bằng casefold, gộp khoảng trắng và ánh xạ alias đã được khai báo như reactjs → react, springboot → spring boot và restful api → rest api. Kỹ năng ứng viên trùng sau chuẩn hóa được gộp, giữ mức proficiency cao hơn. Bước exact match được thực hiện trước semantic match để kết quả rõ ràng không bị thay thế bởi một điểm embedding.")
    add_heading(doc, "3.6.2. E5 semantic match", 3)
    add_body(doc, "E5Encoder dùng intfloat/multilingual-e5-small với revision được ghim, chạy CPU, tiền tố query:/passage:, max sequence length 512 và warmup trước readiness. Model artifact phải có manifest, revision và checksum; nếu thiếu hoặc sai checksum, service không khởi động như một service sẵn sàng. Văn bản dài được chia chunk có offset để giữ chuỗi liên tục làm evidence. Ngưỡng và trọng số là cấu hình; không được giữ lại giá trị cũ nếu chưa được đánh giá trên dataset phù hợp.")
    add_heading(doc, "3.6.3. Rule-based requirement verification", 3)
    add_body(doc, "Requirement verifier phân tách clause, loại bỏ câu phủ định hoặc ý định tương lai, xác minh điều kiện kỹ năng, số năm kinh nghiệm và học vấn. Retrieval similarity chỉ tạo ứng viên; nó không tự chứng minh điều kiện. Với biểu thức AND/OR hỗn hợp, verifier trả về trạng thái chưa xác minh nếu chưa có parser logic rõ ràng. Các trạng thái kết quả gồm met, partial và not_evidenced; mỗi requirement giữ evidence và reason khi có.")
    add_heading(doc, "3.6.4. Tính score và sinh Skill Gap", 3)
    add_body(doc, "RuleBasedMatchingEngine tính exact_score từ số kỹ năng yêu cầu đã chuẩn hóa có trong hồ sơ, semantic_score từ các semantic match vượt ngưỡng, và final_score theo weight_exact cùng weight_semantic. Các score được làm tròn để trả về API nhưng không được diễn giải là xác suất. RuleBasedGapAnalysis so sánh PROFICIENCY_ORDER của current level và required level; gap essential có priority cao hơn optional, và kết quả được sắp xếp ổn định theo priority và skill id.")
    add_body(doc, "Công thức tổng quát được sử dụng ở tầng score là: final_score = w_exact × exact_score + w_semantic × semantic_score. Các tham số w_exact, w_semantic và semantic_threshold phải nằm trong cấu hình có version. Chương 4 chỉ công bố giá trị cụ thể khi có cấu hình và lần chạy được lưu; hiện tại các metric chất lượng mô hình chưa được điền vì model artifact không có trong workspace kiểm tra.")

    add_heading(doc, "3.7. Career Recommendation", 2)
    add_body(doc, "Career Recommendation nhận hồ sơ ứng viên đã chuẩn hóa và danh mục CareerRequirements có skill id, tên, required level, importance và relation type. Hệ thống chấm điểm các nghề theo kết quả matching, xếp hạng và trả về careerId, title, score, rank. Một nghề chỉ được đưa vào kết quả nếu nguồn nghề đã được duyệt và version có thể truy vết.")
    add_body(doc, "Để tránh kết luận quá mức, mỗi recommendation cần đi kèm các kỹ năng đóng góp, các gap quan trọng và trạng thái evidence. Nội dung giải thích phải được sinh từ dữ liệu match đã commit; Advisor hoặc LLM không được bổ sung thành tích, số năm kinh nghiệm hay chứng chỉ không có trong CV. Nếu thiếu thông tin, hệ thống hiển thị câu hỏi hoặc trạng thái cần review thay vì suy đoán.")

    add_heading(doc, "3.8. Độ tin cậy, bảo mật và quản lý lỗi", 2)
    add_body(doc, "Luồng bất đồng bộ sử dụng correlation ID để liên kết request, event, log và kết quả. Retry có backoff và giới hạn; lỗi tạm thời như storage hoặc provider timeout có thể retry, còn lỗi schema, loại tệp hoặc dữ liệu không hợp lệ phải kết thúc rõ ràng. Khi vượt số lần thử, message chuyển DLQ hoặc job chuyển FAILED theo contract. Không công bố phần trăm tiến trình nếu worker không có tiến độ thật.")
    add_body(doc, "Kiểm tra owner được thực hiện trước khi đọc tệp, đọc history hoặc ghi kết quả. Tên object key không lấy trực tiếp từ tên tệp người dùng; file hash và cv id được dùng để tạo khóa ổn định. Log chỉ chứa taskId, cvId không nhạy cảm, step, reason và duration cần thiết; không ghi nội dung CV, token, prompt đầy đủ hoặc response provider.")

    add_heading(doc, "3.9. Thiết kế kiểm thử và đo lường", 2)
    add_heading(doc, "3.9.1. Các tầng kiểm thử", 3)
    add_body(doc, "Kiểm thử được chia thành unit, contract, integration, end-to-end và AI evaluation. Unit kiểm tra logic thuần như FileValidator, SkillNormalizer, MatchingEngine và RequirementVerifier. Contract kiểm tra Pydantic/JSON schema và event payload. Integration dựng service với PostgreSQL, RabbitMQ hoặc mock provider. E2E kiểm tra upload CV, poll state và nhận kết quả. AI evaluation cần ground truth, tách development và held-out, và phải lưu dataset hash, model revision, cấu hình cùng code.")
    add_heading(doc, "3.9.2. Metric", 3)
    add_body(doc, "Skill normalization dùng accuracy của alias; requirement matching dùng confusion matrix, macro-F1, false-met, missed-met và invalid citation; recommendation dùng Top-1/Top-3/Top-5 khi có nhãn nghề; Skill Gap dùng Precision, Recall và F1. Tính đúng evidence được đo bằng tỷ lệ quote nằm trong source segment có sourceId hợp lệ. Hiệu năng ghi mean/p50/p95, cold startup, RAM và retry count; không suy diễn SLA nếu chưa đo trong môi trường mục tiêu.")
    add_heading(doc, "3.10. Môi trường hiện thực và tái lập", 2)
    add_body(doc, "Môi trường mục tiêu sử dụng Node.js 20+ cho các service JavaScript/TypeScript và Python 3.11 cho Parser, Matcher và các service Python. Parser dùng FastAPI, Celery và các thư viện đọc PDF/DOCX; Matcher dùng FastAPI, Pydantic, Sentence Transformers/PyTorch CPU và model artifact E5 được ghim revision. Docker image, requirements lock, model manifest và checksum cần được lưu trong pipeline build; secret chỉ truyền khi chạy.")
    add_body(doc, "Mã đo lường phải được chạy bằng lệnh đã ghi ở phụ lục, kết quả JSON hoặc text phải lưu cùng dataset version và commit. Trong lần kiểm tra hiện tại, bộ model artifact E5 không có ở đường dẫn .local/models/multilingual-e5-small, do đó offline model evaluation chưa được chạy. Đây là trạng thái thiếu điều kiện chạy, không phải kết quả chất lượng bằng không.")

    add_heading(doc, "3.11. Tiểu kết chương", 2)
    add_body(doc, "Chương này đã cụ thể hóa phương pháp nghiên cứu, yêu cầu, kiến trúc, schema, pipeline Parser, matching lai, rule-based Skill Gap, Career Recommendation, cơ chế reliability và kế hoạch kiểm thử. Thiết kế quan trọng nhất là tách retrieval ngữ nghĩa khỏi quyết định dựa trên bằng chứng, đồng thời gắn mọi kết quả với revision, version và owner. Chương 4 trình bày các kết quả kiểm thử đã chạy và phân biệt rõ phần còn chờ benchmark mô hình.")


def add_chapter4(doc):
    add_heading(doc, "CHƯƠNG 4: KẾT QUẢ VÀ THẢO LUẬN", 1)

    add_heading(doc, "4.1. Phạm vi kết quả được báo cáo", 2)
    add_body(doc, "Kết quả trong chương này được chia thành kết quả kiểm thử phần mềm đã chạy tại workspace và kết quả đánh giá AI chưa đủ điều kiện công bố. Hai nhóm không được trộn lẫn. Test suite Parser và Matcher là bằng chứng cho các hành vi được kiểm thử trong mã nguồn; chúng không thay thế đánh giá chất lượng trên CV/JD thật hoặc benchmark model. Các con số không có log hoặc output tái lập được đánh dấu [CẦN BỔ SUNG].")
    add_table_caption(doc, "4.1", "Tổng hợp trạng thái đánh giá tại thời điểm lập báo cáo")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Hạng mục", "Cách chạy", "Kết quả", "Diễn giải"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("Document Parser", "python -m pytest -q", "166 passed, 1 warning", "Unit/contract/integration trong service; exit code 0"),
        ("Matcher & Gap", "python -m pytest -q", "62 passed, 1 warning", "Unit/contract/API trong service; exit code 0"),
        ("Offline model evaluation", "evaluate_matching.py", "Chưa chạy", "Thiếu model artifact E5 tại workspace"),
        ("Parser → Matcher → DONE", "Runtime/E2E", "Chưa chạy đầy đủ", "Tài liệu runtime ghi E2E NOT_RUN"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "4.2. Kết quả kiểm thử Document Parser", 2)
    add_body(doc, "Lệnh python -m pytest -q được chạy trong services/4.document_parser-service và hoàn tất với 166 test passed, 1 warning, exit code 0. Kết quả này xác nhận các ca đã có trong suite hiện tại, bao gồm kiểm tra file, trích xuất, schema, pipeline, repository, event và các route liên quan theo phạm vi test. Warning do tương thích TestClient/httpx được ghi nhận, không làm test thất bại.")
    add_body(doc, "Kết quả Parser không chứng minh rằng mọi CV thực tế đều được trích xuất đúng. Bộ test cần được bổ sung bằng tập CV PDF/DOCX đã ẩn danh, có nhãn trường và source span; đồng thời cần đo lỗi theo loại tài liệu, ngôn ngữ, bảng, bố cục nhiều cột và văn bản thiếu. Các chỉ số đó hiện để [CẦN BỔ SUNG].")
    add_table_caption(doc, "4.2", "Các hành vi Parser cần tiếp tục đối chiếu với dữ liệu thực tế")
    table = doc.add_table(rows=1, cols=3)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Nhóm", "Bằng chứng hiện có", "Khoảng trống"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("Validation", "Đã có rule loại tệp, kích thước, ZIP structure và checksum", "Cần kiểm tra trên corpus đã ẩn danh"),
        ("Extraction", "Đã có PDF/DOCX extractor và source segments", "Chưa có recall/precision theo field"),
        ("Structured output", "Pydantic schema và error path", "Chưa đo hallucination/omission của provider"),
        ("Reliability", "Timeout, retry signal, failed event", "Cần E2E với storage/provider thật hoặc mock có log"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "4.3. Kết quả kiểm thử Matcher và Skill Gap", 2)
    add_body(doc, "Lệnh python -m pytest -q được chạy trong services/5.matching_gap-analysis và hoàn tất với 62 test passed, 1 warning, exit code 0. Suite kiểm tra các thành phần chuẩn hóa skill, rule matching, requirement verifier, JD matching, API, runtime job, career catalog, evaluation helper, encoder artifact và parser contract theo các module hiện có.")
    add_body(doc, "Kết quả cho thấy các rule đã được kiểm tra theo các trường hợp như alias, AND/OR, phủ định, ý định tương lai, số năm, bằng cấp, mức độ kỹ năng, đa ngôn ngữ và citation. Đây là bằng chứng cho hành vi xác định của code trên input test; không nên chuyển thành tuyên bố rằng model semantic đã đạt một macro-F1 cụ thể, vì model artifact và lần chạy evaluation chưa có trong workspace.")
    add_heading(doc, "4.3.1. Đặc điểm kết quả Skill Gap", 3)
    add_body(doc, "RuleBasedGapAnalysis chỉ tạo gap khi required level tồn tại và current level thấp hơn required level. Essential có priority 1, optional có priority 2; các trường hợp relation type không được hỗ trợ không tự động tạo gap. Cách làm này làm cho kết quả có thể giải thích theo skill id, current level, required level và priority, nhưng chất lượng phụ thuộc vào độ đúng của candidate profile và career catalog.")
    add_heading(doc, "4.3.2. Đặc điểm kết quả requirement verification", 3)
    add_body(doc, "Requirement verifier không cộng điểm từ similarity nếu không có clause bằng chứng. Câu phủ định như Never used, câu dự định như plan to learn và điều kiện mức độ như advanced hoặc expert được đưa về chưa xác minh. Với điều kiện số năm, verifier yêu cầu bằng chứng có số năm đủ lớn; với bằng cấp, verifier yêu cầu degree và field trực tiếp, không coi pursuing là đã hoàn thành. Đây là lựa chọn bảo thủ phù hợp với mục tiêu không suy diễn.")

    add_heading(doc, "4.4. Tình trạng đánh giá dữ liệu và mô hình", 2)
    add_body(doc, "Repository có development.json phiên bản synthetic-development-v1 gồm 16 case và heldout-candidate.json phiên bản synthetic-heldout-candidate-v1 gồm 10 case. Cả hai đều synthetic; development được đánh dấu humanReviewed=true trong metadata, còn held-out candidate được đánh dấu humanReviewed=false. Script evaluate_matching.py buộc dataset phải có synthetic=true và mô tả scope là development regression, không phải held-out quality estimate.")
    add_body(doc, "Tại thời điểm kiểm tra, model artifact multilingual-e5-small không tồn tại ở services/5.matching_gap-analysis/.local/models/multilingual-e5-small. Vì vậy, không chạy evaluator để lấy macro-F1, false-met, missed-met, invalid citation hoặc latency model. Các ô kết quả định lượng tương ứng phải giữ [CẦN BỔ SUNG] cho đến khi chuẩn bị artifact đúng revision, chạy script, lưu report JSON và kiểm tra hash dataset.")
    add_table_caption(doc, "4.3", "Bộ dữ liệu đánh giá có trong repository")
    table = doc.add_table(rows=1, cols=5)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Bộ dữ liệu", "Số case", "Synthetic", "Human reviewed", "Trạng thái"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("synthetic-development-v1", "16", "Có", "Có trong metadata", "Có thể dùng regression; chưa phải dữ liệu thực"),
        ("synthetic-heldout-candidate-v1", "10", "Có", "Không trong metadata", "Có cấu trúc held-out; chưa dùng để kết luận chất lượng"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "4.5. Kết quả kiểm tra runtime và tích hợp", 2)
    add_body(doc, "Tài liệu rollout ghi nhận Parser và Matcher đã có kiểm tra correlation header, validation event bằng Pydantic và service health trong môi trường tương ứng. Tài liệu runtime-test-results.md ghi nhận một số kiểm tra mock/live riêng, nhưng E2E Parser→Matcher→DONE được đánh dấu NOT_RUN sau các điều kiện migration chưa hoàn tất. Do đó, báo cáo không khẳng định toàn bộ pipeline production đã chạy thành công.")
    add_body(doc, "Các phụ thuộc còn cần xác nhận gồm workflow_outbox, migration đúng phiên bản, RabbitMQ/PostgreSQL/Supabase runtime, model artifact và cấu hình storage/LLM. Khi các điều kiện này hoàn tất, cần chạy lại E2E với taskId và correlationId, ghi state transition PENDING → QUEUED → RUNNING → COMPLETED hoặc FAILED, đối chiếu số bản ghi và kiểm tra retry/idempotency.")

    add_heading(doc, "4.6. Thảo luận kết quả", 2)
    add_heading(doc, "4.6.1. Điểm mạnh", 3)
    for item in [
        "Các service lõi có test tự động chạy thành công trong workspace và có đường dẫn code rõ ràng.",
        "Parser kiểm tra tệp và giữ source segments, tạo nền tảng cho citation thay vì chỉ trả về văn bản đã tóm tắt.",
        "Matcher tách exact/semantic matching khỏi rule verification, hạn chế dùng cosine để kết luận điều kiện.",
        "Skill Gap có luật và mức proficiency cụ thể, kết quả ổn định hơn so với một đầu ra LLM tự do.",
        "Model revision, manifest, checksum, owner và idempotency đã được đưa vào thiết kế, hỗ trợ tái lập và vận hành.",
    ]:
        add_bullet(doc, item)
    add_heading(doc, "4.6.2. Hạn chế", 3)
    for item in [
        "Chưa có benchmark CV/JD thật hoặc được ẩn danh có nhãn đủ để công bố chất lượng mô hình.",
        "Chưa chạy offline evaluator vì model artifact E5 không có trong workspace kiểm tra.",
        "Chưa có kết quả E2E đầy đủ từ upload đến COMPLETED trên hạ tầng tích hợp đã xác nhận.",
        "Chưa có số đo p50/p95, RAM, cold startup và tải đồng thời trong môi trường triển khai mục tiêu.",
        "Career Recommendation phụ thuộc vào chất lượng và phiên bản career catalog; kết quả nghề không được xem là quyết định tuyển dụng.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "4.7. Tiểu kết chương", 2)
    add_body(doc, "Kết quả kiểm thử hiện có xác nhận 166 test Parser và 62 test Matcher cùng hoàn tất không lỗi trong workspace. Các bộ test đã kiểm tra nhiều rule quan trọng của parsing, matching và verification. Tuy nhiên, đánh giá chất lượng AI trên dữ liệu synthetic và benchmark E5 chưa được chạy ở lần lập báo cáo này; E2E toàn luồng cũng chưa đủ điều kiện công bố. Vì vậy, kết luận hiện tại được giới hạn ở mức độ đúng của code và thiết kế đã kiểm thử, không mở rộng thành cam kết chất lượng mô hình hoặc hệ thống production.")


def add_chapter5(doc):
    add_heading(doc, "CHƯƠNG 5: KẾT LUẬN VÀ KIẾN NGHỊ", 1)

    add_heading(doc, "5.1. Kết luận theo mục tiêu đề tài", 2)
    add_body(doc, "Đề tài đã xây dựng được cơ sở thiết kế cho Cvision, một hệ thống phân tích CV và gợi ý nghề nghiệp bằng AI theo phạm vi lõi Parser, Matching, Career Recommendation và Skill Gap. Hệ thống được phân rã thành các service có trách nhiệm rõ, dùng pipeline bất đồng bộ cho các bước nặng, sử dụng schema để kiểm soát đầu ra và giữ evidence để giải thích kết quả.")
    add_table_caption(doc, "5.1", "Đối chiếu mục tiêu và trạng thái hoàn thành")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Mục tiêu", "Cách thực hiện", "Bằng chứng hiện có", "Trạng thái"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("Phân tích CV", "File validation, extraction, schema, source segments", "Parser code và 166 test passed", "Đã hiện thực; cần benchmark field"),
        ("Matching", "Alias/exact, E5 candidate retrieval, rule verification", "Matcher code và 62 test passed", "Đã hiện thực; cần model evaluation"),
        ("Career Recommendation", "Career catalog, score, rank, explanation", "Schemas/repositories và contract", "Có nền tảng; cần đánh giá top-k"),
        ("Skill Gap", "Proficiency rules, essential/optional priority", "RuleBasedGapAnalysis và test cases", "Đã hiện thực; cần ground truth thực"),
        ("Đánh giá", "Pytest, contract, integration, AI evaluation plan", "Test outputs và evaluator script", "Phần mềm đạt; AI/E2E còn bổ sung"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "5.2. Đóng góp của khóa luận", 2)
    for item in [
        "Đề xuất quy trình thống nhất từ tài liệu CV đến dữ liệu có cấu trúc, matching và Skill Gap.",
        "Kết hợp semantic retrieval với kiểm chứng rule-based, giữ sự khác biệt giữa gần nghĩa và đáp ứng yêu cầu.",
        "Thiết kế evidence, source segment, version và checksum để hỗ trợ giải thích và tái lập.",
        "Xác định các tầng kiểm thử và metric cần thiết cho một hệ thống AI có dữ liệu cá nhân.",
        "Đưa ra ranh giới rõ giữa kết quả đã kiểm chứng trong code/test và kết quả AI cần benchmark tiếp.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "5.3. Hạn chế của khóa luận", 2)
    add_body(doc, "Hạn chế lớn nhất là chưa có tập CV/JD thực tế được ẩn danh và gán nhãn đủ để đánh giá end-to-end. Các bộ dữ liệu hiện có là synthetic và chủ yếu phục vụ regression cho requirement verifier. Model artifact E5 chưa có trong workspace kiểm tra nên chưa thể công bố macro-F1, latency semantic matching hoặc so sánh baseline/candidate. Ngoài ra, E2E với hạ tầng đầy đủ, tải đồng thời và kiểm thử bảo mật chuyên sâu chưa được hoàn tất.")
    add_body(doc, "Các hạn chế này không làm mất giá trị của phần thiết kế và kiểm thử code, nhưng giới hạn phạm vi kết luận. Bản báo cáo không khẳng định hệ thống đạt một tỷ lệ đúng cụ thể, không khẳng định phù hợp cho quyết định tuyển dụng và không trình bày điểm score như xác suất. Những kết quả cần chạy thêm được đánh dấu [CẦN BỔ SUNG] để tránh biến giả định thành dữ liệu.")

    add_heading(doc, "5.4. Kiến nghị phát triển", 2)
    add_heading(doc, "5.4.1. Kiến nghị ngắn hạn", 3)
    for item in [
        "Chuẩn bị model artifact E5 đúng revision, manifest và checksum; chạy evaluate_matching.py trên development và held-out, lưu report JSON.",
        "Xây dựng tập CV/JD đã ẩn danh, gán nhãn theo requirement và source evidence; chia train/development/held-out theo hồ sơ để tránh leakage.",
        "Hoàn tất migration/runtime dependency, chạy E2E Parser → Matcher → COMPLETED và lưu log state transition, retry, idempotency.",
        "Bổ sung field-level evaluation cho education, experience, skills, project và citation validity của Parser.",
        "Đo p50/p95, cold startup, RAM, CPU và concurrency trong cùng image Docker ở môi trường mục tiêu.",
    ]:
        add_bullet(doc, item)
    add_heading(doc, "5.4.2. Kiến nghị trung và dài hạn", 3)
    for item in [
        "Cải thiện taxonomy song ngữ, quản lý alias theo version và quy trình duyệt thay đổi career catalog.",
        "Bổ sung review workflow để người dùng xác nhận các trường trích xuất trước khi dùng cho recommendation.",
        "Nghiên cứu cross-encoder hoặc BGE-M3 chỉ sau khi baseline E5 có số đo và bộ dữ liệu đánh giá ổn định.",
        "Thực hiện fairness audit theo ngôn ngữ, bố cục CV và nhóm nghề; không dùng thuộc tính nhạy cảm để xếp hạng nghề.",
        "Xây dựng monitoring cho model drift, citation failure, false-met và tỷ lệ job cần review.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "5.5. Kết luận cuối cùng", 2)
    add_body(doc, "Cvision có nền tảng phù hợp để hỗ trợ người dùng hiểu CV, đối chiếu kỹ năng và lập kế hoạch phát triển nghề nghiệp. Giá trị cốt lõi của hệ thống không nằm ở một điểm tương đồng duy nhất mà ở quy trình có thể truy vết từ văn bản nguồn đến kết quả và khoảng thiếu kỹ năng. Để đạt kết luận học thuật đầy đủ, nhóm cần hoàn thiện benchmark AI, E2E và số đo hiệu năng theo kế hoạch ở phụ lục; chỉ sau đó mới điền các chỉ số định lượng còn thiếu vào bản nộp cuối.")


def add_appendices(doc):
    add_heading(doc, "PHỤ LỤC A: HƯỚNG DẪN TÁI LẬP KẾT QUẢ", 1)
    add_heading(doc, "A.1. Kiểm thử Parser và Matcher", 2)
    add_body(doc, "Chạy trong PowerShell từ thư mục gốc repository:")
    add_bullet(doc, "Set-Location services/4.document_parser-service; python -m pytest -q")
    add_bullet(doc, "Set-Location services/5.matching_gap-analysis; python -m pytest -q")
    add_body(doc, "Kết quả được ghi trong Chương 4 là output của hai lệnh trên tại lần lập tài liệu: Parser 166 passed và Matcher 62 passed. Khi code hoặc dependency thay đổi, phải chạy lại và cập nhật số liệu, không dùng lại số cũ.")
    add_heading(doc, "A.2. Đánh giá model matching", 2)
    add_body(doc, "Sau khi chuẩn bị model artifact đúng revision và manifest, chạy evaluate_matching.py với dataset đã khóa hash, ví dụ: python scripts/evaluate_matching.py --dataset tests/evaluation/development.json --model-path .local/models/multilingual-e5-small --output artifacts/evaluation/development.json. Không ghi đè report cũ; mỗi report cần model revision, dataset version, datasetSha256, rubric và cấu hình runtime.")
    add_heading(doc, "A.3. Quy tắc công bố số liệu", 2)
    for item in [
        "Không công bố metric nếu không có output JSON hoặc log tương ứng.",
        "Không gọi dataset synthetic là dữ liệu thực tế hoặc đại diện cho thị trường lao động.",
        "Không so sánh baseline và candidate nếu model artifact, preprocessing hoặc rubric khác nhau.",
        "Mọi số đo thời gian phải ghi CPU, RAM, image, model revision và số lần chạy.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "PHỤ LỤC B: HỢP ĐỒNG DỮ LIỆU TÓM TẮT", 1)
    add_table_caption(doc, "B.1", "Các trường evidence và phiên bản cần lưu")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Trường", "Ý nghĩa", "Bắt buộc", "Ghi chú kiểm tra"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("sourceId", "Định danh đoạn nguồn", "Có khi có evidence", "Phải tồn tại trong sourceSegments"),
        ("quote", "Trích dẫn nguyên văn", "Có khi có evidence", "Phải là substring của source segment"),
        ("schemaVersion", "Phiên bản cấu trúc đầu ra", "Có", "Dùng để migrate/validate"),
        ("modelRevision", "Revision model sử dụng", "Có cho semantic", "Không dùng tên model thay revision"),
        ("scoreVersion", "Phiên bản công thức/threshold", "Có cho score", "Gắn với report và config"),
        ("cvRevision/jdRevision", "Phiên bản đầu vào", "Có cho matching", "Không tái sử dụng kết quả sai revision"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "PHỤ LỤC C: MA TRẬN CA KIỂM THỬ NGHIỆP VỤ", 1)
    add_table_caption(doc, "C.1", "Các nhóm ca kiểm thử cần duy trì")
    table = doc.add_table(rows=1, cols=4)
    table.autofit = True
    set_table_borders(table)
    for cell, text in zip(table.rows[0].cells, ["Nhóm", "Ca dương", "Ca âm", "Kỳ vọng"]):
        set_cell_text(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_repeat_table_header(table.rows[0])
    for row in [
        ("File", "PDF/DOCX hợp lệ", "Sai loại, quá lớn, ZIP hỏng", "Mã lỗi ổn định"),
        ("Alias", "ReactJS/React, SpringBoot/Spring Boot", "Alias không có trong catalog", "Chuẩn hóa có kiểm soát"),
        ("Logic", "AND đủ, OR đủ", "Thiếu một vế AND, phủ định", "partial hoặc not_evidenced"),
        ("Experience", "Đủ số năm", "Thiếu hoặc không đủ số năm", "Không cộng duration trùng"),
        ("Education", "Đúng degree và field", "Pursuing/field không rõ", "Không suy diễn đã tốt nghiệp"),
        ("Evidence", "Quote tồn tại trong source", "Quote bịa hoặc sai sourceId", "invalid citation được phát hiện"),
        ("Reliability", "Retry lỗi tạm thời", "Retry quá giới hạn", "Idempotent và terminal state"),
    ]:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            set_cell_text(cell, text)

    add_heading(doc, "PHỤ LỤC D: DANH MỤC TỆP VÀ MÃ NGUỒN LIÊN QUAN", 1)
    add_body(doc, "Các tệp chính dùng để đối chiếu khi hoàn thiện luận văn gồm: architecture/system-architecture.md; architecture/test-strategy.md; architecture/e5-matching-design.md; services/4.document_parser-service/app/pipeline.py; services/4.document_parser-service/app/schemas/extracted_data.py; services/5.matching_gap-analysis/app/services/matching_engine.py; services/5.matching_gap-analysis/app/services/requirement_verifier.py; services/5.matching_gap-analysis/app/services/gap_analysis.py; services/5.matching_gap-analysis/scripts/evaluate_matching.py; và các test trong hai service lõi. Đường dẫn này là bằng chứng nội bộ của repository, không thay thế link/DOI của tài liệu học thuật bên ngoài.")
def add_temporary_references(doc):
    doc.add_page_break()
    add_heading(doc, "TÀI LIỆU THAM KHẢO DÙNG TRONG BÁO CÁO", 1)
    add_reference(doc, 1, "World Economic Forum, The Future of Jobs Report 2025, Geneva, Switzerland, 2025.", "https://www.weforum.org/publications/the-future-of-jobs-report-2025/")
    add_reference(doc, 2, "European Commission, “The ESCO Classification,” online.", "https://esco.ec.europa.eu/en/classification")
    add_reference(doc, 3, "J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova, “BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding,” in Proc. NAACL-HLT, 2019, pp. 4171–4186, doi: 10.18653/v1/N19-1423.", "https://doi.org/10.18653/v1/N19-1423")
    add_reference(doc, 4, "L. Wang, N. Yang, X. Huang, L. Yang, R. Majumder, and F. Wei, “Multilingual E5 Text Embeddings: A Technical Report,” arXiv:2402.05672, 2024.", "https://arxiv.org/abs/2402.05672")
    add_reference(doc, 5, "A. Vaswani et al., “Attention Is All You Need,” in Proc. Advances in Neural Information Processing Systems, 2017, pp. 5998–6008.", "https://arxiv.org/abs/1706.03762")
    add_reference(doc, 6, "N. Reimers and I. Gurevych, “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks,” in Proc. EMNLP-IJCNLP, 2019, pp. 3982–3992, doi: 10.18653/v1/D19-1410.", "https://doi.org/10.18653/v1/D19-1410")
    add_reference(doc, 7, "E. Tabassi, Artificial Intelligence Risk Management Framework (AI RMF 1.0), NIST AI 100-1, National Institute of Standards and Technology, 2023, doi: 10.6028/NIST.AI.100-1.", "https://doi.org/10.6028/NIST.AI.100-1")
    add_centered_note(doc, "Ghi chú: Danh mục này cần được rà soát lần cuối theo mẫu và rubric của khoa trước khi nộp.", size=12, italic=True)


def main():
    doc = Document(str(SOURCE))
    body = doc._element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    configure_styles(doc)
    add_front_matter(doc)
    add_section2_content(doc)
    add_chapter1(doc)
    add_chapter2(doc)
    add_chapter3(doc)
    add_chapter4(doc)
    add_chapter5(doc)
    add_temporary_references(doc)
    add_appendices(doc)

    settings = doc.settings._element
    update_fields = settings.find(qn("w:updateFields"))
    if update_fields is None:
        update_fields = OxmlElement("w:updateFields")
        settings.append(update_fields)
    update_fields.set(qn("w:val"), "true")

    for section in doc.sections:
        set_section(section, None)
    set_section(doc.sections[0], None)
    set_section(doc.sections[1], "lowerRoman", 1)
    set_section(doc.sections[2], "decimal", 1)

    doc.save(str(OUTPUT))
    print(str(OUTPUT).encode("ascii", "backslashreplace").decode())


if __name__ == "__main__":
    main()
