"""A4 editorial CV: selectable Unicode text and local vector artwork only."""
import os
import base64
import re
from html import escape
from io import BytesIO
from pathlib import Path
from threading import Lock

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.utils import ImageReader

from app.pdf_icons import BLUE, SectionIcon, section_kind
from app.pdf_theme import palette

_lock = Lock()
NAVY = colors.HexColor('#123C70')
PALE = colors.HexColor('#E7EBFF')
INK = colors.HexColor('#182433')
MUTED = colors.HexColor('#506174')
RULE = PALE
PAGE_MARGIN = 24
LEFT_WIDTH = 174
RIGHT_WIDTH = A4[0] - 2 * PAGE_MARGIN - LEFT_WIDTH
CONTENT_HEIGHT = A4[1] - 2 * PAGE_MARGIN


class CvColumns(Table):
    def split(self, available_width, available_height):
        parts = super().split(available_width, available_height)
        if not parts and available_height > 64:
            # Platypus can refuse a split within the last line's padding.
            # Back up by one line rather than losing the whole document.
            parts = super().split(available_width, available_height - 18)
        return parts


class Portrait(Flowable):
    def __init__(self, photo, theme):
        super().__init__()
        self.photo, self.theme = photo, theme
        self.width, self.height = LEFT_WIDTH - 28, 116

    def draw(self):
        c, x, y, radius = self.canv, self.width / 2, 62, 47
        c.saveState()
        path = c.beginPath()
        path.circle(x, y, radius)
        c.clipPath(path, stroke=0)
        c.setFillColor(self.theme.rule)
        c.circle(x, y, radius, stroke=0, fill=1)
        if self.photo:
            image = ImageReader(BytesIO(base64.b64decode(self.photo.split(',', 1)[1], validate=True)))
            width, height = image.getSize()
            scale = 2 * radius / min(width, height)
            c.drawImage(image, x - width * scale / 2, y - height * scale / 2,
                        width * scale, height * scale, mask='auto')
        else:
            c.setFillColor(self.theme.heading)
            c.circle(x, y + 12, 13, stroke=0, fill=1)
            c.roundRect(x - 27, y - 42, 54, 36, 16, stroke=0, fill=1)
        c.restoreState()


class LanguageBar(Flowable):
    """Visualise only explicit CEFR/native labels, never infer proficiency."""
    def __init__(self, level, theme):
        super().__init__()
        self.level, self.theme, self.height = level, theme, 12

    def wrap(self, available_width, available_height):
        self.width = available_width
        return self.width, self.height

    def draw(self):
        self.canv.setFillColor(self.theme.rule)
        self.canv.roundRect(0, 4, self.width, 4, 2, stroke=0, fill=1)
        self.canv.setFillColor(self.theme.accent)
        self.canv.roundRect(0, 4, self.width * self.level / 6, 4, 2, stroke=0, fill=1)


