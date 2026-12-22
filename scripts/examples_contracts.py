"""Drawings a checker reads closely: the OAuth call, the blueprint, the delta, the blocks, the imports, the moving ones."""
from __future__ import annotations

import html

import pageshell
from figkit import MONO, SANS, Fig, Spec, f


# ---------------------------------------------------------------- sequence-oauth: a podcast app with an old token
def oauth(g):
    app, shelf, door = 160, 500, 840
    for x, name, sub, kind in ((app, "Podcast app", "on the phone", "input"), (shelf, "Episode API", "every show", "backend"), (door, "Sign-in", "issues tokens", "external")):
        g.line(x, 88, x, 580, "ink@0.20", 1, "3,3")
        g.node(x - 80, 32, 160, 56, name, sub, kind=kind)
    g.rect(80, 168, 840, 348, g.dim("ink@0.02", "ink@0.04"), "ink@0.22", 1, 4)
    g.rect(80, 168, 40, 16, "paper", "ink@0.22", 1, 2)
    g.text(100, 180, "ALT", 8, MONO, 500, "muted", "middle", "0.12em")
    g.mono(172, 184, "[token valid]", anchor="start", size=9)
    g.line(88, 252, 912, 252, "ink@0.20", 1, "4,3")
    g.mono(172, 276, "[else, it ran out an hour ago]", anchor="start", size=9)
    for x, y, h, who in ((shelf, 128, 104, "api"), (shelf, 288, 32, ""), (door, 344, 56, ""), (shelf, 432, 64, "")):
        g.rect(x - 4, y, 8, h, "paper")
        g.rect(x - 4, y, 8, h, "ink@0.06", "muted", 0.8, d={"activation": "api"} if x == shelf else {"activation": "sign-in"})
    for a, b, y, words, style, reply in (
            (app, shelf, 136, "GET + BEARER", "link", None), (shelf, app, 220, "200 · EPISODES", "back", "200"), (shelf, app, 312, "401", "hot", "401"),
            (app, door, 352, "REFRESH TOKEN", "link", None), (door, app, 392, "NEW TOKEN", "back", "token"), (app, shelf, 440, "GET, AGAIN", "link", None),
            (shelf, app, 484, "200 · EPISODES", "back", "retry"), (app, door, 552, "LAST PLAYED", "open", None)):
        way = 1 if b > a else -1
        x1, x2 = a if a == app or style == "open" else a + 4 * way, b if b == app or style == "open" else b - 4 * way
        color = {"back": "muted", "open": "muted", "hot": "accent"}.get(style, style)
        g.raw(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{g.c(color)}" stroke-width="{1.6 if style == "hot" else 1.2}"'
              + (' stroke-dasharray="5,4"' if style != "link" else "")
              + f' marker-end="url(#{g.slug}-m-{"open" if style == "open" else color})"{g.attrs({"reply": reply})}/>')
        g.label(330 if {a, b} != {app, door} else 330, y - 10, words, color)
    g.note(536, 216, "nine calls in ten stop here")
    g.legend(596, [(g.sw_line("link"), "Request"), (g.sw_line("muted", "5,4"), "Reply"), (g.sw_line("accent", "5,4"), "The refusal that starts the detour"),
                   (lambda x, y: g.raw(f'<line x1="{x}" y1="{y}" x2="{x + 24}" y2="{y}" stroke="{g.c("muted")}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#{g.slug}-m-open)"/>'), "Sent, nobody waits")])


