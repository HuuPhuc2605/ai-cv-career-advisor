import importlib.util
from pathlib import Path

import pytest
from app.services.career_catalog import curated_document
from app.services.career_curation import Curation

RULES = {
    'version': 'test-curation',
    'techReason': 'not used in {family}',
    'families': {
        'software': {'careers': ['software developer'], 'tech': ['Java (computer programming)']},
        'data': {'careers': ['knowledge engineer', 'data analyst'], 'tech': ['SQL']},
    },
    'tech': ['Java (computer programming)', 'SQL', 'COBOL', 'SPARQL'],
    'drop': [{'id': 'semantic-web-query', 'reason': 'semantic web only', 'skills': ['SPARQL', 'RDF query'],
              'exceptCareers': ['knowledge engineer']},
             {'id': 'iot-only', 'reason': 'IoT roles only', 'skills': ['Internet of Things'], 'exceptFamilies': ['data']}],
    'careerDrop': {'software developer': [{'id': 'not-software-practice', 'reason': 'drawings', 'skills': ['technical drawings']}]},
    'careerKeep': {'knowledge engineer': ['SPARQL']},
}
NAMES = ['Java (computer programming)', 'COBOL', 'technical drawings', 'debug software', 'Internet of Things', 'SPARQL', 'RDF query', 'SQL']
SKILLS = {str(i): {'name': name} for i, name in enumerate(NAMES)}


def relations(*names, essential=()):
    ids = {s['name']: i for i, s in SKILLS.items()}
    return [{'skill_id': ids[n], 'relation_type': 'ESSENTIAL' if n in essential else 'OPTIONAL'} for n in names]


def kept_names(kept):
    return sorted(SKILLS[r['skill_id']]['name'] for r in kept)


def test_technology_outside_the_family_is_removed_with_its_reason():
    kept, removed = Curation(RULES).apply('software developer', relations('Java (computer programming)', 'COBOL', 'debug software'), SKILLS)
    assert kept_names(kept) == ['Java (computer programming)', 'debug software']
    assert [(r.skill, r.rule, r.reason) for r in removed] == [('COBOL', 'tech-not-in-family', 'not used in software')]


def test_career_specific_drop_applies_to_essential_links():
    kept, removed = Curation(RULES).apply('software developer', relations('technical drawings', 'debug software',
                                                                         essential=('technical drawings',)), SKILLS)
    assert kept_names(kept) == ['debug software']
    assert removed[0].relation_type == 'ESSENTIAL' and removed[0].rule == 'not-software-practice'


def test_exceptions_keep_links_where_they_are_realistic():
    curation = Curation(RULES)
    # careerKeep wins over both the global drop and the family technology list.
    assert kept_names(curation.apply('knowledge engineer', relations('SPARQL', 'RDF query'), SKILLS)[0]) == ['RDF query', 'SPARQL']
    assert kept_names(curation.apply('data analyst', relations('SPARQL', 'RDF query', 'SQL'), SKILLS)[0]) == ['SQL']
    assert kept_names(curation.apply('data analyst', relations('Internet of Things'), SKILLS)[0]) == ['Internet of Things']
    assert curation.apply('software developer', relations('Internet of Things'), SKILLS)[1][0].rule == 'iot-only'


def test_curated_document_notes_the_exclusions_and_keeps_essential_mandatory():
    career = {'title': 'software developer'}
    data, kept, removed = curated_document(career, relations('debug software', 'COBOL', 'Java (computer programming)',
                                                             essential=('debug software',)), SKILLS, Curation(RULES))
    assert [r['description'] for r in data['requirements']] == ['Java (computer programming)', 'debug software required']
    assert len(kept) == 2 and len(removed) == 1
    assert any('test-curation: 1 of 3 ESCO links excluded' in w for w in data['warnings'])


def test_nothing_removed_adds_no_note():
    data, _, removed = curated_document({'title': 'data analyst'}, relations('SQL'), SKILLS, Curation(RULES))
    assert removed == [] and len(data['warnings']) == 1


def test_check_rejects_typos_and_unmapped_careers():
    curation = Curation(RULES)
    curation.check(['software developer', 'knowledge engineer', 'data analyst'], NAMES)
    with pytest.raises(ValueError, match='careers without a family'):
        curation.check(['software developer', 'knowledge engineer', 'data analyst', 'web developer'], NAMES)
    with pytest.raises(ValueError, match="unknown skills in rules: \\['COBOL'\\]"):
        curation.check(['software developer', 'knowledge engineer', 'data analyst'], [n for n in NAMES if n != 'COBOL'])
    with pytest.raises(ValueError, match='Career has no curation family'):
        curation.apply('web developer', [], SKILLS)


def test_invalid_rules_are_rejected():
    duplicate = {**RULES, 'families': {**RULES['families'], 'other': {'careers': ['software developer'], 'tech': []}}}
    with pytest.raises(ValueError, match='two families'):
        Curation(duplicate)
    undeclared = {**RULES, 'families': {'software': {'careers': ['software developer'], 'tech': ['Rust']}}}
    with pytest.raises(ValueError, match='missing from the tech list'):
        Curation(undeclared)


def test_shipped_rules_load_and_every_family_technology_is_declared():
    curation = Curation.load()
    assert curation.version.startswith('it-vn-curation-')
    assert len(curation.family) == 83
    assert curation.reason('software developer', 'COBOL')[0] == 'tech-not-in-family'
    assert curation.reason('software developer', 'Java (computer programming)') is None
    assert curation.reason('data analyst', 'resource description framework query language')[0] == 'semantic-web-query'
    assert curation.reason('knowledge engineer', 'resource description framework query language') is None


class FakeStore:
    def __init__(self, tables):
        self.tables, self.calls = tables, []

    def rows(self, table, offset, limit, **_):
        return self.tables[table][int(offset):int(offset) + int(limit)]

    def rpc(self, name, **kwargs):
        self.calls.append((name, kwargs))
        if name == 'matcher_admin':
            return {'id': 'draft', 'edit_version': 1}
        return []


def load_sync():
    path = Path(__file__).resolve().parents[1] / 'scripts' / 'sync_career_catalog.py'
    spec = importlib.util.spec_from_file_location('sync_career_catalog', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_published_payload_pairs_each_requirement_with_its_kept_skill():
    sync = load_sync()
    store = FakeStore({
        'careers': [{'id': 'c1', 'title': 'software developer', 'esco_occupation_uri': 'http://esco/c1'},
                    {'id': 'c2', 'title': 'knowledge engineer'}, {'id': 'c3', 'title': 'data analyst'}],
        'skills': [{'id': i, 'name': s['name']} for i, s in SKILLS.items()],
        'career_skills': [{'career_id': 'c1', **r} for r in relations('technical drawings', 'COBOL', 'debug software',
                                                                     'Java (computer programming)', essential=('debug software',))],
        'matcher_catalog_versions': [],
    })
    sync.publish(store, 'reviewer', sync.plan(store, Curation(RULES))[1])
    payload = next(kw['p_args']['payload'] for name, kw in store.calls if kw.get('p_operation') == 'create')
    by_id = {r['skillId']: r for r in payload['requirements']}
    assert {SKILLS[i]['name']: (r['description'], r['relationType']) for i, r in by_id.items()} == {
        'Java (computer programming)': ('Java (computer programming)', 'OPTIONAL'),
        'debug software': ('debug software required', 'ESSENTIAL')}
