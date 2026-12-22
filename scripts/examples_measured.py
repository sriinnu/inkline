"""Declared data and drawings for the to-scale types: trace, flame, distribution, fan chart, value stream."""

from __future__ import annotations

from axonometry import f
from figkit import Spec


# ---------------------------------------------------------------- trace waterfall
# id, parent, name, kind, start, duration, critical, status
SPANS = [
    ("run", "", "agent.run", "AGENT", 0, 48, False, "ok"),
    ("plan", "run", "plan the fix", "MODEL", 0, 6, True, "ok"),
    ("grep", "run", "search repo", "TOOL", 6, 3, True, "ok"),
    ("read", "run", "read 4 files", "TOOL", 6, 2, False, "ok"),
    ("patch", "run", "write patch", "MODEL", 9, 11, True, "ok"),
    ("test1", "run", "run tests", "TOOL", 20, 14, True, "error"),
    ("fix", "run", "revise patch", "MODEL", 34, 5, True, "ok"),
    ("test2", "run", "run tests, retry", "TOOL", 39, 8, True, "ok"),
    ("reply", "run", "write summary", "MODEL", 47, 1, True, "ok"),
]


def trace(g):
    x0, k, y0, row = 256, 14, 72, 36
    g.raw(f'<g data-trace="agent-run" data-x0="{x0}" data-scale="{k}" data-unit="s" data-total="48" data-critical-total="48">')
    for t in range(0, 49, 8):
        x = x0 + t * k
        g.line(x, 56, x, y0 + row * len(SPANS), "ink@0.10", 0.8)
        g.mono(x, 48, f"{t} s")
    pos = {}
    for i, (sid, parent, name, kind, start, dur, crit, status) in enumerate(SPANS):
        y = y0 + i * row
        pos[sid] = y
        g.name(40 + (20 if parent else 0), y + 17, name, anchor="start")
        g.mono(232, y + 17, kind, "soft", "end", 8)
        focal = status == "error"
        fill, stroke = ("none", "ink@0.40") if not parent else ("accent@0.12", "accent") if focal else ("muted@0.28", "ink") if crit else ("ink@0.04", "ink@0.40")
        x, w = x0 + start * k, dur * k
        g.rect(x, y + 3, w, 20, fill, stroke, 1.2 if focal else 1, 2,
               d=dict(span=sid, parent=parent or None, start=start, dur=dur, critical="true" if crit else None, status=status))
        txt = f"{dur} s" + (" · failed" if focal else "")
        if w > 60:
            g.mono(x + 8, y + 16, txt, "accent" if focal else "ink", "start")
        elif crit and x + w + 40 < 960:
            g.mono(x + w + 8, y + 16, txt, "muted", "start")
        else:
            g.mono(x - 8, y + 16, txt, "muted", "end")
    # tree rail
    last = pos["reply"] + 13
    g.path(f"M 46 {pos['run'] + 24} L 46 {last} L 54 {last}", stroke="ink@0.30")
    # critical path handoffs
    crit = [s for s in SPANS if s[6]]
    for a, b in zip(crit, crit[1:]):
        x = x0 + b[4] * k
        g.line(x, pos[a[0]] + 23, x, pos[b[0]] + 3, "ink", 1.2, "2,3")
    g.raw("</g>")
    g.legend(420, [(g.sw_box("muted@0.28", "ink"), "On the critical path (48 s)"), (g.sw_box("ink@0.04", "ink@0.40"), "Overlapped, free"), (g.sw_box("none", "ink@0.40"), "Whole run"),
                   (g.sw_box("accent@0.12", "accent"), "Failed, then retried"), (g.sw_line("ink", "2,3"), "Hands over to")])


# ---------------------------------------------------------------- flame (icicle)
# (id, name, value, focal, children)
FLAME = ("ci", "ci build", 600, False, [
    ("install", "install", 120, False, [("download", "download", 80, False, []), ("link", "link", 40, False, [])]),
    ("compile", "compile", 300, False, [
        ("types", "type check", 180, False, [("infer", "infer generics", 130, True, [])]),
        ("bundle", "bundle", 100, False, [("minify", "minify", 60, False, [])])]),
    ("test", "test", 160, False, [("e2e", "browser tests", 100, False, []), ("unit", "unit tests", 60, False, [])]),
])


