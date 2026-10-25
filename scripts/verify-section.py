#!/usr/bin/env python3
"""Verify the invariants an architectural section can silently break.

A section's claim is that **the drawing is to scale**: a grade line is the
datum, storeys stack away from it upward and downward, and each storey's clear
height is its measured value times one declared scale. Every way of breaking
that claim still renders cleanly, so the checker recomputes the building from
what each mark declares:

1. DATUM: one ``data-section`` group declares ``data-scale``, ``data-unit``,
   ``data-slab``, ``data-grade`` and ``data-walls``; one horizontal
   ``data-role="grade"`` line sits at the grade and runs past both walls.
2. STOREYS: each ``data-storey`` rect is ``data-value`` times the scale tall.
   Storeys above grade stack upward from the grade line, storeys below stack
   downward from the grade slab, each separated by exactly one slab.
3. ROOMS: each ``data-room`` stands on its storey's floor, is its own value
   times the scale tall, and the rooms of a storey tile its width without
   overlap. A storey is as tall as its tallest room, so the storey value must
   equal the largest room value. A ``data-slack-of`` mark declares the
   storey value minus the room value and sits in the headroom over that room.
4. LEVELS: the grade and every storey's far floor line carry one
   ``data-level-of`` marker whose value is the signed running total from the
   datum, drawn at the line it names and printed (``+48``, ``±0``, ``−248``).
5. PRINTED VALUES: room and detail-part labels print their declared name and
   value; the title block prints the declared total, which must equal the sum
   of every storey.
6. SCALE BAR: its segments tile ``data-length`` times the scale.
7. DETAIL: at most one ``data-detail`` circle, centred in the room it names,
   joined by a horizontal leader that leaves the circle and ends on the inset.
   The inset's parts stack without gaps, are ``value x scale x data-enlarge``
   tall, and sum to the room they enlarge.
8. BLUEPRINT (optional): a ``data-role="blueprint"`` layer is aria-hidden and
   clipped shut by default (so exports and no-CSS renders show the ink), and
   every ``data-dim-of`` dimension states the value of what it names.
9. FOCAL AND BUDGET: at most one focal room; at most 8 storeys, 4 rooms per
   storey and 4 detail parts.
10. NO TRANSFORMS: no ``transform`` or ``style`` attribute inside the SVG.

Usage:
    python3 scripts/verify-section.py --all
    python3 scripts/verify-section.py skills/inkline/assets/example-section.html

Exit: 0 clean, 1 findings, 2 usage.
"""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = ROOT / "skills/inkline/assets"
TOL = 0.5
MAX_STOREYS, MAX_ROOMS, MAX_PARTS = 8, 4, 4


class Node:
    def __init__(self, tag: str, attrs: dict[str, str], parent: "Node | None"):
        self.tag, self.attrs, self.parent = tag, attrs, parent
        self.children: list[Node] = []
        self.text: list[str] = []

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()

    def content(self) -> str:
        return "".join(self.text) + "".join(c.content() for c in self.children)

    def num(self, name: str) -> float | None:
        try:
            return float(self.attrs[name])
        except (KeyError, ValueError):
            return None


VOID = {"meta", "link", "br", "img", "input", "hr", "source"}


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: (v or "") for k, v in attrs}, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, {k: (v or "") for k, v in attrs}, self.cur))

    def handle_endtag(self, tag):
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def handle_data(self, data):
        self.cur.text.append(data)


def near(a: float | None, b: float | None) -> bool:
    return a is not None and b is not None and abs(a - b) <= TOL


def box(node: Node):
    return tuple(node.num(k) for k in ("x", "y", "width", "height"))


def level_text(value: float) -> str:
    v = int(value) if value == int(value) else value
    return "±0" if v == 0 else (f"+{v}" if v > 0 else f"−{-v}")


def fmt(value: float) -> str:
    return str(int(value)) if value == int(value) else f"{value:g}"


