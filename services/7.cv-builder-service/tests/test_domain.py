import pytest
from app.domain import (_source_project_entries, _structured_profile, compare,
                        hydrate_legacy_draft, initial_sections, normalize_project_sections,
                        prepare, validate_sections)


def test_structured_profile_preserves_cv_fields_for_builder():
    profile = _structured_profile({'data': {
        'name': 'Nguyễn An', 'targetRole': 'Backend Intern', 'language': 'en',
        'contact': {'email': 'an@example.invalid'},
        'education': [{'school': 'Đại học Công nghệ', 'degree': 'Kỹ thuật phần mềm', 'year': 2026}],
        'experience': [{'company': 'Acme', 'role': 'Developer', 'years': 1.5,
                        'description': 'Xây API', 'achievements': ['Tối ưu truy vấn']}],
        'projects': [{'name': 'CVision', 'description': 'Ứng dụng CV', 'technologies': ['Python']}],
        'achievements': ['Hackathon finalist'],
        'skills': ['Python', 'FastAPI'],
    }})
    assert profile['name'] == 'Nguyễn An'
    assert profile['targetRole'] == 'Backend Intern'
    assert profile['contact']['email'] == 'an@example.invalid'
    assert 'Đại học Công nghệ' in profile['education']
    assert 'Tối ưu truy vấn' in profile['experience']
    assert profile['achievements'] == 'Hackathon finalist'
    assert 'FastAPI' in {skill['name'] for skill in profile['skills']}
    assert profile['language'] == 'en'


def test_structured_profile_recovers_legacy_nested_header_from_original_cv():
    profile = _structured_profile({'data': {
        'personalInfo': {'full_name': 'LE HUU PHUC'},
        'basics': {'headline': 'Backend Developer'},
        'sourceSegments': [{'sourceId': 'page-1',
                            'text': 'LE HUU PHUC\nBACKEND DEVELOPER | SOFTWARE ENGINEER INTERN\n'
                                    'Email: phuc@example.invalid'}],
    }})
    assert profile['name'] == 'LE HUU PHUC'
    assert profile['targetRole'] == 'Backend Developer'


def test_structured_profile_does_not_use_structured_name_as_target_role():
    profile = _structured_profile({'data': {
        'name': 'LE HUU PHUC',
        'sourceSegments': [{'sourceId': 'page-1', 'text': 'LE HUU PHUC\nSoftware Engineer'}],
    }})
    assert profile['name'] == 'LE HUU PHUC'
    assert profile['targetRole'] == 'Software Engineer'


def test_structured_profile_recovers_legacy_contact_and_summary_from_source_text():
    profile = _structured_profile({'data': {
        'name': 'LE HUU PHUC', 'targetRole': 'Backend Developer',
        'sourceSegments': [{'sourceId': 'page-1', 'text': (
            'LE HUU PHUC\nBackend Developer\n'
            'Phone: 0901 234 567\nEmail: phuc@example.com\n'
            'Địa chỉ: TP. Hồ Chí Minh\nGitHub: https://github.com/phuc\n'
            'TÓM TẮT BẢN THÂN\nBackend developer focused on APIs.\n'
            'KINH NGHIỆM\nDeveloper at Acme')}],
    }})
    assert profile['contact']['phone'] == '0901 234 567'
    assert profile['contact']['email'] == 'phuc@example.com'
    assert profile['contact']['address'] == 'TP. Hồ Chí Minh'
    assert profile['contact']['github'] == 'https://github.com/phuc'
    assert profile['summary'] == 'Backend developer focused on APIs.'