def flame(g):
    x0, k, y0, row = 48, 1.5, 56, 64
    g.raw(f'<g data-flame="ci-build" data-scale="{k}" data-unit="s" data-row="{row}" data-total="600">')

    def walk(node, x, depth, parent):
        nid, name, value, focal, kids = node
        w, y = value * k, y0 + depth * row
        fill = "accent@0.14" if focal else f"ink@{(0.16, 0.11, 0.07, 0.04)[depth]}"
        g.rect(x, y, w, row - 4, fill, "accent" if focal else "ink@0.40", 1.2 if focal else 0.8, 2,
               d=dict(frame=nid, parent=parent or None, value=value, depth=depth, focal="true" if focal else None))
        g.name(x + 8, y + 24, name, "accent" if focal else "ink", "start")
        g.mono(x + 8, y + 42, f"{value} s · {round(value / 6)}%" if w > 92 else f"{value} s", "accent" if focal else "muted", "start")
        cx = x
        for kid in kids:
            walk(kid, cx, depth + 1, nid)
            cx += kid[2] * k

    walk(FLAME, x0, 0, "")
    g.raw("</g>")
    g.mono(500, 336, "width = seconds of wall time · an empty space under a frame is time spent in the frame itself", size=10)
    g.legend(364, [(g.sw_box("ink@0.11", "ink@0.40"), "Step, as wide as its time"), (g.sw_box("accent@0.14", "accent"), "Widest step with no steps inside it")])


# ---------------------------------------------------------------- distribution
COUNTS = [40, 180, 260, 200, 120, 70, 40, 25, 20, 20, 15, 10]
BIN = 100


def quantile(q):
    need, cum = q * sum(COUNTS), 0
    for i, n in enumerate(COUNTS):
        if cum + n >= need:
            return (i + (need - cum) / n) * BIN
        cum += n
    raise ValueError(q)


MEAN = sum((i + 0.5) * BIN * n for i, n in enumerate(COUNTS)) / sum(COUNTS)


def distribution(g):
    x0, k, base, ky = 80, 0.7, 320, 0.92
    X = lambda v: x0 + v * k
    q = {p: quantile(p / 100) for p in (5, 25, 50, 75, 95)}
    g.raw(f'<g data-distribution="response-time" data-x0="{x0}" data-scale="{k}" data-unit="ms" data-n="{sum(COUNTS)}" data-baseline="{base}" data-count-scale="{ky}">')
    for n in (100, 200):
        g.line(x0, base - n * ky, X(1200), base - n * ky, "ink@0.10", 0.8)
        g.mono(x0 - 8, base - n * ky + 3, n, anchor="end")
    g.eyebrow(40, 48, "Requests per 100 ms, percentiles interpolated inside the bins")
    for i, n in enumerate(COUNTS):
        g.rect(X(i * BIN), base - n * ky, BIN * k, n * ky, "muted@0.28", "paper", 1, d=dict(bin=i, lo=i * BIN, hi=(i + 1) * BIN, count=n))
        g.mono(X(i * BIN) + 6, base - n * ky - 6, n, anchor="start", size=9)
    g.line(x0, base, X(1200), base, "ink", 1)
    y, h = 356, 32
    g.line(X(q[5]), y + h / 2, X(q[25]), y + h / 2, "ink", 1.2)
    g.line(X(q[75]), y + h / 2, X(q[95]), y + h / 2, "ink", 1.2)
    g.rect(X(q[25]), y, (q[75] - q[25]) * k, h, "base", "ink", 1.2, d=dict(box="iqr", lo=f(q[25]), hi=f(q[75])))
    for p in (5, 50, 95):
        g.line(X(q[p]), y + (0 if p == 50 else 6), X(q[p]), y + h - (0 if p == 50 else 6), "accent" if p == 95 else "ink", 2 if p != 5 else 1.2,
               d=dict(quantile=p, value=f(q[p])))
    for p in (5, 50, 95):
        g.mono(X(q[p]), y + h + 16, f"p{p} {round(q[p])}", "accent" if p == 95 else "ink", size=10, weight=500)
    g.line(X(q[95]), 208, X(q[95]), y, "accent", 1, "4,3")
    g.name(X(q[95]), 172, "1 request in 20 is slower", "accent")
    g.mono(X(q[95]), 192, f"p95 = {round(q[95])} ms", "accent", size=10)
    g.line(X(MEAN), 64, X(MEAN), base, "ink", 1, "2,3", d=dict(mean=f(MEAN)))
    g.mono(X(MEAN) + 8, 72, f"mean {MEAN + 0.01:.0f} ms", "ink", "start", 10)
    for v in range(0, 1201, 200):
        g.line(X(v), 428, X(v), 434, "ink", 1)
        g.mono(X(v), 448, v)
    g.line(x0, 428, X(1200), 428, "ink", 1)
    g.mono(X(1200) + 12, 432, "ms", anchor="start")
    g.raw("</g>")
    g.legend(472, [(g.sw_box("muted@0.28"), "Requests in the interval"), (g.sw_box("base", "ink"), "Middle half, p25 to p75"),
                   (g.sw_line("ink"), "Whiskers, p5 to p95"), (g.sw_line("ink", "2,3"), "Mean")])


