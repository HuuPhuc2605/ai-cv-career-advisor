import re
import unicodedata

ALIASES = {"reactjs": "react", "react.js": "react", "springboot": "spring boot",
           "postgres": "postgresql", "js": "javascript", "ts": "typescript"}
WEIGHTS = {"skills": .5, "experience": .3, "education": .2, "other": .2}
SCORE_VERSION = "verified-evidence-v2"


def normalized(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = " ".join(text.split())
    for alias, canonical in ALIASES.items():
        text = re.sub(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", canonical, text)
    return text


def contains(text: str, term: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(normalized(term)) + r"(?!\w)", normalized(text)))


def denied(text: str) -> bool:
    return bool(re.search(r"\b(no experience|without experience|not proficient|never used|do not know|chưa|không có|không biết|chưa từng)\b", normalized(text)))


def category(text: str) -> str:
    text = normalized(text)
    if re.search(r"\b(year|years|năm|experience|kinh nghiệm)\b", text):
        return "experience"
    if re.search(r"\b(degree|bachelor|university|đại học|bằng|certificate|certification|chứng chỉ)\b", text):
        return "education"
    if re.search(r"\b(communication|teamwork|giao tiếp|làm việc nhóm)\b", text):
        return "other"
    return "skills"


def explicit_years(text: str) -> float | None:
    values = re.findall(r"(?<!\w)(\d+(?:[.,]\d+)?)\s*\+?\s*(?:years?|năm)\b", normalized(text))
    # Multiple durations in one clause may refer to different technologies.
    return float(values[0].replace(",", ".")) if len(values) == 1 else None