def test_structured_profile_recovers_all_merge_fields_from_legacy_pdf_layout():
    text = (
        'LÊ HỮU PHÚC\nBACKEND DEVELOPER | SOFTWARE ENGINEER INTERN\n'
        'TÓM TẮT BẢN THÂN\nLIÊN HỆ\nĐiện thoại:\n0901 498 500\n'
        'Email:\nphuc@example.com\nGitHub:\nhttps://github.com/project-owner/repo\n'
        'HuuPhuc2605 (Lê Hữu Phúc)\n'
        'Hóc Môn, TP. Hồ Chí Minh\nCó kinh nghiệm phát triển API và hệ thống phân tán.\n'
        'HỌC VẤN\nTrường Đại học Công nghệ · Kỹ thuật Phần mềm – 2022 – Nay | GPA: 7.0\n'
        'DỰ ÁN NỔI BẬT\nProject One\nXây dựng API.\nProject Two\nXây dựng ứng dụng chat.\n'
        'KINH NGHIỆM\nKỸ NĂNG\nJava JavaScript\nSpring Boot Node.js\n')
    cv = {'data': {'sourceSegments': [{'sourceId': 'page-1', 'text': text}]}}
    profile = _structured_profile(cv)
    assert profile['name'] == 'LÊ HỮU PHÚC'
    assert profile['targetRole'] == 'BACKEND DEVELOPER | SOFTWARE ENGINEER INTERN'
    assert profile['contact']['address'] == 'Hóc Môn, TP. Hồ Chí Minh'
    assert profile['contact']['github'] == 'https://github.com/HuuPhuc2605'
    assert 'Có kinh nghiệm phát triển API' in profile['summary']
    assert '0901 498 500' not in profile['summary']
    assert 'HuuPhuc2605' not in profile['summary']
    assert 'GPA: 7.0' in profile['education']
    assert 'Project One' in profile['projects'] and 'Project Two' in profile['projects']
    assert {'Java', 'JavaScript', 'Spring Boot', 'Node.js'} <= {item['name'] for item in profile['skills']}
    assert {item['name'] for item in profile['skills'] if item['category'] == 'programming_language'} >= {'Java', 'JavaScript'}


def test_structured_profile_reads_nested_extracted_data_and_keeps_all_projects_languages():
    cv = {'data': {'extractedData': {
        'name': 'An', 'targetRole': 'Backend Intern',
        'education': [{'school': 'University', 'degree': 'Computer Science', 'period': '2022 - now', 'gpa': '3.5'}],
        'projects': [{'name': 'One'}, {'name': 'Two'}],
        'languages': [{'language': 'English', 'proficiency': 'B2'}, {'language': 'Vietnamese'}],
        'skills': ['Python', 'FastAPI'],
    }}}
    profile = _structured_profile(cv)
    assert '2022 - now' in profile['education'] and '3.5' in profile['education']
    assert 'One' in profile['projects'] and 'Two' in profile['projects']
    assert 'English · B2' in profile['languages'] and 'Vietnamese' in profile['languages']
    assert {item['name'] for item in profile['skills']} >= {'Python', 'FastAPI'}


def test_profile_cleanup_folds_pdf_lines_and_deduplicates_skill_aliases():
    profile = _structured_profile({'data': {
        'summary': 'Sinh viên phát triển Backend\nDeveloper và hệ thống phân tán.',
        'skills': ['ExpressJS', 'express', 'JavaScript'],
    }})
    assert profile['summary'] == 'Sinh viên phát triển Backend Developer và hệ thống phân tán.'
    assert [item['name'] for item in profile['skills']].count('ExpressJS') == 1


def test_original_cv_layout_recovers_github_and_exactly_two_project_blocks():
    text = (
        '⊞ HuuPhuc2605 (Lê Hữu Phúc)\n◎ Hóc Môn, TP. Hồ Chí Minh\n'
        'TÓM T ẮT B ẢN THÂN\nSinh viên Backend Developer.\n'
        'HỌC V ẤN\nTrường Đại học Công Nghiệp TP. Hồ Chí Minh (IUH)\n'
        'DỰ ÁN N ỔI B ẬT\nService-Based E-Commerce System\n'
        'Spring Boot · Node.js · React · MySQL · Redis · Docker · AWS · Gemini API\n'
        'Thiết kế hệ thống Service-Based Architecture: API Gateway, Auth Service, Product\n'
        'Service, Order Service, Chat Service, AI Service.\n'
        'Link Github: https://github.com/Tisjn/service-base-ecommerce-system\n'
        'Real-Time Chat Service\nNode.js · Socket.IO · Redis · JWT\n'
        'Xây dựng hệ thống chat thời gian thực cho Web và Mobile.\n'
        'Link Github: https://github.com/lechung2k5/ZaloForEducation\n'
        'KINH NGHI ỆM\nTài xế Grab\n')
    cv = {'data': {'sourceSegments': [{'sourceId': 'page-1', 'text': text}]}}
    profile = _structured_profile(cv)
    projects = _source_project_entries(cv)
    assert profile['contact']['github'] == 'https://github.com/HuuPhuc2605'
    assert len(projects) == 2
    assert projects[0].startswith('Service-Based E-Commerce System\n')
    assert '• Thiết kế hệ thống Service-Based Architecture: API Gateway, Auth Service, Product Service' in projects[0]
    assert projects[1].startswith('Real-Time Chat Service\n')


