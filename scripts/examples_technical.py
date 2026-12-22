"""Drawings for the technical types: classes, modules, machines, tables, platforms and maps."""
from __future__ import annotations

from figkit import Spec


# ---------------------------------------------------------------- uml-class: tram tickets
def classbox(g, x, y, w, name, attrs=(), ops=(), stereo="", focal=False, abstract=False):
    head = 40 if stereo else 28
    h = head + sum(len(part) * 16 + 12 for part in (attrs, ops) if part)
    g.rect(x, y, w, h, "paper", rx=6)
    g.rect(x, y, w, h, "accent@0.10" if focal else "base", "accent" if focal else "ink", 1.2 if focal else 1, 6)
    if stereo:
        g.mono(x + w / 2, y + 15, f"«{stereo}»", size=8)
    g.text(x + w / 2, y + head - 9, name, 12, weight=600, fill="accent" if focal else "ink", anchor="middle", italic=abstract)
    top = y + head
    for part in (attrs, ops):
        if part:
            g.line(x, top, x + w, top, "accent@0.50" if focal else "ink@0.30", 0.8)
            for i, row in enumerate(part):
                g.mono(x + 12, top + 17 + i * 16, row, "ink", "start")
            top += len(part) * 16 + 12


def triangle(g, x, y, side):
    """A hollow arrowhead whose tip is (x, y); ``side`` is where the line comes from."""
    pts = [(x, y), (x - 7, y + 12), (x + 7, y + 12)] if side == "below" else [(x, y), (x + 12, y - 7), (x + 12, y + 7)]
    g.poly(pts, "paper", "ink", 1.2)


def lozenge(g, x, y, fill, way=-1):
    """A diamond beside its owner's edge at (x, y)."""
    g.poly([(x, y), (x + way * 8, y - 5), (x + way * 16, y), (x + way * 8, y + 5)], fill, "ink", 1.2)


def uml_class(g):
    g.line(256, 104, 400, 104, "ink", 1.2, "5,4")
    triangle(g, 240, 104, "right")
    g.line(600, 104, 744, 104, "ink", 1.2)
    lozenge(g, 760, 104, "paper")
    g.wire([(140, 296), (140, 148)], dash="4,3")
    g.wire([(860, 296), (860, 212), (500, 212), (500, 172)], "ink", sw=1.2, head=False)
    g.line(620, 296, 620, 212, "ink", 1.2)
    triangle(g, 500, 160, "below")
    g.wire([(240, 340), (280, 340)])
    g.line(480, 340, 504, 340, "ink", 1.2)
    lozenge(g, 520, 340, "ink")
    g.label(328, 94, "IS A")
    g.label(728, 90, "0..*", anchor="middle")
    g.label(620, 90, "1")
    g.label(152, 224, "ASKS", anchor="start")
    g.label(260, 330, "ADDS")
    classbox(g, 40, 80, 200, "Checkable", (), ("+ isValid(now): bool",), "interface")
    classbox(g, 400, 56, 200, "Ticket", ("- boughtAt: Instant", "- zone: Zone"), ("+ isValid(now): bool",), focal=True, abstract=True)
    classbox(g, 760, 56, 200, "Wallet", ("- owner: RiderId",), ("+ add(t: Ticket)", "+ best(now): Ticket"))
    classbox(g, 40, 296, 200, "Inspector", ("- badge: string",), ("+ check(c: Checkable)",))
    classbox(g, 280, 312, 200, "Stamp", ("+ at: Instant", "+ tram: TramId"))
    classbox(g, 520, 296, 200, "SingleTicket", ("- stamp: Stamp",), ("+ stampOn(tram)",))
    classbox(g, 760, 296, 200, "DayPass", ("- validOn: Date",), ("+ isValid(now): bool",))
    keys = [("Inherits", lambda a, b: (g.line(a + 10, b, a + 24, b, "ink", 1.2), triangle(g, a, b, "right"))),
            ("Implements", lambda a, b: (g.line(a + 12, b, a + 28, b, "ink", 1.2, "5,4"), triangle(g, a, b, "right"))),
            ("Made of", lambda a, b: (g.line(a + 14, b, a + 26, b, "ink", 1.2), lozenge(g, a, b, "ink", 1))),
            ("Holds", lambda a, b: (g.line(a + 14, b, a + 26, b, "ink", 1.2), lozenge(g, a, b, "paper", 1))),
            ("Knows", lambda a, b: g.wire([(a, b), (a + 24, b)])), ("Uses", lambda a, b: g.wire([(a, b), (a + 24, b)], dash="4,3"))]
    g.legend(432, [(draw, text) for text, draw in keys])


