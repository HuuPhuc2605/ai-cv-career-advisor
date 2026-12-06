from pathlib import Path
import re

from docx import Document


ROOT = Path(__file__).resolve().parents[2]
SOURCE = next(ROOT.glob("*Hoàn thiện học thuật.docx"))
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản cuối.docx"


CAPTION_REPLACEMENTS = [
    ("Ca sử dụng 01 to UC 08 use case details", "Chi tiết các ca sử dụng UC01 đến UC08"),
    ("matching CV với JD/nghề nghiệp và sinh bằng chứng", "đối sánh CV với JD/nghề nghiệp và sinh bằng chứng"),
    ("điều phối workflow, retry và trạng thái job", "điều phối quy trình, thử lại và trạng thái tác vụ"),
    ("điều phối workflow bất đồng bộ", "điều phối quy trình bất đồng bộ"),
    ("các chiến lược matching", "các chiến lược đối sánh"),
    ("account management", "quản lý tài khoản"),
    ("admin audit", "kiểm tra quản trị"),
    ("advisor chat", "trò chuyện tư vấn"),
    ("authentication", "xác thực"),
    ("cv builder export", "xuất CV"),
    ("data deletion", "xóa dữ liệu"),
    ("github bằng chứng", "bằng chứng GitHub"),
    ("github link", "liên kết GitHub"),
    ("history", "lịch sử"),
    ("public demo", "bản trình diễn công khai"),
    ("use case details", "chi tiết ca sử dụng"),
]


PROSE_REPLACEMENTS = [
    ("Pipeline", "Quy trình xử lý"),
    ("pipeline", "quy trình xử lý"),
    ("repository", "kho mã nguồn"),
    ("test passed", "ca kiểm thử đạt"),
    ("warning", "cảnh báo"),
    ("exit code", "mã thoát"),
    ("suite", "bộ kiểm thử"),
]


def replace_text(text: str, replacements) -> str:
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def set_paragraph_text(paragraph, text: str) -> None:
    if paragraph.text == text:
        return
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(text)


doc = Document(str(SOURCE))
for paragraph in doc.paragraphs:
    style_name = paragraph.style.name if paragraph.style else ""
    if style_name.lower().startswith("toc"):
        continue

    text = paragraph.text
    if not text:
        continue

    if text.strip() == "3.5.2. Pipeline trích xuất có cấu trúc":
        set_paragraph_text(paragraph, "3.5.2. Quy trình trích xuất có cấu trúc")
        continue

    if style_name in {"Figure Caption", "Table Caption"}:
        new_text = replace_text(text, CAPTION_REPLACEMENTS)
        new_text = replace_text(new_text, PROSE_REPLACEMENTS)
    else:
        new_text = replace_text(text, PROSE_REPLACEMENTS)

    # Giữ nguyên các lệnh, đường dẫn và tên tệp; chỉ Việt hóa phần diễn giải.
    if "python -m pytest" in text or ".py" in text or "architecture/" in text or "services/" in text:
        new_text = text.replace("test passed", "ca kiểm thử đạt")
        new_text = new_text.replace("warning", "cảnh báo")
        new_text = new_text.replace("Warning", "Cảnh báo")
        new_text = new_text.replace("exit code", "mã thoát")
        new_text = new_text.replace("repository", "kho mã nguồn")
        new_text = re.sub(r"(?<![A-Za-z0-9_/-])pipeline(?!\.py)(?![A-Za-z0-9_/-])", "quy trình xử lý", new_text)
        new_text = re.sub(r"(?<![A-Za-z0-9_/-])Pipeline(?!\.py)(?![A-Za-z0-9_/-])", "Quy trình xử lý", new_text)
        new_text = new_text.replace("suite", "bộ kiểm thử")
        new_text = new_text.replace("phạm vi test", "phạm vi kiểm thử")

    set_paragraph_text(paragraph, new_text)

doc.save(str(OUTPUT))
print(OUTPUT)
