"""Pure evidence comparison, provider payload and output validation."""
import hashlib
import json
import re
import unicodedata
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class ContactDetails(Strict):
    phone: str = Field(default='', max_length=80)
    email: str = Field(default='', max_length=200)
    address: str = Field(default='', max_length=300)
    github: str = Field(default='', max_length=300)
    linkedin: str = Field(default='', max_length=300)
    website: str = Field(default='', max_length=300)
    other: str = Field(default='', max_length=500)


class SkillEntry(Strict):
    name: str = Field(min_length=1, max_length=100)
    category: Literal['programming_language', 'framework_technology', 'tool_other']
    source: Literal['github', 'user']
    evidenceId: str | None = Field(default=None, max_length=100)
    evidenceLevel: Literal['technology', 'implementation', 'contribution'] | None = None
    activityMonths: int | None = Field(default=None, ge=1, le=240)

    @model_validator(mode='after')
    def evidence_binding(self):
        if (self.source == 'github') != (self.evidenceId is not None):
            raise ValueError('Invalid skill source')
        return self


class Profile(Strict):
    accentColor: str = Field(default='#094CB2', pattern=r'^#[0-9a-fA-F]{6}$')
    photoData: str = Field(default='', max_length=33000)
    headlineDetails: str = Field(default='', max_length=200)
    name: str = Field(default='', max_length=150)
    contact: ContactDetails = Field(default_factory=ContactDetails)
    targetRole: str = Field(default='', max_length=150)
    summary: str = Field(default='', max_length=3000)
    experience: str = Field(default='', max_length=6000)
    education: str = Field(default='', max_length=5000)
    projects: str = Field(default='', max_length=10000)
    achievements: str = Field(default='', max_length=5000)
    languages: str = Field(default='', max_length=2000)
    skills: list[SkillEntry] = Field(default_factory=list, max_length=120)
    language: Literal['vi', 'en'] = 'vi'

    @model_validator(mode='after')
    def validate_photo(self):
        if self.photoData:
            import base64
            from io import BytesIO
            from PIL import Image
            try:
                prefix, encoded = self.photoData.split(',', 1)
                if prefix not in ('data:image/jpeg;base64', 'data:image/png;base64'):
                    raise ValueError()
                raw = base64.b64decode(encoded, validate=True)
                if len(raw) > 24000:
                    raise ValueError()
                with Image.open(BytesIO(raw)) as image:
                    if image.format not in ('JPEG', 'PNG') or max(image.size) > 512:
                        raise ValueError()
                    image.verify()
            except Exception:
                raise ValueError('Ảnh CV không hợp lệ; dùng ảnh PNG/JPEG tối đa 512px và 24KB.') from None
        return self

    @model_validator(mode='before')
    @classmethod
    def migrate_legacy_contact(cls, value):
        if isinstance(value, dict) and isinstance(value.get('contact'), str):
            value = {**value, 'contact': {'other': value['contact']}}
        return value


class Selection(Strict):
    id: str = Field(min_length=1, max_length=100)
    role: Literal['mine', 'partial', 'unsure', 'notmine']


class Section(Strict):
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=150)
    content: str = Field(min_length=1, max_length=10000)
    citations: list[str] = Field(min_length=1, max_length=100)


class Document(Strict):
    sections: list[Section] = Field(min_length=1, max_length=30)


ALIASES = {'typescript': ['typescript', 'type script'], 'javascript': ['javascript', 'java script'],
           'postgresql': ['postgresql', 'postgres', 'postgre sql'], 'api': ['api', 'rest api'],
           'testing': ['testing', 'unit test', 'kiem thu'], 'authentication': ['authentication', 'xac thuc'],
           'caching': ['caching', 'bo nho dem'], 'rabbitmq': ['rabbitmq', 'rabbit mq'], 'kafka': ['kafka', 'apache kafka'],
           'jwt': ['jwt', 'json web token'], 'spring-security': ['spring security'],
           'socketio': ['socket.io', 'socketio', 'socket io']}


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(c) != 'Mn').replace('đ', 'd')


def segments(cv):
    if not cv:
        return []
    return [{'id': 'cv:' + str(s.get('sourceId', i)), 'text': s['text']}
            for i, s in enumerate(cv['data'].get('sourceSegments', [])) if isinstance(s.get('text'), str)]


def _text(value):
    if value is None:
        return ''
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _join_lines(values):
    return '\n'.join(value for value in (_text(item) for item in values) if value)


def _profile_sources(data):
    """Return the common structured profile containers used by old revisions."""
    containers = [data]
    for key in ('profile', 'personalInfo', 'personal_info', 'personalInformation', 'basics',
                'extractedData', 'extracted_data', 'parsedData', 'parsed_data', 'result', 'document'):
        value = data.get(key)
        if isinstance(value, dict) and value not in containers:
            containers.append(value)
    return containers


def _first_profile_value(containers, keys):
    for container in containers:
        for key in keys:
            value = _text(container.get(key))
            if value:
                return value
    return ''


def _source_lines(cv):
    lines = []
    for segment in segments(cv):
        for line in segment['text'].splitlines():
            # Some PDF extractors use NUL/icon placeholders for bullets and
            # section icons. They must not become contact or profile values.
            value = re.sub(r'[\x00\ufeff]', ' ', line).strip()
            value = re.sub(r'^[•▪●◦◼□\-–—]+\s*', '', value).strip()
            # PDF icon fonts may be extracted as leading symbols (☎, ⊞, ◎,
            # etc.). They are layout noise, not part of contact values.
            value = re.sub(r'^[^\wÀ-ỹ]+', '', value).strip()
            if value:
                lines.append(value)
    return lines


def _collection_values(containers, keys):
    """Collect repeated legacy arrays without dropping a nested container."""
    values = []
    seen = set()
    for container in containers:
        for key in keys:
            value = container.get(key)
            if value is None:
                continue
            items = value if isinstance(value, list) else [value]
            for item in items:
                marker = repr(item)
                if marker not in seen:
                    values.append(item)
                    seen.add(marker)
    return values


def _skill_category(name):
    value = normalize(name).replace(' ', '')
    if value in {
        'c', 'c++', 'c#', 'java', 'javascript', 'typescript', 'python', 'php', 'ruby',
        'go', 'rust', 'kotlin', 'swift', 'sql', 'r', 'dart', 'scala', 'lua',
    }:
        return 'programming_language'
    if value in {
        'git', 'github', 'git/github', 'docker', 'linux', 'postman', 'vscode', 'maven', 'gradle',
        'npm', 'yarn', 'jenkins', 'githubactions', 'aws', 'gcp', 'azure',
    }:
        return 'tool_other'
    return 'framework_technology'


def _skill_entries(values, source='user'):
    result = []
    seen = set()
    for value in values:
        if isinstance(value, dict):
            name = next((_text(value.get(key)) for key in ('name', 'skill', 'title', 'rawName')
                         if _text(value.get(key))), '')
            category = _text(value.get('category')) or _skill_category(name)
        else:
            name = _text(value)
            category = _skill_category(name)
        if not name:
            continue
        key = _skill_key(name)
        if key in seen:
            continue
        seen.add(key)
        entry = {'name': name, 'category': category if category in {
            'programming_language', 'framework_technology', 'tool_other'} else _skill_category(name),
                 'source': source}
        if isinstance(value, dict):
            for field in ('evidenceId', 'evidenceLevel', 'activityMonths'):
                if value.get(field) is not None:
                    entry[field] = value[field]
        result.append(entry)
    return result


def _skill_key(name):
    """Normalize aliases that otherwise render as duplicate skill bullets."""
    key = normalize(name).replace(' ', '')
    return {
        'express': 'expressjs',
        'express.js': 'expressjs',
        'node': 'nodejs',
        'gitgithub': 'git/github',
    }.get(key, key)


