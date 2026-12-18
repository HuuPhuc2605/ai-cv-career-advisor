"""Conservative baseline: relatedness does not establish qualifications."""
import re
import unicodedata
import math
from app.schemas.jd_matching import Document, Citation, RequirementResult, MatchResult
from app.services.e5_encoder import MODEL_REVISION

from app.services.text_rules import WEIGHTS, normalized, contains, denied, category, explicit_years, named_terms
from app.services.requirement_verifier import verify_requirement
from app.services.passage_filter import is_content

# v3.0.1: contact/identity lines are no longer matching evidence (changes v3 outcomes).
# v3.0.2: section headings are not evidence either; runtime requires a related line to stand out
# (JD_RELATED_MARGIN). Points are unchanged: only partial vs not_evidenced and hints move.
# v3.0.3: a skill named only inside a longer listed skill ("CSS" in "LESS CSS") is not a separate condition.
SCORE_VERSION = "condition-evidence-v3.0.3"


def validate_sources(document: Document):
    sources = {source.source_id: source.text for source in document.source_segments}
    if len(sources) != len(document.source_segments):
        raise ValueError("Duplicate source IDs")
    for requirement in document.requirements:
        for citation in requirement.evidence:
            if citation.source_id not in sources or citation.quote not in sources[citation.source_id]:
                raise ValueError("Ungrounded JD requirement")


class JdMatcher:
    # Overridden by candidate rubrics (jd_matcher_v31) for offline comparison.
    score_version = SCORE_VERSION
    verify = staticmethod(verify_requirement)
    deny = staticmethod(denied)
    terms_of = staticmethod(named_terms)
    require_verified_partial = False

    def __init__(self, encoder, related_threshold: float = .82, related_min_z: float | None = None,
                 related_margin: float | None = None):
        """related_min_z/related_margin (off by default): the retrieved line must also stand out from
        this CV's other lines, since E5 cosines crowd into a narrow band for any text."""
        if not 0 <= related_threshold <= 1:
            raise ValueError("Invalid related threshold")
        if (related_min_z is not None and not 0 <= related_min_z <= 5) or (
                related_margin is not None and not 0 <= related_margin <= 1):
            raise ValueError("Invalid relative criterion")
        self.encoder = encoder
        self.related_threshold = related_threshold
        self.related_min_z = related_min_z
        self.related_margin = related_margin

    def stands_out(self, row, eligible: list[int], best: int) -> bool:
        if self.related_min_z is None and self.related_margin is None:
            return True
        values = sorted((float(row[i]) for i in eligible), reverse=True)
        if len(values) < 3:
            return True  # too few lines to judge what is typical
        if self.related_margin is not None and values[0] - values[1] < self.related_margin:
            return False
        mean = sum(values) / len(values)
        spread = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values))
        return self.related_min_z is None or (spread > 0 and (float(row[best]) - mean) / spread >= self.related_min_z)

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
        identity = cv.identity()
        for source in cv.source_segments:
            for line in source.text.splitlines():
                if line.strip() and is_content(line, identity):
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
            eligible = [i for i, passage in enumerate(passages) if not self.deny(passage.quote)]
            best = max(eligible, key=lambda i: float(scores[index][i])) if eligible else None
            similarity = float(scores[index][best]) if best is not None else 0.
            if not math.isfinite(similarity):
                raise RuntimeError("Invalid model similarity")
            similarity = max(-1., min(1., similarity))
            # Strict rubrics only accept citations returned by the condition verifier.
            relevant = []
            if not self.require_verified_partial:
                terms = self.terms_of(description, jd.skills)
                relevant = [passages[i] for i in eligible
                            if terms and all(contains(passages[i].quote, s) for s in terms)][:3]
                if (not relevant and best is not None and similarity >= self.related_threshold
                        and self.stands_out(scores[index], eligible, best)):
                    relevant = [passages[best]]
            outcome = "not_evidenced"
            reason = "Chưa thấy bằng chứng đáp ứng trong CV; không kết luận ứng viên không có năng lực này."
            points = 0.
            if relevant:
                outcome, points = "partial", 0.
                reason = "Có nội dung liên quan nhưng chưa chứng minh đáp ứng yêu cầu; không cộng điểm từ độ tương đồng."
            decision = self.verify(description, jd.skills, passages, kind)
            if decision.met:
                outcome, points = "met", 1.
                relevant = decision.evidence
                reason = decision.reason
            elif decision.evidence:
                outcome, points = "partial", 0.
                relevant = decision.evidence
                reason = decision.reason
            elif relevant:
                reason = decision.reason
            # Quotes the rules did not check are shown as hints, never as proof.
            evidence_kind = None if not relevant else 'verified' if decision.evidence else 'related'
            # Rubrics from v3.1 explain the gap; v3 decisions have no such attributes and stay unchanged.
            gap = None if outcome == "met" else getattr(decision, "gap", None)
            gap_detail = None if outcome == "met" else getattr(decision, "gap_detail", None)
            if gap == "not_found" and outcome == "partial":
                gap, gap_detail = "related_only", None
                reason = "CV có nội dung gần nghĩa nhưng chưa chứng minh yêu cầu; cần bạn kiểm tra."
            results.append(RequirementResult(id=f"req-{index+1}", description=description,
                category=kind, mandatory=mandatory, outcome=outcome, points=points,
                evidence=relevant, jdEvidence=requirement.evidence, reason=reason, similarity=similarity,
                verificationStatus='verified' if decision.met else 'unverified' if decision.supported else 'unsupported',
                gap=gap, gapDetail=gap_detail,
                basis=getattr(decision, "basis", None) if decision.met else None,
                basisDetail=getattr(decision, "basis_detail", None) if decision.met else None,
                evidenceKind=evidence_kind))
        category_scores = {}
        for kind in WEIGHTS:
            group = [r.points for r in results if r.category == kind]
            if group:
                category_scores[kind] = round(100 * sum(group) / len(group), 2)
        denominator = sum(WEIGHTS[k] for k in category_scores)
        score = round(sum(WEIGHTS[k] * v for k, v in category_scores.items()) / denominator, 2)
        return MatchResult(score=score, scoreVersion=self.score_version, modelRevision=MODEL_REVISION,
            relatedThreshold=self.related_threshold, categoryWeights=WEIGHTS,
            requirements=results, categoryScores=category_scores,
            mandatoryGaps=[r.id for r in results if r.mandatory and r.outcome != "met"],
            warnings=["Điểm theo rubric baseline, không phải xác suất tuyển dụng.",
                      "Chỉ yêu cầu có bằng chứng đáp ứng được cộng điểm; bằng chứng chưa đủ và chưa thấy bằng chứng nhận 0 điểm.",
                      f"Ngưỡng semantic {self.related_threshold:g} chưa hiệu chỉnh trên tập CV–JD độc lập.",
                      "Học vấn và điều kiện phức tạp cần người dùng kiểm tra; thời lượng chỉ xác nhận khi CV nêu trực tiếp cùng kỹ năng."])
