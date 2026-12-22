"""Drawings for the types about people and work: steps, roles, plans, platforms and causes."""
from __future__ import annotations

import html
from math import cos, radians, sin

import pageshell
from examples_technical import cell, chip
from figkit import MONO, Fig, Spec, f


# ---------------------------------------------------------------- process: lending a cargo bike
def process(g):
    steps, focal = ["BOOK", "CONFIRM", "HAND OUT", "RIDE", "RETURN", "INSPECT", "REPAIR", "REFUND"], 5
    lanes = ["BORROWER", "HOST", "WORKSHOP"]
    foot = 36 + 80 * len(lanes)
    cx = [198 + 112 * j for j in range(len(steps))]
    g.dots(g.vw, foot)
    for k, lane in enumerate(lanes):
        if k % 2 == 0:
            g.rect(140, 36 + 80 * k, g.vw - 140, 80, "ink@0.02")
        g.line(0, 36 + 80 * k, g.vw, 36 + 80 * k, "ink@0.12", 0.8)
        g.text(70, 80 + 80 * k, lane, 8, MONO, 500, "muted", "middle", "0.08em")
    g.line(140, 36, 140, foot, "ink@0.20", 1)
    for j, step in enumerate(steps):
        hot = "accent" if j == focal else "muted"
        g.rect(cx[j] - 8, 6, 16, 16, "accent@0.20" if j == focal else "ink@0.12", rx=8)
        g.mono(cx[j], 17, j + 1, hot, size=8, weight=600)
        g.text(cx[j], 32, step, 6, MONO, 400, hot, "middle", "0.12em")
    rider, host, shop = 76, 156, 236
    g.wire([(cx[0] + 50, rider), (cx[1], rider), (cx[1], 124)], sw=1)
    g.wire([(cx[1] + 50, host), (cx[2] - 50, host)], sw=1)
    g.wire([(cx[2] + 50, host), (cx[3], host), (cx[3], 108)], sw=1)
    g.wire([(cx[3] + 50, rider), (cx[4] - 50, rider)], sw=1)
    g.wire([(cx[4] + 50, rider), (cx[5], rider), (cx[5], 124)], "accent")
    g.wire([(cx[5] + 50, host - 16), (cx[7] - 50, host - 16)], "accent")
    g.wire([(cx[5] + 50, host + 12), (cx[6], host + 12), (cx[6], 204)], "accent")
    g.wire([(cx[6] + 50, shop), (cx[7], shop), (cx[7], 188)], sw=1)
    g.label(cx[6], host - 26, "ALL FINE", "accent")
    g.label(cx[6] + 12, 190, "BROKEN", "accent", "start")
    cell(g, cx[0], 36, "BOR", "Pick a Saturday", "idea → request", "booking page", None, "LS")
    cell(g, cx[1], 116, "HST", "Say yes", "request → booking", "shared calendar", "LS", "DB")
    cell(g, cx[2], 116, "HST", "Give the key", "booking → deposit", "cash tin, €50", "DB")
    cell(g, cx[3], 36, "BOR", "Move the sofa", "bike → used bike", "strong legs")
    cell(g, cx[4], 36, "BOR", "Bring it back", "bike → bike", "before six")
    cell(g, cx[5], 116, "HST", "Look it over", "bike → checklist", "eleven points", None, "FL", True)
    cell(g, cx[6], 196, "WRK", "Fix it", "checklist → bill", "spare parts box", "FL", "TB")
    cell(g, cx[7], 116, "HST", "Give money back", "deposit − bill", "cash tin", "TB")
    g.line(0, foot, g.vw, foot, "ink@0.12", 0.8)
    g.eyebrow(148, foot + 24, "Data")
    for i, (code, words) in enumerate([("LS", "request"), ("DB", "booking record"), ("FL", "paper checklist"), ("TB", "price list")]):
        chip(g, 196 + i * 116, foot + 17, code)
        g.text(218 + i * 116, foot + 24, words, 9, fill="muted")
    g.text(660, foot + 24, "left goes in, right comes out", 9, fill="muted")
    g.eyebrow(148, foot + 48, "Flow")
    for i, (stroke, words) in enumerate([("accent", "in or out of the inspection"), ("muted", "ordinary hand-over")]):
        g.line(196 + i * 176, foot + 45, 216 + i * 176, foot + 45, stroke, 1.2)
        g.text(222 + i * 176, foot + 48, words, 9, fill="muted")


# ---------------------------------------------------------------- org-chart: a volunteer lifeboat station
def org_chart(g):
    leaf = [104 + 132 * i for i in range(7)]
    level = [32, 144, 256, 376]

    def family(parent, top, children, foot):
        """One trunk, one rounded bus, one drop per child."""
        bus = (top + foot) / 2
        first, last = children[0], children[-1]
        if len(children) == 1:
            g.line(parent, top, parent, foot, "muted", 1.2)
            return
        g.path(f"M {f(first)} {f(foot)} V {f(bus + 8)} Q {f(first)} {f(bus)} {f(first + 8)} {f(bus)} H {f(last - 8)} Q {f(last)} {f(bus)} {f(last)} {f(bus + 8)} V {f(foot)}", "none", "muted", 1.2)
        g.line(parent, top, parent, bus, "muted", 1.2)
        for x in children[1:-1]:
            if x != parent:
                g.line(x, bus, x, foot, "muted", 1.2)
            else:
                g.line(x, bus, x, foot, "muted", 1.2)
    ops, boat, shore = leaf[1], (leaf[3] + leaf[4]) / 2, (leaf[5] + leaf[6]) / 2
    family(boat, 96, [ops, boat, shore], 144)
    family(ops, 208, leaf[0:3], 256)
    family(boat, 208, leaf[3:5], 256)
    family(shore, 208, leaf[5:7], 256)
    family(leaf[0], 328, [leaf[0]], 376)
    g.node(boat - 92, level[0], 184, 64, "Committee", ["committee@", "money, building, rules"], kind="backend")
    g.node(ops - 92, level[1], 184, 64, "Duty officer", ["channel 16 · 24 h", "says launch, or says no"], kind="focal")
    g.node(boat - 92, level[1], 184, 64, "Boat and engine", ["workshop@", "ready in ten minutes"], kind="backend")
    g.node(shore - 92, level[1], 184, 64, "Shop and visitors", ["shop@", "a third of the budget"], kind="backend")
    for x, name, sub in zip(leaf, ("Coxswain", "Shore crew", "Training", "Mechanic", "Second mechanic", "Shop team", "Open days"),
                            (("on call", "commands at sea"), ("on call", "tractor and slipway"), ("Tuesdays", "drills, first aid"), ("weekdays", "engines, fuel"),
                             ("vacant", "since March"), ("ten to four", "nine people"), ("by email", "schools, tours"))):
        g.node(x - 60, level[2], 120, 72, name, list(sub), kind="optional" if sub[0] == "vacant" else "store")
    g.node(leaf[0] - 60, level[3], 120, 72, "Boat crew", ["pagers", "fourteen people"], kind="store")
    g.note(leaf[1] - 28, 404, "someone in the water? skip the chart,")
    g.note(leaf[1] - 28, 424, "call the duty officer")
    g.legend(480, [(g.sw_box("accent@0.10", "accent"), "Where every call starts"), (g.sw_box("base", "ink"), "Runs an area"),
                   (g.sw_box("ink@0.05", "muted"), "Does the work"), (g.sw_box("ink@0.02", "ink@0.30", "4,3"), "Vacant")])


