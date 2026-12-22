"""Sixteen semantic patterns, one light example each, on the layout of their nearest type."""

from __future__ import annotations

import math

from figkit import Spec
from inkline_draw import thread_offsets


def specs():
    return [Spec(f"pattern-{slug}", f"Pattern: {name}", title, desc, vh, draw) for slug, name, title, desc, vh, draw in PATTERNS]


def table(g, x0, y0, cols, rows, widths, h=48):
    """Matrix with a name column. A cell is (text, fill role, text role, stroke)."""
    x = x0 + widths[0]
    for c, w in zip(cols, widths[1:]):
        g.mono(x + w / 2, y0 - 12, c.upper(), "ink", size=8, weight=500, ls="0.08em")
        x += w
    for i, (name, sub, cells) in enumerate(rows):
        y = y0 + i * h
        g.name(x0, y + h / 2 + (0 if sub else 4), name, anchor="start")
        if sub:
            g.mono(x0, y + h / 2 + 14, sub, anchor="start")
        x = x0 + widths[0]
        for (txt, fill, tone, stroke), w in zip(cells, widths[1:]):
            g.rect(x + 2, y + 2, w - 4, h - 4, fill, stroke or "ink@0.12", 1.2 if stroke else 0.8, 2)
            g.text(x + w / 2, y + h / 2 + 4, txt, 11, weight=600 if stroke else 400, fill=tone, anchor="middle")
            x += w


# 20 ---------------------------------------------------------------- agents
def multi_agent(g):
    """Drawn with threads: one line is one task, followed from the lead agent to the review."""
    pitch, mid = 11, 212
    offsets = thread_offsets(6, pitch)
    lead, agents, branch, review, done = 180, 440, 690, 816, 924
    g.raw('<g data-threads="tasks" data-total="6">')
    first = 0
    for name, sees, count, row in (("API agent", "src/api", 3, 104), ("UI agent", "src/ui", 2, None), ("Docs agent", "docs", 1, 332)):
        port = mid + sum(offsets[first:first + count]) / count
        y = row or port
        for i, o in enumerate(thread_offsets(count, pitch), first + 1):
            sent_back = i == 6
            end = review if sent_back else done
            pts = [(lead, port), (300, port), (300, y), (590, y), (590, port), (end, port)] if row else [(lead, port), (end, port)]
            g.thread(pts, o, 24, d=dict(thread=i, tags=f"all {name.split()[0].lower()} {'back' if sent_back else 'done'}"))
            if not sent_back:
                g.dot(done, port + o)
        g.post(agents, y, count * pitch + 16, d=dict(gate=name, tags=name.split()[0].lower()))
        top = y - count * pitch / 2 - 34
        g.name(agents, top, name, size=14)
        g.caption(agents, top + 17, f"{count} task{'s' if count > 1 else ''}, sees {sees}", d=dict(tally=name, count=count, set=name.split()[0].lower(), of="agents"))
        first += count
    last = mid + offsets[-1]
    g.thread([(review, last), (868, last), (868, 400), (lead, 400), (lead, mid + 43)], 0, 24, True, True, True, dict(returns=6))
    g.post(lead, mid, 80, "source", dict(gate="lead", tags="all"))
    g.post(branch, mid, 80, d=dict(gate="branch", tags="all"))
    g.post(review, mid, 80, d=dict(gate="review", tags="all"))
    g.name(160, mid - 12, "Lead agent", anchor="end", size=14)
    g.caption(160, mid + 6, "splits 6 tasks", anchor="end", d=dict(tally="lead", count=6, set="all", of="lead"))
    g.caption(160, mid + 22, "from one goal,", anchor="end")
    g.caption(160, mid + 38, "set by a developer", anchor="end")
    g.name(branch, mid - 72, "Branch", size=14)
    g.caption(branch, mid - 55, "all they share")
    g.name(review, mid - 72, "Reviewer agent", size=14)
    g.caption(review, mid - 55, "cannot edit")
    g.numeral(940, mid + 4, 5, d=dict(tally="done", count=5, set="done", of="review"))
    g.caption(940, mid + 22, "done", anchor="start")
    g.caption(524, 390, "1 sent back to be done again", "accent", d=dict(tally="back", count=1, set="back", of="review"))
    g.raw("</g>")
    g.legend(432, [(g.sw_thread(), "One task"), (g.sw_post("source"), "Gives out the work"), (g.sw_post(), "Agent or branch a task passes through"), (g.sw_thread(hot=True, heavy=True), "Sent back for another round")])


