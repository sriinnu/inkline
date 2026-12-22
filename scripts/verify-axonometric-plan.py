#!/usr/bin/env python3
"""Check that an axonometric plan draws the boxes it declares, in an order that reads true.

<g data-axo-plan data-origin="x y"> holds one plate, the boxes standing on it, rooms and
name tags; references/type-axonometric-plan.md states the contract. The projection is the
one verify-exploded.py checks with, not the builder's.
"""
import importlib
import sys
from collections import Counter
from dataclasses import dataclass
from itertools import combinations, permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # for runs under `python -I`
import chartcheck as cc

vx = importlib.import_module("verify-exploded")
TOL = vx.TOL
TRUNK = 8  # a tree canopy stands this far above the plate on its trunk


@dataclass
class Box:
    tag: cc.Tag
    who: str
    rect: tuple[float, ...]
    z: float
    h: float


def rect_of(tag: cc.Tag, who: str, report: cc.Report) -> tuple[float, ...] | None:
    rect = vx.numbers(tag.get("data-rect"), 5)
    if rect is None:
        report(tag, f"{who} data-rect must be 5 numbers; it declares {tag.get('data-rect')!r}")
    return rect


def overlap(a, b) -> bool:
    """Two (x0, y0, x1, y1, ...) rectangles that share area."""
    return a[0] < b[2] - TOL and b[0] < a[2] - TOL and a[1] < b[3] - TOL and b[1] < a[3] - TOL


def behind(a, b) -> bool:
    return a[2] <= b[0] + 1e-6 or a[3] <= b[1] + 1e-6


def read_boxes(figure: cc.Tag, origin, report: cc.Report) -> list[Box]:
    boxes = []
    for tag in vx.below(figure):
        if tag.name != "g" or "data-box" not in tag:
            continue
        who = tag.get("data-name") or f"the {tag.get('data-kind', 'box')} with data-rect {tag.get('data-rect')!r}"
        rect = rect_of(tag, who, report)
        values = vx.attributes(tag, ("data-z", "data-h"), who, report)
        if rect and values:
            boxes.append(Box(tag, who, rect, *values))
            vx.check_silhouette(tag, origin, rect, values[0], values[0] + values[1], who, report)
    return boxes


def check_footing(boxes: list[Box], plate, top: float, report: cc.Report) -> None:
    for box in boxes:
        stands = top + (TRUNK if box.tag.get("data-kind") == "tree" else 0)
        if abs(box.z - stands) > TOL:
            report(box.tag, f"{box.who} declares z {box.z:g}; it must stand on the plate top at z {stands:g}")
        x0, y0, x1, y1, _ = box.rect
        if x0 < plate[0] - TOL or y0 < plate[1] - TOL or x1 > plate[2] + TOL or y1 > plate[3] + TOL:
            report(box.tag, f"{box.who} stands outside the plate: {box.rect[:4]} against {plate[:4]}")
    for one, two in combinations(boxes, 2):
        if overlap(one.rect, two.rect):
            report(two.tag, f"{one.who} and {two.who} overlap on the plate")


def check_paint_order(boxes: list[Box], origin, report: cc.Report) -> None:
    """Whatever is behind on screen is painted first."""
    screen = {}
    for box in boxes:
        xs, ys = zip(*vx.silhouette_poly(origin, box.rect, box.z, box.z + box.h))
        screen[box.tag] = min(xs), min(ys), max(xs), max(ys)
    for (i, far), (j, near) in permutations(enumerate(boxes), 2):
        hides = overlap(screen[far.tag], screen[near.tag])
        if i > j and hides and behind(far.rect, near.rect) and not behind(near.rect, far.rect):
            report(far.tag, f"{far.who} is behind {near.who} but painted after it")


def read_tags(drawing, figure: cc.Tag, origin, report: cc.Report) -> list:
    """(name, tag element, plan point, backing rectangle) for each name tag."""
    found = []
    for group in vx.below(figure):
        if group.name != "g" or group.get("data-role") != "tag":
            continue
        at = vx.numbers(group.get("data-at"), 3)
        back, text = vx.first(group, "rect"), vx.first(group, "text", "name")
        if at is None or back is None or text is None:
            report(group, "a tag needs data-at with 3 numbers, a backing rect, and a data-role=name text")
            continue
        name = drawing.shown.get(text, "").strip()
        sides = vx.attributes(back, ("x", "y", "width", "height"), f"tag {name!r}", report)
        if not sides:
            continue
        x, y, width, height = sides
        px, py = origin[0] + at[0] - at[1], origin[1] + (at[0] + at[1]) / 2 - at[2]
        if abs(x + width / 2 - px) > TOL or abs(y - (py - 16)) > TOL:
            report(back, f"tag {name!r} is drawn with its top centre at ({x + width / 2:g}, {y:g}); "
                         f"its plan point projects to ({px:.2f}, {py:.2f}), which puts it at ({px:.2f}, {py - 16:.2f})")
        if len(name.split()) > 2:
            report(text, f"tag {name!r} has {len(name.split())} words; keep tags to one or two")
        if group.get("data-name") != name:
            report(text, f"the tag shows {name!r}, which disagrees with its data-name {group.get('data-name')!r}")
        found.append((name, group, at, (x, y, x + width, y + height)))
    return found


