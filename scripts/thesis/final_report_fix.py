from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp đã cập nhật kiểm chứng.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp cuối đã rà soát.docx"

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def iter_paragraphs(document):
    yield from document.paragraphs
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from cell.paragraphs


def set_text(paragraph, text: str) -> None:
    paragraph.text = text


def replace_everywhere(document, replacements: dict[str, str]) -> None:
    for paragraph in iter_paragraphs(document):
        text = paragraph.text
        new_text = text
        for old, new in replacements.items():
            new_text = new_text.replace(old, new)
        if new_text != text:
            set_text(paragraph, new_text)


def remove_toc_contents(document) -> int:
    removed = 0
    for paragraph in list(document.element.body.iter(qn("w:p"))):
        text = "".join(node.text or "" for node in paragraph.iter(qn("w:t"))).strip()
        parent = paragraph.getparent()
        if text == "Contents" and parent is not None:
            parent.remove(paragraph)
            removed += 1
    return removed


def insert_paragraph_after(paragraph, text: str = ""):
    new_p = OxmlElement("w:p")
    paragraph._p.addnext(new_p)
    new_para = paragraph._parent.add_paragraph()
    new_para._p.getparent().remove(new_para._p)
    paragraph._p.addnext(new_para._p)
    if text:
        new_para.add_run(text)
    return new_para


def math_run(text: str):
    run = OxmlElement("m:r")
    node = OxmlElement("m:t")
    node.text = text
    run.append(node)
    return run


def math_subscript(base: str, subscript: str):
    node = OxmlElement("m:sSub")
    e = OxmlElement("m:e")
    sub = OxmlElement("m:sub")
    e.append(math_run(base))
    sub.append(math_run(subscript))
    node.extend([e, sub])
    return node


def math_fraction(numerator: str, denominator: str):
    node = OxmlElement("m:f")
    num = OxmlElement("m:num")
    den = OxmlElement("m:den")
    num.append(math_run(numerator))
    den.append(math_run(denominator))
    node.extend([num, den])
    return node


def replace_with_equation(paragraph, equation_kind: str, number: str) -> None:
    p = paragraph._p
    ppr = p.find(qn("w:pPr"))
    for child in list(p):
        if child is not ppr:
            p.remove(child)

    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    omath_para = OxmlElement("m:oMathPara")
    omath = OxmlElement("m:oMath")
    if equation_kind == "cosine":
        omath.append(math_run("sim(u,v) = "))
        omath.append(math_fraction("u·v", "||u|| ||v||"))
    elif equation_kind == "score":
        omath.append(math_subscript("final", "score"))
        omath.append(math_run(" = "))
        omath.append(math_subscript("w", "exact"))
        omath.append(math_run(" × "))
        omath.append(math_subscript("exact", "score"))
        omath.append(math_run(" + "))
        omath.append(math_subscript("w", "semantic"))
        omath.append(math_run(" × "))
        omath.append(math_subscript("semantic", "score"))
    else:
        raise ValueError(equation_kind)
    omath_para.append(omath)
    p.append(omath_para)

    number_para = insert_paragraph_after(paragraph, number)
    number_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    number_para.paragraph_format.space_before = 0
    number_para.paragraph_format.space_after = 0


def split_formula_paragraph(document, marker: str, before: str, kind: str, number: str, after: str):
    for paragraph in list(iter_paragraphs(document)):
        if marker not in paragraph.text:
            continue
        set_text(paragraph, before)
        formula_para = insert_paragraph_after(paragraph)
        replace_with_equation(formula_para, kind, number)
        tail_para = insert_paragraph_after(formula_para, after)
        return True
    return False


