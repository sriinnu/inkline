#!/usr/bin/env python3
"""Check that an exploded axonometric view draws the boxes it declares.

<g data-exploded data-origin="x y" data-gap> holds parts
<g data-part data-name data-rect="x0 y0 x1 y1 r" data-z data-t data-level>. Every part is
reprojected with iso(x, y, z) = [x - y, (x + y) / 2 - z] and compared with its
data-role=silhouette path, then levels, gaps, labels, trace lines and lifts are checked.
references/type-exploded.md states the contract. The projection is written out here, not
imported from the builder, so that the builder cannot vouch for itself.

verify-axonometric-plan.py imports the projection and the parser from this file.
"""
import math
import re
import sys
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # for runs under `python -I`
import chartcheck as cc

TOL = 0.05
LABEL_PITCH = 36
_TOKEN = re.compile(r"[MLAZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?")
_OPERANDS = {"M": 2, "L": 2, "A": 7, "Z": 0}
# Outline angles walked clockwise on screen, with the corner each stretch turns: the rim of
# the top face from 135 to 315, then the underside from -45 back to 135.
_TOP = ((135, 180, 1), (180, 270, 2), (270, 315, 3))
_BOTTOM = ((-45, 0, 3), (0, 90, 0), (90, 135, 1))


# --- reading the page -------------------------------------------------------


class Drawing(cc.Page):
    """A Page that also keeps what each <text> shows, spans and all, in source order."""

    def __init__(self, path: Path, source: str):
        self.shown: dict[cc.Tag, str] = {}
        super().__init__(path, source)

    def handle_data(self, data):
        super().handle_data(data)
        if any(t.name in ("title", "desc") for t in self._open):
            return
        for tag in self._open:
            if tag.name == "text":
                self.shown[tag] = self.shown.get(tag, "") + data


def below(tag: cc.Tag):
    for kid in tag.kids:
        yield kid
        yield from below(kid)


def first(tag: cc.Tag, name: str, role: str | None = None) -> cc.Tag | None:
    return next((t for t in below(tag) if t.name == name and (role is None or t.get("data-role") == role)), None)


def numbers(text: str | None, count: int) -> tuple[float, ...] | None:
    found = [cc.num(piece) for piece in re.split(r"[\s,]+", (text or "").strip()) if piece]
    return tuple(found) if len(found) == count and None not in found else None


def attributes(tag: cc.Tag, names: tuple[str, ...], who: str, report: cc.Report) -> list[float] | None:
    """These attributes as finite numbers, or one finding and None."""
    values = [tag.num(name) for name in names]
    if None not in values:
        return values
    declared = ", ".join(f"{name}={tag.get(name)!r}" for name in names)
    report(tag, f"{who} needs a number in each of {', '.join(names)}; it declares {declared}")
    return None


def parse_path(d: str):
    """Endpoints, whether each ends an arc, and each arc's (rx, ry, rotation, large, sweep)."""
    if _TOKEN.sub("", d).strip(" \t\r\n,"):
        raise ValueError("only absolute M, L, A and Z with plain numbers are supported")
    tokens = iter(_TOKEN.findall(d))
    points, arcs, radii = [], [], []
    for command in tokens:
        if command not in _OPERANDS:
            raise ValueError(f"a number where a command belongs: {command}")
        raw = list(islice(tokens, _OPERANDS[command]))
        values = [cc.num(token) for token in raw]
        if len(raw) != _OPERANDS[command] or None in values:
            raise ValueError(f"{command} needs {_OPERANDS[command]} finite numbers")
        if command == "A":
            if not {raw[3], raw[4]} <= {"0", "1"}:
                raise ValueError("arc flags must be literal 0 or 1")
            radii.append(tuple(values[:5]))
        if values:
            points.append(tuple(values[-2:]))
            arcs.append(command == "A")
    return points, arcs, radii


# --- projection -------------------------------------------------------------