# ---------------------------------------------------------------- dependency: weather station firmware
def dependency(g):
    col, row = {"l": 220, "m": 500, "r": 780}, [48, 168, 288, 408]
    g.wire([(460, 104), (460, 136), (220, 136), (220, 168)])
    g.wire([(500, 104), (500, 168)])
    g.wire([(540, 104), (540, 136), (780, 136), (780, 168)])
    g.wire([(200, 224), (200, 288)])
    g.wire([(460, 224), (460, 256), (240, 256), (240, 288)])
    g.wire([(480, 224), (480, 408)])
    g.wire([(780, 224), (780, 288)])
    g.wire([(780, 344), (780, 376), (520, 376), (520, 408)])
    g.wire([(220, 344), (220, 408)])
    g.wire([(580, 436), (920, 436), (920, 196), (860, 196)], "accent", "5,4", 1.4)
    g.label(908, 320, "CYCLE", "accent", "end")
    nodes = [("m", 0, "station", "main loop", "own", 0), ("l", 1, "screen", "e-paper pages", "own", 0), ("m", 1, "readings", "every 5 minutes", "own", 0),
             ("r", 1, "uplink", "sends to the club", "own", 2), ("l", 2, "i2c", "sensor bus", "lib", 2), ("r", 2, "tls", "checks certificates", "lib", 0),
             ("l", 3, "board", "vendor sdk", "leaf", 0), ("m", 3, "clock", "what time is it", "own", 2)]
    for c, r, name, sub, kind, count in nodes:
        x, y = col[c] - 80, row[r]
        g.node(x, y, 160, 56, name, sub, kind={"own": "backend", "lib": "external", "leaf": "store"}[kind])
        if count:
            g.mono(x + 152, y + 14, f"{count} IN", anchor="end", size=8)
    g.note(620, 468, "it needs the internet to learn the time,", size=14)
    g.note(620, 488, "and the time to trust the internet", size=14)
    g.legend(520, [(g.sw_box("base", "ink"), "Our code"), (g.sw_box("ink@0.03", "ink@0.30"), "Library"), (g.sw_box("ink@0.05", "muted"), "Leaf"),
                   (g.sw_line("muted"), "Depends on what it points at"), (g.sw_line("accent", "5,4"), "Closes a cycle")])