def main() -> None:
    if not INPUT.exists():
        raise FileNotFoundError(INPUT)
    document = Document(INPUT)

    replacements = {
        "not_bằng chứngd": "not_evidenced",
        "exact_điểm": "exact_score",
        "semantic_điểm": "semantic_score",
        "final_điểm": "final_score",
        "cảnh báos": "warnings",
        "evaluator_matching.py": "evaluate_matching.py",
        "use ca": "use case",
        "cafold": "casefold",
        "điểm điểm": "điểm số",
        "xem xét workflow": "quy trình review (review workflow)",
        "CVISION": "CVision",
        "CVision AI": "CVision",
        "Cvision": "CVision",
    }
    replace_everywhere(document, replacements)

    targeted = {
        "Nhóm xin bày tỏ": "Nhóm tác giả xin bày tỏ",
        "Nhóm cũng chân thành": "Nhóm tác giả cũng chân thành",
        "giúp nhóm hình thành": "giúp nhóm tác giả hình thành",
        "nhắc nhở nhóm không": "nhắc nhở nhóm tác giả không",
        "gợi ý nghề nghiệp nhận hồ sơ": "Gợi ý nghề nghiệp nhận hồ sơ",
        "khoảng thiếu kỹ năng (Skill Gap) là": "Khoảng thiếu kỹ năng (Skill Gap) là",
        "gợi ý nghề nghiệp là": "Gợi ý nghề nghiệp là",
        "– khoảng thiếu kỹ năng (Skill Gap)": "– Khoảng thiếu kỹ năng (Skill Gap)",
        "– gợi ý nghề nghiệp phụ thuộc": "– Gợi ý nghề nghiệp phụ thuộc",
    }
    replace_everywhere(document, targeted)

    # Replace draft markers with explicit academic scope statements.
    marker_rewrites = {
        "Khóa luận trình bày quá trình phân tích, thiết kế, hiện thực và đánh giá hệ thống theo phương pháp kỹ nghệ phần mềm kết hợp thực nghiệm. Báo cáo cố ý phân biệt giữa kết quả kiểm thử mã nguồn, kết quả đánh giá mô hình và các định hướng phát triển chưa đủ điều kiện kiểm chứng. Cách trình bày này nhằm bảo đảm tính trung thực học thuật: những số liệu chưa được chạy bằng mã nguồn trên bộ dữ liệu và môi trường đã chốt được ghi rõ là [CẦN BỔ SUNG], không được thay thế bằng số liệu mô phỏng hoặc suy đoán.":
            "Khóa luận trình bày quá trình phân tích, thiết kế, hiện thực và đánh giá hệ thống theo phương pháp kỹ nghệ phần mềm kết hợp thực nghiệm. Các kết quả đã chạy gồm kiểm thử Parser, Matcher, Gateway, Workflow, Frontend, đánh giá hồi quy E5 trên dữ liệu tổng hợp phát triển và kiểm thử tích hợp cục bộ của Matcher. Benchmark trên tập CV/JD thực tế hoặc held-out, kiểm thử E2E toàn chuỗi và đo hiệu năng trong môi trường triển khai mục tiêu chưa thực hiện trong phạm vi giai đoạn này; các nội dung đó được nêu rõ như giới hạn thay vì thay thế bằng số liệu mô phỏng hoặc suy đoán.",
        "Các số liệu cuối cùng của đề tài hiện được đánh dấu [CẦN BỔ SUNG] cho đến khi chạy lại bằng code trên bộ dữ liệu và môi trường đã chốt. Việc giữ nhãn này nhằm tránh biến các con số trong tài liệu thiết kế, benchmark mô phỏng hoặc kết quả mock thành kết quả thực nghiệm chính thức.":
            "Các số liệu đã có căn cứ gồm kết quả test service, đánh giá E5 trên synthetic-development-v1 và Matcher integration fixture; các kết quả này chỉ phản ánh phạm vi đã chạy. Benchmark held-out hoặc CV/JD thực tế, E2E Parser → Workflow → Matcher → COMPLETED và hiệu năng p50/p95 trong môi trường triển khai mục tiêu chưa thực hiện trong phạm vi giai đoạn này.",
        "Kết quả khoảng thiếu kỹ năng (Skill Gap) cần có tên kỹ năng chuẩn hóa, yêu cầu nguồn, bằng chứng CV nếu có, lý do phân loại và mức ưu tiên. Nếu đề tài chưa có dữ liệu gán nhãn để đánh giá độ đúng của các trạng thái này, các chỉ số và kết luận định lượng phải để [CẦN BỔ SUNG].":
            "Kết quả khoảng thiếu kỹ năng (Skill Gap) cần có tên kỹ năng chuẩn hóa, yêu cầu nguồn, bằng chứng CV nếu có, lý do phân loại và mức ưu tiên. Việc đánh giá định lượng độ đúng của các trạng thái Skill Gap trên tập dữ liệu độc lập chưa thực hiện trong phạm vi giai đoạn này; vì vậy báo cáo chỉ trình bày luật và ca kiểm thử đã có, không suy rộng thành độ chính xác tổng quát.",
        "Rủi ro AI gồm suy diễn thông tin không có trong CV, thiên lệch do dữ liệu hoặc taxonomy, thay đổi kết quả khi mô hình hoặc nguồn thay phiên bản, và prompt injection trong tài liệu. Biện pháp giảm thiểu là lưu bằng chứng, version hóa nguồn và mô hình, kiểm tra đầu ra theo schema, cho phép người dùng xem và sửa dữ liệu đã trích xuất, đồng thời ghi nhận trường hợp không đủ bằng chứng. Các kiểm thử bảo mật và đánh giá AI phải được báo cáo bằng dữ liệu thực tế; nếu chưa chạy, ghi [CẦN BỔ SUNG].":
            "Rủi ro AI gồm suy diễn thông tin không có trong CV, thiên lệch do dữ liệu hoặc taxonomy, thay đổi kết quả khi mô hình hoặc nguồn thay phiên bản, và prompt injection trong tài liệu. Biện pháp giảm thiểu là lưu bằng chứng, version hóa nguồn và mô hình, kiểm tra đầu ra theo schema, cho phép người dùng xem và sửa dữ liệu đã trích xuất, đồng thời ghi nhận trường hợp không đủ bằng chứng. Kiểm thử bảo mật chuyên sâu và đánh giá fairness chưa thực hiện trong phạm vi giai đoạn này.",
        "– Tính tái lập: chỉ số phải chạy bằng code, dữ liệu và môi trường phải được ghi lại; số liệu chưa chạy ghi [CẦN BỔ SUNG].":
            "– Tính tái lập: chỉ số phải chạy bằng code, dữ liệu và môi trường phải được ghi lại; hạng mục chưa có lần chạy hợp lệ được ghi rõ là chưa thực hiện trong phạm vi giai đoạn này.",
    }
    replace_everywhere(document, marker_rewrites)

    # Scope statements in Chapter 4 and Chapter 5.
    for paragraph in iter_paragraphs(document):
        text = paragraph.text
        if "Các con số không có log hoặc đầu ra tái lập được được đánh dấu [CẦN BỔ SUNG]." in text:
            set_text(paragraph, text.replace("Các con số không có log hoặc đầu ra tái lập được được đánh dấu [CẦN BỔ SUNG].", "Các con số không có log hoặc đầu ra tái lập được được ghi rõ là chưa thực hiện trong phạm vi giai đoạn này."))
        if "Các chỉ số đó hiện để [CẦN BỔ SUNG]." in text:
            set_text(paragraph, text.replace("Các chỉ số đó hiện để [CẦN BỔ SUNG].", "Các chỉ số đó chưa thực hiện trong phạm vi giai đoạn này."))
        if "NOT_RUN [CẦN BỔ SUNG]" in text:
            set_text(paragraph, text.replace("NOT_RUN [CẦN BỔ SUNG]", "NOT_RUN; chưa thực hiện trong phạm vi giai đoạn này"))
        if "[CẦN BỔ SUNG]" in text and text.startswith("–"):
            set_text(paragraph, text.replace(" [CẦN BỔ SUNG]", "; chưa thực hiện trong phạm vi giai đoạn này"))
        if "chưa được hoàn tất [CẦN BỔ SUNG]" in text:
            set_text(paragraph, text.replace("chưa được hoàn tất [CẦN BỔ SUNG]", "chưa thực hiện trong phạm vi giai đoạn này"))
        if "Những kết quả cần chạy thêm được đánh dấu [CẦN BỔ SUNG]" in text:
            set_text(paragraph, text.replace("Những kết quả cần chạy thêm được đánh dấu [CẦN BỔ SUNG] để tránh biến giả định thành dữ liệu.", "Những kết quả cần chạy thêm được nêu rõ là chưa thực hiện trong phạm vi giai đoạn này để tránh biến giả định thành dữ liệu."))

    # Match the captions to the images actually embedded in the report.
    for paragraph in iter_paragraphs(document):
        if paragraph.text.startswith("Hình 3.2:"):
            set_text(paragraph, "Hình 3.2: Sơ đồ bối cảnh hệ thống (C1 – Context Diagram) của CVision")

    removed = remove_toc_contents(document)

    # Turn the two inline formulas into real Word equations (OMML).
    cosine_before = "Với hai vector u và v, độ tương đồng cosine được tính theo công thức:"
    cosine_after = "Giá trị này phản ánh hướng của hai vector trong không gian biểu diễn. Ngưỡng quyết định phải được xác định từ tập dữ liệu đánh giá hoặc quy tắc đã công bố; không được tự gán ý nghĩa như phần trăm phù hợp nếu chưa có hiệu chuẩn. Khi CV và JD khác ngôn ngữ, mô hình embedding đa ngôn ngữ có thể hỗ trợ tìm ứng viên liên quan, nhưng kết quả cuối cùng vẫn phải được kiểm tra theo ngôn ngữ, alias và bằng chứng."
    score_before = "Công thức tổng quát được sử dụng ở tầng điểm là:"
    score_after = "Các tham số w_exact, w_semantic và semantic_threshold phải nằm trong cấu hình có version. Chương 4 chỉ công bố giá trị cụ thể khi có cấu hình và lần chạy được lưu; các chỉ số chất lượng mô hình cần được diễn giải trong phạm vi dataset và lần chạy tương ứng."
    if not split_formula_paragraph(document, "sim(u,v)", cosine_before, "cosine", "(2.1)", cosine_after):
        raise RuntimeError("Không tìm thấy công thức cosine để chuyển sang OMML")
    if not split_formula_paragraph(document, "final_score =", score_before, "score", "(3.1)", score_after):
        raise RuntimeError("Không tìm thấy công thức final_score để chuyển sang OMML")

    document.save(OUTPUT)
    print(f"Saved: {OUTPUT}")
    print(f"Removed TOC placeholder paragraphs: {removed}")


if __name__ == "__main__":
    main()
