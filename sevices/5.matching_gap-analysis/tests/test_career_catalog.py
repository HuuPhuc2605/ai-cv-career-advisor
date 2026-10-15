from app.services.career_catalog import career_document
from app.schemas.jd_matching import Document
from app.services.jd_matcher import JdMatcher
from test_jd_matching import Encoder


def test_catalog_preserves_all_relations_and_essential_mandatory():
    skills = {str(i): {'name': f'Technology{i}'} for i in range(116)}
    relations = [{'skill_id': str(i), 'relation_type': 'ESSENTIAL' if i == 0 else 'OPTIONAL'} for i in range(116)]
    data = career_document({}, relations, skills)
    assert len(data['requirements']) == 116
    cv = Document(documentType='cv', sourceSegments=[{'sourceId': 'blank', 'text': ''}, {'sourceId': 'cv', 'text': 'Used Technology0'}])
    result = JdMatcher(Encoder()).match(cv, Document.model_validate(data))
    required = next(r for r in result.requirements if r.description == 'Technology0 required')
    assert required.mandatory
    assert not any(r.mandatory for r in result.requirements if r is not required)
