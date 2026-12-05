import os
from io import BytesIO
from pathlib import Path
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from app.pdf import render
from app.pdf_icons import section_kind
import pytest


def test_vietnamese_pdf_wraps_pages_and_never_loads_html(monkeypatch):
    monkeypatch.delenv('CV_BUILDER_FONT', raising=False)
    value = {'profile': {'name': 'Nguyễn Văn An', 'contact': 'an@example.invalid', 'targetRole': 'Lập trình viên'},
        'sections': [{'title': 'Dự án', 'content': 'Kiểm thử tiếng Việt và đóng góp phát triển.\n' * 130},
            {'title': 'Dữ liệu', 'content': '<img src="http://127.0.0.1/private"/> & <script>alert(1)</script>'}]}
    raw = render(value)
    pdf = PdfReader(BytesIO(raw))
    text = '\n'.join(p.extract_text() for p in pdf.pages)
    assert len(pdf.pages) >= 3
    assert 'Nguyễn Văn An' in text and text.count('Kiểm thử tiếng Việt') == 130
    assert '<img src=' in text and '<script>' in text


def test_infographic_pdf_renders_optional_contact_skill_groups_and_project_link():
    value={'profile':{'name':'Nguyen An','contact':{'email':'','github':'https://github.com/example'},
        'targetRole':'Software Intern','languages':'English: B2',
        'skills':[{'name':'Python','category':'programming_language','source':'github','activityMonths':4},
                  {'name':'FastAPI','category':'framework_technology','source':'user'}]},
        'sections':[{'title':'Du an GitHub','content':'example/project · https://github.com/example/project',
                     'citations':['github:evidence']}]}
    text='\n'.join(page.extract_text() for page in PdfReader(BytesIO(render(value))).pages)
    assert 'Nguyen An' in text and 'Python' in text and 'FastAPI' in text
    assert 'example/project' in text and 'B2' in text and '4 tháng' in text
    assert 'employment' not in text


@pytest.mark.parametrize('title,identifier,kind', [
    ('Giới thiệu bản thân', 'summary', 'profile'),
    ('Kinh nghiệm làm việc', 'experience', 'work'),
    ('Học vấn', 'education', 'education'),
    ('Dự án nổi bật', 'repo-project-8', 'project'),
    ('Thành tích và hoạt động', 'achievements', 'award'),
    ('Achievements & Activities', '', 'award'),
    ('Work Experience', '', 'work'),
    ('Education', '', 'education'),
    ('Ngoại ngữ', '', 'languages'),
    ('Kỹ năng', '', 'skills'),
    ('Tài liệu bổ sung', '', 'document'),
])
def test_section_icon_matches_semantic_content(title, identifier, kind):
    assert section_kind(title, identifier) == kind


def test_page_background_reaches_bottom_on_short_and_long_documents():
    from app.pdf import PAGE_MARGIN, LEFT_WIDTH, CONTENT_HEIGHT
    for lines in (1, 150):
        document = {'profile': {'name': 'Synthetic'}, 'sections': [
            {'title': 'Học vấn', 'content': 'Nội dung đã duyệt.\n' * lines}]}
        pdf = PdfReader(BytesIO(render(document)))
        assert (len(pdf.pages) == 1) if lines == 1 else (len(pdf.pages) > 1)
        for page in pdf.pages:
            rectangles = [args for args, op in page.get_contents().operations if op == b're']
            assert any(abs(float(x) - PAGE_MARGIN) < .01 and abs(float(y) - PAGE_MARGIN) < .01
                       and abs(float(width) - LEFT_WIDTH) < .01 and abs(float(height) - CONTENT_HEIGHT) < .01
                       for x, y, width, height in rectangles)
        assert '\n'.join(p.extract_text() for p in pdf.pages).count('Nội dung đã duyệt.') == lines


def test_repeated_project_heading_groups_entries_without_dropping_content():
    document = {'profile': {'name': 'Synthetic'}, 'sections': [
        {'id': f'repo-project-{i}', 'title': 'Dự án nổi bật',
         'content': f'example/project-{i}\nMô tả đã duyệt {i}'} for i in range(3)]}
    pdf = PdfReader(BytesIO(render(document)))
    text = '\n'.join(p.extract_text() for p in pdf.pages)
    assert len(pdf.pages) == 1
    assert text.count('Dự án nổi bật') == 1
    for i in range(3):
        assert f'example/project-{i}' in text and f'Mô tả đã duyệt {i}' in text


def test_source_cv_projects_share_one_heading_in_export():
    title='Dự án nổi bật'
    document={'profile': {'name': 'Synthetic', 'targetRole': 'Engineer', 'language': 'vi',
                           'projects': 'Service-Based E-Commerce System\nReal-Time Chat Service'},
              'sections': [
                  {'id': 'profile-project-0', 'title': title,
                   'content': 'Service-Based E-Commerce System\nBackend API', 'citations': ['user:projects']},
                  {'id': 'profile-project-1', 'title': title,
                   'content': 'Real-Time Chat Service\nMessaging', 'citations': ['user:projects']},
              ]}
    text='\n'.join(page.extract_text() for page in PdfReader(BytesIO(render(document))).pages)
    assert text.count(title)==1
    assert text.count('Service-Based E-Commerce System')==1
    assert text.count('Real-Time Chat Service')==1


def test_long_sidebar_and_long_url_stay_inside_a4_and_preserve_text():
    pdfium = pytest.importorskip('pypdfium2')
    document = {'profile': {'name': 'Synthetic', 'targetRole': 'Backend Intern',
        'skills': [{'name': f'Tool-{i}', 'category': 'tool_other', 'source': 'user'} for i in range(90)]},
        'sections': [{'title': 'Dự án nổi bật', 'content': 'https://example.invalid/' + 'long-path-' * 80}]}
    raw = render(document)
    text = '\n'.join(p.extract_text() for p in PdfReader(BytesIO(raw)).pages)
    for i in range(90):
        assert f'Tool-{i}' in text
    assert document['sections'][0]['content'] in ''.join(text.split())
    with pdfium.PdfDocument(raw) as pdf:
        for page in pdf:
            textpage = page.get_textpage()
            try:
                for index in range(textpage.count_chars()):
                    left, bottom, right, top = textpage.get_charbox(index)
                    assert 18 <= left <= right <= A4[0] - 18
                    assert 9 <= bottom <= top <= A4[1] - 18
            finally:
                textpage.close()
                page.close()


def test_repository_project_does_not_hide_separate_user_project():
    document = {'profile': {'name': 'Synthetic', 'projects': 'Dự án tự khai được duyệt.'},
        'sections': [{'id': 'repo-project-8', 'title': 'Dự án nổi bật', 'content': 'example/repo\nRepository project'}]}
    text = '\n'.join(p.extract_text() for p in PdfReader(BytesIO(render(document))).pages)
    assert 'Dự án tự khai được duyệt.' in text and 'Repository project' in text
