#!/usr/bin/env python3
"""Check that nothing drawn in a diagram covers or confuses something else.

Two things are read from coordinates alone:

* Label plates. A node painted after a label's backing plate hides part of it.
  Zones painted earlier are fine, and so is a chip wholly inside a node.
* Arrowed connectors (references/primitives-core.md): right angles only, never
  along a node's border, ports away from corners and apart from each other,
  and no two arrows drawn on top of each other.

Only translate() is followed. Marks under any other transform, or inside a
nested <svg>, are not in canvas coordinates and are left alone.

    python scripts/verify-geometry.py --all | FILE...
"""
from __future__ import annotations

import cmath
import re
import sys
from itertools import combinations
from math import ceil, pi, radians, sqrt
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

NODE_SIZE = (60, 40)           # smallest box that holds a title and a sublabel
PLATE_W, PLATE_H = (20, 200), (8, 14)
AXIS = 0.5                     # px off level or plumb that still counts as straight
ON_BORDER = 1.0
RUN = 4.0                      # a shorter shared stretch is a port touching, not a ride
ATTACH = 4.0                   # an end this close to an outline belongs to that node
CORNER = 8.0
PORT_GAP, SMALL_PORT_GAP, SMALL_EDGE = 12.0, 8.0, 48.0
STACKED = 1.0                  # strokes this close are painted over each other
CHORD = 2.0                    # curves are compared as chords about this long


class Box(NamedTuple):
    x: float
    y: float
    w: float
    h: float
    line: int
    order: int                 # document order, which is paint order

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    def __str__(self):
        return f"({self.x:g},{self.y:g} {self.w:g}x{self.h:g})"

    def is_node(self) -> bool:
        return self.w >= NODE_SIZE[0] and self.h >= NODE_SIZE[1]

    def is_plate(self) -> bool:
        return PLATE_W[0] <= self.w <= PLATE_W[1] and PLATE_H[0] <= self.h <= PLATE_H[1]

    def holds(self, other: "Box") -> bool:
        return (other.x >= self.x - AXIS and other.y >= self.y - AXIS
                and other.right <= self.right + AXIS and other.bottom <= self.bottom + AXIS)


class Piece(NamedTuple):
    """One straight stretch of a connector; points are complex numbers."""

    curved: bool
    a: complex
    b: complex


class Arrow(NamedTuple):
    line: int
    label: str
    pieces: list

    @property
    def ends(self):
        return self.pieces[0].a, self.pieces[-1].b


# --- where things are -------------------------------------------------------


def shift_of(tag: cc.Tag) -> complex | None:
    """How far translate() moves an element, or None if that cannot be known."""
    total = 0j
    for owner in (tag, *tag.above()):
        if owner is not tag and owner.name not in ("g", "svg"):
            continue
        if owner.name == "svg" and any(a.name in ("g", "svg") for a in owner.above()):
            return None
        if "transform" in owner:
            moved = re.fullmatch(r"\s*translate\(\s*([^\s,()]+)(?:[\s,]+([^\s,()]+))?\s*\)\s*", owner.get("transform"))
            if not moved:
                return None
            x, y = cc.num(moved[1]), cc.num(moved[2] or "0")
            if x is None or y is None:
                return None
            total += complex(x, y)
    return total


def boxes(page: cc.Page) -> list[tuple[Box, cc.Tag]]:
    found = []
    for order, tag in enumerate(page.tags):
        if tag.name != "rect":
            continue
        shift = shift_of(tag)
        x, y, w, h = (tag.num(k) for k in ("x", "y", "width", "height"))
        if shift is not None and None not in (x, y, w, h):
            found.append((Box(x + shift.real, y + shift.imag, w, h, tag.line, order), tag))
    return found


def outlined(tag: cc.Tag) -> bool:
    ink = tag.get("stroke", "none").strip().lower()
    return ink not in ("none", "transparent", "") and tag.num("stroke-width") != 0


# --- path data --------------------------------------------------------------

_COMMAND = re.compile(r"[\s,]*([MmLlHhVvQqCcSsTtAaZz])")
_VALUE = re.compile(r"[\s,]*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")
_FLAG = re.compile(r"[\s,]*([01])")  # arc flags may touch the next number: `0 0120 20`
_BLANK = re.compile(r"[\s,]*$")
_TAKES = dict(M=2, L=2, H=1, V=1, Q=4, T=2, C=6, S=4, A=7, Z=0)