# ---------------------------------------------------------------- service-blueprint: new glasses
def blueprint(g):
    stages = ["Book", "Eye test", "Choose a frame", "Wait", "Collect"]
    rows = {
        "evidence": (88, 48, [("Text message", ""), ("Letter chart", ""), ("Tray of frames", ""), ("“On its way” text", ""), ("Case and cloth", "")]),
        "customer": (160, 64, [("Pick a morning", ""), ("Read the small line", ""), ("Try on eleven", "keep the second"), ("Carry on squinting", "a week"), ("Look at the trees", "leaves, at last")]),
        "frontstage": (256, 64, [("Booking page", ""), ("Optometrist", "20 min"), ("Stylist", "measures pupils"), ("—", ""), ("Fitting desk", "bends the arms")]),
        "backstage": (376, 64, [("Find old records", ""), ("Write prescription", ""), ("Order the lenses", "before 4 pm"), ("Recut a lens", "1 pair in 12 · 2 days"), ("Check the power", "against the order")]),
        "support": (472, 48, [("Calendar", ""), ("Patient file", ""), ("Lens stock", ""), ("Cutting lab", ""), ("Till", "")]),
    }
    x = [96 + 224 * i for i in range(5)]
    for i, stage in enumerate(stages):
        g.rect(x[i], 40, 208, 32, "ink@0.05", rx=2, d={"stage": i + 1})
        g.name(x[i] + 104, 60, stage, size=12)
    for y, role in ((240, "interaction"), (456, "internal-interaction")):
        g.line(96, y, 1200, y, "ink@0.25", 1, None if role == "interaction" else "2,4", {"role": role})
    g.line(96, 356, 1200, 356, "ink@0.55", 2, d={"role": "visibility"})
    g.note(1200, 347, "the customer sees nothing below this line", anchor="end", size=13)
    for layer, (y, h, cells) in rows.items():
        g.mono(84, y + h / 2 + 3, layer.upper(), anchor="end", size=8)
        g.raw(f'<g data-blueprint-layer="{layer}">')
        for i, (name, sub) in enumerate(cells):
            hot, idle = name == "Recut a lens", name == "—"
            fill, stroke, dash = {"evidence": ("none", "ink@0.20", None), "customer": ("base", "ink", None), "frontstage": ("base", "ink", None),
                                  "backstage": ("ink@0.05", "muted", None), "support": ("ink@0.03", "ink@0.22", None)}[layer]
            if idle:
                fill, stroke, dash = "none", "ink@0.22", "4,3"
            if hot:
                fill, stroke = "accent@0.10", "accent"
            g.rect(x[i], y, 208, h, fill, stroke, 1.4 if hot else 1, 6, dash, {"stage": i + 1, "name": name, "focal": "true" if hot else None})
            mid = y + h / 2 + (-2 if sub else 4)
            g.text(x[i] + 104, mid, name, 12, SANS, 400 if layer in ("evidence", "support") else 600, "accent" if hot else "muted" if idle or layer in ("evidence", "support") else "ink", "middle")
            if sub:
                g.mono(x[i] + 104, mid + 16, sub, "accent" if hot else "muted")
        g.raw("</g>")
    g.legend(552, [(g.sw_line("ink@0.55", sw=2), "Line of visibility"), (g.sw_box("ink@0.05", "muted"), "Backstage"), (g.sw_box("accent@0.10", "accent"), "Why a week becomes nine days")])