def permissions(g):
    yes, ask, no = ("alone", "muted@0.28", "ink", None), ("asks first", "ink@0.05", "ink", None), ("never", "none", "soft", None)
    hot = ("asks first", "accent@0.12", "accent", "accent")
    table(g, 56, 80, ["Lead agent", "Code agent", "Reviewer", "Support agent"],
          [("Read files", "fs.read · reads", [yes, yes, yes, no]), ("Edit files", "fs.write · writes", [ask, yes, no, no]), ("Run tests", "shell · runs code", [yes, yes, yes, no]),
           ("Read customer record", "crm.read · reads", [no, no, no, ask]), ("Deploy", "ci.deploy · writes", [hot, no, no, no])], [184, 176, 176, 176, 176], 52)
    g.legend(364, [(g.sw_box("muted@0.28"), "Alone: runs without a person"), (g.sw_box("ink@0.05", "ink@0.12"), "Asks first: a person approves each call"), (g.sw_box("none", "ink@0.12"), "Never: tool is not offered"), (g.sw_box("accent@0.12", "accent"), "Only way to production")])


def context(g):
    k, x0 = 4.6, 40
    rows = [("Turn 3", "120k free", 88, [("setup", 28), ("files", 12), ("chat", 8), ("free", 120), ("reply", 32)]),
            ("Turn 40", "nothing free", 232, [("setup", 28), ("files", 92), ("chat", 48), ("reply", 32)])]
    tones = {"setup": "ink@0.24", "files": "ink@0.12", "chat": "ink@0.06", "free": "none", "reply": "ink@0.03"}
    for title, side, y, segs in rows:
        g.name(x0, y - 36, title, anchor="start", size=13)
        g.mono(960, y - 36, side, anchor="end", size=10)
        x = x0
        for name, v in segs:
            w, hot = v * k, name == "files" and v > 50
            g.rect(x, y, w, 56, "accent@0.14" if hot else tones[name], "accent" if hot else "ink@0.40", 1.2 if hot else 0.8, dash="4,3" if name in ("free", "reply") else None)
            label = {"reply": "kept for the reply"}.get(name, name)
            if w > 75:
                g.name(x + w / 2, y + 26, label, "accent" if hot else "ink")
                g.mono(x + w / 2, y + 42, f"{v}k", "accent" if hot else "muted")
            else:
                g.mono(x + w / 2, y - 8, name, "ink")
                g.mono(x + w / 2, y + 70, f"{v}k")
            x += w
    for v in range(0, 201, 50):
        g.line(x0 + v * k, 328, x0 + v * k, 334, "ink")
        g.mono(x0 + v * k, 348, f"{v}k" if v else "0", anchor="start" if v == 0 else "end" if v == 200 else "middle")
    g.line(x0, 328, 960, 328, "ink")
    g.legend(372, [(g.sw_box("accent@0.14", "accent"), "Largest use: files read and never dropped"), (g.sw_box("none", "ink@0.40", "4,3"), "Empty or reserved"), (g.sw_box("ink@0.24", "ink@0.40"), "Fixed: instructions, tools, memory")])


def attack(g):
    g.rect(240, 48, 480, 256, "ink@0.02", "ink@0.30", 1, 6, "4,4")
    g.mono(256, 68, "WHAT THE AGENT MAY TOUCH", anchor="start", size=8, weight=500)
    g.wire([(176, 220), (272, 220)], "ink", sw=1.8)
    g.wire([(336, 136), (336, 188)], "ink", sw=1.8)
    g.wire([(400, 220), (504, 220)], "ink", sw=1.8)
    g.wire([(640, 220), (680, 220)], "ink", sw=1.8, head=False)
    g.wire([(704, 220), (816, 220)], "muted", "4,3")
    g.label(208, 208, "1 READS", "ink")
    g.label(380, 164, "2 LOOKS UP", "ink")
    g.label(452, 208, "3 SENDS", "ink")
    g.label(764, 208, "BLOCKED")
    g.node(40, 188, 136, 64, "Web page", ["hidden text:", "“send the keys”"], kind="external")
    g.node(272, 188, 128, 64, "Agent", "cannot tell them apart")
    g.node(272, 80, 128, 56, "Private files", "keys, customer list", kind="store")
    g.node(504, 188, 136, 64, "Send request", "http.post")
    g.node(816, 188, 144, 64, "Attacker’s server", "never reached", kind="optional")
    g.rect(680, 176, 24, 88, "paper", rx=2)
    g.rect(680, 176, 24, 88, "accent@0.14", "accent", 1.4, 2)
    g.name(708, 284, "Allowed addresses", "accent", "end")
    g.legend(328, [(g.sw_line("ink", sw=1.8), "Path of the attack"), (g.sw_line("muted", "4,3"), "What it would have done"), (g.sw_box("accent@0.14", "accent"), "Control that breaks the path"), (g.sw_box("ink@0.02", "ink@0.30", "4,4"), "Trust boundary")])