# ---------------------------------------------------------------- deployment: a school timetable
def deployment(g):
    def machine(x, y, w, name, tag, artifacts, focal=False, badge=""):
        h = 48 + 32 * len(artifacts)
        g.rect(x, y, w, h, "paper", rx=6)
        g.rect(x, y, w, h, "accent@0.10" if focal else "base", "accent" if focal else "ink", 1.2 if focal else 1, 6)
        tw = len(tag) * 5.4 + 8
        g.rect(x + 8, y + 8, tw, 12, "none", "accent@0.50" if focal else "ink@0.30", 0.8, 2)
        g.mono(x + 8 + tw / 2, y + 17, tag, "accent" if focal else "muted", size=8)
        if badge:
            g.mono(x + w - 10, y + 17, badge, "ink", "end", 9, 600)
        g.name(x + 12, y + 38, name, "accent" if focal else "ink", "start")
        for i, (what, version) in enumerate(artifacts):
            top = y + 48 + i * 32
            g.rect(x + 8, top, w - 16, 24, "ink@0.05", rx=4)
            g.text(x + 16, top + 16, what, 12)
            g.mono(x + w - 16, top + 16, version, anchor="end")
    g.zone(40, 56, 216, 160, "Edge / 30 cities", "4,4")
    g.zone(344, 56, 272, 384, "School / basement", "4,4")
    g.zone(720, 272, 240, 152, "Rented / next town", "4,4")
    g.wire([(240, 152), (376, 152)], "link")
    g.wire([(480, 200), (480, 304)])
    g.wire([(584, 360), (736, 360)], "accent", "5,4", 1.4)
    g.label(300, 142, "HTTPS:443", "link")
    g.label(492, 248, "TCP:5432", anchor="start")
    g.label(668, 350, "WAL STREAM", "accent")
    machine(56, 96, 184, "Page cache", "CDN", [("pages", "build 212")])
    machine(376, 88, 208, "Web server", "VM", [("timetable", "4.2.0"), ("nginx", "1.27")], badge="x2")
    machine(376, 304, 208, "Database", "VM", [("postgres", "16.4"), ("timetables", "schema 31")], True)
    machine(736, 312, 208, "Standby", "VM", [("postgres", "16.4")])
    g.note(720, 128, "if the basement floods,")
    g.note(720, 148, "Monday still has a timetable")
    g.legend(472, [(g.sw_box("accent@0.10", "accent"), "Only copy that takes changes"), (g.sw_line("link"), "Crosses a zone"),
                   (g.sw_line("muted"), "Stays inside"), (g.sw_line("accent", "5,4"), "Replication")])


# ---------------------------------------------------------------- db-schema: a swimming club
def db_schema(g):
    def table(x, y, w, name, rows, focal=False):
        h = 32 + 24 * len(rows)
        g.rect(x, y, w, h, "paper", rx=6)
        g.rect(x, y, w, h, "base", "ink", 1, 6)
        g.path(f"M {x} {y + 32} V {y + 6} Q {x} {y} {x + 6} {y} H {x + w - 6} Q {x + w} {y} {x + w} {y + 6} V {y + 32} Z",
               "accent@0.10" if focal else "ink@0.05", "accent" if focal else "ink", 1.2 if focal else 1)
        g.name(x + 12, y + 20, name, "accent" if focal else "ink", "start")
        g.mono(x + w - 12, y + 20, "TABLE", "accent" if focal else "muted", "end", 8)
        for i, (column, kind, *chips) in enumerate(rows):
            top = y + 32 + i * 24
            if i % 2:
                g.rect(x + 1, top, w - 2, 23, "ink@0.02")
            g.text(x + 12, top + 16, column, 12)
            cx = x + 88
            for chip in chips:
                g.rect(cx, top + 6, 18, 12, "none", "ink@0.30", 0.8, 2)
                g.mono(cx + 9, top + 15, chip, "ink", size=8)
                cx += 22
            g.mono(x + w - 12, top + 16, kind, anchor="end")
    g.zone(32, 32, 584, 392, "Club", "4,4")
    g.zone(712, 32, 248, 200, "Billing", "4,4")
    g.wire([(256, 148), (272, 148), (272, 124), (392, 124)], "accent", sw=1.4)
    g.wire([(256, 172), (288, 172), (288, 332), (392, 332)])
    g.wire([(736, 148), (696, 148), (696, 124), (600, 124)])
    g.label(332, 114, "ON DELETE CASCADE", "accent")
    g.label(300, 262, "ON DELETE RESTRICT", anchor="start")
    g.label(664, 114, "ON DELETE SET NULL")
    table(48, 80, 208, "club.bookings", [("id", "uuid", "PK"), ("member_id", "uuid", "FK", "NN"), ("lane_id", "int", "FK", "NN"), ("starts_at", "timestamptz", "NN")], True)
    table(392, 80, 208, "club.members", [("id", "uuid", "PK"), ("email", "text", "UQ"), ("name", "text", "NN"), ("joined_on", "date")])
    table(392, 288, 208, "club.lanes", [("id", "int", "PK"), ("pool", "text", "NN"), ("closed_on", "date")])
    table(736, 80, 208, "billing.invoices", [("id", "uuid", "PK"), ("member_id", "uuid", "FK"), ("amount", "numeric", "NN"), ("paid_on", "date")])
    g.eyebrow(48, 232, "Indexes")
    g.mono(48, 250, "unique (lane_id, starts_at)", anchor="start")
    g.note(712, 280, "delete a member: the bookings go,")
    g.note(712, 300, "the invoices stay for the auditor")
    g.legend(456, [(g.sw_line("accent"), "Deletes rows in the accented table"), (g.sw_line("muted"), "Blocks, or clears the link"),
                   (lambda a, b: g.mono(a, b + 3, "PK FK", "ink", "start"), "Keys"), (lambda a, b: g.mono(a, b + 3, "UQ NN", "ink", "start"), "Unique, not null")])