# ---------------------------------------------------------------- medallion: is the bus on time?
TIER = {"outer": ("base", "muted", 1, None, "muted@0.10"), "default": ("base", "ink", 1, None, "ink@0.06"),
        "focal": ("accent@0.08", "accent", 1.6, None, "accent@0.15"), "cold": ("ink@0.05", "muted", 1, "5,3", "muted@0.18")}


def medallion(g):
    tiers = [
        ("Heard", "bus-raw", "outer", ["Radio receiver", "one ping, 20 s"], ["JSON lines", "as sent"], ["The buses", "nobody edits it"], ["31 pings from bus 12", "two of them twice"]),
        ("Believed", "bus-clean", "default", ["dbt, hourly", "drops impossible jumps"], ["Parquet", "one file a day"], ["Data desk", ""], ["29 pings", "no bus at sea"]),
        ("At a stop", "bus-stops", "default", ["dbt, hourly", "joins the timetable"], ["Parquet", "by line and day"], ["Data desk", ""], ["12 arrivals", "Mill Lane 08:14"]),
        ("On time?", "bus-answers", "focal", ["dbt, nightly", "late means over 3 min"], ["Tables", "small, documented"], ["Data desk", "with the operator"], ["Line 4: 81 in 100", "worst hour: 08 to 09"]),
        ("Kept", "bus-archive", "cold", ["Lifecycle rule", "after 90 days"], ["Compressed", "read once a year"], ["Nobody", "deleted after 5 years"], ["Last winter", "for the contract review"])]
    cx = [102 + 188 * i for i in range(5)]
    for i, (words, tone, dash) in enumerate([("CLEAN", "muted", None), ("MATCH", "muted", None), ("JUDGE", "accent", None), ("AGE OUT", "muted", "4,3")]):
        a, b = cx[i] + 8, cx[i + 1] - 8
        g.path(f"M {a} 80 C {a} 4 {b} 4 {b} 73", "none", tone, 1.6 if tone == "accent" else 1.4, dash)
        g.head(b, 80, 90, tone)
        g.mono((a + b) / 2, 48, words, tone, size=8)
    for i, (name, bucket, style, tool, form, writer, sample) in enumerate(tiers):
        x = 16 + 188 * i
        fill, stroke, sw, dash, band = TIER[style]
        hot = "accent" if style == "focal" else "ink"
        g.rect(x, 80, 172, 380, "paper", rx=6)
        g.rect(x, 80, 172, 380, fill, None, rx=6)
        g.path(f"M {x} 130 V 86 Q {x} 80 {x + 6} 80 H {x + 166} Q {x + 172} 80 {x + 172} 86 V 130 Z", band)
        g.rect(x, 80, 172, 380, "none", stroke, sw, 6, dash)
        g.name(cx[i], 110, name, size=13)
        g.mono(cx[i], 148, bucket, hot if style == "focal" else "muted")
        for y, label, lines in ((180, "Made by", tool), (236, "Stored as", form), (292, "Owned by", writer)):
            g.name(x + 16, y, label, anchor="start", size=11)
            for n, line in enumerate(lines):
                g.mono(x + 16, y + 14 + 12 * n, line, anchor="start")
        g.line(x + 16, 348, x + 156, 348, "ink@0.12", 0.8)
        g.eyebrow(x + 16, 368, "Bus 12, Monday")
        for n, line in enumerate(sample):
            g.text(x + 16, 388 + 16 * n, line, 12 if n == 0 else 11, fill=hot if n == 0 else "muted")
    for x, tag, title, sub in ((16, "CODE", "Hourly and nightly jobs", "same rules every run, reviewed like any change"),
                               (492, "HAND", "A correction by a person", "allowed in one table only, signed and dated")):
        g.rect(x, 476, 460, 56, "base", "ink@0.20", 1, 6)
        g.rect(x + 12, 484, 36, 12, "none", "ink@0.30", 0.8, 2)
        g.mono(x + 30, 493, tag, "ink", size=8)
        g.name(x + 60, 502, title, anchor="start")
        g.mono(x + 60, 518, sub, anchor="start")