# ---------------------------------------------------------------- fan chart (futures cone)
PAST = [("Jul", 40), ("Aug", 44), ("Sep", 47), ("Oct", 53), ("Nov", 58), ("Dec", 62)]
# month, p10, p25, median, p75, p90
FUTURE = [("Jan", 60, 63, 66, 69, 72), ("Feb", 58, 64, 70, 76, 82), ("Mar", 56, 65, 74, 83, 92),
          ("Apr", 54, 66, 78, 90, 103), ("May", 51, 67, 82, 97, 114), ("Jun", 48, 68, 86, 104, 126)]
BUDGET = 100


def fan(g):
    x0, dx, base, ky = 88, 68, 384, 2.4
    X = lambda i: x0 + i * dx
    Y = lambda v: base - v * ky
    n = len(PAST) - 1
    g.raw(f'<g data-fan="gpu-spend" data-x0="{x0}" data-step="{dx}" data-baseline="{base}" data-scale="{ky}" data-unit="k€" data-now="{n}" data-limit="{BUDGET}">')
    for v in range(0, 141, 20):
        g.line(x0, Y(v), X(n + 6), Y(v), "ink@0.10", 0.8)
        g.mono(x0 - 12, Y(v) + 3, v, anchor="end")
    last = PAST[-1][1]
    for name, lo, hi, tone in (("p10-p90", 1, 5, "accent@0.16"), ("p25-p75", 2, 4, "accent@0.20")):
        up = [(X(n), Y(last))] + [(X(n + 1 + i), Y(r[hi])) for i, r in enumerate(FUTURE)]
        dn = [(X(n + 1 + i), Y(r[lo])) for i, r in enumerate(FUTURE)][::-1]
        g.poly(up + dn, tone, d=dict(band=name, lo=" ".join(str(r[lo]) for r in FUTURE), hi=" ".join(str(r[hi]) for r in FUTURE)))
    g.poly([(X(i), Y(v)) for i, (_, v) in enumerate(PAST)], stroke="ink", sw=2, close=False, d=dict(series="actual", values=" ".join(str(v) for _, v in PAST)))
    g.poly([(X(n), Y(last))] + [(X(n + 1 + i), Y(r[3])) for i, r in enumerate(FUTURE)], stroke="accent", sw=2, close=False,
           d=dict(series="median", values=" ".join(str(r[3]) for r in FUTURE)))
    g.line(x0, Y(BUDGET), X(n + 6), Y(BUDGET), "ink", 1.2, "6,4", d=dict(threshold=BUDGET))
    g.name(x0 + 8, Y(BUDGET) - 8, "Approved budget, 100", anchor="start")
    g.line(X(n), Y(140), X(n), base, "ink@0.40", 1, "2,3")
    g.mono(X(n), Y(140) - 8, "TODAY", "ink", size=9, weight=500)
    g.circle(X(n), Y(last), 4, "ink")
    for i, m in enumerate([p[0] for p in PAST] + [r[0] for r in FUTURE]):
        g.mono(X(i), base + 20, m, size=10)
    g.line(x0, base, X(n + 6), base, "ink", 1)
    for v, s, tone in ((126, "p90  126", "muted"), (104, "p75  104", "muted"), (86, "median  86", "accent"), (68, "p25  68", "muted"), (48, "p10  48", "muted")):
        g.mono(X(n + 6) + 12, Y(v) + 3, s, tone, "start", 10, 500 if tone == "accent" else 400)
    g.eyebrow(40, 32, "GPU spend, thousand euros a month")
    g.raw("</g>")
    g.legend(428, [(g.sw_line("ink", sw=2), "Actual"), (g.sw_line("accent", sw=2), "Median forecast"), (g.sw_box("accent@0.33"), "Half of outcomes land here"),
                   (g.sw_box("accent@0.16"), "8 in 10 land here"), (g.sw_line("ink", "6,4"), "Budget")])