def chords(length: float) -> int:
    return max(4, min(256, ceil(length / CHORD)))


def bezier(points: list[complex]) -> list[complex]:
    """Points along a Bezier curve after its start (de Casteljau)."""
    steps = chords(sum(abs(b - a) for a, b in zip(points, points[1:])))
    out = []
    for i in range(1, steps + 1):
        level, t = points, i / steps
        while len(level) > 1:
            level = [a + (b - a) * t for a, b in zip(level, level[1:])]
        out += level
    return out


def arc(start: complex, rx: float, ry: float, tilt: float, large: float, sweep: float,
        end: complex) -> list[complex]:
    """Points along an elliptical arc after its start (SVG 2, appendix B.2.4)."""
    rx, ry = abs(rx), abs(ry)
    if not rx or not ry or start == end:
        return [end]
    turn = cmath.exp(1j * radians(tilt))
    half = (start - end) / 2 / turn
    grow = max(1.0, sqrt((half.real / rx) ** 2 + (half.imag / ry) ** 2))
    rx, ry = rx * grow, ry * grow
    below = (rx * half.imag) ** 2 + (ry * half.real) ** 2
    root = sqrt(max(0.0, ((rx * ry) ** 2 - below) / below)) if below else 0.0
    if large == sweep:
        root = -root
    local = root * complex(rx * half.imag / ry, -ry * half.real / rx)
    centre = local * turn + (start + end) / 2

    def unit(p: complex) -> complex:
        return complex((p.real - local.real) / rx, (p.imag - local.imag) / ry)

    first, last = unit(half), unit(-half)
    swing = cmath.phase(last * first.conjugate())
    if sweep and swing < 0:
        swing += 2 * pi
    elif not sweep and swing > 0:
        swing -= 2 * pi
    steps = chords(abs(swing) * max(rx, ry))
    out = []
    for i in range(1, steps):
        ray = cmath.rect(1, cmath.phase(first) + swing * i / steps)
        out.append(complex(rx * ray.real, ry * ray.imag) * turn + centre)
    return out + [end]


def trace(d: str) -> list[Piece] | None:
    """A path as straight pieces, or None when it cannot be read in full."""
    pieces: list[Piece] = []
    here = home = 0j
    command, control, at = "", None, 0  # control: (family, point) for S and T to mirror
    while not _BLANK.match(d, at):
        found = _COMMAND.match(d, at)
        if found:
            command, at = found[1], found.end()
            if command in "Zz":
                if here != home:
                    pieces.append(Piece(False, here, home))
                here = home
                continue
        elif command in ("", "Z", "z"):
            return None
        kind, values = command.upper(), []
        for slot in range(_TAKES[kind]):
            found = (_FLAG if kind == "A" and slot in (3, 4) else _VALUE).match(d, at)
            if not found:
                return None
            values.append(float(found[1]))
            at = found.end()
        base = here if command.islower() else 0j
        if kind == "H":
            end = complex(values[0] + base.real, here.imag)
        elif kind == "V":
            end = complex(here.real, values[0] + base.imag)
        else:
            end = complex(*values[-2:]) + base
        if kind == "M":
            here = home = end
            command, control = "l" if command == "m" else "L", None
            continue
        if kind in "LHV":
            pieces.append(Piece(False, here, end))
            control = None
        else:
            if kind == "A":
                route, control = arc(here, *values[:5], end), None
            else:
                points = [complex(x, y) + base for x, y in zip(values[::2], values[1::2])]
                family = "C" if kind in "CS" else "Q"
                if kind in "ST":
                    mirrored = 2 * here - control[1] if control and control[0] == family else here
                    points.insert(0, mirrored)
                route, control = bezier([here, *points]), (family, points[-2])
            pieces += [Piece(True, a, b) for a, b in zip([here, *route], route)]
        here = end
    return pieces