def verify_source(source: str) -> list[str]:
    tree = Tree()
    tree.feed(source)
    svgs = [n for n in tree.root.walk() if n.tag == "svg"]
    if not svgs:
        return ["no <svg> element"]
    svg = svgs[0]
    nodes = list(svg.walk())
    errors: list[str] = []

    for n in nodes:
        for bad in ("transform", "style"):
            if bad in n.attrs:
                errors.append(f"<{n.tag}> carries a {bad} attribute; section marks are verified in place")

    sections = [n for n in nodes if "data-section" in n.attrs]
    if len(sections) != 1:
        return errors + [f"expected one data-section group, found {len(sections)}"]
    sec = sections[0]
    scale, slab, grade = sec.num("data-scale"), sec.num("data-slab"), sec.num("data-grade")
    unit = sec.attrs.get("data-unit", "")
    try:
        wall0, wall1 = (float(v) for v in sec.attrs.get("data-walls", "").split())
    except ValueError:
        return errors + ["data-section must declare data-walls as two numbers"]
    if not scale or scale <= 0 or slab is None or grade is None or not unit:
        return errors + ["data-section must declare a positive data-scale, data-slab, data-grade and data-unit"]

    # 1. datum
    grades = [n for n in nodes if n.attrs.get("data-role") == "grade"]
    if len(grades) != 1:
        errors.append(f"expected one data-role=\"grade\" line, found {len(grades)}")
    else:
        g = grades[0]
        x1, y1, x2, y2 = (g.num(k) for k in ("x1", "y1", "x2", "y2"))
        if not (near(y1, grade) and near(y2, grade)):
            errors.append(f"grade line is not horizontal at the declared grade y={fmt(grade)}")
        elif None in (x1, x2) or min(x1, x2) >= wall0 or max(x1, x2) <= wall1:
            errors.append("grade line must run past both section walls")

    # 2. storeys
    storeys = [n for n in nodes if "data-storey" in n.attrs and n.tag == "rect" and "data-room" not in n.attrs]
    by_id = {s.attrs["data-storey"]: s for s in storeys}
    if len(by_id) != len(storeys):
        errors.append("two storeys share one data-storey id")
    if not storeys:
        return errors + ["a section needs at least one storey"]
    if len(storeys) > MAX_STOREYS:
        errors.append(f"{len(storeys)} storeys exceed the budget of {MAX_STOREYS}; split the section")
    up, down = grade, grade + slab
    run = {"above": 0.0, "below": 0.0}
    expected_levels = {"grade": (0.0, grade)}
    for s in storeys:
        sid, side, value = s.attrs["data-storey"], s.attrs.get("data-side"), s.num("data-value")
        x, y, w, h = box(s)
        if side not in ("above", "below") or value is None or value <= 0 or None in (x, y, w, h):
            errors.append(f"storey {sid}: needs data-side above|below, a positive data-value and a box")
            continue
        if not near(h, value * scale):
            errors.append(f"storey {sid}: height {fmt(h)} is not {fmt(value)} {unit} x scale {fmt(scale)}")
        if side == "above":
            if not near(y + h, up):
                errors.append(f"storey {sid}: floor at y={fmt(y + h)}, expected y={fmt(up)} (one slab above the storey below)")
            up = y - slab
            run["above"] += value
            expected_levels[sid] = (run["above"], up)
        else:
            if not near(y, down):
                errors.append(f"storey {sid}: ceiling at y={fmt(y)}, expected y={fmt(down)} (one slab below the storey above)")
            run["below"] += value
            expected_levels[sid] = (-run["below"], y + h)
            down = y + h + slab

    # 3. rooms and slack
    rooms = [n for n in nodes if "data-room" in n.attrs]
    room_by_id = {r.attrs["data-room"]: r for r in rooms}
    focal = [r for r in rooms if r.attrs.get("data-focal") == "true"]
    if len(focal) > 1:
        errors.append(f"{len(focal)} focal rooms; a section has at most one")
    for sid, s in by_id.items():
        mine = [r for r in rooms if r.attrs.get("data-storey") == sid]
        if not mine:
            errors.append(f"storey {sid}: has no rooms")
            continue
        if len(mine) > MAX_ROOMS:
            errors.append(f"storey {sid}: {len(mine)} rooms exceed the budget of {MAX_ROOMS}")
        sx, sy, sw, sh = box(s)
        values = [r.num("data-value") or 0 for r in mine]
        if not near(max(values), s.num("data-value")):
            errors.append(f"storey {sid}: value {fmt(s.num('data-value') or 0)} is not its tallest room ({fmt(max(values))})")
        spans = []
        for r in mine:
            rid, rv = r.attrs["data-room"], r.num("data-value")
            x, y, w, h = box(r)
            if rv is None or None in (x, y, w, h):
                errors.append(f"room {rid}: needs data-value and a box")
                continue
            if not near(h, rv * scale):
                errors.append(f"room {rid}: height {fmt(h)} is not {fmt(rv)} {unit} x scale {fmt(scale)}")
            if not near(y + h, sy + sh):
                errors.append(f"room {rid}: does not stand on the floor of storey {sid}")
            if x < sx - TOL or x + w > sx + sw + TOL or y < sy - TOL:
                errors.append(f"room {rid}: leaves storey {sid}")
            spans.append((x, x + w, rid))
        spans.sort()
        for (a0, a1, a), (b0, b1, b) in zip(spans, spans[1:]):
            if a1 > b0 + TOL:
                errors.append(f"rooms {a} and {b} overlap in storey {sid}")
        if spans and not near(sum(b - a for a, b, _ in spans), sw):
            errors.append(f"storey {sid}: rooms do not tile its width")
    for mark in (n for n in nodes if "data-slack-of" in n.attrs):
        rid = mark.attrs["data-slack-of"]
        r = room_by_id.get(rid)
        s = by_id.get(r.attrs.get("data-storey", "")) if r else None
        if not r or not s:
            errors.append(f"slack mark names unknown room {rid}")
            continue
        want = (s.num("data-value") or 0) - (r.num("data-value") or 0)
        if not near(mark.num("data-value"), want):
            errors.append(f"slack over {rid}: declares {fmt(mark.num('data-value') or 0)}, the headroom is {fmt(want)}")
        mx, my, mw, mh = box(mark)
        rx, ry, rw, rh = box(r)
        if None in (mx, my, mw, mh) or my < s.num("y") - TOL or my + mh > ry + TOL or mx < rx - TOL or mx + mw > rx + rw + TOL:
            errors.append(f"slack over {rid}: does not sit in the headroom over its room")

    # 4. levels
    levels = {n.attrs["data-level-of"]: n for n in nodes if "data-level-of" in n.attrs}
    for of, (value, y) in expected_levels.items():
        lv = levels.pop(of, None)
        if lv is None:
            errors.append(f"level marker for {of} is missing")
            continue
        if not near(lv.num("data-value"), value):
            errors.append(f"level {of}: declares {fmt(lv.num('data-value') or 0)}, the running total is {fmt(value)}")
        if not near(lv.num("data-y"), y):
            errors.append(f"level {of}: drawn at y={lv.attrs.get('data-y')}, its floor line is y={fmt(y)}")
        for line in (c for c in lv.walk() if c.tag == "line"):
            if not (near(line.num("y1"), y) and near(line.num("y2"), y)):
                errors.append(f"level {of}: extension line is off its floor line")
        if level_text(value) not in lv.content():
            errors.append(f"level {of}: does not print {level_text(value)}")
    for of in levels:
        errors.append(f"level marker for unknown storey {of}")

    # 5. printed values and total
    labels = {n.attrs["data-label-of"]: n for n in nodes if "data-label-of" in n.attrs}
    values = {n.attrs["data-value-of"]: n for n in nodes if "data-value-of" in n.attrs}
    parts = [n for n in nodes if "data-detail-part" in n.attrs]
    for mark, key in [(r, r.attrs["data-room"]) for r in rooms] + [(p, p.attrs["data-detail-part"]) for p in parts]:
        name, val = mark.attrs.get("data-name", ""), mark.num("data-value")
        if key not in labels or name not in labels[key].content():
            errors.append(f"{key}: no label prints its name {name!r}")
        if val is None or key not in values or f"{fmt(val)} {unit}" not in values[key].content():
            errors.append(f"{key}: no label prints its value {fmt(val or 0)} {unit}")
    total = run["above"] + run["below"]
    blocks = [n for n in nodes if n.attrs.get("data-role") == "title-block"]
    for tb in blocks:
        if not near(tb.num("data-total"), total):
            errors.append(f"title block declares {tb.attrs.get('data-total')}, the storeys sum to {fmt(total)}")
        elif f"{fmt(total)} {unit}" not in tb.content():
            errors.append(f"title block does not print {fmt(total)} {unit}")

    # 6. scale bar
    for bar in (n for n in nodes if n.attrs.get("data-role") == "scale-bar"):
        segs = sorted((box(r) for r in bar.walk() if r.tag == "rect"), key=lambda b: b[0] or 0)
        length = bar.num("data-length")
        if not segs or length is None or None in segs[0]:
            errors.append("scale bar needs data-length and segment rects")
            continue
        for a, b in zip(segs, segs[1:]):
            if not near(a[0] + a[2], b[0]):
                errors.append("scale bar segments do not abut")
        if not near(segs[-1][0] + segs[-1][2] - segs[0][0], length * scale):
            errors.append(f"scale bar is not {fmt(length)} {unit} x scale {fmt(scale)} long")

    # 7. detail
    details = [n for n in nodes if "data-detail" in n.attrs]
    if len(details) > 1:
        errors.append(f"{len(details)} detail callouts; a section has at most one")
    for d in details[:1]:
        letter, rid = d.attrs["data-detail"], d.attrs.get("data-detail-of", "")
        room = room_by_id.get(rid)
        cx, cy, r = d.num("cx"), d.num("cy"), d.num("r")
        if room is None or None in (cx, cy, r):
            errors.append(f"detail {letter}: must be a circle on a declared room")
            continue
        rx, ry, rw, rh = box(room)
        if not (rx <= cx <= rx + rw and ry <= cy <= ry + rh):
            errors.append(f"detail {letter}: circle is not centred in room {rid}")
        insets = [n for n in nodes if n.attrs.get("data-detail-inset") == letter]
        if len(insets) != 1:
            errors.append(f"detail {letter}: expected one inset, found {len(insets)}")
            continue
        enlarge = insets[0].num("data-enlarge")
        mine = [p for p in parts if p.parent is insets[0] or insets[0] in ancestors(p)]
        if not enlarge or enlarge <= 0 or not mine:
            errors.append(f"detail {letter}: inset needs data-enlarge and parts")
            continue
        if len(mine) > MAX_PARTS:
            errors.append(f"detail {letter}: {len(mine)} parts exceed the budget of {MAX_PARTS}")
        if not near(sum(p.num("data-value") or 0 for p in mine), room.num("data-value")):
            errors.append(f"detail {letter}: parts sum to {fmt(sum(p.num('data-value') or 0 for p in mine))}, "
                          f"room {rid} is {fmt(room.num('data-value') or 0)}")
        for a, b in zip(mine, mine[1:]):
            if not near(a.num("y") + a.num("height"), b.num("y")) or not near(a.num("x"), b.num("x")):
                errors.append(f"detail {letter}: parts {a.attrs['data-detail-part']} and {b.attrs['data-detail-part']} do not stack")
        for p in mine:
            if not near(p.num("height"), (p.num("data-value") or 0) * scale * enlarge):
                errors.append(f"detail {letter}: part {p.attrs['data-detail-part']} is not value x scale x {fmt(enlarge)} tall")
        inset_x = mine[0].num("x")
        leaders = [n for n in nodes if n.attrs.get("data-role") == "detail-leader"]
        m = re.fullmatch(r"\s*M\s*([-\d.]+)[\s,]+([-\d.]+)\s*H\s*([-\d.]+)\s*", leaders[0].attrs.get("d", "")) if len(leaders) == 1 else None
        if not m:
            errors.append(f"detail {letter}: needs one horizontal leader path (M x y H x)")
        else:
            lx0, ly, lx1 = (float(v) for v in m.groups())
            if not (near(ly, cy) and near(lx0, cx + r) and near(lx1, inset_x)):
                errors.append(f"detail {letter}: leader must leave the circle at its right edge and end on the inset")

    # 8. blueprint
    known = {k: v.num("data-value") for k, v in by_id.items()}
    known.update({k: v.num("data-value") for k, v in room_by_id.items()})
    known.update({p.attrs["data-detail-part"]: p.num("data-value") for p in parts})
    known.update(above=run["above"], below=run["below"], total=total)
    clips = {n.attrs.get("id"): n for n in nodes if n.tag == "clippath"}
    for bp in (n for n in nodes if n.attrs.get("data-role") == "blueprint"):
        if bp.attrs.get("aria-hidden") != "true":
            errors.append("blueprint layer must be aria-hidden; its facts are already printed on the ink")
        ref = re.fullmatch(r"url\(#([^)]+)\)", bp.attrs.get("clip-path", ""))
        clip = clips.get(ref.group(1)) if ref else None
        shut = clip is not None and any(c.tag == "rect" and (c.num("width") == 0 or c.num("height") == 0) for c in clip.walk())
        if not shut:
            errors.append("blueprint layer must be clipped shut by default (a zero-size clipPath), so exports show the ink")
        for dim in (n for n in bp.walk() if "data-dim-of" in n.attrs):
            of, value = dim.attrs["data-dim-of"], dim.num("data-value")
            if of not in known:
                errors.append(f"blueprint dimension names unknown {of}")
            elif not near(value, known[of]):
                errors.append(f"blueprint dimension {of}: states {fmt(value or 0)}, the drawing says {fmt(known[of] or 0)}")
            elif fmt(value) not in dim.content():
                errors.append(f"blueprint dimension {of}: does not print {fmt(value)}")
    return errors


def ancestors(node: Node):
    while node.parent is not None:
        node = node.parent
        yield node


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify that a section is drawn to its declared scale.")
    parser.add_argument("paths", nargs="*", help="section example HTML files")
    parser.add_argument("--all", action="store_true", help="check every shipped example-section*.html")
    args = parser.parse_args()
    paths = [Path(p) for p in args.paths]
    if args.all:
        paths += sorted(ASSET_DIR.glob("example-section*.html"))
        if not paths:
            print("FAIL section: --all found no example-section*.html under the skill assets")
            return 1
    if not paths:
        parser.print_usage(sys.stderr)
        return 2
    failed = False
    for path in paths:
        if not path.is_file():
            print(f"FAIL {path}: no such file")
            failed = True
            continue
        findings = verify_source(path.read_text(encoding="utf-8"))
        if findings:
            failed = True
            print(f"FAIL {path}")
            for finding in findings:
                print(f"  - {finding}")
    if failed:
        return 1
    print(f"OK section: {len(paths)} file(s) drawn to scale from one datum, levels and details reconcile")
    return 0


if __name__ == "__main__":
    sys.exit(main())