# ---------------------------------------------------------------- architecture-delta: a community radio station
def delta(g):
    g.svg = {"diagram": "architecture-delta"}
    for x, title, sub in ((40, "Before", "one phone line to the mast"), (760, "After", "a radio link and a web stream")):
        g.text(x, 34, title, 16, SANS, 600)
        g.mono(x + 400, 34, sub, anchor="end")
        g.rect(x, 48, 400, 520, "ink@0.02", "ink@0.10", 0.8, 8)
    mark = {"unchanged": "=", "changed": "~", "added": "+", "removed": "−", "moved": "↔", "rewired": "⇢"}
    box = {"studio": ("Studio", "two microphones"), "mixer": ("Mixing desk", ""), "phone": ("Leased phone line", "€90 a month"),
           "mast": ("Transmitter", ""), "stream": ("Web stream", "for people off the hill"), "ears": ("Listeners", "about 3,000")}

    def snapshot(state, x, comps, links):
        g.raw(f'<g data-snapshot="{state}" data-grid="400 520 4" transform="translate({x} 48)">')
        for key, status, sign, a, b, pts, (lx, ly) in links:
            role, dash = {"added": ("ink", None), "removed": ("muted", "3,3"), "rewired": ("ink", "7,3")}.get(status, ("muted", None))
            g.wire(pts, role, dash, 1.6 if role == "ink" else 1.2, d={"kind": "relationship", "object-id": key, "status": status, "signature": sign, "from": a, "to": b})
            g.rect(lx - 18, ly - 8, 36, 16, "paper", "ink@0.20", 0.8, 8)
            g.text(lx, ly + 3, f"{key} {mark[status]}", 9, SANS, 500, "muted", "middle")
        for key, status, sign, bx, by, note in comps:
            hot = status == "added"
            fill, stroke, dash = {"added": ("accent@0.10", "accent", None), "removed": ("none", "muted", "3,3"), "changed": ("base", "ink", None),
                                  "moved": ("base", "ink", None)}.get(status, ("ink@0.03", "ink@0.30", None))
            g.raw(f'<g{g.attrs({"kind": "component", "object-id": key, "status": status, "signature": sign})}>')
            g.rect(bx, by, 152, 56, "paper", rx=6)
            g.rect(bx, by, 152, 56, fill, stroke, 1.4 if status != "unchanged" else 1, 6, dash, {"role": "bounds"})
            g.name(bx + 76, by + 26, box[key][0], "accent" if hot else "muted" if status == "removed" else "ink")
            g.mono(bx + 76, by + 41, note or box[key][1])
            g.circle(bx + 152, by, 9, "paper", stroke, 1)
            g.text(bx + 152, by + 4, mark[status], 11, SANS, 600, "accent" if hot else "muted", "middle")
            g.raw("</g>")
        g.raw("</g>")

    snapshot("before", 40,
             [("studio", "unchanged", "room", 124, 40, ""), ("mixer", "changed", "analogue", 124, 136, "analogue, 1994"), ("phone", "removed", "copper", 124, 232, ""),
              ("mast", "moved", "fm", 124, 328, "on the town hall"), ("ears", "unchanged", "people", 124, 440, "")],
             [("r1", "unchanged", "audio", "studio", "mixer", [(200, 96), (200, 136)], (232, 116)), ("r2", "rewired", "programme", "mixer", "phone", [(200, 192), (200, 232)], (232, 212)),
              ("r3", "removed", "copper", "phone", "mast", [(200, 288), (200, 328)], (232, 308)), ("r4", "unchanged", "fm", "mast", "ears", [(200, 384), (200, 440)], (232, 412))])
    snapshot("after", 760,
             [("studio", "unchanged", "room", 124, 40, ""), ("mixer", "changed", "digital", 124, 136, "digital, two outputs"), ("mast", "moved", "fm", 24, 280, "on the hill"),
              ("stream", "added", "web", 224, 280, ""), ("ears", "unchanged", "people", 124, 440, "")],
             [("r1", "unchanged", "audio", "studio", "mixer", [(200, 96), (200, 136)], (232, 116)), ("r2", "rewired", "programme", "mixer", "mast", [(172, 192), (172, 236), (100, 236), (100, 280)], (68, 252)),
              ("r5", "added", "web", "mixer", "stream", [(228, 192), (228, 236), (300, 236), (300, 280)], (332, 252)), ("r4", "unchanged", "fm", "mast", "ears", [(100, 336), (100, 392), (172, 392), (172, 440)], (68, 364)),
              ("r6", "added", "web", "stream", "ears", [(300, 336), (300, 392), (228, 392), (228, 440)], (332, 364))])
    g.eyebrow(480, 60, "Eight changes")
    for i, (word, key, what, detail) in enumerate((
            ("CHANGED", "mixer", "mixing desk", "analogue to digital"), ("MOVED", "mast", "transmitter", "town hall roof to the hill"),
            ("ADDED", "stream", "web stream", "for the valley beyond the hill"), ("REMOVED", "phone", "leased phone line", "€90 a month saved"),
            ("REWIRED", "r2", "r2", "straight to the transmitter"), ("REMOVED", "r3", "r3", "it hung on the phone line"),
            ("ADDED", "r5", "r5", "the desk’s second output"), ("ADDED", "r6", "r6", "stream to listeners"))):
        y = 96 + 60 * i
        g.line(480, y - 20, 720, y - 20, "ink@0.12", 0.8)
        g.text(488, y + 2, mark[word.lower()], 15, SANS, 600, "accent" if key == "stream" else "ink", "middle")
        g.text(508, y, f"{word} {what}", 12, SANS, 600, d={"change": word, "target": key})
        g.mono(508, y + 15, detail, anchor="start")
    g.line(40, 592, 1160, 592, "ink@0.12", 0.8)
    g.eyebrow(40, 616, "Legend")
    for i, (sign, words) in enumerate((("=", "unchanged"), ("~", "changed"), ("↔", "moved"), ("+", "added"), ("−", "removed"), ("⇢", "rewired"))):
        g.text(128 + i * 112, 617, sign, 12, SANS, 600, "ink", "middle")
        g.text(142 + i * 112, 616, words, 10, fill="muted")
    g.mono(1160, 616, "r1 to r6 are the links", anchor="end")


# ---------------------------------------------------------------- tree-block-decomposition: a plant waterer
BLOCKS = [
    ("GDN-001", None, "Plant Waterer", None, "damp soil, all week", "Never pours for more than 90 seconds a day", None, "firmware/", 480, 32),
    ("GDN-001-01", "GDN-001", "Soil Probe", "wet or dry soil", "moisture, %", "One reading every ten minutes", "One probe speaks for the whole tray", "firmware/probe/", 160, 192),
    ("GDN-001-02", "GDN-001", "Watering Rule", "moisture, %", "seconds to pour", "Does nothing when a reading is missing", None, "firmware/rule/", 480, 192),
    ("GDN-001-03", "GDN-001", "Water Delivery", "seconds to pour", "water in the tray", "Stops within one second of being told", None, "firmware/delivery/", 840, 192),
    ("GDN-001-03-01", "GDN-001-03", "Pump", "seconds to pour", "water in the tray", None, "Lifts water 40 cm at most", "firmware/delivery/pump/", 712, 352),
    ("GDN-001-03-02", "GDN-001-03", "Tank Float", "water level", "go or stop", "Says stop below 2 cm", None, "firmware/delivery/float/", 968, 352),
]