def arrows(page: cc.Page, report: cc.Report) -> list[Arrow]:
    """Every arrowed line and path, except the loop type's radial spokes."""
    found = []
    for tag in page.all("path", "line"):
        if not ("marker-end" in tag or "marker-start" in tag) or "spoke" in tag.get("class", "").split():
            continue
        shift = shift_of(tag)
        if shift is None:
            continue
        if tag.name == "line":
            x1, y1, x2, y2 = (tag.num(k) for k in ("x1", "y1", "x2", "y2"))
            if None in (x1, y1, x2, y2):
                continue
            label = f"<line {x1:g},{y1:g} to {x2:g},{y2:g}>"
            pieces = [Piece(False, complex(x1, y1), complex(x2, y2))]
        else:
            d = tag.get("d", "")
            label = f'<path d="{d if len(d) <= 48 else d[:45] + "..."}">'
            pieces = trace(d)
        if pieces is None:
            report(tag, f"connector {label} has path data this check cannot parse; "
                        "write it with M, L, H, V, Q, C and A")
        elif pieces:
            found.append(Arrow(tag.line, label, [Piece(p.curved, p.a + shift, p.b + shift) for p in pieces]))
    return found


# --- connectors against nodes ----------------------------------------------


def border_ridden(piece: Piece, node: Box) -> str | None:
    a, b = piece.a, piece.b
    for level, sides in ((True, (("top", node.y), ("bottom", node.bottom))),
                         (False, (("left", node.x), ("right", node.right)))):
        across = (lambda p: p.imag) if level else (lambda p: p.real)
        along = (lambda p: p.real) if level else (lambda p: p.imag)
        low, high = (node.x, node.right) if level else (node.y, node.bottom)
        if abs(across(a) - across(b)) > AXIS:
            continue
        if min(max(along(a), along(b)), high) - max(min(along(a), along(b)), low) <= RUN:
            continue
        for side, edge in sides:
            if abs(across(a) - edge) <= ON_BORDER:
                return side
    return None


def attached(p: complex, node: Box) -> bool:
    x, y = p.real, p.imag
    outside = max(node.x - x, x - node.right, node.y - y, y - node.bottom, 0)
    inside = min(x - node.x, node.right - x, y - node.y, node.bottom - y)
    return outside <= ATTACH and inside <= ATTACH


def port(p: complex, node: Box) -> tuple[str, float, float]:
    """The side a port is on, that side's length, and the position along it."""
    gaps = {"top": abs(p.imag - node.y), "bottom": abs(p.imag - node.bottom),
            "left": abs(p.real - node.x), "right": abs(p.real - node.right)}
    side = min(gaps, key=gaps.get)
    return (side, node.w, p.real) if side in ("top", "bottom") else (side, node.h, p.imag)


def routing(arrow: Arrow, nodes: list[Box], report: cc.Report) -> None:
    who = f"connector {arrow.label}"
    for p in arrow.pieces:
        step = p.b - p.a
        if not p.curved and abs(step.real) > AXIS and abs(step.imag) > AXIS:
            report(arrow.line, f"{who} has a diagonal segment from {p.a.real:g},{p.a.imag:g} to "
                               f"{p.b.real:g},{p.b.imag:g}; route it as a rounded right-angle elbow")
            break
    ride = next(((n, side) for p in arrow.pieces if not p.curved for n in nodes
                 if (side := border_ridden(p, n))), None)
    if ride:
        node, side = ride
        report(arrow.line, f"{who} runs along the {side} border of node {node} (line {node.line}), "
                           "where the fill hides it; leave the node at right angles to that side")
    for end in arrow.ends:
        near = next(((n, x, y) for n in nodes if attached(end, n)
                     for x in (n.x, n.right) for y in (n.y, n.bottom)
                     if max(abs(end.real - x), abs(end.imag - y)) < CORNER), None)
        if near:
            node, x, y = near
            report(arrow.line, f"{who} attaches at {end.real:g},{end.imag:g}, within {CORNER:g}px of the "
                               f"{x:g},{y:g} corner of node {node} (line {node.line}); move the port "
                               "onto the straight part of the side")
            break