_SOURCE_SKILLS = (
    ('JavaScript', r'\bjava\s*script\b'), ('TypeScript', r'\btype\s*script\b'),
    ('Java', r'\bjava\b'), ('Python', r'\bpython\b'), ('C#', r'\bc#\b'),
    ('C++', r'\bc\+\+\b'), ('SQL', r'\bsql\b'), ('AWS', r'\baws\b'),
    ('Docker', r'\bdocker\b'), ('DynamoDB', r'\bdynamodb\b'),
    ('Event-Driven', r'\bevent[- ]driven\b'), ('ExpressJS', r'\bexpress\s*js\b'),
    ('Git/GitHub', r'\bgit\s*/\s*github\b'), ('JWT', r'\bjwt\b'),
    ('Layered', r'\blayered\b'), ('MongoDB', r'\bmongodb\b'), ('MySQL', r'\bmysql\b'),
    ('Node.js', r'\bnode\s*\.\s*js\b'), ('REST API', r'\brest\s*api\b'),
    ('React', r'\breact\b'), ('React Native', r'\breact\s*native\b'),
    ('Redis', r'\bredis\b'), ('Service-Based', r'\bservice[- ]based\b'),
    ('Socket.IO', r'\bsocket\s*\.\s*io\b'), ('Space-Based', r'\bspace[- ]based\b'),
    ('Spring Boot', r'\bspring\s+boot\b'), ('TailwindCSS', r'\btailwind\s*css\b'),
)


def _source_skill_values(cv):
    text = '\n'.join(segment['text'] for segment in segments(cv))
    return [name for name, pattern in _SOURCE_SKILLS if re.search(pattern, text, re.IGNORECASE)]


