"""Declared data and drawings for the chart types: the numbers sit in tables, the scales are written once."""

from __future__ import annotations

import math

from figkit import Spec

TOP, BASE = 40, 420  # the shared plot, y


def ruled(g, ticks, y, x0=80, x1=960, unit="", bind=False):
    """Horizontal gridlines with their values; the lowest one is the axis."""
    for t in ticks:
        g.line(x0, y(t), x1, y(t), "ink@0.25" if t == ticks[0] else "ink@0.08", 1)
        g.mono(x0 - 8, y(t) + 3, f"{t:g}{unit}", anchor="end", size=8, d=dict(tick="y", value=t) if bind else None)


# ---------------------------------------------------------------- bar
TICKETS = [("Mon", 142), ("Tue", 118), ("Wed", 104), ("Thu", 97), ("Fri", 83), ("Sat", 41), ("Sun", 36)]


def bar(g):
    y = lambda v: BASE - v * 2.375
    ruled(g, range(0, 161, 40), y)
    for i, (day, n) in enumerate(TICKETS):
        x, hot = 108 + i * 124, i == 0
        g.rect(x, y(n), 80, BASE - y(n), "paper")
        g.rect(x, y(n), 80, BASE - y(n), "accent@0.12" if hot else "muted@0.15", "accent" if hot else "muted")
        g.mono(x + 40, y(n) - 8, n, "accent" if hot else "muted", size=8, weight=600 if hot else 400)
        g.name(x + 40, 440, day, size=11)
    g.legend(464, [(g.sw_box("accent@0.12", "accent"), "Monday carries the weekend"), (g.sw_box("muted@0.15", "muted"), "Other days")])
    g.source(508, "TICKETS OPENED PER DAY, AVERAGE OF 12 WEEKS. SAMPLE DATA")


# ---------------------------------------------------------------- line
WAITS = [("Mobile", (31, 30, 32, 27, 22, 18, 15, 12, 10, 9)), ("Payments", (14, 15, 13, 14, 16, 15, 14, 15, 13, 14)), ("Platform", (20, 22, 19, 21, 23, 21, 24, 22, 23, 21))]


def line(g):
    y = lambda v: BASE - v * 9.5
    X = lambda i: 96 + i * 88
    ruled(g, range(0, 41, 10), y)
    for i in range(10):
        g.mono(X(i), 440, f"WEEK {i + 1}", size=8)
    g.line(X(3), TOP, X(3), BASE, "ink@0.30", 1, "4,3")
    g.mono(X(3) + 8, TOP + 10, "PAIR REVIEW STARTS", anchor="start", size=8)
    for (name, ys), tone, side in reversed(list(zip(WAITS, ("accent", "series-1", "series-2"), (4, 16, -8)))):
        hot = tone == "accent"
        g.poly([(X(i), y(v)) for i, v in enumerate(ys)], stroke=tone, sw=1.8 if hot else 1.2, close=False)
        for i, v in enumerate(ys):
            if hot:
                g.circle(X(i), y(v), 4, tone)
        g.name(X(9) + 10, y(ys[-1]) + 4, name, anchor="start", size=11)
    g.mono(X(0), y(31) - 12, "31 h", "accent", size=8, weight=600)
    g.mono(X(9), y(9) + 18, "9 h", "accent", size=8, weight=600)
    g.legend(464, [(g.sw_line("accent", sw=1.8), "Mobile, which tried pair review"), (g.sw_line("series-1"), "Payments"), (g.sw_line("series-2"), "Platform")])
    g.source(508, "MEDIAN HOURS FROM OPENING A CHANGE TO ITS FIRST REVIEW. SAMPLE DATA")


# ---------------------------------------------------------------- scatter: tests in the suite (hundreds), minutes
SUITES = [(3, 2.1), (5, 3.4), (6, 2.9), (8, 4.6), (9, 5.2), (11, 5.4), (12, 7.0), (14, 6.6), (16, 8.4), (18, 8.1), (20, 10.2), (22, 10.0), (24, 12.4), (27, 12.9), (30, 14.8)]
SLOW = ("ledger", 10, 16.4)
BIG = ("storefront", 30, 14.8)


def scatter(g):
    X = lambda t: 80 + t * 25
    y = lambda m: BASE - m * 19
    ruled(g, range(0, 21, 5), y)
    for t in range(0, 36, 5):
        g.line(X(t), TOP, X(t), BASE, "ink@0.08", 1)
        g.mono(X(t), 436, f"{t * 100:,}", size=8)
    g.line(X(1), y(1.1), X(34), y(16.7), "ink@0.30", 1, "4,3")
    for t, m in SUITES:
        g.circle(X(t), y(m), 5, "paper")
        g.circle(X(t), y(m), 5, "muted@0.20", "muted")
    name, t, m = SLOW
    g.line(X(t), y(m) + 10, X(t), y(5.4) - 2, "accent", 1, "2,3")
    g.circle(X(t), y(m), 6, "paper")
    g.circle(X(t), y(m), 6, "accent@0.15", "accent", 1.2)
    g.name(X(t) + 14, y(m) + 1, name, "accent", "start", 13)
    g.mono(X(t) + 14, y(m) + 14, "three times its peers", anchor="start")
    g.name(X(BIG[1]) + 12, y(BIG[2]) + 4, BIG[0], anchor="start", size=11)
    g.eyebrow(80, 28, "Minutes to run")
    g.mono(960, 452, "TESTS IN THE SUITE", size=8, anchor="end")
    g.legend(468, [(lambda x, y: g.circle(x + 12, y, 5, "muted@0.20", "muted"), "One repository"), (lambda x, y: g.circle(x + 12, y, 6, "accent@0.15", "accent", 1.2), "The one that is slow for its size"),
                   (g.sw_line("ink@0.30", "4,3"), "Trend, drawn by eye")])
    g.source(512, "16 REPOSITORIES, ONE WEEK. SAMPLE DATA")


# ---------------------------------------------------------------- bubble: km from the hub, late %, thousand parcels a week
DEPOTS = [("Hafen", 40, 1.2, 84), ("Nordtor", 95, 2.0, 61), ("Mill Road", 140, 1.6, 38), ("Orchard", 190, 3.1, 52), ("Quarry", 235, 2.4, 17), ("Lakeside", 285, 6.8, 96), ("Pass", 340, 4.4, 9), ("Border", 400, 3.6, 44), ("Coast", 455, 5.1, 26)]