def _table(document: dict, font_size: float, section_gap: float) -> Table:
    theme = palette((document.get('profile') or {}).get('accentColor', '#094CB2'))
    BLUE, NAVY, PALE, RULE = theme.accent, theme.heading, theme.pale, theme.rule
    base = ParagraphStyle('body', fontName='CVBuilder', fontSize=font_size,
                          leading=font_size * 1.47, textColor=NAVY, splitLongWords=True, spaceAfter=5)
    side = ParagraphStyle('sidebar', parent=base, fontSize=font_size - 1,
                          leading=(font_size - 1) * 1.5, textColor=NAVY)
    small = ParagraphStyle('note', parent=side, fontSize=8, leading=11.5, textColor=MUTED)
    name_style = ParagraphStyle('name', parent=base, fontName='CVBuilderBold', fontSize=27, leading=33, textColor=BLUE, spaceAfter=6)
    role_style = ParagraphStyle('role', parent=base, fontName='CVBuilderBold', fontSize=12, leading=17, textColor=BLUE, spaceAfter=13)
    title_style = ParagraphStyle('section', parent=base, fontName='CVBuilderBold', fontSize=12, leading=17, textColor=NAVY)
    side_title = ParagraphStyle('sidebar-title', parent=base, fontName='CVBuilderBold', fontSize=10.2, leading=14, textColor=NAVY)
    project_style = ParagraphStyle('project', parent=base, fontName='CVBuilderBold', fontSize=font_size + .5,
                                   leading=font_size * 1.5, textColor=BLUE, spaceAfter=5)

    def para(value, style=base):
        text = str(value or '').strip()
        return Paragraph(escape(text).replace('\n', '<br/>'), style) if text else None

    def heading(title, icon, sidebar=False):
        width = LEFT_WIDTH - 28 if sidebar else RIGHT_WIDTH - 32
        size = 23 if sidebar else 26
        table = Table([[SectionIcon(icon, size, color=BLUE), para(title, side_title if sidebar else title_style)]],
                      colWidths=[size + 7, width - size - 7], hAlign='LEFT')
        style = [('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                 ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                 ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]
        if not sidebar:
            style.append(('LINEBELOW', (1, 0), (1, 0), .5, RULE))
        table.setStyle(TableStyle(style))
        table.keepWithNext = True
        return table

    profile = document.get('profile') or {}
    def label(vi, en):
        return en if profile.get('language') == 'en' else vi

    contact = profile.get('contact') or {}
    if isinstance(contact, str):
        contact = {'other': contact}
    sidebar = [Portrait(profile.get('photoData', ''), theme)]
    contact_labels = [('phone', 'Điện thoại', 'Phone'), ('email', 'Email', 'Email'),
                      ('address', 'Địa chỉ', 'Location'), ('github', 'GitHub', 'GitHub'),
                      ('linkedin', 'LinkedIn', 'LinkedIn'), ('website', 'Website', 'Website'),
                      ('other', 'Liên hệ khác', 'Other contact')]
    present = [(key, label(vi, en), str(contact.get(key) or '').strip()) for key, vi, en in contact_labels
               if str(contact.get(key) or '').strip()]
    if present:
        sidebar.append(heading(label('Thông tin liên hệ', 'Contact'), 'contact', True))
        for key, title, value in present:
            row = Table([[SectionIcon(key, 14, badge=False, color=BLUE), para(f'{title}: {value}', side)]],
                        colWidths=[20, LEFT_WIDTH - 48], hAlign='LEFT')
            row.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 1),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 7)]))
            sidebar.append(row)
    skills = profile.get('skills') or []
    if skills:
        sidebar.extend([Spacer(1, 12), heading(label('Kỹ năng', 'Skills'), 'skills', True)])
    categories = [('programming_language', 'Ngôn ngữ lập trình', 'Programming languages', 'code'),
                  ('framework_technology', 'Framework & Công nghệ', 'Frameworks & Technology', 'skills'),
                  ('tool_other', 'Công cụ & Khác', 'Tools & Other', 'tools')]
    for category, vi, en, icon in categories:
        selected = [skill for skill in skills if skill.get('category') == category and skill.get('name')]
        if selected:
            sidebar.extend([Spacer(1, 8), para(label(vi, en), side_title)])
        for skill in selected:
            text = str(skill['name'])
            if skill.get('source') == 'github' and skill.get('activityMonths'):
                text += label(f" · {int(skill['activityMonths'])} tháng có dấu vết",
                              f" · {int(skill['activityMonths'])} observed months")
            sidebar.append(para('• ' + text, side))
    if profile.get('languages'):
        sidebar.extend([Spacer(1, 12), heading(label('Ngoại ngữ', 'Languages'), 'languages', True)])
        for language in profile['languages'].splitlines():
            if not language.strip():
                continue
            sidebar.append(para(language, side))
            explicit = re.search(r'\b(A1|A2|B1|B2|C1|C2)\b', language, re.I)
            level = ['A1','A2','B1','B2','C1','C2'].index(explicit[1].upper()) + 1 if explicit else None
            if re.search(r'\b(bản ngữ|native)\b', language, re.I):
                level = 6
            if level:
                sidebar.append(LanguageBar(level, theme))
    if any(skill.get('source') == 'github' and skill.get('activityMonths') for skill in skills):
        sidebar.extend([Spacer(1, 12), para(label(
            'Số tháng có dấu vết trong commit/PR đã đọc; không phải thời gian làm việc hoặc kinh nghiệm nghề nghiệp.',
            'Months with evidence in reviewed commits/PRs; not employment duration or professional experience.'), small)])
    main = []
    for key, style in (('name', name_style), ('targetRole', role_style)):
        value = para(profile.get(key), style)
        if value:
            main.append(value)
    if profile.get('headlineDetails'):
        pill = Table([[para(profile['headlineDetails'], side)]], colWidths=[RIGHT_WIDTH - 32], cornerRadii=[12]*4)
        pill.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), PALE),
                                 ('BOX', (0,0), (-1,-1), .5, RULE),
                                 ('LEFTPADDING', (0,0), (-1,-1), 10),
                                 ('TOPPADDING', (0,0), (-1,-1), 6),
                                 ('BOTTOMPADDING', (0,0), (-1,-1), 6)]))
        main.append(pill)
    sections = document.get('sections') or []
    specs = [('summary', 'Giới thiệu bản thân', 'Introduction', 'profile'),
             ('experience', 'Kinh nghiệm làm việc', 'Work experience', 'work'),
             ('education', 'Học vấn', 'Education', 'education'),
             ('projects', 'Dự án nổi bật', 'Featured projects', 'project'),
             ('achievements', 'Thành tích & Hoạt động', 'Achievements & Activities', 'award')]
    blocks = []
    for key, vi, en, kind in specs:
        represented = any(str(s.get('content') or '').strip() and (
            'user:' + key in (s.get('citations') or [])
            or str(s.get('content') or '').strip() == str(profile.get(key) or '').strip()) for s in sections)
        if profile.get(key) and not represented:
            blocks.append((label(vi, en), kind, str(profile[key])))
    for section in sections:
        title, content = str(section.get('title') or '').strip(), str(section.get('content') or '').strip()
        if not title or not content:
            continue
        kind = section_kind(title, str(section.get('id') or ''))
        if (skills and kind == 'skills') or (profile.get('languages') and kind == 'languages'):
            continue
        blocks.append((title, kind, content))
    previous = None
    for title, kind, content in blocks:
        if kind != 'project' or previous != (title, kind):
            main.extend([Spacer(1, section_gap), heading(title, kind)])
        else:
            main.append(Spacer(1, 10))
        if kind == 'project' and '\n' in content:
            first, rest = content.split('\n', 1)
            tile = Table([[SectionIcon('project', 40, color=BLUE)]], colWidths=[62], rowHeights=[60], cornerRadii=[6]*4)
            tile.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
                                     ('ALIGN',(0,0),(-1,-1),'CENTER')]))
            details = [para(first, project_style)]
            for line in rest.splitlines():
                if not line.strip():
                    continue
                if re.match(r'^(Công nghệ|Công nghệ / công cụ|Technologies|Technologies / tools|Ngôn ngữ|Languages):', line, re.I):
                    # Inline color chips retain the exact source text and order.
                    details.append(Paragraph('<font backColor="' + PALE.hexval() + '">' + escape(line) + '</font>', side))
                else:
                    details.append(para(line))
            entry = Table([[tile, details]], colWidths=[74, RIGHT_WIDTH - 106], splitInRow=1)
            entry.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),
                                      ('RIGHTPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
            main.append(entry)
        elif kind in ('work', 'education', 'profile'):
            lines = content.splitlines()
            date_index = next((i for i, line in enumerate(lines) if re.fullmatch(
                r'\s*(?:\d{1,2}/)?\d{4}\s*[–—-]\s*(?:(?:\d{1,2}/)?\d{4}|[Hh]iện tại|[Pp]resent)\s*', line)), None)
            if kind != 'profile' and date_index is not None:
                dates = lines.pop(date_index)
                body = Table([[para(dates, side), para('\n'.join(lines))]], colWidths=[78, RIGHT_WIDTH - 110], splitInRow=1)
                body.setStyle(TableStyle([('LINEAFTER',(0,0),(0,0),.8,RULE),('VALIGN',(0,0),(-1,-1),'TOP')]))
            else:
                body = Table([[para(content)]], colWidths=[RIGHT_WIDTH - 32], splitInRow=1,
                             cornerRadii=[8]*4 if kind == 'profile' else None)
            body.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),10),('RIGHTPADDING',(0,0),(-1,-1),8),
                                     ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),
                                     ('LINEBEFORE',(0,0),(0,0),.8,RULE)] +
                                    ([('BACKGROUND',(0,0),(-1,-1),PALE)] if kind == 'profile' else [])))
            main.append(body)
        else:
            main.append(para(content))
        previous = (title, kind)
    if not main:
        main.append(para(label('Chưa có nội dung bổ sung.', 'No additional content.')))
    table = CvColumns([[sidebar, main]], colWidths=[LEFT_WIDTH, RIGHT_WIDTH], hAlign='LEFT', splitByRow=0, splitInRow=1)
    table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (0, -1), 14), ('RIGHTPADDING', (0, 0), (0, -1), 14),
        ('LEFTPADDING', (1, 0), (1, -1), 18), ('RIGHTPADDING', (1, 0), (1, -1), 14),
        ('TOPPADDING', (0, 0), (-1, -1), 18), ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
    ]))
    return table


