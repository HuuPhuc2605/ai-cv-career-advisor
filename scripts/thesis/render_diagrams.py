from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Diagram" / "rendered"
FONT = Path(r"C:\Windows\Fonts\times.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\timesbd.ttf")

ACTIVITY_SIZES = {
    "activity-account-management": (927, 1154),
    "activity-admin-audit": (803, 1045),
    "activity-advisor-chat": (721, 1803),
    "activity-authentication": (973, 2008),
    "activity-cv-builder-export": (802, 1342),
    "activity-cv-matching": (734, 1421),
    "activity-data-deletion": (842, 1326),
    "activity-document-processing": (767, 1461),
    "activity-github-evidence": (802, 2019),
    "activity-github-link": (803, 1245),
    "activity-history": (662, 1131),
    "activity-public-demo": (610, 1038),
    "activity-workflow-orchestration": (1048, 1552),
}

SEQUENCE_SIZES = {
    "sequence-account-management": (1472, 1349),
    "sequence-admin-audit": (1522, 834),
    "sequence-advisor-chat": (1472, 1079),
    "sequence-authentication": (1472, 1262),
    "sequence-cv-builder-export": (1522, 914),
    "sequence-cv-matching": (1972, 1354),
    "sequence-data-deletion": (1522, 914),
    "sequence-document-processing": (2222, 1207),
    "sequence-github-evidence": (1722, 1415),
    "sequence-github-link": (1222, 854),
    "sequence-history": (1472, 1019),
    "sequence-public-demo": (1091, 706),
    "sequence-workflow-orchestration": (1724, 1129),
}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else FONT
    return ImageFont.truetype(str(path), max(8, int(size)))


def clean_text(value: str | None) -> str:
    value = html.unescape(value or "")
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    value = re.sub(r"<[^>]+>", "", value)
    value = value.replace("&nbsp;", " ")
    return re.sub(r"[ \t]+", " ", value).strip()


def style_value(style: str, key: str, default: str) -> str:
    match = re.search(rf"(?:^|;){re.escape(key)}=([^;]+)", style or "")
    return match.group(1) if match else default


def color(value: str, default: str) -> str:
    if not value or value in {"none", "default"} or "light-dark" in value:
        return default
    return value


def wrap_text(text: str, fnt: ImageFont.FreeTypeFont, max_width: int) -> str:
    if not text:
        return ""
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        words = paragraph.split()
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if line and fnt.getlength(candidate) > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
    return "\n".join(lines)


def parse_file(path: Path):
    root = ET.parse(path).getroot()
    vertices: dict[str, dict] = {}
    edges: list[dict] = []
    max_x = max_y = 0.0
    for cell in root.iter("mxCell"):
        geom = cell.find("mxGeometry")
        if geom is None:
            continue
        x = float(geom.get("x", 0) or 0)
        y = float(geom.get("y", 0) or 0)
        w = float(geom.get("width", 0) or 0)
        h = float(geom.get("height", 0) or 0)
        max_x = max(max_x, x + w)
        max_y = max(max_y, y + h)
        data = {
            "id": cell.get("id", ""),
            "text": clean_text(cell.get("value")),
            "style": cell.get("style", ""),
            "box": (x, y, w, h),
        }
        if cell.get("vertex") == "1":
            vertices[data["id"]] = data
        elif cell.get("edge") == "1":
            points: list[tuple[float, float]] = []
            arr = geom.find("Array")
            if arr is not None:
                for p in arr.findall("mxPoint"):
                    points.append((float(p.get("x", 0)), float(p.get("y", 0))))
            source_point = geom.find("mxPoint[@as='sourcePoint']")
            target_point = geom.find("mxPoint[@as='targetPoint']")
            edges.append({
                "id": data["id"],
                "text": data["text"],
                "style": data["style"],
                "source": cell.get("source"),
                "target": cell.get("target"),
                "points": points,
                "source_point": (float(source_point.get("x")), float(source_point.get("y"))) if source_point is not None else None,
                "target_point": (float(target_point.get("x")), float(target_point.get("y"))) if target_point is not None else None,
            })
            for px, py in points:
                max_x = max(max_x, px)
                max_y = max(max_y, py)
            for point in (edges[-1]["source_point"], edges[-1]["target_point"]):
                if point is not None:
                    max_x = max(max_x, point[0])
                    max_y = max(max_y, point[1])
    return vertices, edges, max(max_x, 1), max(max_y, 1)


