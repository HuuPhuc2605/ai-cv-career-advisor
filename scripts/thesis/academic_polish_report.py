from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


ROOT = Path(__file__).resolve().parents[2]
SOURCE = next(p for p in ROOT.glob("*.docx") if p.name.endswith(" - Bản nộp.docx"))
OUTPUT = ROOT / "Báo cáo khóa luận - Bản học thuật.docx"


def clear_paragraph(paragraph):
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)


def set_font(run, size=13, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic


def rewrite(paragraph, text, *, justify=True, first_line=True, before=0, after=6, line=1.5):
    clear_paragraph(paragraph)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else paragraph.alignment
    paragraph.paragraph_format.first_line_indent = Cm(1.27 if first_line else 0)
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = line
    run = paragraph.add_run(text)
    set_font(run)


def delete_paragraph(paragraph):
    element = paragraph._element
    element.getparent().remove(element)


def paragraph_index(doc, target):
    return next(i for i, paragraph in enumerate(doc.paragraphs) if paragraph._p is target._p)


def heading_map(text):
    replacements = {
        "Taxonomy, ontology và alias kỹ năng": "Phân loại, bản thể luận và bí danh kỹ năng",
        "Mô hình ngôn ngữ lớn và trích xuất theo schema": "Mô hình ngôn ngữ lớn và trích xuất theo lược đồ",
        "Matching CV với nghề nghiệp và JD": "Đối sánh CV với nghề nghiệp và JD",
        "Matching theo từ khóa và luật": "Đối sánh theo từ khóa và luật",
        "Matching theo embedding": "Đối sánh theo embedding",
        "Matching lai và quyết định theo từng yêu cầu": "Đối sánh lai và quyết định theo từng yêu cầu",
        "Kiến trúc tổng thể và phân rã service": "Kiến trúc tổng thể và phân rã dịch vụ",
        "CV analysis schema": "Lược đồ dữ liệu phân tích CV",
        "Job lifecycle và event contract": "Vòng đời tác vụ và hợp đồng sự kiện",
        "Chuẩn hóa và exact match": "Chuẩn hóa và đối sánh chính xác",
        "E5 semantic match": "Đối sánh ngữ nghĩa bằng E5",
        "Rule-based requirement verification": "Kiểm chứng yêu cầu dựa trên luật",
        "Tính score và sinh Skill Gap": "Tính điểm và sinh khoảng thiếu kỹ năng",
        "Career Recommendation": "Gợi ý nghề nghiệp",
        "Phương pháp matching và Skill Gap": "Phương pháp đối sánh và phân tích khoảng thiếu kỹ năng",
        "Kết quả kiểm thử Document Parser": "Kết quả kiểm thử bộ phân tích tài liệu",
        "Kết quả kiểm thử Matcher và Skill Gap": "Kết quả kiểm thử bộ đối sánh và phân tích khoảng thiếu kỹ năng",
        "Kết quả kiểm tra runtime và tích hợp": "Kết quả kiểm tra môi trường chạy và tích hợp",
        "Metric": "Chỉ số đánh giá",
        "Đánh giá model matching": "Đánh giá mô hình đối sánh",
        "Sentence embedding và độ tương đồng ngữ nghĩa": "Biểu diễn câu (sentence embedding) và độ tương đồng ngữ nghĩa",
        "Skill Gap": "khoảng thiếu kỹ năng",
        "Đặc điểm kết quả requirement verification": "Đặc điểm kết quả kiểm chứng yêu cầu",
        "TÀI LIỆU THAM KHẢO DÙNG TRONG BÁO CÁO": "TÀI LIỆU THAM KHẢO",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def normalize_caption(text):
    replacements = {
        ": Activity ": ": Sơ đồ hoạt động ",
        ": Sequence ": ": Sơ đồ tuần tự ",
        ": UC ": ": Ca sử dụng ",
        "Activity ": "Sơ đồ hoạt động ",
        "Sequence ": "Sơ đồ tuần tự ",
        "Use Case": "ca sử dụng",
        "component": "thành phần",
        "evidence": "bằng chứng",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def normalize_prose(text):
    replacements = [
        ("Job Description (JD)", "mô tả công việc (Job Description – JD)"),
        ("semantic matching", "đối sánh ngữ nghĩa"),
        ("semantic match", "đối sánh ngữ nghĩa"),
        ("exact match", "đối sánh chính xác"),
        ("rule-based", "dựa trên luật"),
        ("Career Recommendation", "gợi ý nghề nghiệp"),
        ("Skill Gap", "khoảng thiếu kỹ năng (Skill Gap)"),
        ("test suite", "bộ kiểm thử"),
        ("pipeline", "quy trình xử lý"),
        ("evidence", "bằng chứng"),
        ("score", "điểm"),
        ("metric", "chỉ số"),
        ("runtime", "môi trường chạy"),
        ("held-out", "kiểm tra độc lập (held-out)"),
        ("model artifact", "tệp mô hình"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def set_table_header_repeat(row):
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:tblHeader")) is None:
        tr_pr.append(OxmlElement("w:tblHeader"))


def format_tables(doc):
    for table in doc.tables:
        for row_index, row in enumerate(table.rows):
            if row_index == 0:
                set_table_header_repeat(row)
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if row_index == 0 else WD_ALIGN_PARAGRAPH.LEFT
                    paragraph.paragraph_format.first_line_indent = Cm(0)
                    paragraph.paragraph_format.space_before = Pt(3)
                    paragraph.paragraph_format.space_after = Pt(3)
                    paragraph.paragraph_format.line_spacing = 1.0
                    for run in paragraph.runs:
                        set_font(run, size=11, bold=row_index == 0)


def format_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(13)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.first_line_indent = Cm(1.27)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.5

    for name, size, bold, italic, alignment in (
        ("Heading 11", 14, True, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("Heading 21", 13, True, False, WD_ALIGN_PARAGRAPH.LEFT),
        ("Heading 3", 13, True, True, WD_ALIGN_PARAGRAPH.LEFT),
    ):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.italic = italic
        style.paragraph_format.alignment = alignment
        style.paragraph_format.first_line_indent = Cm(0)
        style.paragraph_format.space_before = Pt(12 if name == "Heading 11" else 6)
        style.paragraph_format.space_after = Pt(12 if name == "Heading 11" else 6)
        if name == "Heading 11":
            style.paragraph_format.page_break_before = True

    for name in ("Figure Caption", "Table Caption"):
        if name in doc.styles:
            style = doc.styles[name]
            style.font.name = "Times New Roman"
            style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
            style.font.size = Pt(12)
            style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            style.paragraph_format.first_line_indent = Cm(0)
            style.paragraph_format.space_before = Pt(3)
            style.paragraph_format.space_after = Pt(6)
            style.paragraph_format.line_spacing = 1.0


def main():
    doc = Document(SOURCE)
    format_styles(doc)

    # Make the three opening sections longer while keeping all claims traceable.
    by_heading = {p.text.strip(): p for p in doc.paragraphs if p.style.name.startswith("Heading")}
    thank = by_heading["LỜI CẢM ƠN"]
    opening = by_heading["LỜI MỞ ĐẦU"]
    summary = by_heading["TÓM TẮT"]
    toc = by_heading["MỤC LỤC"]

    thank_paras = []
    for paragraph in doc.paragraphs[paragraph_index(doc, thank) + 1 :]:
        if paragraph.style.name.startswith("Heading"):
            break
        if paragraph.text.strip():
            thank_paras.append(paragraph)
    thank_texts = [
        "Nhóm tác giả xin trân trọng cảm ơn Trường Đại học Công nghiệp Thành phố Hồ Chí Minh và Khoa Công nghệ Thông tin đã tạo điều kiện học tập, nghiên cứu và thực hiện khóa luận tốt nghiệp với đề tài “Hệ thống phân tích CV và gợi ý nghề nghiệp bằng AI (Cvision)”. Môi trường học tập, các học phần chuyên ngành và nguồn tài liệu của Khoa là nền tảng quan trọng giúp nhóm hình thành tư duy phân tích vấn đề và phương pháp xây dựng một sản phẩm phần mềm có quy trình.",
        "Nhóm xin bày tỏ lòng biết ơn sâu sắc đến TS. Nguyễn Trọng Tiến, giảng viên hướng dẫn, vì đã dành thời gian định hướng, góp ý về phạm vi nghiên cứu, phương pháp thực hiện, kiến trúc hệ thống và cách trình bày kết quả. Những góp ý trong quá trình trao đổi đã giúp nhóm nhận ra sự cần thiết của việc phân biệt giữa chức năng đã hiện thực, thiết kế dự kiến và kết quả đã được kiểm chứng; đồng thời nhắc nhở nhóm không đưa ra kết luận vượt quá dữ liệu và bằng chứng có được.",
        "Nhóm cũng chân thành cảm ơn gia đình, bạn bè và các cá nhân đã động viên, hỗ trợ trong thời gian thực hiện đề tài. Sự khích lệ về tinh thần, những trao đổi và góp ý thực tế đã giúp nhóm duy trì tiến độ khi phải xử lý đồng thời các công việc phân tích yêu cầu, lập trình, kiểm thử và hoàn thiện báo cáo.",
    ]
    for paragraph, text in zip(thank_paras, thank_texts):
        rewrite(paragraph, text)
    thank_last = thank_paras[-1]
    signoff = opening.insert_paragraph_before(style="Normal")
    rewrite(signoff, "Mặc dù đã cố gắng thực hiện với tinh thần nghiêm túc, khóa luận vẫn có thể còn hạn chế về dữ liệu đánh giá, thời gian và kinh nghiệm nghiên cứu. Nhóm tác giả kính mong nhận được những ý kiến đóng góp của quý thầy cô để tiếp tục hoàn thiện đề tài.", first_line=True)

    opening_paras = []
    for paragraph in doc.paragraphs[paragraph_index(doc, opening) + 1 :]:
        if paragraph.style.name.startswith("Heading"):
            break
        if paragraph.text.strip():
            opening_paras.append(paragraph)
    opening_texts = [
        "Trong bối cảnh thị trường lao động thay đổi nhanh và yêu cầu tuyển dụng ngày càng chú trọng đến kỹ năng, người học và người mới tốt nghiệp thường gặp khó khăn khi tự đánh giá mức độ phù hợp giữa hồ sơ cá nhân với nghề nghiệp hoặc vị trí tuyển dụng. CV chứa nhiều thông tin có giá trị nhưng thường được trình bày dưới dạng văn bản tự do, không đồng nhất về cấu trúc, cách gọi kỹ năng và mức độ chi tiết. Một người có thể biết nhiều công nghệ nhưng chưa xác định được kỹ năng nào đã có bằng chứng rõ ràng, nghề nghiệp nào phù hợp với nền tảng hiện tại và cần bổ sung năng lực nào trước khi ứng tuyển. Ở chiều ngược lại, yêu cầu tuyển dụng cũng có thể được diễn đạt bằng nhiều cách khác nhau, khiến việc đối chiếu thủ công tốn thời gian và phụ thuộc vào nhận định chủ quan.",
        "Từ thực tế đó, khóa luận lựa chọn đề tài “Hệ thống phân tích CV và gợi ý nghề nghiệp bằng AI (Cvision)” với mục tiêu xây dựng một quy trình hỗ trợ người dùng hiểu rõ hơn dữ liệu trong CV, đối chiếu hồ sơ với nghề nghiệp tham chiếu hoặc mô tả công việc, đồng thời nhận diện khoảng thiếu kỹ năng. Phạm vi lõi của đề tài gồm phân tích CV, chuẩn hóa kỹ năng, đối sánh hồ sơ, gợi ý nghề nghiệp và phân tích khoảng thiếu kỹ năng. Hệ thống được thiết kế theo hướng có thể truy vết: mỗi kết quả quan trọng cần gắn với phiên bản đầu vào, đoạn bằng chứng hoặc trạng thái chưa xác minh.",
        "Khóa luận trình bày quá trình phân tích, thiết kế, hiện thực và đánh giá hệ thống theo phương pháp kỹ nghệ phần mềm kết hợp thực nghiệm. Báo cáo cố ý phân biệt giữa kết quả kiểm thử mã nguồn, kết quả đánh giá mô hình và các định hướng phát triển chưa đủ điều kiện kiểm chứng. Cách trình bày này nhằm bảo đảm tính trung thực học thuật: những số liệu chưa được chạy bằng mã nguồn trên bộ dữ liệu và môi trường đã chốt được ghi rõ là [CẦN BỔ SUNG], không được thay thế bằng số liệu mô phỏng hoặc suy đoán.",
    ]
    for paragraph, text in zip(opening_paras, opening_texts):
        rewrite(paragraph, text)

    summary_paras = []
    for paragraph in doc.paragraphs[paragraph_index(doc, summary) + 1 :]:
        if paragraph.style.name.startswith("Heading"):
            break
        if paragraph.text.strip():
            summary_paras.append(paragraph)
    summary_texts = [
        "Khóa luận trình bày quá trình xây dựng Cvision — hệ thống phân tích CV và gợi ý nghề nghiệp bằng trí tuệ nhân tạo, hướng đến sinh viên và người mới tốt nghiệp cần một công cụ hỗ trợ tự đánh giá năng lực. Bài toán đặt ra là chuyển đổi CV ở định dạng PDF/DOCX từ văn bản không đồng nhất thành dữ liệu có cấu trúc; chuẩn hóa các kỹ năng và thông tin nghề nghiệp; đối chiếu hồ sơ với nghề nghiệp tham chiếu hoặc mô tả công việc; và cung cấp kết quả có thể giải thích thay vì chỉ trả về một điểm tương đồng.",
        "Phương pháp thực hiện kết hợp kỹ nghệ phần mềm và thực nghiệm hệ thống. Hệ thống được phân rã thành các dịch vụ có trách nhiệm riêng, sử dụng quy trình xử lý bất đồng bộ cho các bước nặng, schema để kiểm soát dữ liệu đầu ra, đối sánh chính xác và đối sánh ngữ nghĩa để tìm ứng viên liên quan, cùng các luật kiểm chứng để phân biệt mức độ liên quan với trạng thái đáp ứng yêu cầu. Kết quả gợi ý được gắn với bằng chứng nguồn, phiên bản đầu vào và trạng thái kiểm tra; các thông tin không xuất hiện trong CV không được tự động suy đoán.",
        "Theo kết quả kiểm tra được ghi nhận trong repository tại thời điểm lập báo cáo, bộ kiểm thử Parser có 166 ca đạt và bộ kiểm thử Matcher có 62 ca đạt; các con số này phản ánh hành vi của mã nguồn trên các ca kiểm thử hiện có, không đại diện cho độ chính xác trên mọi CV thực tế. Đánh giá định lượng của mô hình embedding, chất lượng trên tập CV/JD có gán nhãn, kiểm thử đầu cuối trên hạ tầng tích hợp và các chỉ số hiệu năng vẫn cần được thực hiện bằng mã nguồn theo kế hoạch. Vì vậy, khóa luận kết luận trong phạm vi thiết kế và kiểm thử đã có, đồng thời nêu rõ các giới hạn để làm cơ sở cho hướng phát triển tiếp theo.",
    ]
    for paragraph, text in zip(summary_paras, summary_texts):
        rewrite(paragraph, text)

    # Academic terminology and heading consistency across the report.
    reference_started = False
    for paragraph in list(doc.paragraphs):
        text = paragraph.text
        if text.strip().startswith("PHỤ LỤC "):
            reference_started = False
        if text.strip() == "TÀI LIỆU THAM KHẢO DÙNG TRONG BÁO CÁO":
            rewrite(paragraph, "TÀI LIỆU THAM KHẢO", justify=False, first_line=False, after=12, line=1.0)
            paragraph.style = "Heading 11"
            reference_started = True
            continue
        if reference_started and text.startswith("Ghi chú: Danh mục này cần được rà soát"):
            delete_paragraph(paragraph)
            continue
        if paragraph.style.name.startswith("Heading"):
            new_text = heading_map(text)
            if new_text != text:
                rewrite(paragraph, new_text, justify=False, first_line=False, before=6, after=6, line=1.0)
                paragraph.style = "Heading 21" if paragraph.style.name == "Heading 21" else paragraph.style
            continue
        if "Figure Caption" in paragraph.style.name or "Table Caption" in paragraph.style.name or paragraph.style.name == "Caption1":
            new_text = normalize_caption(text)
            if new_text != text:
                rewrite(paragraph, new_text, justify=False, first_line=False, after=6, line=1.0)
                if "Figure Caption" in paragraph.style.name:
                    paragraph.style = "Figure Caption"
                elif "Table Caption" in paragraph.style.name:
                    paragraph.style = "Table Caption"
            continue
        if reference_started:
            paragraph.paragraph_format.first_line_indent = Cm(-0.63)
            paragraph.paragraph_format.left_indent = Cm(0.63)
            paragraph.paragraph_format.space_after = Pt(6)
            paragraph.paragraph_format.line_spacing = 1.0
            for run in paragraph.runs:
                set_font(run, size=12)
            continue
        if paragraph.style.name == "Normal" and text.strip():
            if any(marker in text for marker in ("services/", "Set-Location", "python -m", "evaluate_matching.py", "architecture/")):
                continue
            new_text = normalize_prose(text)
            if new_text != text:
                rewrite(paragraph, new_text, first_line=not text.lstrip().startswith(("–", "-", "•")))

    format_tables(doc)

    # Restore precise cover typography after Normal style normalization.
    cover_texts = {
        "TRƯỜNG ĐẠI HỌC CÔNG NGHIỆP TP. HỒ CHÍ MINH": (14, True),
        "KHOA CÔNG NGHỆ THÔNG TIN": (14, True),
        "BÁO CÁO KHÓA LUẬN TỐT NGHIỆP": (16, True),
        "HỆ THỐNG PHÂN TÍCH CV VÀ GỢI Ý NGHỀ NGHIỆP BẰNG AI": (16, True),
        "(CVISION)": (14, True),
    }
    for paragraph in doc.paragraphs[:35]:
        if paragraph.text.strip() in cover_texts:
            size, bold = cover_texts[paragraph.text.strip()]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.space_after = Pt(0)
            for run in paragraph.runs:
                set_font(run, size=size, bold=bold)

    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
