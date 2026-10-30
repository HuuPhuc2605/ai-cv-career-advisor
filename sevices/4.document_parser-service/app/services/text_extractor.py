from io import BytesIO

import pdfplumber
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph


class TextExtractor:
    def extract(self, file_content: bytes, file_type: str) -> str:
        normalized_type = file_type.lower()
        if normalized_type == "pdf":
            return self._extract_pdf(file_content).replace("\x00", "\ufffd")
        if normalized_type == "docx":
            return self._extract_docx(file_content).replace("\x00", "\ufffd")
        raise ValueError(f"Unsupported file type: {file_type}")

    @staticmethod
    def _extract_pdf(file_content: bytes) -> str:
        with pdfplumber.open(BytesIO(file_content)) as document:
            return "\n".join(page.extract_text() or "" for page in document.pages)

    @staticmethod
    def _extract_docx(file_content: bytes) -> str:
        document = Document(BytesIO(file_content))
        blocks = []
        for child in document.element.body:
            if child.tag == qn("w:p"):
                blocks.append(Paragraph(child, document).text)
            elif child.tag == qn("w:tbl"):
                table = Table(child, document)
                blocks.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
        return "\n".join(blocks)

    def extract_segments(self, content: bytes, file_type: str) -> list[dict[str, object]]:
        normalized_type = file_type.lower()
        if normalized_type == "pdf":
            with pdfplumber.open(BytesIO(content)) as document:
                if len(document.pages) > 100:
                    raise ValueError("Too many pages")
                return [
                    # JSONB rejects NUL. Replace before citations are generated,
                    # preserving character positions and the original raw file.
                    {"sourceId": f"page-{i + 1}", "text": (page.extract_text() or "").replace("\x00", "\ufffd"),
                     "location": {"page": i + 1}}
                    for i, page in enumerate(document.pages)
                ]
        if normalized_type != "docx":
            raise ValueError(f"Unsupported file type: {file_type}")
        document = Document(BytesIO(content))
        segments = []
        for index, child in enumerate(document.element.body):
            if child.tag == qn("w:p"):
                segments.append({"sourceId": f"paragraph-{index}",
                                 "text": Paragraph(child, document).text.replace("\x00", "\ufffd"),
                                 "location": {"paragraph": index}})
            elif child.tag == qn("w:tbl"):
                for row_index, row in enumerate(Table(child, document).rows):
                    for cell_index, cell in enumerate(row.cells):
                        segments.append({"sourceId": f"table-{index}-{row_index}-{cell_index}",
                                         "text": cell.text.replace("\x00", "\ufffd"),
                                         "location": {"table": index, "row": row_index, "cell": cell_index}})
        return segments
