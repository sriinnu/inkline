#!/usr/bin/env python3
"""Build the axonometric plan examples: one plate, a floor or a site, carrying boxes.

Coordinates come from the projection in axonometry.py. Boxes are painted back to
front by their footprints, and rooms or buildings carry upright tags;
verify-axonometric-plan.py recomputes all of it from what each element declares.

    python3 scripts/build-axonometric-plan-examples.py          # write the examples
    python3 scripts/build-axonometric-plan-examples.py --check  # fail if any file is stale
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter
from heapq import heappop, heappush
from itertools import groupby
from pathlib import Path

# `python -I` leaves this folder off sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from axonometry import (MONO, SANS, SKINS, Pen, Proj, Rect, bounds, caption, examples, f,  # noqa: E402
                        notes, prism, segment, shape, text, write_or_check)

TREE_TOP = {"light": "#c3c8cc", "dark": "#93a3b1"}
WALL = 6  # thickness
TRUNK = 8


@dataclass
class Box:
    rect: Rect
    h: int
    kind: str = "furniture"  # wall | furniture | building | tree | rack
    inset_top: bool = False
    step: int = 0
    name: str = ""
    sub: str = ""
    focal: bool = False
    tag_at: tuple | None = None


@dataclass
class Room:
    name: str
    sub: str
    rect: Rect
    tag_at: tuple
    focal: bool = False
    step: int = 0


@dataclass
class Plan:
    title: str
    lede: str
    desc: str
    plate: Rect
    plate_t: int
    boxes: list
    notes: list
    footer: str
    note: tuple  # (cue, sentence) under the drawing
    rooms: list = field(default_factory=list)
    roads: list = field(default_factory=list)      # flat strips on the plate
    centres: list = field(default_factory=list)    # their dashed centre lines
    steps: int = 0
    phases: dict = field(default_factory=dict)     # step -> spoken label, when boxes appear by zone


def walls(table: str) -> list[Box]:
    """Cut walls from `h y: from-to ...` (along x) and `v x: from-to ...` (along y) entries."""
    boxes = []
    for run in table.split("|"):
        head, spans = run.split(":")
        axis, at = head.split()
        at = int(at)
        for span in spans.split():
            a, b = map(int, span.split("-"))
            rect = Rect(a, at, b, at + WALL) if axis == "h" else Rect(at, a, at + WALL, b)
            boxes.append(Box(rect, 22, "wall"))
    return boxes


def stock(table: str, step: int = 0) -> list[Box]:
    """Furniture from `x0 y0 x1 y1 h [top] [rack]` entries; `top` draws an inset top face."""
    boxes = []
    for entry in table.split(","):
        x0, y0, x1, y1, h, *flags = entry.split()
        boxes.append(Box(Rect(int(x0), int(y0), int(x1), int(y1)), int(h),
                         "rack" if "rack" in flags else "furniture", "top" in flags, step))
    return boxes


def rooms(table: str) -> list[Room]:
    """Rooms from rows of `name | sub | x0 y0 x1 y1 | tag x y [| focal or - [| step]]`."""
    made = []
    for row in table.strip().splitlines():
        name, sub, box, at, *rest = [cell.strip() for cell in row.split("|")]
        focal = bool(rest) and rest[0] == "focal"
        made.append(Room(name, sub, Rect(*map(int, box.split())), tuple(map(int, at.split())),
                         focal, int(rest[1]) if len(rest) > 1 else 0))
    return made


# ---------------------------------------------------------------- paint order


def top_of(b: Box, z):
    return z + b.h + (TRUNK if b.kind == "tree" else 0)


def behind(a: Rect, b: Rect) -> bool:
    """a lies wholly farther from the viewer than b."""
    return a.x1 <= b.x0 + 1e-6 or a.y1 <= b.y0 + 1e-6


def topological(nodes, edges, rank):
    """nodes in an order that respects edges, taking the lowest rank whenever there is a choice."""
    sorter = TopologicalSorter({n: () for n in nodes})
    for first, then in edges:
        sorter.add(then, first)
    try:
        sorter.prepare()
    except CycleError:
        raise ValueError("boxes form a depth cycle; move or split one, or one phase would have to "
                         "paint on both sides of another box") from None
    waiting = []
    while sorter.is_active():
        for n in sorter.get_ready():
            heappush(waiting, (rank(n), n))
        _, n = heappop(waiting)
        yield n
        sorter.done(n)


def paint_order(P: Proj, boxes: list[Box], z, by_phase: bool = False) -> list[Box]:
    """Back to front. With by_phase, the boxes of one step stay together so they can appear as one."""
    seen = [bounds(prism(P, b.rect, z, top_of(b, z))["poly"]) for b in boxes]
    edges = [(i, j) for i, a in enumerate(boxes) for j, b in enumerate(boxes)
             if i != j and seen[i][0] < seen[j][2] and seen[j][0] < seen[i][2]
             and seen[i][1] < seen[j][3] and seen[j][1] < seen[i][3]
             and behind(a.rect, b.rect) and not behind(b.rect, a.rect)]
    nearness = [(b.rect.x0 + b.rect.y0, b.rect.x0) for b in boxes]
    first = {}
    group = [first.setdefault(b.step, i) if by_phase and b.step else i for i, b in enumerate(boxes)]
    members = {g: [i for i in range(len(boxes)) if group[i] == g] for g in group}
    between = [(group[i], group[j]) for i, j in edges if group[i] != group[j]]
    order = []
    for g in topological(members, between, lambda g: min(nearness[i] for i in members[g])):
        within = [(i, j) for i, j in edges if group[i] == g == group[j]]
        order += topological(members[g], within, nearness.__getitem__)
    return [boxes[i] for i in order]


# ---------------------------------------------------------------- marks


def draw_tree(pen, b, z, skin):
    sk = pen.sk
    crown = prism(pen.P, b.rect, z + TRUNK, z + TRUNK + b.h)
    trunk = prism(pen.P, Rect.around(*b.rect.mid(), 1.5), z, z + TRUNK)
    return [shape(crown["sil"], sk["base"], role="silhouette"),
            shape(trunk["sil"], sk["chip_side"]),
            shape(crown["sil"], sk["base"]),
            shape(crown["right"], f'rgba({sk["ink_rgb"]},0.12)'),
            shape(crown["top"], TREE_TOP[skin]),
            shape(crown["sil"], line=sk["sil"], width=0.6)]


def draw_rack(pen, b, z):
    """Shelving: a shelf line every 14 units and an upright about every 30."""
    P, r, (tones, line, inner) = pen.P, b.rect, pen.style(False)
    pr, marks = pen.solid(r, z, z + b.h, tones)
    for shelf in range(int(z) + 14, int(z + b.h), 14):
        a, c, e = P.iso(r.x0, r.y1, shelf), P.iso(r.x1, r.y1, shelf), P.iso(r.x1, r.y0, shelf)
        marks.append(shape(f"M {f(a[0])} {f(a[1])} L {f(c[0])} {f(c[1])} L {f(e[0])} {f(e[1])}",
                           line=inner, width=0.6))
    bays = max(1, round((r.x1 - r.x0) / 30))
    for i in range(1, bays):
        x = r.x0 + (r.x1 - r.x0) * i / bays
        marks.append(segment(P.iso(x, r.y1, z), P.iso(x, r.y1, z + b.h), inner, 0.6))
    return marks + pen.edges(pr, line, inner, 0.8)


def draw_box(pen, b, z, skin):
    """One box as a <g data-box>, its silhouette first."""
    declared = z
    if b.kind == "tree":
        marks, declared = draw_tree(pen, b, z, skin), z + TRUNK
    elif b.kind == "rack":
        marks = draw_rack(pen, b, z)
    else:
        tones, line, inner = pen.style(b.focal)
        pr, marks = pen.solid(b.rect, z, z + b.h, tones)
        if b.inset_top:
            marks.append(pen.flat(b.rect.inset(3), z + b.h, line=inner, width=0.6))
        marks += pen.edges(pr, line, inner, 1.0 if b.kind in ("wall", "building") else 0.8)
    attrs = f'data-box data-rect="{b.rect.attr()}" data-z="{f(declared)}" data-h="{f(b.h)}" data-kind="{b.kind}"'
    attrs += f' data-name="{b.name}"' if b.name else ""
    attrs += " data-focal" if b.focal else ""
    return f"<g {attrs}>{''.join(marks)}</g>"


def tag(pen, name, sub, at, z, focal):
    """An upright tag on an opaque backing, centred on the plan point it names."""
    sk = pen.sk
    x, y = pen.P.iso(*at, z)
    widest = max(len(name) * 12 * 0.6, len(sub) * 8 * 0.62 + len(sub) * 0.64)
    width = math.ceil((widest + 16) / 4) * 4
    return (f'<g data-role="tag" data-name="{name}" data-at="{f(at[0])} {f(at[1])} {f(z)}">'
            f'<rect x="{f(x - width / 2)}" y="{f(y - 16)}" width="{width}" height="32" rx="2" '
            f'fill="{sk["base"]}" stroke="{sk["accent" if focal else "rule"]}" stroke-width="0.8"/>'
            + text(x, y, name, sk["accent" if focal else "ink"], 12, SANS, role="name", anchor="middle", weight="600")
            + text(x, y + 11, sub, sk["accent" if focal else "muted"], 8, MONO, anchor="middle", spacing="0.08em")
            + "</g>")


def appearing(step, label, inner):
    return f'<g data-motion-item data-step="{step}" data-appear aria-label="{label}">{inner}</g>'


# ---------------------------------------------------------------- one figure


def by_zone(pen, plan, top, skin):
    """A floor revealed zone by zone: each phase's boxes as one group, then every tag."""
    out, shown = [], []
    for step, run in groupby(paint_order(pen.P, plan.boxes, top, by_phase=True), key=lambda b: b.step):
        drawn = [draw_box(pen, b, top, skin) for b in run]
        if step:
            shown.append(step)
            out.append(appearing(step, plan.phases[step], "".join(drawn)))
        else:
            out += drawn
    if shown != sorted(set(shown)):
        raise ValueError(f"phases paint in the order {shown}; number them back to front, one run each")
    staged = {}
    for room in plan.rooms:
        mark = tag(pen, room.name, room.sub, room.tag_at, top, room.focal)
        if room.step:
            staged.setdefault(room.step, []).append((room.name, mark))
        else:
            out.append(mark)
    for step, named in sorted(staged.items()):
        names, marks = zip(*named)
        out.append(appearing(step, f"{' and '.join(names)} tagged", "".join(marks)))
    return out