def _two_column_project_cv():
    # pdfplumber interleaves the sidebar and main column on the same row.
    # All names and links here are synthetic; the shape matches the failing PDF.
    text = (
        'Synthetic Candidate\nBackend Engineer\nDỰ ÁN NỔI BẬT\n'
        'JWT Socket.IO Service-Based E-Commerce System\n'
        'FRONTEND Spring Boot · Node.js · React · MySQL · Redis\n'
        'ReactJS React Native • Thiết kế API Gateway và Auth Service.\n'
        'TailwindCSS\nCƠ SỞ DỮ LIỆU\nMySQL MongoDB\n'
        '• Tích hợp Redis cho Session và Cache.\nRedis DynamoDB\n'
        'CLOUD & DEVOPS\nLink Github: https://github.com/example/ecommerce\n'
        'Docker AWS Real-Time Chat Service\nGit/GitHub\n'
        'Node.js · Socket.IO · Redis · JWT\n'
        '• Xây dựng hệ thống chat thời gian thực.\nKIẾN TRÚC PHẦN MỀM\n'
        'Layered Event-Driven\n• Xác thực người dùng bằng JWT.\n'
        'Service-Based Link Github: https://github.com/example/chat\n'
        'Space-Based KINH NGHIỆM\n')
    return {'data': {'sourceSegments': [{'sourceId': 'page-1', 'text': text}]}}


def test_two_column_pdf_sidebar_does_not_create_extra_projects():
    cv = _two_column_project_cv()
    entries = _source_project_entries(cv)
    assert len(entries) == 2
    assert entries[0].startswith('Service-Based E-Commerce System\nSpring Boot')
    assert entries[1].startswith('Real-Time Chat Service\nNode.js')
    assert 'CƠ SỞ DỮ LIỆU' not in '\n'.join(entries)
    assert 'CLOUD & DEVOPS' not in '\n'.join(entries)
    assert 'KIẾN TRÚC PHẦN MỀM' not in '\n'.join(entries)
    assert [section['id'] for section in initial_sections(cv)
            if section['id'].startswith('profile-project-')] == [
                'profile-project-0', 'profile-project-1']


def test_hydration_repairs_legacy_project_fragments_even_with_complete_profile():
    cv = _two_column_project_cv()
    fragments = ['JWT Socket.IO Service-Based E-Commerce System', 'CƠ SỞ DỮ LIỆU',
                 'Redis DynamoDB', 'CLOUD & DEVOPS', 'Git/GitHub',
                 'KIẾN TRÚC PHẦN MỀM', 'Layered Event-Driven']
    sections = [{'id': f'profile-project-{index}', 'title': 'Dự án nổi bật',
                 'content': fragment, 'citations': ['user:projects']}
                for index, fragment in enumerate(fragments)]
    draft = {'cv': cv, 'profile': {'name': 'Synthetic Candidate',
             'targetRole': 'Backend Engineer', 'projects': '\n'.join(fragments)},
             'sections': sections}
    hydrated, changed = hydrate_legacy_draft(draft)
    assert changed
    assert [section['id'] for section in hydrated['sections']
            if section['id'].startswith('profile-project-')] == [
                'profile-project-0', 'profile-project-1']
    assert hydrated['profile']['projects'] == '\n'.join(_source_project_entries(cv))
    # A user edit must never be silently replaced with the source extraction.
    draft['profile']['projects'] += '\nMy own additional project'
    edited, _ = hydrate_legacy_draft(draft)
    assert 'My own additional project' in edited['profile']['projects']


