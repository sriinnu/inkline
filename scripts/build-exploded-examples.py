#!/usr/bin/env python3
"""Build the exploded axonometric examples.

Every coordinate comes from the projection in axonometry.py (see
references/type-exploded.md), so a changed model is simply rebuilt, and
verify-exploded.py can recompute each silhouette from what its part declares.

    python3 scripts/build-exploded-examples.py          # write the examples
    python3 scripts/build-exploded-examples.py --check  # fail if any file is stale
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

# `python -I` leaves this folder off sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from axonometry import (MONO, SANS, SKINS, L, M, Pen, Proj, Rect, arc, band, bounds, caption,  # noqa: E402
                        examples, f, notes, outline, point, prism, segment, shape, text, walk,
                        write_or_check)


@dataclass
class Part:
    key: str
    name: str
    sub: str
    rect: Rect
    t: int
    closed_z: int
    kind: str = "slab"
    level: str = ""   # neighbours with the same level lift together
    z: int = 0


def read_parts(table: str) -> list[Part]:
    """Parts from rows of `key | name | sub | x0 y0 x1 y1 r | t | closed z [| kind [| level]]`."""
    parts = []
    for row in table.strip().splitlines():
        key, name, sub, box, t, closed, *rest = [cell.strip() for cell in row.split("|")]
        parts.append(Part(key, name, sub, Rect(*map(int, box.split())), int(t), int(closed), *rest))
    return parts


# ---------------------------------------------------------------- what sits on each kind of part
# Each takes the pen, the part, the height of its top face and whether it is focal.


def disc(x, y, radius):
    return Rect.around(x, y, radius, radius)


def ring(cx, cy, radius, count, turn=0.0):
    """Points around a circle, farthest from the viewer first."""
    steps = (math.radians(turn + 360 * i / count) for i in range(count))
    return sorted(((cx + radius * math.cos(a), cy + radius * math.sin(a)) for a in steps), key=sum)


def rings(pen, part, z, focal, *radii):
    inner = pen.style(focal)[2]
    return [pen.flat(disc(*part.rect.mid(), radius), z, line=inner, width=0.8) for radius in radii]


def diffuser(pen, part, z, focal):
    return rings(pen, part, z, focal, 60, 42, 24)


def emitters(pen, part, z, focal):
    cx, cy = part.rect.mid()
    marks = rings(pen, part, z, focal, 56, 30)
    for spot in ring(cx, cy, 43, 10, 9):
        marks += pen.chip(Rect.around(*spot, 5, 1), z, z + 3)
    return marks + pen.chip(Rect.around(cx, cy, 11, 2), z, z + 2)


def fins(pen, part, z, focal):
    cx, cy = part.rect.mid()
    marks = []
    for offset in range(-36, 37, 12):
        reach = math.sqrt(52 ** 2 - offset ** 2)
        marks += pen.block(Rect(cx + offset - 2, cy - reach, cx + offset + 2, cy + reach), z, z + 7)
    return marks


def shade(pen, part, z, focal):
    cx, cy = part.rect.mid()
    return [*rings(pen, part, z, focal, 62), *pen.block(disc(cx, cy, 22), z, z + 8),
            *pen.block(disc(cx, cy, 7), z + 8, z + 20, top=pen.sk["chip_top"])]


def puck(pen, part, z, focal):
    cx, cy = part.rect.mid()
    grounds = pen.sk["accent" if focal else "chip_top"]
    marks = rings(pen, part, z, focal, 48)
    for radius, count in ((36, 14), (22, 9), (8, 4)):
        marks += [pen.flat(disc(*spot, 2.5), z, grounds) for spot in ring(cx, cy, radius, count, radius)]
    return marks


def screen_holes(pen, part, z, focal):
    cx, cy = part.rect.mid()
    spots = [spot for radius, count in ((48, 18), (32, 12), (16, 6)) for spot in ring(cx, cy, radius, count)]
    return [pen.flat(disc(*spot, 3), z, pen.sk["cavity"]) for spot in sorted([*spots, (cx, cy)], key=sum)]


def group(pen, part, z, focal):
    cx, cy = part.rect.mid()
    marks = [*rings(pen, part, z, focal, 64), *pen.block(disc(cx, cy, 34), z, z + 9)]
    marks.append(pen.flat(disc(cx, cy, 12), z + 9, pen.sk["cavity"]))
    for spot in ring(cx, cy, 51, 4, 45):
        marks += pen.block(disc(*spot, 6), z, z + 5, top=pen.sk["chip_top"])
    return marks


def bearing(pen, part, z, focal):
    cx, cy = part.rect.mid()
    ball = pen.sk["accent" if focal else "chip_top"]
    marks = rings(pen, part, z, focal, 34, 17)
    for spot in ring(cx, cy, 25.5, 9):
        marks += pen.block(disc(*spot, 6.5), z, z + 4, top=ball)
    return marks


def shell(pen, part, z, focal):
    cx, cy = part.rect.mid()
    marks = rings(pen, part, z, focal, 68)
    marks += [pen.flat(disc(*spot, 4), z, pen.sk["cavity"]) for spot in ring(cx, cy, 58, 16)]
    return marks + pen.block(disc(cx, cy, 30), z, z + 8) + [pen.flat(disc(cx, cy, 13), z + 8, pen.sk["cavity"])]


def freehub(pen, part, z, focal):
    cx, cy = part.rect.mid()
    marks = [*rings(pen, part, z, focal, 36), pen.flat(disc(cx, cy, 14), z, pen.sk["cavity"])]
    for spot in ring(cx, cy, 27, 8):
        marks += pen.block(Rect.around(*spot, 3.5, 1), z, z + 7, focal)
    return marks


def sprocket(pen, part, z, focal):
    cx, cy = part.rect.mid()
    reach = (part.rect.x1 - part.rect.x0) / 2
    marks = [pen.flat(disc(*spot, 3), z, pen.sk["chip_top"]) for spot in ring(cx, cy, reach - 7, 24)]
    marks += [pen.flat(disc(*spot, 11), z, pen.sk["cavity"]) for spot in ring(cx, cy, 38, 6, 30)]
    return marks + rings(pen, part, z, focal, 20)


def lockring(pen, part, z, focal):
    cx, cy = part.rect.mid()
    marks = [pen.flat(disc(cx, cy, 20), z, pen.sk["cavity"])]
    return marks + [pen.flat(Rect.around(*spot, 3, 1), z, pen.sk["chip_top"]) for spot in ring(cx, cy, 27, 12)]


def mesh(pen, part, z, focal):
    r, inner = part.rect.inset(14, 4), pen.style(focal)[2]
    along = [segment(pen.P.iso(x, r.y0, z), pen.P.iso(x, r.y1, z), inner, 0.5)
             for x in range(int(r.x0) + 8, int(r.x1), 10)]
    across = [segment(pen.P.iso(r.x0, y, z), pen.P.iso(r.x1, y, z), inner, 0.5)
              for y in range(int(r.y0) + 8, int(r.y1), 10)]
    return [pen.flat(r, z, line=inner, width=0.8), *along, *across]


def granules(pen, part, z, focal):
    r = part.rect
    grain = pen.sk["accent" if focal else "chip_top"]
    spots = sorted(((r.x0 + 26 + 14 * i + 6 * (j % 2), r.y0 + 20 + 13 * j)
                    for i in range(9) for j in range(6)), key=sum)
    return [pen.flat(r.inset(8), z, line=pen.style(focal)[2], width=0.8),
            *(pen.flat(Rect.around(x, y, 3 + (x + y) % 3 / 2, 1), z, grain) for x, y in spots)]


def beads(pen, part, z, focal):
    r = part.rect
    spots = sorted(((r.x0 + 30 + 20 * i, r.y0 + 24 + 20 * j) for i in range(6) for j in range(4)), key=sum)
    marks = [pen.flat(r.inset(8), z, line=pen.style(focal)[2], width=0.8)]
    for x, y in spots:
        marks += pen.block(disc(x, y, 7), z, z + 3)
    return marks


def cap(pen, part, z, focal):
    cx, cy = part.rect.mid()
    slots = [pen.flat(Rect(x - 4, cy - 30, x + 4, cy + 30, 4), z, pen.sk["cavity"])
             for x in (cx - 48, cx - 28, cx + 28, cx + 48)]
    return [*slots[:2], *pen.block(disc(cx, cy, 14), z, z + 9), *slots[2:]]


def silicon(pen, part, z, focal):
    sk, r = pen.sk, part.rect
    pins = [pen.flat(Rect.around(x, y, 2), z, sk["chip_top"])
            for x, y in sorted(((r.x0 + 12 + 11 * i, r.y0 + 12 + 11 * j)
                                for i in range(7) for j in range(7) if i in (0, 6) or j in (0, 6)), key=sum)]
    die = Rect.around(*r.mid(), 24, 3)
    return pins + pen.chip(die, z, z + 5) + [pen.flat(die.inset(8), z + 5, line=sk["lens_ring"], width=0.8)]


def memory(pen, part, z, focal):
    r = part.rect
    marks = []
    for x in (r.x0 + 10, r.x0 + 36, r.x0 + 62):
        marks += pen.chip(Rect(x, r.y0 + 14, x + 18, r.y1 - 14, 1), z, z + 3)
    return marks


def weights(pen, part, z, focal):
    r = part.rect
    fill = f'rgba({pen.sk["acc_rgb" if focal else "ink_rgb"]},{{:.2f}})'
    cells = sorted(((i, j) for i in range(11) for j in range(7)), key=sum)
    return [pen.flat(Rect(r.x0 + 12 + 16 * i, r.y0 + 12 + 16 * j, r.x0 + 24 + 16 * i, r.y0 + 24 + 16 * j), z,
                     fill.format(0.12 + (i * 5 + j * 3) % 7 / 12)) for i, j in cells]


def pipeline(pen, part, z, focal):
    r, inner = part.rect, pen.style(focal)[2]
    cy = r.mid()[1]
    marks = []
    for x in (r.x0 + 16, r.x0 + 76, r.x0 + 136):
        if x > r.x0 + 16:
            marks.append(segment(pen.P.iso(x - 16, cy, z), pen.P.iso(x, cy, z), inner, 0.8))
        marks += pen.block(Rect(x, cy - 30, x + 44, cy + 30, 8), z, z + 6)
    return marks


def context(pen, part, z, focal):
    sk, r = pen.sk, part.rect
    marks = []
    for row, width in enumerate((150, 104, 132, 78)):
        y = r.y0 + 16 + 26 * row
        marks.append(pen.flat(Rect(r.x0 + 16, y, r.x0 + 26, y + 10, 5), z, sk["accent"]))
        marks.append(pen.flat(Rect(r.x0 + 34, y + 2, r.x0 + 34 + width, y + 8, 3), z, f'rgba({sk["ink_rgb"]},0.28)'))
    return marks


def voice(pen, part, z, focal):
    sk, r = pen.sk, part.rect
    cy = r.mid()[1]
    marks = [pen.flat(r.inset(10), z, sk["screen"])]
    bright = "rgba(247,245,240,0.80)"
    marks.append(pen.flat(disc(r.x0 + 40, cy, 15), z, line=bright, width=1.2))
    for i, half in enumerate((8, 18, 30, 14, 36, 22, 10, 26, 6)):
        x = r.x0 + 72 + 13 * i
        marks.append(pen.flat(Rect(x, cy - half, x + 5, cy + half, 2.5), z, bright))
    return marks


# Detail set into the top face is painted before the outline; things standing on it, after.
INLAID = {draw.__name__: draw for draw in (diffuser, puck, screen_holes, mesh, granules, weights, context, voice)}
STANDING = {draw.__name__: draw for draw in (emitters, fins, shade, group, bearing, shell, freehub, sprocket,
                                             lockring, beads, cap, silicon, memory, pipeline)}


# ---------------------------------------------------------------- one part


def tray(pen, part, focal, uid):
    """The back of an open case: silhouette, rim, cavity and floor. front_wall() closes it."""
    sk, P, (tones, line, inner) = pen.sk, pen.P, pen.style(focal)
    rect, well = part.rect, part.rect.inset(5)
    z0, z1 = part.z, part.z + part.t
    pr = prism(P, rect, z0, z1)
    floor = outline(P, well, z0 + 3)
    marks = [shape(pr["sil"], sk["base"], role="silhouette"), pen.flat(rect, z1, sk["base"])]
    if tones[0]:
        marks.append(pen.flat(rect, z1, tones[0]))
    return marks + [
        pen.flat(well, z1, sk["base"]),
        pen.flat(well, z1, sk["cavity"]),
        f'<clipPath id="{uid}-cavity"><path d="{outline(P, well, z1)}"/></clipPath>',
        f'<g clip-path="url(#{uid}-cavity)">' + shape(floor, sk["base"]) + shape(floor, sk["floor"])
        + shape(floor, line=inner, width=0.8) + "</g>",
        pen.flat(well, z1, line=inner, width=0.8),
        shape(arc(P, rect, 135, 315, z1), line=line, width=1.2, join=True)]


def front_wall(pen, part, focal):
    """The near walls and rim of a case, painted over whatever sits inside it."""
    sk, P, (tones, line, inner) = pen.sk, pen.P, pen.style(focal)
    rect, well = part.rect, part.rect.inset(5)
    z0, z1 = part.z, part.z + part.t
    pr = prism(P, rect, z0, z1)
    rim = band(P, rect, z1, 135, -45, well, z1, -45, 135)
    marks = [shape(band(P, rect, z1, 135, -45, rect, z0, -45, 135), sk["base"]), shape(rim, sk["base"])]
    marks += [shape(d, tone) for d, tone in zip((rim, pr["left"], pr["right"]), tones) if tone]
    front = (f"{M(point(P, rect, 135, z1))} {L(point(P, rect, 135, z0))} "
             f"{walk(P, rect, 135, -45, z0)} {L(point(P, rect, -45, z1))}")
    return marks + [shape(arc(P, well, 135, -45, z1), line=inner, width=0.8),
                    shape(pr["edge"], line=line, width=1.2),
                    shape(front, line=line, width=1.2, join=True)]


def draw_part(pen, part, focal, uid):
    """The marks of one part and the point its leader starts from."""
    tones, line, inner = pen.style(focal)
    z0, z1 = part.z, part.z + part.t
    pr = prism(pen.P, part.rect, z0, z1)
    if part.kind == "housing":
        marks = tray(pen, part, focal, uid)
    else:
        _, marks = pen.solid(part.rect, z0, z1, tones)
        edges = pen.edges(pr, line, inner)
        if part.kind in STANDING:
            marks += edges + STANDING[part.kind](pen, part, z1, focal)
        else:
            inlay = INLAID.get(part.kind)
            marks += (inlay(pen, part, z1, focal) if inlay else []) + edges
    return "".join(marks), pr["anchor"]


# ---------------------------------------------------------------- layout

LABEL_PITCH = 36


def crosses(y, left, right, polygon):
    """Whether the horizontal run from left to right at height y passes through the polygon."""
    cuts = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                  for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1])
                  if (y1 - y) * (y2 - y) < 0)
    return any(a < right and b > left for a, b in zip(cuts[::2], cuts[1::2]))


def explode(floors: list[list[Part]], ratio: float) -> int:
    """Set each part's z and return the gap: the larger of ratio x top-face height and three
    thicknesses, raised 4 units at a time until leaders and labels are clear."""
    parts = [p for floor in floors for p in floor]
    level = [n for n, floor in enumerate(floors) for _ in floor]
    face = max((p.rect.x1 - p.rect.x0 + p.rect.y1 - p.rect.y0) / 2 for p in parts)
    thickest = max(p.t for p in parts if p.kind != "housing")
    gap = math.ceil(max(ratio * face, 3 * thickest) / 4) * 4
    while True:
        z = 0
        for floor in floors:
            for part in floor:
                part.z = z
            z += max(part.t for part in floor) + gap
        solids = [prism(Proj(0, 0), p.rect, p.z, p.z + p.t) for p in parts]
        column = max(s["rx"] for s in solids) + 48
        clashes = [(i, j, "leader") for i, a in enumerate(solids) for j, b in enumerate(solids)
                   if i != j and crosses(a["anchor"][1], a["anchor"][0] + 1, column, b["poly"])]
        heights = sorted((s["anchor"][1], level[i], parts[i].key, i) for i, s in enumerate(solids))
        clashes += [(a[3], b[3], "label") for a, b in zip(heights, heights[1:]) if b[0] - a[0] < LABEL_PITCH]
        # A wider gap cannot separate two parts that share a level.
        for i, j, what in clashes:
            if level[i] == level[j]:
                raise ValueError(f"{what}s of {parts[i].key} and {parts[j].key} collide on one level")
        if not clashes:
            return gap
        gap += 4


# ---------------------------------------------------------------- one figure


@dataclass
class Figure:
    title: str
    lede: str
    desc: str
    table: str
    focus: str
    notes: list
    footer: str
    gap: float = 0.5
    note: str = ""  # the caption under the focal layer


def label(sk, part, anchor, column, focal, motion):
    x, y = anchor
    cls = ' class="part-label"' if motion else ""
    return (f'<g data-role="label"{cls}>'
            + segment((x + 6, y), (column - 12, y), sk["lead_acc" if focal else "lead"], 0.8, role="leader")
            + f'<circle cx="{f(x)}" cy="{f(y)}" r="2" fill="{sk["accent" if focal else "ink"]}"/>'
            + text(column, y - 1, part.name, sk["ink"], 16, SANS, role="name", weight="600")
            + text(column, y + 15, part.sub, sk["accent" if focal else "muted"], 10, MONO, spacing="0.08em")
            + "</g>")


def draw(fig: Figure, skin: str, motion: bool, slug: str):
    """The SVG body, its height and the number of motion steps."""
    sk = SKINS[skin]
    parts = read_parts(fig.table)
    floors = [[part for _, part in run] for _, run in
              groupby(enumerate(parts), key=lambda item: item[1].level or item[0])]
    gap = explode(floors, fig.gap)
    level = [n for n, floor in enumerate(floors) for _ in floor]
    steps = len(floors)

    minx, miny, maxx, maxy = bounds([pt for p in parts for pt in prism(Proj(0, 0), p.rect, p.z, p.z + p.t)["poly"]])
    leaders, labels = 64, 240
    left = math.floor((1000 - (maxx - minx + leaders + labels)) / 2 / 4) * 4
    ox, oy = round((left - minx) / 4) * 4, round((40 - miny) / 4) * 4
    height = math.ceil((oy + maxy + (72 if fig.note else 32)) / 4) * 4
    column = ox + maxx + leaders
    P = Proj(ox, oy)
    pen = Pen(P, sk)

    def attributes(i):
        p = parts[i]
        words = (f'data-part="{p.key}" data-name="{p.name}" data-rect="{p.rect.attr()}" '
                 f'data-z="{f(p.z)}" data-t="{f(p.t)}" data-level="{level[i]}"')
        words += ' data-kind="housing"' if p.kind == "housing" else ""
        words += " data-focal" if p.key == fig.focus else ""
        return words + (f' data-closed-z="{f(p.closed_z)}"' if motion else "")

    def built(part, moving):
        focal = part.key == fig.focus
        marks, anchor = draw_part(pen, part, focal, f"{slug}-{part.key}")
        return marks, label(sk, part, anchor, column, focal, moving)

    base, top = parts[0], parts[-1]
    traces = "".join(segment(point(P, base.rect, angle, base.z + base.t), point(P, base.rect, angle, top.z),
                             sk["trace"], 0.8, role="trace", dash="4,3") for angle in (135, -45))
    marks, name = built(base, False)
    out = [f'<rect width="100%" height="100%" fill="{sk["paper"]}"/>',
           f'<g data-exploded data-origin="{f(ox)} {f(oy)}" data-gap="{f(gap)}">']
    if motion:
        out += [f"<g {attributes(0)}>{marks}</g>",
                f'<g data-motion-item data-step="{steps}" data-reveal aria-label="{base.name} stays put; '
                f'trace lines show where each part sat">{traces}{name}</g>']
    else:
        out += [traces, f"<g {attributes(0)}>{marks}{name}</g>"]

    for i, part in enumerate(parts[1:], 1):
        marks, name = built(part, motion)
        moving = ""
        if motion:
            moving = (f' data-motion-item data-step="{steps - level[i]}" style="--lift:{f(part.z - part.closed_z)}px" '
                      f'aria-label="{part.name} lifts clear"')
        out.append(f"<g {attributes(i)}{moving}>{marks}{name}</g>")
    if base.kind == "housing":
        front = front_wall(pen, base, base.key == fig.focus)
        out.insert(-1, f'<g data-part-front="{base.key}">{"".join(front)}</g>')
    out.append("</g>")
    if fig.note:
        out += caption(sk, "IN FOCUS", fig.note, left, height - 28, 104)
    return "\n        ".join(out), height, steps


# The source is the exploded frame; the player assembles it. Parts only travel straight up.
MOTION_CSS = """\
    .motion-ready [data-motion-item][data-part] { opacity: 1; transform: translateY(var(--lift)); }
    .motion-ready [data-motion-item][data-part].is-visible { transform: none; }
    .motion-ready[data-frame="start"] [data-motion-item][data-part] { transition: none; }
    .motion-ready [data-part] .part-label { opacity: 0; transition: none; }
    .motion-ready [data-part].is-visible .part-label { opacity: 1; transition: opacity var(--motion-fast) linear var(--motion-step); }
    .motion-ready [data-motion-item][data-reveal]:not(.is-visible) { opacity: 0; transform: none; transition: none; }
    html[data-motion="static"] .part-label { opacity: 1 !important; }
    html[data-motion="step"] .part-label { transition: none !important; }
    @media (prefers-reduced-motion: reduce) { .part-label { opacity: 1 !important; } }
    @media print { .part-label { opacity: 1 !important; } }
