"""Declared data and drawings for event model, bowtie, causal loop and schematic map."""

from __future__ import annotations

import math

from figkit import Spec
from inkline_draw import thread_offsets

# ---------------------------------------------------------------- event model
LANES = {"screen": 72, "command": 200, "read": 200, "event": 328}
# id, kind, column, name, fields
ELEMENTS = [
    ("form", "screen", 0, "Booking form", "guest"), ("request", "command", 0, "Request table", "date, party"), ("requested", "event", 0, "Table requested", "id, date, party"),
    ("pending", "read", 1, "Open requests", "by date"), ("tablet", "screen", 1, "Host tablet", "restaurant"),
    ("confirm", "command", 2, "Confirm table", "id, table no."), ("confirmed", "event", 2, "Table confirmed", "id, table no."),
    ("mine", "read", 3, "My booking", "by guest"), ("page", "screen", 3, "Booking page", "guest"),
    ("cancel", "command", 4, "Cancel booking", "id"), ("cancelled", "event", 4, "Booking cancelled", "id, reason"),
    ("free", "read", 5, "Free tables", "by date"), ("floor", "screen", 5, "Floor plan", "restaurant"),
]


def event_model(g):
    w, h = 116, 56
    X = lambda c: 132 + c * 140
    at = {e[0]: (X(e[2]), LANES[e[1]]) for e in ELEMENTS}
    kind = {e[0]: e[1] for e in ELEMENTS}
    g.raw('<g data-event-model="table-booking" data-x0="132" data-step="140">')
    for name, y in (("Screens", 56), ("Commands and\nread models", 184), ("Events", 312)):
        g.rect(40, y, 920, 88, "ink@0.03", rx=4)
        for i, part in enumerate(name.split("\n")):
            g.eyebrow(48, y + 20 + i * 12, part) if "\n" not in name else g.mono(48, y + 20 + i * 12, part.upper(), anchor="start", size=8, weight=500)
    for (a, *_), (b, *_) in zip(ELEMENTS, ELEMENTS[1:]):
        (ax, ay), (bx, by) = at[a], at[b]
        d = {"from": a, "to": b}
        if ax == bx:
            pts = [(ax + w / 2, ay + h), (bx + w / 2, by)] if by > ay else [(ax + w / 2, ay), (bx + w / 2, by + h)]
        elif kind[a] == "event":
            pts = [(ax + w, ay + h / 2), (bx + w / 2, ay + h / 2), (bx + w / 2, by + h)]
        else:
            pts = [(ax + w, ay + h / 2), (bx + w / 2, ay + h / 2), (bx + w / 2, by)]
        g.wire(pts, d=d)
    style = {"screen": "backend", "command": "call", "read": "derived", "event": "store"}
    for eid, k, col, name, fields in ELEMENTS:
        x, y = at[eid]
        g.node(x, y, w, h, name, fields, kind="focal" if eid == "confirmed" else style[k], d=dict(element=eid, kind=k, col=col))
    g.raw("</g>")
    g.line(132, 424, 948, 424, "ink@0.40", 1)
    g.head(956, 424, 0, "ink")
    g.mono(132, 440, "time", anchor="start")
    g.legend(460, [(g.sw_box("base", "ink"), "Screen"), (g.sw_box("link@0.08", "link"), "Command: asks for a change"), (g.sw_box("ink@0.05", "muted"), "Event: a stored fact"),
                   (g.sw_box("ink@0.02", "muted", "4,3"), "Read model, built from events"), (g.sw_box("accent@0.10", "accent"), "The promise to the guest")])


# ---------------------------------------------------------------- bowtie
# id, name, attempts, barriers in order: (name, attempts it stops, note when it is not working)
THREATS = [("phish", "Stolen password", 14, [("Passkeys", 11, ""), ("Sign-in check", 2, "")]),
           ("bucket", "Public bucket", 5, [("Policy check", 4, ""), ("Weekly scan", 0, "last ran in May")]),
           ("insider", "Insider export", 6, [("Least privilege", 4, ""), ("Export limit", 2, "")])]
CONSEQ = [("victims", "Customers defrauded", [("Field encryption", 1, ""), ("Key rotation", 1, "")]),
          ("fine", "Regulator fine", [("72 h notice", 2, ""), ("Audit log", 0, "")]),
          ("churn", "Customers leave", [("Status page", 0, ""), ("Support script", 1, "")])]