def test_normalize_project_sections_removes_model_fragments_but_keeps_github_projects():
    source = [
        {'id': 'profile-project-0', 'title': 'Dự án nổi bật', 'content': 'Project One\nAPI',
         'citations': ['user:projects']},
        {'id': 'profile-project-1', 'title': 'Dự án nổi bật', 'content': 'Project Two\nChat',
         'citations': ['user:projects']},
    ]
    generated = [
        {'id': 'summary', 'title': 'Giới thiệu', 'content': 'Summary', 'citations': ['user:summary']},
        {'id': 'model-project-1', 'title': 'Dự án nổi bật', 'content': 'CƠ SỞ DỮ LIỆU',
         'citations': ['cv:page-1']},
        {'id': 'repo-project-1', 'title': 'Dự án nổi bật', 'content': 'repo/name\nREADME',
         'citations': ['github:fact-1']},
    ]
    normalized = normalize_project_sections(generated, source)
    assert [item['id'] for item in normalized] == ['summary', 'profile-project-0',
                                                    'profile-project-1', 'repo-project-1']


def test_initial_sections_split_structured_cv_and_localize_titles():
    cv = {'data': {'language': 'English', 'summary': 'Backend developer',
                   'experience': [{'role': 'Developer', 'company': 'Acme', 'description': 'Built APIs'}],
                   'education': [{'school': 'University'}],
                   'projects': [{'name': 'Portal', 'description': 'A web app'}],
                   'skills': ['Python']}}
    sections = initial_sections(cv)
    assert [section['title'] for section in sections] == ['Introduction', 'Work experience', 'Education', 'Featured projects', 'Skills']
    assert sections[1]['citations'] == ['user:experience']


def test_initial_sections_keeps_structured_fields_without_duplicate_raw_cv():
    cv = {'data': {
        'name': 'An', 'targetRole': 'Engineer', 'language': 'vi',
        'summary': 'Backend developer',
        'achievements': ['Hackathon finalist'],
        'languages': [{'language': 'English', 'proficiency': 'B2'}],
        'sourceSegments': [{'sourceId': 'page-1', 'text': 'CV nguyên bản\nEnglish B2'}],
    }}
    profile = _structured_profile(cv)
    assert profile['summary'] == 'Backend developer'
    assert profile['achievements'] == 'Hackathon finalist'
    assert profile['languages'] == 'English · B2'
    sections = initial_sections(cv)
    assert {section['id'] for section in sections} >= {
        'profile-summary', 'profile-achievements', 'profile-languages'}
    assert not any(section['id'].startswith('original-') for section in sections)


def test_initial_sections_falls_back_to_raw_cv_when_no_structured_fields_exist():
    sections = initial_sections({'data': {
        'sourceSegments': [{'sourceId': 'page-1', 'text': 'Custom CV section'}],
    }})
    assert [section['id'] for section in sections] == ['original-0']
    assert sections[0]['citations'] == ['cv:page-1']


def test_hydrate_legacy_draft_fills_blank_profile_and_marks_it_for_save():
    draft = {'profile': {}, 'sections': [], 'cv': {'data': {
        'name': 'LE HUU PHUC', 'targetRole': 'Backend Developer',
        'education': [{'school': 'University'}],
        'sourceSegments': [{'sourceId': 's1', 'text': 'LE HUU PHUC\nBackend Developer'}],
    }}}
    hydrated, changed = hydrate_legacy_draft(draft)
    assert changed is True
    assert hydrated['profile']['name'] == 'LE HUU PHUC'
    assert hydrated['profile']['targetRole'] == 'Backend Developer'
    assert any(section['id'] == 'profile-education' for section in hydrated['sections'])
    assert hydrated['profile_hydrated'] is True


def test_hydrate_legacy_draft_cleans_summary_and_restores_missing_project_section():
    source_text = (
        'LÊ HỮU PHÚC\nBACKEND DEVELOPER\nTÓM TẮT BẢN THÂN\n'
        'Điện thoại: 0901 498 500\nSinh viên phát triển API.\n'
        'DỰ ÁN NỔI BẬT\nProject One\nXây dựng API.\nProject Two\nXây dựng chat.\n'
        'KINH NGHIỆM\n')
    cv = {'data': {'sourceSegments': [{'sourceId': 's1', 'text': source_text}]}}
    draft = {'profile': {'name': 'LÊ HỮU PHÚC', 'targetRole': 'BACKEND DEVELOPER',
                         'summary': 'Sinh viên phát triển API.\n☎ 0901 498 500\n',
                         'projects': 'Project One\nXây dựng API.', 'language': 'vi'},
             'sections': [{'id': 'profile-summary', 'title': 'Giới thiệu bản thân',
                           'content': 'Sinh viên phát triển API.\n☎ 0901 498 500',
                           'citations': ['user:summary']},
                          {'id': 'profile-projects', 'title': 'Dự án nổi bật',
                           'content': 'Project One\nXây dựng API.', 'citations': ['user:projects']}],
             'cv': cv}
    hydrated, changed = hydrate_legacy_draft(draft)
    assert changed is True
    assert '0901 498 500' not in hydrated['profile']['summary']
    project_ids = {section['id'] for section in hydrated['sections'] if section['id'].startswith('profile-project-')}
    assert project_ids == {'profile-project-0', 'profile-project-1'}