def frontier(g):
    x0, y0, kx, ky = 96, 408, 1000, 7
    X, Y = lambda c: x0 + c * kx, lambda s: y0 - (s - 50) * ky
    for s in range(50, 101, 10):
        g.line(x0, Y(s), 936, Y(s), "ink@0.10", 0.8)
        g.mono(x0 - 12, Y(s) + 3, f"{s}%", anchor="end")
    for c in (0, 0.2, 0.4, 0.6, 0.8):
        g.mono(X(c), y0 + 20, f"€{c:.2f}", size=9)
    g.line(x0, y0, 936, y0, "ink")
    pts = [("Small", 0.04, 61, 3, 1), ("Small + tools", 0.10, 74, 3, 1), ("Medium", 0.22, 72, 3, 0), ("Medium + tools", 0.28, 86, 2, 1), ("Large", 0.46, 80, 3, 0), ("Large + tools", 0.60, 89, 2, 1), ("Large, 3 tries", 0.78, 88, 2, 0)]
    best = [(p[1], p[2]) for p in pts if p[4]]
    line = [(X(best[0][0]), Y(best[0][1]))]
    for (a, b), (c, d) in zip(best, best[1:]):
        line += [(X(c), Y(b)), (X(c), Y(d))]
    g.poly(line + [(936, Y(best[-1][1]))], stroke="ink", sw=1.4, close=False)
    for name, c, s, err, on in pts:
        focal = name == "Medium + tools"
        tone = "accent" if focal else "ink" if on else "soft"
        g.line(X(c), Y(s - err), X(c), Y(s + err), tone, 1.2)
        g.circle(X(c), Y(s), 6, tone if on else "paper", tone, 1.6)
        below = c > 0.7  # no room to the right
        g.name(X(c) if below else X(c) + 14, Y(s) + (34 if below else 18), name, tone if focal else "ink" if on else "muted", "middle" if below else "start")
        if focal:
            g.mono(X(c) + 14, Y(s) + 34, "86% at €0.28", "accent", "start", 10)
    g.eyebrow(40, 32, "Tasks solved")
    g.eyebrow(936, y0 + 40, "Cost for each task", anchor="end")
    g.legend(468, [(g.sw_line("ink"), "Best score for the money"), (lambda x, y: g.circle(x + 12, y, 5, "paper", "soft", 1.6), "Beaten on both counts"), (lambda x, y: g.line(x + 12, y - 8, x + 12, y + 8, "ink", 1.2), "95% interval"), (lambda x, y: g.circle(x + 12, y, 5, "accent"), "Our pick")])


# ---------------------------------------------------------------- risk
def gate(g, x, y, kind, tone="ink"):
    if kind == "AND":
        p = f"M {x - 20} {y + 32} V {y + 16} A 20 16 0 0 1 {x + 20} {y + 16} V {y + 32} Z"
    else:
        p = f"M {x - 20} {y + 34} Q {x - 20} {y + 8} {x} {y} Q {x + 20} {y + 8} {x + 20} {y + 34} Q {x} {y + 24} {x - 20} {y + 34} Z"
    g.path(p, "base", tone, 1.4)
    g.mono(x, y + 22, kind, tone, size=8, weight=600)


def fault_tree(g):
    ln = lambda *pts: g.path(g.elbows(pts), stroke="ink", sw=1.2)
    ln((500, 96), (500, 120))
    ln((492, 152), (492, 172), (200, 172), (200, 200))
    ln((500, 148), (500, 200))
    ln((508, 152), (508, 172), (800, 172), (800, 200))
    ln((200, 256), (200, 280))
    ln((192, 312), (192, 328), (112, 328), (112, 352))
    ln((208, 312), (208, 328), (288, 328), (288, 352))
    g.node(400, 40, 200, 56, "Site is offline", "0.013 a year", kind="focal")
    gate(g, 500, 120, "OR")
    gate(g, 200, 280, "AND")
    g.node(120, 200, 160, 56, "Both supplies lost", "0.02 × 0.05 = 0.001")
    g.node(420, 200, 160, 56, "Bad deploy", "0.010 a year", kind="external")
    g.node(720, 200, 160, 56, "Certificate expires", "0.002 a year", kind="external")
    g.node(40, 352, 144, 56, "Grid fails", "0.02 a year", kind="external")
    g.node(216, 352, 144, 56, "Battery fails", "0.05 when needed", kind="external")
    g.note(420, 316, "One bad deploy is ten times", anchor="start")
    g.note(420, 336, "likelier than losing both supplies.", anchor="start")
    g.mono(420, 368, "1 − (0.999 × 0.990 × 0.998) = 0.013, if causes are independent", anchor="start")
    g.legend(436, [(lambda x, y: g.path(f"M {x + 4} {y + 8} V {y} A 8 8 0 0 1 {x + 20} {y} V {y + 8} Z", "base", "ink"), "AND: every cause is needed"),
                   (lambda x, y: g.path(f"M {x + 4} {y + 8} Q {x + 4} {y - 4} {x + 12} {y - 8} Q {x + 20} {y - 4} {x + 20} {y + 8} Q {x + 12} {y + 3} {x + 4} {y + 8} Z", "base", "ink"), "OR: any one is enough"), (g.sw_box("ink@0.03", "ink@0.30"), "Basic cause, not split further")])


