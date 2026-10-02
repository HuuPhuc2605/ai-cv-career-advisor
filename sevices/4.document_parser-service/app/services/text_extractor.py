from io import BytesIO

import pdfplumber
from docx import Document


class TextExtractor:
    def extract(self, file_content: bytes, file_type: str) -> str:
        normalized_type = file_type.lower()
        if normalized_type == "pdf":
            return self._extract_pdf(file_content)
        if normalized_type == "docx":
            return self._extract_docx(file_content)
        raise ValueError(f"Unsupported file type: {file_type}")

    @staticmethod
    def _extract_pdf(file_content: bytes) -> str:
        with pdfplumber.open(BytesIO(file_content)) as document:
            return "\n".join(page.extract_text() or "" for page in document.pages)

    @staticmethod
    def _extract_docx(file_content: bytes) -> str:
        document = Document(BytesIO(file_content))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
