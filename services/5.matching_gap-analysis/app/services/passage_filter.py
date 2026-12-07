"""Decide which CV lines may serve as matching evidence.

Contact/identity lines (email, phone, date of birth, bare links, address labels) and lines
with no words carry no evidence for any requirement, yet E5 gives them cosine scores close
to real content. Excluding them before retrieval and verification keeps them out of the
results and out of the Advisor context. Quotes stay exact substrings of the source text;
icon-font glyphs (Unicode private use area) are only ignored when judging a line.
"""
import re

PRIVATE_USE = re.compile('[\ue000-\uf8ff]')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
URL = re.compile(r'(?:https?://|www\.)\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|vn|io|dev|me|net|org|app)\b(?:/\S*)?', re.I)
PHONE = re.compile(r'(?<!\w)\+?\d[\d .()-]{7,}\d(?!\w)')
DATE = re.compile(r'(?<!\w)\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}(?!\w)')
LABEL = re.compile(r'^\W*(e-?mail|phone|mobile|tel|sđt|số điện thoại|điện thoại|ngày sinh|date of birth|dob|'
                   r'address|địa chỉ|linkedin|github|website|portfolio|facebook|zalo)\s*:', re.I)
WORD = re.compile(r'[^\W\d_]{2,}')
CONTACT_WORDS = 3
# Section headings name a part of the CV; they never show that a requirement is met.
HEADINGS = {
    'summary', 'objective', 'career objective', 'profile', 'about me', 'experience', 'work experience',
    'professional experience', 'employment history', 'education', 'skills', 'technical skills', 'projects',
    'personal projects', 'certifications', 'certificates', 'awards', 'achievements', 'activities', 'interests',
    'hobbies', 'languages', 'references', 'contact', 'contact information', 'personal information',
    'mục tiêu', 'mục tiêu nghề nghiệp', 'giới thiệu', 'giới thiệu bản thân', 'kinh nghiệm', 'kinh nghiệm làm việc',
    'học vấn', 'trình độ học vấn', 'kỹ năng', 'dự án', 'dự án cá nhân', 'chứng chỉ', 'giải thưởng', 'thành tích',
    'hoạt động', 'hoạt động ngoại khóa', 'sở thích', 'ngoại ngữ', 'người tham chiếu', 'người giới thiệu',
    'thông tin liên hệ', 'thông tin cá nhân',
}
HEADING_WORDS = 5


def is_heading(text: str) -> bool:
    """A known section title, or an all-caps line of 2-5 words without digits (titles, names).

    Lines of short all-caps acronyms ("HTML CSS", "REST API") are kept: one word must be 5+ letters.
    """
    plain = ' '.join(text.strip(' :-–—|•').split())
    if plain.lower() in HEADINGS:
        return True
    words = WORD.findall(plain)
    return (2 <= len(words) <= HEADING_WORDS and len(words) == len(plain.split()) and plain.upper() == plain
            and not any(c.isdigit() for c in plain) and any(len(w) >= 5 for w in words))


def is_content(line: str, identity: list[str] | tuple[str, ...] = ()) -> bool:
    """True when the line can describe skills, work, study or achievements.

    identity: the candidate's name/contact values as extracted by the Parser, if known.
    """
    text = PRIVATE_USE.sub(' ', line)
    if LABEL.match(text) or is_heading(text):
        return False
    contact = False
    for value in identity:
        text, count = re.subn(re.escape(value), ' ', text, flags=re.I)
        contact = contact or count > 0
    for pattern in (EMAIL, URL, PHONE, DATE):
        text, count = pattern.subn(' ', text)
        contact = contact or count > 0
    words = WORD.findall(text)
    if not words:
        return False
    return not (contact and len(words) <= CONTACT_WORDS)