# ---------------------------------------------------------------- data-flow: a jar of honey
CHIPS = {"LS": 0, "DB": 1, "TB": 2, "FL": 3, "WB": None}
CHIP_WORDS = {"LS": "live readings", "DB": "raw records", "TB": "clean table", "FL": "file or paper", "WB": "public page"}


def chip(g, x, y, code):
    i = CHIPS[code]
    g.rect(x, y, 16, 8, "soft" if i is None else f"series-{i + 1}", rx=2)
    g.text(x + 8, y + 6, code, 5, "'Paper Mono', monospace", 700, "paper", "middle")


def cell(g, cx, top, key, title, sub, tool, left=None, right=None, focal=False):
    """One 100 by 64 node of the lane grid."""
    x, y = cx - 50, top + 8
    g.rect(x, y, 100, 64, "paper", rx=6)
    g.rect(x, y, 100, 64, "accent@0.10" if focal else "base", "accent" if focal else "ink@0.30", 1.2 if focal else 1, 6)
    g.rect(x + 4, y + 4, 20, 10, "accent@0.20" if focal else "ink@0.12", rx=2)
    g.text(x + 14, y + 11.5, key, 6, "'Paper Mono', monospace", 600, "accent" if focal else "muted", "middle")
    g.name(cx, y + 26, title, size=9)
    g.mono(cx, y + 38, sub, size=6.5)
    g.mono(cx, y + 49, tool, size=6.5)
    if left:
        chip(g, x + 4, y + 54, left)
    if right:
        chip(g, x + 80, y + 54, right)


def data_flow(g):
    steps, focal = ["SAMPLE", "COUNT", "GRADE", "PRINT", "SELL"], 2
    lanes = ["BEEKEEPER", "LAB", "CO-OP"]
    foot = 36 + 80 * len(lanes)
    cx = [196 + 112 * j for j in range(len(steps))]
    g.dots(g.vw, foot)
    for k, lane in enumerate(lanes):
        if k % 2 == 0:
            g.rect(140, 36 + 80 * k, g.vw - 140, 80, "ink@0.02")
        g.line(0, 36 + 80 * k, g.vw, 36 + 80 * k, "ink@0.12", 0.8)
        g.text(70, 80 + 80 * k, lane, 8, "'Paper Mono', monospace", 500, "muted", "middle", "0.08em")
    g.line(140, 36, 140, foot, "ink@0.20", 1)
    for j, step in enumerate(steps):
        hot = j == focal
        g.rect(cx[j] - 16, 4, 32, 16, "accent@0.20" if hot else "ink@0.12", rx=8)
        g.mono(cx[j], 15, f"{j + 1:02d}", "accent" if hot else "muted", size=8, weight=600)
        g.text(cx[j], 30, step, 6, "'Paper Mono', monospace", 400, "accent" if hot else "muted", "middle", "0.12em")
    g.wire([(cx[0] + 50, 76), (cx[1], 76), (cx[1], 124)], sw=1)
    g.wire([(cx[1] + 50, 156), (cx[2], 156), (cx[2], 204)], "accent")
    g.wire([(cx[2] + 50, 236), (cx[3] - 50, 236)], sw=1)
    g.wire([(cx[3] + 50, 236), (cx[4], 236), (cx[4], 108)], sw=1)
    g.label(cx[2] + 12, 184, "POLLEN COUNT", "accent", "start")
    cell(g, cx[0], 36, "BEE", "Fill a sample jar", "hive → 50 g", "paper tag", None, "FL")
    cell(g, cx[1], 116, "LAB", "Count the pollen", "slide → 300 grains", "microscope", "FL", "DB")
    cell(g, cx[2], 196, "COP", "Grade the batch", "counts → grade", "house rules 2025", "DB", "TB", True)
    cell(g, cx[3], 196, "COP", "Print the labels", "grade → origin", "label printer", "TB", "FL")
    cell(g, cx[4], 36, "BEE", "Sell at the market", "jar with its origin", "stall 14", "FL")
    g.line(0, foot, g.vw, foot, "ink@0.12", 0.8)
    g.eyebrow(148, foot + 24, "Data")
    for i, code in enumerate(["FL", "DB", "TB"]):
        chip(g, 196 + i * 108, foot + 17, code)
        g.text(218 + i * 108, foot + 24, CHIP_WORDS[code], 9, fill="muted")
    g.text(528, foot + 24, "left goes in, right comes out", 9, fill="muted")
    g.eyebrow(148, foot + 48, "Flow")
    for i, (stroke, words) in enumerate([("accent", "decides the grade"), ("muted", "ordinary hand-over")]):
        g.line(196 + i * 132, foot + 45, 216 + i * 132, foot + 45, stroke, 1.2)
        g.text(222 + i * 132, foot + 48, words, 9, fill="muted")


