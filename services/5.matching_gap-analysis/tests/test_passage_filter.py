import pytest
from app.services.jd_matcher import JdMatcher
from app.services.jd_matcher_v31 import JdMatcher as JdMatcherV31
from app.services.passage_filter import is_content
from tests.test_jd_matching import Encoder, documents

ICON_CALENDAR, ICON_PHONE, ICON_MAIL, ICON_BULLET = (chr(c) for c in (0xF073, 0xF095, 0xF0E0, 0xF0B7))
CONTACT = f'{ICON_CALENDAR} 01/01/2000 {ICON_PHONE} 0900000000 {ICON_MAIL} sample@example.invalid'


@pytest.mark.parametrize('line', [
    CONTACT,
    '01/01/2000 | 0900 000 000 | sample@example.invalid',
    'Email: sample@example.invalid',
    'Địa chỉ: Quận 1, TP. Hồ Chí Minh',
    'github.com/sample-user',
    'https://linkedin.com/in/sample',
    '+84 900 000 000',
    f'{ICON_BULLET} {ICON_BULLET}',
    '2022 - 2026',
    'SKILLS',
    'Experience',
    'Kỹ năng:',
    'KINH NGHIỆM LÀM VIỆC',
    'NGƯỜI THAM CHIẾU',
    'NGUYỄN MINH KHOA',
])
def test_contact_and_wordless_lines_are_not_evidence(line):
    assert not is_content(line)


@pytest.mark.parametrize('line', [
    'Python',
    'Java, Spring Boot, MySQL',
    f'{ICON_BULLET} Built REST APIs with Node.js',
    'Deployed the app to https://demo.example.invalid using Docker and AWS',
    '09/2022 - 06/2026: Software Engineering, University of Science',
    'Fixed bugs reported by QA in a web app',
    'GitHub Actions CI/CD for a Spring Boot service',
    'Website performance tuning with Lighthouse',
    'SQL',
    'HTML CSS',
    'REST API',
    'KỸ NĂNG: SQL cơ bản, Excel, Jira',
])
def test_content_lines_are_kept(line):
    assert is_content(line)


def test_contact_line_is_never_cited_even_with_top_similarity():
    # The contact line gets the best (synthetic) cosine, as E5 did in the reported case.
    cv, jd = documents(f'{CONTACT}\nWrote unit tests and fixed bugs reported by QA',
                       'software anomalies required', ['React'])
    for matcher in (JdMatcher(Encoder([[.95]])), JdMatcherV31(Encoder([[.95]]))):
        result = matcher.match(cv, jd).requirements[0]
        assert all('example.invalid' not in c.quote for c in result.evidence)


def test_parser_name_and_contact_values_exclude_identity_lines():
    cv, jd = documents('Nguyễn Văn Mẫu\nNguyễn Văn Mẫu - Backend Intern\nWrote unit tests with React Testing Library')
    cv.name, cv.contact = 'Nguyễn Văn Mẫu', {'phone': '0900', 'email': None}
    result = JdMatcher(Encoder()).match(cv, jd).requirements[0]
    assert [c.quote for c in result.evidence] == ['Wrote unit tests with React Testing Library']
    assert cv.identity() == ['Nguyễn Văn Mẫu', '0900']


def test_cv_with_only_contact_lines_has_no_evidence():
    cv, jd = documents(CONTACT)
    with pytest.raises(ValueError, match='CV_EVIDENCE_EMPTY'):
        JdMatcher(Encoder()).match(cv, jd)


def test_retrieval_only_quote_is_marked_related_not_verified():
    cv, jd = documents('Wrote unit tests and fixed bugs reported by QA', 'software anomalies required', ['React'])
    result = JdMatcher(Encoder([[.95]])).match(cv, jd).requirements[0]
    assert result.outcome == 'partial' and result.points == 0
    assert result.evidence_kind == 'related'
    assert result.model_dump(by_alias=True)['evidenceKind'] == 'related'


def test_rule_checked_quote_is_marked_verified():
    result = JdMatcher(Encoder()).match(*documents('Built ReactJS projects.')).requirements[0]
    assert result.outcome == 'met' and result.evidence_kind == 'verified'


def test_no_evidence_has_no_kind():
    cv, jd = documents('Worked in a team of 4 using Scrum', 'SQL', ['SQL'])
    result = JdMatcher(Encoder([[.10]])).match(cv, jd).requirements[0]
    assert result.outcome == 'not_evidenced' and result.evidence == [] and result.evidence_kind is None


def test_related_line_must_stand_out_when_margin_is_set():
    lines = 'Wrote unit tests and fixed bugs\nBuilt a landing page\nPlayed in a band\nOrganised a book club'
    cv, jd = documents(lines, 'software anomalies required', ['React'])
    crowded = [[.85, .84, .84, .83]]   # E5-like: everything close, nothing stands out
    standout = [[.88, .84, .83, .82]]  # first line beats the runner-up by .04
    assert JdMatcher(Encoder(crowded)).match(cv, jd).requirements[0].outcome == 'partial'  # margin off
    assert JdMatcher(Encoder(crowded), related_margin=.02).match(cv, jd).requirements[0].outcome == 'not_evidenced'
    result = JdMatcher(Encoder(standout), related_margin=.02).match(cv, jd).requirements[0]
    assert result.outcome == 'partial' and result.evidence_kind == 'related'
    assert result.evidence[0].quote == 'Wrote unit tests and fixed bugs'


def test_margin_never_blocks_rule_checked_evidence():
    cv, jd = documents('Built ReactJS projects.\nPlayed in a band\nOrganised a book club')
    result = JdMatcher(Encoder([[.80, .80, .80]]), related_margin=.02).match(cv, jd).requirements[0]
    assert result.outcome == 'met' and result.evidence_kind == 'verified'


def test_invalid_relative_settings_are_rejected():
    with pytest.raises(ValueError):
        JdMatcher(Encoder(), related_margin=1.5)
    with pytest.raises(ValueError):
        JdMatcher(Encoder(), related_min_z=-1)


def test_runtime_uses_calibrated_margin_by_default():
    from app.core.runtime_config import RuntimeSettings
    assert RuntimeSettings.model_fields['jd_related_margin'].default == .02
