"""Candidate verifier condition-evidence-v3.1 (offline evaluation; runtime still uses v3).

Changes from v3, each from a benchmark error class (docs/benchmark-plan.md):
- Extra framing words ("kiến thức", "hands-on", "for data analysis") no longer void the check;
  only qualifier words that add an unverified condition (production, design, TDD...) do.
- "Experience with X" without a number of years is a skill check, not a duration check.
- Education is detected by degree words, not by "bằng" (which also means "by/with").
- Degrees: level hierarchy, field synonyms, "or related field", final-year students.
- Soft skills: met only by concrete behaviour (team of N, presented to, mentored).
- Technology implication (EC2 => AWS, Jest => unit test) counts as met with basis implied.
- Negation and "N nam" are recognised in Vietnamese written without diacritics.
- Future intent ("đang tìm hiểu", "plan to learn") is partial evidence, never met.
Level words (thành thạo, advanced, expert...) stay unsupported unless restated in the CV.
"""
from dataclasses import dataclass
import re
import unicodedata

from app.schemas.jd_matching import Citation
from app.services.text_rules import contains, denied as denied_v3, normalized

SCORE_VERSION = 'condition-evidence-v3.1'

LEVEL = r'\b(advanced|expert|senior|proficient|strong|thành thạo|chuyên sâu|nắm vững|kiến thức vững|vững chắc)\b'
INTENT = (r'\b(plan to|planning to|want to|will learn|learning|currently studying for|studying for|'
          r'dự định|sẽ học|muốn học|đang tìm hiểu|đang học khóa|đang ôn)\b')
NOT_FINISHED = r'\b(pursuing|studying|expected|candidate|đang học|dự kiến|chưa tốt nghiệp|sinh viên|student)\b'
FINAL_YEAR = r'\b(năm cuối|final[- ]year|năm 4|4th[- ]year|fourth[- ]year)\b'
# Words that add a condition the skill name alone does not prove.
QUALIFIERS = {'production', 'commercial', 'professional', 'lead', 'leading', 'design', 'designing',
              'deploy', 'deploying', 'deployment', 'optimization', 'optimize', 'optimizing',
              'test-driven', 'tdd', 'performance', 'architecture', 'large', 'scale',
              'streaming', 'monitoring', 'security', 'migration', 'domain'}
# Vietnamese qualifiers are matched as phrases: single syllables collide ("phát triển" vs "triển khai").
QUALIFIER_PHRASES = ('triển khai', 'thiết kế', 'tối ưu', 'hiệu năng', 'kiến trúc', 'giám sát', 'bảo mật',
                     'quy mô lớn', 'dẫn dắt')
FRAMING = {'kiến thức', 'hiểu biết'}  # multi-word framing removed before the qualifier scan

DEGREE_LEVELS = [  # (pattern, rank)
    (r'\b(phd|ph\.d|doctor|tiến sĩ)\b', 4),
    (r'\b(master|msc|m\.sc|thạc sĩ)\b', 3),
    (r'\b(bachelor|b\.sc|bsc|b\.eng|beng|cử nhân|kỹ sư|đại học|university degree)\b', 2),
    (r'\b(college|cao đẳng|associate)\b', 1),
]
FIELDS = {
    'it': r'công nghệ thông tin|cntt|information technology|\bit\b',
    'cs': r'computer science|khoa học máy tính',
    'se': r'software engineering|kỹ thuật phần mềm',
    'is': r'information systems?|hệ thống thông tin',
    'ce': r'computer engineering|kỹ thuật máy tính',
    'ds': r'data science|khoa học dữ liệu',
    'sec': r'information security|an toàn thông tin|an ninh mạng|cybersecurity',
    'stat': r'statistics|thống kê|toán tin|mathematics',
    'ee': r'điện tử|electronics?|tự động hóa|automation|viễn thông|telecommunication',
    'econ': r'kinh tế|economics|business|quản trị kinh doanh',
    'game': r'game development|phát triển game',
}
IT_FAMILY = {'it', 'cs', 'se', 'is', 'ce', 'ds', 'sec'}

