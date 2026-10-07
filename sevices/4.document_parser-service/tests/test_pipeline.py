from app.pipeline import ParsePipeline
from app.schemas.extracted_data import ExtractedCvData
from app.services.document_normalizer import DocumentNormalizer
from app.services.file_validator import FileValidator
from app.services.skill_normalizer import SkillNormalizer


class FakeStorage:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.uploaded = False

    async def download(self, _: str) -> bytes:
        return self.content

    def upload(self, content: bytes, object_key: str, content_type: str) -> str:
        self.uploaded = True
        return f"storage://{object_key}"


class FakeRepository:
    def __init__(self, existing=None) -> None:
        self.existing = existing
        self.saved = None
        self.metadata = None

    def find_completed_by_hash(self, file_hash: str):
        return self.existing

    def update_cv_file_metadata(self, cv_id: str, file_url: str, file_hash: str) -> None:
        self.metadata = (cv_id, file_url, file_hash)

    def save_extracted_data(self, task_id: str, cv_id: str, extracted_data) -> None:
        self.saved = (task_id, cv_id, extracted_data)


class FakePublisher:
    def __init__(self) -> None:
        self.parsed = []
        self.failed = []

    def publish_parsed(self, event) -> None:
        self.parsed.append(event)

    def publish_failed(self, event) -> None:
        self.failed.append(event)


class FakeExtractor:
    def __init__(self) -> None:
        self.called = False

    def extract(self, content: bytes, file_type: str) -> str:
        self.called = True
        return "Java"


class FakeLlm:
    def __init__(self) -> None:
        self.called = False

    async def extract_structured_data(self, text: str) -> ExtractedCvData:
        self.called = True
        return ExtractedCvData(education=[], experience=[], skills=["ReactJS"])


class InvalidLlm:
    async def extract_structured_data(self, text: str) -> ExtractedCvData:
        from app.services.llm_client import LlmResponseError

        raise LlmResponseError("invalid structured response")


class FakeCatalog:
    @staticmethod
    def find_canonical(value: str) -> str | None:
        return None


def make_pipeline(storage, repository, publisher, extractor, llm):
    return ParsePipeline(
        FileValidator(10 * 1024 * 1024),
        storage,
        extractor,
        DocumentNormalizer(),
        llm,
        FakeCatalog(),
        repository,
        publisher,
    )


def test_duplicate_checksum_publishes_existing_result_without_parsing() -> None:
    existing = {"extracted_data": {"education": [], "experience": [], "skills": ["React"]}}
    storage = FakeStorage(b"%PDF-same cv")
    repository = FakeRepository(existing)
    publisher = FakePublisher()
    extractor = FakeExtractor()
    llm = FakeLlm()

    make_pipeline(storage, repository, publisher, extractor, llm).process(
        "task", "cv", "https://input/cv.pdf", "pdf"
    )

    assert len(publisher.parsed) == 1
    assert not storage.uploaded
    assert not extractor.called
    assert not llm.called
    assert repository.saved is not None


def test_invalid_llm_response_publishes_failure() -> None:
    storage = FakeStorage(b"%PDF-new cv")
    repository = FakeRepository()
    publisher = FakePublisher()
    extractor = FakeExtractor()

    make_pipeline(storage, repository, publisher, extractor, InvalidLlm()).process(
        "task", "cv", "https://input/cv.pdf", "pdf"
    )

    assert len(publisher.failed) == 1
    assert publisher.failed[0].reason.value == "LLM_RESPONSE_INVALID"
    assert repository.saved is None


def test_invalid_llm_response_publishes_failure() -> None:
    storage = FakeStorage(b"new cv")
    repository = FakeRepository()
    publisher = FakePublisher()
    extractor = FakeExtractor()

    make_pipeline(storage, repository, publisher, extractor, InvalidLlm()).process(
        "task", "cv", "https://input/cv.pdf", "pdf"
    )

    assert len(publisher.failed) == 1
    assert publisher.failed[0].reason.value == "LLM_RESPONSE_INVALID"
    assert repository.saved is None
