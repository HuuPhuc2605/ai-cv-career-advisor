"""Render synthetic fixtures only; no provider calls or personal documents."""
import argparse
from pathlib import Path

from app.pdf import render


def example(short=False):
    profile = {
        'name': 'Nguyễn Minh An', 'targetRole': 'Backend Developer Intern', 'language': 'vi',
        'headlineDetails': 'Kỹ thuật phần mềm · Sinh viên năm cuối',
        'contact': {'phone': '0900 000 000', 'email': 'an@example.invalid', 'address': 'TP. Hồ Chí Minh',
                    'github': 'github.com/example', 'linkedin': 'linkedin.com/in/example'},
        'skills': [{'name': name, 'category': category, 'source': 'user'} for category, names in (
            ('programming_language', ['Java', 'Python', 'SQL']),
            ('framework_technology', ['Spring Boot', 'FastAPI', 'PostgreSQL']),
            ('tool_other', ['Git', 'Docker', 'Postman'])) for name in names],
        'languages': 'Tiếng Việt: Bản ngữ\nTiếng Anh: B1',
    }
    sections = [
        ('summary', 'Giới thiệu bản thân', 'Sinh viên ngành Kỹ thuật phần mềm, định hướng phát triển backend. '
         'Có kinh nghiệm thực hành Java, Spring Boot và cơ sở dữ liệu qua các dự án học tập.'),
        ('experience', 'Kinh nghiệm làm việc', 'Dự án học phần · Thành viên nhóm\n'
         '• Xây dựng API quản lý dữ liệu và xử lý yêu cầu.\n• Viết kiểm thử và phối hợp rà soát mã nguồn.'),
        ('education', 'Học vấn', 'Đại học Công nghệ · Kỹ thuật phần mềm\n2022 – 2026\n'
         'Các học phần: Cơ sở dữ liệu, Kiến trúc phần mềm, Kiểm thử phần mềm.'),
        ('repo-project-1', 'Dự án nổi bật', 'example/course-management\n'
         'API quản lý khóa học trong dự án học tập.\n• Thiết kế API và truy vấn dữ liệu.\n'
         'Công nghệ: Java, Spring Boot, PostgreSQL\nGitHub: https://github.com/example/course-management'),
        ('repo-project-2', 'Dự án nổi bật', 'example/document-service\n'
         'Dịch vụ xử lý tài liệu trong dự án nhóm.\n• Tham gia phát triển API và viết kiểm thử.\n'
         'Công nghệ: Python, FastAPI, Docker\nGitHub: https://github.com/example/document-service'),
        ('achievements', 'Thành tích & Hoạt động', 'Tham gia câu lạc bộ lập trình và các buổi chia sẻ kiến thức trong nhóm học tập.'),
    ]
    if short:
        sections = [(sid, title, content if sid.startswith('repo-project-') else 'Nội dung mẫu.')
                    for sid, title, content in sections]
        profile['contact'] = {'email': 'an@example.invalid', 'address': 'TP. Hồ Chí Minh'}
        profile['languages'] = 'Tiếng Anh: B1'
    return {'profile': profile, 'sections': [{'id': sid, 'title': title, 'content': text, 'citations': []}
                                           for sid, title, text in sections]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, short in [('complete', False), ('short', True), ('green', False)]:
        path = args.output / f'cv-{name}.pdf'
        document = example(short)
        if name == 'green':
            document['profile']['accentColor'] = '#13745B'
        path.write_bytes(render(document))
        import pypdfium2 as pdfium  # Optional preview dependency, not used in production.
        pdf = pdfium.PdfDocument(str(path))
        for index, page in enumerate(pdf):
            bitmap = page.render(scale=1.5)
            bitmap.to_pil().save(args.output / f'cv-{name}-{index + 1}.png')
            bitmap.close()
            page.close()
        print(f'{name}: {len(pdf)} pages')
        pdf.close()