def causal_dag(g):
    g.wire([(420, 84), (156, 84), (156, 192)], "accent")
    g.wire([(580, 84), (844, 84), (844, 192)], "accent")
    g.wire([(236, 224), (420, 224)], "ink", sw=1.8)
    g.wire([(580, 224), (764, 224)], "ink", sw=1.8)
    g.wire([(156, 256), (156, 364), (420, 364)])
    g.wire([(844, 256), (844, 364), (580, 364)])
    g.node(420, 52, 160, 64, "Company size", "common cause", kind="focal")
    g.node(76, 192, 160, 64, "Discount", "what we change")
    g.node(420, 192, 160, 64, "Product use", "part of the effect")
    g.node(764, 192, 160, 64, "Renewal", "what we measure")
    g.node(420, 332, 160, 64, "Reference list", "common result", kind="external")
    g.note(500, 140, "adjust for this", "accent", "middle")
    g.note(500, 280, "leave alone", anchor="middle")
    g.note(500, 420, "never adjust: it invents a link", anchor="middle")
    g.legend(448, [(g.sw_line("ink", sw=1.8), "Effect we want"), (g.sw_line("accent"), "Path that misleads if ignored"), (g.sw_line("muted"), "Closed path, stays closed")])


def dossier(g):
    xs, w = (40, 280, 520, 760), 200
    for a, b in zip(xs, xs[1:]):
        g.wire([(a + w, 148), (b, 148)])
    top = [("Training data", "184,000 past claims", "IV 2(d)", "backend"), ("Risk model", "score with reasons", "IV 2(b)", "backend"), ("Case officer", "decides, can override", "IV 2(e)", "backend"), ("Decision", "letter to applicant", "", "external")]
    docs = [("Test report", "accuracy by group", "IV 2(g)", "store"), ("Risk file", "reviewed 3 Nov", "IV 5", "store"), ("Change log", "v1.0 to v1.4", "IV 6", "store"), ("Monitoring plan", "not written yet", "IV 9", "focal")]
    g.name(40, 56, "Intended purpose: rank benefit claims for a closer look by an officer", anchor="start", size=13)
    g.mono(960, 56, "IV 1", anchor="end")
    g.eyebrow(40, 92, "The system")
    g.eyebrow(40, 228, "The file that goes with it")
    for y, boxes in ((108, top), (244, docs)):
        for x, (n, s, tag, kind) in zip(xs, boxes):
            g.node(x, y, w, 80, n, s, tag, kind)
    g.name(500, 356, "The declaration of conformity (IV 8) waits for the monitoring plan", size=13)
    g.mono(500, 376, "IV = Annex IV of Regulation (EU) 2024/1689, as published 12 July 2024. Points 3, 4 and 7 are on file and not drawn.")
    g.legend(396, [(g.sw_box("base", "ink"), "Part of the system"), (g.sw_box("ink@0.05", "muted"), "Document on file"), (g.sw_box("accent@0.10", "accent"), "Missing document"), (lambda x, y: (g.rect(x, y - 6, 26, 12, "none", "ink@0.30", 0.8, 2), g.mono(x + 13, y + 3, "IV 5", size=8)), "Annex IV point it answers")])


def sbom(g):
    # app -> direct -> transitive -> vulnerable
    g.wire([(168, 200), (216, 200), (216, 100), (264, 100)], "accent", sw=1.6)
    g.wire([(168, 216), (264, 216)])
    g.wire([(168, 232), (216, 232), (216, 332), (264, 332)], "accent", sw=1.6)
    g.wire([(408, 100), (504, 100)], "accent", sw=1.6)
    g.wire([(408, 216), (504, 216)])
    g.wire([(408, 332), (504, 332)], "accent", sw=1.6)
    g.wire([(648, 100), (712, 100), (712, 200), (776, 200)], "accent", sw=1.6)
    g.wire([(648, 332), (712, 332), (712, 232), (776, 232)], "accent", sw=1.6)
    for x, s in ((40, "Your build"), (264, "You chose these"), (504, "They chose these"), (776, "And this")):
        g.eyebrow(x, 48, s)
    g.node(40, 176, 128, 80, "Shop web app", "release 5.2")
    for x, y, n, s in ((264, 72, "pdf-writer", "3.1.0"), (264, 188, "web-router", "6.4.2"), (264, 304, "image-tools", "2.0.7"), (504, 72, "font-loader", "1.9.3"), (504, 188, "path-match", "4.0.0"), (504, 304, "thumbnailer", "0.8.1")):
        g.node(x, y, 144, 56, n, s, kind="backend" if x == 264 else "external")
    g.node(776, 172, 184, 88, "archive-kit", ["1.4.2, runs code from", "a crafted zip file", "fixed in 1.4.3"], kind="focal")
    g.name(500, 392, "Two paths reach it. Updating only pdf-writer leaves the other one open.", size=13)
    g.legend(420, [(g.sw_line("accent", sw=1.6), "Path that ships the flaw"), (g.sw_line("muted"), "Path that does not"), (g.sw_box("base", "ink"), "Direct dependency"), (g.sw_box("ink@0.03", "ink@0.30"), "Pulled in by another package")])