def blocks(g):
    def family(parent, top, xs, foot):
        bus = (top + foot) / 2
        g.path(f"M {f(xs[0])} {foot} V {f(bus + 8)} Q {f(xs[0])} {f(bus)} {f(xs[0] + 8)} {f(bus)} H {f(xs[-1] - 8)} Q {f(xs[-1])} {f(bus)} {f(xs[-1])} {f(bus + 8)} V {foot}", "none", "muted", 1.2)
        g.line(parent, top, parent, foot if parent in xs else bus, "muted", 1.2)
    family(480, 128, [160, 480, 840], 192)
    family(840, 288, [712, 968], 352)
    for ident, parent, name, given, out, constraint, assumption, impl, cx, y in BLOCKS:
        kind = "focal" if ident == "GDN-001-02" else "backend"
        lines = [f"in: {given}"] * bool(given) + [f"out: {out}"]
        g.node(cx - 108, y, 216, 96, name, lines, ident, kind, {"block-id": ident, "block-parent": parent, "block-name": name, "block-input": given,
                                                               "block-output": out, "block-constraint": constraint, "block-assumption": assumption, "block-impl": impl})
    g.note(52, 372, "cite a part by its number:")
    g.note(52, 392, "GDN-001-03-02 is the float, for good")
    g.legend(480, [(g.sw_box("base", "ink"), "A part, with its number"), (g.sw_box("accent@0.10", "accent"), "The only part that decides"), (g.sw_line("muted"), "Is made of")])


# ---------------------------------------------------------------- imports: the three fixtures, redrawn
def diamond(g, cx, cy, w, h, lines, hot=False):
    pts = [(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)]
    g.poly(pts, "paper")
    g.poly(pts, "accent@0.10" if hot else "base", "accent" if hot else "ink", 1.2)
    for i, words in enumerate(lines):
        g.name(cx, cy + 4 + 14 * i - 7 * (len(lines) - 1), words, "accent" if hot else "ink")


def drawio(g):
    g.zone(264, 24, 432, 104, "Edge")
    g.zone(40, 176, 880, 120, "Core services")
    g.zone(40, 368, 880, 120, "Data")
    g.wire([(368, 112), (368, 152), (448, 152), (448, 208)], "link")
    g.wire([(592, 112), (592, 152), (512, 152), (512, 208)], "link")
    g.wire([(568, 240), (712, 240)])
    g.wire([(392, 240), (248, 240)])
    g.wire([(136, 272), (136, 400)])
    g.wire([(192, 272), (192, 328), (376, 328), (376, 400)], dash="5,4")
    g.wire([(800, 272), (800, 400)], dash="5,4")
    for x, y, words, role, side in ((358, 148, "HTTPS", "link", "end"), (602, 148, "HTTPS", "link", "start"), (640, 230, "VERIFY", "muted", "middle"), (320, 230, "ROUTE", "muted", "middle"),
                                    (126, 340, "SQL", "muted", "end"), (300, 318, "ARCHIVE", "muted", "middle"), (812, 340, "CACHE", "muted", "start")):
        g.label(x, y, words, role, side)
    g.node(288, 56, 160, 56, "Web App", "next.js", kind="input")
    g.node(512, 56, 160, 56, "Mobile App", kind="input")
    g.node(392, 208, 176, 64, "API Gateway", kind="focal")
    g.node(72, 208, 176, 64, "Orders Service")
    g.node(712, 208, 176, 64, "Auth Service", "asks: token valid?")
    g.node(64, 400, 144, 56, "Postgres", kind="store")
    g.node(296, 400, 160, 56, "Object Store", kind="store")
    g.node(712, 400, 176, 56, "Redis", kind="store")
    g.legend(520, [(g.sw_line("link"), "Request from outside"), (g.sw_line("muted"), "Needed for the answer"), (g.sw_line("muted", "5,4"), "Copy kept on the side")])