def test_hydrate_legacy_draft_restores_missing_github_contact():
    source_text = (
        'LÊ HỮU PHÚC\nBACKEND DEVELOPER\nGitHub: https://github.com/HuuPhuc2605\n'
        'TÓM TẮT BẢN THÂN\nBackend developer.\nKINH NGHIỆM\n')
    cv = {'data': {'sourceSegments': [{'sourceId': 's1', 'text': source_text}]}}
    draft = {'profile': {'name': 'LÊ HỮU PHÚC', 'targetRole': 'BACKEND DEVELOPER',
                         'contact': {'phone': '', 'email': '', 'address': '', 'github': '',
                                     'linkedin': '', 'website': '', 'other': ''}},
             'sections': [], 'cv': cv}
    hydrated, changed = hydrate_legacy_draft(draft)
    assert changed is True
    assert hydrated['profile']['contact']['github'] == 'https://github.com/HuuPhuc2605'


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


def test_owner_cv_project_numbers_can_differ_from_legacy_profile_summary():
    draft = {'version': 1, 'source': {'repos': []}, 'cv': None,
             'profile': {'name': 'Synthetic', 'targetRole': 'Intern',
                         'projects': 'Two source projects'},
             'selections': [], 'sections': []}
    payload = prepare(draft, 'fixture-model')
    section = {'id': 'profile-project-1', 'title': 'Featured project',
               'content': 'Implemented 2 services in a team of 5.',
               'citations': ['user:projects']}

    assert validate_sections([section], payload, allow_owner_project_text=True)
    with pytest.raises(ValueError, match='Unsupported numeric claim'):
        validate_sections([section], payload)


def test_owner_project_exception_does_not_relax_generated_numeric_claims():
    draft = {'version': 1, 'source': {'repos': []}, 'cv': None,
             'profile': {'name': 'Synthetic', 'targetRole': 'Intern',
                         'projects': 'Two source projects'},
             'selections': [], 'sections': []}
    payload = prepare(draft, 'fixture-model')
    generated = {'id': 'generated-project', 'title': 'Featured project',
                 'content': 'Improved throughput by 99%.',
                 'citations': ['user:projects']}

    with pytest.raises(ValueError, match='Unsupported numeric claim'):
        validate_sections([generated], payload, allow_owner_project_text=True)


def test_legacy_source_citation_alias_is_resolved_only_against_current_cv():
    draft = {'version': 1, 'source': {'repos': []},
             'cv': {'data': {'sourceSegments': [{'sourceId': 'page-1', 'text': 'Education 2026'}]}},
             'profile': {'name': 'Synthetic', 'targetRole': 'Intern'},
             'selections': [], 'sections': []}
    payload = prepare(draft, 'fixture-model')
    sections = [{'id': 'legacy', 'title': 'Education', 'content': 'Education 2026',
                 'citations': ['source:page-1']}]
    assert validate_sections(sections, payload)[0]['citations'] == ['cv:page-1']

    with pytest.raises(ValueError, match='Unknown citation'):
        validate_sections([{'id': 'legacy', 'title': 'Education', 'content': 'Education',
                            'citations': ['source:missing']}], payload)


def test_user_custom_section_is_valid_without_being_sent_to_provider():
    draft = {'version': 1, 'source': {'repos': []}, 'cv': None,
             'profile': {'name': 'Synthetic', 'targetRole': 'Intern'},
             'selections': [], 'sections': []}
    payload = prepare(draft, 'fixture-model')
    assert validate_sections([{'id': 'user-custom-1', 'title': 'Ghi chú',
                               'content': 'Hoàn thành 3 bài tập cá nhân.',
                               'citations': ['user:custom']}], payload)