def passport(g):
    lanes = ["Mine and refiner", "Battery maker", "Driver", "Workshop", "Recycler"]
    steps = [("Declare origin", "cobalt, nickel"), ("Create passport", "one per battery"), ("Scan the code", "reads health"), ("Replace a module", "new capacity"), ("Take apart", "reads materials")]
    # what each step does to the record: writes, reads, or neither
    record = [("", "sent to the maker", "2027"), ("writes", "+ serial, origin, CO2", "2027"), ("reads", "health", "any day"), ("writes", "+ repair, capacity", "2033"), ("writes", "+ end of life", "2040")]
    X = lambda i: 200 + i * 156
    for i, lane in enumerate(lanes):
        y = 48 + i * 60
        g.rect(40, y, 920, 56, "ink@0.03" if i % 2 == 0 else "none", "ink@0.10", 0.8, 2)
        g.name(52, y + 32, lane, anchor="start")
    for i in range(4):
        y = 48 + i * 60 + 28
        g.wire([(X(i) + 132, y), (X(i + 1) + 36, y), (X(i + 1) + 36, y + 40)])
    for i, ((n, s), (act, _, _)) in enumerate(zip(steps, record)):
        x, foot = X(i) + 84, 48 + i * 60 + 48
        if act == "writes":
            g.wire([(x, foot), (x, 372)], "link")
        elif act == "reads":
            g.wire([(x, 372), (x, foot)], "link", "5,4")
        g.node(X(i), foot - 40, 132, 40, n, s, kind="input" if act == "reads" else "backend")
    g.rect(192, 372, 768, 48, "paper", rx=4)
    g.rect(192, 372, 768, 48, "accent@0.10", "accent", 1.2, 4)
    g.name(52, 392, "Passport record", "accent", "start")
    g.mono(52, 408, "adds, never erases", "accent", "start")
    for i, (act, what, when) in enumerate(record):
        g.mono(X(i) + 84, 392, what, "ink" if act == "writes" else "muted", size=9, weight=500)
        g.mono(X(i) + 84, 408, when)
    g.mono(52, 440, "Who can read:  anyone: origin, CO2, health  ·  workshops and recyclers: also parts and how to take it apart  ·  authorities: everything", "ink", "start")
    g.legend(460, [(g.sw_line("muted"), "Materials, then the battery, move on"), (g.sw_line("link"), "Writes to the record"), (g.sw_line("link", "5,4"), "Reads it"), (g.sw_box("accent@0.10", "accent"), "The record that outlives every owner")])


def safety_case(g):
    ln = lambda *pts: g.wire(pts, "muted")
    ln((500, 104), (500, 136))
    g.line(640, 72, 711, 72, "muted", 1.2)
    g.poly([(711, 68), (719, 72), (711, 76)], "paper", "muted", 1.2)  # hollow: in the context of
    ln((420, 184), (420, 204), (176, 204), (176, 232))
    ln((500, 184), (500, 232))
    ln((580, 184), (580, 204), (824, 204), (824, 232))
    ln((176, 288), (176, 324))
    ln((500, 288), (500, 324))
    g.node(360, 40, 280, 64, "The robot stops before it touches anyone", "G1", rx=0)
    g.node(720, 44, 240, 56, "Top speed is 1.5 m/s", "C1 · context", kind="external", rx=28)
    g.poly([(380, 136), (640, 136), (620, 184), (360, 184)], "base", "ink", 1)
    g.name(500, 156, "Argue over each way it could fail")
    g.mono(500, 172, "S1 · strategy")
    for x, n, s, k in ((72, "It sees a person in time", "G2", "backend"), (396, "Brakes hold at full load", "G3", "backend"), (720, "It is safe after a restart", "G4 · no evidence yet", "focal")):
        g.node(x, 232, 208, 56, n, s, kind=k, rx=0)
    g.poly([(824, 288), (836, 304), (824, 320), (812, 304)], "paper", "accent", 1.4)
    for x, a, b, s in ((176, "Sensor test", "4,000 runs", "Sn1"), (500, "Brake test", "120% load", "Sn2")):
        g.circle(x, 364, 40, "ink@0.05", "muted", 1.2)
        g.name(x, 360, a, size=11)
        g.mono(x, 374, b)
        g.mono(x, 388, s, size=8)
    g.legend(424, [(g.sw_box("base", "ink"), "Goal: a claim"), (lambda x, y: g.poly([(x + 5, y - 6), (x + 26, y - 6), (x + 21, y + 6), (x, y + 6)], "base", "ink"), "Strategy: how it is argued"), (lambda x, y: g.circle(x + 12, y, 8, "ink@0.05", "muted"), "Solution: evidence"),
                   (lambda x, y: g.rect(x, y - 6, 24, 12, "ink@0.03", "ink@0.30", rx=6), "Context"), (lambda x, y: g.poly([(x + 12, y - 8), (x + 19, y), (x + 12, y + 8), (x + 5, y)], "paper", "accent", 1.4), "Not supported yet")])