# ---------------------------------------------------------------- loop: compost, and a bug
def ring(g, centre, radius, stations, hub, focal, size=(160, 64), hub_size=(200, 104), rx=6):
    """Stations on a circle. The ring runs from box to box; a spoke says what a stage leaves in the hub."""
    ox, oy = centre
    w, h = size
    n = len(stations)
    at = [(ox + radius * cos(radians(-90 + 360 * k / n)), oy + radius * sin(radians(-90 + 360 * k / n))) for k in range(n)]
    boxes = [(4 * round((x - w / 2) / 4), 4 * round((y - h / 2) / 4)) for x, y in at]

    def inside(k, angle):
        x, y = ox + radius * cos(radians(angle)), oy + radius * sin(radians(angle))
        bx, by = boxes[k]
        return bx <= x <= bx + w and by <= y <= by + h
    for k in range(n):
        mid, nxt = -90 + 360 * k / n, (k + 1) % n
        leave = enter = mid
        while inside(k, leave):
            leave += 0.02
        enter = mid + 360 / n
        while inside(nxt, enter):
            enter -= 0.02
        enter -= 0.3
        x1, y1, x2, y2 = (radius * trig(radians(a)) + o for a in (leave, enter) for trig, o in ((cos, ox), (sin, oy)))
        g.raw(f'<path class="ring" d="M {x1:.3f} {y1:.3f} A {radius} {radius} 0 0 1 {x2:.3f} {y2:.3f}" fill="none" stroke="{g.c("muted")}" '
              f'stroke-width="1.2" marker-end="url(#{g.slug}-m-muted)"/>')
    hw, hh = hub_size
    for k, (_, _, leaves) in enumerate(stations):
        if not leaves:
            continue
        a = radians(-90 + 360 * k / n)
        ux, uy = cos(a), sin(a)
        far = min((w / 2 / abs(ux)) if abs(ux) > 1e-9 else 1e9, (h / 2 / abs(uy)) if abs(uy) > 1e-9 else 1e9)
        near = min((hw / 2 / abs(ux)) if abs(ux) > 1e-9 else 1e9, (hh / 2 / abs(uy)) if abs(uy) > 1e-9 else 1e9) + 6
        p, q = radius - far, near
        g.raw(f'<path class="spoke" d="M {ox + p * ux:.3f} {oy + p * uy:.3f} L {ox + q * ux:.3f} {oy + q * uy:.3f}" fill="none" stroke="{g.c("soft")}" '
              f'stroke-width="1" stroke-dasharray="5 4" marker-end="url(#{g.slug}-m-soft)"/>')
        m = (p + q) / 2
        lx, ly, lw = ox + m * ux, oy + m * uy, len(leaves) * 5.6 + 8
        g.rect(lx - lw / 2, ly - 7, lw, 14, "paper")
        g.mono(lx, ly + 3, leaves, "muted", size=8)
    g.raw(f'<defs><marker id="{g.slug}-m-soft" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{g.c("soft")}"/></marker></defs>')
    for k, ((x, y), (name, sub, _)) in enumerate(zip(boxes, stations)):
        g.node(x, y, w, h, name, sub, kind="focal" if k == focal else "backend", rx=rx)
    g.rect(ox - hw / 2, oy - hh / 2, hw, hh, "ink", rx=rx)
    for i, line in enumerate(hub):
        g.text(ox, oy - 14 + 22 * i if i == 0 else oy + 2 + 16 * i, line, 18 if i == 0 else 10, "'Fraunces', serif" if i == 0 else MONO, 400, "paper", "middle")


def loop(g):
    ring(g, (520, 332), 264, [("Harvest", "leeks, late October", "ROOTS STAY"), ("Eat", "peel, stalk, eggshell", ""), ("Pile up", "green, brown, green", ""),
                              ("Turn it", "every second Sunday", ""), ("Spread", "two fingers deep", "COMPOST"), ("Sow", "beans after leeks", "NITROGEN")],
         ("The soil", "darker every year", "seven years so far"), 4)
    g.legend(664, [(g.sw_line("muted"), "Next in the year"), (g.sw_line("soft", "5,4", 1), "What that step leaves in the ground"), (g.sw_box("accent@0.10", "accent"), "The step people skip")])


def loop_terminal(g):
    ring(g, (500, 296), 232, [("Make it fail", "set the clock to Friday", "THE CASE"), ("Guess", "one cause, written down", ""), ("Change one thing", "never two", "PATCH"),
                              ("Run it again", "same clock, same data", "RESULT"), ("Read the log", "was the guess right?", "")],
         ("repro.sh", "grows by a line", "each time round"), 0, (176, 64), (200, 104), 2)


# ---------------------------------------------------------------- kanban: a repair cafe
def kanban(g):
    columns = [("Waiting", "3", False, [("Radio hums", "RC-58 · Ines", ""), ("Lamp flickers", "RC-59 · Tom", ""), ("Zip off the rails", "RC-60 · Ada", "")]),
               ("On the bench", "4/3", True, [("Toaster trips fuse", "RC-51 · Omar", ""), ("Sewing machine", "RC-52 · belt snapped", "blocked"),
                                              ("Bike, soft brakes", "RC-55 · Lena", ""), ("Teddy, one ear", "RC-57 · Ruth", "")]),
               ("Needs a part", "2/4", False, [("Kettle switch", "RC-47 · part on Friday", "wait"), ("Clock spring", "RC-49 · asked Vienna", "wait")]),
               ("Going home", "3", False, [("Blender", "RC-44 · Sam", "done"), ("Umbrella", "RC-46 · Mia", "done"), ("Record player", "RC-50 · Noor", "done")])]
    for i, (name, count, over, cards) in enumerate(columns):
        x = 24 + 272 * i
        g.rect(x, 24, 240, 368, "ink@0.02", rx=8)
        g.name(x + 16, 48, name, anchor="start")
        w = 34 if "/" in count else 22
        g.rect(x + 224 - w, 36, w, 16, "accent@0.15" if over else "ink@0.08", "accent" if over else None, 1, 2)
        g.mono(x + 224 - w / 2, 47, count, "accent" if over else "muted", size=8, weight=600)
        g.line(x + 16, 64, x + 224, 64, "ink@0.20", 0.8)
        for k, (title, who, state) in enumerate(cards):
            y = 80 + 68 * k
            fill, stroke, dash = {"": ("base", "ink", None), "blocked": ("accent@0.06", "accent", "4,4"), "wait": ("ink@0.02", "ink@0.20", "4,3"), "done": ("ink@0.05", None, None)}[state]
            g.rect(x + 16, y, 208, 56, "paper", rx=6)
            g.rect(x + 16, y, 208, 56, fill, stroke, 1, 6, dash)
            if state == "blocked":
                g.rect(x + 16, y + 6, 4, 44, "accent", rx=2)
                g.mono(x + 212, y + 24, "STUCK", "accent", "end", 8, 600)
            g.name(x + 32, y + 24, title, "muted" if state == "done" else "ink", "start")
            g.mono(x + 32, y + 42, who, anchor="start")
    g.legend(424, [(g.sw_box("accent@0.15", "accent"), "Over the limit"), (g.sw_box("accent@0.06", "accent", "4,4"), "Nobody can continue"),
                   (g.sw_box("ink@0.02", "ink@0.20", "4,3"), "Waiting for something outside"), (g.sw_box("ink@0.05", "none"), "Ready to collect")])


