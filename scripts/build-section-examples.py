#!/usr/bin/env python3
"""Build the section examples from one declared cut.

A section cuts a system open along one vertical path and draws it like a
building: a grade line is the datum, storeys stack away from it upward and
downward, and every storey's clear height is drawn to one declared scale of a
measured quantity. Rooms that share a storey run side by side; the storey is as
tall as its tallest room, so the headroom over a shorter room is slack.

Every mark declares what it measures (``data-storey``, ``data-room``,
``data-level-of``, ``data-detail-part``, ``data-dim-of``) and
``scripts/verify-section.py`` recomputes the heights, the level values, the
detail sum and the blueprint dimensions from those declarations.

    python3 scripts/build-section-examples.py          # write the examples
    python3 scripts/build-section-examples.py --check  # fail if any file is stale
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "skills/inkline/assets"
# `python -I` (and importlib loading from tests) does not put this script's
# directory on sys.path, so add it explicitly for the sibling module.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from axonometry import FONT_LINK, FULL, MINIMAL, SKINS, cards_html, f  # noqa: E402

EYEBROW = "Section · Inkline"
SANS = "'IBM Plex Sans', sans-serif"
MONO = "'IBM Plex Mono', monospace"
SERIF = "'Fraunces', serif"

SCALE = 1        # px per unit
UNIT = "ms"
SLAB = 4         # slab thickness; a joint, not a quantity
GRADE = 224      # y of the grade line (the datum)
X0, X1 = 200, 640  # outer faces of the section walls
WALL = 6
IX0, IX1 = X0 + WALL, X1 - WALL
ONE_LINE = 40    # rooms shorter than this print name and value on one line
BAYS = 10        # blueprint lens bays across the 1000px viewBox


@dataclass
class Room:
    id: str
    name: str
    value: int
    width: int
    focal: bool = False


@dataclass
class Storey:
    id: str
    level: str      # name printed on the level marker at this storey's far floor line
    side: str       # above | below
    name: str
    rooms: list[Room]

    @property
    def value(self) -> int:
        return max(room.value for room in self.rooms)


@dataclass
class Part:
    id: str
    name: str
    value: int


@dataclass
class Section:
    slug: str
    title: str
    desc: str
    storeys: list[Storey]
    detail_of: str
    enlarge: int
    parts: list[Part]
    subtitle: str = ""
    cards: list = field(default_factory=list)
    footer: str = ""


def checkout() -> Section:
    above = [
        Storey("l1", "L2", "above", "Network", [Room("l1-transit", "TLS + transit", 48, 428)]),
        Storey("l2", "ROOF", "above", "Browser", [
            Room("l2-render", "Render checkout", 96, 256),
            Room("l2-fonts", "Web fonts", 40, 172),
        ]),
    ]
    below = [
        Storey("b1", "B1", "below", "Edge", [Room("b1-gateway", "Gateway auth", 28, 428)]),
        Storey("b2", "B2", "below", "Checkout", [Room("b2-order", "Build order", 40, 428)]),
        Storey("b3", "B3", "below", "Downstream", [
            Room("b3-inventory", "Inventory", 64, 132),
            Room("b3-tax", "Tax quote", 32, 112),
            Room("b3-payments", "Payments", 180, 184, focal=True),
        ]),
        Storey("b4", "B4", "below", "Data", [Room("b4-postgres", "Postgres write", 36, 428)]),
    ]
    return Section(
        slug="section",
        title="Where 428 ms goes: one checkout request, cut in section",
        desc=("Architectural section of one checkout request at p95. Grade is the network edge. "
              "Above grade: TLS and transit 48 ms, then render checkout 96 ms beside web fonts 40 ms, "
              "roof at plus 144 ms. Below grade: gateway auth 28 ms, build order 40 ms, then inventory "
              "64 ms, tax quote 32 ms and payments 180 ms side by side, then postgres write 36 ms, "
              "foundation at minus 284 ms. Detail A enlarges payments: fraud score 120 ms, PSP "
              "authorize 48 ms, sign and log 12 ms."),
        storeys=above + below,
        detail_of="b3-payments",
        enlarge=2,
        parts=[Part("fraud", "Fraud score", 120), Part("psp", "PSP authorize", 48), Part("sign", "Sign + log", 12)],
        subtitle=("Grade is the network edge. Storeys are drawn to scale, 1 px per millisecond: the client "
                  "stacks above it, the servers dig below. Rooms that share a floor run in parallel, so the "
                  "empty headroom over a short room is slack nobody is spending."),
        cards=[
            ("Below grade", "coral", "Payments sets the depth of B3",
             ["Inventory and tax finish in 64 and 32 ms", "Payments takes the full 180 ms storey",
              "Speeding up inventory buys nothing"]),
            ("Detail A", "ink", "Fraud score is two thirds of payments",
             "120 of the 180 ms is the fraud model, not the card network. That is the joint to cut first."),
            ("Above grade", "muted", "144 ms the server cannot touch",
             ["Transit and TLS: 48 ms", "Render: 96 ms, fonts load inside it"]),
        ],
        footer="p95 over 7 days · 1 px = 1 ms · slabs carry no time",
    )


# ---------------------------------------------------------------- geometry


def layout(sec: Section):
    """Storey rects, slab rects and the floor line each level marker sits on."""
    storeys, slabs, levels = {}, [], [("grade", "±0 EDGE", 0, GRADE)]
    up, down = GRADE, GRADE
    run_up = run_down = 0
    slabs.append((X0, GRADE, X1 - X0, SLAB))  # the grade slab
    down += SLAB
    for st in sec.storeys:
        h = st.value * SCALE
        if st.side == "above":
            top = up - h
            storeys[st.id] = (IX0, top, IX1 - IX0, h)
            slabs.append((X0, top - SLAB, X1 - X0, SLAB))
            up = top - SLAB
            run_up += st.value
            levels.append((st.id, st.level, run_up, up))
        else:
            storeys[st.id] = (IX0, down, IX1 - IX0, h)
            run_down += st.value
            levels.append((st.id, st.level, -run_down, down + h))
            slabs.append((X0, down + h, X1 - X0, SLAB))
            down += h + SLAB
    return storeys, slabs, levels, up, down, run_up, run_down


def rooms_of(sec: Section, storeys):
    out = []
    for st in sec.storeys:
        x, y, w, h = storeys[st.id]
        assert sum(r.width for r in st.rooms) == w, f"{st.id}: rooms must fill {w}px"
        cx = x
        for room in st.rooms:
            rh = room.value * SCALE
            out.append((st, room, (cx, y + h - rh, room.width, rh)))
            cx += room.width
    return out


def level_text(value: int) -> str:
    return "±0" if value == 0 else (f"+{value}" if value > 0 else f"−{-value}")


# ---------------------------------------------------------------- drawing


def defs(sk, slug):
    ink = sk["ink_rgb"]
    return f"""<defs>
          <pattern id="{slug}-dots" width="22" height="22" patternUnits="userSpaceOnUse">
            <circle cx="1" cy="1" r="0.9" fill="rgba({ink},0.10)"/>
          </pattern>
          <pattern id="{slug}-poche" width="6" height="6" patternUnits="userSpaceOnUse">
            <path d="M0 6 L6 0 M-1 1 L1 -1 M5 7 L7 5" stroke="rgba({ink},0.55)" stroke-width="1"/>
          </pattern>
          <pattern id="{slug}-earth" width="8" height="8" patternUnits="userSpaceOnUse">
            <path d="M0 8 L8 0" stroke="rgba({ink},0.30)" stroke-width="1"/>
          </pattern>
          <pattern id="{slug}-grid" width="20" height="20" patternUnits="userSpaceOnUse">
            <path d="M20 0 L0 0 L0 20" fill="none" stroke="rgba(247,245,240,0.10)" stroke-width="1"/>
          </pattern>
          <clipPath id="{slug}-bp-closed"><rect x="0" y="0" width="0" height="0"/></clipPath>
          <filter id="{slug}-sketchy" x="-2%" y="-2%" width="104%" height="104%">
            <feTurbulence type="fractalNoise" baseFrequency="0.02" numOctaves="2" seed="4"/>
            <feDisplacementMap in="SourceGraphic" scale="1.5"/>
          </filter>
        </defs>"""


def text(x, y, s, size, fill, family=SANS, weight=None, anchor="middle", extra=""):
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{f(x)}" y="{f(y)}" fill="{fill}" font-size="{size}"{w} font-family="{family}" '
            f'text-anchor="{anchor}"{extra}>{s}</text>')


def build_svg(sec: Section, skin: str, blueprint: bool, slug: str):
    sk = SKINS[skin]
    ink, muted, acc, paper = sk["ink"], sk["muted"], sk["accent"], sk["paper"]
    ink_rgb, acc_rgb = sk["ink_rgb"], sk["acc_rgb"]
    storeys, slabs, levels, roof, foot, run_up, run_down = layout(sec)
    rooms = rooms_of(sec, storeys)
    room_box = {room.id: box for _, room, box in rooms}
    total = run_up + run_down
    inset_x, inset_w = 760, 200
    vh = 624
    o = [defs(sk, slug),
         f'<rect width="100%" height="100%" fill="{paper}"/>',
         f'<rect width="100%" height="100%" fill="url(#{slug}-dots)" opacity="0.55"/>']

    o.append(f'<g data-section="checkout-request" data-scale="{SCALE}" data-unit="{UNIT}" data-slab="{SLAB}" '
             f'data-grade="{GRADE}" data-walls="{X0} {X1}">')
    # earth beside the walls, below grade
    o.append(f'<rect x="160" y="{GRADE}" width="{X0 - 160}" height="{foot - GRADE}" fill="url(#{slug}-earth)"/>')
    o.append(f'<rect x="{X1}" y="{GRADE}" width="{720 - X1}" height="{foot - GRADE}" fill="url(#{slug}-earth)"/>')

    sketch = f' filter="url(#{slug}-sketchy)"' if blueprint else ""
    structure = [f'<g data-role="structure"{sketch}>']
    for st in sec.storeys:
        x, y, w, h = storeys[st.id]
        structure.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" data-storey="{st.id}" '
                         f'data-side="{st.side}" data-value="{st.value}" data-name="{st.name}"/>')
    for st, room, (x, y, w, h) in rooms:
        if room.focal:
            fill, stroke = f"rgba({acc_rgb},{'0.18' if skin == 'dark' else '0.12'})", acc
        else:
            fill = sk["base"] if st.side == "above" else f"rgba({ink_rgb},0.05)"
            stroke = ink
        focal = ' data-focal="true"' if room.focal else ""
        structure.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" '
                         f'stroke-width="1" data-room="{room.id}" data-storey="{st.id}" data-name="{room.name}" '
                         f'data-value="{room.value}"{focal}/>')
        sx, sy, sw, sh = storeys[st.id]
        if h < sh:
            structure.append(f'<rect x="{x + 4}" y="{sy + 4}" width="{w - 8}" height="{sh - h - 8}" fill="none" '
                             f'stroke="rgba({ink_rgb},0.30)" stroke-width="1" stroke-dasharray="3,3" '
                             f'data-slack-of="{room.id}" data-value="{st.value - room.value}"/>')
    for x, y, w, h in slabs:
        structure.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{slug}-poche)" '
                         f'stroke="{ink}" stroke-width="1" data-role="slab"/>')
    for wx in (X0, X1 - WALL):
        structure.append(f'<rect x="{wx}" y="{roof}" width="{WALL}" height="{foot - roof}" fill="{ink}" data-role="wall"/>')
    structure.append(f'<rect x="{X0 - 12}" y="{foot}" width="{X1 - X0 + 24}" height="8" fill="url(#{slug}-poche)" '
                     f'stroke="{ink}" stroke-width="1" data-role="footing"/>')
    structure.append(f'<line x1="160" y1="{GRADE}" x2="720" y2="{GRADE}" stroke="{ink}" stroke-width="2" data-role="grade"/>')
    structure.append("</g>")
    o += structure

    # level markers: an extension line, a datum triangle, the level name and its running value
    for of, name, value, y in levels:
        o.append(f'<g data-level-of="{of}" data-value="{value}" data-y="{f(y)}">')
        o.append(f'<line x1="140" y1="{f(y)}" x2="{X0}" y2="{f(y)}" stroke="rgba({ink_rgb},0.40)" '
                 f'stroke-width="1" stroke-dasharray="2,3"/>')
        o.append(f'<path d="M142 {f(y - 8)} L154 {f(y - 8)} L148 {f(y)} Z" fill="{ink}"/>')
        o.append(text(132, y - 8, name, 8, muted, MONO, anchor="end", extra=' letter-spacing="0.12em"'))
        o.append(text(132, y + 6, f"{level_text(value)} {UNIT}", 10, ink, MONO, 600, anchor="end"))
        o.append("</g>")
    o.append(text(652, GRADE - 8, "CLIENT ↑", 8, muted, MONO, anchor="start", extra=' letter-spacing="0.12em"'))
    o.append(f'<rect x="648" y="{GRADE + 6}" width="56" height="12" fill="{paper}"/>')
    o.append(text(652, GRADE + 15, "SERVER ↓", 8, muted, MONO, anchor="start", extra=' letter-spacing="0.12em"'))

    # room labels, painted after every fill
    for st, room, (x, y, w, h) in rooms:
        cx, color = x + w / 2, acc if room.focal else ink
        if h < ONE_LINE:
            o.append(f'<text x="{f(cx)}" y="{f(y + h / 2 + 4)}" fill="{color}" font-size="12" font-weight="600" '
                     f'font-family="{SANS}" text-anchor="middle" data-label-of="{room.id}">{room.name}'
                     f'<tspan fill="{muted}" font-weight="400" font-family="{MONO}" font-size="9" '
                     f'data-value-of="{room.id}"> · {room.value} {UNIT}</tspan></text>')
        else:
            o.append(text(cx, y + h / 2 - 1, room.name, 12, color, SANS, 600, extra=f' data-label-of="{room.id}"'))
            o.append(text(cx, y + h / 2 + 13, f"{room.value} {UNIT}", 9, muted, MONO, extra=f' data-value-of="{room.id}"'))
        sx, sy, sw, sh = storeys[st.id]
        if h < sh and sh - h >= 28:
            o.append(text(cx, sy + (sh - h) / 2 + 3, f"slack {st.value - room.value} {UNIT}", 8, muted, MONO,
                          extra=' letter-spacing="0.08em"'))

    # Detail A: a circle on the focal room, a horizontal leader, a tag, and the enlarged inset
    x, y, w, h = room_box[sec.detail_of]
    cx, cy, r = x + w / 2, y + h / 2, 56
    inset_h = sum(p.value for p in sec.parts) * SCALE * sec.enlarge
    inset_y = cy - inset_h / 2 - 34
    o.append(f'<path d="M{f(cx + r)} {f(cy)} H{inset_x}" fill="none" stroke="{acc}" stroke-width="1" data-role="detail-leader"/>')
    o.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{r}" fill="none" stroke="{acc}" stroke-width="1.2" '
             f'stroke-dasharray="6,3" data-detail="A" data-detail-of="{sec.detail_of}"/>')
    o.append(f'<circle cx="700" cy="{f(cy)}" r="12" fill="{paper}" stroke="{acc}" stroke-width="1.2"/>')
    o.append(text(700, cy + 4, "A", 11, acc, MONO, 600))
    o.append(text(inset_x, inset_y - 10, f"DETAIL A · ×{sec.enlarge}", 8, muted, MONO, anchor="start",
                  extra=' letter-spacing="0.14em"'))
    o.append(f'<g data-detail-inset="A" data-enlarge="{sec.enlarge}">')
    py = inset_y
    for part in sec.parts:
        ph = part.value * SCALE * sec.enlarge
        o.append(f'<rect x="{inset_x}" y="{f(py)}" width="{inset_w}" height="{f(ph)}" fill="{sk["base"]}" stroke="{ink}" '
                 f'stroke-width="1" data-detail-part="{part.id}" data-name="{part.name}" data-value="{part.value}"/>')
        py += ph
    py = inset_y
    for part in sec.parts:
        ph = part.value * SCALE * sec.enlarge
        mid = inset_x + inset_w / 2
        if ph < ONE_LINE:
            o.append(f'<text x="{f(mid)}" y="{f(py + ph / 2 + 4)}" fill="{ink}" font-size="12" font-weight="600" '
                     f'font-family="{SANS}" text-anchor="middle" data-label-of="{part.id}">{part.name}'
                     f'<tspan fill="{muted}" font-weight="400" font-family="{MONO}" font-size="9" '
                     f'data-value-of="{part.id}"> · {part.value} {UNIT}</tspan></text>')
        else:
            o.append(text(mid, py + ph / 2 - 1, part.name, 12, ink, SANS, 600, extra=f' data-label-of="{part.id}"'))
            o.append(text(mid, py + ph / 2 + 13, f"{part.value} {UNIT}", 9, muted, MONO, extra=f' data-value-of="{part.id}"'))
        py += ph
    o.append("</g>")

    # scale bar and title block
    sb_y = foot + 40
    o.append(f'<g data-role="scale-bar" data-length="100">')
    for i, (a, b) in enumerate(((0, 25), (25, 50), (50, 100))):
        fill = ink if i % 2 == 0 else sk["base"]
        o.append(f'<rect x="{X0 + a * SCALE}" y="{sb_y}" width="{(b - a) * SCALE}" height="6" fill="{fill}" '
                 f'stroke="{ink}" stroke-width="1"/>')
    o.append("</g>")
    for v in (0, 50, 100):
        o.append(text(X0 + v * SCALE, sb_y + 20, f"{v}" + (f" {UNIT}" if v == 100 else ""), 9, muted, MONO))
    o.append(text(X0, sb_y - 8, f"SCALE · 1 PX = {SCALE} {UNIT.upper()}", 8, muted, MONO, anchor="start",
                  extra=' letter-spacing="0.14em"'))
    tb_x, tb_w = 440, 200
    o.append(f'<g data-role="title-block" data-total="{total}">')
    o.append(f'<rect x="{tb_x}" y="{sb_y - 20}" width="{tb_w}" height="48" fill="none" stroke="{ink}" stroke-width="1"/>')
    o.append(f'<line x1="{tb_x + 136}" y1="{sb_y - 20}" x2="{tb_x + 136}" y2="{sb_y + 28}" stroke="{ink}" stroke-width="1"/>')
    o.append(text(tb_x + 8, sb_y - 6, "SECTION A–A", 8, muted, MONO, anchor="start", extra=' letter-spacing="0.14em"'))
    o.append(text(tb_x + 8, sb_y + 16, "Checkout · p95", 12, ink, SANS, 600, anchor="start"))
    o.append(text(tb_x + 168, sb_y - 6, "TOTAL", 8, muted, MONO, extra=' letter-spacing="0.14em"'))
    o.append(text(tb_x + 168, sb_y + 16, f"{total} {UNIT}", 11, ink, MONO, 600))
    o.append("</g>")
    o.append("</g>")

    if blueprint:
        o += blueprint_layer(sec, slug, storeys, rooms, slabs, roof, foot, vh, total, run_up, run_down,
                            (inset_x, inset_y, sec.enlarge))
    return "\n        ".join(o), vh


def blueprint_layer(sec, slug, storeys, rooms, slabs, roof, foot, vh, total, run_up, run_down, inset):
    """The construction drawing under the ink: same geometry, dimension strings, dark-skin tokens."""
    bp = SKINS["dark"]
    line, dim, paper = "rgba(247,245,240,0.70)", bp["ink"], bp["paper"]
    o = [f'<g data-role="blueprint" class="bp" aria-hidden="true" clip-path="url(#{slug}-bp-closed)">',
         f'<rect x="0" y="0" width="1000" height="{vh}" fill="{paper}"/>',
         f'<rect x="0" y="0" width="1000" height="{vh}" fill="url(#{slug}-grid)"/>']
    for x, y, w, h in slabs:
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{line}" stroke-width="1"/>')
    for st, room, (x, y, w, h) in rooms:
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{line}" stroke-width="1"/>')
        o.append(text(x + 6, y + 12, f"{room.id.upper()} · H {room.value}", 8, bp["muted"], MONO, anchor="start",
                      extra=f' data-dim-of="{room.id}" data-value="{room.value}"'))
    o.append(f'<line x1="160" y1="{GRADE}" x2="720" y2="{GRADE}" stroke="{bp["accent"]}" stroke-width="1.5"/>')
    o.append(text(168, GRADE - 6, "DATUM ±0 · EDGE", 8, bp["accent"], MONO, anchor="start", extra=' letter-spacing="0.12em"'))
    # one chain of storey dimensions and two overall dimensions on the right
    for st in sec.storeys:
        x, y, w, h = storeys[st.id]
        o += dimension(664, y, y + h, st.value, line, dim, f' data-dim-of="{st.id}" data-value="{st.value}"')
    o += dimension(712, roof, GRADE, run_up, line, dim, f' data-dim-of="above" data-value="{run_up}"')
    o += dimension(712, GRADE, foot, run_down, line, dim, f' data-dim-of="below" data-value="{run_down}"')
    inset_x, inset_y, enlarge = inset
    py = inset_y
    for part in sec.parts:
        ph = part.value * SCALE * enlarge
        o.append(f'<rect x="{inset_x}" y="{f(py)}" width="200" height="{f(ph)}" fill="none" stroke="{line}" stroke-width="1"/>')
        o += dimension(inset_x - 16, py, py + ph, part.value, line, dim,
                       f' data-dim-of="{part.id}" data-value="{part.value}"', left=True)
        py += ph
    o.append(text(200, foot + 24, f"OVERALL {total} {UNIT.upper()} · SLABS {SLAB} PX, NO TIME", 8, bp["muted"], MONO,
                  anchor="start", extra=f' data-dim-of="total" data-value="{total}" letter-spacing="0.12em"'))
    o.append("</g>")
    # hover bays sit on top of everything; CSS opens the lens over the hovered bay and its neighbours
    bay_w = 1000 // BAYS
    for i in range(BAYS):
        o.append(f'<path class="bay bay-{i}" d="M{i * bay_w} 0 H{(i + 1) * bay_w} V{vh} H{i * bay_w} Z" '
                 f'fill="#ffffff" fill-opacity="0"/>')
    return o


def dimension(x, y0, y1, value, line, ink, extra, left=False):
    """A vertical dimension string: witness ticks at both ends and the value beside it."""
    mid = (y0 + y1) / 2
    out = [f'<line x1="{x}" y1="{f(y0)}" x2="{x}" y2="{f(y1)}" stroke="{line}" stroke-width="1"/>']
    for y in (y0, y1):
        out.append(f'<line x1="{x - 6}" y1="{f(y)}" x2="{x + 6}" y2="{f(y)}" stroke="{line}" stroke-width="1"/>')
    out.append(text(x - 8 if left else x + 8, mid + 3, str(value), 9, ink, MONO, 600,
                    anchor="end" if left else "start", extra=extra))
    return out


# ---------------------------------------------------------------- pages


def lens_css(slug):
    rules = []
    for i in range(BAYS):
        left = max(0, (i - 1) * 100 // BAYS)
        right = max(0, 100 - (i + 2) * 100 // BAYS)
        rules.append(f"    .diagram-container:has(.bay-{i}:hover) .bp {{ clip-path: inset(0 {right}% 0 {left}%); }}")
    return ("\n    .lens-bar { display: flex; align-items: center; justify-content: space-between; gap: 1rem;"
            " flex-wrap: wrap; margin: -0.75rem 0 1rem; font-family: var(--font-mono); font-size: 0.72rem;"
            " letter-spacing: 0.06em; color: var(--color-muted); }\n"
            "    .lens-bar label { display: inline-flex; align-items: center; gap: 0.5rem; cursor: pointer; }\n"
            "    .lens-bar input { accent-color: var(--color-accent); width: 1rem; height: 1rem; }\n"
            "    .lens-bar input:focus-visible { outline: 2px solid var(--color-accent); outline-offset: 2px; }\n"
            "    .bay { cursor: crosshair; }\n"
            + "\n".join(rules) + "\n"
            "    .frame:has(#" + slug + "-toggle:checked) .bp { clip-path: none; }\n")


def lens_bar(slug):
    return (f'    <div class="lens-bar">\n'
            f'      <span>Move across the drawing to see the blueprint.</span>\n'
            f'      <label for="{slug}-toggle"><input type="checkbox" id="{slug}-toggle"> Show the whole blueprint</label>\n'
            f'    </div>\n\n')


def render_all() -> dict[Path, str]:
    files: dict[Path, str] = {}
    for variant, skin, blueprint in (("", "light", False), ("-dark", "dark", False),
                                     ("-full", "light", False), ("-blueprint", "light", True)):
        sec = checkout()
        slug = sec.slug + variant
        body, vh = build_svg(sec, skin, blueprint, slug)
        if variant == "-full":
            html = FULL.format(eyebrow=EYEBROW, title=sec.title, font=FONT_LINK, slug=slug, desc=sec.desc, vh=vh,
                               body=body, subtitle=sec.subtitle, cards=cards_html(sec.cards), footer=sec.footer)
        else:
            sk = SKINS[skin]
            html = MINIMAL.format(eyebrow=EYEBROW, title=sec.title, font=FONT_LINK, slug=slug, desc=sec.desc, vh=vh,
                                  body=body, **{k: sk[k] for k in ("paper", "ink", "muted", "accent")})
            if blueprint:
                html = html.replace("  </style>", lens_css(slug) + "  </style>", 1)
                html = html.replace('    <div class="diagram-container">', lens_bar(slug) + '    <div class="diagram-container">', 1)
        files[ASSETS / f"example-{slug}.html"] = html
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if any generated example differs from disk")
    args = parser.parse_args()
    stale = []
    files = render_all()
    for path, html in files.items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current != html:
            if args.check:
                stale.append(path.relative_to(ROOT).as_posix())
            else:
                path.write_text(html, encoding="utf-8", newline="\n")
                print(f"wrote {path.relative_to(ROOT).as_posix()}")
    if stale:
        print("stale section examples (run scripts/build-section-examples.py):")
        for name in stale:
            print(f"  - {name}")
        return 1
    if args.check:
        print(f"OK section examples: {len(files)} files up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
