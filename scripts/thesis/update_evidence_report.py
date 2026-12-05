from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Sơ đồ đã kiểm tra - Bản nộp.docx"
OUTPUT = ROOT / "Báo cáo khóa luận - Hoàn thiện học thuật - Bản nộp đã cập nhật kiểm chứng.docx"


def set_run_font(run, size=13):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)


def rewrite_paragraph(paragraph, text):
    ppr = paragraph._p.pPr
    for child in list(paragraph._p):
        if child is not ppr:
            paragraph._p.remove(child)
    run = paragraph.add_run(text)
    set_run_font(run)


def replace_paragraph(doc, marker, text):
    for paragraph in doc.paragraphs:
        if marker in paragraph.text:
            rewrite_paragraph(paragraph, text)
            return True
    raise ValueError(f"Không tìm thấy đoạn cần cập nhật: {marker}")


def replace_cell(cell, text):
    paragraph = cell.paragraphs[0]
    rewrite_paragraph(paragraph, text)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT


def update_tables(doc):
    # Bảng kết quả kiểm thử hiện có trong Chương 4.
    table = doc.tables[6]
    replace_cell(table.cell(3, 2),
                 "Đã chạy: candidate macro-F1 = 1,000; falseMet = 0; missedMet = 0; "
                 "invalidCitations = 0; thời gian trung bình 0,0734 s và lớn nhất 0,0839 s "
                 "trên 16 ca synthetic-development-v1. Đây là đánh giá hồi quy phát triển, "
                 "chưa phải đánh giá held-out hoặc production.")
    replace_cell(table.cell(3, 3), "Đã chạy; giới hạn phạm vi đã ghi rõ")
    replace_cell(table.cell(4, 0), "Matcher integration fixture")
    replace_cell(table.cell(4, 1), "verify_v2.py với PostgREST, RabbitMQ, E5 và cơ sở dữ liệu fixture cô lập")
    replace_cell(table.cell(4, 2),
                 "PASS: specific_jd 0,309 s; career_reference 1,062 s; 10 yêu cầu tổng hợp đồng thời "
                 "hoàn tất trong 1,495 s; DLQ, lease, retry/backoff, revision cũ và tombstone đều PASS")
    replace_cell(table.cell(4, 3), "Đã kiểm chứng tích hợp cục bộ; không thay thế E2E cloud")

    row = table.add_row()
    replace_cell(row.cells[0], "Parser → Workflow → Matcher → COMPLETED")
    replace_cell(row.cells[1], "Runtime/E2E với Supabase, broker và tệp CV tổng hợp")
    replace_cell(row.cells[2], "Chưa chạy đầy đủ trong môi trường tích hợp; giữ trạng thái NOT_RUN [CẦN BỔ SUNG]")
    replace_cell(row.cells[3], "Cần môi trường dev, migration và tài khoản test hợp lệ")

    # Bảng đối chiếu mục tiêu và kết quả.
    table = doc.tables[9]
    replace_cell(table.cell(2, 3), "Đã hiện thực; evaluator E5 development đã chạy; cần tập held-out")
    replace_cell(table.cell(5, 2),
                 "Gateway 12/12; Parser 166/166; Matcher 62/62; Workflow 40 test, 0 lỗi, 3 skipped; "
                 "Frontend 21/21 và typecheck đạt; E5 evaluator và Matcher integration PASS")
    replace_cell(table.cell(5, 3), "Đã kiểm chứng cục bộ; full E2E và hiệu năng triển khai còn bổ sung")


