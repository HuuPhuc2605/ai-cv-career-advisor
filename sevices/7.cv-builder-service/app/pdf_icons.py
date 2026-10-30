"""Local vector icon set for print: no emoji, remote assets or icon fonts."""
import unicodedata

from reportlab.lib import colors
from reportlab.platypus import Flowable

BLUE = colors.HexColor('#094CB2')


def section_kind(title: str, section_id: str = '') -> str:
    text = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode().casefold()
    identifier = section_id.casefold()
    # profile-project-* is a project section, not a generic profile section.
    # Otherwise each source CV project receives its own repeated heading.
    if identifier.startswith(('profile-project-', 'profile-projects',
                              'preserved-profile-project-', 'preserved-user-projects')):
        return 'project'
    aliases = (
        ('education', ('hoc van', 'education', 'academic')),
        ('work', ('kinh nghiem', 'experience', 'employment')),
        ('award', ('thanh tich', 'hoat dong', 'giai thuong', 'achievement', 'award', 'activit', 'certif', 'chung chi')),
        ('languages', ('ngoai ngu', 'languages', 'language proficiency')),
        ('skills', ('ky nang', 'skills')),
        ('profile', ('gioi thieu', 'summary', 'introduction', 'about')),
        ('project', ('du an', 'project')),
    )
    for kind, words in aliases:
        if any(word in text for word in words) or identifier.startswith(('preserved-user-' + kind, kind)):
            return kind
    if identifier.startswith('repo-project-'):
        return 'project'
    return 'document'


class SectionIcon(Flowable):
    """Consistent 24-unit drawing, scaled to section or contact-row size."""
    def __init__(self, kind: str, size: float = 25, badge: bool = True, color=BLUE):
        super().__init__()
        self.kind, self.badge = kind, badge
        self.color = color
        self.width = self.height = size

    def draw(self):
        c = self.canv
        c.saveState()
        c.scale(self.width / 24, self.height / 24)
        c.setFillColor(self.color)
        if self.badge:
            c.circle(12, 12, 11.5, fill=1, stroke=0)
        c.setStrokeColor(colors.white if self.badge else self.color)
        c.setFillColor(colors.white if self.badge else self.color)
        c.setLineWidth(1.25)
        c.setLineCap(1)
        c.setLineJoin(1)

        def lines(points, close=False, fill=False):
            path = c.beginPath()
            path.moveTo(*points[0])
            for point in points[1:]:
                path.lineTo(*point)
            if close:
                path.close()
            c.drawPath(path, stroke=1, fill=int(fill))

        kind = self.kind
        if kind == 'work':
            c.roundRect(5, 6, 14, 10, 1.2, stroke=1, fill=0)
            lines([(9, 16), (9, 19), (15, 19), (15, 16)])
            lines([(5, 12), (10, 10), (14, 10), (19, 12)])
            c.line(12, 9, 12, 12)
        elif kind == 'education':
            lines([(4, 14), (12, 18), (20, 14), (12, 10)], close=True)
            lines([(7, 12), (7, 8), (12, 6), (17, 8), (17, 12)])
            c.line(20, 14, 20, 8)
            c.circle(20, 7, .65, fill=1, stroke=0)
        elif kind in ('project', 'code'):
            lines([(8, 16), (4, 12), (8, 8)])
            lines([(16, 16), (20, 12), (16, 8)])
            c.line(14, 18, 10, 6)
        elif kind == 'award':
            lines([(8, 18), (16, 18), (15, 10), (12, 8), (9, 10)], close=True)
            lines([(8, 16), (5, 16), (5, 13), (9, 11)])
            lines([(16, 16), (19, 16), (19, 13), (15, 11)])
            c.line(12, 8, 12, 5)
            c.line(8, 5, 16, 5)
        elif kind == 'languages':
            c.roundRect(4, 10, 11, 8, 2, fill=0, stroke=1)
            lines([(7, 10), (6, 7), (10, 10)])
            lines([(17, 15), (20, 15), (20, 6), (17, 6), (18, 3), (14, 6), (11, 6)])
            c.line(7, 14, 12, 14)
        elif kind == 'skills':
            # Circuit: technical skills, distinct from project code brackets.
            c.roundRect(8, 8, 8, 8, 1, fill=0, stroke=1)
            c.rect(10.5, 10.5, 3, 3, fill=0, stroke=1)
            for position in (9, 12, 15):
                c.line(position, 5, position, 8)
                c.line(position, 16, position, 19)
                c.line(5, position, 8, position)
                c.line(16, position, 19, position)
        elif kind == 'tools':
            lines([(6, 18), (6, 14), (10, 10), (16, 4), (19, 7), (13, 13), (13, 17), (10, 20), (10, 16), (8, 16), (6, 18)], close=True)
        elif kind == 'email':
            c.roundRect(4, 6, 16, 12, 1, fill=0, stroke=1)
            lines([(4, 17), (12, 11), (20, 17)])
        elif kind == 'phone':
            lines([(6, 20), (10, 16), (8, 13), (11, 9), (14, 7), (17, 9), (21, 5), (18, 3), (13, 4), (7, 9), (3, 16), (4, 19)], close=True)
        elif kind == 'address':
            path = c.beginPath()
            path.moveTo(12, 3)
            path.curveTo(8, 8, 5, 12, 5, 15)
            path.curveTo(5, 24, 19, 24, 19, 15)
            path.curveTo(19, 12, 16, 8, 12, 3)
            c.drawPath(path, stroke=1, fill=0)
            c.circle(12, 15, 2.5, stroke=1, fill=0)
        elif kind == 'github':
            # Repository branch graph; recognisable without a trademark font.
            for x, y in ((7, 18), (17, 18), (7, 5)):
                c.circle(x, y, 2, stroke=1, fill=0)
            c.line(7, 7, 7, 16)
            lines([(17, 16), (17, 12), (7, 9)])
        elif kind == 'linkedin':
            c.circle(6, 17, 1, stroke=0, fill=1)
            c.line(6, 6, 6, 13)
            c.line(11, 6, 11, 13)
            path = c.beginPath()
            path.moveTo(11, 10)
            path.curveTo(11, 16, 18, 15, 18, 10)
            path.lineTo(18, 6)
            c.drawPath(path, stroke=1)
        elif kind == 'website':
            c.circle(12, 12, 8, stroke=1, fill=0)
            c.ellipse(8, 4, 16, 20, stroke=1, fill=0)
            c.line(4, 12, 20, 12)
        elif kind == 'contact':
            c.roundRect(5, 4, 15, 16, 1, stroke=1, fill=0)
            c.circle(12.5, 14, 2, stroke=1, fill=0)
            c.roundRect(9, 7, 7, 3, 1.5, stroke=1, fill=0)
            c.line(3, 8, 6, 8)
            c.line(3, 16, 6, 16)
        elif kind == 'profile':
            c.circle(12, 16, 3, fill=0, stroke=1)
            c.roundRect(6, 5, 12, 6, 3, fill=0, stroke=1)
        else:
            lines([(6, 3), (18, 3), (18, 16), (13, 21), (6, 21)], close=True)
            lines([(13, 21), (13, 16), (18, 16)])
            c.line(9, 12, 15, 12)
            c.line(9, 8, 15, 8)
        c.restoreState()