def all_at_once(pen, plan, top, skin, motion):
    """Boxes back to front, then the tags; in motion a building arrives with its own tag."""
    out, tags = [], []
    for b in paint_order(pen.P, plan.boxes, top):
        drawn = draw_box(pen, b, top, skin)
        if b.kind != "building":
            out.append(drawn)
            continue
        mark = tag(pen, b.name, b.sub, b.tag_at or b.rect.mid(), top + b.h, b.focal)
        if motion and b.step:
            out.append(appearing(b.step, f"{b.name}, {b.sub}", drawn + mark))
        else:
            out.append(drawn)
            tags.append(mark)
    return out + tags + [tag(pen, r.name, r.sub, r.tag_at, top, r.focal) for r in plan.rooms]


def draw(plan: Plan, skin: str, motion: bool, slug: str):
    """The SVG body, its height and the number of motion steps."""
    sk, top = SKINS[skin], plan.plate_t
    flat = Proj(0, 0)
    points = prism(flat, plan.plate, 0, top)["poly"]
    for b in plan.boxes:
        points += prism(flat, b.rect, top, top_of(b, top))["poly"]
    minx, miny, maxx, maxy = bounds(points)
    ox = round(((1000 - (maxx - minx)) / 2 - minx) / 4) * 4
    oy = round((48 - miny) / 4) * 4
    height = math.ceil((oy + maxy + 72) / 4) * 4
    pen = Pen(Proj(ox, oy), sk)
    ink = sk["ink_rgb"]

    pr, slab = pen.solid(plan.plate, 0, top, sk["shade"])
    slab += pen.edges(pr, sk["sil"], sk["inner"])
    out = [f'<rect width="100%" height="100%" fill="{sk["paper"]}"/>',
           f'<g data-axo-plan data-origin="{f(ox)} {f(oy)}">',
           f'<g data-plate data-rect="{plan.plate.attr()}" data-z="0" data-t="{f(top)}">{"".join(slab)}</g>']
    out += [pen.flat(road, top, f"rgba({ink},0.07)") for road in plan.roads]
    out += [segment(pen.P.iso(*a, top), pen.P.iso(*b, top), f"rgba({ink},0.25)", 0.8, dash="6,5")
            for a, b in plan.centres]
    for room in plan.rooms:
        focal = " data-focal" if room.focal else ""
        tint = pen.flat(room.rect, top, f'rgba({sk["acc_rgb"]},0.12)') if room.focal else ""
        out.append(f'<g data-room data-name="{room.name}" data-rect="{room.rect.attr()}"{focal}>{tint}</g>')

    if motion and plan.phases:
        out += by_zone(pen, plan, top, skin)
    else:
        out += all_at_once(pen, plan, top, skin, motion)
    out.append("</g>")
    out += caption(sk, *plan.note, ox + minx, height - 28, 120)
    return "\n        ".join(out), height, plan.steps