# ---------------------------------------------------------------- value stream
STEPS = [("ticket", "Write", 2), ("build", "Build", 16), ("review", "Review", 1), ("test", "Test", 3), ("release", "Release", 2)]
WAITS = [(12, "tickets", 40), (5, "branches", 24), (3, "branches", 8), (9, "changes", 48)]  # between consecutive steps


def value_stream(g):
    """Drawn with threads: the heavy one is our feature, and its length is real hours."""
    k, x0, y = 6.25, 48, 172
    X = lambda t: x0 + t * k
    work, wait = sum(s[2] for s in STEPS), sum(q[2] for q in WAITS)
    longest = max(q[2] for q in WAITS)
    g.raw(f'<g data-value-stream="feature" data-unit="h" data-x0="{x0}" data-scale="{k}" data-work="{work}" data-wait="{wait}" data-lead="{work + wait}">')
    t = 0
    starts = []
    for i, (_, _, hours) in enumerate(STEPS):
        starts.append(t)
        t += hours
        if i == len(WAITS):
            break
        count, what, hours = WAITS[i]
        a, e, hot = X(t), X(t + hours), hours == longest
        bend = min(44, (e - a) / 2)
        for o in range(count):
            dy = (o + 1) // 2 * (1 if o % 2 else -1) * 10
            sx = a if o == 0 else a + 9
            curve = f"M {f(sx)} {y} L {f(e)} {y}" if o == 0 else f"M {f(sx)} {y + dy} L {f(e - bend)} {y + dy} C {f(e - bend * .45)} {y + dy} {f(e - bend * .45)} {y} {f(e)} {y}"
            g.path(curve, stroke="accent" if hot else "ink" if o == 0 else "muted", sw=2.4 if o == 0 else 1.15, d=dict(queue=i + 1, thread="other" if o else "own"))
            if o:
                g.dot(sx, y + dy, hot)
        g.numeral((a + e) / 2, 280, f"{hours} h", "accent" if hot else "ink", "middle", dict(rung="wait", value=hours, queued=count))
        g.caption((a + e) / 2, 300, f"{count} {what}", "accent" if hot else "muted")
        t += hours
    for i, ((sid, name, hours), start) in enumerate(zip(STEPS, starts)):
        a, e = X(start), X(start + hours)
        anchor, tx = ("start", a) if i == 0 else ("end", e) if i == len(STEPS) - 1 else ("middle", (a + e) / 2)
        g.line((a + e) / 2, 76, (a + e) / 2, y - 14, "ink@0.30", 0.8)
        g.rect(a, y - 9, e - a, 18, "ink", rx=2, d=dict(step=sid, value=hours))
        g.name(tx, 48, name, anchor=anchor, size=14)
        g.caption(tx, 66, f"{hours} h", anchor=anchor)
    g.line(x0, 332, X(t), 332, "ink@0.30", 0.8)
    for h in range(0, t + 1, 24):
        g.line(X(h), 332, X(h), 338, "ink@0.30", 0.8)
        g.mono(X(h), 352, f"{h} h" if h == t else h, anchor="start" if h == 0 else "end" if h == t else "middle", size=10)
    g.name(500, 388, f"{work} h of work inside a {work + wait} h lead time: {round(100 * work / (work + wait))}% of the time, somebody is working on it", size=14, d=dict(role="summary"))
    g.raw("</g>")
    g.legend(412, [(g.sw_box("ink"), "Work"), (g.sw_thread(heavy=True), "Our feature, waiting"), (g.sw_thread(), "Another item in the same queue"), (g.sw_thread(hot=True, heavy=True), "Longest wait, for Friday's release")])


