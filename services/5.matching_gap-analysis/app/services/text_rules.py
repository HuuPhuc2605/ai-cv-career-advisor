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




def contained_terms(text: str, skills: list[str]) -> list[str]:
    """Every listed skill named in text (rubrics up to v3.0.2 and the v3.1 candidate)."""
    return list(dict.fromkeys(normalized(s) for s in skills if contains(text, s)))


def named_terms(text: str, skills: list[str]) -> list[str]:
    """Skills named in text, longest name first: a skill that only occurs inside a longer named
    skill ("CSS" in "LESS CSS", "SQL" in "SQL Server", "AWS" in "AWS CLI") is part of that name,
    not a separate condition."""
    norm = normalized(text)
    spans = {}
    for term in dict.fromkeys(normalized(s) for s in skills):
        found = [m.span() for m in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", norm)] if term else []
        if found:
            spans[term] = found
    longer = {term: [span for other, found in spans.items() if len(other) > len(term) for span in found] for term in spans}
    return [term for term, found in spans.items()
            if any(not any(a <= start and end <= b for a, b in longer[term]) for start, end in found)]