def mermaid(g):
    g.zone(40, 40, 224, 240, "Edge")
    g.zone(328, 40, 592, 440, "Core services")
    g.wire([(232, 112), (400, 112)], "link")
    g.wire([(232, 212), (304, 212), (304, 144), (400, 144)], "link")
    g.wire([(496, 164), (496, 296)])
    g.wire([(400, 360), (368, 360), (368, 186), (432, 186), (432, 164)])
    g.wire([(592, 360), (704, 360)])
    g.wire([(792, 328), (792, 164)], "ink", sw=2)
    g.wire([(536, 92), (536, 64), (624, 64), (624, 128), (592, 128)], dash="5,4")
    for x, y, words, role, side in ((292, 102, "HTTPS", "link", "middle"), (274, 236, "HTTPS", "link", "start"), (648, 350, "YES", "muted", "middle"), (378, 268, "NO", "muted", "start")):
        g.label(x, y, words, role, side)
    g.node(64, 80, 168, 64, "Web App", kind="input")
    g.node(64, 180, 168, 64, "Mobile App", kind="input", rx=32)
    g.node(400, 92, 192, 72, "API Gateway", kind="focal", rx=12)
    diamond(g, 496, 360, 192, 128, ["Token valid?"])
    g.node(704, 328, 176, 64, "Orders Service")
    g.node(704, 100, 176, 64, "Postgres", kind="store")
    g.legend(520, [(g.sw_line("link"), "Request from outside"), (g.sw_line("muted"), "Next"), (g.sw_line("muted", "5,4"), "Gateway calls itself"), (g.sw_line("ink", sw=2), "Main write")])


def excalidraw(g):
    g.zone(40, 40, 232, 440, "Capture")
    g.zone(328, 40, 592, 440, "Pipeline")
    g.wire([(240, 144), (376, 144)])
    g.wire([(240, 376), (296, 376), (296, 176), (376, 176)])
    g.wire([(552, 160), (656, 160)])
    g.wire([(752, 88), (752, 64), (464, 64), (464, 128)], dash="5,4")
    g.wire([(752, 232), (752, 344)])
    g.wire([(664, 376), (552, 376)])
    for x, y, words, side in ((300, 134, "SUBMIT", "middle"), (306, 280, "ROWS", "start"), (604, 150, "CHECK", "middle"), (608, 82, "NO, FIX", "middle"), (764, 292, "YES", "start"), (608, 366, "WRITE", "middle")):
        g.label(x, y, words, "muted", side)
    g.node(72, 112, 168, 64, "Web Form", kind="input")
    g.node(72, 344, 168, 64, "CSV Import", kind="input")
    g.node(376, 128, 176, 64, "Intake API")
    diamond(g, 752, 160, 192, 144, ["Valid", "record?"], True)
    g.node(664, 344, 176, 64, "CRM Sync")
    g.node(376, 344, 176, 64, "CRM DB", kind="store")
    g.legend(520, [(g.sw_line("muted"), "Next"), (g.sw_line("muted", "5,4"), "Sent back to be fixed")])


# ---------------------------------------------------------------- moving pages
def step(g, n, words):
    g.raw(f'<g data-motion-item data-step="{n}" aria-label="{html.escape(words)}">')


def end(g):
    g.raw("</g>")


def queue(g):
    """One thread is one prescription in an ordinary hour: 20 come in, 12 are checked."""
    g.svg = {"motion-primitive": "fan-in-queue"}
    sources = [("Walk-in", 5), ("Phone refill", 4), ("From the doctor", 8), ("Care home", 3)]
    down, total, first = 9, 20, 0
    entry = [172 + 8 * i for i in range(total)]
    out = [156 + 8 * i for i in range(12)]
    late = [288 + 8 * i for i in range(8)]
    lots = []
    for s, (name, n) in enumerate(sources):
        cy = 92 + 104 * s
        paths = []
        for k in range(n):
            i = first + k
            y = cy + 8 * (k - (n - 1) / 2)
            turn = 280 + 8 * (down - 1 - i if i < down else i - down)
            paths.append([(232, y), (turn, y), (turn, entry[i]), (416, entry[i])])
        lots.append((name, n, cy, paths))
        first += n
    for n, words, pick in ((1, "Walk-ins and phone refills bring 9 prescriptions an hour", lots[:2]), (2, "Doctors and the care home add 11 more, 20 an hour in all", lots[2:])):
        step(g, n, words)
        for name, count, cy, paths in pick:
            for p in paths:
                g.thread(p, d={"flow": name.lower().replace(" ", "-")})
            g.node(40, cy - 36, 192, 72, name, f"{count} an hour", kind="input")
        end(g)
    g.rect(416, 128, 200, 236, "paper", "ink", 1.2, 6)
    g.eyebrow(428, 150, "Waiting shelf")
    g.mono(604, 150, "holds 5", anchor="end")
    for i in range(5):
        g.rect(428, 164 + 39 * i, 176, 28, "none", "ink@0.25", 0.8, 2, "3,3")
    step(g, 3, "The waiting shelf is full, 5 of 5")
    for i, (who, wait) in enumerate((("Walk-in", "21 min"), ("Doctor", "16 min"), ("Phone refill", "12 min"), ("Doctor", "7 min"), ("Care home", "2 min"))):
        y = 164 + 39 * i
        g.rect(428, y, 176, 28, "ink@0.08", "muted", 1, 2)
        g.text(438, y + 18, who, 11, weight=500)
        g.mono(594, y + 18, wait, anchor="end")
    g.caption(516, 386, "5 of 5, first in, first checked")
    end(g)
    step(g, 4, "One pharmacist checks 12 an hour, and 12 go home today")
    for y in out:
        g.thread([(616, y), (736, y)], d={"flow": "checked"})
        g.thread([(920, y), (984, y)], d={"flow": "home"})
    g.node(736, 128, 184, 144, "One pharmacist", "checks 12 an hour", kind="focal")
    g.node(984, 128, 136, 144, "Home today", "12 an hour")
    g.caption(828, 296, "the narrow place")
    end(g)
    step(g, 5, "The other 8 an hour are collected tomorrow: 20 in, 12 checked, 8 deferred")
    for i, y in enumerate(late):
        turn = 640 + 8 * (7 - i)
        g.thread([(616, y), (turn, y), (turn, 404 + 8 * i), (736, 404 + 8 * i)], hot=True, d={"flow": "tomorrow"})
    g.node(736, 388, 184, 88, "Collect tomorrow", "8 an hour, told by text", kind="optional")
    for x, number, words, anchor in ((416, "20", "come in each hour", "start"), (616, "= 12", "checked", "start"), (736, "+ 8", "told to come back", "start")):
        g.numeral(x, 548, number, "accent" if "8" in number else "ink", anchor)
        g.caption(x, 568, words, anchor=anchor)
    g.note(984, 536, "a second pharmacist")
    g.note(984, 556, "clears all 20")
    end(g)
    g.mono(40, 568, "one line = one prescription an hour", anchor="start")