SPECS = [
    Spec("trace", "Trace waterfall", "Where 48 seconds of an agent run go", "An agent run of 48 seconds: planning, a repository search and reading files in parallel, a patch, a failed 14-second test run, a revision and an 8-second retry that passes.",
         476, trace, "Every bar starts when the call starts and is as long as the call takes. The failed test run and what it caused cost 27 of the 48 seconds.",
         [("Critical path", "ink", "Seven calls in a row", "Nothing on this path can overlap, so its lengths add up to the full 48 seconds."),
          ("The failure", "accent", "14 s, then 13 s more", ["First test run fails after 14 s", "Revision takes 5 s, the retry 8 s"]),
          ("Free time", "muted", "Reading files", "It overlaps the search and ends first. Making it faster saves nothing.")], "Sample data, one run"),
    Spec("flame", "Flame graph", "Where ten minutes of a CI build go", "A 600-second CI build splits into install, compile and test; inferring generics inside the type check is the widest leaf at 130 seconds.",
         420, flame, "Each row splits the row above it, and every frame is as wide as the seconds it took. Start with the widest frame that has nothing under it.",
         [("Widest leaf", "accent", "Infer generics, 130 s", "22% of the build in one place, deeper than a list of steps would show."),
          ("By stage", "ink", "Compile is half", ["Compile 300 s", "Test 160 s", "Install 120 s"]),
          ("Own time", "muted", "20 s in the root", "The gap at the right of the first split is the build runner itself.")], "Sample data, one build"),
    Spec("distribution", "Distribution", "Most requests are quick; the slow tail is long", "A histogram of 1,000 response times peaks between 200 and 300 ms while the 95th percentile sits at 875 ms, far above the 365 ms mean.",
         528, distribution, "The mean says 365 ms. The shape says that half of requests finish by 310 ms and one in twenty takes longer than 875 ms.",
         [("Typical", "ink", "Half finish by 310 ms", "The middle half of requests lies between 212 and 458 ms."),
          ("Tail", "accent", "p95 at 875 ms", "2.8 times the median. Users who load a page with 20 calls meet it on most pages."),
          ("Why not a mean", "muted", "365 ms", "The tail pulls it above the median, and it hides both.")], "Sample data, 1,000 requests"),
    Spec("fan-chart", "Fan chart", "GPU spend could pass the budget by April", "Monthly GPU spend rose from 40 to 62 thousand euros; the median forecast reaches 86 by June and the 80% range crosses the 100 budget in April.",
         484, fan, "The median stays under budget all half-year. From April on, the budget sits inside the range that covers 8 in 10 outcomes.",
         [("Median", "accent", "86 thousand in June", "Under the approved 100 in every month."),
          ("Range", "ink", "48 to 126 by June", ["January: 12 wide", "June: 78 wide"]),
          ("Decision", "muted", "Agree a trigger now", "Decide in March what happens if April comes in above 90.")], "Sample data. Forecast made in December, ranges from past forecast errors"),
    Spec("value-stream", "Value stream map", "A feature takes 144 hours and needs 24", "Five steps from ticket to release hold 24 hours of work. Between them the feature waits 40, 24, 8 and 48 hours in queues of 12, 5, 3 and 9 items.",
         468, value_stream, "The heavy thread is one feature, and its length is real hours. The thin threads are the other items in the same queue. Only the solid blocks are work.",
         [("Longest wait", "accent", "48 h before release", "Nine tested changes wait for the Friday release."),
          ("Work", "ink", "24 h in five steps", ["Build 16 h", "Test 3 h", "Everything else 5 h"]),
          ("Next", "muted", "Release on demand", "Without the fixed day, the lead time can drop by up to a third and nobody works faster.")], "Sample data, working hours, median feature"),
]
