"""Drawings for the structural types: boxes, lanes, trees and states, each on a subject of its own."""
from __future__ import annotations

from figkit import Spec


def diamond(g, x, y, w, h, lines, kind=("base", "ink")):
    """A decision centred on (x, y)."""
    pts = [(x, y - h / 2), (x + w / 2, y), (x, y + h / 2), (x - w / 2, y)]
    g.poly(pts, "paper")
    g.poly(pts, *kind)
    for i, s in enumerate(lines):
        g.name(x, y + 4 + (i - (len(lines) - 1) / 2) * 15, s)


# ---------------------------------------------------------------- architecture: a parcel locker
def architecture(g):
    g.zone(40, 64, 224, 304, "On the street")
    g.zone(360, 64, 432, 304, "Our cloud")
    g.wire([(392, 204), (312, 204), (312, 144), (232, 144)], "accent", sw=1.4)
    g.wire([(232, 304), (312, 304), (312, 228), (392, 228)], "link")
    g.wire([(552, 204), (576, 204), (576, 144), (608, 144)])
    g.wire([(552, 228), (576, 228), (576, 304), (608, 304)], dash="5,4")
    g.wire([(768, 304), (856, 304)], "link")
    g.label(282, 134, "MQTT", "accent")
    g.label(282, 294, "HTTPS", "link")
    g.label(588, 180, "SQL", anchor="start")
    g.label(588, 262, "EVENT", anchor="start")
    g.label(824, 294, "TEXT", "link")
    g.node(72, 112, 160, 64, "Locker panel", "opens without signal", kind="focal")
    g.node(72, 272, 160, 64, "Courier phone", "scans the label", kind="input")
    g.node(392, 184, 160, 64, "Locker service", "who may open what")
    g.node(608, 112, 160, 64, "Bookings", "postgres 16", kind="store")
    g.node(608, 272, 160, 64, "Door events", "nats stream", kind="store")
    g.node(856, 272, 104, 64, "Text sender", "outside", kind="external")
    g.note(392, 116, "tomorrow's codes go")
    g.note(392, 134, "down before dawn")
    g.legend(408, [(g.sw_box("accent@0.10", "accent"), "Holds today's codes itself"), (g.sw_line("accent"), "Morning sync"), (g.sw_line("link"), "Call over the internet"), (g.sw_line("muted", "5,4"), "Sent later")])


# ---------------------------------------------------------------- flowchart: proofing bread
def flowchart(g):
    x = 400
    g.wire([(x, 72), (x, 112)])
    g.wire([(x, 224), (x, 288)])
    g.wire([(x, 400), (x, 464)], "accent", sw=1.4)
    g.wire([(520, 168), (656, 168)])
    g.wire([(736, 140), (736, 92), (408, 92)], dash="5,4")
    g.wire([(520, 344), (656, 344)])
    g.label(x + 14, 260, "YES", anchor="start")
    g.label(x + 14, 436, "YES", "accent", "start")
    g.label(588, 158, "NOT YET")
    g.label(588, 334, "NO DENT LEFT")
    g.label(588, 82, "LOOK AGAIN")
    g.rect(312, 32, 176, 40, "paper", rx=20)
    g.rect(312, 32, 176, 40, "muted@0.10", "soft", rx=20)
    g.name(x, 56, "Loaf is shaped")
    diamond(g, x, 168, 240, 112, ["Has it grown", "by half?"])
    diamond(g, x, 344, 240, 112, ["Does a finger dent", "fill in slowly?"])
    g.node(656, 140, 160, 56, "Wait half an hour", "warm spot, covered")
    g.node(656, 316, 160, 56, "Make flatbread", "it has gone too far")
    g.rect(312, 464, 176, 40, "paper", rx=20)
    g.rect(312, 464, 176, 40, "accent@0.10", "accent", 1.2, 20)
    g.name(x, 488, "Into the oven", "accent")
    g.note(80, 340, "the clock can't tell you,")
    g.note(80, 360, "your finger can")
    g.legend(528, [(lambda a, b: g.rect(a, b - 6, 24, 12, "none", "soft", rx=6), "Start and end"),
                   (lambda a, b: g.poly([(a + 12, b - 7), (a + 24, b), (a + 12, b + 7), (a, b)], "none", "ink"), "Question"),
                   (g.sw_box("base", "ink"), "Action"), (g.sw_line("muted", "5,4"), "Go back and check")])