def bubble(g):
    X = lambda km: 80 + km * 1.76
    y = lambda late: BASE - late * 47.5
    ruled(g, range(0, 9, 2), y, unit="%", bind=True)
    for km in range(0, 501, 100):
        g.line(X(km), TOP, X(km), BASE, "ink@0.08", 1)
        g.mono(X(km), 440, km, size=8, d=dict(tick="x", value=km))
    top = max(d[3] for d in DEPOTS)
    for name, km, late, n in sorted(DEPOTS, key=lambda d: -d[3]):
        r, hot = 4.2 * math.sqrt(n), name == "Lakeside"
        cx, cy = round(X(km), 1), round(y(late), 1)
        g.circle(cx, cy, round(r, 1), "paper")
        g.circle(cx, cy, round(r, 1), "accent@0.15" if hot else f"ink@{0.35 - 0.21 * n / top:.2f}", "accent" if hot else "muted", 1.2 if hot else 1, d=dict(name=name, x=km, y=late, size=n))
        if name in ("Lakeside", "Hafen", "Border"):
            w = len(name) * 5.6 + 8
            g.rect(cx - w / 2, cy - r - 18, w, 12, "paper")
            g.mono(cx, round(cy - r - 9, 1), name.upper(), size=8, weight=600, d=dict(name=name, role="label"))
    g.eyebrow(80, 28, "Parcels delivered late")
    g.mono(960, 456, "KILOMETRES FROM THE HUB", size=8, anchor="end")
    g.legend(472, [(lambda x, y: g.circle(x + 12, y, 7, "accent@0.15", "accent", 1.2), "The depot to fix first"), (lambda x, y: g.circle(x + 12, y, 7, "ink@0.20", "muted"), "Depot: area is parcels a week, and the faintest fill is the largest bubble")])
    g.source(516, "LAKESIDE 96,000 PARCELS, PASS 9,000. BOTH AXES START AT ZERO. SAMPLE DATA")


# ---------------------------------------------------------------- beeswarm: seconds, one per cold start
STARTS = [(0.6, 2), (0.7, 4), (0.8, 7), (0.9, 9), (1.0, 11), (1.1, 10), (1.2, 8), (1.3, 7), (1.4, 5), (1.5, 4), (1.6, 3), (1.8, 2), (2.0, 2), (2.3, 1), (3.4, 1), (3.5, 2), (3.6, 3), (3.7, 2), (3.8, 1)]
NAMED = {3.8: "report-pdf"}


def beeswarm(g):
    X = lambda s: 80 + s * 210
    mid = 230
    for t in range(5):
        g.line(X(t), 56, X(t), BASE, "ink@0.25" if t == 0 else "ink@0.08", 1)
        g.mono(X(t), 440, t, size=8, d=dict(tick="x", value=t))
    g.line(80, BASE, 960, BASE, "ink@0.25", 1)
    for s, n in STARTS:
        for k in range(n):
            hot = s in NAMED
            dy = (k + 1) // 2 * 10 * (-1 if k % 2 else 1)
            g.circle(round(X(s), 1), mid + dy, 4, "accent@0.55" if hot else "ink@0.55", "accent" if hot else "muted", 1.2 if hot else 0.75, d=dict(value=s, name=NAMED.get(s)))
    g.line(X(3.8), 132, X(3.8), 222, "ink@0.30", 1)
    g.mono(X(3.8), 120, "REPORT-PDF", size=8, weight=600, d=dict(name="report-pdf", role="label"))
    g.caption(X(1.1), 120, "75 of 84 are ready by 2.3 s")
    g.caption(X(3.6), 292, "nine load the PDF engine")
    g.mono(960, 456, "SECONDS TO FIRST RESPONSE", size=8, anchor="end")
    g.legend(472, [(lambda x, y: g.circle(x + 12, y, 4, "ink@0.55", "muted", 0.75), "One cold start"), (lambda x, y: g.circle(x + 12, y, 4, "accent@0.55", "accent", 1.2), "The slowest one")])
    g.source(516, "84 COLD STARTS, NONE LEFT OUT. HEIGHT ONLY PACKS THE DOTS. SAMPLE DATA")


# ---------------------------------------------------------------- ridgeline: minutes door to door, 5-minute bins, % of trips
BINS = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
TRIPS = [("Walk", (0, 14, 36, 30, 14, 6, 0, 0, 0, 0, 0, 0, 0)), ("Bike", (0, 6, 20, 32, 24, 12, 6, 0, 0, 0, 0, 0, 0)), ("Tram", (0, 0, 4, 12, 26, 28, 18, 8, 4, 0, 0, 0, 0)),
         ("Car", (0, 3, 9, 20, 14, 5, 4, 10, 18, 11, 6, 0, 0)), ("Train", (0, 0, 0, 0, 3, 8, 16, 25, 24, 14, 7, 3, 0))]


def ridgeline(g):
    X = lambda i: 320 + i * 30
    for r, (name, ys) in enumerate(TRIPS):
        base, hot = 152 + r * 56, name == "Car"
        seen = [i for i, v in enumerate(ys) if v]
        g.line(320, base, 680, base, "ink@0.25", 1, d=dict(ridge=name, role="baseline"))
        p = " ".join(f"{'L' if i else 'M'}{X(i)},{base - v * 2.4:g}" for i, v in enumerate(ys)) + " Z"
        g.path(p, "accent@0.16" if hot else "ink@0.12", "accent" if hot else "ink@0.62", 2.4 if hot else 1.2, d=dict(ridge=name, baseline=base, bins=",".join(map(str, ys))))
        g.text(304, base - 3.5, name, 11, weight=600, anchor="end", d=dict(ridge=name, role="name"))
        g.mono(696, base - 3.5, f"{BINS[seen[0]]}–{BINS[seen[-1]]} min", anchor="start", d=dict(ridge=name, role="range"))
    for i in range(0, 13, 2):
        g.mono(X(i), 400, BINS[i], size=8, d=dict(tick=i, bin=BINS[i]))
    g.mono(500, 424, "MINUTES, DOOR TO DOOR", size=8)
    g.note(784, 300, "the second hump")
    g.note(784, 318, "is the way to work")
    g.legend(452, [(g.sw_box("accent@0.16", "accent"), "Two kinds of car trip in one line"), (g.sw_box("ink@0.12", "ink@0.62"), "Other ways to travel")])
    g.source(496, "2.4 PX PER 1% OF THAT MODE'S OWN TRIPS, SO HEIGHT IS NOT VOLUME. SAMPLE DATA")


# ---------------------------------------------------------------- streamgraph: kWh a month; layers top to bottom
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
ENERGY = [("Battery", 0.38, (12, 18, 30, 42, 50, 52, 54, 48, 36, 24, 14, 10)), ("Solar", None, (22, 44, 88, 130, 164, 178, 182, 156, 108, 62, 28, 16)),
          ("Grid", 0.72, (318, 272, 206, 128, 66, 40, 36, 52, 98, 178, 262, 314)), ("Wood stove", 0.54, (84, 70, 46, 18, 0, 0, 0, 0, 6, 30, 62, 80))]