def check_tags(drawing, figure: cc.Tag, boxes: list[Box], origin, top: float, report: cc.Report) -> None:
    tags = read_tags(drawing, figure, origin, report)
    for (one, _, _, area), (two, group, _, other) in combinations(tags, 2):
        if overlap(area, other):
            report(group, f"tags {one!r} and {two!r} overlap")

    # What a tag may name: a room, standing on the floor, or a building, standing on its roof.
    named, places = [], {}
    for room in vx.below(figure):
        if room.name != "g" or "data-room" not in room:
            continue
        name = room.get("data-name")
        if not name:
            report(room, "a data-room group has no data-name")
            continue
        named.append(name)
        rect = rect_of(room, f"room {name!r}", report)
        if rect:
            places[name] = rect, top, "room"
    for box in boxes:
        if box.tag.get("data-kind") == "building":
            name = box.tag.get("data-name", "")
            named.append(name)
            places[name] = box.rect, box.z + box.h, "roof"

    count = Counter(name for name, *_ in tags)
    for name in named:
        if count[name] != 1:
            report(figure, f"{name!r} has {count[name]} tags; each room or building gets exactly one")
    for name, group, at, _ in tags:
        if name not in named:
            report(group, f"tag {name!r} names no room or building")
        if name not in places:
            continue
        rect, z, where = places[name]
        inside = rect[0] + TOL < at[0] < rect[2] - TOL and rect[1] + TOL < at[1] < rect[3] - TOL
        if not inside or abs(at[2] - z) > TOL:
            report(group, f"tag {name!r} declares data-at {at}; it must sit inside its {where} {rect[:4]} at z {z:g}")


def claims(page: cc.Page) -> bool:
    return True  # a file named for this check that has no plan is a finding, not a skip


def inspect(page: cc.Page, report: cc.Report) -> None:
    drawing = vx.Drawing(page.path, page.source)
    figures = drawing.all("g", having="data-axo-plan")
    if len(figures) != 1:
        report(None, f"expected one <g data-axo-plan>; found {len(figures)}")
        return
    figure = figures[0]
    origin = vx.numbers(figure.get("data-origin"), 2)
    if origin is None:
        report(figure, f"data-origin must be 2 numbers; the figure declares {figure.get('data-origin')!r}")
        return
    everything = [figure, *vx.below(figure)]
    for tag in everything:
        for attr in ("transform", "style"):
            if attr in tag:
                report(tag, f"<{tag.name}> carries {attr}={tag.get(attr)!r}; position comes from projected coordinates")

    plates = [t for t in everything if t.name == "g" and "data-plate" in t]
    if len(plates) != 1:
        report(figure, f"expected one <g data-plate>; found {len(plates)}")
        return
    plate = rect_of(plates[0], "the plate", report)
    thickness = vx.attributes(plates[0], ("data-t",), "the plate", report)
    if not plate or not thickness:
        return
    top = thickness[0]
    vx.check_silhouette(plates[0], origin, plate, 0, top, "the plate", report)

    boxes = read_boxes(figure, origin, report)
    check_footing(boxes, plate, top, report)
    check_paint_order(boxes, origin, report)
    check_tags(drawing, figure, boxes, origin, top, report)
    focal = [t for t in everything if t.name == "g" and "data-focal" in t]
    if len(focal) > 1:
        report(focal[1], f"{len(focal)} focal elements; the accent goes on one room or building")


def main(argv: list[str]) -> int:
    if "--all" in argv:
        shipped = sorted(cc.EXAMPLES.glob("example-axonometric-plan*.html"))
        argv = [a for a in argv if a != "--all"] + [str(p) for p in shipped]
    return cc.run("axonometric plan", claims, inspect, "the drawing matches the declared boxes", argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
