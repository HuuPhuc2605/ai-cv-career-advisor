import pytest

from app.schemas.jd_matching import Citation
from app.services.jd_matcher import JdMatcher as JdMatcherV3
from app.services.jd_matcher_v31 import JdMatcher as JdMatcherV31
from app.services.jd_matcher_v31 import StrictJdMatcher
from app.services.requirement_verifier_v31 import SCORE_VERSION, denied, verify_requirement
from test_jd_matching import Encoder, documents


@pytest.mark.parametrize('line,requirement,skills', [
    ('Built mobile screens.', 'Knowledge of GraphQL', ['GraphQL']),
    ('I have not worked with TypeScript yet.', 'TypeScript', ['TypeScript']),
    ('Built landing pages for 5 local businesses.', "Bachelor's degree in IT", ['IT']),
    ('No university degree.', "Bachelor's degree in IT", ['IT']),
    ('Dự định học Docker.', 'Docker', ['Docker']),
])
def test_strict_partial_rejects_unsubstantiated_citations(line, requirement, skills):
    cv, jd = documents(line, requirement, skills)
    item = StrictJdMatcher(Encoder([[.99]])).match(cv, jd).requirements[0]
    assert item.outcome == 'not_evidenced' and item.points == 0
    assert item.evidence == [] and item.evidence_kind is None
    assert item.gap != 'related_only'


@pytest.mark.parametrize('line,requirement,skills,gap', [
    ('1 year of Python', '3 years of Python', ['Python'], 'years_short'),
    ('Built APIs with Python', 'Python and Docker', ['Python', 'Docker'], 'missing_part'),
])
def test_strict_partial_keeps_concrete_evidence(line, requirement, skills, gap):
    cv, jd = documents(line, requirement, skills)
    item = StrictJdMatcher(Encoder([[.12]])).match(cv, jd).requirements[0]
    assert (item.outcome, item.gap, item.points) == ('partial', gap, 0)
    assert item.evidence[0].quote == line


def verify(description, lines, skills=()):
    return verify_requirement(description, list(skills), [Citation(sourceId='cv', quote=l) for l in lines])


@pytest.mark.parametrize('description,line,skills', [
    ('Có kiến thức Java và Spring Boot', 'Kỹ năng: Java, Spring Boot, MySQL', ['Java', 'Spring Boot']),
    ('Experience with TypeScript', 'Skills: JavaScript, TypeScript, React', ['TypeScript']),
    ('Kiểm thử API bằng Postman', '- Kiểm thử API bằng Postman.', ['Postman']),
    ('Có 2 năm kinh nghiệm Node.js', '2 years of Node.js experience at a startup (2023–2025).', ['Node.js']),
    ('Python for data analysis', 'Kỹ năng: Python (Pandas, NumPy), SQL', ['Python']),
])
def test_framing_words_no_longer_void_a_skill_check(description, line, skills):
    result = verify(description, [line], skills)
    assert result.met and result.basis == 'explicit'


def test_qualifiers_and_levels_stay_unverified():
    assert not verify('Experience deploying Docker to production', ['Used Docker locally'], ['Docker']).met
    assert not verify('Thành thạo Flutter', ['Có 1 năm kinh nghiệm Flutter'], ['Flutter']).met
    assert not verify('Có 2 năm kinh nghiệm Flutter', ['Có 1 năm kinh nghiệm Flutter'], ['Flutter']).met


def test_technology_implication_is_met_with_implied_basis():
    result = verify('Hands-on AWS or GCP', ['Home lab: provisioned EC2 instances with Terraform.'], ['AWS', 'GCP'])
    assert result.met and result.basis == 'implied'
    assert verify('Experience writing unit tests', ['Wrote component tests using Jest.']).met
    assert verify('Computer vision experience', ['Course project: object detection with YOLOv8.']).met


@pytest.mark.parametrize('description,line,met', [
    ('Tốt nghiệp đại học ngành CNTT', 'Tốt nghiệp cử nhân Công nghệ thông tin năm 2025.', True),
    ("Bachelor's degree in Computer Science or related field", 'Bachelor of Software Engineering (2025)', True),
    ('Sinh viên năm cuối hoặc mới tốt nghiệp ngành CNTT', 'Sinh viên năm cuối ngành Công nghệ thông tin.', True),
    ('Tốt nghiệp đại học ngành CNTT', 'Đang học năm 3 ngành Công nghệ thông tin.', False),
    ('Tốt nghiệp đại học ngành CNTT', 'Cao đẳng Công nghệ thông tin, tốt nghiệp 2023.', False),
    ("Bachelor's degree in Information Technology", 'Bachelor of Information Technology, expected 2026.', False),
    ('Tốt nghiệp đại học ngành CNTT', 'Tot nghiep cu nhan Cong nghe thong tin nam 2025.', True),
])
def test_degree_rules(description, line, met):
    result = verify(description, [line])
    assert result.met is met and result.evidence  # unmet degrees still cite the related line