def provenance(g):
    g.wire([(184, 112), (232, 112), (232, 184), (280, 184)])
    g.wire([(184, 288), (232, 288), (232, 216), (280, 216)])
    g.wire([(440, 200), (520, 200)])
    g.wire([(672, 188), (736, 188), (736, 112), (800, 112)])
    g.wire([(672, 212), (736, 212), (736, 288), (800, 288)], "accent", "5,4")
    g.node(40, 76, 144, 72, "Photo", ["camera, 14 Oct", "signed by the camera"])
    g.node(40, 252, 144, 72, "Background", ["made by an AI model", "signed by its maker"])
    g.node(280, 160, 160, 80, "Combined image", ["lists both parts", "signed by the editor"])
    g.node(520, 160, 152, 80, "Published image", ["cropped, resized", "signed by the paper"])
    g.node(800, 76, 160, 72, "Reader on the site", ["sees all four steps", "every signature valid"], kind="external")
    g.node(800, 252, 160, 72, "Reader in a chat", ["app removed the data", "history unknown"], kind="focal")
    for x, y in ((184, 76), (184, 252), (440, 160), (672, 160)):
        g.circle(x - 14, y + 14, 6, "ink")
        g.path(f"M {x - 17} {y + 14} L {x - 15} {y + 16.5} L {x - 11} {y + 11.5}", stroke="paper", sw=1.4)
    g.name(500, 364, "No history is not proof of a fake. It only means the chain cannot be checked.", size=13)
    g.legend(392, [(lambda x, y: g.circle(x + 12, y, 6, "ink"), "Signed step"), (g.sw_line("muted"), "Used as a part of"), (g.sw_line("accent", "5,4"), "Copy that lost its history"), (g.sw_box("ink@0.03", "ink@0.30"), "Who checks it")])


def pqc(g):
    def row(name, sub, now, to, secret, move, hot=False):
        total = secret + move
        fill = "accent@0.16" if hot else f"ink@{0.22 if total > 9 else 0.03}"
        return (name, sub, [(now, "none", "ink", None), (to, "none", "ink", None), (f"{secret} y", "none", "ink", None), (f"{move} y", "none", "ink", None),
                            (f"{total} y" + (", too late" if total > 9 else ", in time"), fill, "accent" if hot else "ink", "accent" if hot else None)])
    table(g, 48, 88, ["Today", "Move to", "Must stay secret", "Time to move", "Sum, against 9 years"],
          [row("Patient archive", "backups", "RSA-2048", "ML-KEM-768", 25, 3, True), row("Office VPN", "key exchange", "X25519", "hybrid ML-KEM", 10, 1), row("Customer website", "TLS key exchange", "X25519", "hybrid ML-KEM", 5, 1),
           row("Device firmware", "signature", "ECDSA P-256", "ML-DSA-65", 0, 8), row("Login tokens", "signature", "RSA-2048", "ML-DSA-65", 0, 2)], [184, 136, 144, 144, 128, 176], 48)
    g.mono(48, 352, "9 years = 2026 to 2035, a planning date. A signature protects nothing secret, so only its move time counts.", anchor="start")
    g.legend(376, [(g.sw_box("accent@0.16", "accent"), "Start here: the longest overrun"), (g.sw_box("ink@0.22"), "Also past 2035"), (g.sw_box("ink@0.03", "ink@0.20"), "In time")])


def ladder(g):
    rungs = [("5  Runs the service", "a person sets the goals", "a year without a harmful act"), ("4  Acts, then reports", "a person can undo for 24 h", "500 changes, none rolled back"), ("3  Acts after a yes", "a person approves each change", "200 proposals, 95% accepted"),
             ("2  Proposes a change", "a person makes it", "50 answers checked"), ("1  Answers questions", "a person does the work", "none needed")]
    g.eyebrow(40, 48, "What the agent does")
    g.eyebrow(440, 48, "Who decides")
    g.eyebrow(960, 48, "Evidence needed to get here", anchor="end")
    for i, (a, b, c) in enumerate(rungs):
        y, focal, later = 64 + i * 60, i == 2, i < 2
        g.rect(40, y, 920, 52, "accent@0.10" if focal else "none" if later else "ink@0.05", "accent" if focal else "ink@0.30" if later else "muted", 1.2 if focal else 1, 4, "4,3" if later else None)
        g.name(60, y + 31, a, "accent" if focal else "muted" if later else "ink", "start", 13)
        g.text(440, y + 31, b, 12, fill="ink" if not later else "muted")
        g.mono(940, y + 30, c, "accent" if focal else "muted", "end", 10)
    g.name(500, 392, "One harmful act moves the agent down a rung, whatever its record", size=13)
    g.legend(420, [(g.sw_box("accent@0.10", "accent"), "Where the agent is today"), (g.sw_box("ink@0.05", "muted"), "Earned earlier"), (g.sw_box("none", "ink@0.30", "4,3"), "Not earned yet")])