def outline_point(origin, rect, theta: float, z: float, corner: int | None = None):
    """Screen position of the rounded rectangle's outline at angle theta and height z."""
    x0, y0, x1, y1, r = rect
    corner = math.floor(theta / 90) % 4 if corner is None else corner
    cx, cy = ((x1 - r, y1 - r), (x0 + r, y1 - r), (x0 + r, y0 + r), (x1 - r, y0 + r))[corner]
    x, y = cx + r * math.cos(math.radians(theta)), cy + r * math.sin(math.radians(theta))
    return origin[0] + x - y, origin[1] + (x + y) / 2 - z


def silhouette(origin, rect, z0: float, z1: float):
    """The vertices a box's outline must have, and which of them end a corner arc."""
    points, arcs = [], []
    for stretches, z in ((_TOP, z1), (_BOTTOM, z0)):
        for start, end, corner in stretches:
            points += [outline_point(origin, rect, start, z, corner), outline_point(origin, rect, end, z, corner)]
            arcs += [False, rect[4] > 0]
    return points, arcs


def silhouette_poly(origin, rect, z0: float, z1: float, steps: int = 24):
    return [outline_point(origin, rect, start + 180 * i / steps, z)
            for start, z in ((135, z1), (-45, z0)) for i in range(steps + 1)]


def check_silhouette(solid: cc.Tag, origin, rect, z0: float, z1: float, who: str, report: cc.Report) -> None:
    path = first(solid, "path", "silhouette")
    if path is None:
        report(solid, f"{who} has no data-role=silhouette path")
        return
    want, want_arcs = silhouette(origin, rect, z0, z1)
    try:
        got, got_arcs, radii = parse_path(path.get("d", ""))
    except ValueError as error:
        report(path, f"{who} silhouette is unreadable: {error}")
        return
    if got_arcs != want_arcs:
        report(path, f"{who} silhouette has {len(got)} vertices, {sum(got_arcs)} of them arcs; "
                     f"its box projects to {len(want)} with {sum(want_arcs)}")
        return
    for i, (drawn, true) in enumerate(zip(got, want)):
        if max(abs(drawn[0] - true[0]), abs(drawn[1] - true[1])) > TOL:
            report(path, f"{who} silhouette vertex {i} is drawn at {drawn}; "
                         f"its box projects to ({true[0]:.2f}, {true[1]:.2f})")
            break
    r = rect[4]
    for rx, ry, rotation, large, sweep in radii:
        if abs(rx - r * math.sqrt(2)) > TOL or abs(ry - r / math.sqrt(2)) > TOL:
            report(path, f"{who} corner arc {rx:g}x{ry:g} is not the 2:1 ellipse of radius {r:g}, "
                         f"{r * math.sqrt(2):.2f}x{r / math.sqrt(2):.2f}")
            break
        # Endpoints and radii survive a flipped flag, which bends the corner inward.
        if (rotation, large, sweep) != (0, 0, 1):
            report(path, f"{who} corner arc flags are {rotation:g} {large:g} {sweep:g}; a projected corner is 0 0 1")
            break


# --- the exploded view ------------------------------------------------------


@dataclass
class Part:
    tag: cc.Tag
    key: str
    name: str
    rect: tuple[float, ...]
    z: float
    t: float
    level: int


def read_parts(figure: cc.Tag, report: cc.Report) -> list[Part]:
    parts = []
    for tag in below(figure):
        if tag.name != "g" or "data-part" not in tag:
            continue
        who = f"part {tag.get('data-part')!r}"
        rect = numbers(tag.get("data-rect"), 5)
        if rect is None:
            report(tag, f"{who} data-rect must be x0 y0 x1 y1 r; it declares {tag.get('data-rect')!r}")
            continue
        values = attributes(tag, ("data-z", "data-t", "data-level"), who, report)
        if values:
            z, t, level = values
            parts.append(Part(tag, tag.get("data-part"), tag.get("data-name", ""), rect, z, t, int(level)))
    return parts