def _source_contact_and_summary(cv):
    """Recover labelled contact and summary values from legacy CV text."""
    lines = _source_lines(cv)
    text = '\n'.join(lines)
    result = {'contact': {}}
    email = re.search(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', text)
    if email:
        result['contact']['email'] = email.group(0)
    phone = re.search(r'(?<!\d)(?:\+?84[ .-]?|0)\d(?:[ .-]?\d){8,10}(?!\d)', text)
    if phone:
        result['contact']['phone'] = phone.group(0).strip()
    labelled = {
        'phone': ('phone', 'phone number', 'mobile', 'telephone', 'điện thoại', 'dien thoai'),
        'email': ('email', 'e-mail', 'mail'),
        'address': ('address', 'địa chỉ', 'dia chi', 'location', 'residence'),
        'github': ('github', 'github profile', 'github url'),
        'linkedin': ('linkedin', 'linkedin profile', 'linkedin url'),
        'website': ('website', 'portfolio', 'personal site'),
    }
    labels_by_key = {key: {normalize(label) for label in labels} for key, labels in labelled.items()}
    for key, labels in labels_by_key.items():
        for index, line in enumerate(lines):
            match = re.match(r'^\s*([^:：\-–—]{1,40})\s*[:：\-–—]\s*(.*)$', line)
            if not match or normalize(match.group(1).strip()) not in labels:
                continue
            value = match.group(2).strip() or (lines[index + 1] if index + 1 < len(lines) else '')
            if value:
                # GitHub contact values can be usernames; do not use an
                # arbitrary project URL as the personal GitHub value.
                result['contact'][key] = value.rstrip('.,)')
                break
    # In the old PDF the contact icon loses its label, leaving the personal
    # handle as ``Handle (Display name)`` while project links remain elsewhere.
    # Prefer this contact handle over a repository owner URL.
    handle = re.search(r'(?im)^\s*([A-Za-z0-9][A-Za-z0-9_-]{2,38})\s*\([^\n)]{2,80}\)\s*$', text)
    if handle:
        result['contact']['github'] = 'https://github.com/' + handle.group(1)
    if not result['contact'].get('address'):
        for line in lines:
            normalized = normalize(line)
            if (',' in line and re.search(r'(?i)\b(tp\.?|huyen|quan|phuong|duong|city|district)\b', normalized)
                    and not re.search(r'(?i)\b(truong|university|college|gpa)\b', normalized)):
                result['contact']['address'] = line
                break
    website = re.search(r'(?i)https?://(?![^\s/]*github\.com|[^\s/]*linkedin\.com)[^\s]+', text)
    if website and 'website' not in result['contact']:
        result['contact']['website'] = website.group(0).rstrip('.,)')
    summary_headers = {
        'summary', 'about me', 'about', 'introduction', 'objective', 'profile',
        'tom tat ban than', 'gioi thieu ban than', 'muc tieu nghe nghiep',
    }
    section_headers = summary_headers | {
        'contact', 'lien he', 'education', 'hoc van', 'experience', 'kinh nghiem',
        'skills', 'ky nang', 'projects', 'du an', 'achievements', 'thanh tich',
    }
    for index, line in enumerate(lines):
        header = _heading(line)
        if header not in summary_headers:
            continue
        body = []
        for candidate in lines[index + 1:]:
            if _heading(candidate) in section_headers:
                break
            if (candidate not in result['contact'].values()
                    and '@' not in candidate and '://' not in candidate
                    and not re.match(r'(?i)^(phone|email|github|linkedin|address|website)\b', candidate)):
                body.append(candidate)
        if body:
            result['summary'] = '\n'.join(body)
            break
    if not result.get('summary'):
        # Column-based PDF extraction can place summary paragraphs after
        # contact/sidebar lines. Read the column until education starts,
        # remove obvious sidebar/contact noise, and retain the prose lines.
        prose = []
        source_skill_names = {normalize(value) for value in _source_skill_values(cv)}
        summary_index = next((index for index, line in enumerate(lines)
                              if normalize(line).rstrip(': ').strip() in summary_headers), None)
        if summary_index is not None:
            for candidate in lines[summary_index + 1:]:
                normalized = _heading(candidate)
                if normalized in {'education', 'hoc van'} or 'hoc van' == normalized:
                    break
                if normalized in section_headers or re.fullmatch(r'\d+', candidate):
                    continue
                if '•' in candidate:
                    candidate = candidate.split('•', 1)[1].strip()
                candidate = re.sub(r'(?i)^[^\s@]+@[^\s]+\s*', '', candidate).strip(' •')
                if (not candidate or candidate in result['contact'].values()
                        or '@' in candidate or '://' in candidate
                        or re.fullmatch(r'[+()0-9 .-]{7,}', candidate)
                        or re.fullmatch(r'[A-Za-z0-9]+\s*\([^)]{2,80}\)', candidate)
                        or all(normalize(token) in source_skill_names for token in candidate.split()
                               if normalize(token))
                        or _looks_like_contact_or_heading(candidate)):
                    continue
                if len(candidate) >= 12 or (prose and len(candidate) >= 3):
                    prose.append(candidate)
        if prose:
            result['summary'] = '\n'.join(dict.fromkeys(prose))
    return result


def _clean_summary(value):
    """Remove contact/sidebar artefacts accidentally embedded in old summaries."""
    cleaned = []
    for raw_line in _text(value).splitlines():
        line = re.sub(r'[\x00\ufeff]', ' ', raw_line).strip(' •▪●◦')
        if (not line or re.search(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', line)
                or re.search(r'(?<!\d)(?:\+?84[ .-]?|0)\d(?:[ .-]?\d){8,10}(?!\d)', line)
                or '://' in line or re.match(r'^[☎☏✆⊞+]', line)
                or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{5,38}\s*\([^)]{2,80}\)', line)
                or _looks_like_contact_or_heading(line)):
            continue
        cleaned.append(line)
    # PDF text extraction inserts hard line breaks at the old column width.
    # Fold only continuation lines; sentence/paragraph boundaries remain intact.
    folded = []
    for line in dict.fromkeys(cleaned):
        if (folded and not re.search(r'[.!?…:]$', folded[-1])
                and not _looks_like_contact_or_heading(line)):
            folded[-1] += ' ' + line
        else:
            folded.append(line)
    return _join_lines(folded)


def _looks_like_contact_or_heading(value):
    normalized = normalize(value)
    heading = _heading(value)
    return (('@' in value or '://' in value or re.search(r'\b\d{7,}\b', value))
            or heading in {
                'cv', 'resume', 'curriculum vitae', 'profile', 'about me', 'summary',
                'objective', 'contact', 'lien he', 'education', 'hoc van', 'experience',
                'work experience', 'kinh nghiem', 'skills', 'ky nang', 'projects',
                'du an', 'du an noi bat', 'featured projects', 'achievements', 'thanh tich',
                'thong tin lien he', 'tom tat ban than', 'gioi thieu ban than',
                'ngon ngu', 'framework cong nghe', 'co so du lieu', 'cloud devops',
                'kien truc phan mem', 'ky nang mem', 'cv goc', 'framework & cong nghe',
                'cam on ban da danh thoi gian xem cv cua toi'})


def _infer_profile_header(cv, missing, known_name=''):
    """Recover only obvious header lines from legacy CV text.

    Older parser revisions sometimes contain the original text but no structured
    name/targetRole. This conservative fallback uses the first human-looking
    line and the next role-looking line; it never replaces a structured value.
    """
    lines = [re.sub(r'^[-*•▪]+\s*', '', line).strip() for line in _source_lines(cv)]
    candidates = [line for line in lines if 2 <= len(line.split()) <= 12
                  and len(line) <= 150 and not _looks_like_contact_or_heading(line)
                  and ':' not in line]
    result = {}
    if 'name' in missing:
        source_skill_names = {normalize(value) for value in _source_skill_values(cv)}
        preferred = [line for line in candidates[:12]
                     if line == line.upper() and 2 <= len(line.split()) <= 6
                     and normalize(line) not in source_skill_names]
        for line in [*preferred, *candidates[:8]]:
            words = line.split()
            if 2 <= len(words) <= 6 and not any(char.isdigit() for char in line):
                result['name'] = line
                known_name = line
                break
    if 'targetRole' in missing:
        start = 1 if result.get('name') else 0
        role = next((line for line in candidates[start:start + 12]
                     if re.search(r'(?i)\b(developer|engineer|intern|designer|manager|analyst|architect)\b', line)), None)
        if role:
            result['targetRole'] = role
        else:
            for line in candidates[start:start + 8]:
                if line != known_name and line != result.get('name'):
                    result['targetRole'] = line
                    break
    return result


def _language_text(value):
    """Format a language entry without inventing a proficiency level."""
    if isinstance(value, dict):
        name = next((_text(value.get(key)) for key in ('name', 'language', 'title')
                     if _text(value.get(key))), '')
        level = next((_text(value.get(key)) for key in ('level', 'proficiency', 'fluency', 'score')
                      if _text(value.get(key))), '')
        return ' · '.join(item for item in (name, level) if item)
    return _text(value)


def _heading(value):
    heading = re.sub(r'[^a-z0-9]+', ' ', normalize(value)).strip()
    # Some embedded PDF fonts extract one Vietnamese character with an extra
    # space: ``DỰ ÁN N ỔI BẬT`` -> ``du an n oi bat``. Repair only the
    # one-letter split pattern so normal word boundaries remain unchanged.
    previous = None
    while heading != previous:
        previous = heading
        heading = re.sub(r'\b([a-z])\s+([a-z]{2,})\b', r'\1\2', heading)
    heading = heading.replace('nghi em', 'nghiem')
    return heading


def _source_block(cv, starts, stops):
    """Return the longest readable block between legacy CV headings."""
    lines = _source_lines(cv)
    starts, stops = set(starts), set(stops)

    def contains_heading(line, candidates):
        value = _heading(line)
        return any(value == candidate or re.search(r'(?<!\w)' + re.escape(candidate) + r'(?!\w)', value)
                   for candidate in candidates)

    blocks = []
    for index, line in enumerate(lines):
        if not contains_heading(line, starts):
            continue
        block = []
        for candidate in lines[index + 1:]:
            if contains_heading(candidate, stops):
                break
            block.append(candidate)
        if block:
            blocks.append(block)
    # Parser revisions can repeat a heading in the appended original CV. The
    # first occurrence is the structured/readable preview; choosing the
    # longest occurrence usually selects a column-interleaved sidebar instead.
    return blocks[0] if blocks else []


def _source_education(cv):
    lines = _source_lines(cv)
    starts = {'education', 'hoc van'}
    stops = {'projects', 'du an', 'featured projects', 'du an noi bat',
             'experience', 'kinh nghiem'}
    blocks = []
    for index, line in enumerate(lines):
        if _heading(line) not in starts:
            continue
        selected = []
        for candidate in lines[index + 1:]:
            normalized = _heading(candidate)
            if normalized in stops or any(normalized.endswith(' ' + stop) for stop in stops):
                break
            if 'grab' in normalize(candidate):
                continue
            if (re.search(r'(?i)\b(truong|university|college|school|gpa|degree|diploma)\b', normalized)
                    or re.search(r'\b(?:19|20)\d{2}\b', candidate)
                    or 'ky thuat' in normalized):
                # Remove sidebar labels that were glued to the main education
                # column by PDF extraction while keeping the full facts.
                school = re.search(r'(?i)\b(trường|university|college|school)\b.*', candidate)
                degree = re.search(r'(?i)\b(kỹ thuật|computer science|software engineering|information technology)\b.*', candidate)
                if school and ('truong' in normalized or 'university' in normalized or 'college' in normalized):
                    candidate = school.group(0)
                elif degree:
                    candidate = degree.group(0)
                selected.append(candidate)
        if selected:
            blocks.append(list(dict.fromkeys(selected)))
    if not blocks:
        return ''
    best = max(blocks, key=lambda block: (int(any('gpa' in normalize(line) for line in block)),
                                          int(any('nay' in normalize(line) for line in block)),
                                          len('\n'.join(block))))
    return _join_lines(dict.fromkeys(best))


def _source_project_entries(cv):
    block = _source_block(cv, {'projects', 'du an', 'featured projects', 'du an noi bat'},
                          {'experience', 'kinh nghiem', 'education', 'hoc van'})
    if not block:
        return []
    headings = {
        'projects', 'du an', 'featured projects', 'du an noi bat', 'experience', 'kinh nghiem',
        'skills', 'ky nang', 'languages', 'ngon ngu', 'contact', 'lien he', 'cv original',
    }
    noise_starts = ('xay dung', 'xây dựng', 'thiet ke', 'thiết kế', 'tich hop', 'tích hợp',
                    'quan ly', 'quản lý', 'xac thuc', 'xác thực', 'container hoa', 'container hóa',
                    'nguon', 'nguồn', 'link github')
    skill_words = {'java', 'javascript', 'typescript', 'sql', 'python', 'react', 'reactjs',
                   'node.js', 'expressjs', 'spring boot', 'mysql', 'mongodb', 'redis', 'docker', 'aws',
                   'jwt', 'socket.io', 'dynamodb', 'git', 'github', 'tailwindcss', 'layered',
                   'event-driven', 'service-based', 'space-based', 'native'}

    sidebar_headings = {'backend', 'frontend', 'co so du lieu', 'cloud devops',
                        'kien truc phan mem', 'ky nang mem', 'ngon ngu', 'skills',
                        'ky nang', 'tools other', 'frameworks technology'}

    def clean_line(line):
        # pdfplumber reads a two-column CV by horizontal rows. A sidebar skill
        # can therefore precede the real project title, bullet or repository
        # link on the same line. Keep only the main-column portion.
        link = re.search(r'(?i)\blink github\s*:\s*https?://\S+', line)
        if link:
            return line[link.start():].strip()
        if '•' in line:
            line = line.split('•', 1)[1].strip()
        line = re.sub(r'(?i)^(?:FRONTEND|BACKEND)\s+(?=.*·)', '', line).strip()
        heading = _heading(line)
        if heading in sidebar_headings:
            return ''
        tokens = [token for token in re.split(r'[\s/&]+', normalize(line)) if token]
        if tokens and all(token in skill_words for token in tokens):
            return ''
        if re.search(r'(?i)\b(?:system|service|application|platform|portal|website|app)$', line):
            # Only peel off a skill prefix when at least three title words
            # remain; this preserves genuine names like "Service-Based ...".
            prefix = re.compile(r'(?i)^(?:JWT|Socket\.IO|Docker|AWS|Redis|DynamoDB|Git/GitHub|Layered|Event-Driven|MySQL|MongoDB)\s+')
            while len(line.split()) > 3 and (match := prefix.match(line)):
                line = line[match.end():]
        return line.strip()

    def is_title(line):
        normalized = _heading(line)
        if (normalized in headings or not (3 <= len(line) <= 120)
                or is_technology_line(line) or is_project_description(line)):
            return False
        if ':' in line or '://' in line or line.startswith(('•', '-', '–')):
            return False
        if normalized.startswith(noise_starts) or normalized.startswith('le huu phuc'):
            return False
        words = {word for word in normalized.split() if len(word) > 1}
        return len(normalized.split()) >= 2 and not words.issubset(skill_words)

    def is_technology_line(line):
        normalized = normalize(line)
        if '·' in line:
            return sum(bool(re.search(pattern, normalized, re.IGNORECASE))
                       for _, pattern in _SOURCE_SKILLS) >= 2
        tokens = [token for token in re.split(r'[,/| ]+', normalized) if token]
        return len(tokens) >= 2 and sum(token in skill_words for token in tokens) >= 2

    # A previous parser revision sometimes embedded a complete old CV after
    # the structured project preview. Prefer the clean project block before
    # that marker so contact/summary/sidebar lines cannot become projects.
    raw_marker = next((index for index, line in enumerate(block)
                       if _heading(line).startswith('cv goc')), None)
    if raw_marker is not None and raw_marker >= 2:
        block = block[:raw_marker]
    block = [cleaned for line in block if (cleaned := clean_line(line))]

    def is_project_description(line):
        normalized = normalize(line)
        return (normalized.startswith(noise_starts)
                or bool(re.search(r'[.!?]$', line)))

    def starts_description(line):
        return normalize(line).startswith(noise_starts)

    title_indexes = [index for index, line in enumerate(block)
                     if is_title(line)
                     and index + 1 < len(block)
                     and (is_project_description(block[index + 1])
                          or is_technology_line(block[index + 1]))]

    def tidy_entry(lines):
        """Fold PDF line wraps and restore bullets from the original project."""
        if not lines:
            return ''
        result = [lines[0]]
        index = 1
        if index < len(lines) and is_technology_line(lines[index]):
            result.append(lines[index])
            index += 1
        bullet = []

        def flush():
            if bullet:
                result.append('• ' + ' '.join(bullet).strip())
                bullet.clear()

        for line in lines[index:]:
            if _heading(line).startswith('link github'):
                flush()
                result.append(line)
            elif starts_description(line):
                flush()
                bullet.append(line)
            elif bullet and not re.search(r'[.!?…:]$', bullet[-1]):
                bullet.append(line)
            else:
                flush()
                bullet.append(line)
        flush()
        return _join_lines(result)

    entries = []
    for position, start in enumerate(title_indexes):
        end = title_indexes[position + 1] if position + 1 < len(title_indexes) else len(block)
        content = tidy_entry(block[start:end])
        if content:
            entries.append(content)
    return entries


def _structured_profile(cv):
    """Convert current and legacy Parser fields into the editable profile."""
    if not isinstance(cv, dict):
        return {}
    data = cv.get('data') if isinstance(cv.get('data'), dict) else cv
    containers = _profile_sources(data)
    source = {**data}
    for container in containers[1:]:
        source.update(container)
    profile = {}

    aliases = {
        'name': ('name', 'fullName', 'full_name', 'candidateName', 'candidate_name', 'displayName'),
        'targetRole': ('targetRole', 'target_role', 'desiredRole', 'desired_role', 'targetPosition',
                       'desiredPosition', 'position', 'headline', 'jobTitle', 'role'),
        'summary': ('summary', 'objective', 'about', 'aboutMe', 'about_me', 'introduction',
                    'personalStatement', 'professionalSummary', 'profileSummary', 'bio'),
    }
    for target, keys in aliases.items():
        value = _first_profile_value(containers, keys)
        if value:
            profile[target] = value

    missing = {key for key in ('name', 'targetRole') if not profile.get(key)}
    if missing:
        profile.update(_infer_profile_header(cv, missing, profile.get('name', '')))

    contact = next((container.get('contact') for container in containers
                    if isinstance(container.get('contact'), dict)), None)
    if isinstance(contact, dict):
        contact_aliases = {
            'phone': ('phone', 'phoneNumber', 'mobile', 'telephone'),
            'email': ('email', 'mail'),
            'address': ('address', 'location', 'residence'),
            'github': ('github', 'githubUrl', 'githubURL'),
            'linkedin': ('linkedin', 'linkedinUrl', 'linkedinURL'),
            'website': ('website', 'websiteUrl', 'portfolio', 'portfolioUrl'),
            'other': ('other', 'notes'),
        }
        profile['contact'] = {target: next((_text(contact.get(key)) for key in keys
                                            if _text(contact.get(key))), '')
                              for target, keys in contact_aliases.items()}
    else:
        profile['contact'] = {key: _first_profile_value(containers, (key,)) for key in ContactDetails.model_fields}
    recovered = _source_contact_and_summary(cv)
    for key, value in recovered.get('contact', {}).items():
        current = profile['contact'].get(key, '')
        github_repo = key == 'github' and bool(re.search(r'(?i)github\.com/[^/\s]+/[^/\s]+', current))
        if value and (not current or github_repo):
            profile['contact'][key] = value
    profile['summary'] = _clean_summary(profile.get('summary', ''))
    if recovered.get('summary'):
        recovered_summary = _clean_summary(recovered['summary'])
        if not profile['summary'] or len(recovered_summary) > len(profile['summary']):
            profile['summary'] = recovered_summary

    education_items = _collection_values(containers, ('education', 'educations', 'academicBackground'))
    if education_items:
        education_lines = []
        for item in education_items:
            if isinstance(item, dict):
                values = [_text(item.get(key)) for key in
                          ('school', 'institution', 'university', 'degree', 'field', 'year', 'period', 'gpa', 'details')]
                education_lines.append(' · '.join(dict.fromkeys(value for value in values if value)))
            else:
                education_lines.append(_text(item))
        profile['education'] = _join_lines(education_lines)
    source_education = _source_education(cv)
    if source_education and (not profile.get('education') or len(source_education) > len(profile['education'])):
        profile['education'] = source_education

    experience_items = _collection_values(containers, ('experience', 'experiences', 'workExperience', 'work_experience'))
    if experience_items:
        entries = []
        for item in experience_items:
            if not isinstance(item, dict):
                entries.append(_text(item))
                continue
            heading = ' · '.join(filter(None, (_text(item.get(key)) for key in ('role', 'company', 'years'))))
            achievements = item.get('achievements', [])
            detail = _join_lines([item.get('description'), *achievements]
                                 if isinstance(achievements, list) else [item.get('description')])
            entries.append(_join_lines([heading, detail]))
        profile['experience'] = _join_lines(entries)

    project_items = _collection_values(containers, ('projects', 'project', 'featuredProjects', 'featured_projects'))
    if project_items:
        entries = []
        for item in project_items:
            if not isinstance(item, dict):
                entries.append(_text(item))
                continue
            technologies = item.get('technologies', item.get('techStack', []))
            if isinstance(technologies, str):
                technologies = re.split(r'[,;|]\s*|\s+·\s+', technologies)
            entries.append(_join_lines([
                item.get('name') or item.get('title'), item.get('description') or item.get('details'),
                ', '.join(_text(value) for value in technologies if _text(value))
                if isinstance(technologies, list) else technologies]))
        profile['projects'] = _join_lines(entries)
    source_projects = _source_project_entries(cv)
    structured_project_count = len(project_items)
    if source_projects and (not structured_project_count or len(source_projects) > structured_project_count):
        profile['projects'] = _join_lines(source_projects)

    achievements = source.get('achievements')
    if isinstance(achievements, list):
        profile['achievements'] = _join_lines(achievements)

    language_entries = _collection_values(
        containers, ('languages', 'languageProficiency', 'language_proficiency',
                     'foreignLanguages', 'languageSkills'))
    language_skill_values = [item for item in language_entries
                             if _skill_category(_language_text(item)) == 'programming_language']
    foreign_language_values = [item for item in language_entries if item not in language_skill_values]
    if foreign_language_values:
        profile['languages'] = _join_lines(_language_text(item) for item in foreign_language_values)

    skill_values = _collection_values(containers, (
        'skills', 'technicalSkills', 'technical_skills', 'technologies', 'technology',
        'techStack', 'tech_stack', 'frameworks', 'tools', 'programmingLanguages',
        'programming_languages'))
    profile['skills'] = _skill_entries([*skill_values, *language_skill_values, *_source_skill_values(cv)])

    language = _text(source.get('language')).lower()
    profile['language'] = 'en' if language in ('en', 'eng', 'english', 'en-us', 'en-gb') else 'vi'
    return profile


def initial_sections(cv):
    """Create editable sections from structured profile data.

    Source segments remain available in the prepare payload for evidence and
    citations, but must not also be copied into the editable CV when the same
    information was already extracted into profile fields.
    """
    profile = _structured_profile(cv)
    if not profile:
        return []
    english = profile.get('language') == 'en'
    fields = (
        ('summary', 'Introduction', 'Giới thiệu bản thân'),
        ('experience', 'Work experience', 'Kinh nghiệm làm việc'),
        ('education', 'Education', 'Học vấn'),
        ('projects', 'Featured projects', 'Dự án nổi bật'),
        ('achievements', 'Achievements and activities', 'Thành tích và hoạt động'),
        ('languages', 'Languages', 'Ngoại ngữ'),
        ('skills', 'Skills', 'Kỹ năng'),
    )
    result = []
    for field, english_title, vietnamese_title in fields:
        value = profile.get(field)
        if field == 'projects':
            project_entries = _source_project_entries(cv)
            if len(project_entries) >= 2:
                for index, project in enumerate(project_entries):
                    result.append({'id': 'profile-project-' + str(index),
                                   'title': english_title if english else vietnamese_title,
                                   'content': project,
                                   'citations': ['user:projects']})
                continue
        if field == 'skills' and isinstance(value, list):
            value = ', '.join(item['name'] for item in value if isinstance(item, dict) and item.get('name'))
        value = _text(value)
        if value:
            result.append({'id': 'profile-' + field,
                           'title': english_title if english else vietnamese_title,
                           'content': value,
                           'citations': ['user:' + field]})
    # Keep a raw fallback only when no structured editable field was found.
    # Raw segments are still retained in the immutable CV snapshot and sent
    # to the provider for evidence; they are not lost by this filter.
    if result:
        return result
    for index, segment in enumerate(segments(cv)):
        if segment['text'].strip():
            result.append({'id': 'original-' + str(index),
                           'title': ('Original CV · ' if english else 'CV gốc · ') + str(index + 1),
                           'content': segment['text'],
                           'citations': [segment['id']]})
    return result


def _is_generated_cv_project(section):
    """Identify model/project fragments that duplicate the editable CV source."""
    identifier = str(section.get('id') or '')
    citations = section.get('citations') or []
    if identifier.startswith('repo-project-') or any(str(c).startswith('github:') for c in citations):
        return False
    if identifier.startswith(('profile-project-', 'preserved-profile-project-', 'preserved-user-projects')):
        return True
    title = _heading(section.get('title', ''))
    return 'du an' in title or 'project' in title


def normalize_project_sections(sections, source_projects):
    """Use user-editable project blocks as the source of truth after generation.

    Gemini can split one project into category fragments or duplicate a project
    heading. GitHub-owned project sections remain untouched; CV-owned project
    fragments are replaced by the current editable blocks.
    """
    source_projects = [dict(section) for section in source_projects
                       if isinstance(section, dict) and section.get('content')]
    if not source_projects:
        return sections
    result = []
    insert_at = None
    for section in sections or []:
        if _is_generated_cv_project(section):
            if insert_at is None:
                insert_at = len(result)
            continue
        result.append(section)
    if insert_at is None:
        insert_at = len(result)
    existing_ids = {section.get('id') for section in result}
    canonical_projects = [section for section in source_projects
                          if section.get('id') not in existing_ids]
    result[insert_at:insert_at] = canonical_projects
    return result


def hydrate_legacy_draft(draft):
    """Fill an old draft from its immutable CV snapshot without overwriting edits."""
    if not isinstance(draft, dict) or not isinstance(draft.get('cv'), dict):
        return draft, False
    source = _structured_profile(draft['cv'])
    if not any(source.get(key) for key in ('name', 'targetRole', 'summary', 'experience',
                                           'education', 'projects', 'achievements', 'languages', 'skills')):
        return draft, False
    raw = draft.get('profile') if isinstance(draft.get('profile'), dict) else {}
    current = Profile.model_validate(raw).model_dump(mode='json')
    changed = False
    for key in ('name', 'targetRole', 'summary', 'experience', 'education', 'projects',
                'achievements', 'languages', 'skills', 'language'):
        if not raw.get(key) and source.get(key):
            current[key] = source[key]
            changed = True
    cleaned_summary = _clean_summary(current.get('summary', ''))
    if cleaned_summary != current.get('summary', ''):
        current['summary'] = cleaned_summary
        changed = True
    source_projects = _source_project_entries(draft['cv'])
    sections = list(draft.get('sections') or [])
    source_project_sections = [section for section in initial_sections(draft['cv'])
                               if section['id'].startswith('profile-project-')]
    current_project_sections = [section for section in sections
                                if section.get('id', '').startswith('profile-project-')]
    old_project_text = _join_lines(section.get('content') for section in current_project_sections)
    legacy_fragments = (source_project_sections
                        and len(current_project_sections) > len(source_project_sections)
                        and all(re.fullmatch(r'profile-project-\d+', str(section.get('id', '')))
                                for section in current_project_sections))
    project_field_was_edited = bool(legacy_fragments and raw.get('projects')
                                    and _text(raw['projects']) != old_project_text.strip())
    # Legacy two-column extraction created numbered, unedited sidebar
    # fragments as projects. Repair only when the profile still contains that
    # exact generated text; a user's subsequently edited projects are kept.
    if legacy_fragments and not project_field_was_edited:
        current['projects'] = source.get('projects', '')
        changed = True
    if len(source_projects) >= 2 and not project_field_was_edited:
        existing_projects = current.get('projects', '')
        for project in source_projects:
            project_name = project.splitlines()[0].strip() if project.splitlines() else ''
            if project_name and project_name.casefold() not in existing_projects.casefold():
                current['projects'] = _join_lines([existing_projects, project])
                existing_projects = current['projects']
                changed = True
    raw_contact = raw.get('contact') if isinstance(raw.get('contact'), dict) else {}
    source_contact = source.get('contact') if isinstance(source.get('contact'), dict) else {}
    for key in ContactDetails.model_fields:
        if not raw_contact.get(key) and source_contact.get(key):
            current['contact'][key] = source_contact[key]
            changed = True
    normalized_sections = []
    for section in sections:
        if section.get('id') == 'profile-summary' and current.get('summary'):
            if section.get('content') != current['summary']:
                section = {**section, 'content': current['summary']}
                changed = True
        if len(source_projects) >= 2 and section.get('id') == 'profile-projects':
            changed = True
            continue
        normalized_sections.append(section)
    sections = normalized_sections
    current_project_sections = [section for section in sections
                                if section.get('id', '').startswith('profile-project-')]
    source_project_names = [section['content'].splitlines()[0].strip().casefold()
                            for section in source_project_sections if section.get('content')]
    current_project_text = ' '.join(section.get('content', '').casefold()
                                    for section in current_project_sections)
    projects_need_repair = (len(current_project_sections) != len(source_project_sections)
                            or any(name not in current_project_text for name in source_project_names))
    if source_project_sections and projects_need_repair and not project_field_was_edited:
        normalized = normalize_project_sections(sections, source_project_sections)
        if normalized != sections:
            sections = normalized
            changed = True
    existing = {citation for section in sections for citation in section.get('citations', [])}
    for section in initial_sections(draft['cv']):
        if project_field_was_edited and section['id'].startswith('profile-project-'):
            continue
        same_project = section['id'].startswith('profile-project-') and any(
            section['content'].splitlines()[0].strip().casefold() == existing_section.get('content', '').splitlines()[0].strip().casefold()
            for existing_section in sections if existing_section.get('content'))
        if section['id'].startswith('profile-') and not same_project and (
                section['id'].startswith('profile-project-') or
                not any(citation in existing for citation in section['citations'])):
            if len(sections) >= 30:
                break
            sections.append(section)
            existing.update(section['citations'])
    if not changed:
        return draft, False
    return {**draft, 'profile': current, 'sections': sections, 'profile_hydrated': True}, True


def compare(source, cv):
    result = []
    for repo in source['repos']:
        for fact in repo.get('findings', []):
            aliases = ALIASES.get(fact['skill'], [fact['skill']])
            evidence = [s['id'] for s in segments(cv) if any(re.search(r'(?<!\w)' + re.escape(a) + r'(?!\w)', normalize(s['text'])) for a in aliases)]
            label = 'not_applicable' if cv is None else 'present' if evidence else 'not_found'
            if evidence and any(re.search(r'(?:\bno\b|\bnot\b|chua|khong).{0,35}(?<!\w)' + re.escape(a) + r'(?!\w)', normalize(s['text']))
                                for s in segments(cv) for a in aliases):
                label = 'needs_clarification'
            if cv is not None and not segments(cv):
                label = 'needs_clarification'
            result.append({**fact, 'repositoryId': repo['repositoryId'], 'sha': repo.get('sha'),
                'coverage': label, 'cvSources': evidence, 'reason': 'Đối chiếu tên/alias trong nội dung CV; cần người dùng xác nhận.'})
    return result


PURPOSE_TEXT = {
    'vi': {'api': 'các API', 'testing': 'kiểm thử tự động', 'database': 'thao tác cơ sở dữ liệu',
           'authentication': 'xác thực', 'caching': 'bộ nhớ đệm', 'ui': 'giao diện người dùng',
           'containerization': 'đóng gói container', 'messaging': 'xử lý bất đồng bộ qua hàng đợi thông điệp',
           'realtime': 'cập nhật thời gian thực',
           'application_logic': 'xử lý nghiệp vụ của ứng dụng'},
    'en': {'api': 'API endpoints', 'testing': 'automated tests', 'database': 'database operations',
           'authentication': 'authentication', 'caching': 'caching', 'ui': 'the user interface',
           'containerization': 'containerization', 'messaging': 'asynchronous messaging', 'realtime': 'real-time updates',
           'application_logic': 'application logic'},
}
# Sentence per application role: where a technology is applied, with areas named in the repository.
APPLICATION_TEXT = {
    'messaging': {'vi': ('Áp dụng {skill} để xử lý bất đồng bộ cho {areas}', 'Tham gia áp dụng {skill} để xử lý bất đồng bộ cho {areas}'),
                  'en': ('Applied {skill} for asynchronous messaging in {areas}',
                         'Contributed to applying {skill} for asynchronous messaging in {areas}')},
    'database': {'vi': ('Thiết kế lưu trữ dữ liệu {skill} cho {areas}', 'Tham gia thiết kế lưu trữ dữ liệu {skill} cho {areas}'),
                 'en': ('Designed {skill} data storage for {areas}', 'Contributed to designing {skill} data storage for {areas}')},
    'caching': {'vi': ('Sử dụng {skill} để lưu đệm dữ liệu cho {areas}', 'Tham gia sử dụng {skill} để lưu đệm dữ liệu cho {areas}'),
                'en': ('Used {skill} to cache data for {areas}', 'Contributed to caching data for {areas} with {skill}')},
    'authentication': {'vi': ('Áp dụng {skill} để xác thực truy cập cho {areas}',
                              'Tham gia áp dụng {skill} để xác thực truy cập cho {areas}'),
                       'en': ('Applied {skill} for authentication in {areas}',
                              'Contributed to applying {skill} for authentication in {areas}')},
    'ui': {'vi': ('Xây dựng giao diện {skill} cho {areas}', 'Tham gia xây dựng giao diện {skill} cho {areas}'),
           'en': ('Built the {skill} interface for {areas}', 'Contributed to building the {skill} interface for {areas}')},
    'testing': {'vi': ('Viết kiểm thử tự động bằng {skill} cho {areas}', 'Tham gia viết kiểm thử tự động bằng {skill} cho {areas}'),
                'en': ('Wrote automated {skill} tests for {areas}', 'Contributed automated {skill} tests for {areas}')},
    'containerization': {'vi': ('Đóng gói container cho {areas} bằng {skill}', 'Tham gia đóng gói container cho {areas} bằng {skill}'),
                         'en': ('Packaged containers for {areas} with {skill}',
                                'Contributed to packaging containers for {areas} with {skill}')},
    'realtime': {'vi': ('Áp dụng {skill} để cập nhật thời gian thực cho {areas}',
                        'Tham gia áp dụng {skill} để cập nhật thời gian thực cho {areas}'),
                 'en': ('Applied {skill} for real-time updates in {areas}', 'Contributed to applying {skill} for real-time updates in {areas}')},
}
MAX_AREAS_IN_BULLET = 8
# Bullets per repository project; facts with named areas come first, the skill list keeps the rest.
MAX_USE_BULLETS = 5
SKILL_NAMES = {'react': 'React', 'typescript': 'TypeScript', 'express': 'Express', 'fastapi': 'FastAPI',
    'django': 'Django', 'flask': 'Flask', 'spring': 'Spring', 'postgresql': 'PostgreSQL', 'mysql': 'MySQL',
    'redis': 'Redis', 'mongodb': 'MongoDB', 'pytest': 'pytest', 'jest': 'Jest', 'vitest': 'Vitest',
    'junit': 'JUnit', 'docker': 'Docker', 'python': 'Python', 'java': 'Java', 'javascript': 'JavaScript',
    'api': 'API', 'testing': 'Testing', 'database': 'Database', 'authentication': 'Authentication', 'caching': 'Caching',
    'rabbitmq': 'RabbitMQ', 'kafka': 'Kafka', 'jwt': 'JWT', 'spring-security': 'Spring Security', 'socketio': 'Socket.IO'}
# A declared dependency proves presence only; these verbs would claim implementation work.
IMPLEMENTATION_VERBS = re.compile(r'\b(xay dung|trien khai|phat trien|lap trinh|thiet ke|tao ra|viet|implement\w*|built|build\w*|'
                                  r'develop\w*|creat\w*|design\w*|wrote|written|engineer\w*)\b')
USES_TITLE = {'vi': 'Kinh nghiệm công nghệ', 'en': 'Technology experience'}


def _purposes_fallback(fact):
    if fact['level'] == 'technology':
        return ['dependency_declared']
    if fact['skill'] in PURPOSE_TEXT['en']:
        return [fact['skill']]
    return ['application_logic']


def project_groups(facts, repo_of):
    """Group confirmed facts by repository; keys are opaque and ordered by repository id."""
    groups = {}
    for fact in facts:
        repository = repo_of.get(fact['id'].removeprefix('github:'))
        if repository is not None:
            groups.setdefault(int(repository), []).append(fact)
    return [(f'repo-{index}', repository, sorted(groups[repository], key=lambda f: f['id']))
            for index, repository in enumerate(sorted(groups), 1)]


MAX_RESOURCES_IN_BULLET = 12
ADMIN_TEXT = {'vi': 'quản trị', 'en': 'administration'}
# Advisor groups login/register/refresh/... routes into one 'auth' area.
AUTH_TEXT = {'vi': 'xác thực', 'en': 'authentication'}
# Words that may surround a resource list without naming a resource themselves.
LIST_FILLER = {'cac', 'chuc', 'nang', 'module', 'phan', 'he', 'thong', 'quan', 'ly', 'api', 'apis', 'restful', 'rest',
               'the', 'of', 'and', 'va', 'management', 'features', 'feature', 'modules', 'endpoints', 'endpoint',
               'in', 'trong', 'du', 'an', 'project', 'ung', 'dung', 'application', 'dich', 'vu', 'service', 'services',
               'lieu', 'data', 'luu', 'tru', 'storage', 'nghiep', 'de', 'to', 'qua', 'via', 'through'}
# Area names may follow these cues; whatever follows must be a marked area or filler.
LIST_CUE = re.compile(r'(?:\bcho\b|\bfor\b|\bgom\b|\bincluding\b|\bnhu\b|\btrong\b|\bin\b)(.*)$')
RESOURCE_MARK = re.compile(r'\[\[([^\[\]]{1,40})\]\]')
PURPOSE_WORDS = set(re.findall(r'[a-z]+', normalize(' '.join(t for texts in PURPOSE_TEXT.values() for t in texts.values()))))


def _api_capable(fact):
    return fact['level'] in ('implementation', 'contribution') and 'dependency_declared' not in fact['purposes'] \
        and 'api' in fact['purposes']


def project_uses(facts, repo_of, project=None):
    """Model input for technology bullets: labels only, never repository names, paths or source text.

    Resource names (tour, booking, ...) come from route/controller evidence in the repository and are
    only offered when a confirmed fact shows API implementation; the model may use no other names.
    """
    repos = {repo.get('repositoryId'): repo for repo in (project or {}).get('repos', []) if isinstance(repo, dict)}
    found = {f.get('id'): f for repo in repos.values() for f in repo.get('findings', [])}
    uses = []
    for key, repository, items in project_groups(facts, repo_of):
        facts_out = [{
            'factId': fact['id'], 'skill': fact['skill'], 'level': fact['level'], 'role': fact['role'],
            'verification': fact['verification'],
            'purposes': [p for p in (found.get(fact['id'].removeprefix('github:')) or {}).get('purposes') or []
                         if p in PURPOSE_TEXT['en'] or p == 'dependency_declared'] or _purposes_fallback(fact)}
            for fact in items]
        applications = (repos.get(repository) or {}).get('applications') or {}
        for fact in facts_out:
            # Where a broker/database is applied (queue/topic/entity names); only with implementation evidence.
            entry = applications.get(fact['skill']) if isinstance(applications, dict) else None
            names = [a['name'] for a in (entry or {}).get('areas') or [] if isinstance(a, dict) and isinstance(a.get('name'), str)]
            if (names and entry.get('role') in APPLICATION_TEXT and fact['level'] in ('implementation', 'contribution')
                    and 'dependency_declared' not in fact['purposes']):
                fact['application'] = entry['role']
                fact['areas'] = names[:MAX_AREAS_IN_BULLET]
        use = {'key': key, 'facts': facts_out}
        resources = (repos.get(repository) or {}).get('resources') or {}
        names = [item['name'] for item in resources.get('items') or [] if isinstance(item, dict) and item.get('name')]
        if names and any(_api_capable(f) for f in facts_out):
            use['resources'] = names[:MAX_RESOURCES_IN_BULLET]
            use['restful'] = resources.get('httpRoutes') is True
        uses.append(use)
    return uses


def _join(values, language):
    values = list(values)
    if len(values) < 2:
        return ''.join(values)
    return ', '.join(values[:-1]) + (' và ' if language == 'vi' else ' and ') + values[-1]


def _resource_text(name, language):
    return ADMIN_TEXT[language] if name == 'admin' else AUTH_TEXT[language] if name == 'auth' else name


def _use_template(item, language, use=None):
    name = SKILL_NAMES.get(item['skill'], item['skill'])
    if item['level'] == 'technology' or item['purposes'] == ['dependency_declared']:
        return (f'{name}: được sử dụng trong dự án (khai báo trong cấu hình phụ thuộc)' if language == 'vi'
                else f'{name}: used in the project (declared as a dependency)')
    resources = (use or {}).get('resources') or []
    if resources and _api_capable(item):
        api = ('RESTful API' if (use or {}).get('restful') else 'các API') if language == 'vi' else \
              ('RESTful APIs' if (use or {}).get('restful') else 'APIs')
        listed = _join((_resource_text(r, language) for r in resources), language)
        if language == 'vi':
            return ('Tham gia xây dựng ' if item['role'] == 'partial' else 'Xây dựng ') + f'{api} cho {listed} bằng {name}'
        return ('Contributed to ' if item['role'] == 'partial' else 'Built ') + f'{api} for {listed} with {name}'
    if item.get('areas') and item.get('application') in APPLICATION_TEXT:
        sentence = APPLICATION_TEXT[item['application']][language][1 if item['role'] == 'partial' else 0]
        return sentence.format(skill=name, areas=_join((_resource_text(a, language) for a in item['areas']), language))
    texts = [PURPOSE_TEXT[language][p] for p in item['purposes'] if p in PURPOSE_TEXT[language]]
    joined = ', '.join(texts)
    if item['role'] == 'partial':
        return f'{name}: tham gia phần {joined}' if language == 'vi' else f'{name}: contributed to {joined}'
    return f'{name}: dùng cho {joined}' if language == 'vi' else f'{name}: used for {joined}'


def _line_skill(line, items):
    text = normalize(line)
    matched = [item for item in items
               if any(re.search(r'(?<!\w)' + re.escape(normalize(alias)) + r'(?!\w)', text)
                      for alias in ALIASES.get(item['skill'], [item['skill']]))]
    return matched


def _resolve_resources(line, item, use, foreign, language):
    """Unmark [[resource]] names; None when the line names a resource the repository does not show."""
    api = _api_capable(item)
    allowed = (set(use.get('resources') or []) if api else set()) | set(item.get('areas') or [])
    marked = RESOURCE_MARK.findall(line)
    if any(normalize(m).strip() not in allowed for m in marked):
        return None
    text = RESOURCE_MARK.sub(lambda m: _resource_text(normalize(m.group(1)).strip(), language), line)
    plain = normalize(text)
    if 'restful' in plain and not (api and use.get('restful')):
        return None
    # A broker or database line may not claim API work; only the API fact's line may say "API".
    if not api and re.search(r'(?<!\w)apis?(?!\w)', normalize(RESOURCE_MARK.sub(' ', line))):
        return None
    # A resource of another repository may not appear in this one's bullet.
    if any(re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', plain) for name in foreign - allowed):
        return None
    # Marked or not, a list after "cho/for/gồm/including" may hold only marked resources and the
    # closed purpose vocabulary; anything else is a feature the repository does not show.
    cue = LIST_CUE.search(normalize(RESOURCE_MARK.sub(' ', line)))
    if cue:
        rest = re.split(r'\b(?:bang|voi|with|using|su dung)\b', cue.group(1))[0]
        skill_words = set(re.findall(r'[a-z]+', normalize(' '.join(ALIASES.get(item['skill'], [item['skill']])))))
        leftover = [w for w in re.findall(r'[a-z]+', rest) if w not in LIST_FILLER | PURPOSE_WORDS | skill_words]
        if leftover:
            return None
    return text


def repo_use_sections(generated, payload, project):
    """Validate model bullets per repository and fall back to templates; no paths in the CV text.

    Every confirmed fact gets exactly one bullet. A model line is kept only when it names a fact of
    its own repository, carries no number or path, does not turn a declared dependency into
    implementation work, and names only resources found in that repository's routes/controllers.
    """
    language = payload['profile'].get('language', 'vi')
    language = language if language in PURPOSE_TEXT else 'vi'
    repo_of = {f.get('id'): repo.get('repositoryId') for repo in (project or {}).get('repos', []) for f in repo.get('findings', [])}
    uses = {use['key']: use for use in payload.get('projectUses', [])}
    every_resource = {r for use in uses.values() for r in use.get('resources') or []} | \
        {a for use in uses.values() for f in use.get('facts') or [] for a in f.get('areas') or []}
    model = {s.get('id'): s for s in generated or [] if isinstance(s, dict)}
    result = []
    for key, repository, _ in project_groups(payload['facts'], repo_of):
        use = uses.get(key)
        if not use or not use.get('facts'):
            continue
        items = use['facts']
        section = model.get('repo-uses-' + key.removeprefix('repo-')) or {}
        cited = set(section.get('citations') or []) if isinstance(section.get('citations'), list) else set()
        lines = {}
        for raw in str(section.get('content') or '').splitlines():
            line = re.sub(r'^[\s\-*•·]+', '', raw).strip()
            if not line or len(line) > 400 or re.search(r'\d|/|\\|https?:', line):
                continue
            matched = [item for item in _line_skill(RESOURCE_MARK.sub(' ', line), items) if item['factId'] in cited]
            if len(matched) != 1 or matched[0]['factId'] in lines:
                continue
            item = matched[0]
            if ((item['level'] == 'technology' or item['purposes'] == ['dependency_declared'])
                    and IMPLEMENTATION_VERBS.search(normalize(line))):
                continue
            resolved = _resolve_resources(line, item, use, every_resource, language)
            if resolved:
                lines[item['factId']] = resolved
        # Only one bullet per repository carries the resource list; templates pick the first API fact.
        api_fact = next((item['factId'] for item in items if _api_capable(item)), None)
        # Facts whose bullet names areas of the repository first, then implementation work, then
        # declared dependencies; past the cap a skill stays in the project's technology list only.
        named = lambda item: (item['factId'] == api_fact and bool(use.get('resources'))) or bool(item.get('areas'))
        kept = sorted(items, key=lambda item: (not named(item), item['factId'] != api_fact,
                                               item['level'] == 'technology'))[:MAX_USE_BULLETS]
        bullets = []
        for item in kept:
            line = lines.get(item['factId']) or _use_template(item, language, use if item['factId'] == api_fact else None)
            bullets.append('• ' + line)
        result.append({'id': f'repo-uses-{repository}', 'title': USES_TITLE[language], 'content': '\n'.join(bullets),
                       'citations': [item['factId'] for item in kept]})
    return result


def prepare(draft, model, project=None):
    profile = Profile.model_validate(draft['profile']).model_dump()
    if any(not profile[k] for k in ('name', 'targetRole')):
        raise ValueError('Bổ sung họ tên và vị trí mục tiêu.')
    available = {f['id']: f for f in compare(draft['source'], draft.get('cv'))}
    choices = [Selection.model_validate(s) for s in draft['selections']]
    if len({s.id for s in choices}) != len(choices) or any(s.id not in available for s in choices):
        raise ValueError('Lựa chọn bằng chứng không hợp lệ.')
    confirmed = {s.id for s in choices if s.role in ('mine', 'partial')}
    for skill in profile['skills']:
        if skill['source'] == 'github':
            fact = available.get(skill['evidenceId'])
            if skill['evidenceId'] not in confirmed or not fact or fact['skill'] != skill['name']:
                raise ValueError('Kỹ năng GitHub không còn lựa chọn bằng chứng tương ứng.')
    facts = [{'id': 'github:' + s.id, 'skill': available[s.id]['skill'], 'level': available[s.id]['level'], 'role': s.role,
              'verification': 'user_confirmed' if available[s.id]['level'] == 'technology' else 'repository_evidence',
              'implementationVerified': available[s.id]['level'] in ('implementation', 'contribution')}
             for s in choices if s.role in ('mine', 'partial') and available[s.id]['level'] in ('technology', 'implementation', 'contribution')]
    repo_of = {s.id: available[s.id]['repositoryId'] for s in choices}
    payload = {'purpose': 'cv_builder', 'provider': 'gemini', 'model': model, 'promptVersion': 5,
        'profile': {k: v for k, v in profile.items() if k not in ('accentColor', 'photoData')}, 'facts': facts, 'cv': segments(draft.get('cv')),
        # Labels only: repository names, ids, paths and source text are attached locally after generation.
        'projectUses': project_uses(facts, repo_of, project),
        # Repository names and links are rendered into a local project section
        # after generation; keep them out of the provider payload.
        'currentSections': [section for section in draft['sections'] if not section['id'].startswith('repo-project-')],
        'inputVersion': draft['version']}
    if len(canonical(payload).encode()) > 60000:
        raise ValueError('Dữ liệu vượt giới hạn; giảm nội dung trước khi gửi.')
    return payload


def validate_sections(value, payload, allow_owner_project_text=False):
    result = Document(sections=value).model_dump()['sections']
    sources = {s['id']: s['text'] for s in payload['cv']}
    sources.update({f['id']: canonical(f) for f in payload['facts']})
    sources.update({'user:' + k: v if isinstance(v, str) else canonical(v)
                    for k, v in payload['profile'].items()})
    # ``user:custom`` is emitted by the Builder's add-section control. It is
    # explicitly user-authored, so it is a valid provenance marker even though
    # it is not a profile field sent to the model.
    sources['user:custom'] = 'user-authored custom section'
    # Drafts created before the v2 citation namespace used the raw parser
    # source id (or ``source:<id>``) instead of ``cv:<id>``.  Keep old drafts
    # readable only when the alias resolves to an exact source that is still
    # present in this owner-bound payload; never invent evidence for a missing
    # source.
    for section in result:
        resolved = []
        for citation in section['citations']:
            if citation in sources:
                resolved.append(citation)
                continue
            candidates = []
            if citation.startswith(('source:', 'cv_source:')):
                candidates.append('cv:' + citation.split(':', 1)[1])
            elif ':' not in citation:
                candidates.append('cv:' + citation)
            if citation.startswith(('profile:', 'user_profile:')):
                candidates.append('user:' + citation.split(':', 1)[1])
            resolved.append(next((candidate for candidate in candidates if candidate in sources), citation))
        section['citations'] = resolved
    if len({s['id'] for s in result}) != len(result) or sum(len(s['content']) for s in result) > 40000:
        raise ValueError('Invalid sections')
    for section in result:
        if any(c not in sources for c in section['citations']):
            raise ValueError('Unknown citation')
        evidence = ' '.join(sources[c] for c in section['citations'])
        numbers = lambda s: set(re.findall(r'\d+(?:[.,]\d+)?', s))
        owner_project = (section['id'].startswith(('repo-project-', 'repo-uses-')) or
                         ('user:projects' in section['citations'] and
                          (section['id'] == 'profile-projects' or
                           section['id'].startswith(('profile-project-',
                                                    'preserved-profile-project-',
                                                    'preserved-user-projects')))))
        owner_authored = 'user:custom' in section['citations']
        if not (owner_authored or (allow_owner_project_text and owner_project)) and numbers(section['content']) - numbers(evidence):
            raise ValueError('Unsupported numeric claim')
    return result