def anchor(box: tuple[float, float, float, float], style: str, source: bool) -> tuple[float, float]:
    x, y, w, h = box
    key_x = "exitX" if source else "entryX"
    key_y = "exitY" if source else "entryY"
    try:
        ex = float(style_value(style, key_x, "0.5"))
        ey = float(style_value(style, key_y, "0.5"))
    except ValueError:
        ex, ey = 0.5, 0.5
    return x + ex * w, y + ey * h


def path_for(edge: dict, vertices: dict[str, dict]) -> list[tuple[float, float]]:
    if edge["source"] in vertices:
        start = anchor(vertices[edge["source"]]["box"], edge["style"], True)
    else:
        start = edge["source_point"] or (0, 0)
    if edge["target"] in vertices:
        end = anchor(vertices[edge["target"]]["box"], edge["style"], False)
    else:
        end = edge["target_point"] or (0, 0)
    return [start, *edge["points"], end]


def sx_sy(x: float, y: float, sx: float, sy: float, pad_x: int, pad_y: int) -> tuple[int, int]:
    return int(pad_x + x * sx), int(pad_y + y * sy)


def arrow(draw: ImageDraw.ImageDraw, a: tuple[int, int], b: tuple[int, int], fill: str, open_arrow: bool, width: int) -> None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = max((dx * dx + dy * dy) ** 0.5, 1)
    ux, uy = dx / length, dy / length
    size = max(5, width * 3)
    left = (int(b[0] - ux * size - uy * size * 0.55), int(b[1] - uy * size + ux * size * 0.55))
    right = (int(b[0] - ux * size + uy * size * 0.55), int(b[1] - uy * size - ux * size * 0.55))
    if open_arrow:
        draw.line([left, b, right], fill=fill, width=width)
    else:
        draw.polygon([b, left, right], fill=fill)