def check_levels(figure: cc.Tag, parts: list[Part], gap: float, report: cc.Report) -> None:
    levels: dict[int, list[Part]] = {}
    for part in parts:
        levels.setdefault(part.level, []).append(part)
    order = sorted(levels)
    if order != list(range(len(order))):
        report(figure, f"levels must run 0..{len(order) - 1}; the parts declare {order}")
    for level in order:
        heights = sorted({round(p.z, 3) for p in levels[level]})
        if len(heights) > 1:
            report(figure, f"level {level} parts sit at different z {heights}; a level explodes together")
    ground = levels[order[0]][0]
    if abs(ground.z) > TOL:
        report(ground.tag, f"the bottom level must stay at z = 0; part {ground.key!r} declares z {ground.z:g}")
    for low, high in zip(order, order[1:]):
        seen = levels[high][0].z - levels[low][0].z - max(p.t for p in levels[low])
        if abs(seen - gap) > TOL:
            report(figure, f"gaps must be equal: levels {low} and {high} are {seen:g} apart, "
                           f"the figure declares data-gap {gap:g}")
    face = max((x1 - x0 + y1 - y0) / 2 for x0, y0, x1, y1, _ in (p.rect for p in parts))
    # A housing is a shell around the rest, so its depth does not set the gap.
    solid = [p.t for p in parts if p.tag.get("data-kind") != "housing"] or [p.t for p in parts]
    least = max(0.5 * face, 3 * max(solid))
    if gap + TOL < least:
        report(figure, f"data-gap {gap:g} is under max(0.5 x top-face height, 3 x thickness) = {least:g}")


def crosses(y: float, left: float, right: float, polygon) -> bool:
    """Does the horizontal segment at y enter the polygon?"""
    cuts = sorted(
        x1 + (y - y1) * (x2 - x1) / (y2 - y1)
        for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1])
        if (y1 - y) * (y2 - y) < 0
    )
    return any(enter < right and leave > left for enter, leave in zip(cuts[::2], cuts[1::2]))


def read_labels(drawing: Drawing, figure: cc.Tag, parts: list[Part], report: cc.Report) -> dict:
    names = {p.name for p in parts}
    labels: dict[str, tuple[cc.Tag, cc.Tag]] = {}
    for group in below(figure):
        if group.name != "g" or group.get("data-role") != "label":
            continue
        text, leader = first(group, "text", "name"), first(group, "line", "leader")
        if text is None or leader is None:
            report(group, "a label group needs a data-role=name text and a data-role=leader line")
            continue
        name = drawing.shown.get(text, "").strip()
        if name in labels:
            report(group, f"part {name!r} has more than one label; each part gets exactly one")
        elif name not in names:
            report(group, f"label {name!r} names no declared part")
        else:
            labels[name] = text, leader
    return labels


def check_labels(drawing: Drawing, figure: cc.Tag, parts: list[Part], origin, report: cc.Report) -> None:
    labels = read_labels(drawing, figure, parts, report)
    outlines = [(p, silhouette_poly(origin, p.rect, p.z, p.z + p.t)) for p in parts]
    columns, anchors = set(), []
    for part in parts:
        if part.name not in labels:
            report(part.tag, f"part {part.key!r} has no label named {part.name!r}")
            continue
        text, leader = labels[part.name]
        who = f"the leader for {part.name!r}"
        if len(part.name.split()) > 2:
            report(text, f"label {part.name!r} has {len(part.name.split())} words; keep labels to one or two")
        ends = attributes(leader, ("x1", "y1", "x2", "y2"), who, report)
        column = attributes(text, ("x",), f"label {part.name!r}", report)
        if not ends or not column:
            continue
        columns.add(round(column[0], 2))
        x1, y1, x2, y2 = ends
        if abs(y1 - y2) > TOL:
            report(leader, f"{who} is not horizontal: it runs from y {y1:g} to {y2:g}")
        x, y = outline_point(origin, part.rect, -45, part.z)
        y -= part.t / 2  # halfway down the box's right-hand edge
        if abs(y1 - y) > TOL or abs(x1 - x - 6) > TOL:
            report(leader, f"{who} starts at ({x1:g}, {y1:g}); the part's right extreme is ({x:.2f}, {y:.2f}) "
                           f"and the leader starts 6 to its right")
        anchors.append((y, part.name, leader))
        for other, outline in outlines:
            if other is not part and crosses(y1, x1, x2, outline):
                report(leader, f"{who} crosses part {other.key!r}")
    if len(columns) > 1:
        report(figure, f"labels sit in {len(columns)} columns, x = {sorted(columns)}; use one aligned column")
    anchors.sort(key=lambda a: a[:2])
    for (above, one, _), (under, two, leader) in zip(anchors, anchors[1:]):
        if under - above < LABEL_PITCH - TOL:
            report(leader, f"labels {one!r} and {two!r} are {under - above:.1f}px apart; the minimum is {LABEL_PITCH}")