SOFT = {  # concept: (requirement pattern, CV behaviour pattern)
    'teamwork': (r'làm việc nhóm|teamwork|team work|collaborat',
                 r'làm việc nhóm|nhóm \d+ người|team of \d+|\d+-member|teamwork|collaborat|scrum|phối hợp'),
    'communication': (r'giao tiếp|communication', r'giao tiếp|communicat|thuyết trình|trình bày|present'),
    'presentation': (r'present|thuyết trình|trình bày', r'present|thuyết trình|trình bày'),
    'mentoring': (r'mentor|hướng dẫn|teaching|giảng dạy|đào tạo|coach',
                  r'mentor|hướng dẫn|taught|teach|giảng dạy|dạy học|dạy lập trình|đào tạo|coach'),
}
# requirement phrase -> CV phrases that establish it (technical implication, basis implied)
IMPLIES = {
    'ci/cd': ['github actions', 'gitlab ci', 'jenkins', 'circleci', 'azure devops', 'release pipeline'],
    'aws': ['ec2', 's3', 'lambda', 'ecs', 'eks', 'elastic beanstalk', 'cloudformation'],
    'gcp': ['bigquery', 'gke', 'cloud run', 'google cloud'],
    'azure': ['aks', 'azure devops', 'az-104', 'az-305'],
    'unit test': ['jest', 'junit', 'xunit', 'xctest', 'pytest', 'rspec', 'jasmine', 'mocha', 'unit test',
                  'component test'],
    'nlp': ['sentiment', 'text classification', 'bert', 'tokeniz', 'named entity', 'tóm tắt văn bản',
            'phân tích cảm xúc', 'phân loại văn bản', 'language model'],
    'computer vision': ['object detection', 'yolo', 'opencv', 'image classification', 'segmentation',
                        'phân loại ảnh', 'nhận diện ảnh'],
    'api documentation': ['openapi', 'swagger', 'api documentation'],
    'tài liệu api': ['openapi', 'swagger', 'tài liệu api'],
    'machine learning': ['scikit-learn', 'regression', 'random forest', 'xgboost', 'lightgbm', 'classifier'],
    'deep learning': ['pytorch', 'tensorflow', 'keras', 'cnn', 'transformer', 'bert'],
    'rtos': ['freertos', 'zephyr'],
    'message queue': ['kafka', 'rabbitmq', 'sqs', 'pub/sub'],
    'infrastructure as code': ['terraform', 'ansible', 'pulumi', 'cloudformation', 'bicep'],
    'git': ['github', 'gitlab', 'git'],
}


@dataclass
class Verification:
    met: bool
    evidence: list[Citation]
    reason: str
    supported: bool = False
    basis: str | None = None
    basis_detail: str | None = None  # e.g. "EC2 ⇒ AWS" when basis is implied
    gap: str | None = None  # why not met; one of GAPS
    gap_detail: str | None = None


# Why a requirement is not met; shown to users so they know what to add or check.
GAPS = ('missing_part', 'years_short', 'in_progress', 'degree_mismatch', 'level_unverifiable',
        'condition_unverifiable', 'related_only', 'not_found')
SOFT_LABELS = {'teamwork': 'làm việc nhóm', 'communication': 'giao tiếp', 'presentation': 'trình bày',
               'mentoring': 'hướng dẫn người khác'}


def strip_accents(text: str) -> str:
    text = text.replace('đ', 'd').replace('Đ', 'D')
    return ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn')


def denied(text: str) -> bool:
    """v3 negation plus Vietnamese written without diacritics (only for lines with no diacritics,
    so 'chua' cannot collide with accented words)."""
    if denied_v3(text):
        return True
    if strip_accents(text) != text:
        return False
    return bool(re.search(r'\b(chua tung|chua co|chua lam|chua su dung|khong co|khong biet|khong su dung)\b',
                          normalized(text)))


def explicit_years(text: str) -> float | None:
    values = re.findall(r'(?<!\w)(\d+(?:[.,]\d+)?)\s*\+?\s*(?:years?|năm|nam)\b', normalized(text))
    return float(values[0].replace(',', '.')) if len(values) == 1 else None


def fold(text: str) -> str:
    return strip_accents(normalized(text))


def search(pattern: str, text: str):
    """Accent-insensitive search: CVs are often typed without Vietnamese diacritics."""
    return re.search(strip_accents(pattern), fold(text))


def is_education(description: str) -> bool:
    return bool(search(r'\b(degree|bachelor|master|phd|university|đại học|cao đẳng|cử nhân|thạc sĩ|tiến sĩ|'
                          r'kỹ sư|tốt nghiệp|graduate|graduated|bằng cấp|sinh viên năm cuối|final[- ]year)\b',
                          normalized(description)))


