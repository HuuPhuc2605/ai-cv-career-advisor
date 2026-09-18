import re
from collections.abc import Callable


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
    def __init__(self, find_canonical: Callable[[str], str | None]) -> None:
        self.find_canonical = find_canonical

    def normalize(self, skills: list[str]) -> list[str]:
        normalized: set[str] = set()
        for skill in skills:
            key = re.sub(r"\s+", " ", skill.strip().lower())
            if not key:
                continue
            canonical = SKILL_ALIASES.get(key) or self.find_canonical(key)
            if canonical:
                normalized.add(canonical)
        return sorted(normalized)