# ---------------------------------------------------------------- journey: a bad knee
def journey(g):
    stages = [("Get a referral", 2, "Asks the doctor for one", "surgery, 9 minutes"), ("Find a slot", 1, "Rings three practices", "phone, web form"),
              ("First visit", 4, "Is listened to at last", "treatment room"), ("Exercises at home", 0, "Does them twice, then stops", "one printed sheet"),
              ("Second visit", 3, "Says so, gets a shorter plan", "room, then a video")]
    x = [64 + 224 * i for i in range(5)]
    y = lambda level: 272 - 40 * level
    for i, (name, *_rest) in enumerate(stages):
        g.mono(x[i], 40, f"STAGE {i + 1}", anchor="start", size=8)
        g.name(x[i], 60, name, anchor="start")
        g.line(x[i], 76, x[i] + 200, 76, "ink@0.20", 0.8)
    for level, word in ((4, "good"), (2, "so-so"), (0, "bad")):
        g.line(64, y(level), 1160, y(level), "ink@0.12", 0.8)
        g.mono(56, y(level) + 3, word, anchor="end", size=8)
    dots = [(x[i] + 100, y(stage[1])) for i, stage in enumerate(stages)]
    for i in range(4):
        g.line(*dots[i], *dots[i + 1], "accent" if i == 2 else "muted", 1.5)
    for i, (a, b) in enumerate(dots):
        g.circle(a, b, 5, "accent" if i == 3 else "paper", "accent" if i == 3 else "muted", 1.5)
    for k, words in enumerate(("which knee bend is meant?", "hurts: is that normal?")):
        g.rect(x[3], 296 + 28 * k, 200, 20, "accent@0.05", "accent@0.50", 1, 4, "3,3")
        g.text(x[3] + 100, 309.5 + 28 * k, words, 10, fill="accent", anchor="middle")
    g.line(64, 372, 1160, 372, "ink@0.12", 0.8)
    for i, (_, _, act, touch) in enumerate(stages):
        g.text(x[i], 396, act, 12)
        g.mono(x[i], 416, touch, anchor="start")
    g.note(64, 332, "the clinic never sees stage 4")
    g.legend(448, [(g.sw_line("muted", sw=1.5), "How it felt"), (g.sw_line("accent", sw=1.5), "Down to the lowest point"), (g.sw_box("accent@0.05", "accent@0.50", "3,3"), "What went wrong there")])
    g.mono(1160, 500, "Levels from six interviews. Five steps from bad to good, no score.", anchor="end")


# ---------------------------------------------------------------- it-state: a small museum
def it_state(g):
    for x, w, name in ((16, 256, "COLLECTION"), (292, 360, "BACK OFFICE"), (672, 272, "OUTSIDE")):
        g.rect(x, 52, w, 360, "ink@0.02", "ink@0.12", 0.8, 8)
        tw = len(name) * 6.2 + 12
        g.rect(x + 24, 44, tw, 16, "paper")
        g.eyebrow(x + 30, 55, name)

    def box(x, y, w, name, sub, icon, kind=""):
        g.rect(x, y, w, 56, "paper", rx=6)
        stroke = {"focal": "accent", "external": "muted", "keep": "series-1"}.get(kind, "ink")
        g.rect(x, y, w, 56, {"focal": "accent@0.08", "keep": "series-1@0.08"}.get(kind, "base"), stroke, 1.4 if kind == "focal" else 1, 6, "4,3" if kind == "external" else None)
        g.icon(x + 12, y + 16, icon, "accent" if kind == "focal" else "muted")
        g.name(x + 44, y + 25, name, "accent" if kind == "focal" else "ink", "start")
        g.mono(x + 44, y + 41, sub, anchor="start")
    g.wire([(248, 116), (352, 116)], "accent")
    g.wire([(248, 244), (320, 244), (320, 136), (352, 136)], "link")
    g.wire([(248, 364), (352, 364)], sw=1)
    g.wire([(592, 116), (704, 116)], "accent")
    g.wire([(592, 136), (640, 136), (640, 236), (704, 236)], "link", dash="4,3")
    g.wire([(592, 244), (616, 244), (616, 364), (704, 364)], sw=1, dash="4,3")
    for x, y, words, tone in ((284, 106, "BY HAND", "accent"), (284, 234, "PATHS", "link"), (284, 354, "LOG", "muted"), (632, 106, "PASTE", "accent"), (672, 226, "XLSX", "link"), (656, 354, "PDF", "muted")):
        g.label(x, y, words, tone)
    box(40, 96, 208, "Object cards", "4,000 paper cards", "file")
    box(40, 216, 208, "Photo drive", "one USB disk, 2 TB", "backup")
    box(40, 336, 208, "Room sensors", "humidity, hourly", "monitoring")
    box(352, 96, 240, "One big spreadsheet", "objects.xlsx, one editor", "excel", "focal")
    box(352, 216, 240, "Loan letters", "Word files, shared folder", "file")
    box(352, 336, 240, "Climate log", "postgres, backed up", "database", "keep")
    box(704, 96, 208, "Museum website", "typed in again", "internet")
    box(704, 216, 208, "State register", "once a year", "cloud", "external")
    box(704, 336, 208, "Insurer", "for every loan", "lock", "external")
    g.legend(440, [(g.sw_box("accent@0.08", "accent"), "Everything hangs on this"), (g.sw_line("accent"), "Typed by a person"), (g.sw_line("link"), "Files"), (g.sw_line("muted"), "Automatic, or on request"),
                   (g.sw_box("series-1@0.08", "series-1"), "Keep"), (g.sw_box("base", "muted", "4,3"), "Not ours")])


# ---------------------------------------------------------------- high-level: phases across, concerns down
BANDS = {"light": ("#1b2733", "#475a6b"), "dark": ("#475a6b", "#56687a")}


def banner(g, names, edges, end):
    for i, name in enumerate(names):
        a, b = edges[i], edges[i + 1]
        pts = [(a, 4), (b, 4), (b, 32), (a, 32)] if i == len(names) - 1 else [(a, 4), (b - 12, 4), (b, 18), (b - 12, 32), (a, 32)]
        if i:
            pts.append((a + 12, 18))
        g.raw(f'<polygon points="{" ".join(f"{f(x)},{f(y)}" for x, y in pts)}" fill="{BANDS[g.skin][i % 2]}"/>')
        g.raw(f'<text x="{f((a + b) / 2)}" y="21" fill="#f7f5f0" font-size="7" font-family="{MONO}" font-weight="500" text-anchor="middle" letter-spacing="0.14em">{name.upper()}</text>')


def platform(g, edges, end, title):
    g.rect(4, 40, edges[1] - 8, 336, "ink@0.02", "ink@0.20", 0.8, 6, "6,3")
    g.rect(edges[1] + 4, 40, end - edges[1] - 4, 336, "ink@0.02", "ink@0.18", 1.2, 8)
    g.mono(edges[1] + 20, 362, title, "ink", "start", 9, 600)