def crowded_ports(drawn: list[Arrow], nodes: list[Box], report: cc.Report) -> None:
    """Two starts or two ends on one side need room; a head-to-tail joint does not."""
    ports = [(node, role, i, arrow, end)
             for i, arrow in enumerate(drawn)
             for role, end in enumerate(arrow.ends)
             for node in nodes if attached(end, node)]
    for (node, role, i, first, p), (other, role_b, j, second, q) in combinations(ports, 2):
        if node is not other or role != role_b or i == j:
            continue
        side, length, along = port(p, node)
        side_b, _, along_b = port(q, node)
        needed = SMALL_PORT_GAP if length < SMALL_EDGE else PORT_GAP
        gap = abs(along - along_b)
        if side == side_b and gap < needed:
            report(second.line, f"connector {second.label} attaches {gap:g}px from {first.label} "
                                f"(line {first.line}) on the {side} side of node {node} "
                                f"(line {node.line}); keep the ports {needed:g}px apart")


# --- connectors against each other ------------------------------------------


def span(pieces: list[Piece], pad: float) -> tuple[float, float, float, float]:
    xs = [v for p in pieces for v in (p.a.real, p.b.real)]
    ys = [v for p in pieces for v in (p.a.imag, p.b.imag)]
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def inside(p: complex, box) -> bool:
    return box[0] <= p.real <= box[2] and box[1] <= p.imag <= box[3]


def gap_to(p: complex, piece: Piece) -> float:
    step = piece.b - piece.a
    reach = step.real ** 2 + step.imag ** 2  # exact: two strokes 1px apart must tie
    t = max(0.0, min(1.0, ((p - piece.a) * step.conjugate()).real / reach)) if reach else 0.0
    return abs(p - (piece.a + t * step))


def shared_run(one: Arrow, two: Arrow) -> int:
    """Longest unbroken stretch of `one`, in px, drawn on top of `two`.

    A crossing touches for a pixel or two and never adds up. Where one arrow
    ends and the other starts they must meet, so that joint is not counted.
    """
    mine, theirs = span(one.pieces, 0), span(two.pieces, STACKED)
    if mine[2] < theirs[0] or mine[0] > theirs[2] or mine[3] < theirs[1] or mine[1] > theirs[3]:
        return 0
    joints = [a for a, b in ((one.ends[1], two.ends[0]), (one.ends[0], two.ends[1])) if abs(a - b) <= STACKED]
    near = [(piece, span([piece], STACKED)) for piece in two.pieces]
    longest = run = 0
    for piece in one.pieces:
        steps = max(1, ceil(abs(piece.b - piece.a)))
        for i in range(steps):
            p = piece.a + (piece.b - piece.a) * i / steps
            covered = (inside(p, theirs) and all(abs(p - j) >= CORNER for j in joints)
                       and any(inside(p, box) and gap_to(p, q) <= STACKED for q, box in near))
            run = run + 1 if covered else 0
            longest = max(longest, run)
    return longest


def stacking(drawn: list[Arrow], report: cc.Report) -> None:
    for first, second in combinations(drawn, 2):
        length = max(shared_run(first, second), shared_run(second, first))
        if length > RUN:
            report(second.line, f"connector {second.label} runs on top of {first.label} (line {first.line}) "
                                f"for about {length}px; offset one route by at least {PORT_GAP:g}px")


# --- one file ---------------------------------------------------------------


def claims(page: cc.Page) -> bool:
    return True


def inspect(page: cc.Page, report: cc.Report) -> None:
    rects = boxes(page)
    nodes = [box for box, _ in rects if box.is_node()]
    for plate, _ in rects:
        if not plate.is_plate():
            continue
        for node in nodes:
            wide = min(plate.right, node.right) - max(plate.x, node.x)
            tall = min(plate.bottom, node.bottom) - max(plate.y, node.y)
            if node.order > plate.order and wide > 1 and tall > 1 and not node.holds(plate):
                report(plate.line, f"label plate {plate} is painted before node {node} (line {node.line}), "
                                   f"which covers {wide:g}x{tall:g}px of it; move the label to a free "
                                   "stretch of its connector")
                break
    solid = [box for box, tag in rects if box.is_node() and outlined(tag)]
    drawn = arrows(page, report)
    for arrow in drawn:
        routing(arrow, solid, report)
    crowded_ports(drawn, solid, report)
    stacking(drawn, report)


def main(argv: list[str]) -> int:
    # --all here means every asset, templates and galleries too, not only examples.
    if "--all" in argv:
        argv = [str(p) for p in sorted(cc.EXAMPLES.glob("*.html"))]
    return cc.run("diagram", claims, inspect, "labels uncovered and connectors routed", argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