def streamgraph(g):
    X = lambda i: 80 + i * 80
    k = 0.62
    totals = [sum(layer[2][i] for layer in ENERGY) for i in range(12)]
    edge = [230 - t * k / 2 for t in totals]

    def curve(ys, back=False):
        pts = [(X(i), v) for i, v in enumerate(ys)]
        pts = pts[::-1] if back else pts
        out = []
        for i in range(11):
            a, b = pts[max(i - 1, 0)], pts[min(i + 2, 11)]
            p, q = pts[i], pts[i + 1]
            out.append(f"C {p[0] + (q[0] - a[0]) / 6:.3f} {p[1] + (q[1] - a[1]) / 6:.3f} {q[0] - (b[0] - p[0]) / 6:.3f} {q[1] - (b[1] - p[1]) / 6:.3f} {q[0]:g} {q[1]:.3f}")
        return pts[0], " ".join(out)

    for name, tone, ys in ENERGY:
        low = [e + v * k for e, v in zip(edge, ys)]
        (x0, y0), there = curve(edge)
        (x1, y1), back = curve(low, True)
        g.path(f"M {x0} {y0:.3f} {there} L {x1} {y1:.3f} {back} Z", f"ink@{tone}" if tone else "accent", "paper", 1, d=dict(layer=name, values=",".join(map(str, ys))))
        edge = low
    for i, m in enumerate(MONTHS):
        g.mono(X(i), 440, m.upper(), size=8, d=dict(period=m.upper(), index=i))
    g.line(X(6), 64, X(6), 134, "ink@0.40", 1)
    g.caption(X(6), 52, "July: the sun covers most of it", "ink")
    g.line(40, 460, 960, 460, "ink@0.12", 0.8)
    g.eyebrow(40, 484, "Legend")
    for (name, tone, ys), x in zip(ENERGY, (120, 316, 512, 716)):
        g.rect(x, 477, 16, 8, f"ink@{tone}" if tone else "accent")
        g.text(x + 24, 484, f"{name} · {sum(ys):,} kWh", 10, fill="muted", d=dict(layer=name, total=sum(ys)))
    g.source(508, "ONE HOUSE, KWH PER MONTH, 0.62 PX PER KWH. SAMPLE DATA")


# ---------------------------------------------------------------- slopegraph
CHANNELS = [("Email", 412, 186, 0.80), ("Phone", 268, 142, 0.74), ("Chat", 155, 398, None), ("Forum", 121, 118, 0.68), ("Front desk", 84, 64, 0.62)]


def slopegraph(g):
    y = lambda v: round(420 - (v - 50) * 0.95, 1)
    for x, end, state in ((320, "from", "2024"), (680, "to", "2026")):
        g.line(x, 40, x, 420, "ink@0.25", 1)
        g.text(x, 440, state, 9, "'Paper Mono', monospace", 500, "muted", "middle", "0.14em", d=dict(axis=end, state=state))
    for name, a, b, tone in CHANNELS:
        ink, sw = (f"ink@{tone}", 1.2) if tone else ("accent", 2.4)
        g.line(320, y(a), 680, y(b), ink, sw, d={"series": name, "from": a, "to": b})
        for x, v in ((320, a), (680, b)):
            g.circle(x, y(v), 3 if tone else 4, ink)
        w = 400 if tone else 600
        for end, v, xn, xv, side in (("from", a, 272, 304, "end"), ("to", b, 728, 696, "start")):
            g.text(xn, y(v) + 3.5, name, 11, weight=w, anchor=side, d=dict(series=name, end=end, role="name"))
            g.mono(xv, y(v) + 3.5, v, anchor=side, weight=w, d=dict(series=name, end=end))
    g.legend(464, [(g.sw_line("accent", sw=2.4), "Chat, the only channel that grew"), (g.sw_line("ink@0.74"), "Other channels")])
    g.source(508, "TICKETS PER WEEK. BOTH AXES RUN FROM 50 TO 450. SAMPLE DATA")


# ---------------------------------------------------------------- bump
DRINKS = [("Flat white", (1, 1, 2, 2), 0.80), ("Filter", (2, 3, 4, 5), 0.75), ("Cappuccino", (3, 2, 3, 3), 0.71), ("Chai", (4, 5, 5, 4), 0.67), ("Cold brew", (5, 4, 1, 1), None), ("Mocha", (6, 6, 6, 6), 0.62)]


def bump(g):
    X, y = lambda i: 320 + i * 120, lambda r: 88 + 56 * (r - 1)
    for i, state in enumerate(("WINTER", "SPRING", "SUMMER", "AUTUMN")):
        g.line(X(i), 64, X(i), 392, "ink@0.18", 1)
        g.mono(X(i), 416, state, size=8, d=dict(axis=i, state=state))
    for name, ranks, tone in sorted(DRINKS, key=lambda d: d[2] is None):
        ink, sw = (f"ink@{tone}", 1.2) if tone else ("accent", 2.4)
        g.path(" ".join(f"{'L' if i else 'M'}{X(i)},{y(r)}" for i, r in enumerate(ranks)), stroke=ink, sw=sw, d=dict(series=name, ranks=",".join(map(str, ranks))))
        for i, r in enumerate(ranks):
            g.circle(X(i), y(r), 3 if tone else 4, ink)
        w = 400 if tone else 600
        for end, r, xn, xv, side in (("first", ranks[0], 272, 304, "end"), ("last", ranks[-1], 728, 696, "start")):
            g.text(xn, y(r) + 3.5, name, 11, weight=w, anchor=side, d=dict(series=name, end=end, role="name"))
            g.mono(xv, y(r) + 3.5, f"#{r}", anchor=side, weight=w, d=dict(series=name, end=end, role="rank"))
    g.legend(444, [(g.sw_line("accent", sw=2.4), "Cold brew: fifth to first, and it stays"), (g.sw_line("ink@0.71"), "Other drinks")])
    g.source(488, "RANK BY CUPS SOLD IN THE SEASON; A TIE GOES TO LAST SEASON'S LEADER. SAMPLE DATA")


# ---------------------------------------------------------------- marimekko: square metres
FLOORS = [("Riverside", (3120, 1300, 780)), ("Old Mill", (620, 1984, 496)), ("Station", (1020, 170, 510))]
USES = ("Offices", "Labs", "Storage")


def marimekko(g):
    total = sum(sum(v) for _, v in FLOORS)
    k = (916 - 4 * (len(FLOORS) - 1)) / total
    x = 40.0
    for col, amounts in FLOORS:
        w, y = round(sum(amounts) * k), 40
        for use, tone, n in zip(USES, g.dim((0.16, 0.10, 0.05), (0.14, 0.09, 0.04)), amounts):
            left = sum(amounts[USES.index(use):])
            h = 420 - y if use == USES[-1] else round((420 - y) * n / left)
            hot = (col, use) == ("Old Mill", "Labs")
            g.rect(round(x), y, w, h, "paper")
            g.rect(round(x), y, w, h, "accent@0.16" if hot else f"ink@{tone}", "accent" if hot else "ink@0.30", 1.5 if hot else 1, 2, d=dict(column=col, segment=use, amount=n))
            size = 12 if h >= 56 else 11
            g.text(round(x) + 16, y + (28 if h >= 56 else 17), use, size, weight=600)
            g.mono(round(x) + 16, y + (46 if h >= 56 else 29), f"{n:,} m² · {round(100 * n / sum(amounts))}%", anchor="start", d=dict(column=col, segment=use, role="label"))
            y += h
        g.mono(round(x) + w / 2, 438, f"{col} · {round(100 * sum(amounts) / total)}%", d=dict(column=col, role="caption"))
        x = round(x) + w + 4
    g.line(40, 462, 956, 462, "ink@0.12", 0.8)
    g.eyebrow(40, 486, "Legend")
    for use, tone, lx in zip(USES, g.dim((0.16, 0.10, 0.05), (0.14, 0.09, 0.04)), (120, 224, 312)):
        g.rect(lx, 478, 16, 8, f"ink@{tone}", "ink@0.30")
        g.text(lx + 24, 486, use, 10, fill="muted", d=dict(segment=use, role="key"))
    g.rect(412, 478, 16, 8, "accent@0.16", "accent")
    g.text(436, 486, "Where the labs already are", 10, fill="muted")
    g.source(508, f"{total:,} M² OF FLOOR. WIDTH IS A BUILDING'S SHARE, HEIGHT IS A USE'S SHARE INSIDE IT. SAMPLE DATA")