def part(g, cx, y, name, sub, role, icon, focal=False):
    ink = "accent" if focal else "ink"
    g.rect(cx - 76, y, 152, 80, "paper", rx=6)
    g.rect(cx - 76, y, 152, 80, "accent@0.10" if focal else "base", "accent" if focal else "ink@0.30", 1.2 if focal else 1, 6)
    w = len(role) * 4.6 + 8
    g.rect(cx - 68, y + 6, w, 12, "none", "accent@0.50" if focal else "ink@0.30", 0.8, 2)
    g.mono(cx - 68 + w / 2, y + 14.5, role, ink if focal else "muted", size=7)
    g.icon(cx + 44, y + 6, icon, ink if focal else "muted")
    g.name(cx, y + 48, name, ink, size=11)
    g.mono(cx, y + 62, sub, size=8)


def feed(g, w, y, name, sub, icon):
    g.rect(8, y, w, 64, "paper", rx=6)
    g.rect(8, y, w, 64, "ink@0.03", "ink@0.30", 1, 6)
    g.icon(20, y + 20, icon, "muted")
    g.name(56, y + 30, name, anchor="start", size=11)
    g.mono(56, y + 45, sub, anchor="start", size=8)


def high_level(g):
    edges = [0, 200, 400, 600, 800, 1000]
    cx = [(a + b) / 2 for a, b in zip(edges, edges[1:])]
    banner(g, ("Street", "Collect", "Store", "Model", "Show"), edges, 1000)
    platform(g, edges, 1000, "NOISE MAP PLATFORM")
    g.wire([(192, 92), (224, 92)], "accent")
    g.wire([(192, 180), (224, 180)], sw=1)
    g.wire([(192, 264), (208, 264), (208, 220), (224, 220)], sw=1)
    g.wire([(376, 104), (424, 104)], "accent")
    g.wire([(376, 200), (404, 200), (404, 128), (424, 128)], "accent")
    g.wire([(576, 104), (624, 104)], "accent")
    g.wire([(776, 92), (824, 92)], sw=1)
    g.wire([(776, 120), (804, 120), (804, 200), (824, 200)], sw=1)
    feed(g, 184, 60, "Microphones", "40 lamp posts", "monitoring")
    feed(g, 184, 148, "Building permits", "weekly export", "file")
    feed(g, 184, 232, "Traffic counts", "road office", "api")
    part(g, cx[1], 64, "Level reader", "decibels only", "EDGE", "gateway")
    part(g, cx[1], 160, "File drop", "checks the columns", "FILES", "volume")
    part(g, cx[2], 64, "Loudness store", "one row a minute", "STORE", "database", True)
    part(g, cx[3], 64, "Noise model", "fills the gaps", "JOB", "pipeline")
    part(g, cx[4], 64, "Night map", "for residents", "WEB", "internet")
    part(g, cx[4], 160, "Street report", "for the council", "PDF", "file")
    g.note(424, 220, "sound never leaves the lamp post,")
    g.note(424, 240, "only how loud it was")
    g.legend(408, [(g.sw_box("accent@0.10", "accent"), "Where every number is kept"), (g.sw_line("accent"), "Into and out of it"), (g.sw_line("muted"), "Everything else"), (g.sw_box("ink@0.02", "ink@0.20", "6,3"), "Run by somebody else")])


def high_level_vertical(g):
    edges, end, foot = [0, 240, 480, 720, 964], 964, 472
    cx = [(a + b) / 2 for a, b in zip(edges, edges[1:])]
    banner(g, ("Mountain", "Collect", "Store", "Publish"), edges, end)
    platform(g, edges, end, "AVALANCHE BULLETIN")
    down = [("Schedule", 40), ("Sign-in", 184), ("Watching", 328)]
    for k, (name, top) in enumerate(down):
        low = down[k + 1][1] if k < 2 else foot
        pts = [(972, top), (1000, top)] if k == 0 else [(972, top), (986, top + 12), (1000, top)]
        pts += [(1000, low), (972, low)] if k == 2 else [(1000, low), (986, low + 12), (972, low)]
        g.raw(f'<polygon points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="{BANDS[g.skin][k % 2]}"/>')
        y = (top + low) / 2 + 6
        g.raw(f'<text x="986" y="{f(y)}" transform="rotate(-90 986 {f(y)})" fill="#f7f5f0" font-size="7" font-family="{MONO}" font-weight="500" text-anchor="middle" dominant-baseline="central" letter-spacing="0.14em">{name.upper()}</text>')
    g.wire([(232, 92), (248, 92), (248, 148), (284, 148)], sw=1)
    g.wire([(232, 172), (284, 172)], sw=1)
    g.wire([(232, 256), (284, 256)], sw=1)
    g.wire([(232, 332), (248, 332), (248, 280), (284, 280)], sw=1)
    g.wire([(436, 160), (524, 160)], "accent")
    g.wire([(436, 256), (484, 256), (484, 184), (524, 184)], "accent")
    g.wire([(676, 160), (766, 160)], "accent")
    g.wire([(676, 184), (724, 184), (724, 256), (766, 256)], "accent")
    g.wire([(360, 96), (360, 120)], dash="4,3", sw=1)
    g.wire([(842, 96), (842, 120)], dash="4,3", sw=1)
    for y, *words in ((60, "Snow stations", "wind, depth, every 10 min", "monitoring"), (140, "Weather model", "national service", "cloud"),
                      (220, "Observers", "snow pits, by phone", "phone"), (300, "Ski patrol", "slides seen today", "user")):
        feed(g, 224, y, *words)
    g.rect(256, 52, 696, 44, "ink@0.05", "ink@0.18", 0.8, 4)
    g.name(604, 71, "Runs at 05:00 and at 16:00", size=11)
    g.mono(604, 85, "a person signs both before they go out", size=8)
    g.icon(916, 62, "sync", "muted")
    part(g, cx[1], 120, "Station feed", "gaps are marked", "PULL", "gateway")
    part(g, cx[1], 216, "Field form", "works offline", "PUSH", "queue")
    part(g, cx[2], 120, "Snow record", "every layer, by day", "STORE", "database", True)
    part(g, cx[3], 120, "Bulletin", "five levels, one map", "WEB", "internet")
    part(g, cx[3], 216, "Phone alert", "level 4 and up", "PUSH", "alert")
    g.note(524, 330, "fog closes roads, never the form")
    for k, (name, sub, icon) in enumerate((("Sign-in", "forecasters, observers, patrol: three groups", "key"), ("Watching", "a silent station is an alarm, not a zero", "monitoring"))):
        y = 388 + 44 * k
        g.rect(4, y, 960, 40, "ink@0.05", "ink@0.20", 0.8, 6)
        g.icon(16, y + 8, icon, "muted")
        g.name(484, y + 18, name, size=11)
        g.mono(484, y + 31, sub, size=8)
    g.legend(500, [(g.sw_box("accent@0.10", "accent"), "The record"), (g.sw_line("accent"), "Into and out of it"), (g.sw_line("muted"), "Brings data in"), (g.sw_line("muted", "4,3"), "Starts a run"), (g.sw_box("ink@0.02", "ink@0.20", "6,3"), "Not ours")])