def _page(canvas, doc, theme=None, english=False):
    """Page-level background extends to the bottom even when content is short."""
    canvas.saveState()
    theme = theme or palette()
    canvas.setFillColor(theme.pale)
    canvas.rect(PAGE_MARGIN, PAGE_MARGIN, LEFT_WIDTH, A4[1] - 2 * PAGE_MARGIN, fill=1, stroke=0)
    canvas.setStrokeColor(theme.rule)
    canvas.setLineWidth(.5)
    left, right = PAGE_MARGIN + LEFT_WIDTH + 18, A4[0] - PAGE_MARGIN
    footer = 'Thank you for taking the time to review my CV!' if english else 'Cảm ơn bạn đã dành thời gian xem CV của tôi!'
    canvas.setFont('CVBuilder', 6.5)
    center = (left + right) / 2
    half = pdfmetrics.stringWidth(footer, 'CVBuilder', 6.5) / 2
    canvas.line(left, PAGE_MARGIN, center - half - 8, PAGE_MARGIN)
    canvas.line(center + half + 8, PAGE_MARGIN, right, PAGE_MARGIN)
    canvas.setFillColor(theme.accent)
    canvas.drawCentredString(center, PAGE_MARGIN - 2, footer)
    canvas.setFillColor(MUTED)
    canvas.setFont('CVBuilder', 7)
    canvas.drawRightString(A4[0] - PAGE_MARGIN, 13, str(doc.page).zfill(2))
    canvas.restoreState()