def split(passages: list[Citation]):
    """(facts that may prove a condition, intent clauses that can only be partial evidence)."""
    facts, intent = [], []
    for passage in passages:
        # "Chưa từng làm: A; B" / "Never used: A, B" negates the whole line, not only clause A.
        if search(r'^\W*(chưa từng|chưa có|không có|never|no experience)\b[^:]{0,40}:', passage.quote):
            continue
        for clause in re.split(r';|\n|(?<=\.)\s+|\bbut\b|\bnhưng\b', passage.quote):
            text = normalized(clause)
            if not clause.strip() or denied(clause):
                continue
            if search(r'\b(not|never|without|dropped out|chưa tốt nghiệp)\b', text):
                continue
            citation = Citation(sourceId=passage.source_id, quote=clause.strip())
            (intent if search(INTENT, text) else facts).append(citation)
    return facts, intent


def mentions(text: str, phrase: str) -> bool:
    """Whole-phrase match that also accepts a plural 's' (unit test / unit tests)."""
    return bool(re.search(r'(?<!\w)' + re.escape(normalized(phrase)) + r's?(?!\w)', normalized(text)))


def cue_for(text: str, concept: str) -> str | None:
    """The CV phrase that technically establishes concept, if any."""
    return next((cue for cue in IMPLIES.get(concept, [])
                 if contains(text, cue) or (len(cue) > 4 and cue in normalized(text))), None)


def implied_by(text: str, concept: str) -> bool:
    return cue_for(text, concept) is not None


def degree_rank(text: str) -> int | None:
    text = normalized(text)
    ranks = [rank for pattern, rank in DEGREE_LEVELS if search(pattern, text)]
    return max(ranks) if ranks else None


def fields_of(text: str) -> set[str]:
    text = normalized(text)
    return {name for name, pattern in FIELDS.items() if search(pattern, text)}


def not_met(evidence, gap, detail=None, supported=True) -> Verification:
    reasons = {
        'missing_part': 'CV có bằng chứng cho một phần; còn thiếu: {}.',
        'years_short': 'Có dùng kỹ năng nhưng chưa đủ số năm yêu cầu ({}).',
        'in_progress': 'CV chỉ nêu đang học hoặc dự định, chưa phải kinh nghiệm đã có.',
        'degree_mismatch': 'Bằng cấp trong CV chưa khớp yêu cầu ({}).',
        'level_unverifiable': 'Yêu cầu nêu mức độ (thành thạo, nâng cao...) mà CV không tự nêu; không suy ra mức độ.',
        'condition_unverifiable': 'Hệ thống chưa xác minh được điều kiện này ({}); cần kiểm tra thủ công.',
        'not_found': 'Chưa thấy bằng chứng trong CV; không kết luận bạn không có năng lực này.',
    }
    template = reasons[gap]
    text = template.format(detail) if '{}' in template and detail else template.replace(' ({})', '').replace('{}', '')
    return Verification(False, evidence, text, supported, gap=gap, gap_detail=detail)


def verify_education(description: str, facts: list[Citation], intent: list[Citation]) -> Verification:
    text = normalized(description)
    wanted_rank = degree_rank(text) or (2 if search(r'tốt nghiệp|graduate', text) else None)
    wanted_fields = fields_of(text)
    related = bool(search(r'related field|liên quan|tương đương|equivalent', text))
    accepts_final_year = bool(search(r'năm cuối|final[- ]year|sinh viên', text))
    if not wanted_fields:
        return not_met([], 'condition_unverifiable', None, False)

    def field_ok(found: set[str]) -> bool:
        return bool(found & wanted_fields) or (related and bool(found & IT_FAMILY) and bool(wanted_fields & IT_FAMILY))
    candidates = [f for f in facts if fields_of(f.quote) or degree_rank(f.quote)]
    studying = False
    for fact in candidates:
        quote = normalized(fact.quote)
        rank, found = degree_rank(quote), fields_of(quote)
        finished = not search(NOT_FINISHED, quote)
        if not field_ok(found):
            continue
        if finished and (wanted_rank is None or (rank or 2) >= wanted_rank) and (rank or search(r'tốt nghiệp|graduated', quote)):
            return Verification(True, [fact], 'CV nêu bằng cấp đã hoàn thành, đúng bậc và ngành yêu cầu.', True,
                                'explicit' if found & wanted_fields else 'implied')
        if not finished and accepts_final_year and search(FINAL_YEAR, quote):
            return Verification(True, [fact], 'CV nêu đang là sinh viên năm cuối đúng ngành, JD chấp nhận.', True,
                                'explicit' if search(r'năm cuối|final', quote) else 'implied')
        studying = studying or not finished
    if not candidates:
        return not_met([], 'not_found')
    if studying:
        return not_met(candidates[:3], 'in_progress')
    found_any = set().union(*(fields_of(f.quote) for f in candidates))
    detail = 'khác ngành' if not field_ok(found_any) else 'bậc học thấp hơn yêu cầu'
    return not_met(candidates[:3], 'degree_mismatch', detail)


