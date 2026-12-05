from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / ".tools" / "drawio" / "rendered"
OUTPUT = ROOT / "Diagram" / "rendered" / "final"
FONT = Path(r"C:\Windows\Fonts\times.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\timesbd.ttf")


def fnt(size: int, bold: bool = False):
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT), size)


def centered(draw: ImageDraw.ImageDraw, box, text: str, font, fill="black"):
    x1, y1, x2, y2 = box
    bbox = draw.textbbox((0, 0), text, font=font)
    x = x1 + (x2 - x1 - (bbox[2] - bbox[0])) // 2
    y = y1 + (y2 - y1 - (bbox[3] - bbox[1])) // 2
    draw.text((x, y), text, font=font, fill=fill)


def fix_use_case_overview():
    source = SOURCE / "UseCase" / "use-case-overview.png"
    image = Image.open(source).convert("RGB")
    draw = ImageDraw.Draw(image)
    # Match the pale system-boundary background used in the source diagram.
    boundary = (234, 244, 251)
    draw.rectangle((690, 12, 1385, 57), fill=boundary)
    centered(draw, (690, 12, 1385, 57), "Use Case Diagram tổng quát - CVision", fnt(23, True))
    draw.rectangle((980, 180, 1500, 260), fill=boundary)
    centered(draw, (980, 180, 1500, 260), "<<include>> Đăng ký/xác minh hoặc khôi phục mật khẩu", fnt(11), fill="black")
    draw.rectangle((1660, 282, 2077, 354), fill="white")
    centered(draw, (1660, 282, 2077, 354), "SMTP/Email Provider", fnt(17, True))
    out = OUTPUT / "use-case-overview.png"
    image.save(out, "PNG", optimize=True)
    return out


def fix_context():
    source = SOURCE / "C4" / "C1-Context Diagram, C2-Container Diagram.png"
    image = Image.open(source).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.rectangle((1080, 642, 1340, 686), fill="white")
    centered(draw, (1080, 642, 1340, 686), "SMTP/Email Provider", fnt(17, True))
    out = OUTPUT / "C1-Context Diagram, C2-Container Diagram.png"
    image.save(out, "PNG", optimize=True)
    return out


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    print(fix_use_case_overview())
    print(fix_context())


if __name__ == "__main__":
    main()