def twin(g):
    g.rect(40, 48, 296, 312, "ink@0.03", rx=6)
    g.rect(472, 48, 488, 312, "ink@0.03", rx=6)
    g.eyebrow(56, 72, "On site")
    g.eyebrow(488, 72, "In the control room")
    g.wire([(304, 140), (504, 140)], "link")
    g.label(404, 128, "STATE, 1 S", "link")
    g.wire([(504, 300), (304, 300)], "ink")
    g.label(404, 288, "DAILY SETPOINT", "ink")
    g.wire([(664, 140), (760, 140)])
    g.wire([(844, 180), (844, 260)])
    g.wire([(760, 300), (664, 300)])
    g.wire([(188, 260), (188, 180)])
    g.node(72, 100, 232, 80, "Water pump", ["speed, pressure, vibration", "the real one is always right"])
    g.node(72, 260, 232, 80, "Pump controller", ["refuses commands older than 5 s", "refuses speeds above 1,480 rpm"])
    g.node(504, 100, 160, 80, "Pump twin", ["copy of the state", "2 s old at most"], kind="store")
    g.node(760, 100, 168, 80, "Drift check", ["model against sensor", "over 5%: stop advising"], kind="focal")
    g.node(760, 260, 168, 80, "Try a new speed", ["1,000 runs in the model", "nothing real moves"])
    g.node(504, 260, 160, 80, "Operator", ["approves or rejects", "every setpoint"])
    g.legend(384, [(g.sw_line("link"), "Measured state, one way"), (g.sw_line("ink"), "Command, approved by a person"), (g.sw_box("ink@0.05", "muted"), "Copy, never the source"), (g.sw_box("accent@0.10", "accent"), "Decides if the copy can be trusted")])


def robot_cell(g):
    k, cx, cy = 62, 456, 76
    P = lambda x, y, z=0: (cx + (x - y) * 0.866 * k, cy + (x + y) * 0.5 * k - z * k)

    def slab(x, y, w, d, h, tone="ink", z=0):
        faces = [([(x, y + d, z), (x + w, y + d, z), (x + w, y + d, z + h), (x, y + d, z + h)], f"{tone}@0.10"), ([(x + w, y, z), (x + w, y + d, z), (x + w, y + d, z + h), (x + w, y, z + h)], f"{tone}@0.20"),
                 ([(x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h)], "base")]
        for pts, fill in faces:
            q = [P(*p) for p in pts]
            g.poly(q, "paper")
            g.poly(q, fill, tone, 1)

    def fence(a, b):
        q = [P(*a), P(*b), P(*b, 0.9), P(*a, 0.9)]
        g.poly(q, "ink@0.05", "ink@0.40", 1)
        for i in range(1, 8):
            t = i / 8
            m = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            g.line(*P(*m), *P(*m, 0.9), "ink@0.20", 0.8)

    g.poly([P(0, 0), P(6, 0), P(6, 5), P(0, 5)], "ink@0.03", "ink@0.40", 1)
    for i in range(1, 6):
        g.line(*P(i, 0), *P(i, 5), "ink@0.10", 0.7)
    for j in range(1, 5):
        g.line(*P(0, j), *P(6, j), "ink@0.10", 0.7)
    ring = lambda r: [P(2.6 + r * math.cos(t * math.pi / 24), 2 + r * math.sin(t * math.pi / 24)) for t in range(48)]
    g.poly(ring(1.4), "ink@0.06", "ink", 1.2, "5,4")
    fence((0, 0), (6, 0))
    fence((0, 0), (0, 5))
    slab(0.3, 0.3, 1.0, 1.0, 0.5)
    slab(2.25, 1.65, 0.7, 0.7, 0.35)
    slab(2.45, 1.85, 0.3, 0.3, 0.9, z=0.35)
    arm = [P(2.6, 2, 1.25), P(3.4, 1.7, 1.45), P(3.8, 1.55, 0.75)]
    g.poly(arm, stroke="ink", sw=9, close=False)
    g.poly(arm, stroke="base", sw=6, close=False)
    slab(4.2, 0.4, 0.8, 4.2, 0.45)
    c = [P(5.65, 0), P(5.65, 5), P(5.65, 5, 0.9), P(5.65, 0, 0.9)]
    g.poly(c, "accent@0.14", "accent", 1.4)
    fence((0, 5), (5.65, 5))

    def tag(x, y, z, tx, name, sub, tone="ink", anchor="start"):
        px, py = P(x, y, z)
        g.line(px, py, tx, py, tone, 0.9)
        g.circle(px, py, 2.5, tone)
        o = 8 if anchor == "start" else -8
        g.name(tx + o, py + 1, name, tone, anchor)
        g.mono(tx + o, py + 15, sub, "accent" if tone == "accent" else "muted", anchor)
    tag(5.65, 0.6, 0.6, 800, "Light curtain", "stops the robot", "accent")
    tag(4.5, 4.3, 0.45, 232, "Conveyor", "operator unloads here", anchor="end")
    tag(0.8, 0.8, 0.5, 232, "Part tray", "filled from outside", anchor="end")
    tag(2.6 - 1.3, 2 + 0.52, 0, 184, "Reach", "1.4 m from the base", anchor="end")
    a, b = P(4.0, 5.35), P(5.65, 5.35)
    g.line(*P(4.0, 2), *a, "accent", 0.9, "2,3")
    g.line(*a, *b, "accent", 1.4)
    for q in (a, b):
        g.line(q[0], q[1] - 6, q[0], q[1] + 6, "accent", 1.4)
    g.name(548, b[1] + 16, "1.65 m from reach to curtain", "accent", "start")
    g.mono(548, b[1] + 31, "1.6 m/s × 0.5 s to detect and stop + 0.85 m", "accent", "start")
    g.legend(468, [(g.sw_box("accent@0.14", "accent"), "Light curtain"), (g.sw_box("ink@0.05", "ink@0.40"), "Fence"), (g.sw_line("ink", "5,4"), "Furthest the arm can reach"), (lambda x, y: g.rect(x + 6, y - 6, 12, 12, "none", "ink@0.30"), "Floor square, 1 m")])