# ---------------------------------------------------------------- treemap: GB on one phone
STORED = [("Photos and video", 38), ("Apps", 21), ("Messages", 13), ("Music", 10), ("System", 8), ("Podcasts", 5), ("Other", 3)]


def treemap(g):
    total = sum(n for _, n in STORED)
    cells, box, rest = [], [40, 40, 916, 380], list(STORED)
    grid = lambda v: round(v / 4) * 4

    def worst(row, side, scale):
        area = sum(n for _, n in row) * scale
        depth = area / side
        return max(max(n * scale / depth / depth, depth / (n * scale / depth)) for _, n in row)

    while rest:
        x, y, w, h = box
        side, scale, row = min(w, h), w * h / sum(n for _, n in rest), [rest.pop(0)]
        while rest and worst(row + rest[:1], side, scale) <= worst(row, side, scale):
            row.append(rest.pop(0))
        part = sum(n for _, n in row)
        depth = (w if w >= h else h) if not rest else grid(part * scale / side)
        at = 0.0
        for i, (name, n) in enumerate(row):
            end = side if i == len(row) - 1 else grid(at + side * n / part)
            cells.append((name, n, x, y + at, depth, end - at) if w >= h else (name, n, x + at, y, end - at, depth))
            at = end
        box = [x + depth, y, w - depth, h] if w >= h else [x, y + depth, w, h - depth]
    for rank, (name, n, x, y, w, h) in enumerate(cells):
        w, h, hot = w - (4 if x + w < 956 else 0), h - (4 if y + h < 420 else 0), rank == 2
        g.rect(x, y, w, h, "paper", rx=2)
        tone = g.dim(0.16, 0.14) - rank * g.dim(0.02, 0.0165)
        g.rect(x, y, w, h, "accent@0.16" if hot else f"ink@{tone:.2f}", "accent" if hot else "ink@0.30", 1.5 if hot else 1, 2, d=dict(share=f"{100 * n / total:.2f}"))
        g.text(x + 16, y + 28, name, 14 if rank < 2 else 12, weight=600)
        g.mono(x + 16, y + 46, f"{n} GB · {round(100 * n / total)}%" if w > 100 else f"{n} GB", anchor="start")
    g.legend(462, [(g.sw_box("accent@0.16", "accent"), "Messages: old attachments, safe to clear"), (g.sw_box("ink@0.10", "ink@0.30"), "Other content, stronger contrast is larger")])
    g.source(508, f"AREA IS SPACE USED, {total} GB IN ALL. SAMPLE DATA")


# ---------------------------------------------------------------- sankey: kWh in a year
HOME = {"grid": 7600, "sun": 4400, "heat": 5200, "car": 3600, "house": 3200, "comfort": 7000, "travel": 3000, "lost": 2000}
FLOWS = [("grid", "heat", 3200), ("grid", "car", 2400), ("grid", "house", 2000), ("sun", "heat", 2000), ("sun", "car", 1200), ("sun", "house", 1200),
         ("heat", "comfort", 4600), ("heat", "lost", 600), ("car", "travel", 3000), ("car", "lost", 600), ("house", "comfort", 2400), ("house", "lost", 800)]
PLACES = {"grid": (180, 108, "Grid"), "sun": (180, 316, "Roof solar"), "heat": (494, 92, "Heat pump"), "car": (494, 244, "Car"), "house": (494, 364, "Everything else"),
          "comfort": (808, 108, "Warm rooms, light"), "travel": (808, 276, "Kilometres"), "lost": (808, 364, "Lost as heat")}


def sankey(g):
    k = 0.02
    out, into = {n: p[1] for n, p in PLACES.items()}, {n: p[1] for n, p in PLACES.items()}
    hot = {("sun", "car")}
    bands = []
    for a, b, n in FLOWS:
        x0, x1, t = PLACES[a][0] + 12, PLACES[b][0], n * k
        y0, y1, m = out[a], into[b], (PLACES[a][0] + 12 + PLACES[b][0]) / 2
        out[a] += t
        into[b] += t
        bands.append(((a, b) in hot, f"M {x0} {y0:g} C {m:g} {y0:g} {m:g} {y1:g} {x1} {y1:g} L {x1} {y1 + t:g} C {m:g} {y1 + t:g} {m:g} {y0 + t:g} {x0} {y0 + t:g} Z"))
    for focal, p in sorted(bands):
        g.raw(f'<path d="{p}" fill="{g.c("accent@0.28" if focal else "muted@0.18")}"/>')
    for col, (x, title) in enumerate(((186, "Comes from"), (500, "Runs through"), (814, "Ends as"))):
        g.text(x, 48, title.upper(), 8, "'Paper Mono', monospace", 500, "muted", "middle", "0.14em")
    for n, (x, y, name) in PLACES.items():
        h = HOME[n] * k
        g.rect(x, y, 12, h, "ink")
        if x == 494:
            g.name(500, y - 20, name)
            g.mono(500, y - 7, f"{HOME[n]:,}")
        else:
            side = -12 if x == 180 else 24
            g.name(x + side, y + h / 2 - 2, name, anchor="end" if x == 180 else "start")
            g.mono(x + side, y + h / 2 + 12, f"{HOME[n]:,}", anchor="end" if x == 180 else "start")
    g.legend(476, [(lambda x, y: g.rect(x, y - 4, 16, 8, "muted@0.18"), "Energy"), (lambda x, y: g.rect(x, y - 4, 16, 8, "accent@0.28"), "Sunlight that charges the car"), (lambda x, y: g.rect(x, y - 4, 16, 8, "ink"), "Where it comes from, runs and ends")])
    g.mono(500, 524, "12,000 KWH IN ONE YEAR, THE SAME TOTAL IN EVERY COLUMN. SAMPLE DATA", size=8)