def render(document: dict) -> bytes:
    path = Path(os.environ.get('CV_BUILDER_FONT', str(Path(__file__).parent / 'assets' / 'NotoSans-Regular.ttf')))
    with _lock:
        if 'CVBuilder' not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont('CVBuilder', str(path)))
        if 'CVBuilderBold' not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont('CVBuilderBold', str(Path(__file__).parent / 'assets' / 'NotoSans-Bold.ttf')))
    table = _table(document, 10.5, 10)
    width = LEFT_WIDTH + RIGHT_WIDTH
    if CONTENT_HEIGHT < table.wrap(width, CONTENT_HEIGHT)[1] <= CONTENT_HEIGHT + 40:
        for gap in (8, 6):
            candidate = _table(document, 10.5, gap)
            if candidate.wrap(width, CONTENT_HEIGHT)[1] <= CONTENT_HEIGHT:
                table = candidate
                break
    # Enlarge short documents only while they stay on one page. Bound spacing
    # so minimal profiles keep honest white space rather than giant empty rows.
    if table.wrap(width, CONTENT_HEIGHT)[1] <= CONTENT_HEIGHT:
        for gap in (10, 16, 22, 28):
            candidate = _table(document, 11, gap)
            if candidate.wrap(width, CONTENT_HEIGHT)[1] <= CONTENT_HEIGHT * .97:
                table = candidate
    buffer = BytesIO()
    doc = BaseDocTemplate(buffer, pagesize=A4, rightMargin=PAGE_MARGIN, leftMargin=PAGE_MARGIN,
                          topMargin=PAGE_MARGIN, bottomMargin=PAGE_MARGIN, title='CV', author='', allowSplitting=1)
    frame = Frame(PAGE_MARGIN, PAGE_MARGIN, width, CONTENT_HEIGHT,
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    theme = palette((document.get('profile') or {}).get('accentColor', '#094CB2'))
    english = (document.get('profile') or {}).get('language') == 'en'
    doc.addPageTemplates(PageTemplate(id='cv', frames=[frame], onPage=lambda canvas, doc: _page(canvas, doc, theme, english)))
    doc.build([table])
    return buffer.getvalue()