# ---------------------------------------------------------------- dp-integration: a town's water data
def dp_integration(g):
    def side(x, y, name, sub, icon):
        g.rect(x, y, 160, 64, "paper", rx=6)
        g.rect(x, y, 160, 64, "muted@0.06" if g.skin == "light" else "ink@0.06", "soft" if g.skin == "light" else "ink@0.30", 1, 6)
        g.icon(x + 12, y + 20, icon, "muted")
        g.name(x + 44, y + 30, name, anchor="start")
        g.mono(x + 44, y + 45, sub, anchor="start")

    def core(x, y, w, h, name, sub, icon, focal=False):
        ink = "accent" if focal else "ink"
        g.rect(x, y, w, h, "paper", rx=6)
        g.rect(x, y, w, h, "accent@0.10" if focal else "ink@0.05", "accent" if focal else "ink@0.30", 1.2 if focal else 1, 6)
        g.icon(x + 14, y + (h - 24) / 2, icon, ink)
        g.name(x + 48, y + h / 2 - 2, name, ink, "start")
        g.mono(x + 48, y + h / 2 + 13, sub, anchor="start")
    row = [92 + 88 * k for k in range(4)]
    g.rect(260, 72, 696, 336, "ink@0.02", "ink@0.30", 1, 8)
    g.rect(520, 64, 176, 16, "paper")
    g.text(608, 76, "WATER DATA PLATFORM", 9, "'Paper Mono', monospace", 600, "ink", "middle", "0.12em")
    g.wire([(480, 296), (480, 248)], dash="4,3", sw=1)
    g.wire([(736, 296), (736, 248)], dash="4,3", sw=1)
    for k, (enter, turn) in enumerate([(188, 376), (212, 376), (224, 352), (236, 376)]):
        y = row[k] + 32
        g.wire([(200, y), (400, y)] if y == enter else [(200, y), (turn, y), (turn, enter), (400, enter)], "accent")
        g.label(230, y - 10, ("MQTT", "CDC", "SFTP", "HTTPS")[k], "accent")
    g.wire([(560, 212), (656, 212)], "accent", sw=1.4)
    g.label(608, 202, "READ", "accent")
    for k, leave in enumerate((192, 212, 232)):
        y = row[k] + 32
        g.wire([(816, leave), (1000, leave)] if y == leave else [(816, leave), (848, leave), (848, y), (1000, y)], "accent")
        g.label(978, y - 10, ("SQL", "JDBC", "CSV")[k], "accent")
    g.wire([(316, 460), (316, 408)], "accent", "5,4")
    g.wire([(884, 460), (884, 408)], "accent", "5,4")
    for k, spec in enumerate([("Smart meters", "9,400 homes", "monitoring"), ("Billing", "postgres", "database"), ("Lab results", "weekly file", "file"), ("Weather", "met office", "cloud")]):
        side(40, row[k], *spec)
    for k, spec in enumerate([("Leak map", "night crew", "search"), ("Finance", "monthly", "excel"), ("Public page", "open data", "internet")]):
        side(1000, row[k], *spec)
    core(400, 296, 416, 56, "Nightly schedule", "starts at 02:00, retries twice, then texts the duty phone", "sync")
    core(400, 176, 160, 72, "Raw store", "kept as sent", "bucket", True)
    core(656, 176, 160, 72, "Query engine", "one answer", "search", True)
    g.note(400, 128, "a litre is counted once, whoever asks")
    core(40, 460, 552, 56, "Staff login", "every read is tied to a person", "key")
    core(608, 460, 552, 56, "Audit log", "kept seven years", "log")
    g.legend(552, [(g.sw_box("accent@0.10", "accent"), "The pair everything meets in"), (g.sw_line("accent"), "Touches that pair"),
                   (g.sw_line("muted", "4,3"), "Starts a job"), (g.sw_line("accent", "5,4"), "Covers the whole platform")])


