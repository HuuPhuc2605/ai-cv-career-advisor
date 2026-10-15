import pytest
from app.schemas.jd_matching import Citation
from app.services.requirement_verifier import verify_requirement


@pytest.mark.parametrize('requirement,skills,facts,kind,expected', [
    ('Python and React', ['Python','React'], ['Built Python APIs','Built React projects'], 'skills', True),
    ('Python or React', ['Python','React'], ['Built React projects'], 'skills', True),
    ('Python and React', ['Python','React'], ['Built React projects'], 'skills', False),
    ('Python and React or SQL', ['Python','React','SQL'], ['Python React SQL'], 'skills', False),
    ('React', ['React'], ['Never used Python; Built React projects'], 'skills', True),
    ('Python', ['Python'], ['Plan to learn Python'], 'skills', False),
    ('3 years React experience', ['React'], ['5 years Python; 1 year React'], 'experience', False),
    ('3 years React experience', ['React'], ['3 years React experience'], 'experience', True),
    ('Bachelor degree in computer science', [], ['Bachelor degree in computer science'], 'education', True),
    ('Bachelor degree in computer science', [], ['Pursuing bachelor degree in computer science'], 'education', False),
    ('Bachelor degree in computer science with distinction', [], ['Bachelor degree in computer science'], 'education', False),
    ('Advanced React', ['React'], ['React'], 'skills', False),
    ('Python required.', ['Python'], ['Built Python services.'], 'skills', True),
    ('React', ['React'], ['Not using React'], 'skills', False),
    ('Bachelor degree in computer science', [], ['Will receive bachelor degree in computer science'], 'education', False),
])
def test_conditions(requirement, skills, facts, kind, expected):
    passages = [Citation(sourceId=str(i), quote=fact) for i,fact in enumerate(facts)]
    decision = verify_requirement(requirement, skills, passages, kind)
    assert decision.met is expected
    for citation in decision.evidence:
        assert citation.quote in facts[int(citation.source_id)]