def bowtie(g):
    """Drawn with threads: one line on the left is one attempt, and it ends at the barrier that stops it."""
    rows, kx, ky, r = (96, 224, 352), 500, 224, 36
    leaks = sum(count - sum(b[1] for b in bars) for _, _, count, bars in THREATS)
    g.raw(f'<g data-bowtie="customer-data-leak" data-attempts="{sum(t[2] for t in THREATS)}" data-through="{leaks}">')

    def barrier(pid, i, x, y, h, name, stops, note):
        g.post(x, y, h, "weak" if note else "gate", dict(barrier=pid, order=i + 1, state="weak" if note else "ok", stops=stops))
        below = y + h / 2 + 18
        g.caption(x, below, name, "accent" if note else "ink")
        g.caption(x, below + 16, note or f"stops {stops}", "accent" if note else "muted")

    for (pid, name, count, bars), y in zip(THREATS, rows):
        offsets = thread_offsets(count)
        stops = [x for x, (_, n, _) in zip((276, 380), bars) for _ in range(n)]
        for rank, o in enumerate(sorted(offsets, key=lambda o: (-abs(o), o))):  # the outer threads stop first
            through = rank >= len(stops)
            if through:
                port = ky + (rows.index(y) - 1) * 14
                g.thread([(200, y + o), (kx - r, ky)] if y == ky else [(200, y + o), (428, y + o), (428, port), (kx - 32, port)], r=22, hot=True, heavy=True, d=dict(path=pid, side="threat"))
            else:
                g.thread([(200, y + o), (stops[rank] - 9, y + o)], d=dict(path=pid, side="threat"))
                g.dot(stops[rank] - 9, y + o)
        left = count
        for i, (x, (label, n, note)) in enumerate(zip((276, 380), bars)):
            barrier(pid, i, x, y, max(20, left * 7 + 12), label, n, note)
            left -= n
        g.numeral(64, y + 10, count, anchor="end", d=dict(threat=pid, count=count))
        g.name(74, y + 5, name, anchor="start", size=14)
    for (pid, name, bars), y in zip(CONSEQ, rows):
        port = ky + (rows.index(y) - 1) * 20
        stops = [x for x, (_, n, _) in zip((636, 744), bars) for _ in range(n)]
        for rank, o in enumerate(thread_offsets(leaks, 8)):
            end = stops[rank] - 9 if rank < len(stops) else 800
            hot = rank >= len(stops)
            g.thread([(kx, port), (end, port)] if y == ky else [(kx, port), (576, port), (576, y), (end, y)], o, 22, hot, hot, d=dict(path=pid, side="consequence"))
            g.dot(end, y + o, hot)
        for i, (x, (label, n, note)) in enumerate(zip((636, 744), bars)):
            barrier(pid, i, x, y, 28, label, n, note)
        hit = leaks - len(stops)
        g.name(812, y + 1, name, anchor="start", size=14)
        g.caption(812, y + 19, f"after {hit} of {leaks} leaks", "accent" if hit else "muted", "start", dict(consequence=pid, count=hit))
    g.circle(kx, ky, r, "accent", d=dict(event="leak"))
    g.numeral(kx, ky + 10, leaks, "paper", "middle")
    g.name(kx, ky + 60, "leaks", size=14)
    g.raw("</g>")
    g.legend(436, [(g.sw_thread(), "One attempt or leak, up to the barrier that stops it"), (g.sw_thread(hot=True, heavy=True), "It gets through"), (g.sw_post(), "Barrier"), (g.sw_post("weak"), "Barrier that is not working")])


# ---------------------------------------------------------------- causal loop
VARS = {"pressure": (212, 212, "Delivery pressure"), "shortcuts": (428, 84, "Shortcuts taken"), "debt": (644, 212, "Technical debt"),
        "speed": (428, 340, "Delivery speed"), "refactor": (872, 212, "Refactoring time"), "overtime": (148, 340, "Overtime")}
# from, to, sign, start, control, end, sign position, delay?
LINKS = [
    ("pressure", "shortcuts", "+", (232, 192), (268, 104), (360, 82), (340, 72), False),
    ("shortcuts", "debt", "+", (496, 82), (592, 100), (632, 180), (644, 160), False),
    ("debt", "speed", "−", (632, 240), (592, 324), (496, 338), (520, 356), False),
    ("speed", "pressure", "−", (400, 322), (352, 236), (284, 214), (300, 202), False),
    ("debt", "refactor", "+", (680, 184), (764, 116), (852, 190), (862, 170), True),
    ("refactor", "debt", "−", (852, 234), (764, 308), (690, 240), (704, 276), False),
    ("pressure", "overtime", "+", (172, 232), (128, 264), (144, 320), (124, 304), False),
    ("overtime", "speed", "+", (184, 354), (268, 404), (368, 354), (352, 376), False),
]
LOOPS = [("R1", (428, 212), "Debt spiral", "pressure shortcuts debt speed", True), ("B1", (764, 212), "Clean up", "debt refactor", False),
         ("B2", (252, 304), "Work late", "pressure overtime speed", False)]