def main():
    doc = Document(SOURCE)

    replace_paragraph(
        doc,
        "Kết quả trong chương này được chia thành kết quả kiểm thử phần mềm",
        "Kết quả trong chương này được chia thành kết quả kiểm thử phần mềm đã chạy tại môi trường làm việc "
        "và kết quả đánh giá AI trên dataset tổng hợp phát triển. Hai nhóm được phân biệt rõ: test phần mềm "
        "là bằng chứng cho các hành vi đã kiểm thử; evaluator E5 là kết quả hồi quy trên 16 ca synthetic-development-v1 "
        "và không thay thế đánh giá trên CV/JD thật hoặc tập held-out. Các con số không có log hoặc đầu ra tái lập được "
        "được đánh dấu [CẦN BỔ SUNG]."
    )

    replace_paragraph(
        doc,
        "Đây là bằng chứng cho hành vi xác định của code trên input test; không nên chuyển thành tuyên bố",
        "Kết quả cho thấy các rule đã được kiểm tra theo các trường hợp như alias, AND/OR, phủ định, ý định tương lai, "
        "số năm, bằng cấp, mức độ kỹ năng, đa ngôn ngữ và citation. Evaluator E5 sau đó đã chạy trên cùng bộ "
        "synthetic-development-v1: phương án đề xuất đạt macro-F1 = 1,000, falseMet = 0, missedMet = 0 và "
        "invalidCitations = 0. Đây vẫn là bằng chứng hồi quy trong phạm vi input tổng hợp, không phải kết luận "
        "về chất lượng trên dữ liệu production hoặc tập held-out."
    )

    replace_paragraph(
        doc,
        "Tại thời điểm kiểm tra, tệp mô hình multilingual-e5-small không tồn tại",
        "Tệp mô hình multilingual-e5-small đã được chuẩn bị đúng revision và evaluator_matching.py đã chạy thành công. "
        "Report JSON ghi nhận synthetic-development-v1 gồm 16 ca, datasetSha256 = "
        "13429b1a498605e1b4aa2087de383ce311d84589d1c9a75a8f48f5b603ff444a, macro-F1 = 1,000, falseMet = 0, "
        "missedMet = 0, invalidCitations = 0, mean latency = 0,0734 s và max latency = 0,0839 s. "
        "Dataset heldout-candidate-v1 vẫn chưa được dùng để kết luận vì metadata ghi humanReviewed=false; do đó "
        "kết quả hiện tại chỉ được báo cáo như development regression."
    )

    replace_paragraph(
        doc,
        "Trong lần kiểm tra hiện tại, bộ tệp mô hình E5 không có",
        "Mã đo lường được thực hiện bằng script của repository và kết quả được lưu cùng tệp JSON. "
        "Lần chạy ngày 04/12/2026 đã sử dụng model intfloat/multilingual-e5-small ở revision "
        "614241f622f53c4eeff9890bdc4f31cfecc418b3 trên dataset synthetic-development-v1 gồm 16 ca; "
        "datasetSha256 = 13429b1a498605e1b4aa2087de383ce311d84589d1c9a75a8f48f5b603ff444a. "
        "Phương án đề xuất đạt macro-F1 = 1,000, falseMet = 0, missedMet = 0, invalidCitations = 0, "
        "thời gian suy luận trung bình 0,0734 s và lớn nhất 0,0839 s; có 14/16 điều kiện được đánh dấu "
        "có bằng chứng hỗ trợ theo rubric của evaluator. Đây là kết quả hồi quy trên dữ liệu tổng hợp "
        "phát triển, không phải ước lượng chất lượng trên tập held-out hoặc dữ liệu production. "
        "Báo cáo JSON nằm tại .local/matcher/accuracy-development-report.json."
    )

    replace_paragraph(
        doc,
        "Tài liệu rollout ghi nhận Parser và Matcher đã có kiểm tra",
        "Tài liệu rollout ghi nhận Parser và Matcher đã có kiểm tra correlation header, validation event "
        "bằng Pydantic và service health. Ngoài các ca unit/contract, Matcher integration fixture đã "
        "được chạy bằng PostgREST, RabbitMQ, E5 và cơ sở dữ liệu cô lập: hai mode specific_jd và "
         "career_reference đều PASS; 10 yêu cầu tổng hợp đồng thời hoàn tất trong 1,495 s; malformed "
        "message vào DLQ, lease exclusion, retry/backoff, revision cũ và tombstone đều PASS. "
        "Các số liệu này chứng minh tích hợp cục bộ của Matcher, không chứng minh E2E cloud của toàn hệ thống."
    )

    replace_paragraph(
        doc,
        "Các phụ thuộc còn cần xác nhận gồm workflow_outbox",
        "Các phụ thuộc còn cần xác nhận cho E2E đầy đủ gồm workflow_outbox và các migration đúng phiên bản, "
        "RabbitMQ/PostgreSQL/Supabase ở môi trường dev, cấu hình storage/LLM, tài khoản test hợp lệ và "
        "một tệp CV tổng hợp. Các test hiện tại đã xác nhận route Gateway, service test và Matcher fixture; "
        "chưa có bằng chứng cho toàn bộ chuỗi Parser → Workflow → Matcher → COMPLETED trên hạ tầng tích hợp "
        "với dữ liệu upload thực tế. Vì vậy trạng thái E2E vẫn là NOT_RUN [CẦN BỔ SUNG], không được ghi là PASS."
    )

    replace_paragraph(
        doc,
        "– Chưa chạy offline evaluator vì tệp mô hình E5 không có",
        "– Đã chạy offline evaluator trên synthetic-development-v1 và đã lưu report JSON; vẫn chưa có tập "
        "CV/JD held-out hoặc dữ liệu thực tế được ẩn danh, gán nhãn và duyệt độc lập để kết luận chất lượng "
        "tổng quát của mô hình [CẦN BỔ SUNG]."
    )

    replace_paragraph(
        doc,
        "– Chưa có kết quả E2E đầy đủ từ upload đến COMPLETED",
        "– Chưa có kết quả E2E đầy đủ từ upload đến COMPLETED trên hạ tầng tích hợp đã xác nhận [CẦN BỔ SUNG]."
    )

    replace_paragraph(
        doc,
        "– Chưa có số đo p50/p95, RAM, cold startup",
        "– Chưa có số đo p50/p95, RAM, cold startup và tải đồng thời trong môi trường triển khai mục tiêu [CẦN BỔ SUNG]."
    )

    replace_paragraph(
        doc,
        "Kết quả kiểm thử hiện có xác nhận 166 test Parser",
        "Kết quả kiểm thử ghi nhận Parser 166/166 ca đạt, Matcher 62/62 ca đạt, Gateway 12/12 ca đạt, "
        "Workflow 40 test không lỗi với 3 ca skipped do cần hạ tầng live, Frontend 21/21 ca đạt và typecheck "
        "thành công. Evaluator E5 đạt macro-F1 = 1,000 trên 16 ca synthetic-development-v1; Matcher integration "
        "fixture cũng PASS các mode, recovery, ownership, replay, DLQ, lease, retry/backoff và tombstone. "
        "Các kết quả này xác nhận hành vi code và tích hợp cục bộ trong phạm vi đã chạy, không mở rộng thành "
        "cam kết chất lượng trên CV/JD production. E2E toàn chuỗi và p50/p95 triển khai thật vẫn chưa đủ điều kiện công bố."
    )

    replace_paragraph(
        doc,
        "Hạn chế lớn nhất là chưa có tập CV/JD thực tế",
        "Hạn chế lớn nhất là chưa có tập CV/JD thực tế được ẩn danh và gán nhãn đủ để đánh giá đầu-cuối. "
        "Evaluator E5 hiện đã chạy trên 16 ca tổng hợp phát triển và cho kết quả macro-F1 = 1,000, nhưng "
        "kết quả này chỉ phù hợp cho hồi quy trong phạm vi dataset đã khóa, không đại diện cho dữ liệu thực tế. "
        "Ngoài ra, E2E với Parser, Workflow, Supabase và broker trên môi trường tích hợp đầy đủ, p50/p95, RAM, "
        "cold startup, tải đồng thời production và kiểm thử bảo mật chuyên sâu chưa được hoàn tất [CẦN BỔ SUNG]."
    )

    replace_paragraph(
        doc,
        "– Chuẩn bị model artifact E5 đúng revision",
        "– Xây dựng tập CV/JD held-out được ẩn danh, gán nhãn và duyệt độc lập; chạy lại evaluator với cùng "
        "model revision, dataset hash và code để kiểm tra khả năng tổng quát, không điều chỉnh quy tắc theo held-out."
    )

    replace_paragraph(
        doc,
        "Cvision có nền tảng phù hợp để hỗ trợ người dùng",
        "Cvision có nền tảng phù hợp để hỗ trợ người dùng hiểu CV, đối chiếu kỹ năng và lập kế hoạch phát triển nghề nghiệp. "
        "Trong lần kiểm chứng này, các bộ test service, evaluator E5 trên dữ liệu tổng hợp và Matcher integration fixture "
        "đã cung cấp bằng chứng định lượng ở mức cục bộ. Tuy nhiên, chưa nên diễn giải các kết quả đó thành chất lượng "
        "production; cần hoàn tất benchmark held-out, E2E Parser → Workflow → Matcher → COMPLETED và đo hiệu năng p50/p95 "
        "trước khi đưa ra kết luận tổng quát hơn."
    )

    update_tables(doc)
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
