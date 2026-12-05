"""Per-document colors; never mutate shared state while rendering requests."""
from dataclasses import dataclass
import re
from reportlab.lib import colors


@dataclass(frozen=True)
class Palette:
    accent: colors.Color
    heading: colors.Color
    pale: colors.Color
    rule: colors.Color


def palette(value='#094CB2') -> Palette:
    if not isinstance(value, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value):
        raise ValueError('Invalid CV color')
    chosen = colors.HexColor(value)
    def blend(color, other, amount):
        return colors.Color(*(a * (1 - amount) + b * amount for a, b in zip(color.rgb(), other.rgb())))
    def luminance(color):
        channels = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in color.rgb()]
        return sum(a*b for a, b in zip(channels, (.2126, .7152, .0722)))
    accent = chosen
    # Preserve chosen hue while keeping white icons and colored text legible.
    while 1.05 / (luminance(accent) + .05) < 4.5:
        accent = blend(accent, colors.black, .08)
    return Palette(accent, blend(accent, colors.black, .24),
                   blend(chosen, colors.white, .91), blend(chosen, colors.white, .72))