# ---------------------------------------------------------------- datalake: sixty terabytes of birdsong
def datalake(g):
    names = ("Field", "Intake", "The lake", "Ask", "Use")
    x = [28 + 192 * i for i in range(5)]
    for left, name in zip(x, names):
        g.zone(left, 32, 176, 368, name)
    mid = [left + 88 for left in x]
    g.wire([(188, 124), (212, 124), (212, 164), (236, 164)], sw=1)
    g.wire([(188, 244), (212, 244), (212, 188), (236, 188)], sw=1)
    g.wire([(380, 176), (428, 176)], "accent")
    g.wire([(572, 124), (620, 124)], "accent")
    g.wire([(572, 244), (620, 244)], "accent")
    g.wire([(764, 124), (812, 124)], sw=1)
    g.wire([(764, 244), (812, 244)], sw=1)
    g.wire([(476, 272), (476, 312)], "accent", "5,4")
    g.wire([(524, 312), (524, 272)], "accent", "5,4")
    g.label(464, 296, "CLIPS", "accent", "end")
    g.label(536, 296, "NAMES", "accent", "start")
    for col, y, h, name, sub, kind in ((0, 92, 64, "Recorders", ["200 boxes in trees"], "external"), (0, 212, 64, "Phones", ["volunteers, at dawn"], "external"),
                                       (1, 144, 64, "Upload desk", ["adds place and time"], "backend"), (2, 80, 192, "Recordings", ["60 TB, never changed", "FLAC by site and day"], "focal"),
                                       (2, 312, 64, "Bird namer", ["model, plus two people"], "backend"), (3, 92, 64, "Search", ["SQL over the names"], "backend"),
                                       (3, 212, 64, "Listening room", ["plays any minute"], "backend"), (4, 92, 64, "Range maps", ["one a season"], "store"), (4, 212, 64, "Theses", ["eleven so far"], "store")):
        g.node(mid[col] - 72, y, 144, h, name, sub, kind=kind)
    g.legend(424, [(g.sw_box("accent@0.10", "accent"), "The one copy"), (g.sw_line("accent"), "Read or written there"), (g.sw_line("accent", "5,4"), "Nightly, and writes back"),
                   (g.sw_line("muted"), "Hand-over"), (g.sw_box("ink@0.03", "ink@0.30"), "Outside")])


# ---------------------------------------------------------------- gantt: moving a library
def gantt(g):
    pitch = 760 / 12
    x = lambda week: 200 + week * pitch
    phases = [("Sort", [("Decide what stays", 0, 3), ("Give away doubles", 2, 4)]), ("Prepare", [("Build the shelves", 3, 7), ("Label every crate", 4, 7), ("Pack by shelf mark", 5, 8)]),
              ("Move", [("Drive 14 loads", 8, 9), ("Shelve it again", 8, 11)]), ("Open", [("Fix the catalogue", 9, 11), ("First story hour", 11, 12)])]
    for day, name in ((0, "JUNE"), (30, "JULY"), (61, "AUGUST")):
        g.mono(x(day / 7) + 4, 52, name, anchor="start", size=8)
        g.line(x(day / 7), 44, x(day / 7), 64, "ink@0.30", 0.8)
    y = 72
    marks = []
    for name, tasks in phases:
        h = 24 + 40 * len(tasks)
        g.rect(20, y, 940, h, "ink@0.02", rx=4)
        g.eyebrow(32, y + 18, name)
        marks += [(y + 24 + 40 * i, *task) for i, task in enumerate(tasks)]
        y += h + 8
    foot = y - 8
    for week in range(13):
        g.line(x(week), 64, x(week), foot, "ink@0.08", 0.8)
    g.line(200, 64, 960, 64, "ink@0.30", 0.8)
    for top, name, a, b in marks:
        hot = name == "Build the shelves"
        g.name(32, top + 20, name, "accent" if hot else "ink", "start")
        g.rect(x(a), top + 4, (b - a) * pitch, 24, "paper", rx=4)
        g.rect(x(a), top + 4, (b - a) * pitch, 24, "accent@0.15" if hot else "muted@0.15", "accent" if hot else "muted", 1.2 if hot else 1, 4)
        g.mono(x(a) + 8, top + 19, f"{b - a} wk", "accent" if hot else "muted", "start")
    g.legend(foot + 24, [(g.sw_box("accent@0.15", "accent"), "If this slips, opening day slips"), (g.sw_box("muted@0.15", "muted"), "Work"), (lambda a, b: g.line(a + 12, b - 7, a + 12, b + 7, "ink@0.20", 0.8), "One week, from Monday 1 June 2026")])


# ---------------------------------------------------------------- fishbone: the choir that started late
def fishbone(g):
    head, cy = 1080, 320
    bones = [("Venue", ["Doors opened at 19:10", "One key, one caretaker"], True), ("Audience", ["Queue at one till", "Coats in the aisle"], False),
             ("Music", ["Two scores missing", "Piano tuned at 18:50"], False), ("People", ["Tenors on a late train", "No one to call time"], False), ("Plan", ["19:30 on the poster", "No buffer"], False)]
    g.line(80, cy, head, cy, "ink", 1.2)
    ends = []
    for k, (name, causes, hot) in enumerate(bones):
        way = -1 if k % 2 == 0 else 1
        ax = head - 80 - 160 * (k + 1)
        g.line(ax, cy, ax - 96, cy + way * 168, "accent" if hot else "muted", 1.6 if hot else 1.2)
        for m, cause in zip((2, 4), causes):
            tx, ty = ax - 16 * m, cy + way * 28 * m
            g.line(tx - 32, ty, tx, ty, "accent" if hot else "soft", 1)
            g.text(tx - 38, ty + 3, cause, 11, fill="accent" if hot else "muted", anchor="end")
        ends.append((ax - 96, cy + way * 168, way, name, hot))
    for x, y, way, name, hot in ends:
        top = y - 28 if way < 0 else y
        g.rect(x - 60, top, 120, 28, "paper", rx=4)
        g.rect(x - 60, top, 120, 28, "accent@0.10" if hot else "base", "accent" if hot else "ink", 1.2 if hot else 1, 4)
        g.name(x, top + 18, name, "accent" if hot else "ink")
    g.rect(head, cy - 48, 200, 96, "paper", rx=6)
    g.rect(head, cy - 48, 200, 96, "accent@0.10", "accent", 1.2, 6)
    g.name(head + 100, cy - 12, "Concert began")
    g.name(head + 100, cy + 6, "25 minutes late")
    g.mono(head + 100, cy + 26, "Saturday, 19:55")
    g.legend(560, [(g.sw_line("accent"), "Confirmed: caretaker's message, 18:41"), (g.sw_line("muted"), "Possible, not checked"), (g.sw_line("soft", sw=1), "Detail")])