def causal(g):
    g.raw('<g data-causal-loop="technical-debt">')
    for a, b, sign, p, c, q, s, delay in LINKS:
        ring = (a, b) in {("pressure", "shortcuts"), ("shortcuts", "debt"), ("debt", "speed"), ("speed", "pressure")}
        tone = "ink" if ring else "muted"
        ang = math.degrees(math.atan2(q[1] - c[1], q[0] - c[0]))
        end = (q[0] - 6 * math.cos(math.radians(ang)), q[1] - 6 * math.sin(math.radians(ang)))
        g.path(f"M {p[0]} {p[1]} Q {c[0]} {c[1]} {end[0]:.1f} {end[1]:.1f}", stroke=tone, sw=1.8 if ring else 1.3,
               d={"link": f"{a}-{b}", "from": a, "to": b, "sign": "plus" if sign == "+" else "minus", "delay": "true" if delay else None})
        g.head(q[0], q[1], ang, tone, 10)
        g.text(s[0], s[1] + 4, sign, 14, weight=600, anchor="middle", d={"sign-of": f"{a}-{b}"})
        if delay:
            mx, my = (p[0] + 2 * c[0] + q[0]) / 4, (p[1] + 2 * c[1] + q[1]) / 4
            for o in (-4, 4):
                g.line(mx + o, my - 8, mx + o, my + 8, "ink", 1.6)
            g.mono(mx, my - 14, "delay")
    for vid, (x, y, name) in VARS.items():
        if vid == "debt":
            g.rect(x - 60, y - 20, 120, 40, "base", "ink", 1.6, d=dict(var=vid, stock="true"))
        g.name(x, y + 4, name, size=13, d=None if vid == "debt" else dict(var=vid))
    for lid, (x, y), name, members, focal in LOOPS:
        tone = "accent" if focal else "ink"
        g.circle(x, y - 6, 16, "accent@0.10" if focal else "none", tone, 1.2, d=dict(loop=lid, members=members))
        # which way round the loop runs
        side = -1 if lid == "B2" else 1
        g.path(f"M {x - side * 22.6:.1f} {y + 2} A 24 24 0 1 {1 if side > 0 else 0} {x + side * 22.6:.1f} {y + 2}", stroke=tone, sw=1.2)
        g.head(x + side * 22, y + 6, 110 if side > 0 else 70, tone, 7)
        g.mono(x, y - 2, lid, tone, size=11, weight=600)
        g.note(x, y + 28, name, tone, "middle", 14)
    g.raw("</g>")
    g.legend(420, [(lambda x, y: g.text(x + 12, y + 5, "+", 14, weight=600, anchor="middle"), "Moves the same way"), (lambda x, y: g.text(x + 12, y + 5, "−", 14, weight=600, anchor="middle"), "Moves the opposite way"),
                   (lambda x, y: g.mono(x + 12, y + 4, "R", "accent", size=11, weight=600), "Feeds itself"), (lambda x, y: g.mono(x + 12, y + 4, "B", "ink", size=11, weight=600), "Pushes back"),
                   (g.sw_box("base", "ink"), "Stock, builds up"), (g.sw_line("ink", sw=2), "Links of R1")])


# ---------------------------------------------------------------- schematic map
REGIONS = {
    "us": ("United States", (52, 60), [(40, 88), (80, 48), (308, 48), (348, 88), (348, 224), (308, 264), (80, 264), (40, 224)]),
    "eu": ("European Union", (412, 60), [(400, 88), (440, 48), (600, 48), (640, 88), (640, 224), (600, 264), (440, 264), (400, 224)]),
    "in": ("India", (692, 60), [(692, 88), (732, 48), (920, 48), (960, 88), (960, 224), (920, 264), (732, 264), (692, 224)]),
}
SITES = {"oregon": ("us", 112, 128, "Oregon"), "virginia": ("us", 272, 184, "Virginia"), "dublin": ("eu", 460, 128, "Dublin"), "frankfurt": ("eu", 580, 184, "Frankfurt"),
         "mumbai": ("in", 772, 184, "Mumbai"), "hyderabad": ("in", 880, 128, "Hyderabad")}
ROUTES = [("us-copy", "personal", "ink", None, "oregon virginia", [(112, 128), (216, 128), (272, 184)]),
          ("eu-copy", "personal", "accent", None, "dublin frankfurt", [(460, 128), (524, 128), (580, 184)]),
          ("in-copy", "personal", "ink", None, "hyderabad mumbai", [(880, 128), (828, 128), (772, 184)]),
          ("eu-metrics", "metrics", "link", "5,4", "frankfurt virginia", [(580, 184), (580, 288), (556, 312), (308, 312), (272, 276), (272, 184)]),
          ("in-metrics", "metrics", "link", "5,4", "mumbai virginia", [(772, 184), (772, 304), (740, 336), (296, 336), (256, 296), (256, 200), (272, 184)])]