# ---------------------------------------------------------------- heatmap: covers served
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
COVERS = [("Breakfast", (18, 22, 24, 21, 30, 46)), ("Lunch", (34, 38, 41, 44, 52, 48)), ("Afternoon", (9, 11, 10, 14, 19, 31)), ("Dinner", (26, 29, 36, 48, 62, 66)), ("Late kitchen", (0, 0, 4, 8, 97, 28))]


def heatmap(g):
    top = max(v for _, vs in COVERS for v in vs if v != 97)
    for j, day in enumerate(DAYS):
        g.mono(218 + j * 120, 52, day, d=dict(col=day))
    for i, (row, vs) in enumerate(COVERS):
        y = 64 + i * 60
        g.mono(148, y + 32, row, anchor="end", d={"row-label": row})
        for j, v in enumerate(vs):
            x, hot, tone = 160 + j * 120, v == 97, round(max(0.07, v / top * 0.65), 2)
            g.rect(x, y, 116, 56, "paper")
            g.rect(x, y, 116, 56, "accent" if hot else f"ink@{tone}", "accent" if hot else None, 1.2, d=dict(row=row, col=DAYS[j], value=v, focal="true" if hot else None))
            g.mono(x + 58, y + 32, v, "paper" if hot or tone >= 0.40 else "ink", size=8, weight=600 if hot else 400)
    g.line(40, 384, 960, 384, "ink@0.12", 0.8)
    g.eyebrow(40, 408, "Legend")
    g.mono(148, 408, "LOW 0", size=8, anchor="end")
    for i, a in enumerate((0.07, 0.20, 0.35, 0.50, 0.65)):
        g.rect(160 + i * 24, 400, 24, 10, f"ink@{a}")
    g.mono(288, 408, f"HIGH {top}", size=8, anchor="start")
    g.rect(384, 399, 24, 12, "accent", "accent")
    g.text(416, 408, "Friday late: 97 covers and one cook. It is left out of the ramp.", 10, fill="muted")
    g.source(436, "COVERS SERVED, AVERAGE OF EIGHT WEEKS. SAMPLE DATA")


# ---------------------------------------------------------------- waterfall: KB on the wire
PAGE = [("total", "Before", 3200), ("delta", "Images", -1120), ("delta", "Scripts", -640), ("delta", "Fonts", -210), ("delta", "New map", 180), ("total", "After", 1410)]


def waterfall(g):
    y = lambda v: round(BASE - v * 0.1)
    ruled(g, range(0, 3501, 500), y)
    run = 0
    for i, (role, name, v) in enumerate(PAGE):
        x, was = 112 + i * 144, run
        run = v if role == "total" else run + v
        top, low = (run, 0) if role == "total" else (max(run, was), min(run, was))
        hot, down = name == "Images", v < 0
        fill, stroke = ("accent@0.12", "accent") if hot else ("ink@0.08", "ink") if role == "total" else ("paper", "muted") if down else ("muted@0.15", "muted")
        g.rect(x, y(top), 96, y(low) - y(top), "paper")
        g.rect(x, y(top), 96, y(low) - y(top), fill, stroke, d=dict(role=role, value=f"{v:+d}" if role == "delta" else v, name=name))
        label = v if role == "total" else f"{'−' if down else '+'}{abs(v)}"
        g.mono(x + 48, y(low) + 12 if down else y(top) - 8, label, "ink" if hot else "muted", size=8, weight=600 if hot else 400)
        g.name(x + 48, 440, name, size=11)
        if i < len(PAGE) - 1:
            g.line(x + 96, y(run), x + 144, y(run), g.dim("ink@0.55", "ink@0.40"), 1, d=dict(carry=run))
    g.legend(464, [(g.sw_box("ink@0.08", "ink"), "Page weight"), (g.sw_box("accent@0.12", "accent"), "The biggest saving"), (g.sw_box("paper", "muted"), "Removed"), (g.sw_box("muted@0.15", "muted"), "Added")])
    g.source(508, "KILOBYTES SENT FOR THE HOME PAGE, FIRST VISIT. SAMPLE DATA")


# ---------------------------------------------------------------- radar
CRITERIA = ("Range", "Comfort", "Price", "Repairs", "Weight")
BIKES = [("Cargo", "series-1", (6, 7, 2, 5, 2)), ("Folding", "series-3", (4, 4, 6, 6, 9)), ("City", "accent", (7, 8, 7, 9, 6))]


def radar(g):
    cx, cy, R = 500, 232, 160
    at = lambda i, v: (round(cx + R * v / 10 * math.cos(math.radians(72 * i - 90))), round(cy + R * v / 10 * math.sin(math.radians(72 * i - 90))))
    for ring in (2, 4, 6, 8, 10):
        g.poly([at(i, ring) for i in range(5)], stroke="ink@0.20" if ring == 10 else "ink@0.10", sw=0.8)
    for i, name in enumerate(CRITERIA):
        x, y = at(i, 10)
        g.line(cx, cy, x, y, "ink@0.20", 0.8)
        tx, ty = at(i, 11.2)
        g.name(tx, ty + (0 if i == 0 else 8), name, anchor="middle" if i == 0 else "start" if i < 3 else "end", size=11)
    for name, tone, vs in BIKES:
        g.poly([at(i, v) for i, v in enumerate(vs)], f"{tone}@{g.dim(0.18, 0.22)}", tone, 1.8 if tone == "accent" else 1.5)
        if tone == "accent":
            for i, v in enumerate(vs):
                g.circle(*at(i, v), 4, tone)
    for ring in (2, 4, 6, 8, 10):
        g.mono(cx - 6, cy - R * ring / 10 + 3, ring, size=8, anchor="end")
    g.note(700, 112, "beaten only on weight,")
    g.note(700, 130, "6 against 9")
    g.legend(424, [(lambda x, y, t=t: g.rect(x, y - 4, 16, 8, f"{t}@0.18", t), f"{n} bike") for n, t, _ in reversed(BIKES)])
    g.source(468, "SCORES 0 TO 10, HIGHER IS BETTER: A HIGH PRICE SCORE IS A LOW PRICE. SAMPLE DATA")


# ---------------------------------------------------------------- polar
FERRY = [("00–03", 4), ("03–06", 11), ("06–09", 88), ("09–12", 52), ("12–15", 47), ("15–18", 100), ("18–21", 64), ("21–24", 22)]