def check_traces(figure: cc.Tag, report: cc.Report) -> None:
    for line in below(figure):
        if line.name != "line" or line.get("data-role") != "trace":
            continue
        ends = attributes(line, ("x1", "x2"), "a trace line", report)
        if ends and abs(ends[0] - ends[1]) > TOL:
            report(line, f"a trace line is not vertical: it runs from x {ends[0]:g} to {ends[1]:g}")
        if not line.get("stroke-dasharray"):
            report(line, "a trace line must be dashed")


def check_lift(part: Part, report: cc.Report) -> None:
    """An animated part closes up by exactly the distance it was exploded."""
    style = part.tag.get("style", "")
    if "data-motion-item" not in part.tag:
        if style:
            report(part.tag, f"static part {part.key!r} carries a style attribute; position comes from geometry")
        return
    closed = part.tag.num("data-closed-z")
    if closed is None:
        report(part.tag, f"animated part {part.key!r} needs a number in data-closed-z")
        return
    lift = re.fullmatch(r"\s*--lift:\s*(-?\d+(?:\.\d+)?)px;?\s*", style)
    if not lift:
        report(part.tag, f'animated part {part.key!r} must carry only style="--lift:Npx"; found {style!r}')
    elif abs(float(lift[1]) - (part.z - closed)) > TOL:
        report(part.tag, f"part {part.key!r} lifts {lift[1]}px; z {part.z:g} minus closed z {closed:g} "
                         f"is {part.z - closed:g}")


def claims(page: cc.Page) -> bool:
    return True  # a file named for this check that has no figure is a finding, not a skip


def inspect(page: cc.Page, report: cc.Report) -> None:
    drawing = Drawing(page.path, page.source)
    figures = drawing.all("g", having="data-exploded")
    if len(figures) != 1:
        report(None, f"expected one <g data-exploded>; found {len(figures)}")
        return
    figure = figures[0]
    origin, gap = numbers(figure.get("data-origin"), 2), figure.num("data-gap")
    if origin is None or gap is None:
        report(figure, f"data-origin must be two numbers and data-gap one; the figure declares "
                       f"{figure.get('data-origin')!r} and {figure.get('data-gap')!r}")
        return
    parts = read_parts(figure, report)
    if len(parts) < 2:
        report(figure, f"an exploded view needs at least two parts; found {len(parts)}")
        return
    for part in parts:
        check_silhouette(part.tag, origin, part.rect, part.z, part.z + part.t, f"part {part.key!r}", report)
        check_lift(part, report)
    check_levels(figure, parts, gap, report)
    check_labels(drawing, figure, parts, origin, report)
    check_traces(figure, report)
    focal = [p.key for p in parts if "data-focal" in p.tag]
    if len(focal) > 1:
        report(figure, f"{len(focal)} focal parts {focal}; the accent goes on one")
    for tag in (figure, *below(figure)):
        if "transform" in tag:
            report(tag, f"<{tag.name}> carries transform={tag.get('transform')!r}; "
                        "position comes from projected coordinates")


def main(argv: list[str]) -> int:
    if "--all" in argv:
        argv = [a for a in argv if a != "--all"] + [str(p) for p in sorted(cc.EXAMPLES.glob("example-exploded*.html"))]
    return cc.run("exploded view", claims, inspect, "the drawing matches the declared boxes", argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