# ---------------------------------------------------------------- story-map: a street party
def story_map(g):
    columns = [("Get permission", ("Ask the council", "Close the road")), ("Tell the street", ("Knock on doors", "Put up signs")), ("Feed people", ("Cook", "Lay the tables")), ("Clear up", ("Sweep", "Give things back"))]
    releases = [("MVP", ["the party", "happens"], [[("Fill in form 12", "SP-01 · 1 h"), ("Two car barriers", "SP-02 · 4 h")], [("One note per door", "SP-03 · 2 h")], [("Bring-a-dish list", "SP-04 · 1 h"), ("Borrow 9 tables", "SP-05 · 3 h")], [("Bins until ten", "SP-06 · 2 h")]]),
                ("NEXT YEAR", ["nicer"], [[("Music until eleven", "SP-07 · 2 h")], [("Poster by the kids", "SP-08 · 3 h")], [("Shared grill", "SP-09 · 4 h")], [("Lost-property box", "SP-10 · 1 h")]]),
                ("SOME DAY", ["if ever"], [[], [("Invite Mill Lane", "SP-11 · 2 h")], [("Bake-off", "SP-12 · 5 h")], []])]
    x = [96 + 224 * i for i in range(4)]
    y = 164
    for i, (name, words, cells) in enumerate(releases):
        rows = max(map(len, cells))
        h = 24 + 56 * rows - 8
        g.rect(16, y, 968, h, "ink@0.03" if i % 2 == 0 else "none", rx=4)
        g.mono(24, y + 24, name, "ink", "start", 9, 600)
        for n, word in enumerate(words):
            g.mono(24, y + 38 + 12 * n, word, anchor="start", size=8)
        for c, cards in enumerate(cells):
            for r, (title, sub) in enumerate(cards):
                top, risk = y + 12 + 56 * r, title == "Two car barriers"
                g.rect(x[c], top, 200, 48, "paper", rx=4)
                g.rect(x[c], top, 200, 48, "accent@0.06" if risk else "base", "accent" if risk else "ink@0.30", 1, 4, "4,3" if risk else None)
                g.name(x[c] + 12, top + 21, title, "accent" if risk else "ink", "start")
                g.mono(x[c] + 12, top + 37, sub, anchor="start")
                if risk:
                    g.mono(x[c] + 188, top + 21, "RISK", "accent", "end", 8, 600)
        y += h
        if i == 0:
            g.line(16, y + 12, 984, y + 12, "accent", 1.5)
            g.rect(866, y + 5, 86, 14, "paper")
            g.mono(909, y + 15, "RELEASE CUT", "accent", size=8, weight=600)
            y += 16
        y += 8
    for i, (name, steps) in enumerate(columns):
        g.rect(x[i], 32, 200, 64, "ink@0.05", "ink", 1, 6)
        g.name(x[i] + 100, 60, name)
        g.mono(x[i] + 100, 78, f"ACTIVITY {i + 1}", size=8)
        for k, step in enumerate(steps):
            g.rect(x[i] + 104 * k, 112, 96, 32, "base", "ink@0.30", 1, 4)
            g.text(x[i] + 104 * k + 48, 132, step, 10, anchor="middle")
    g.legend(y + 16, [(g.sw_box("ink@0.05", "ink"), "What neighbours do"), (g.sw_box("base", "ink@0.30"), "Step, then story"), (g.sw_box("accent@0.06", "accent", "4,3"), "Do this one first"), (g.sw_line("accent", sw=1.5), "Everything above is this year")])


