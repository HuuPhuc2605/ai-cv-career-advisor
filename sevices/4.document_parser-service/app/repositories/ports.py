from collections.abc import Mapping
from typing import Protocol


class ParserRepository(Protocol):
    def find_completed_by_hash(self, file_hash: str) -> Mapping[str, object] | None: ...

    def update_cv_file_metadata(
        self, cv_id: str, file_url: str, file_hash: str
    ) -> None: ...

    def save_extracted_data(
        self, task_id: str, cv_id: str, extracted_data: Mapping[str, object]
    ) -> None: ...


class SkillCatalogRepository(Protocol):
    def find_canonical(self, normalized_name: str) -> str | None: ...


class StatusRepository(Protocol):
    def get_latest_by_cv_id(self, cv_id: str) -> Mapping[str, object] | None: ...

    def get_retry_request(self, cv_id: str) -> Mapping[str, object]: ...