def schematic_map(g):
    g.raw('<g data-schematic-map="data-residency">')
    for rid, (name, _, pts) in REGIONS.items():
        g.poly(pts, "ink@0.04", "ink@0.20", 1, d=dict(region=rid, points=" ".join(f"{x},{y}" for x, y in pts)))
        g.eyebrow((pts[0][0] + pts[3][0]) / 2, 76, name, "ink", "middle")
    for rid, carries, tone, dash, ends, pts in ROUTES:
        g.poly(pts, stroke=tone, sw=4 if carries == "personal" else 1.6, dash=dash, close=False,
               d=dict(route=rid, carries=carries, ends=ends, points=" ".join(f"{x},{y}" for x, y in pts)))
    g.head(272, 232, -90, "link", 10)
    g.head(256, 248, -90, "link", 10)
    for sid, (rid, x, y, name) in SITES.items():
        g.circle(x, y, 7, "paper", "ink", 2.4, d=dict(site=sid, **{"in": rid}))
        g.name(x, y - 14 if y < 160 else y + 24, name) if sid not in ("virginia", "frankfurt", "mumbai") else g.name(x - 14, y + 4, name, anchor="end") if sid == "frankfurt" else g.name(x + 14, y + 4, name, anchor="start")
    g.note(492, 244, "copies stay in the EU", "accent", "middle")
    g.rect(396, 297, 96, 12, "paper")
    g.mono(444, 306, "METRICS ONLY", "link", size=8, weight=500)
    g.mono(960, 352, "positions are schematic, distances are not to scale", anchor="end")
    g.raw("</g>")
    g.legend(376, [(g.sw_line("ink", sw=4), "Customer records, copied in-region"), (g.sw_line("accent", sw=4), "Same, required by EU contracts"), (g.sw_line("link", "5,4"), "Metrics without personal data"),
                   (lambda x, y: g.circle(x + 12, y, 6, "paper", "ink", 2), "Data centre")])


SPECS = [
    Spec("event-model", "Event model", "Booking a table, as facts in order", "A guest requests a table, the host confirms it from a list of open requests, and the guest can later cancel; three stored events drive every screen.",
         516, event_model, "Read left to right. A screen sends a command, the command stores an event, and events build what the next screen shows.",
         [("Facts", "ink", "Three stored events", ["Table requested", "Table confirmed", "Booking cancelled"]), ("Promise", "accent", "Confirmation", "The guest sees a table only after the host's command has stored the event."),
          ("Slices", "muted", "Six to build", "Each command or read model can be specified, built and tested alone.")], "Sample system"),
    Spec("bowtie", "Bowtie", "Twenty-five attempts, two leaks", "Of 14 password, 5 bucket and 6 insider attempts on customer data, the barriers stop 23. Two become leaks, and one of those two makes customers leave.",
         492, bowtie, "Left of the knot, each thread is one attempt and ends at the barrier that stopped it. Right of it, both leaks run toward every kind of harm.",
         [("Gap", "accent", "Bucket scan last ran in May", "It stopped nothing, so one public bucket became a leak."), ("Prevent", "ink", "23 of 25 stopped", "Passkeys alone stopped 11."),
          ("Recover", "muted", "Six more barriers", "They matter only after the event. None makes it less likely.")], "Sample risk assessment, one year"),
    Spec("causal-loop", "Causal loop", "Why shortcuts make delivery slower", "Delivery pressure causes shortcuts, which build technical debt, slow delivery and raise pressure again; refactoring and overtime push back.",
         476, causal, "R1 feeds itself: every turn adds pressure. The two balancing loops push back, one by paying off debt and one by working late.",
         [("Reinforcing", "accent", "R1, debt spiral", "Two opposite links cancel out, so the loop amplifies whatever starts it."), ("Balancing", "ink", "B1, clean up", "Works, but only after a delay, which is why it gets cut first."),
          ("Balancing", "muted", "B2, work late", "Acts fast and leaves the debt where it is.")], "Sample model"),
    Spec("schematic-map", "Schematic map", "Customer records never leave their region", "Customer records are copied only between data centres in the same region, while anonymous metrics from the EU and India go to Virginia.",
         432, schematic_map, "Thick lines carry customer records and stay inside a region outline. Only the dashed lines cross a border.",
         [("EU", "accent", "Dublin and Frankfurt", "Both copies stay under EU law, as customer contracts require."), ("Crossing", "ink", "Metrics only", "Two routes end in Virginia. Neither carries personal data."),
          ("Reading it", "muted", "A map of rules", "Places are ordered west to east. Distances mean nothing.")], "Sample deployment"),
]