# The source is the finished plan; the player lets each phase drop in, never further than 16px.
APPEAR_CSS = """\
    .motion-ready [data-motion-item][data-appear]:not(.is-visible) { opacity: 0; transform: translateY(-16px); transition: none; }
"""


# ---------------------------------------------------------------- the plans


def library() -> Plan:
    cut = walls("h 0: 0-400 | v 0: 6-260 | h 254: 6-44 100-394 | v 394: 6-254 | h 150: 6-62 122-250"
                " | v 250: 6-30 68-112 162-254 | v 136: 156-182 232-254 | h 84: 256-318 362-394")
    stacks = stock(", ".join(f"{x} {y} {x + 90} {y + 12} 40 rack" for y in (20, 60, 100) for x in (26, 136)))
    other = stock("24 184 104 200 18 top, 22 224 46 242 12, 162 178 228 196 10 top, 162 218 228 236 10 top,"
                  " 292 30 360 54 10 top, 264 104 278 168 14, 374 104 388 236 14 top")
    cushions = [Box(Rect.around(x, y, r, r), 8, inset_top=True)
                for x, y, r in ((318, 136, 13), (344, 172, 10), (306, 190, 11))]
    return Plan(
        "Branch library · Noise on one side, quiet on the other",
        "A single floor with its walls cut low. The reading room sits between the busy front desk and the stacks.",
        "Axonometric floor plan of a branch library with book stacks, a front desk, a reading room, a study room "
        "and a children's corner, with the reading room as the focal room.",
        Rect(0, 0, 400, 260), 6, cut + stacks + other + cushions,
        notes(("The reading room is the point",
               "It is the room people stay in, and the one that suffers first when noise carries. It takes the "
               "accent so a change nearby can be judged against it."),
              ("Reading the plan", ["Long shelving runs are the stacks", "Walls are cut low so shelves show",
                                    "Low round seats are for children", "A gap in a wall is a doorway"]),
              ("When to use it", "Refits, accessibility reviews and volunteer briefings. A catalogue of shelf "
                                 "marks belongs in a list instead.")),
        "branch library · axonometric plan",
        ("IN FOCUS", "The reading room is one door from the desk and a wall away from the children's corner."),
        rooms("""
        Stacks        | six bays      | 6 6 250 150     | 124 134
        Front desk    | loans, returns | 6 156 136 254   | 66 240
        Reading room  | 12 chairs     | 142 156 250 254 | 196 209 | focal
        Study room    | bookable      | 256 6 394 84    | 318 72
        Children      | story corner  | 256 90 394 254  | 322 236
        """))


