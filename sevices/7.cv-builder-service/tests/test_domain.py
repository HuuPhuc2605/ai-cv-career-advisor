import pytest
from app.domain import compare, prepare, validate_sections


def test_confirmed_contribution_required_and_full_cv_is_preserved():
    source = {'repos': [{'repositoryId': 1, 'sha': 'a'*40, 'state': 'COMPLETED', 'scope': {'limited': False},
        'findings': [{'id': 'a', 'skill': 'typescript', 'level': 'implementation'},
                     {'id': 'b', 'skill': 'redis', 'level': 'technology'}]}]}
    cv = {'data': {'sourceSegments': [{'sourceId': 's1', 'text': 'TypeScript developer. Giải thưởng học thuật.'}]}}
    rows = compare(source, cv)
    assert rows[0]['coverage'] == 'present'
    assert compare(source, None)[0]['coverage'] == 'not_applicable'
    draft = {'id': 'draft', 'version': 1, 'source': source, 'cv': cv,
        'profile': {'name': 'An', 'contact': 'an@example.invalid', 'targetRole': 'Backend', 'education': 'Đại học', 'language': 'vi', 'projects': ''},
        'selections': [{'id': 'a', 'role': 'partial'}, {'id': 'b', 'role': 'mine'}], 'sections': []}
    payload = prepare(draft, 'test-model')
    assert len(payload['facts']) == 2
    assert payload['facts'][1]['level']=='technology'
    assert payload['facts'][1]['verification']=='user_confirmed'
    assert payload['facts'][1]['implementationVerified'] is False
    assert payload['cv'][0]['text'].endswith('Giải thưởng học thuật.')
    assert 'repositoryId' not in str(payload) and 'sha' not in str(payload)
    assert validate_sections([{'id': 's', 'title': 'Skills', 'content': 'Redis', 'citations': ['github:b']}], payload)
    for role in ('unsure','notmine'):
        draft['selections'][1]['role']=role
        assert len(prepare(draft,'test-model')['facts'])==1
    with pytest.raises(ValueError):
        validate_sections([{'id': 's', 'title': 'Results', 'content': 'Improved 99%', 'citations': ['github:a']}], payload)


def test_java_spring_junit_selection_keeps_every_confirmed_skill_and_evidence_level():
    findings=[{'id':'java','skill':'java','level':'implementation'},
              {'id':'spring','skill':'spring','level':'technology'},
              {'id':'junit','skill':'junit','level':'technology'}]
    draft={'version':2,'source':{'repos':[{'repositoryId':1,'sha':'a'*40,'findings':findings}]},'cv':None,
           'profile':{'name':'Synthetic','contact':'test@example.invalid','targetRole':'Java Intern','education':'Synthetic University'},
           'selections':[{'id':f['id'],'role':'mine'} for f in findings], 'sections':[]}
    payload=prepare(draft,'fixture-model')
    assert [f['skill'] for f in payload['facts']]==['java','spring','junit']
    assert [f['implementationVerified'] for f in payload['facts']]==[True,False,False]
    assert [f['level'] for f in payload['facts']]==['implementation','technology','technology']


def test_optional_contact_and_categorized_skills_are_validated_against_selected_evidence():
    finding={'id':'python','skill':'python','level':'implementation'}
    draft={'version':1,'source':{'repos':[{'repositoryId':1,'sha':'b'*40,'findings':[finding]}]},'cv':None,
           'profile':{'name':'Synthetic','contact':{},'targetRole':'Intern','language':'vi',
                      'skills':[{'name':'python','category':'programming_language','source':'github',
                                 'evidenceId':'python','evidenceLevel':'implementation','activityMonths':4}]},
           'selections':[{'id':'python','role':'mine'}],'sections':[{'id':'repo-project-1','title':'Project',
                'content':'private/repo-2025 https://github.com/private/repo-2025',
                'citations':['github:python']}]}
    payload=prepare(draft,'fixture-model')
    assert payload['profile']['contact']=={'phone':'','email':'','address':'','github':'','linkedin':'','website':'','other':''}
    assert payload['profile']['skills'][0]['activityMonths']==4
    assert payload['currentSections']==[]
    assert validate_sections([{'id':'repo-project-1','title':'Dự án GitHub',
        'content':'github.com/example/project-2025','citations':['github:python']}],payload,allow_owner_project_text=True)
    draft['selections'][0]['role']='unsure'
    with pytest.raises(ValueError):
        prepare(draft,'fixture-model')
