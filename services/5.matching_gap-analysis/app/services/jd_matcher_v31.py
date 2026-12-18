"""Keep v3.1 reproducible for benchmarks alongside the stricter JD rubric."""
from app.schemas.jd_matching import Citation
from app.services import requirement_verifier_v31 as v31
from app.services.jd_matcher import JdMatcher as JdMatcherV3
from app.services.text_rules import contained_terms

SCORE_VERSION = v31.SCORE_VERSION
# Chosen on the pilot split only (best macro-F1 0.87-0.88, smallest kept), then checked on the
# held-out batch: 0.82 -> 0.570, 0.87 -> 0.675 (silver labels). See docs/benchmark-plan.md.
RELATED_THRESHOLD = .87


class JdMatcher(JdMatcherV3):
    score_version = SCORE_VERSION
    verify = staticmethod(v31.verify_requirement)
    deny = staticmethod(v31.denied)
    terms_of = staticmethod(contained_terms)  # frozen candidate keeps its benchmarked term rule

    def __init__(self, encoder, related_threshold: float = RELATED_THRESHOLD, **relative):
        super().__init__(encoder, related_threshold, **relative)


class StrictJdMatcher(JdMatcher):
    score_version = "condition-evidence-v3.1.1"
    require_verified_partial = True

    @staticmethod
    def verify(description: str, skills: list[str], passages: list[Citation], kind: str) -> v31.Verification:
        education = v31.is_education(description)
        if education:
            passages = [cite for cite in passages if not v31.search(
                r"\b(no|without)\s+(?:a\s+)?(?:(?:university|college|bachelor's|master's)\s+)?degree\b"
                r"|\b(?:không|chưa) có bằng\b", cite.quote)]
        decision = v31.verify_requirement(description, skills, passages, kind)
        if decision.met or not decision.evidence:
            return decision
        # A field name can also occur in a project description ("business", "automation").
        if education:
            decision.evidence = [
                cite for cite in decision.evidence
                if v31.degree_rank(cite.quote) or v31.search(
                    r'\b(education|degree|university|student|graduated|major|studying|'
                    r'học vấn|tốt nghiệp|sinh viên|chuyên ngành|đang học|trường)\b', cite.quote)
            ]
        else:
            decision.evidence = [
                cite for cite in decision.evidence
                if not v31.search(r'\b(plan to|planning to|want to|will learn|dự định|sẽ học|muốn học)\b', cite.quote)
            ]
        return decision if decision.evidence else v31.not_met([], 'not_found')
