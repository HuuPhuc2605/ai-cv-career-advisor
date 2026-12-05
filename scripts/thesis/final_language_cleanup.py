from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Báo cáo khóa luận - Bản học thuật.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Bản học thuật - Bản nộp cuối.docx"


def set_font(run, size=13):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)


def rewrite(paragraph, text):
    ppr = paragraph._p.pPr
    for child in list(paragraph._p):
        if child is not ppr:
            paragraph._p.remove(child)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Cm(1.27)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.line_spacing = 1.5
    run = paragraph.add_run(text)
    set_font(run)


def cleanup(text):
    replacements = [
        ("166 test passed, 1 warning, exit code 0", "166 ca kiểm thử đạt, 1 cảnh báo, mã thoát 0"),
        ("62 test passed, 1 warning, exit code 0", "62 ca kiểm thử đạt, 1 cảnh báo, mã thoát 0"),
        ("suite hiện tại", "bộ kiểm thử hiện tại"),
        ("pipeline", "quy trình xử lý"),
        ("repository", "kho mã nguồn"),
        ("workspace", "môi trường làm việc"),
        ("end-to-end", "đầu-cuối"),
        ("Model artifact", "Tệp mô hình"),
        ("model artifact", "tệp mô hình"),
        ("synthetic", "tổng hợp"),
        ("held-out candidate", "ứng viên kiểm tra độc lập"),
        ("held-out quality estimate", "ước lượng chất lượng trên tập kiểm tra độc lập"),
        ("regression", "hồi quy"),
        ("latency", "độ trễ"),
        ("baseline/candidate", "đường cơ sở/phương án đề xuất"),
        ("citation validity", "tính hợp lệ của trích dẫn"),
        ("citation failure", "lỗi trích dẫn"),
        ("false-met", "đáp ứng sai"),
        ("missed-met", "bỏ sót đáp ứng"),
        ("model drift", "trôi dạt mô hình"),
        ("monitoring", "giám sát"),
        ("dependency", "phụ thuộc"),
        ("output", "đầu ra"),
        ("case", "ca"),
        ("scope", "phạm vi"),
        ("metadata", "siêu dữ liệu"),
        ("event payload", "tải sự kiện"),
        ("event", "sự kiện"),
        ("review", "xem xét"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def main():
    doc = Document(SOURCE)
    reference_started = False
    for paragraph in list(doc.paragraphs):
        text = paragraph.text
        if text.strip() == "TÀI LIỆU THAM KHẢO":
            reference_started = True
            continue
        if text.strip().startswith("PHỤ LỤC "):
            reference_started = False
        if reference_started or paragraph.style.name != "Normal" or not text.strip():
            continue
        if any(marker in text for marker in ("Set-Location", "python -m", "evaluate_matching.py", "architecture/", ".json", ".md")):
            continue
        new_text = cleanup(text)
        if new_text != text:
            rewrite(paragraph, new_text)
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