def verify_soft(description: str, facts: list[Citation]) -> Verification | None:
    concepts = [name for name, (wanted, _) in SOFT.items() if search(wanted, description)]
    if not concepts:
        return None
    hits = {name: [f for f in facts if search(SOFT[name][1], f.quote)] for name in concepts}
    found = [f for name in concepts for f in hits[name][:1]]
    unique = list({(f.source_id, f.quote): f for f in found}.values())
    if all(hits.values()):
        return Verification(True, unique, 'CV mô tả hành vi cụ thể cho kỹ năng mềm này.', True, 'implied')
    missing = [SOFT_LABELS[name] for name in concepts if not hits[name]]
    return not_met(unique, 'missing_part' if unique else 'not_found', ', '.join(missing))


def verify_requirement(description: str, skills: list[str], passages: list[Citation], kind: str = '') -> Verification:
    text = normalized(description)
    facts, intent = split(passages)
    terms = list(dict.fromkeys(normalized(s) for s in skills if contains(description, s)))
    concepts = [c for c in IMPLIES if mentions(description, c) and c not in terms]
    wanted = terms + concepts
    shown = {normalized(s): s for s in skills} | {c: c for c in concepts}  # display original spelling
    related = [p for p in facts + intent if any(contains(p.quote, t) or implied_by(p.quote, t) for t in wanted)]
    if search(LEVEL, text):
        return not_met(related[:3], 'level_unverifiable', None, False)
    if is_education(description):
        return verify_education(description, facts, intent)
    soft = verify_soft(description, facts) if not wanted else None
    if soft is not None:
        return soft
    if not wanted:
        return not_met(related[:3], 'condition_unverifiable', None, False)
    is_or = bool(search(r'\b(or|hoặc|such as)\b', text)) or bool(search(r'\([^)]*\b(or|hoặc)\b', text))
    if search(r'\b(or|hoặc)\b', text) and search(r'\b(and|và)\b', text):
        return not_met(related[:3], 'condition_unverifiable', 'kết hợp "và" với "hoặc"', False)
    remaining = text
    for phrase in sorted(wanted, key=len, reverse=True):
        remaining = re.sub(r'(?<!\w)' + re.escape(phrase) + r's?(?!\w)', ' ', remaining)
    for phrase in FRAMING:
        remaining = remaining.replace(phrase, ' ')
    qualifiers = [word for word in re.findall(r'[\w+#-]+', remaining) if word in QUALIFIERS]
    qualifiers += [phrase for phrase in QUALIFIER_PHRASES if phrase in remaining]
    if qualifiers:
        return not_met(related[:3], 'condition_unverifiable', 'điều kiện thêm: ' + ', '.join(qualifiers))
    years = explicit_years(description)
    matches, satisfied, inferences, present, stated = [], [], [], [], []
    for term in wanted:
        direct = [p for p in facts if contains(p.quote, term)]
        indirect = [p for p in facts if p not in direct and implied_by(p.quote, term)]
        pool = direct + indirect
        present.append(bool(pool))
        if years is not None:
            stated += [explicit_years(p.quote) for p in pool if explicit_years(p.quote) is not None]
            pool = [p for p in pool if explicit_years(p.quote) is not None and explicit_years(p.quote) >= years]
        satisfied.append(bool(pool))
        if pool:
            matches.append(pool[0])
            if pool[0] not in direct:
                inferences.append(f'{cue_for(pool[0].quote, term)} ⇒ {shown.get(term, term)}')
    met = any(satisfied) if is_or else all(satisfied)
    unique = list({(p.source_id, p.quote): p for p in matches}.values())
    if met:
        result = Verification(True, unique, 'Có dẫn chứng cho các điều kiện yêu cầu; không suy ra mức thành thạo.',
                              True, 'implied' if inferences else 'explicit')
        result.basis_detail = '; '.join(inferences) or None
        return result
    evidence = (unique + [p for p in related if p not in unique])[:3]
    if years is not None and any(present):
        detail = f'CV nêu {max(stated):g} năm, yêu cầu {years:g} năm' if stated else f'CV không nêu số năm, yêu cầu {years:g} năm'
        return not_met(evidence, 'years_short', detail)
    if not is_or and any(present):
        return not_met(evidence, 'missing_part', ', '.join(shown.get(t, t) for t, ok in zip(wanted, present) if not ok))
    if any(contains(p.quote, t) or implied_by(p.quote, t) for p in intent for t in wanted):
        return not_met(evidence, 'in_progress')
    return not_met(evidence, 'not_found')