def stop(g, x, y):
    g.circle(x, y, 9, "paper", "ink", 1.6)
    g.line(x - 5, y, x + 5, y, "ink", 2.4)


def paved(g):
    g.svg = {"motion-primitive": "secure-paved-road"}
    g.zone(40, 40, 272, 480, "Outside, anyone", "6,4")
    g.zone(352, 40, 424, 256, "Build room, signed work only", "6,4")
    g.zone(816, 40, 304, 480, "Quayside, screens", "6,4")
    step(g, 1, "A volunteer pushes the new tide table with a hardware key")
    g.wire([(280, 136), (376, 136)])
    g.label(332, 126, "PUSH, KEY")
    g.node(64, 96, 216, 80, "Volunteer", "holds a hardware key", kind="input")
    end(g)
    step(g, 2, "The build robot makes the page and signs it")
    g.wire([(536, 136), (616, 136)])
    g.label(576, 126, "SIGNED")
    g.node(376, 96, 160, 80, "Build robot", "makes and signs")
    end(g)
    step(g, 3, "The gate checks the signature and lets the page through to the harbour screens")
    g.wire([(752, 136), (848, 136)], "accent", sw=1.6)
    g.label(796, 126, "VERIFIED", "accent")
    g.node(616, 96, 136, 80, "Release gate", "checks the seal", kind="focal")
    g.node(848, 96, 240, 80, "Harbour screens", "six, read-only")
    end(g)
    step(g, 4, "Copying by hand and arriving without a key both stop at the quayside boundary")
    g.wire([(172, 176), (172, 376), (804, 376)], "muted", "5,4", head=False)
    g.wire([(280, 456), (804, 456)], "muted", "5,4", head=False)
    g.label(560, 366, "COPY BY HAND")
    g.label(560, 446, "NO KEY")
    g.node(64, 416, 216, 80, "Stranger", "USB stick in a pocket", kind="external")
    g.node(848, 352, 240, 128, "Locked door", ["refuses anything unsigned,", "even from a volunteer"])
    stop(g, 804, 376)
    stop(g, 804, 456)
    end(g)
    step(g, 5, "The logbook records the release that passed and both attempts that were refused")
    g.wire([(684, 176), (684, 216)], dash="2,4")
    g.wire([(968, 352), (968, 244), (752, 244)], dash="2,4")
    g.label(860, 234, "REFUSED")
    g.node(376, 216, 376, 56, "Logbook", "written once, never edited: 1 release, 2 refusals", kind="store")
    end(g)
    g.legend(544, [(g.sw_line("accent"), "The one way in"), (g.sw_line("muted", "5,4"), "Tried and stopped"), (lambda x, y: stop(g, x + 12, y), "Stops here"), (g.sw_line("muted", "2,4"), "Written to the logbook"), (g.sw_box("none", "ink@0.25", "6,4"), "Trust boundary")])


