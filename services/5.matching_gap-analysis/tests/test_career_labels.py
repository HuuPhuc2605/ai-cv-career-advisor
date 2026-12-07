import pytest
from app.schemas.jd_matching import Document
from app.services.career_catalog import career_document
from app.services.career_curation import Labels
from app.services.jd_matcher import JdMatcher
from app.services.jd_matcher_v31 import JdMatcher as JdMatcherV31
from app.services.text_rules import contained_terms, named_terms
from tests.test_jd_matching import Encoder


def test_named_terms_drop_a_skill_named_only_inside_a_longer_one():
    skills = ['CSS', 'LESS CSS', 'Less.js', 'JavaScript', 'SQL', 'SQL Server', 'AWS', 'AWS CLI']
    assert named_terms('Less.js or LESS CSS', skills) == ['less css', 'less.javascript']
    assert named_terms('SQL Server', skills) == ['sql server']
    assert named_terms('AWS or AWS CLI', skills) == ['aws', 'aws cli']  # AWS also stands alone
    assert contained_terms('Less.js or LESS CSS', skills) == ['css', 'less css', 'less.javascript', 'javascript']


def jd(*labels):
    lines = [' or '.join(terms) for terms in labels]
    return Document(documentType='jd', skills=[t for terms in labels for t in terms],
                    sourceSegments=[{'sourceId': 'j', 'text': '\n'.join(lines)}],
                    requirements=[{'description': l, 'evidence': [{'sourceId': 'j', 'quote': l}]} for l in lines])


def cv(text):
    return Document(documentType='cv', sourceSegments=[{'sourceId': 'c', 'text': text}])


def test_nested_skill_no_longer_meets_a_different_label():
    document = jd(['Less.js', 'LESS CSS'], ['CSS', 'Tailwind'], ['Terraform', 'AWS CLI'], ['AWS'])
    result = JdMatcher(Encoder()).match(cv('Skills: HTML, CSS, JavaScript\nAWS Certified Cloud Practitioner'), document)
    assert [r.outcome == 'met' for r in result.requirements] == [False, True, False, True]
    assert result.score_version == 'condition-evidence-v3.0.3'
    # The frozen v3.1 candidate keeps its benchmarked rule.
    assert JdMatcherV31.terms_of is not JdMatcher.terms_of


def test_any_listed_alternative_meets_a_label():
    document = jd(['Git', 'GitHub', 'GitLab', 'SVN'])
    result = JdMatcher(Encoder()).match(cv('Set up GitLab pipelines'), document)
    assert result.requirements[0].outcome == 'met'
    assert result.requirements[0].evidence[0].quote == 'Set up GitLab pipelines'


def test_every_shipped_label_is_verifiable_from_each_alternative():
    from app.schemas.jd_matching import Citation
    from app.services.requirement_verifier import verify_requirement
    from app.services.text_rules import category
    labels = Labels.load()
    assert labels.version.startswith('it-vn-labels-')
    for name, terms in labels.labels.items():
        for suffix in ('', ' required'):
            description = ' or '.join(terms) + suffix
            assert category(description) == 'skills', name
            for term in terms:
                # A CV line naming any one alternative verifies the label (OPTIONAL or ESSENTIAL).
                decision = verify_requirement(description, terms, [Citation(sourceId='c', quote=f'Used {term} daily')], 'skills')
                assert decision.met, (name, term)


@pytest.mark.parametrize('bad', [['Java and Spring'], ['2 years Python'], ['senior Java'], ['phân tích yêu cầu'],
                                 ['Python or Java'], ['Python', 'python']])
def test_labels_that_would_change_verifier_semantics_are_rejected(bad):
    with pytest.raises(ValueError):
        Labels({'version': 't', 'labels': {'x': bad}})


def test_catalog_document_uses_labels_and_keeps_the_esco_name_in_the_source():
    skills = {'1': {'name': 'debug software'}, '2': {'name': 'think abstractly'}}
    relations = [{'skill_id': '1', 'relation_type': 'ESSENTIAL'}, {'skill_id': '2', 'relation_type': 'OPTIONAL'}]
    labels = Labels({'version': 't', 'labels': {'debug software': ['debugging', 'bug fixing']}})
    data = career_document({'title': 'x'}, relations, skills, labels=labels)
    assert [r['description'] for r in data['requirements']] == ['debugging or bug fixing required', 'think abstractly']
    assert 'debugging or bug fixing required [ESCO: debug software]' in data['sourceSegments'][0]['text']
    assert data['skills'] == ['debugging', 'bug fixing', 'think abstractly']
    result = JdMatcher(Encoder()).match(cv('Fixed crashes; bug fixing for the mobile app'), Document.model_validate(data))
    assert result.requirements[0].outcome == 'met' and result.requirements[0].mandatory


def test_unknown_label_keys_are_reported():
    with pytest.raises(ValueError, match='unknown skills'):
        Labels({'version': 't', 'labels': {'debug sofware': ['debugging']}}).check(['debug software'])