"""


# ---------------------------------------------------------------- the figures

FIGURES = {
    "exploded": lambda: Figure(
        "Desk lamp head · Four parts, one centre line",
        "The head of a desk lamp pulled straight apart. The light comes from one small board; the rest spreads "
        "it, cools it and hides it.",
        "Exploded view of a desk lamp head: diffuser, LED board, finned heat sink and shade, with the LED board "
        "as the focal part.",
        """
        diffuser | Diffuser  | frosted acrylic | 0 0 150 150 75 | 8  | 0  | diffuser
        leds     | LED board | ten emitters    | 7 7 143 143 68 | 5  | 8  | emitters
        sink     | Heat sink | cast aluminium  | 4 4 146 146 71 | 14 | 13 | fins
        shade    | Shade     | spun steel      | 0 0 150 150 75 | 32 | 27 | shade
        """, "leds",
        notes(("One board does the work",
               "Ten emitters on one board make all the light, so the board takes the accent. It is also the part "
               "that fails first when the heat has nowhere to go."),
              ("Following the stack", ["The diffuser faces the desk", "Every part shares one centre line",
                                       "Fins sit directly on the back of the board", "The shade closes the head"]),
              ("Where to stop", "Screws, wires and the arm are left out. A service manual needs them; this figure "
                                "only shows what the head is made of.")),
        "desk lamp · exploded axonometric", gap=0.6,
        note="The board sets brightness and colour; everything around it serves those two."),
    "exploded-espresso": lambda: Figure(
        "Espresso group · Where the shot happens",
        "The portafilter comes down and the parts above it separate. Water runs from the group head through a "
        "screen into the puck of coffee.",
        "Exploded view of an espresso machine group: the portafilter, the coffee puck inside it, the shower "
        "screen and the group head, with the puck as the focal part.",
        """
        holder | Portafilter   | brass, 58 mm    | 0 0 160 160 80    | 42 | 0  | housing
        puck   | Coffee puck   | 18 g, tamped    | 16 16 144 144 64  | 18 | 3  | puck
        screen | Shower screen | spreads water   | 13 13 147 147 67  | 6  | 42 | screen_holes
        head   | Group head    | 93 degrees      | 0 0 160 160 80    | 30 | 48 | group
        """, "puck",
        notes(("The puck is the variable",
               "Pressure and temperature are set by the machine. Grind, dose and tamp change with every shot, and "
               "all three live in the puck."),
              ("Following the stack", ["The portafilter is a cup, so its front wall paints last",
                                       "Water travels from the top part to the bottom one",
                                       "Holes in the screen are drawn where they sit", "One centre line throughout"]),
              ("Use it for", "Training notes and repair guides. For shot timing, a line chart says more.")),
        "espresso group · exploded axonometric", gap=0.6),
    "exploded-bike-hub": lambda: Figure(
        "Bicycle hub · The click behind the coasting",
        "A rear hub taken apart along its axle. Pedalling drives the freehub; stop pedalling and it spins free "
        "with a click.",
        "Exploded view of a rear bicycle hub: bearing, hub shell, freehub body, sprocket and lockring, with the "
        "freehub body as the focal part.",
        """
        bearing  | Bearing  | sealed, nine balls | 37 37 113 113 38 | 12 | 0  | bearing
        shell    | Hub shell | 32 spoke holes    | 0 0 150 150 75   | 30 | 12 | shell
        freehub  | Freehub  | pawls and ratchet  | 34 34 116 116 41 | 26 | 42 | freehub
        sprocket | Sprocket | 24 teeth           | 9 9 141 141 66   | 7  | 68 | sprocket
        lockring | Lockring | holds the stack    | 40 40 110 110 35 | 8  | 75 | lockring
        """, "freehub",
        notes(("The freehub lets you coast",
               "Small sprung pawls catch a toothed ring in one direction and skip over it in the other. When a "
               "hub slips or stops clicking, look here."),
              ("Following the stack", ["Parts come off the axle in this order", "Holes on the flange take the spokes",
                                       "Widths differ, the centre does not", "The lockring goes on last"]),
              ("Left out", "The axle, seals and spacers. Add them for a rebuild sheet, not for an explanation.")),
        "bicycle hub · exploded axonometric", gap=0.6),
    "exploded-water-filter": lambda: Figure(
        "Water filter · What the jug cartridge holds",
        "Water enters through the slots in the cap and leaves through the mesh at the bottom, passing two beds "
        "on the way.",
        "Exploded view of a water filter cartridge: outlet mesh, activated carbon, ion exchange resin, pre-filter "
        "and slotted cap, with the carbon bed as the focal layer.",
        """
        outlet | Outlet mesh | catches fines     | 0 0 180 120 44 | 7  | 0  | mesh
        carbon | Carbon      | taste and smell   | 0 0 180 120 44 | 22 | 7  | granules
        resin  | Resin       | softens the water | 0 0 180 120 44 | 18 | 29 | beads
        sieve  | Pre-filter  | grit and rust     | 0 0 180 120 44 | 7  | 47 | mesh
        cap    | Cap         | slotted inlet     | 0 0 180 120 44 | 16 | 54 | cap
        """, "carbon",
        notes(("Carbon is why it tastes better",
               "Activated carbon takes up the chlorine that you can smell. It fills up with use, and that is what "
               "the replacement date is really counting."),
              ("Following the stack", ["Read downward to follow the water", "Each bed keeps the same footprint",
                                       "Grains and beads are drawn to tell them apart, not to count",
                                       "The cap is on top"]),
              ("A caution", "A filter like this improves taste and hardness. It does not make unsafe water safe, "
                            "and the figure should never suggest it does.")),
        "water filter · exploded axonometric", gap=0.55),
    "exploded-on-device": lambda: Figure(
        "On-device assistant · Nothing leaves the laptop",
        "A local assistant pulled apart: the chip and memory at the bottom, then the model, the runtime, your own "
        "notes and the voice window.",
        "Exploded view of an on-device assistant: processor and memory side by side, then model weights, runtime, "
        "local context and the voice window, with local context as the focal layer.",
        """
        chip    | Processor     | neural engine     | 0 0 96 96 6    | 10 | 0  | silicon | hardware
        memory  | Memory        | shared, 16 GB     | 0 108 96 190 6 | 8  | 0  | memory  | hardware
        model   | Model weights | quantised, 4 bit  | 0 0 200 136 10 | 18 | 10 | weights
        runtime | Runtime       | tokens in and out | 0 0 200 136 10 | 8  | 28 | pipeline
        notes   | Your notes    | indexed locally   | 0 0 200 136 10 | 8  | 36 | context
        window  | Voice window  | push to talk      | 0 0 200 136 10 | 8  | 44 | voice
        """, "notes",
        notes(("The notes make it yours",
               "Any laptop can run the same weights. What the assistant knows about you is in a local index, and "
               "that is the layer worth protecting."),
              ("Following the stack", ["Processor and memory share a level", "The weights load into that memory",
                                       "Notes are read at question time", "No layer calls a server"]),
              ("The trade", "A local model is smaller than a hosted one. Draw this when privacy or offline use is "
                            "the point, and say what it gives up.")),
        "on-device assistant · exploded axonometric", gap=0.55,
        note="Delete the index and the assistant forgets you; swap the model and your notes stay put."),
}
ANIMATED = ("exploded-espresso", "exploded-bike-hub", "exploded-water-filter", "exploded-on-device")


def render_all() -> dict[Path, str]:
    return examples(FIGURES, draw, kicker="Exploded axonometric", animated=ANIMATED, css=MOTION_CSS,
                    fallback="The complete exploded diagram is shown above.", tokens={"--motion-fast": "160ms"})


if __name__ == "__main__":
    sys.exit(write_or_check(render_all(), "exploded", "build-exploded-examples.py", __doc__.splitlines()[0]))