def trace(g):
    rules = [("Borrower is known", "a museum we have lent to before"), ("Dates are free", "no show needs it that month"), ("Object may travel", "the conservator’s list"),
             ("Two signatures", "only above €10,000"), ("Insurance is in place", "door to door")]
    top, h = [120 + 80 * i for i in range(5)], 56
    railA, railB = 364, 756
    g.line(railA, 80, railA, 536, "ink", 2.4, d={"trace-connector": "trace-a"})
    g.line(railB, 80, railB, top[2] + h, "ink", 2.4, d={"trace-connector": "trace-b"})
    g.node(144, 24, 244, 56, "Brass sextant", "asked for by Trondheim", kind="input")
    g.node(732, 24, 244, 56, "Ship’s log, 1871", "asked for by Trondheim", kind="input")
    said = {0: ("✓ PASS", "✓ PASS"), 1: ("✓ PASS", "✓ PASS"), 2: ("✓ PASS", "× FAIL"), 3: ("— SKIPPED", "○ NOT REACHED"), 4: ("✓ PASS", "○ NOT REACHED")}
    why = {2: ("metal, travels well", "ink fades in light"), 3: ("worth €4,000", "")}
    told = ["Rule 1, borrower is known: both pass", "Rule 2, dates are free: both pass", "Rule 3, object may travel: the sextant passes and the log fails, the first divergence",
            "Rule 4, two signatures: skipped for the sextant, not reached for the log", "Rule 5, insurance: the sextant passes and is lent; the log is refused and a facsimile offered"]
    for i, (rule, note) in enumerate(rules):
        y = top[i]
        step(g, i + 1, told[i])
        if i == 2:
            g.rect(376, y - 8, 368, h + 16, "accent@0.06", "accent", 1.2, 6)
            g.text(560, y + 58, "FIRST DIVERGENCE", 9, MONO, 600, "accent", "middle", "0.12em")
        g.mono(396, y + 32, i + 1, "accent" if i == 2 else "muted", "start", 11, 500)
        g.name(560, y + (20 if i == 2 else 26), rule, size=13)
        g.caption(560, y + (38 if i == 2 else 44), note)
        for side, (x, word) in enumerate(((144, said[i][0]), (784, said[i][1]))):
            fail, never = "FAIL" in word, "NOT" in word
            d = {} if side == 0 else {"trace-b-terminal": "fail"} if fail else {"trace-b-state": "not-reached"} if never else {}
            fill, stroke, dash = ("accent@0.10", "accent", None) if fail else ("none", "ink@0.25", "4,3") if never or "SKIP" in word else ("base", "ink", None)
            g.rect(x, y, 192, h, fill, stroke, 1.4 if fail else 1, 6, dash, d)
            sub = why.get(i, ("", ""))[side]
            g.text(x + 96, y + (26 if sub else 33), word, 12, SANS, 600, "accent" if fail else "muted" if dash else "ink", "middle")
            if sub:
                g.mono(x + 96, y + 42, sub)
            if side == 0 or not never:
                rail, edge = (railA, 336) if side == 0 else (railB, 784)
                g.line(min(rail, edge), y + 28, max(rail, edge), y + 28, "ink", 1.2)
                g.circle(rail, y + 28, 5, "paper" if dash else "accent" if fail else "ink", "accent" if fail else "ink", 1.6)
        if i == 2:
            g.line(railB - 9, y + h, railB + 9, y + h, "accent", 2.4)
        if i == 4:
            g.node(144, 536, 244, 56, "Lent", "leaves on 3 March")
            g.rect(784, 536, 192, 56, "paper", rx=6)
            g.rect(784, 536, 192, 56, "ink@0.03", "ink@0.30", 1, 6, None, {"trace-b-outcome": "denied"})
            g.name(880, 562, "Refused")
            g.mono(880, 578, "a facsimile goes instead")
        end(g)
    g.mono(560, 568, "same borrower, same month, same rules", size=9)


def moving_page(spec, fallback, steps=5):
    slug = spec.slug
    g = Fig(slug, "light", spec.vw)
    spec.draw(g)
    title = html.escape(spec.title, quote=False)
    return pageshell.page(kicker=spec.eyebrow, title=title, width=spec.vw, mode="step", steps=steps, fallback=fallback,
                          figure=pageshell.figure(slug, title, html.escape(spec.desc, quote=False), spec.vh, g.body(), spec.vw, attrs=g.attrs(g.svg)))