def polar(g):
    cx, cy, R = 500, 230, 160
    at = lambda i, r: (cx + r * math.cos(math.radians(45 * i - 90)), cy + r * math.sin(math.radians(45 * i - 90)))
    g.svg = {"polar-chart": "", "polar-cx": cx, "polar-cy": cy, "polar-radius": R, "polar-min": 0, "polar-max": 100, "polar-start-angle": -90,
             "polar-clockwise": "true", "polar-radius-encoding": "linear", "polar-inner-radius": 0}
    for k in range(1, 6):
        g.circle(cx, cy, R * k / 5, "none", "ink@0.10", 0.8, d={"polar-ring": ""})
    for i in range(8):
        x, y = at(i, R)
        g.raw(f'<line data-polar-spoke="" data-polar-index="{i}" x1="{cx}" y1="{cy}" x2="{x:.2f}" y2="{y:.2f}" stroke="{g.c("ink@0.16")}" stroke-width="0.8"/>')
    for k in range(6):
        g.mono(cx + 6, cy - R * k / 5 + 3, k * 20, size=8, anchor="start")
    for i, (name, v) in sorted(enumerate(FERRY), key=lambda c: c[1][1] == 100):
        hot, (x, y) = v == 100, at(i, R * v / 100)
        tone, side = "accent" if hot else "muted", "middle" if i in (0, 4) else "start" if i < 4 else "end"
        g.raw(f'<g data-polar-category="{name}" data-polar-index="{i}" data-polar-value="{v}"' + (' data-polar-focal="true">' if hot else ">"))
        g.raw(f'<line data-polar-ray="" x1="{cx}" y1="{cy}" x2="{x:.2f}" y2="{y:.2f}" stroke="{g.c(tone)}" stroke-width="{2.4 if hot else 2}"/>')
        g.raw(f'<circle data-polar-marker="" cx="{x:.2f}" cy="{y:.2f}" r="{5 if hot else 4}" fill="{g.c("paper")}" stroke="{g.c(tone)}" stroke-width="1.2"/>')
        tx, ty = at(i, R + 28)
        g.name(tx, round(ty) - (6 if i == 0 else 0), name, anchor=side, size=11)
        g.mono(tx, round(ty) + (6 if i == 0 else 13), v, "accent" if hot else "muted", side, 8, 600 if hot else 400, d={"polar-value-label": ""})
        g.raw("</g>")
    g.line(40, 452, 960, 452, "ink@0.12", 0.8, d={"polar-rule": ""})
    g.caption(500, 476, "Each line is as long as the passengers in that window, as % of the busiest one")
    g.mono(500, 496, "CLOCKWISE FROM MIDNIGHT, WEEKDAYS. SAMPLE DATA", size=8)


# ---------------------------------------------------------------- quadrant: effort, effect (0 to 10)
FIXES = [("Seal the draughts", 1.6, 7.6), ("Insulate the loft", 3.0, 8.8), ("Curtains", 2.4, 3.6), ("Smart plugs", 1.2, 1.7), ("Heat pump", 8.6, 9.2), ("New windows", 8.0, 6.6), ("Outside walls", 9.3, 7.9), ("Repaint radiators", 5.9, 0.9)]


def quadrant(g):
    X, y = lambda v: 140 + v * 72, lambda v: 416 - v * 37.6
    g.rect(140, 40, 360, 188, "accent@0.03")
    g.line(140, 228, 860, 228, "ink", 1)
    g.line(500, 40, 500, 416, "ink", 1)
    for s, x, yy, a in (("← LITTLE WORK", 140, 244, "start"), ("A LOT OF WORK →", 860, 244, "end"), ("↑ WARMER HOUSE", 508, 36, "start"), ("↓ HARDLY WARMER", 508, 428, "start")):
        g.mono(x, yy, s, size=8, anchor=a, weight=500)
    for s, x, yy, a in (("This weekend", 140, 32, "start"), ("Save up for it", 860, 32, "end"), ("If you are bored", 140, 428, "start"), ("Skip", 860, 428, "end")):
        g.note(x, yy, s, "accent" if s == "This weekend" else "muted", a)
    for name, e, w in FIXES:
        hot = name == "Seal the draughts"
        left = e > 7.5
        g.circle(X(e), y(w), 6 if hot else 4, "accent" if hot else "ink")
        g.text(X(e) + (-12 if left else 12), y(w) + 4, name, 13 if hot else 12, weight=600 if hot else 400, anchor="end" if left else "start")
    g.legend(448, [(lambda x, y: g.circle(x + 12, y, 6, "accent"), "Start here: one roll of tape, one afternoon"), (lambda x, y: g.circle(x + 12, y, 4, "ink"), "Placed by judgement, not measured")])


# ---------------------------------------------------------------- quadrant, scenario form
FUTURES = [((160, 72), "01 · OWNED / DENSE", "Garage city", ("Private cars, narrow streets.", "Parking decides what gets built."), False), ((540, 72), "02 · SHARED / DENSE", "Street as a room", ("Trams, bikes and a few vans.", "Parking lanes turn into trees."), True),
           ((160, 336), "03 · OWNED / SPREAD", "Long driveway", ("Everyone drives, further each year.", "Buses stop running after eight."), False), ((540, 336), "04 · SHARED / SPREAD", "Call a ride", ("Vans on demand between villages.", "Cheap by day, scarce at night."), False)]


def scenarios(g):
    for skew, x1, y1, x2, y2 in ((0, 500, 300, 120, 300), (0, 500, 300, 880, 300), (0, 500, 300, 500, 40), (0, 500, 300, 500, 560)):
        g.wire([(x1, y1), (x2, y2)], "ink", sw=1.2)
    for s, x, y, a in (("OWNED", 108, 303, "end"), ("SHARED", 892, 303, "start"), ("DENSE", 500, 28, "middle"), ("SPREAD", 500, 580, "middle")):
        g.text(x, y, s, 9, "'Paper Mono', monospace", 500, "muted", a, "0.18em")
    for (x, y), tag, name, lines, hot in FUTURES:
        g.rect(x, y, 300, 192, "accent@0.08" if hot else "ink@0.04", "accent" if hot else "muted@0.28", 1.2 if hot else 1, 4)
        g.mono(x + 20, y + 32, tag, "accent" if hot else "muted", "start", 8, 500)
        g.text(x + 20, y + 92, name, 16, weight=600)
        for i, s in enumerate(lines):
            g.text(x + 20, y + 120 + i * 18, s, 11, fill="muted")
    g.legend(604, [(g.sw_box("accent@0.08", "accent"), "The future we plan for"), (g.sw_box("ink@0.04", "muted@0.28"), "One that could still happen")])


# ---------------------------------------------------------------- venn
def venn(g):
    sets = ((432, 172, "ink"), (568, 172, "muted"), (500, 292, "soft"))
    clips = "".join(f'<clipPath id="{g.slug}-c{i}"><circle cx="{x}" cy="{y}" r="132"/></clipPath>' for i, (x, y, _) in enumerate(sets[:2]))
    g.raw(clips)
    for x, y, tone in sets:
        g.circle(x, y, 132, f"{tone}@0.05", tone)
    g.raw(f'<g clip-path="url(#{g.slug}-c0)"><g clip-path="url(#{g.slug}-c1)"><circle cx="500" cy="292" r="132" fill="{g.c("accent")}"/></g></g>')
    for x, y, a, name, sub in ((284, 120, "end", "True", "a curator would sign it"), (716, 120, "start", "Asked for", "visitors really wonder about it"), (500, 448, "middle", "Short", "read standing up, in twelve seconds")):
        g.text(x, y, name, 14, weight=600, anchor=a)
        g.mono(x, y + 16, sub, anchor=a)
    g.name(500, 212, "The label", "paper", size=13)
    g.mono(500, 228, "on the wall", "paper")
    for x, y, s in ((500, 124, "the catalogue"), (422, 262, "the plaque"), (578, 262, "the rumour")):
        g.caption(x, y, s)
    g.legend(480, [(g.sw_box("accent"), "All three at once"), (g.sw_box("ink@0.05", "ink"), "One condition; circle size means nothing")])