# ---------------------------------------------------------------- sequence: borrowing a book at a kiosk
def sequence(g):
    who = {"card": (120, "Reader", "library card"), "kiosk": (360, "Kiosk", "by the door"), "cat": (600, "Catalogue", "every copy"), "mail": (840, "Mail", "sends receipts")}
    for x, name, sub in who.values():
        g.line(x, 88, x, 500, "ink@0.20", 1, "3,3")
        g.node(x - 72, 32, 144, 56, name, sub, kind="input" if name == "Reader" else "external" if name == "Mail" else "backend")
    for x, y, h in ((360, 128, 352), (600, 176, 144), (840, 416, 40)):
        g.rect(x - 4, y, 8, h, "paper")
        g.rect(x - 4, y, 8, h, "ink@0.06", "muted", 0.8)
    for a, b, y, words, style in (("card", "kiosk", 136, "SCAN CARD", "link"), ("kiosk", "cat", 184, "WHO IS THIS?", "link"), ("cat", "kiosk", 232, "2 BOOKS OUT", "back"),
                                  ("kiosk", "cat", 280, "LEND THIS ONE", "link"), ("cat", "kiosk", 312, "DUE 14 MAY", "back"), ("kiosk", "card", 368, "GATE OPENS", "accent"),
                                  ("kiosk", "mail", 424, "RECEIPT", "open")):
        x1, x2 = who[a][0], who[b][0]
        way = 1 if x2 > x1 else -1
        x1, x2 = x1 + (0 if a == "card" else 4 * way), x2 - (0 if b == "card" else 4 * way)
        color = {"back": "muted", "open": "muted"}.get(style, style)
        mark = "open" if style == "open" else color
        dash = ' stroke-dasharray="5,4"' if style in ("back", "open") else ""
        g.raw(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{g.c(color)}" stroke-width="{1.4 if style == "accent" else 1.2}"{dash} marker-end="url(#{g.slug}-m-{mark})"/>')
        g.label((who[a][0] + who[b][0]) / 2 if style != "open" else 480, y - 10, words, color)
    g.note(136, 420, "the gate never waits for the mail")
    g.legend(520, [(g.sw_line("link"), "Request"), (g.sw_line("muted", "5,4"), "Reply"), (g.sw_line("accent"), "What the reader came for"),
                   (lambda x, y: g.raw(f'<line x1="{x}" y1="{y}" x2="{x + 24}" y2="{y}" stroke="{g.c("muted")}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#{g.slug}-m-open)"/>'), "Sent, nobody waits")])


# ---------------------------------------------------------------- state: a library hold
def ends(g, x, y):
    g.circle(x, y, 8, "paper", "ink", 1.2)
    g.circle(x, y, 5, "ink")


def state(g):
    y = 200
    g.circle(56, y, 6, "ink")
    g.wire([(62, y), (120, y)])
    g.wire([(264, y), (376, y)])
    g.wire([(520, y), (632, y)], "accent", sw=1.4)
    g.wire([(776, y), (900, y)])
    g.wire([(704, 228), (704, 312), (520, 312)])
    g.wire([(376, 312), (192, 312), (192, 228)], dash="5,4")
    g.wire([(192, 172), (192, 96), (908, 96), (908, 191)])
    g.label(320, 190, "BOOK FOUND")
    g.label(576, 190, "VAN ARRIVES", "accent")
    g.label(836, 190, "COLLECTED")
    g.label(612, 302, "7 DAYS PASS")
    g.label(284, 302, "NEXT IN LINE")
    g.label(548, 86, "READER CANCELS")
    for x, yy, name, sub, kind in ((120, y, "Waiting", "every copy is out", "backend"), (376, y, "On its way", "in a branch van", "backend"),
                                   (632, y, "On the shelf", "kept under your name", "focal"), (376, 312, "Released", "back in the queue", "backend")):
        g.node(x, yy - 28, 144, 56, name, sub, kind=kind, rx=8)
    ends(g, 908, y)
    g.legend(388, [(lambda x, yy: g.circle(x + 12, yy, 5, "ink"), "Start"), (lambda x, yy: ends(g, x + 12, yy), "End"), (g.sw_line("accent"), "The reader gets a message here"), (g.sw_line("muted", "5,4"), "Goes back")])


# ---------------------------------------------------------------- state-lifecycle: renewing a passport
def lifecycle(g):
    for y, h, name in ((40, 96, "Waiting"), (168, 112, "Phases"), (312, 96, "Ends")):
        g.rect(40, y, 920, h, "ink@0.02", "ink@0.10", 0.8, 8)
        g.eyebrow(52, y + 16, name)
    xs = [152, 312, 472, 632, 792]
    names = [("Filled in", "form and photo"), ("Paid", "fee settled"), ("Checked", "by an officer"), ("Printed", "secure press"), ("Delivered", "signed for")]
    for a, b in zip(xs, xs[1:]):
        g.wire([(a + 128, 228), (b, 228)])
    g.wire([(520, 196), (520, 116), (440, 116)], "accent", sw=1.4)
    g.wire([(312, 88), (216, 88), (216, 196)], "accent", "5,4", 1.4)
    g.wire([(376, 260), (376, 336)])
    g.wire([(536, 260), (536, 336)])
    for x, y, s, c, a in ((532, 156, "PHOTO FAILS", "accent", "start"), (228, 156, "NEW PHOTO", "accent", "start"), (388, 300, "WITHDRAWS", "muted", "start"), (548, 300, "NOT ENTITLED", "muted", "start")):
        g.label(x, y, s, c, a)
    for x, (name, sub) in zip(xs, names):
        g.node(x, 196, 128, 64, name, sub, rx=8)
    g.node(312, 64, 128, 64, "Photo refused", "60 days to replace", kind="focal", rx=8)
    g.node(312, 336, 128, 56, "Withdrawn", "fee returned", kind="external", rx=8)
    g.node(472, 336, 128, 56, "Refused", "reason in writing", kind="external", rx=8)
    g.note(632, 88, "one renewal in nine stops here,")
    g.note(632, 106, "and starts again with a new photo")
    g.legend(436, [(g.sw_box("base", "ink"), "Progress"), (g.sw_box("accent@0.10", "accent"), "Waits for the person"), (g.sw_box("ink@0.03", "ink@0.30"), "Over, with no passport"), (g.sw_line("accent", "5,4"), "Re-entry")])
    g.source(476, "SAMPLE DATA")


# ---------------------------------------------------------------- er: a choir's music library
def er(g):
    tables = {"Piece": (80, 56, 5, ["# piece_id", "title", "composer", "voices"], "ENTITY"), "Copy": (408, 56, 4, ["# copy_id", "→ piece_id", "shelf"], "ENTITY"),
              "Loan": (736, 56, 5, ["→ copy_id", "→ singer_id", "out_on", "back_on"], "JOIN"), "Singer": (736, 272, 4, ["# singer_id", "name", "voice"], "ENTITY"),
              "Concert": (80, 272, 4, ["# concert_id", "held_on", "venue"], "ENTITY"), "Programme": (408, 272, 4, ["→ concert_id", "→ piece_id", "running_order"], "JOIN")}
    g.wire([(264, 104), (408, 104)], head=False)
    g.wire([(592, 104), (736, 104)], head=False)
    g.wire([(828, 272), (828, 176)], head=False)
    g.wire([(264, 328), (408, 328)], head=False)
    g.wire([(172, 176), (172, 224), (500, 224), (500, 272)], head=False)
    for x, y, s in ((280, 94, "1"), (392, 94, "N"), (608, 94, "1"), (720, 94, "N"), (844, 258, "1"), (844, 196, "N"), (280, 318, "1"), (392, 318, "N"), (188, 196, "1"), (516, 258, "N")):
        g.label(x, y, s, "ink")
    for x, y, s in ((336, 94, "EXISTS AS"), (664, 94, "GOES OUT ON"), (336, 318, "IS MADE OF"), (336, 214, "IS SUNG IN")):
        g.label(x, y, s)
    g.label(840, 228, "SIGNS", anchor="start")
    for name, (x, y, _, rows, tag) in tables.items():
        hot = name == "Piece"
        h = 40 + len(rows) * 20
        g.rect(x, y, 184, h, "paper", rx=6)
        g.rect(x, y, 184, h, "accent@0.10" if hot else "base" if tag == "ENTITY" else "ink@0.05", "accent" if hot else "ink" if tag == "ENTITY" else "muted", 1.2 if hot else 1, 6)
        g.name(x + 12, y + 20, name, "accent" if hot else "ink", "start")
        g.mono(x + 172, y + 20, tag, "accent" if hot else "muted", "end", 8)
        g.line(x, y + 30, x + 184, y + 30, "accent@0.40" if hot else "ink@0.20", 0.8)
        for i, row in enumerate(rows):
            g.mono(x + 12, y + 47 + i * 20, row, "ink" if row[0] in "#→" else "muted", "start")
    g.legend(416, [(g.sw_box("accent@0.10", "accent"), "Everything hangs from the piece"), (g.sw_box("ink@0.05", "muted"), "Link table with facts of its own"), (lambda x, y: g.mono(x + 12, y + 3, "# →", "ink"), "Primary and foreign key")])


# ---------------------------------------------------------------- timeline: a village library, days to scale
DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
EVENTS = [(1, 20, "20 Jan", "Keys handed over", "an empty bakery", False), (3, 3, "3 Mar", "Floor gives way", "eleven weeks lost", True), (5, 19, "19 May", "New floor in", "oak, second hand", False),
          (7, 7, "7 Jul", "Shelves up", "built by the choir", False), (8, 25, "25 Aug", "Books arrive", "4,200 in two vans", False), (10, 4, "4 Oct", "First loan", "to a six-year-old", True), (12, 12, "12 Dec", "Loan 5,000", "a Friday", False)]


def timeline(g):
    at = lambda m, d: 80 + (sum(DAYS[:m - 1]) + d - 1) * 840 / 365
    y = 192
    g.rect(at(3, 3), y - 5, at(5, 19) - at(3, 3), 10, "accent@0.12")
    g.line(80, y, 920, y, "ink", 1)
    for m in range(1, 13):
        g.line(at(m, 1), y - 4, at(m, 1), y + 4, "ink@0.40", 1)
    g.line(920, y - 4, 920, y + 4, "ink@0.40", 1)
    for m in range(1, 13):
        g.mono(at(m, 1) + 35, y + 20, "JFMAMJJASOND"[m - 1], size=8)
    for i, (m, d, when, name, sub, hot) in enumerate(EVENTS):
        x, up = at(m, d), i % 2 == 0
        far = (108 if up else 268)
        g.line(x, y - 8 if up else y + 28, x, far + 8 if up else far - 16, "accent@0.50" if hot else "ink@0.30", 1)
        g.circle(x, y, 6 if hot else 4, "accent" if hot else "ink", "paper", 1.5)
        top = far - 32 if up else far
        g.mono(x, top, when, "accent" if hot else "muted", weight=600 if hot else 400)
        g.name(x, top + 16, name, size=13 if hot else 12)
        g.mono(x, top + 30, sub)
    g.legend(340, [(lambda x, yy: g.circle(x + 12, yy, 5, "accent"), "The setback and the opening"), (lambda x, yy: g.circle(x + 12, yy, 4, "ink"), "Other dates"), (g.sw_box("accent@0.12"), "Closed for repair")])
    g.source(380, "2025, ONE DAY IS 2.3 PX. SAMPLE DATA")


# ---------------------------------------------------------------- swimlane: a broken street light
def swimlane(g):
    lanes = ["Resident", "Council desk", "Electrician", "Parts store"]
    for i, lane in enumerate(lanes):
        y = 32 + i * 88
        g.rect(160, y, 800, 88, "ink@0.02" if i % 2 == 0 else "none")
        g.line(40, y, 960, y, "ink@0.25" if i == 0 else "ink@0.10", 1)
        g.eyebrow(40, y + 48, lane)
    g.line(40, 384, 960, 384, "ink@0.25", 1)
    g.line(160, 32, 160, 384, "ink@0.25", 1)
    box = {"report": (184, 0, "Reports the light", "pole number"), "sort": (184, 1, "Finds the pole", "on the map"), "visit": (360, 2, "Climbs and looks", "same day"),
           "pick": (536, 3, "Picks the lamp", "from the shelf"), "fit": (712, 2, "Fits the lamp", "tests at dusk"), "tell": (808, 0, "Gets a text", "\"it's back on\""), "close": (712, 1, "Closes the case", "keeps the record")}
    mid = lambda k: (box[k][0], 32 + box[k][1] * 88 + 44)
    g.wire([(256, 100), (256, 140)])
    g.wire([(328, 164), (432, 164), (432, 228)])
    g.wire([(504, 252), (608, 252), (608, 316)], "accent", sw=1.4)
    g.wire([(680, 340), (784, 340), (784, 276)], "accent", sw=1.4)
    g.wire([(784, 228), (784, 188)])
    g.wire([(856, 164), (904, 164), (904, 100)])
    g.wire([(360, 264), (232, 264), (232, 188)], dash="5,4")
    g.label(556, 242, "WHICH LAMP?", "accent")
    g.label(296, 282, "WRONG POLE")
    for k, (x, lane, name, sub) in box.items():
        y = mid(k)[1]
        g.node(x, y - 24, 144, 48, name, sub, kind="focal" if k == "pick" else "backend")
    g.legend(412, [(g.sw_box("accent@0.10", "accent"), "Second trip: the van carries no lamps"), (g.sw_line("accent"), "Costliest handoff"), (g.sw_line("muted", "5,4"), "Sent back")])


# ---------------------------------------------------------------- tree: a photo archive, filed
def tree(g):
    root, mids = (420, 40, "Family photos", "11,300 pictures"), [(120, "People", "by name"), (420, "Places", "by address"), (720, "Occasions", "by year")]
    kids = {0: [(40, "Grandparents", "glass plates"), (216, "Cousins", "phones")], 1: [(420, "The old house", "sold in 1994")], 2: [(632, "Weddings", "six albums"), (808, "Unsorted", "2,900 left")]}
    g.wire([(500, 88), (500, 176)], head=False)
    for x, _, _ in (mids[0], mids[2]):
        g.wire([(500, 132), (x + 80, 132), (x + 80, 176)], head=False)
    for i, row in kids.items():
        px = mids[i][0] + 80
        g.line(px, 224, px, 268, "muted", 1)
        for x, _, _ in row:
            cx = x + (80 if len(row) == 1 else 76)
            g.wire([(px, 268), (cx, 268), (cx, 312)] if cx != px else [(px, 268), (px, 312)], head=False)
    g.node(root[0], root[1], 160, 48, root[2], root[3], kind="input")
    for x, name, sub in mids:
        g.node(x, 176, 160, 48, name, sub)
    for i, row in kids.items():
        for x, name, sub in row:
            g.node(x, 312, 160 if len(row) == 1 else 152, 48, name, sub, kind="focal" if name == "Unsorted" else "store")
    g.note(960, 388, "one rainy weekend a year", anchor="end")
    g.legend(412, [(g.sw_box("base", "ink"), "How we split it"), (g.sw_box("ink@0.05", "muted"), "Where pictures live"), (g.sw_box("accent@0.10", "accent"), "Still in shoe boxes")])


# ---------------------------------------------------------------- layers: where a shelf price comes from
def layers(g):
    rows = [("Shelf label", "what you read", "minutes behind"), ("Till", "what you pay", "asks the shop"), ("Shop system", "local offers live here", "one per shop"),
            ("Chain catalogue", "the list price", "changes at 02:00"), ("Supplier feed", "cost and pack size", "arrives weekly")]
    for i, (name, what, how) in enumerate(rows):
        y, hot = 40 + i * 68, i == 2
        g.rect(112, y, 848, 68, "accent@0.10" if hot else "base" if i % 2 == 0 else "ink@0.04", None)
        g.mono(136, y + 38, f"L{5 - i}", "accent" if hot else "muted", size=9)
        g.name(184, y + 39, name, "accent" if hot else "ink", "start", 16)
        g.caption(392, y + 38, what, anchor="start")
        g.mono(936, y + 38, how, anchor="end", size=10)
        if i:
            g.line(112, y, 960, y, "ink@0.12", 1)
    g.rect(112, 40, 848, 340, "none", "ink@0.30", 1, 6)
    g.rect(112, 176, 848, 68, "none", "accent", 1.2)
    g.wire([(64, 48), (64, 372)])
    g.eyebrow(40, 32, "Asks")
    g.legend(416, [(g.sw_box("accent@0.10", "accent"), "Two prices meet here: look here first when they differ"), (g.sw_line("muted"), "Each layer trusts the one below")])


# ---------------------------------------------------------------- nested: how far one key reaches
def nested(g):
    rings = [("Estate", "gate code", "ink@0.25"), ("Building", "front door key", "ink@0.40"), ("Floor", "lift fob", "muted"), ("Flat", "door key", "ink"), ("Safe", "", "accent")]
    for i, (name, key, tone) in enumerate(rings):
        x, y, w, h, hot = 120 + i * 72, 40 + i * 36, 760 - i * 144, 360 - i * 72, i == 4
        g.rect(x, y, w, h, "accent@0.10" if hot else f"ink@{0.015 + i * 0.01:.3f}", tone, 1.4 if hot else 1, 8)
        if not hot:
            tag = f"{name.upper()} · {key.upper()}"
            g.rect(x + 16, y - 6, len(tag) * 6.1 + 12, 12, "paper")
            g.eyebrow(x + 22, y + 3, tag)
    g.name(500, 218, "The safe", "accent", size=15)
    g.mono(500, 236, "a number in one head")
    g.legend(436, [(g.sw_box("ink@0.03", "ink@0.40"), "Opens for everyone who lives further in"), (g.sw_box("accent@0.10", "accent"), "The only level with no spare")])


SPECS = [
    Spec("architecture", "Architecture", "The locker opens without a signal", "A street parcel locker keeps the day's codes on its own panel and syncs with the cloud service each morning. The courier's phone, bookings, door events and text messages go through the cloud.", 460, architecture,
         "If the mobile network drops, people can still collect a parcel. Only new bookings wait.",
         [("Panel", "accent", "The part that must not fail", "It holds every code valid today and opens the door by itself. It reports the opening when the line is back."),
          ("Service", "ink", "Decides who may open what", ["Writes bookings to Postgres", "Sends each door event to a stream", "Issues tomorrow's codes at night"]), ("Text", "muted", "Can be late", "A slow message is annoying. It does not lock anybody out.")], "Sample system"),
    Spec("flowchart", "Flowchart", "Is the loaf ready to bake?", "Two checks before baking: if the loaf has not grown by half, wait and look again; if a finger dent no longer fills in, make flatbread; if it fills in slowly, bake.", 572, flowchart,
         "Recipes give a time. Kitchens differ by eight degrees, so ask the dough.",
         [("The dent", "accent", "Slowly is the word", "Fills at once: it needs longer. Fills slowly: bake now. Stays: it has gone too far."), ("Waiting", "ink", "Half an hour a round", "Two rounds are normal in winter."), ("Too late", "muted", "Still dinner", "Oil, salt, a hot pan.")], "From a home kitchen"),
    Spec("sequence", "Sequence", "Borrowing a book at the kiosk", "A reader scans a card at a kiosk. The kiosk asks the catalogue who it is and records the loan, opens the gate, and then sends a receipt by mail without waiting.", 564, sequence,
         "Two questions to the catalogue, one open gate, and a receipt nobody has to wait for.",
         [("Gate", "accent", "Opens on the loan, not the mail", "The due date is the only reply the gate needs."), ("Catalogue", "ink", "Asked twice", ["Who is this, and how many are out?", "Lend this copy"]), ("Receipt", "muted", "Fire and forget", "If the mail server is down, the reader still walks out with the book.")], "Sample system"),
    Spec("state", "State machine", "A book on hold", "A hold starts as waiting, moves to on its way when a copy is found, and to on the shelf when the van arrives. It ends when collected or cancelled. After seven days on the shelf it is released to the next reader.", 432, state,
         "Seven days on the shelf, then the book goes to whoever is next.",
         [("On the shelf", "accent", "The clock starts here", "The message goes out when the van is unpacked, not when the book was found."), ("Released", "ink", "Back in the queue", "The next hold starts from waiting, usually for a few minutes."), ("Cancel", "muted", "Only while waiting", "Once a book is in the van it finishes the trip.")], "Sample rules"),
    Spec("state-lifecycle", "State machine", "A passport renewal, start to end", "Five phases from filled in to delivered. A refused photo sends the renewal back to the start. A person can withdraw after paying, and an officer can refuse.", 492, lifecycle,
         "Five steps forward, one that waits for you, and two ways to end without a passport.",
         [("Photo refused", "accent", "Waits for a person", "The case keeps its number and its fee. It has 60 days."), ("Withdrawn", "ink", "Your choice", "Possible until an officer opens the file."), ("Refused", "muted", "Theirs", "Comes with a reason, and a way to appeal.")], "Sample data"),
    Spec("er", "Entity relationship", "A choir's music, on paper and on loan", "A piece exists as many copies and is sung in many concerts through a programme. Each copy goes out on loans signed by singers.", 460, er,
         "The choir owns pieces, but it loses copies. The model keeps the two apart.",
         [("Piece", "accent", "Not the paper", "One row for the music, however many copies the choir bought."), ("Loan", "ink", "A link with dates", "Who had which copy, and whether it came back."), ("Programme", "muted", "A link with an order", "The same piece may open one concert and close another.")], "Sample schema"),
    Spec("timeline", "Timeline", "A bakery becomes a library", "Timeline of 2025: keys on 20 January, the floor gives way on 3 March, new floor on 19 May, shelves on 7 July, books on 25 August, first loan on 4 October and loan 5,000 on 12 December.", 392, timeline,
         "Eight and a half months from an empty shop to the first loan, eleven weeks of them without a floor.",
         [("3 March", "accent", "The floor", "The ovens had been heavier than anybody wrote down."), ("4 October", "ink", "The opening", "Two weeks late, with every shelf full."), ("12 December", "muted", "5,000 loans", "In ten weeks, in a village of nine hundred.")], "Sample data, dates to scale"),
    Spec("swimlane", "Swimlane", "One dark street light, two trips", "A resident reports a light, the council desk finds the pole, an electrician looks and orders a lamp from the parts store, fits it, and the desk closes the case and texts the resident.", 448, swimlane,
         "The repair takes twenty minutes. Fetching the lamp takes the afternoon.",
         [("The store", "accent", "An avoidable trip", "Six lamp types cover the whole town. A van could carry two of each."), ("Pole number", "ink", "Saves a call", "Without it the desk has to guess from an address."), ("The text", "muted", "Last step", "People report the next one when they hear about the last one.")], "Sample process"),
    Spec("tree", "Tree", "How the family photos are filed", "Eleven thousand photos split by people, places and occasions, then into grandparents, cousins, the old house, weddings and an unsorted pile of 2,900.", 448, tree,
         "Three ways in, so that nobody has to remember the year.",
         [("Unsorted", "accent", "2,900 to go", "Shoe boxes from the attic. Most have a date on the back."), ("People", "ink", "Used most", "Someone always wants a picture of one person."), ("Places", "muted", "One house", "It earned a branch of its own.")], "Sample data"),
    Spec("layers", "Layer stack", "Where a shelf price comes from", "Five layers from shelf label to supplier feed. Each asks the one below. The shop system is where a local offer can differ from the chain's list price.", 452, layers,
         "When the label says one thing and the till another, start in the middle.",
         [("Shop system", "accent", "Two prices meet", "The list price comes up from the chain. Offers are typed in here."), ("Label", "ink", "Slow by design", "Paper-like screens update in batches."), ("Feed", "muted", "Rarely to blame", "It carries cost, not price.")], "Sample system"),
    Spec("nested", "Nested", "Five locks, one after another", "Five nested levels, from the estate gate through building, floor and flat to a safe that only one person can open.", 472, nested,
         "Losing a key is a nuisance. Losing the last number is a locksmith.",
         [("The safe", "accent", "No spare", "Write the number down and give it to someone who lives elsewhere."), ("Outer rings", "ink", "Shared", "The gate code has not changed since the gate was built."), ("Flat", "muted", "Two keys", "One is with the neighbour.")], "Sample data"),
]
