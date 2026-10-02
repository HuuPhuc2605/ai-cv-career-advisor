from dataclasses import dataclass
import hashlib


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
        return ValidationResult(True)

    @staticmethod
    def checksum(file_content: bytes) -> str:
        return hashlib.sha256(file_content).hexdigest()
