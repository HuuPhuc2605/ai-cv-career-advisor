"""Conservative baseline: relatedness does not establish qualifications."""
import re
import unicodedata
import math
from app.schemas.jd_matching import Document, Citation, RequirementResult, MatchResult
from app.services.e5_encoder import MODEL_REVISION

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


def validate_sources(document: Document):
    sources = {source.source_id: source.text for source in document.source_segments}
    if len(sources) != len(document.source_segments):
        raise ValueError("Duplicate source IDs")
    for requirement in document.requirements:
        for citation in requirement.evidence:
            if citation.source_id not in sources or citation.quote not in sources[citation.source_id]:
                raise ValueError("Ungrounded JD requirement")


class JdMatcher:
    def __init__(self, encoder, related_threshold: float = .82):
        if not 0 <= related_threshold <= 1:
            raise ValueError("Invalid related threshold")
        self.encoder = encoder
        self.related_threshold = related_threshold

    def match(self, cv: Document, jd: Document) -> MatchResult:
        if cv.document_type != "cv" or jd.document_type != "jd":
            raise ValueError("CV and JD document roles required")
        validate_sources(cv)
        validate_sources(jd)
        if not jd.requirements:
            raise ValueError("JD_REQUIREMENTS_EMPTY")
        requirements = []
        seen = set()
        for requirement in jd.requirements:
            key = normalized(requirement.description)
            if not key:
                raise ValueError("Empty requirement")
            if key not in seen:
                seen.add(key)
                requirements.append(requirement)
        passages = []
        for source in cv.source_segments:
            for line in source.text.splitlines():
                if line.strip():
                    for chunk in self.encoder.chunks(line):
                        if chunk and chunk in source.text and len(chunk) <= 3000:
                            passages.append(Citation(sourceId=source.source_id, quote=chunk))
                        else:
                            raise ValueError("Invalid evidence chunk")
        if not passages or len(passages) > 500:
            raise ValueError("CV_EVIDENCE_EMPTY_OR_TOO_LARGE")
        scores = self.encoder.similarities([r.description for r in requirements], [p.quote for p in passages])
        results = []
        for index, requirement in enumerate(requirements):
            description = requirement.description
            kind = category(description)
            mandatory = bool(re.search(r"\b(must|required|mandatory|bắt buộc|phải có|yêu cầu)\b", normalized(description)))
            terms = list(dict.fromkeys(normalized(s) for s in jd.skills if contains(description, s)))
            candidates = [p for p in passages if not denied(p.quote)]
            exact = [p for p in candidates if terms and all(contains(p.quote, s) for s in terms)]
            eligible = [i for i, passage in enumerate(passages) if not denied(passage.quote)]
            best = max(eligible, key=lambda i: float(scores[index][i])) if eligible else None
            similarity = float(scores[index][best]) if best is not None else 0.
            if not math.isfinite(similarity):
                raise RuntimeError("Invalid model similarity")
            similarity = max(-1., min(1., similarity))
            relevant = exact[:3]
            if not relevant and best is not None and similarity >= self.related_threshold:
                relevant = [passages[best]]
            outcome = "not_evidenced"
            reason = "Chưa thấy bằng chứng đáp ứng trong CV; không kết luận ứng viên không có năng lực này."
            points = 0.
            if relevant:
                outcome, points = "partial", 0.
                reason = "Có nội dung liên quan nhưng chưa chứng minh đáp ứng yêu cầu; không cộng điểm từ độ tương đồng."
            # Numeric/level/qualification clauses require explicit verification.
            constrained = bool(re.search(r"\d|\b(advanced|expert|senior|thành thạo|chuyên sâu|tối thiểu|at least|minimum|proficient)\b", normalized(description)))
            if exact and kind == "skills" and not constrained:
                # Require every salient JD term to have a fact, not merely one keyword.
                tokens = re.findall(r"[\w+#.]+", normalized(description))
                stop = set("knowledge of with and or using skills skill experience in have has required must ability to familiarity basic hiểu biết về sử dụng có kỹ năng và hoặc yêu cầu biết cần là".split())
                unknown = [t for t in tokens if t not in stop and not any(contains(s, t) for s in terms)]
                if not unknown:
                    outcome, points = "met", 1.
                    reason = "Có bằng chứng trực tiếp cho các kỹ năng được nêu; không suy diễn mức thành thạo."
            # Explicit duration is scoped to the same evidence as every required skill.
            required_years = explicit_years(description)
            if kind == "experience" and required_years is not None and terms:
                verified = [p for p in exact if any(
                    all(contains(clause, term) for term in terms)
                    and explicit_years(clause) is not None and explicit_years(clause) >= required_years
                    for clause in re.split(r"[;\n]|\.(?=\s|$)", p.quote))]
                # Additional seniority/qualification constraints remain manual checks.
                if verified and not re.search(r"\b(advanced|expert|senior|proficient|thành thạo|chuyên sâu)\b",
                                               normalized(description)):
                    outcome, points = "met", 1.
                    relevant = verified[:3]
                    reason = "Đoạn CV nêu trực tiếp thời lượng và kỹ năng đáp ứng yêu cầu; không cộng suy đoán từ ngày tháng."
            results.append(RequirementResult(id=f"req-{index+1}", description=description,
                category=kind, mandatory=mandatory, outcome=outcome, points=points,
                evidence=relevant, jdEvidence=requirement.evidence, reason=reason, similarity=similarity))
        category_scores = {}
        for kind in WEIGHTS:
            group = [r.points for r in results if r.category == kind]
            if group:
                category_scores[kind] = round(100 * sum(group) / len(group), 2)
        denominator = sum(WEIGHTS[k] for k in category_scores)
        score = round(sum(WEIGHTS[k] * v for k, v in category_scores.items()) / denominator, 2)
        return MatchResult(score=score, scoreVersion=SCORE_VERSION, modelRevision=MODEL_REVISION,
            relatedThreshold=self.related_threshold, categoryWeights=WEIGHTS,
            requirements=results, categoryScores=category_scores,
            mandatoryGaps=[r.id for r in results if r.mandatory and r.outcome != "met"],
            warnings=["Điểm theo rubric baseline, không phải xác suất tuyển dụng.",
                      "Chỉ yêu cầu có bằng chứng đáp ứng được cộng điểm; bằng chứng chưa đủ và chưa thấy bằng chứng nhận 0 điểm.",
                      f"Ngưỡng semantic {self.related_threshold:g} chưa hiệu chỉnh trên tập CV–JD độc lập.",
                      "Học vấn và điều kiện phức tạp cần người dùng kiểm tra; thời lượng chỉ xác nhận khi CV nêu trực tiếp cùng kỹ năng."])
