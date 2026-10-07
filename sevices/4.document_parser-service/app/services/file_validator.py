from dataclasses import dataclass
import hashlib
from io import BytesIO
from zipfile import ZipFile, BadZipFile


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    reason: str | None = None


class FileValidator:
    allowed_file_types = frozenset({"pdf", "docx"})

    def __init__(self, max_file_size_bytes: int) -> None:
        self.max_file_size_bytes = max_file_size_bytes

    def validate(self, file_content: bytes, file_type: str) -> ValidationResult:
        if file_type.lower() not in self.allowed_file_types:
            return ValidationResult(False, "CV_FILE_TYPE_NOT_SUPPORTED")
        if len(file_content) > self.max_file_size_bytes:
            return ValidationResult(False, "CV_FILE_TOO_LARGE")
        if not file_content:
            return ValidationResult(False, "FILE_INVALID")
        if file_type.lower() == "pdf" and not file_content.lstrip().startswith(b"%PDF-"):
            return ValidationResult(False, "FILE_INVALID")
        if file_type.lower() == "docx":
            try:
                with ZipFile(BytesIO(file_content)) as archive:
                    entries = archive.infolist()
                    if ("word/document.xml" not in archive.namelist()
                            or sum(item.file_size for item in entries) > 50 * 1024 * 1024
                            or len(entries) > 2000):
                        return ValidationResult(False, "FILE_INVALID")
            except BadZipFile:
                return ValidationResult(False, "FILE_INVALID")
        return ValidationResult(True)

    @staticmethod
    def checksum(file_content: bytes) -> str:
        return hashlib.sha256(file_content).hexdigest()