def draw_label(draw: ImageDraw.ImageDraw, text: str, x: int, y: int, fnt: ImageFont.FreeTypeFont, max_width: int, anchor_mode: str = "mm") -> None:
    if not text:
        return
    wrapped = wrap_text(text, fnt, max_width)
    bbox = draw.multiline_textbbox((0, 0), wrapped, font=fnt, spacing=2, align="center")
    pad = 3
    w, h = bbox[2] - bbox[0] + pad * 2, bbox[3] - bbox[1] + pad * 2
    if anchor_mode == "mm":
        xy = (x - w // 2, y - h // 2)
    else:
        xy = (x, y)
    draw.rectangle([xy[0], xy[1], xy[0] + w, xy[1] + h], fill="white")
    draw.multiline_text((xy[0] + pad, xy[1] + pad), wrapped, font=fnt, fill="black", spacing=2, align="center")


def render(path: Path, size: tuple[int, int]) -> Path:
    vertices, edges, max_x, max_y = parse_file(path)
    width, height = size
    pad_x, pad_y = max(18, width // 35), max(18, height // 45)
    sx = (width - 2 * pad_x) / max_x
    sy = (height - 2 * pad_y) / max_y
    scale = min(sx, sy)
    canvas = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(canvas)
    edge_width = max(1, int(2 * scale))

    # Draw connectors first so every connector terminates beneath the shape border.
    for edge in edges:
        pts = path_for(edge, vertices)
        scaled = [sx_sy(x, y, sx, sy, pad_x, pad_y) for x, y in pts]
        style = edge["style"]
        stroke = color(style_value(style, "strokeColor", "#4f5b66"), "#4f5b66")
        dashed = style_value(style, "dashed", "0") == "1"
        no_arrow = style_value(style, "endArrow", "block") == "none"
        for a, b in zip(scaled, scaled[1:]):
            if dashed:
                draw.line([a, b], fill=stroke, width=edge_width, joint="curve")
            else:
                draw.line([a, b], fill=stroke, width=edge_width, joint="curve")
        if len(scaled) >= 2 and not no_arrow:
            open_arrow = style_value(style, "endArrow", "block") in {"open", "classic"}
            arrow(draw, scaled[-2], scaled[-1], stroke, open_arrow, edge_width)

        if edge["text"]:
            # Sequence labels sit above their row; activity labels sit beside the first segment.
            if path.name.startswith("sequence-"):
                x = (scaled[0][0] + scaled[-1][0]) // 2
                y = min(scaled[0][1], scaled[-1][1]) - max(12, int(13 * scale))
                draw_label(draw, edge["text"], x, y, font(12 * scale), max(170, int(width * 0.42)))
            else:
                a, b = scaled[0], scaled[1] if len(scaled) > 1 else scaled[0]
                x, y = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2 - max(8, int(8 * scale))
                draw_label(draw, edge["text"], x, y, font(11 * scale), max(90, int(width * 0.3)))

    # Draw vertices after connectors to prevent any line from sitting on a box.
    for vertex in vertices.values():
        x, y, w, h = vertex["box"]
        x1, y1 = sx_sy(x, y, sx, sy, pad_x, pad_y)
        x2, y2 = sx_sy(x + w, y + h, sx, sy, pad_x, pad_y)
        style = vertex["style"]
        fill = color(style_value(style, "fillColor", "#dae8fc"), "#dae8fc")
        stroke = color(style_value(style, "strokeColor", "#6c8ebf"), "#6c8ebf")
        kind = "diamond" if "rhombus" in style else "ellipse" if "ellipse" in style else "actor" if "uml.actor" in style else "box"
        if kind == "diamond":
            mid_x, mid_y = (x1 + x2) // 2, (y1 + y2) // 2
            draw.polygon([(mid_x, y1), (x2, mid_y), (mid_x, y2), (x1, mid_y)], fill=fill, outline=stroke)
        elif kind == "ellipse":
            draw.ellipse([x1, y1, x2, y2], fill=fill, outline=stroke, width=max(1, int(scale)))
        elif kind == "actor":
            draw.ellipse([x1 + (x2 - x1) // 2 - 8, y1 + 2, x1 + (x2 - x1) // 2 + 8, y1 + 18], fill=fill, outline=stroke)
            draw.line([(x1 + x2) // 2, y1 + 18, (x1 + x2) // 2, y2 - 15], fill=stroke, width=max(1, int(scale)))
            draw.line([(x1 + x2) // 2, y1 + 28, x1 + 20, y1 + 45], fill=stroke, width=max(1, int(scale)))
            draw.line([(x1 + x2) // 2, y1 + 28, x2 - 20, y1 + 45], fill=stroke, width=max(1, int(scale)))
            draw.line([(x1 + x2) // 2, y2 - 15, x1 + 20, y2 - 2], fill=stroke, width=max(1, int(scale)))
            draw.line([(x1 + x2) // 2, y2 - 15, x2 - 20, y2 - 2], fill=stroke, width=max(1, int(scale)))
        else:
            radius = max(4, int(8 * scale)) if "rounded=1" in style else 0
            draw.rounded_rectangle([x1, y1, x2, y2], radius=radius, fill=fill, outline=stroke, width=max(1, int(scale)))
        if vertex["text"]:
            fnt = font(13 * scale, "fontStyle=1" in style or vertex["id"] == "title")
            text = wrap_text(vertex["text"], fnt, max(35, x2 - x1 - 14))
            bbox = draw.multiline_textbbox((0, 0), text, font=fnt, spacing=2, align="center")
            tx = (x1 + x2 - (bbox[2] - bbox[0])) // 2
            ty = (y1 + y2 - (bbox[3] - bbox[1])) // 2
            draw.multiline_text((tx, ty), text, font=fnt, fill="black", spacing=2, align="center")

    OUT.mkdir(parents=True, exist_ok=True)
    output = OUT / f"{path.stem}.png"
    canvas.save(output, "PNG", optimize=True)
    return output


def main() -> None:
    outputs = []
    for name, size in ACTIVITY_SIZES.items():
        outputs.append(render(ROOT / "Diagram" / "Activity" / f"{name}.drawio", size))
    for name, size in SEQUENCE_SIZES.items():
        outputs.append(render(ROOT / "Diagram" / "Sequences" / f"{name}.drawio", size))
    print(f"Rendered {len(outputs)} diagrams to {OUT}")


if __name__ == "__main__":
    main()