PATTERNS = [
    ("multi-agent", "Multi-agent topology", "Six tasks out, five done, one sent back", "A lead agent gives 3 tasks to the API agent, 2 to the UI agent and 1 to the docs agent. All six meet in one branch, and a reviewer agent that cannot edit accepts 5 and sends 1 back.", 488, multi_agent),
    ("agent-permissions", "Agent tool and permission map", "What each agent may do without asking", "Five tools against four agents: most calls run alone or are not offered, and only the lead agent can deploy, after a person approves.", 420, permissions),
    ("context-window", "Context window budget", "By turn 40 the files have filled the window", "A 200,000-token window has 120,000 tokens free at turn 3 and none at turn 40, when files read earlier take 92,000.", 428, context),
    ("agent-attack-path", "Agent attack path", "How hidden text on a page tries to steal files", "Hidden text on a web page makes an agent read private files and send them out; a list of allowed addresses blocks the last step.", 384, attack),
    ("eval-frontier", "Eval frontier", "Medium with tools is the best value", "Seven setups by cost and share of tasks solved; medium with tools solves 86% at 28 cents, and three setups are beaten on both counts.", 524, frontier),
    ("fault-tree", "Attack tree / fault tree", "What could take the site offline", "The site goes offline 1.3% of years through a bad deploy, an expired certificate, or the grid and battery failing together.", 492, fault_tree),
    ("causal-dag", "Causal DAG", "Does the discount cause renewals?", "Company size affects both discount and renewal and must be adjusted for, while a place on the reference list is caused by both and must not be.", 504, causal_dag),
    ("ai-dossier", "AI system dossier (sample, not reviewed by a specialist)", "One missing document blocks the declaration", "A model that ranks benefit claims, with its parts and documents mapped to Annex IV of the EU AI Act; only the monitoring plan is missing. Sample figure, not reviewed by a specialist.", 452, dossier),
    ("supply-chain", "Supply chain / SBOM exposure", "Two paths ship the same flaw", "A web app reaches the vulnerable archive-kit 1.4.2 through both pdf-writer and image-tools, three levels down.", 476, sbom),
    ("product-passport", "Digital product passport", "One record follows a battery for its whole life", "Refiner, maker, driver, workshop and recycler each have a step; the maker, workshop and recycler write to one passport record and the driver only reads it.", 516, passport),
    ("safety-case", "Safety case (GSN) (sample, not reviewed by a specialist)", "Why we say the robot is safe", "The claim that a robot stops before contact rests on three sub-claims; two have test evidence and safe restart has none yet. Sample figure, not reviewed by a specialist.", 480, safety_case),
    ("content-provenance", "Content provenance (C2PA)", "Where a published picture came from", "A camera photo and an AI background are combined and published with signatures; readers on the site see the history, readers in a chat app do not.", 448, provenance),
    ("post-quantum", "Post-quantum migration (sample, not reviewed by a specialist)", "The patient archive cannot wait", "Five systems by algorithm, years of secrecy and time to migrate; the patient archive and office VPN exceed the nine years left to 2035. Sample figure, not reviewed by a specialist.", 432, pqc),
    ("autonomy-ladder", "Autonomy ladder", "The agent is on rung three of five", "Five rungs of agent autonomy with who decides and the evidence needed; the agent now acts after a person approves each change.", 476, ladder),
    ("digital-twin", "Digital twin sync", "A pump and the model that advises it", "A pump sends its state to a twin every second, a drift check decides whether the twin is trusted, and an operator approves each new setpoint.", 440, twin),
    ("robot-cell", "Robot cell layout (sample, not reviewed by a specialist)", "The curtain is far enough from the arm", "A 6 by 5 metre robot cell fenced on three sides, with a light curtain on the fourth placed 1.65 metres beyond the arm's 1.4 metre reach. Sample figure, not reviewed by a specialist.", 524, robot_cell),
]
SPECS = specs()