def bakery() -> Plan:
    cut = walls("h 0: 0-380 | v 0: 6-280 | h 274: 6-60 108-374 | v 374: 6-274 | h 130: 6-160 214-374"
                " | v 238: 6-58 104-130")
    ovens = stock("26 14 70 48 34 top, 82 14 126 48 34 top, 164 18 190 44 26, 40 76 196 102 16 top", step=1)
    cold = stock("262 22 354 36 40 rack, 262 68 354 82 40 rack")
    counter = stock("14 148 28 236 30 rack, 62 168 214 188 20 top, 224 168 258 188 28 top", step=2)
    seats = [Box(Rect.around(x, y, 11, 11), 12, inset_top=True, step=3)
             for x, y in ((132, 236), (200, 236), (290, 224))]
    seats += stock("354 152 368 252 8", step=3)
    return Plan(
        "Neighbourhood bakery · From oven to counter",
        "Bread moves one way, from the ovens at the back, past the counter, to the tables by the window.",
        "Axonometric floor plan of a bakery with a bake room, a cold store, a shop counter and a small cafe, with "
        "the bake room as the focal room.",
        Rect(0, 0, 380, 280), 6, cut + ovens + cold + counter + seats,
        notes(("The ovens set the day",
               "Nothing is sold until it has been baked, and two deck ovens limit how much that is. The bake room "
               "takes the accent for that reason."),
              ("Reading the plan", ["The two tall blocks at the back are ovens",
                                    "Shelving by the left wall holds bread for sale",
                                    "Dough rests in the cold store overnight", "A gap in a wall is a doorway"]),
              ("When to use it", "Fit-out briefs and early-shift training. Recipes and timings belong in a table.")),
        "bakery · axonometric plan",
        ("IN FOCUS", "One doorway joins the bake room to the shop, so trays and staff share it."),
        rooms("""
        Bake room  | 2 deck ovens | 6 6 238 130     | 112 122 | focal | 1
        Cold store | dough, dairy | 244 6 374 130   | 308 112
        Counter    | bread, till  | 6 136 374 200   | 284 184 | -     | 2
        Cafe       | 8 seats      | 6 200 374 274   | 68 256  | -     | 3
        """),
        steps=3, phases={1: "The bake room: ovens, mixer and bench", 2: "The shop: bread shelves and counter",
                         3: "The cafe: tables and the window bench"})