# ---------------------------------------------------------------- pyramid, as a funnel
SEEDS = [("Sown", 400, "in trays, March"), ("Sprouted", 332, "by the kitchen window"), ("Planted out", 280, "after the last frost"), ("Survived the slugs", 148, "one wet week in May"), ("Harvested", 124, "jars of beans")]


def funnel(g):
    y, tall = 40, 72
    for i, (name, n, sub) in enumerate(SEEDS):
        a = n * 1.5
        b = SEEDS[i + 1][1] * 1.5 if i + 1 < len(SEEDS) else a
        hot = name == "Survived the slugs"
        if i:
            g.poly([(500 - a / 2, y), (500 + a / 2, y), (500 + b / 2, y + tall - 4), (500 - b / 2, y + tall - 4)], "accent@0.12" if hot else "ink@0.05", "accent" if hot else "ink@0.25")
        else:
            g.poly([(500 - a / 2, y), (500 + a / 2, y), (500 + b / 2, y + tall - 4), (500 - b / 2, y + tall - 4)], "ink@0.09", "ink@0.25")
        g.name(500, y + 32, name, "accent" if hot else "ink", size=13)
        g.mono(500, y + 48, sub)
        g.numeral(888, y + 40, n, "accent" if hot else "ink", "end")
        if i:
            g.mono(904, y + 38, f"−{round(100 * (1 - n / SEEDS[i - 1][1]))}%", "accent" if hot else "muted", "start")
        g.line(500 + a / 2 + 12, y + 0.5, 960, y + 0.5, "ink@0.12", 0.8)
        y += tall
    g.legend(424, [(g.sw_box("accent@0.12", "accent"), "Where most beans were lost"), (g.sw_box("ink@0.05", "ink@0.25"), "Top edge is as wide as the count, at 1.5 px a seed")])