# ---------------------------------------------------------------- dp-security-matrix: a small clinic
LEVELS = {"full": ("ink@0.18", "ink", 600), "write": ("base", "ink", 400), "read": ("muted@0.08", "muted", 400), "none": ("paper", "soft", 400)}


def dp_security_matrix(g):
    roles = [("Doctor", "GRP-DOCTORS"), ("Nurse", "GRP-NURSES"), ("Front desk", "GRP-DESK"), ("Lab", "GRP-LAB"), ("Patient", "GRP-PORTAL")]
    rows = [("Appointments", "CAL", "Write Write Full None Request"), ("Visit notes", "EHR", "Write Write None None Read"),
            ("Lab results", "LIS", "Read Read None Write Read"), ("Invoices", "ERP", "None None Write None Read"),
            ("Access log", "SIEM", "None None None None None")]
    style = {"Write": "write", "Full": "full", "Read": "read", "None": "none", "Request": "write"}
    g.rect(12, 72, 208, 52, "base", "ink@0.12", 0.8, 6)
    g.name(24, 96, "Record", anchor="start", size=11)
    g.mono(24, 112, "by login group", anchor="start")
    for j, (name, code) in enumerate(roles):
        x = 232 + j * 164
        g.rect(x, 72, 148, 52, "ink", rx=6)
        g.name(x + 74, 92, name, "paper", size=11)
        g.mono(x + 74, 108, code, "paper")
    for k, (name, hint, values) in enumerate(rows):
        y = 140 + k * 40
        g.rect(12, y, 208, 36, "base", "ink@0.12", 0.8, 4)
        g.name(24, y + 22, name, anchor="start", size=11)
        g.mono(208, y + 22, hint, anchor="end")
        for j, value in enumerate(values.split()):
            x = 232 + j * 164
            if (k, j) == (2, 4):
                g.rect(x, y, 148, 36, "accent@0.10", "accent", 1.4, 4)
                g.text(x + 74, y + 17, value, 10, weight=600, fill="accent", anchor="middle")
                g.mono(x + 74, y + 29, "once a doctor signs", "accent", size=8)
                continue
            fill, ink, weight = LEVELS[style[value]]
            g.rect(x, y, 148, 36, fill, "ink@0.12", 0.8, 4)
            g.text(x + 74, y + 22, value, 10, weight=weight, fill=ink, anchor="middle")
    g.legend(356, [(g.sw_box("ink@0.18", "ink@0.12"), "Full"), (g.sw_box("base", "ink@0.12"), "Write or ask"), (g.sw_box("muted@0.08", "ink@0.12"), "Read"),
                   (g.sw_box("paper", "ink@0.12"), "No access"), (g.sw_box("accent@0.10", "accent"), "The rule we argued about")])


