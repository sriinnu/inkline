"""Declared data and drawings for figures made of countable threads (primitive-threads.md)."""

from __future__ import annotations

from figkit import Spec
from inkline_draw import thread_offsets

# who answers, how fast, requests, which gates the requests pass, focal?
ROUTES = [("Manager", "approves in a day", 4, "in open", True), ("Support", "answers in 2 hours", 9, "in open", False), ("Assistant", "answers in a minute", 19, "in", False)]


def requests(g):
    pitch, y0, total = 7, 70, sum(r[2] for r in ROUTES)
    middle = lambda first, count: y0 + (first + (count - 1) / 2) * pitch
    paths = [lambda y: ([(168, y), (800, y)], y, 8), lambda y: ([(168, y), (668, y), (668, 232), (800, 232)], 232, 40), lambda y: ([(168, y), (440, y), (440, 400), (800, 400)], 400, 78)]
    g.raw(f'<g data-threads="requests" data-total="{total}">')
    first = 0
    ends = []
    for (name, note, count, gates, hot), path in zip(ROUTES, paths):
        pts, end, r = path(middle(first, count))
        for o in thread_offsets(count, pitch):
            g.thread(pts, o, r, hot, d=dict(thread=name.lower(), tags=f"{gates} {name.lower()}"))
            g.dot(168, pts[0][1] + o)
            g.dot(800, end + o, hot)
        ends.append((name, note, count, end, hot))
        first += count
    open_ = sum(r[2] for r in ROUTES if "open" in r[3])
    g.post(312, middle(0, total), total * pitch + 16, d=dict(gate="known", tags="in"))
    g.post(572, middle(0, open_), open_ * pitch + 16, d=dict(gate="large", tags="open"))
    g.name(312, 40, "Known answer?", size=14)
    g.name(572, 40, "Refund over €50?", size=14)
    g.caption(440, 56, "no")
    g.caption(356, 340, "yes")
    g.caption(696, 56, "yes")
    g.caption(630, 214, "no")
    g.numeral(152, middle(0, total) + 6, total, anchor="end", d=dict(tally="requests", count=total, set="in", of="in"))
    g.caption(152, middle(0, total) + 26, "requests", anchor="end")
    for name, note, count, y, hot in ends:
        g.numeral(848, y + 10, count, "accent" if hot else "ink", "end", dict(tally=name, count=count, set=name.lower(), of="out"))
        g.name(858, y, name, "accent" if hot else "ink", "start", 14)
        g.caption(858, y + 18, note, anchor="start", d=None)
    g.raw("</g>")
    g.legend(492, [(g.sw_thread(), "One request"), (g.sw_thread(hot=True), "Needs a manager"), (g.sw_post(), "Question, asked once for each request")])


SPECS = [
    Spec("flowchart-threads", "Flowchart, counted", "One request in eight needs a manager", "Of 32 requests, the assistant answers 19 with a known answer, support answers 9, and 4 refunds over 50 euros go to a manager.",
         548, requests, "Each thread is one request. The questions split the bundle, so you see how many go each way.",
         [("Slowest path", "accent", "4 wait for a manager", "Refunds over 50 euros take up to a day."), ("Assistant", "ink", "19 answered in a minute", "They have a known answer and never reach a person."),
          ("Support", "muted", "9 need a person", "No known answer, and no large refund.")], "Sample data, 32 requests"),
]
