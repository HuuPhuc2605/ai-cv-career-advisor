import re
import logging
from collections.abc import Callable
from app.core.timing import current_task_id


SKILL_ALIASES = {
    "reactjs": "React",
    "react.js": "React",
    "react js": "React",
    "springboot": "Spring Boot",
    "spring boot": "Spring Boot",
    "restful api": "REST API",
    "my sql": "MySQL",
    "mysql": "MySQL",
}


class SkillNormalizer:
    def __init__(self, find_canonical: Callable[[str], str | None],
                 find_many: Callable[[list[str]], dict[str, str]] | None = None) -> None:
        self.find_canonical = find_canonical
        self.find_many = find_many

    def normalize(self, skills: list[str]) -> list[str]:
        normalized: set[str] = set()
        keys = {re.sub(r"\s+", " ", skill.strip().lower()) for skill in skills}
        lookups = sorted(key for key in keys if key and key not in SKILL_ALIASES)
        logging.getLogger(__name__).info("taskId=%s step=SKILL_LOOKUP uniqueNames=%d mode=%s",
                                        current_task_id.get(), len(lookups), "batch" if self.find_many else "single")
        catalog = (self.find_many(lookups) if lookups else {}) if self.find_many else {
            key: self.find_canonical(key) for key in lookups
        }
        for skill in skills:
            key = re.sub(r"\s+", " ", skill.strip().lower())
            if not key:
                continue
            canonical = SKILL_ALIASES.get(key) or catalog.get(key)
            normalized.add(canonical or skill.strip())
        return sorted(normalized)
