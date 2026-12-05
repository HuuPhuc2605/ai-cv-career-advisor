"""Pure evidence verifier. Retrieval similarity never proves a condition."""
from dataclasses import dataclass
import re
from app.schemas.jd_matching import Citation
from app.services.text_rules import contains, normalized, denied, explicit_years


@dataclass
class Verification:
    met: bool
    evidence: list[Citation]
    reason: str
    supported: bool = False


def clauses(passages: list[Citation]) -> list[Citation]:
    result = []
    for passage in passages:
        # Preserve exact substrings; do not split technology names such as React.js.
        for clause in re.split(r';|\n|(?<=\.)\s+|\bbut\b|\bnhưng\b', passage.quote):
            if clause.strip() and not denied(clause) and not re.search(r'\b(not|never|without|plan to|want to|will learn|will receive|will graduate|dropped out|dự định|sẽ học|muốn học|chưa tốt nghiệp)\b', normalized(clause)):
                result.append(Citation(sourceId=passage.source_id, quote=clause.strip()))
    return result


def verify_requirement(description: str, skills: list[str], passages: list[Citation], kind: str) -> Verification:
    text = normalized(description)
    facts = clauses(passages)
    terms = list(dict.fromkeys(normalized(s) for s in skills if contains(description, s)))
    evidence = [p for p in facts if any(contains(p.quote, term) for term in terms)]
    unsupported = 'Điều kiện chưa được xác minh đầy đủ; cần kiểm tra, không cộng điểm từ nội dung tương tự.'
    if re.search(r'\b(advanced|expert|senior|proficient|thành thạo|chuyên sâu|không|not|without)\b', text):
        return Verification(False, evidence[:3], unsupported)
    if kind == 'education':
        # Exact declared degree + field, never infer from school attendance.
        degree = next((d for d in ('bachelor', 'master', 'phd', 'cử nhân', 'thạc sĩ', 'tiến sĩ') if contains(text, d)), None)
        field = next((f for f in ('computer science', 'software engineering', 'information technology', 'khoa học máy tính', 'công nghệ thông tin') if contains(text, f)), None)
        allowed = {'degree','in','of','a','required','must','have','bằng','đại','học','về','yêu','cầu'}
        remaining = text
        for term in (degree, field):
            if term:
                remaining = remaining.replace(term, ' ')
        unknown = [t for t in re.findall(r'\w+', remaining) if t not in allowed]
        matches = [p for p in facts if degree and field and contains(p.quote, degree) and contains(p.quote, field)
                   and not re.search(r'\b(pursuing|studying|expected|candidate|đang học|dự kiến)\b', normalized(p.quote))]
        return Verification(bool(matches) and not unknown, matches[:3], 'CV nêu trực tiếp bằng cấp và chuyên ngành.' if matches and not unknown else unsupported, bool(degree and field) and not unknown)
    if not terms:
        return Verification(False, [], unsupported)
    # A mixed AND/OR expression needs a parser, not an assumption about precedence.
    is_or = bool(re.search(r'\b(or|hoặc)\b', text))
    if is_or and re.search(r'\b(and|và)\b', text):
        return Verification(False, evidence[:3], unsupported)
    remaining = text
    for term in sorted(terms, key=len, reverse=True):
        remaining = re.sub(r'(?<!\w)' + re.escape(term) + r'(?!\w)', ' ', remaining)
    remaining = re.sub(r'\d+(?:[.,]\d+)?\s*\+?\s*(?:years?|năm)', ' ', remaining)
    stop = set('knowledge of with and or using skills skill experience in have has required must ability to familiarity basic hiểu biết về sử dụng có kỹ năng và hoặc yêu cầu biết cần là at least minimum tối thiểu'.split())
    if any(t not in stop for t in re.findall(r'[\w+#]+', remaining)):
        return Verification(False, evidence[:3], unsupported)
    years = explicit_years(description)
    if kind == 'experience' and years is None:
        return Verification(False, evidence[:3], unsupported)
    matches = []
    satisfied = []
    for term in terms:
        candidates = [p for p in facts if contains(p.quote, term)
                      and (years is None or (explicit_years(p.quote) is not None and explicit_years(p.quote) >= years))]
        satisfied.append(bool(candidates))
        if candidates:
            matches.append(candidates[0])
    # Distinct clauses can satisfy distinct AND conditions. Do not sum durations.
    met = any(satisfied) if is_or else all(satisfied)
    unique = list({(p.source_id, p.quote): p for p in matches}.values())
    return Verification(met, unique if met else evidence[:3],
                        'Có dẫn chứng trực tiếp cho các điều kiện yêu cầu; không suy ra mức thành thạo.' if met else unsupported, True)