def repair_workshop() -> Plan:
    cut = walls("h 0: 0-440 | v 0: 6-240 | h 234: 6-32 84-434 | v 434: 6-234 | v 120: 6-92 148-234"
                " | v 316: 6-54 108-234")
    intake = stock("20 22 102 36 40 rack, 20 66 102 80 40 rack, 36 146 92 166 20 top", step=1)
    benches = stock("148 34 208 60 16 top, 232 34 292 60 16 top, 148 112 208 138 16 top,"
                    " 232 112 292 138 16 top, 154 204 284 216 24 rack", step=2)
    stools = [Box(Rect.around(x, y, 7, 7), 10, step=2) for x in (178, 262) for y in (76, 154)]
    testing = stock("342 30 412 54 28 top, 342 100 364 164 14 top, 388 148 424 162 36 rack", step=3)
    return Plan(
        "Repair workshop · One bench per job",
        "A broken item comes in on the left, is fixed in the middle and is tested on the right before pickup.",
        "Axonometric floor plan of a repair workshop with intake shelves, four repair benches with a parts rack, "
        "and a test area, with the benches as the focal room.",
        Rect(0, 0, 440, 240), 6, cut + intake + benches + stools + testing,
        notes(("Benches are the limit",
               "Intake can stack up on the shelves and testing is quick. The number of benches decides how many "
               "repairs finish in a day."),
              ("Reading the plan", ["Tall shelving holds jobs that are waiting", "Each bench has one stool",
                                    "Spare parts sit behind the benches", "A gap in a wall is a doorway"]),
              ("When to use it", "Moving premises, adding a bench or training a volunteer. For turnaround times, "
                                 "use a chart.")),
        "repair workshop · axonometric plan",
        ("IN FOCUS", "Work flows left to right; a job waits on a shelf until a bench is free."),
        rooms("""
        Intake  | drop-off       | 6 6 120 234     | 64 204  | -     | 1
        Benches | 4 stations     | 126 6 316 234   | 220 178 | focal | 2
        Testing | check, collect | 322 6 434 234   | 378 204 | -     | 3
        """),
        steps=3, phases={1: "Intake: shelves and the drop-off desk",
                         2: "Repair: benches, stools and the parts rack", 3: "Testing and pickup"})