SPECS = [
    Spec("sequence-oauth", "Sequence with an alternative", "One app, one expired token",
         "A podcast app asks an episode API for a list with a bearer token. If the token is valid the episodes come straight back; if it has expired the app gets a 401, fetches a new token from sign-in and asks again.",
         656, oauth, "The listener never sees any of this. A token lasts an hour, so the detour happens about once per sitting.",
         [("The usual case", "muted", "Two arrows and done", "Nine calls in ten carry a token that still works. The lower half of the frame stays unused."),
          ("The detour", "accent", "A 401 is not a failure", ["The app keeps the question.", "It swaps the old token for a new one.", "It asks once more, and only once."]),
          ("On the side", "ink", "Where you stopped", "The last-played position goes to sign-in, which syncs devices. Nothing waits for it.")],
         "sample system, counts are illustrative"),
    Spec("service-blueprint", "Service blueprint", "New glasses, and the lens that broke",
         "Service blueprint for buying glasses in five stages. Above the line of visibility the customer books, reads the chart, picks a frame, waits and collects. Below it one pair in twelve needs a lens recut, which adds two days to the wait.",
         600, blueprint, "The customer’s week has one empty box in it. That box is where the shop is busiest.",
         [("Above the line", "muted", "Four meetings", "Page, optometrist, stylist, fitting desk. All of them go well, so the survey says nothing."),
          ("Below it", "accent", "One pair in twelve", "The first lens cracks in cutting. The lab knows by noon, and the customer hears about it on the day they planned to collect."),
          ("The repair", "ink", "Fill the empty box", ["Send the text when the recut starts.", "Offer the old prescription as a spare.", "Count recuts by lens stock."])],
         "sample service, rates are illustrative", vw=1240),
    Spec("architecture-delta", "Architecture delta", "A radio station leaves the phone line",
         "Two states of a community radio station. The mixing desk goes digital, the leased phone line is removed, the transmitter moves from the town hall to the hill, and a web stream is added; three links are added or removed and one is rewired.",
         640, delta, "Same studio, same listeners. Everything between them changes in one weekend.",
         [("Goes away", "muted", "The phone line", "It carried the programme for thirty years and was the only thing that failed in the rain."),
          ("Stays put", "ink", "Studio and listeners", ["Nobody buys a new radio.", "The frequency is the same.", "The presenters keep their chairs."]),
          ("Arrives", "accent", "The web stream", "The hill hides the valley beyond it. The second output of the new desk covers those homes.")],
         "sample system, figures are illustrative", vw=1200),
    Spec("tree-block-decomposition", "Block decomposition", "What a plant waterer is made of",
         "A plant waterer split into a soil probe, a watering rule and water delivery, which itself holds a pump and a tank float. Every part has a permanent number, its input and its output.",
         528, blocks, "Six parts, six numbers. A fault report that says GDN-001-03-02 needs no photograph.",
         [("Decides", "accent", "One part only", "The watering rule turns a percentage into seconds. Everything else measures or moves water."),
          ("Limits", "muted", "Kept on the block", ["At most 90 seconds a day.", "No reading, no water.", "Stop below 2 cm in the tank."]),
          ("Code", "ink", "One folder each", "Each number names a folder in the firmware, stored with the block and not drawn.")],
         "sample device", vw=1120),
]
IMPORTS = [
    Spec("import-drawio", "Imported from draw.io", "Order platform", "Web and mobile apps call an API gateway, which asks the auth service to verify the token and routes the order. Orders are kept in Postgres and archived in an object store; auth caches in Redis.", 600, drawio, vw=960),
    Spec("import-mermaid", "Imported from Mermaid", "Is the token still good?", "Web and mobile apps call an API gateway. It asks whether the token is valid: no goes back to the gateway, yes goes on to the orders service, which writes to Postgres.", 600, mermaid, vw=960),
    Spec("import-excalidraw", "Imported from Excalidraw", "From a form to the CRM", "Leads arrive from a web form or a CSV file at an intake API. Records that pass the check are synced to the CRM database; the rest go back to be fixed.", 600, excalidraw, vw=960),
]
MOVING = [
    (Spec("queue-animated", "Queue, five steps", "Twenty in, twelve out", "A pharmacy hour, one line per prescription. Twenty arrive from four sources, the waiting shelf holds five, one pharmacist checks twelve, and eight are collected tomorrow.", 600, queue, vw=1160),
     "The figure is complete as it stands: 20 prescriptions an hour come in, 12 are checked and 8 wait until tomorrow."),
    (Spec("paved-road-animated", "Paved road, five steps", "One way onto the harbour screens", "A tide table reaches the harbour screens only by one route: a volunteer with a key, a build robot that signs, and a gate that checks the seal. Copying by hand and arriving without a key both stop at the boundary, and a logbook records everything.", 592, paved, vw=1160),
     "The figure is complete as it stands: one signed route passes, two others stop at the boundary, and all three are logged."),
    (Spec("policy-trace-animated", "Two traces, five rules", "Why the sextant went and the log stayed", "Two loan requests run through the same five rules. Both pass the first two. At the third the brass sextant may travel and the ship’s log may not, so the sextant is lent and the log is refused.", 616, trace, vw=1120),
     "The figure is complete as it stands: the traces part at rule 3, the sextant is lent and the log is refused."),
]
