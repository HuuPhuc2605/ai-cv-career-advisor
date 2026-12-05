from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def anchor(box, style, source):
    x, y, w, h = box
    kx, ky = ("exitX", "exitY") if source else ("entryX", "entryY")
    try:
        px = float(re.search(rf"(?:^|;){kx}=([^;]+)", style).group(1))
        py = float(re.search(rf"(?:^|;){ky}=([^;]+)", style).group(1))
    except (AttributeError, ValueError):
        px = py = 0.5
    return x + px * w, y + py * h


def between(a, b, value):
    return min(a, b) <= value <= max(a, b)


def segment_hits_box(a, b, box):
    x, y, w, h = box
    left, right, top, bottom = x, x + w, y, y + h
    if a[0] == b[0]:
        return left < a[0] < right and between(a[1], b[1], top) and between(a[1], b[1], bottom)
    if a[1] == b[1]:
        return top < a[1] < bottom and between(a[0], b[0], left) and between(a[0], b[0], right)
    return False


def crossings(path: Path):
    root = ET.parse(path).getroot()
    boxes, edges = {}, []
    for cell in root.iter("mxCell"):
        geom = cell.find("mxGeometry")
        if geom is None:
            continue
        box = (float(geom.get("x", 0) or 0), float(geom.get("y", 0) or 0), float(geom.get("width", 0) or 0), float(geom.get("height", 0) or 0))
        if cell.get("vertex") == "1":
            boxes[cell.get("id")] = box
        elif cell.get("edge") == "1":
            array = geom.find("Array")
            points = [] if array is None else [(float(p.get("x", 0)), float(p.get("y", 0))) for p in array.findall("mxPoint")]
            edges.append((cell, points))
    found = []
    for cell, points in edges:
        source, target = cell.get("source"), cell.get("target")
        if source not in boxes or target not in boxes:
            continue
        route = [anchor(boxes[source], cell.get("style", ""), True), *points, anchor(boxes[target], cell.get("style", ""), False)]
        for other, box in boxes.items():
            if other in {source, target, "title"}:
                continue
            if any(segment_hits_box(a, b, box) for a, b in zip(route, route[1:])):
                found.append((cell.get("id"), other))
    return found


def main():
    files = sorted((ROOT / "Diagram" / "Activity").glob("*.drawio"))
    issues = {str(path): crossings(path) for path in files}
    issues = {path: values for path, values in issues.items() if values}
    print(f"activity_files={len(files)} crossing_pairs={sum(len(v) for v in issues.values())}")
    for path, values in issues.items():
        print(path, values)
    raise SystemExit(1 if issues else 0)


if __name__ == "__main__":
    main()