SPECS = [
    Spec("process", "Process", "Lending a cargo bike",
         "A borrower books, the host confirms and hands out the key, the borrower rides and returns the bike, and the host inspects it. A damaged bike goes to the workshop first; then the host gives the deposit back.",
         356, process, "Eight steps between a borrower, a host and the workshop. Seven are friendly. The sixth decides who pays.",
         [("Step 6", "accent", "Look before you hand back the money", "Eleven points, ticked together with the borrower, while both are still standing next to the bike."),
          ("Step 7", "ink", "Only when something broke", "The workshop writes a bill, and the bill comes off the deposit.")], "Sample process · neighbourhood bike club", vw=1064),
    Spec("org-chart", "Org chart", "Who to call at a lifeboat station",
         "A committee over three areas: the duty officer, boat and engine, and shop and visitors. The duty officer is the front door for every call. The second mechanic's post is vacant.",
         524, org_chart, "Every box says how to reach it and what it decides. Only one of them is allowed to launch the boat.",
         [("Front door", "accent", "The duty officer", "Any call, any hour. Calling the coxswain first costs four minutes, because the coxswain has to call the duty officer."),
          ("Gap", "ink", "One mechanic, not two", "While the post is empty, the boat stands still when the mechanic is on holiday.")], "Sample organisation · volunteers"),
    Spec("medallion", "Medallion", "From a radio ping to “the bus was late”",
         "Bus positions pass from raw pings to cleaned data, arrivals at stops and punctuality answers, and move to an archive after 90 days.",
         548, medallion, "The same Monday morning on bus 12, five times. Each step to the right throws something away and becomes easier to use.",
         [("The answer", "accent", "81 in 100", "Counted from arrivals, with one written rule: late means more than three minutes."),
          ("The evidence", "ink", "Heard is never edited", "If the rule changes, everything to the right is made again from the pings.")], "Sample pipeline · city buses", vw=960),
    Spec("loop", "Loop", "What a garden gives back",
         "Harvest, eat, pile up, turn, spread, sow, and round again. Harvest, spreading and sowing each leave something in the soil at the centre.",
         712, loop, "Six jobs that chase each other round the year. Three of them put something into the ground, and that is why it gets easier.",
         [("Often skipped", "accent", "Spreading", "The heap is ready in March and everyone is busy sowing. Leave it out and the ring still turns, but nothing builds up."),
          ("In the middle", "ink", "The soil remembers", "It is the only part that carries last year into this one.")], "Sample cycle · allotment garden", vw=1040),
    Spec("kanban", "Kanban", "Saturday at the repair café",
         "A board with four columns: three items waiting, four on a bench with a limit of three, two waiting for a part, and three ready to go home. A sewing machine on the bench is blocked.",
         468, kanban, "Half past two. Four things on benches made for three, and one of them can't be finished today.",
         [("The jam", "accent", "Move the sewing machine", "It needs a belt nobody has. Put it under Needs a part, and the bench is back within its limit."),
          ("Not a jam", "ink", "Two items wait for parts", "That column has room for four. Waiting there is what it's for.")], "Sample board · 12 items", vw=1104),
    Spec("journey", "Customer journey", "A bad knee, from referral to second visit",
         "A patient's experience over five stages. It rises at the first physiotherapy visit and falls to its lowest point during the exercises at home.",
         512, journey, "The treatment room is the best part. The worst part happens in the living room, where nobody from the clinic is watching.",
         [("The low point", "accent", "Alone with a printed sheet", "Four of six people stopped within a week, all for the same two questions."),
          ("The fix", "ink", "A forty-second video", "It came out of the second visit. It belongs in the first.")], "Sample journey · one persona", vw=1200),
    Spec("it-state", "IT state", "How a small museum keeps track of things",
         "Paper cards are typed by hand into one spreadsheet, which is pasted into the website and sent to the state register. The photo drive is linked by file paths. Room sensors fill a separate climate database.",
         500, it_state, "Nothing here is broken. It works because one person knows how it works, and that person retires in spring.",
         [("The knot", "accent", "One file, one editor", "Two lines are typed by hand, and both of them end or begin at the same spreadsheet."),
          ("Keep", "ink", "The climate log", "Small, automatic and backed up. The next system should be more like this one.")], "Sample landscape · town museum", vw=960),
    Spec("high-level", "High-level", "How loud is this street at night?",
         "Microphones, permits and traffic counts are collected, kept in one loudness store, turned into a noise model and shown as a night map and a street report.",
         452, high_level, "Five phases from a lamp post to a map. The part people ask about first is the part that never happens: nothing is recorded.",
         [("The store", "accent", "Numbers, not sound", "The microphone works out the level itself and sends one value a minute."),
          ("The model", "ink", "Forty posts, 900 streets", "It estimates the streets in between, and the map says which ones are estimates.")], "Sample platform · city noise map"),
    Spec("high-level-vertical", "High-level", "The avalanche bulletin, twice a day",
         "Four sources feed a station feed and a field form, which fill one snow record. A bulletin and a phone alert read it. A schedule, sign-in and monitoring cover the whole platform.",
         544, high_level_vertical, "Four phases across, three concerns down the side. The schedule starts each run and a person signs it.",
         [("The record", "accent", "Every layer, by day", "Today's danger is often a layer that fell in December."),
          ("Down the side", "ink", "Schedule, sign-in, watching", "Each one names a bar in the drawing. They belong to no single phase.")], "Sample platform · mountain weather office"),
    Spec("datalake", "Architecture", "Sixty terabytes of birdsong",
         "Recorders and phones pass clips through an upload desk into one store of recordings. A bird namer reads the clips each night and writes names back. Search and a listening room serve maps and theses.",
         468, datalake, "One store in the middle, and everything else either fills it or asks it something.",
         [("The one copy", "accent", "Recordings never change", "Names are added beside a clip. If the model improves, it names all of them again."),
          ("Two people", "ink", "The model asks when unsure", "About one clip in fifty goes to a volunteer with better ears.")], "Sample data lake · bird atlas"),
    Spec("gantt", "Gantt", "Moving a library in twelve weeks",
         "Nine tasks in four phases from 1 June to 23 August 2026. Building the shelves takes four weeks and everything after it depends on the date it ends.",
         616, gantt, "Forty thousand books, fourteen van loads, and one carpenter who sets the date.",
         [("Watch this", "accent", "The shelves", "Four weeks, in the middle of everything. There's one free week after them and it's already half promised."),
          ("Overlap", "ink", "Packing starts before the shelves end", "Packed crates can wait. An empty van can't.")], "Sample plan · town library"),
    Spec("fishbone", "Fishbone", "Why did the concert start 25 minutes late?",
         "Five groups of causes for a late concert. The venue is confirmed: the doors opened at 19:10 because one caretaker had the only key.",
         600, fishbone, "Everyone had a theory by the interval. One of them had a message with a time on it.",
         [("Confirmed", "accent", "One key", "The caretaker wrote at 18:41: stuck in traffic. The doors opened half an hour later than planned."),
          ("Not yet", "ink", "Four bones are guesses", "They stay on the drawing, in grey, until someone checks them.")], "Sample analysis · town choir", vw=1320),
    Spec("story-map", "Story map", "A street party, and what can wait",
         "Four activities with two steps each. The first release holds six stories: the form, the barriers, one note per door, a dish list, tables and bins. Six more stories follow in later years.",
         544, story_map, "Read across for the day itself. Read down for how nice it gets.",
         [("Do first", "accent", "The two barriers", "Without them the road stays open and there's no party. They come from the council yard, and there are only four sets."),
          ("This year", "ink", "Six stories, 13 hours", "Every activity has at least one, so the party works from permission to broom.")], "Sample backlog · 12 stories"),
]
TERMINAL = Spec("loop-terminal", "Loop", "One bug, one shell script",
                "Make it fail, guess, change one thing, run it again and read the log. The failing case, each patch and each result go into one script at the centre.", 560, loop_terminal)


def terminal_page() -> str:
    """The loop drawn on the terminal pane, from assets/template-terminal.html."""
    g = Fig(TERMINAL.slug, "terminal", TERMINAL.vw)
    TERMINAL.draw(g)
    page = (pageshell.ASSETS / "template-terminal.html").read_text(encoding="utf-8")
    title = html.escape(TERMINAL.title)
    figure = pageshell.figure(TERMINAL.slug, title, html.escape(TERMINAL.desc), TERMINAL.vh, g.body(), TERMINAL.vw)
    page = page[:page.index("        <svg ")] + figure + page[page.index("</svg>") + 6:]
    for mark, words in (("<title>Diagram</title>", f"<title>{title}</title>"), ("[command that draws or explains this figure]", "watch -n 1 ./repro.sh"),
                        ("<h1>[Diagram title]</h1>", f"<h1>{title}</h1>"), ("[slug]", TERMINAL.slug), ("[one plain fact, or leave this empty]", "solid: next step, dashed: added to the script")):
        page = page.replace(mark, words)
    return page