SPECS = [
    Spec("bar", "Bar chart", "Monday answers for the weekend", "Bar chart of support tickets opened per weekday: 142 on Monday, falling to 83 on Friday, then 41 on Saturday and 36 on Sunday.", 520, bar,
         "Two people cover each weekday. On Monday they start 60 tickets behind Friday's pace.",
         [("Monday", "accent", "142 tickets", "71% more than Friday. Part of it was written on Sunday evening and only counted when the desk opened."),
          ("Weekend", "ink", "77 in two days", ["Saturday 41", "Sunday 36"]), ("Try", "muted", "Move one shift", "A third person on Monday morning costs a quiet Friday afternoon.")], "Sample data, twelve weeks"),
    Spec("line", "Line chart", "Pair review cut Mobile's wait to nine hours", "Line chart over ten weeks: the wait for a first review falls from 31 to 9 hours for Mobile after pair review starts in week 4, while Payments and Platform stay level.", 520, line,
         "Three teams, one change. Only the team that changed how it reviews moved.",
         [("Mobile", "accent", "31 h to 9 h", "The drop starts the week pair review does and has not bounced back."), ("The others", "ink", "No change", ["Payments stays near 14 h", "Platform stays near 21 h"]),
          ("Careful", "muted", "Ten weeks only", "Ask again after the next release, when the queue is long.")], "Sample data, ten weeks"),
    Spec("scatter", "Scatter plot", "One suite is slow for its size", "Scatter plot of 16 repositories: run time grows with the number of tests, except for ledger, which takes 16.4 minutes for 1,000 tests.", 524, scatter,
         "More tests take longer, as expected. The ledger suite takes three times as long as suites of its size.",
         [("Outlier", "accent", "ledger, 16.4 min", "It starts a database for every test file. Its neighbours share one."), ("Pattern", "ink", "About 30 s per 100 tests", "The line is drawn by eye, not fitted."),
          ("Largest", "muted", "storefront is fine", "3,000 tests in 14.8 minutes is what the trend predicts.")], "Sample data, one week"),
    Spec("bubble", "Bubble chart", "Lakeside is late, and it is big", "Bubble chart of nine depots by distance, share of late parcels and volume. Lakeside is 285 km out, 6.8% late and handles 96,000 parcels a week.", 528, bubble,
         "Distance explains some of the delay. It does not explain Lakeside.",
         [("Fix first", "accent", "Lakeside", "About 6,500 late parcels a week, more than the next three depots together."), ("Far and fine", "ink", "Border, 400 km", "3.6% late: distance alone is not the reason."),
          ("Small", "muted", "Pass, 9,000 a week", "4.4% late, but few people notice.")], "Sample data, one week"),
    Spec("beeswarm", "Beeswarm", "Cold starts come in two kinds", "Beeswarm of 84 cold starts: 75 are ready between 0.6 and 2.3 seconds and nine wait 3.4 to 3.8 seconds.", 528, beeswarm,
         "An average of 1.4 seconds would hide the group on the right.",
         [("Main group", "ink", "75 starts, 0.6 to 2.3 s", "Most settle around one second."), ("Second group", "accent", "Nine starts, 3.4 to 3.8 s", "All of them load the PDF engine before they answer."),
          ("Next step", "muted", "Load it later", "The other 75 never needed the engine.")], "Sample data, one day"),
    Spec("ridgeline", "Ridgeline", "Driving is two habits, not one", "Ridgeline of door-to-door time for five ways to travel. Four have one peak; car trips have two, near 15 and 40 minutes.", 508, ridgeline,
         "Four ways to travel have one usual length. The car has two.",
         [("The car", "accent", "15 and 40 minutes", "Short trips to school and long ones to work share a name and little else."), ("Shortest", "ink", "Walking", "Nearly all walks end within 25 minutes."),
          ("Read it as", "muted", "Shape, not volume", "Each ridge adds up to its own 100%.")], "Sample data, one survey"),
    Spec("streamgraph", "Streamgraph", "The house runs on sun from May to August", "Streamgraph of a house's monthly energy by source. Grid power fills winter, solar swells to 182 kWh in July, and the wood stove stops from May to August.", 520, streamgraph,
         "The total falls by more than a third in summer, and the mix turns over.",
         [("Solar", "accent", "1,178 kWh", "Peaks at 182 kWh in July, eleven times December."), ("Grid", "ink", "1,970 kWh", "59% of it between November and February."),
          ("Stove", "muted", "Four empty months", "The layer pinches to nothing, and that is data too.")], "Sample data, one house"),
    Spec("slopegraph", "Slopegraph", "Chat took the tickets that email lost", "Slopegraph of weekly tickets by channel in 2024 and 2026. Chat rises from 155 to 398 while email falls from 412 to 186.", 520, slopegraph,
         "Two readings, two years apart. The total moved less than the mix did.",
         [("Up", "accent", "Chat, 155 to 398", "More than email and phone together, which add up to 328."), ("Down", "ink", "Email, 412 to 186", "Less than half of what it was."),
          ("Still there", "muted", "The front desk", "64 people a week still walk in.")], "Sample data, weekly averages"),
    Spec("bump", "Bump chart", "Cold brew stayed on top after summer", "Bump chart of six drinks ranked by cups sold over four seasons. Cold brew climbs from fifth in winter to first in summer and stays first in autumn.", 500, bump,
         "A summer drink should fall back in autumn. This one did not.",
         [("Climber", "accent", "Cold brew, 5 to 1", "Most of the climb came in one season."), ("Falling", "ink", "Filter, 2 to 5", "One place lost every season."),
          ("Not shown", "muted", "How many cups", "Ranks hide size: first and second may be close.")], "Sample data, one café"),
    Spec("marimekko", "Marimekko", "The labs are already in the Old Mill", "Marimekko of 10,000 square metres in three buildings by use. Labs fill 64% of the Old Mill and 1,984 square metres in all.", 520, marimekko,
         "The new lab needs power, drains and neighbours who mind the smell less. One building has all three.",
         [("Old Mill", "accent", "64% labs", "1,984 m², more lab space than both other buildings together."), ("Riverside", "ink", "Half of everything", "5,200 m², mostly offices."),
          ("Room to move", "muted", "Storage", "1,786 m² across the three buildings.")], "Sample data, one campus"),
    Spec("treemap", "Treemap", "What fills a phone", "Treemap of 98 GB on a phone: photos and video 38 GB, apps 21, messages 13, music 10, system 8, podcasts 5, other 3.", 520, treemap,
         "Nobody wants to delete photos. The third largest cell is the easy one.",
         [("Easy win", "accent", "Messages, 13 GB", "Most of it is video that was already saved to Photos."), ("Largest", "ink", "Photos, 38 GB", "Moving the originals to a drive would free more, and takes an evening."),
          ("Leave alone", "muted", "System, 8 GB", "It grows back.")], "Sample data, one phone"),
    Spec("sankey", "Sankey", "Where a house's electricity ends up", "Sankey of 12,000 kWh a year: 7,600 from the grid and 4,400 from the roof run a heat pump, a car and everything else; 2,000 are lost as heat.", 540, sankey,
         "The roof gives more than a third. Some of it ends up as kilometres.",
         [("Sun to road", "accent", "1,200 kWh", "A third of the car's charge, because it is parked at home around noon."), ("Biggest use", "ink", "The heat pump", "5,200 kWh in, and most of it comes back as warm rooms."),
          ("Lost", "muted", "2,000 kWh", "Chargers, standby and warm water pipes.")], "Sample data, one year"),
    Spec("heatmap", "Heatmap", "Friday night needs a second cook", "Heatmap of covers served by meal and weekday. Late kitchen on Friday reaches 97; no other cell passes 66.", 448, heatmap,
         "Five meals, six days, thirty shifts. One of them is out of line.",
         [("Friday late", "accent", "97 covers", "The concert hall next door lets out at ten."), ("Usual peak", "ink", "Dinner, Saturday", "66 covers, with three cooks."),
          ("Quiet", "muted", "Late, early in the week", "Nothing on Monday or Tuesday: close the kitchen at nine.")], "Sample data, eight weeks"),
    Spec("waterfall", "Waterfall", "How the home page lost half its weight", "Waterfall from 3,200 KB to 1,410 KB: images save 1,120, scripts 640 and fonts 210, while a new map adds 180.", 520, waterfall,
         "Three cuts and one addition. The first cut did most of the work.",
         [("Images", "accent", "−1,120 KB", "The hero photograph was four times wider than any screen."), ("Scripts", "ink", "−640 KB", "Two date libraries became none."),
          ("Added", "muted", "+180 KB for the map", "It loads only when someone scrolls to it.")], "Sample data, first visit"),
    Spec("radar", "Radar", "The city bike has no weak side", "Radar of three bikes on five criteria. The city bike scores 6 to 9 everywhere; the folding bike wins on weight only and the cargo bike on nothing.", 480, radar,
         "The other two trade something away. This one gives up a little weight and nothing else.",
         [("City", "accent", "6 to 9 on everything", "Any shop can repair it, and that decided it."), ("Folding", "ink", "9 for weight", "Four for comfort. Good for a train and a short ride."),
          ("Cargo", "muted", "2 for price and weight", "Right for a family, wrong for a third floor.")], "Sample scores"),
    Spec("polar", "Polar chart", "The ferry is full twice a day", "Polar chart of ferry passengers in eight three-hour windows, clockwise from midnight. The peak is 15 to 18 at 100%, the morning reaches 88%, and scale runs 0 to 100.", 508, polar,
         "A second boat for six hours would do more than a larger boat all day.",
         [("Evening", "accent", "15–18, the peak", "Everyone goes home at once."), ("Morning", "ink", "06–09, 88%", "Spread over three sailings, so it feels calmer."),
          ("Night", "muted", "4% and 11%", "Two sailings, mostly bakers.")], "Sample data, weekdays"),
    Spec("quadrant", "Quadrant", "Warming an old house, in order", "Quadrant of eight home improvements by work and effect. Sealing draughts takes little work and helps a lot.", 492, quadrant,
         "The expensive fixes work. One cheap fix works nearly as well.",
         [("This weekend", "accent", "Seal the draughts", "Tape, brushes and one afternoon."), ("Save up", "ink", "Three big ones", ["Heat pump", "Outside walls", "New windows"]),
          ("Skip", "muted", "Repaint radiators", "A day of work for a nicer colour.")], "Placed by judgement"),
    Spec("venn", "Venn", "What earns a place on the wall", "Venn diagram of true, asked for and short; a museum label sits where all three meet.", 524, venn,
         "Two out of three is easy, and it is a different text each time.",
         [("All three", "accent", "The label", "Forty words that answer the question people came in with."), ("Two of three", "ink", "Still useful, elsewhere", ["True and asked for: the catalogue", "True and short: the plaque"]),
          ("Watch out", "muted", "Short and asked for", "Without the third circle it is a rumour.")], "An example"),
    Spec("pyramid", "Funnel", "From seed to jar: 400 beans, 124 left", "Funnel of 400 seeds sown, 332 sprouted, 280 planted out, 148 survived the slugs and 124 harvested.", 468, funnel,
         "Germination was fine. One wet week took almost half.",
         [("The loss", "accent", "Slugs took 132", "Almost as many as the other three steps together, 144."), ("Fine", "ink", "83% sprouted", "What the packet promised."),
          ("Next year", "muted", "Plant out later", "Bigger plants in June against small ones in May.")], "Sample data, one garden"),
]
ONCE = [Spec("quadrant-consultant", "Scenario matrix", "How a city could move in 2040", "Four scenarios from two questions: are vehicles owned or shared, and is the city dense or spread out. The planned future is shared and dense.", 640, scenarios)]