# ---------------------------------------------------------------- wardley: a village radio station
def wardley(g):
    left, right, top, foot = 80, 960, 48, 424
    span = (right - left) / 4
    for i in (1, 2, 3):
        g.line(left + i * span, top, left + i * span, foot, "ink@0.12", 0.8, "4,4")
    g.line(left, top, left, foot, "ink@0.20")
    g.line(left, foot, right, foot, "ink@0.20")
    for i, stage in enumerate(("Genesis", "Custom-built", "Product", "Commodity")):
        g.mono(left + i * span + 8, foot + 16, stage, anchor="start")
    g.mono(left - 8, top + 8, "seen by", anchor="end", size=8)
    g.mono(left - 8, top + 18, "listeners", anchor="end", size=8)
    g.mono(left - 8, foot - 4, "hidden", anchor="end", size=8)
    at = {"who": (560, 72, "Listener", "t"), "show": (400, 144, "Evening show", "l"), "fm": (780, 160, "FM signal", "r"), "stream": (680, 208, "Live stream", "l"),
          "text": (216, 232, "Captions, live", "b"), "crew": (352, 288, "Volunteer rota", "l"), "mast": (828, 304, "Mast on the hill", "l"),
          "host": (892, 256, "Hosting", "r"), "power": (924, 384, "Electricity", "l")}
    for a, b in (("who", "show"), ("who", "fm"), ("who", "stream"), ("show", "crew"), ("show", "text"), ("stream", "host"), ("fm", "mast"), ("mast", "power"), ("host", "power")):
        (x1, y1), (x2, y2) = at[a][:2], at[b][:2]
        g.line(x1, y1, x2, y2, "muted", 0.8)
    g.wire([(224, 232), (520, 232)], "accent", "5,4", 1.4)
    g.label(456, 222, "BY NEXT YEAR", "accent")
    for key, (x, y, name, side) in at.items():
        hot = key == "text"
        g.circle(x, y, 6, "paper")
        g.circle(x, y, 6, "accent@0.20" if hot else "paper", "accent" if hot else "ink", 1.2)
        dx, dy, anchor = {"t": (0, -12, "middle"), "b": (0, 20, "middle"), "l": (-12, 4, "end"), "r": (12, 4, "start")}[side]
        g.name(x + dx, y + dy, name, "accent" if hot else "ink", anchor)
    g.legend(464, [(lambda a, b: g.circle(a + 12, b, 6, "paper", "ink", 1.2), "Something the station needs"), (g.sw_line("muted", sw=0.8), "Higher one needs the lower one"),
                   (g.sw_line("accent", "5,4"), "Where we think it is going")])
    g.source(520, "Placed by the station committee, March 2025. A judgement, not a measurement.")