def test_soft_skills_need_behaviour_for_every_concept():
    assert verify('Ability to present insights to stakeholders', ['Thuyết trình kết quả cho quản lý.']).met
    partial = verify('Kỹ năng giao tiếp và làm việc nhóm tốt', ['Làm việc nhóm 5 người theo Scrum.'])
    assert not partial.met and partial.evidence


def test_negation_and_intent_including_text_without_diacritics():
    assert denied('Khong co kinh nghiem voi Docker.') and not denied('Không gian làm việc mở')
    assert not verify('Sử dụng Docker', ['Khong co kinh nghiem voi Docker.'], ['Docker']).evidence
    intent = verify('Hiểu biết về Docker', ['Đang tìm hiểu Docker qua khóa học.'], ['Docker'])
    assert not intent.met and intent.evidence
    assert not verify('Hiểu biết về Docker', ['Dang tim hieu Docker qua khoa hoc.'], ['Docker']).met
    assert not verify('Mentoring', ['Chưa từng làm: Team leader; mentored juniors.']).met


def test_runtime_keeps_v3_and_candidate_reports_its_version():
    cv, jd = documents('Skills: TypeScript, React', 'Experience with TypeScript', ['TypeScript'])
    assert JdMatcherV3(Encoder()).match(cv, jd).score_version == 'condition-evidence-v3.0.3'
    result = JdMatcherV31(Encoder()).match(cv, jd)
    assert result.score_version == SCORE_VERSION and result.requirements[0].outcome == 'met'


def test_candidate_uses_threshold_tuned_on_pilot_only():
    assert JdMatcherV31(Encoder()).related_threshold == .87
    assert JdMatcherV3(Encoder()).related_threshold == .82  # runtime unchanged


@pytest.mark.parametrize('description,line,skills,gap,detail', [
    ('Biết React và Redux', 'Built a panel using React.', ['React', 'Redux'], 'missing_part', 'Redux'),
    ('Có 2 năm kinh nghiệm phát triển Flutter', 'Có 1 năm kinh nghiệm Flutter.', ['Flutter'], 'years_short',
     'CV nêu 1 năm, yêu cầu 2 năm'),
    ('Ít nhất 1 năm kinh nghiệm Java', 'Bảo trì module viết bằng Java.', ['Java'], 'years_short',
     'CV không nêu số năm, yêu cầu 1 năm'),
    ('Hiểu biết về Docker', 'Đang tìm hiểu Docker qua khóa học.', ['Docker'], 'in_progress', None),
    ('Tốt nghiệp đại học ngành CNTT', 'Cao đẳng Công nghệ thông tin (2023).', [], 'degree_mismatch',
     'bậc học thấp hơn yêu cầu'),
    ('Thành thạo SQL', 'SQL cơ bản', ['SQL'], 'level_unverifiable', None),
    ('Tối ưu truy vấn SQL', 'Viết truy vấn SQL', ['SQL'], 'condition_unverifiable', 'điều kiện thêm: tối ưu'),
    ('Kỹ năng giao tiếp và làm việc nhóm', 'Làm việc nhóm 5 người.', [], 'missing_part', 'giao tiếp'),
    ('Knowledge of GraphQL', 'Built React apps.', ['GraphQL'], 'not_found', None),
])
def test_gap_explains_what_is_missing(description, line, skills, gap, detail):
    result = verify(description, [line], skills)
    assert not result.met and (result.gap, result.gap_detail) == (gap, detail)


def test_matcher_exposes_gap_and_inference_only_in_candidate():
    cv, jd = documents('Provisioned EC2 instances.', 'Hands-on AWS or GCP', ['AWS', 'GCP'])
    met = JdMatcherV31(Encoder()).match(cv, jd).requirements[0]
    assert (met.outcome, met.basis, met.basis_detail, met.gap) == ('met', 'implied', 'ec2 ⇒ AWS', None)
    cv, jd = documents('Built mobile screens.', 'Knowledge of GraphQL', ['GraphQL'])
    related = JdMatcherV31(Encoder([[.95]])).match(cv, jd).requirements[0]  # cosine-only partial
    assert (related.outcome, related.gap) == ('partial', 'related_only')
    dumped = JdMatcherV3(Encoder([[.95]])).match(cv, jd).model_dump(mode='json', by_alias=True)['requirements'][0]
    assert dumped['gap'] is None and dumped['basisDetail'] is None  # v3 output: new keys stay null