def harbour() -> Plan:
    def building(box, h, name, step, **more):
        return Box(Rect(*box), h, "building", True, step, name, f"phase {step}", **more)

    buildings = [
        building((36, 34, 136, 92), 36, "Cold store", 1),
        building((190, 26, 322, 84), 24, "Auction hall", 1, focal=True),
        building((372, 30, 420, 78), 60, "Ice plant", 2),
        building((34, 196, 134, 232), 32, "Net lofts", 2),
        building((322, 190, 376, 246), 20, "Chandlery", 3),
        building((418, 174, 450, 206), 52, "Harbour office", 3),
    ]
    boats = [Box(Rect(x, y, x + 22, y + length, 10), 8, inset_top=True)
             for x, y, length in ((182, 168, 52), (226, 192, 64), (268, 172, 44))]
    bollards = [Box(Rect.around(x, 158, 3, 3), 7) for x in (24, 74, 124, 330, 380, 430)]
    trees = [Box(Rect.around(x, y, 9, 9), 6, "tree") for x, y in ((24, 112), (156, 112), (438, 112), (24, 260))]
    return Plan(
        "Fishing harbour · Keeping the catch cold",
        "A quay road divides the sheds from the basin. The rebuild runs in three phases, starting with the two "
        "buildings every landing passes through.",
        "Harbour site plan with a cold store and auction hall in phase 1, an ice plant and net lofts in phase 2, "
        "and a chandlery and harbour office in phase 3, with the auction hall as the focal building.",
        Rect(0, 0, 460, 280, 10), 8, buildings + boats + bollards + trees,
        notes(("The auction hall comes first",
               "Boats earn nothing until the catch is sold. The hall takes the accent and reopens in the first "
               "phase, beside the cold store that feeds it."),
              ("Reading the site", ["The darker inset below the road is water", "Boats show where landings happen",
                                    "Taller blocks are taller buildings", "Each tag carries its phase"]),
              ("When to use it", "Consultations and phasing reviews. Dates and dependencies belong in a Gantt "
                                 "chart.")),
        "fishing harbour · axonometric plan",
        ("IN FOCUS", "The catch goes from the quay to the auction hall and straight into the cold store."),
        roads=[Rect(0, 132, 460, 152), Rect(160, 164, 308, 280)],
        centres=[((0, 142), (460, 142))], steps=3)


FIGURES = {"axonometric-plan": library, "axonometric-plan-bakery": bakery,
           "axonometric-plan-repair-workshop": repair_workshop, "axonometric-plan-harbour": harbour}
ANIMATED = ("axonometric-plan-bakery", "axonometric-plan-repair-workshop", "axonometric-plan-harbour")


def render_all() -> dict[Path, str]:
    return examples(FIGURES, draw, kicker="Axonometric plan", animated=ANIMATED, css=APPEAR_CSS,
                    fallback="The complete site plan is shown above.")


if __name__ == "__main__":
    sys.exit(write_or_check(render_all(), "axonometric plan", "build-axonometric-plan-examples.py",
                            __doc__.splitlines()[0]))
