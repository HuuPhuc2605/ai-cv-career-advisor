import numpy as np
import pytest
from app.schemas.jd_matching import Document
from app.services.jd_matcher import JdMatcher


class Encoder:
    def __init__(self, scores=None):
        self.scores = scores
    def chunks(self, text):
        return [text]
    def similarities(self, queries, passages):
        return np.array(self.scores if self.scores is not None else
                        [[.9]*len(passages) for _ in queries])


def test_semantic_relatedness_without_verified_qualification_scores_zero():
    cv, jd = documents('Built UI components', 'Senior React expert with 10 years experience', ['React'])
    result = JdMatcher(Encoder([[.99]])).match(cv, jd)
    assert result.requirements[0].outcome == 'partial'
    assert result.requirements[0].points == 0
    assert result.score == 0
    assert result.score_version == 'condition-evidence-v3.0.3'


def test_unverified_partial_does_not_increase_mixed_score():
    cv, jd = documents('Built React projects.', 'React', ['React'])
    jd.requirements.append(type(jd.requirements[0])(description='Advanced React expertise', evidence=[{'sourceId': 'jd-1', 'quote': 'React'}]))
    result = JdMatcher(Encoder()).match(cv, jd)
    assert [r.points for r in result.requirements] == [1, 0]
    assert result.score == 50


def documents(cv_text="Built a React application.", requirement="React", skills=None):
    cv = Document(documentType="cv", sourceSegments=[{"sourceId":"cv-1","text":cv_text}])
    jd = Document(documentType="jd", skills=skills or ["React"],
        sourceSegments=[{"sourceId":"jd-1","text":requirement}],
        requirements=[{"description":requirement,"evidence":[{"sourceId":"jd-1","quote":requirement}]}])
    return cv, jd


def test_direct_alias_evidence():
    result = JdMatcher(Encoder()).match(*documents("Built ReactJS projects."))
    assert result.requirements[0].outcome == "met"
    assert result.requirements[0].evidence[0].quote == "Built ReactJS projects."


@pytest.mark.parametrize("text", ["Never used React", "Chưa từng sử dụng React", "Do not know React"])
def test_negation_never_meets(text):
    result = JdMatcher(Encoder()).match(*documents(text))
    assert result.requirements[0].outcome == "not_evidenced"
    assert result.requirements[0].evidence == []


def test_semantic_search_skips_denied_top_candidate():
    cv,jd = documents("Never used React\nBuilt UI components")
    result=JdMatcher(Encoder([[.99,.9]])).match(cv,jd)
    assert result.requirements[0].outcome == "partial"
    assert result.requirements[0].evidence[0].quote == "Built UI components"


def test_missing_one_of_required_skills_is_not_met():
    result=JdMatcher(Encoder()).match(*documents(requirement="React and Python",skills=["React","Python"]))
    assert result.requirements[0].outcome == "partial"


def test_years_and_proficiency_not_inferred_from_keyword_or_cosine():
    result=JdMatcher(Encoder()).match(*documents(requirement="Required 3 years React experience"))
    assert result.requirements[0].outcome == "partial"
    assert result.mandatory_gaps == ["req-1"]


def test_ungrounded_requirement_rejected():
    cv,jd=documents()
    jd.requirements[0].evidence[0].quote="Invented quote"
    with pytest.raises(ValueError,match="Ungrounded"):
        JdMatcher(Encoder()).match(cv,jd)


def test_duplicate_requirements_do_not_inflate_score():
    cv,jd=documents()
    jd.requirements.append(jd.requirements[0])
    assert len(JdMatcher(Encoder()).match(cv,jd).requirements)==1


def test_nonfinite_model_result_rejected():
    with pytest.raises(RuntimeError):
        JdMatcher(Encoder([[float('nan')]])).match(*documents())


@pytest.mark.parametrize("text,outcome", [("3 years React experience","met"),
    ("1 year React experience","partial"), ("5 years Python experience; React basic knowledge","partial"),
    ("5 years Python and 1 year React experience","partial")])
def test_years_must_be_explicit_and_scoped_to_required_skill(text,outcome):
    result=JdMatcher(Encoder()).match(*documents(text,requirement="3 years React experience"))
    assert result.requirements[0].outcome==outcome