SPECS = [
    Spec("uml-class", "UML class", "What makes a tram ticket valid",
         "An abstract Ticket implements the Checkable interface. SingleTicket and DayPass inherit from it, a SingleTicket is made of a Stamp, a Wallet holds many tickets, and an Inspector asks any Checkable whether it is valid.",
         480, uml_class, "The inspector never asks which kind of ticket it is. It asks one question, and each kind knows how to answer.",
         [("One question", "accent", "isValid(now)", "Every ticket answers it. The inspector's app has no list of ticket kinds to keep up to date."),
          ("Made of", "ink", "A stamp dies with its ticket", "Throw the single ticket away and the stamp goes too. That is why the diamond is filled."),
          ("Holds", "muted", "A ticket outlives its wallet", "Move it to a new phone and it is the same ticket.")], "Sample classes · tram tickets"),
    Spec("dependency", "Dependency graph", "The clock and the internet need each other",
         "Weather station modules by what they depend on. Everything points down except one edge: the clock depends on the uplink, which depends on TLS, which depends on the clock.",
         568, dependency, "Eight modules of a small weather station. Every line runs down except one. It goes back up, and that is why the station hangs after a power cut.",
         [("The cycle", "accent", "clock → uplink → tls → clock", "TLS refuses a certificate when the date is 1970. The date comes over the network. Neither can go first."),
          ("The way out", "ink", "A battery on the clock", "With a stored time that is roughly right, TLS starts and the clock corrects itself later.")], "Sample modules · weather station firmware"),
    Spec("deployment", "Deployment", "The timetable lives in the basement",
         "A page cache at the edge calls two web servers in the school basement. They use one database there, which streams its log to a standby in the next town.",
         520, deployment, "Where each part of a school timetable runs, and what happens to it when the basement does not.",
         [("One of it", "accent", "The database takes every change", "There are two web servers but one place that writes. The stream to the next town is what makes that acceptable."),
          ("Off site", "ink", "A standby is not a backup", "It copies mistakes as fast as it copies changes. Nightly dumps are kept elsewhere.")], "Sample environment · production"),
    Spec("db-schema", "Database schema", "What goes when a member leaves",
         "Four tables of a swimming club. Deleting a member deletes their bookings, clears the member on their invoices, and a lane with bookings cannot be deleted.",
         504, db_schema, "Three foreign keys, three different answers to the same question: what should happen to the rows that point here?",
         [("Cascade", "accent", "Bookings vanish with the member", "A lane held for someone who left is a lane nobody can use."),
          ("Set null", "ink", "Invoices stay", "The amount and the date survive. Only the name is gone."),
          ("Restrict", "muted", "A booked lane can't be removed", "Close it with a date instead.")], "Sample schema · PostgreSQL types"),
    Spec("data-flow", "Data flow", "How a jar of honey gets its label",
         "A beekeeper sends a sample to the lab, the lab counts pollen, the co-op grades the batch and prints labels, and the beekeeper sells the jars.",
         356, data_flow, "Three hands, five steps. The grade is the co-op's decision, but it rests on a number only the lab can give.",
         [("The turn", "accent", "The grade follows the pollen count", "Lime, clover or mixed: 300 grains under a microscope decide, not the beekeeper's hunch."),
          ("Back again", "ink", "The jar returns with a story", "It leaves the hive as a sample and comes back with an origin on the label.")], "Sample process · honey co-op", vw=728),
    Spec("dp-integration", "Data platform integration", "Who feeds the water data, and who drinks it",
         "Meters, billing, lab results and weather enter one raw store. A query engine reads it and serves the leak map, finance and a public page. Staff login and an audit log cover the platform.",
         600, dp_integration, "Four sources and three readers, each with its own protocol. In the middle, one store and one engine that everything has to pass.",
         [("The pair", "accent", "Raw store and query engine", "The store keeps what was sent. The engine gives one answer to everyone who asks."),
          ("At night", "ink", "One schedule", "It starts at two, because that is when nobody showers and a leak stands out."),
          ("Everywhere", "muted", "Login and audit", "They are drawn under the platform because they belong to all of it.")], "Sample platform · town waterworks", vw=1200),
    Spec("dp-security-matrix", "Access matrix", "Who may open which record",
         "Five kinds of clinic record against five login groups, with the access each group has. Patients read their lab results once a doctor signs them.",
         404, dp_security_matrix, "Every cell is a decision somebody made. One of them took three meetings.",
         [("The argument", "accent", "Patients see lab results after a signature", "Not on the day the lab files them, and not never. A doctor reads first."),
          ("Nobody", "ink", "The access log has no readers here", "The clinic's own staff can't open it. The outside auditor can, and isn't one of these groups.")], "Sample policy · small clinic", vw=1084),
    Spec("wardley", "Wardley map", "What a village radio station stands on",
         "A map from what listeners see down to what they never think about. Live captions are new and custom-built today and expected to become a product.",
         536, wardley, "The show is hand-made and should stay that way. The captions are hand-made too, and shouldn't.",
         [("On the move", "accent", "Live captions", "One volunteer's script today. Several vendors are close to selling it."),
          ("Leave it", "ink", "The evening show", "It is custom-built on purpose. That is what people tune in for."),
          ("Rent it", "muted", "Hosting and power", "Nobody ever chose a station for its electricity.")], "Sample map · made up for this example"),
]
