from io import BytesIO
from unittest.mock import patch
import pytest
from docx import Document
from app.storage.object_storage_client import ObjectStorageClient, FileSourceError, FileSizeError
from app.services.text_extractor import TextExtractor
from app.services.file_validator import FileValidator
from app.services.skill_normalizer import SkillNormalizer


def test_docx_tables_and_source_locations():
    document = Document()
    document.add_paragraph("Developer")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Python"
    stream = BytesIO()
    document.save(stream)
    content = stream.getvalue()
    assert FileValidator(100000).validate(content, "docx").ok
    extractor = TextExtractor()
    assert "Python" in extractor.extract(content, "docx")
    segments = extractor.extract_segments(content, "docx")
    assert any(segment["text"] == "Python" and "cell" in segment["location"] for segment in segments)
    # Database metadata may use the persisted uppercase extension.
    assert any(segment["text"] == "Python" for segment in extractor.extract_segments(content, "DOCX"))


def test_extract_segments_rejects_unknown_type_instead_of_treating_it_as_docx():
    with pytest.raises(ValueError, match="Unsupported file type"):
        TextExtractor().extract_segments(b"not-a-document", "TXT")


def test_unknown_skills_are_preserved():
    assert "NovelTool" in SkillNormalizer(lambda _: None).normalize(["NovelTool"])


def test_file_signature_and_empty_checks():
    validator = FileValidator(100)
    assert not validator.validate(b"pretend PDF", "pdf").ok
    assert not validator.validate(b"", "docx").ok
    assert not validator.validate(b"PKbroken", "docx").ok


def test_storage_disallows_urls_and_other_buckets():
    with patch("boto3.client"):
        storage = ObjectStorageClient("allowed")
    assert storage.resolve("cvs/c.pdf") == ("allowed", "cvs/c.pdf")
    for source in ["http://127.0.0.1/secret", "https://example.com/cv", "s3://other/c.pdf"]:
        with pytest.raises(FileSourceError):
            storage.resolve(source)


def test_trusted_s3_https_url_is_mapped_to_sdk_object():
    with patch("boto3.client"):
        storage = ObjectStorageClient("allowed", region="us-east-1")
    assert storage.resolve("https://allowed.s3.us-east-1.amazonaws.com/cvs/a%20b.pdf") == (
        "allowed", "cvs/a b.pdf")


@pytest.mark.parametrize("source", [
    "https://allowed.s3.us-east-1.amazonaws.com.attacker.example/c.pdf",
    "https://other.s3.us-east-1.amazonaws.com/c.pdf",
    "https://allowed.s3.us-east-1.amazonaws.com/c.pdf?signature=untrusted",
    "https://allowed.s3.us-east-1.amazonaws.com/%2e%2e/c.pdf",
    "http://allowed.s3.us-east-1.amazonaws.com/c.pdf",
    "https://user@allowed.s3.us-east-1.amazonaws.com/c.pdf",
])
def test_s3_url_translation_cannot_bypass_source_policy(source):
    with patch("boto3.client"):
        storage = ObjectStorageClient("allowed", region="us-east-1")
    with pytest.raises(FileSourceError):
        storage.resolve(source)
