"""Candidate matcher with rubric condition-evidence-v3.1. Offline evaluation only:
app.jd_main keeps serving v3 until human labels confirm the change."""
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
