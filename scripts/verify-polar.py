#!/usr/bin/env python3
"""Check that a polar chart draws the value behind every ray.

Length is the only encoding, so the chart may hold very little: a background,
five rings, one spoke per category, one rule, and per category a ray, a dot and
a printed value:

    <svg data-polar-chart data-polar-cx data-polar-cy data-polar-radius ...>
    <g data-polar-category="12-15" data-polar-index="4" data-polar-value="100">
      <line data-polar-ray .../><circle data-polar-marker .../>
      <text data-polar-value-label ...>100</text>

Anything else (a wedge, a filled circle, a stylesheet that reaches the marks)
can show a quantity the attributes never state, so it is refused. The files
given together are read as variants of one chart and must declare the same data.

    python scripts/verify-polar.py [--all | FILE...]
"""
from __future__ import annotations

import re
import sys
from math import cos, dist, pi, radians, sin
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from pageshell import PAPER_MONO

SLACK = 0.75  # px; less on a tiny chart, where 0.75 px would be a visible share of R
DRAWABLE = frozenset("svg g line circle rect text title desc".split())
LINKS = ("href", "xlink:href", "filter", "clip-path", "mask", "marker-start", "marker-mid", "marker-end")
NUMBERS = ("cx", "cy", "radius", "min", "max", "start-angle", "inner-radius")
GEOMETRY = re.compile(
    r"(?:^|[;{])\s*(?:fill|stroke-width|transform|filter|clip-path|mask|marker-(?:start|mid|end)"
    r"|r|cx|cy|x|y|x1|y1|x2|y2|rx|ry|d|points)\s*:", re.I)
# HTML boxes around the figure; a rule that ends on one of these cannot style a mark.
PAGE_TAGS = frozenset("html body div main header footer section article p h1 h2 h3 h4 h5 h6 ul li".split())
# The figure may take the page's width and keep its own as a minimum; nothing else.
LAYOUT_ONLY = re.compile(r"(?:(?:display:block|width:100%|min-width:\d+(?:px)?);?)*").fullmatch


class Strict(cc.Page):
    """Also remembers what a browser forgives: repeated attributes, stray end tags."""

    def __init__(self, path, source):
        self.repeats, self.strays = [], []
        super().__init__(path, source)

    def _add(self, name, pairs, childless):
        super()._add(name, pairs, childless)
        keys = [key for key, _ in pairs]
        self.repeats += [(self.tags[-1], key) for i, key in enumerate(keys) if key in keys[:i]]

    def handle_endtag(self, name):
        if name not in cc.VOID and (not self._open or self._open[-1].name != name):
            self.strays.append((name, list(self._open)))
        super().handle_endtag(name)

    def handle_startendtag(self, name, pairs):
        self._add(name, pairs, True)

    def unclosed(self, tag):
        return tag in self._open


def style(tag, prop) -> str | None:
    """The winning inline declaration: the last one, unless an earlier is !important."""
    won, locked = None, False
    for part in tag.get("style", "").split(";"):
        name, colon, value = part.partition(":")
        if colon and name.strip().casefold() == prop:
            value, _, priority = value.partition("!")
            important = priority.strip().casefold() == "important"
            if important or not locked:
                won, locked = value.strip().casefold(), locked or important
    return won


def shown(tag, prop) -> str:
    inline = style(tag, prop)
    return tag.get(prop, "").strip().casefold() if inline is None else inline


def vanishes(tag) -> bool:
    """Hides itself and everything inside, whatever the children say."""
    opacity = shown(tag, "opacity")
    level = cc.num(opacity.removesuffix("%"))
    return ("hidden" in tag or tag.get("aria-hidden", "").strip().casefold() == "true"
            or shown(tag, "display") == "none" or (level is not None and level <= 0))


def hidden(tag) -> bool:
    chain = [tag, *tag.above()]
    # Unlike display and opacity, visibility can be switched back on by a child.
    said = (shown(t, "visibility") for t in chain)
    nearest = next((v for v in said if v in ("visible", "hidden", "collapse", "initial")), None)
    return nearest in ("hidden", "collapse") or any(map(vanishes, chain))


def reaches_marks(selector: str) -> bool:
    if not selector or any(c in selector for c in "[#\\"):
        return True
    last = re.split(r"\s+|[>+~]", selector)[-1].split(":", 1)[0]
    # Marks may not carry a class, so a class selector cannot reach them.
    return selector != ":root" and not last.startswith(".") and last.casefold() not in PAGE_TAGS


def stylesheets(page, report) -> None:
    for sheet in page.all("style"):
        css = re.sub(r"/\*.*?\*/", "", sheet.text, flags=re.S).replace(PAPER_MONO, "", 1)
        if re.search(r"@import\b|url\s*\(", css, re.I):
            report(sheet, "a stylesheet loads another file (@import or url()); a polar page must be self-contained")
        if "\\" in css or GEOMETRY.search(css):
            report(sheet, "a stylesheet sets paint or geometry (or hides it behind an escape), "
                          "which can override what the marks declare")
        rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        for _, body in rules:
            for part in body.split(";"):
                probe = cc.Tag("probe", {"style": part}, 0, None)
                if hidden(probe):
                    report(sheet, f"a stylesheet rule `{part.strip()}` can hide the chart or its ancestors")
        reached = []
        for prelude, body in rules:
            if not prelude.strip().startswith("@"):
                layout = [re.sub(r"\s", "", d).casefold() for d in body.split(";") if d.strip()]
                reached += [s for s in map(str.strip, prelude.split(","))
                            if not (s in ("svg", ".plate > svg") and LAYOUT_ONLY(";".join(layout)))
                            and not (s == "*" and layout == ["box-sizing:border-box"]) and reaches_marks(s)]
        if reached or "\\" in css:
            report(sheet, f"the stylesheet selector `{(reached or ['with an escape'])[0]}` can reach into the chart")
    for link in page.all("link"):
        if "stylesheet" in link.get("rel", "").casefold().split():
            url = urlsplit(link.get("href", "").strip())
            if (url.scheme, url.hostname, url.path) != ("https", "fonts.googleapis.com", "/css2"):
                report(link, f"external stylesheet {link.get('href', '')!r}; only Google Fonts may be linked")


def role(tag) -> str | None:
    """Which part of the chart a line, circle or rect claims to be, if exactly one."""
    choices = {"line": ("spoke", "ray", "rule"), "circle": ("ring", "marker"), "rect": ("background",)}
    claimed = [c for c in choices.get(tag.name, ()) if f"data-polar-{c}" in tag]
    return claimed[0] if len(claimed) == 1 else None


def category_of(tag):
    return next((t for t in (tag, *tag.above()) if t.name == "g" and "data-polar-category" in t), None)


def contents(page, chart, inside, report) -> None:
    """Nothing in the chart that could draw, move or restyle a quantity."""
    for tag in inside:
        what = f"<{tag.name}> in the chart"
        if tag is not chart and (tag.name not in DRAWABLE or tag.name == "svg"):
            report(tag, f"{what}: only g, line, circle, rect, text, title and desc may be drawn; "
                        "anything else can encode a wedge or an area")
        for attr in ("style", "class"):
            if attr in tag:
                report(tag, f"{what} has a {attr} attribute; write the paint and geometry as attributes")
        for attr, value in tag.attrs.items():
            value = value.strip().casefold()
            if (attr in LINKS and value not in ("", "none")) or (attr in ("fill", "stroke") and "url(" in value):
                report(tag, f"{what} points elsewhere through {attr}; references can draw what the marks do not say")
        needs = {"line": "a spoke, a category ray or the rule", "circle": "a ring or a category dot",
                 "rect": "the background"}.get(tag.name)
        part = role(tag)
        if needs and (part is None or (part in ("ray", "marker") and not category_of(tag))):
            report(tag, f"a <{tag.name}> that is not {needs}")
    for tag, key in page.repeats:
        if tag.line in {t.line for t in inside}:
            report(tag, f"<{tag.name}> repeats the attribute {key}; a reader may trust the wrong one")
    for name, open_tags in page.strays:
        if any(t.name == "svg" or "data-polar-chart" in t for t in open_tags):
            report(None, f"mismatched closing tag </{name}> inside the chart")
    if page.unclosed(chart):
        report(chart, "the data-polar-chart element is never closed")


def metadata(chart, report) -> dict:
    meta = {}
    for key in (*NUMBERS, "clockwise", "radius-encoding"):
        raw = chart.get(f"data-polar-{key}")
        if not raw:
            report(chart, f"the chart is missing data-polar-{key}")
        elif key in NUMBERS:
            meta[key] = cc.num(raw)
            if meta[key] is None:
                report(chart, f"data-polar-{key} is {raw!r}, not a finite number")
        elif key == "clockwise":
            if raw.casefold() in ("true", "false"):
                meta[key] = raw.casefold() == "true"
            else:
                report(chart, f"data-polar-clockwise is {raw!r}, not true or false")
        elif raw != "linear":
            report(chart, f"the radius encoding is {raw!r}; only linear is honest")
    for key, wrong, need in (("min", lambda v: v != 0, "zero"), ("max", lambda v: v <= 0, "positive"),
                             ("radius", lambda v: v <= 0, "positive"),
                             ("inner-radius", lambda v: v != 0, "zero (no donut hub)")):
        if meta.get(key) is not None and wrong(meta[key]):
            report(chart, f"data-polar-{key} is {meta[key]:g}; it must be {need}")
    return meta


class Frame:
    """The declared centre, radius and direction, when all of them can be used."""

    def __init__(self, meta, count):
        self.cx, self.cy, self.r, self.top = (meta.get(k) for k in ("cx", "cy", "radius", "max"))
        self.start, self.clockwise, self.count = meta.get("start-angle"), meta.get("clockwise"), count
        self.slack = min(SLACK, self.r / 20) if self.r and self.r > 0 else SLACK
        self.centre = None if None in (self.cx, self.cy) else (self.cx, self.cy)
        self.usable = bool(self.centre and count and self.r and self.r > 0 and self.top and self.top > 0
                           and self.start is not None and self.clockwise is not None)

    def point(self, index, length):
        angle = radians(self.start) + (1 if self.clockwise else -1) * 2 * pi * index / self.count
        return self.cx + length * cos(angle), self.cy + length * sin(angle)

    def near(self, tag, x, y, target) -> bool:
        at = tag.num(x), tag.num(y)
        return target is not None and None not in at and dist(at, target) <= self.slack


def where(tag, x, y) -> str:
    return f"({tag.get(x, '?')}, {tag.get(y, '?')})"


def stroke(tag, expected, what, report) -> None:
    drawn = shown(tag, "stroke-width")
    if cc.num(drawn) != expected:
        report(tag, f"{what} has stroke-width {drawn or 'unset'}; it must be {expected:g}")


def rings(found, frame, chart, report) -> None:
    if len(found) != 5:
        report(chart, f"there are {len(found)} grid rings; five are needed, one per 20% of the radius")
    steps = [frame.r * k / 5 for k in range(1, 6)] if frame.r and frame.r > 0 else []
    for ring in found:
        radius = ring.num("r")
        if shown(ring, "fill") != "none":
            report(ring, f"a grid ring is filled with {shown(ring, 'fill') or 'the default black'}; use fill none")
        if not frame.near(ring, "cx", "cy", frame.centre):
            report(ring, f"a grid ring is centred at {where(ring, 'cx', 'cy')}, not on the chart centre")
        if radius is None:
            report(ring, "a grid ring has no finite radius")
        elif steps and min(abs(radius - s) for s in steps) > frame.slack:
            report(ring, f"a grid ring has radius {radius:g}, which is not a 20% step of {frame.r:g}")
        stroke(ring, 0.8, "a grid ring", report)
    radii = sorted(r.num("r") or 0 for r in found)
    if steps and len(found) == 5 and any(abs(a - b) > frame.slack for a, b in zip(radii, steps)):
        report(chart, "the ring radii do not cover 20% through 100% once each")


def index_of(tag) -> int:
    try:
        return int(tag.get("data-polar-index", ""))
    except ValueError:
        return -1


def spokes(found, frame, chart, report) -> None:
    indices = [index_of(s) for s in found]
    if sorted(indices) != list(range(frame.count)):
        report(chart, f"the spokes are indexed {sorted(indices)}; one is needed for each of 0..{frame.count - 1}")
    for spoke, i in zip(found, indices):
        stroke(spoke, 0.8, f"spoke {i}", report)
        if frame.usable and 0 <= i < frame.count:
            if not frame.near(spoke, "x1", "y1", frame.centre):
                report(spoke, f"spoke {i} starts at {where(spoke, 'x1', 'y1')}, not at the centre")
            end = frame.point(i, frame.r)
            if not frame.near(spoke, "x2", "y2", end):
                report(spoke, f"spoke {i} ends at {where(spoke, 'x2', 'y2')}; "
                              f"its angle puts it at ({end[0]:g}, {end[1]:g})")


def category(group, inside, meta, frame, report) -> None:
    name, value = group.get("data-polar-category"), group.num("data-polar-value")
    who, focal = f"category {name!r}", group.get("data-polar-focal", "").casefold() == "true"
    mine = [t for t in inside if category_of(t) is group]
    rays = [t for t in mine if t.name == "line" and role(t) == "ray"]
    dots = [t for t in mine if t.name == "circle" and role(t) == "marker"]
    labels = [t for t in mine if t.name == "text" and "data-polar-value-label" in t]
    if len(rays) == 1:
        stroke(rays[0], 2.4 if focal else 2.0, f"the ray of {who}", report)
    if len(dots) == 1:
        size = 5.0 if focal else 4.0
        if dots[0].num("r") != size:
            report(dots[0], f"the dot of {who} has radius {dots[0].get('r', 'unset')}; it must be {size:g}")
        stroke(dots[0], 1.2, f"the dot of {who}", report)

    if len(labels) != 1:
        report(group, f"{who} has {len(labels)} value labels; it needs exactly one")
    else:
        printed = cc.num(labels[0].words)
        if hidden(labels[0]):
            report(labels[0], f"the value label of {who} is hidden")
        if printed is None:
            report(labels[0], f"the value label of {who} reads {labels[0].words!r}, not a finite number")
        elif value is not None and printed != value:
            report(labels[0], f"{who} declares {value:g} and prints {printed:g}")

    if value is None:
        report(group, f"{who} declares {group.get('data-polar-value')!r}, not a finite number")
        return
    low, high = meta.get("min"), meta.get("max")
    if None not in (low, high) and not low <= value <= high:
        report(group, f"{who} declares {value:g}, outside the scale {low:g}..{high:g}")
    if value == 0 and (rays or dots):
        report(group, f"{who} is zero but draws {len(rays)} ray(s) and {len(dots)} dot(s); a zero draws neither")
    if value > 0 and (len(rays), len(dots)) != (1, 1):
        report(group, f"{who} draws {len(rays)} ray(s) and {len(dots)} dot(s); it needs one of each")
    if not frame.usable or value <= 0 or len(rays) != 1:
        return
    index = index_of(group)
    end = frame.point(index, frame.r * value / frame.top)
    shape = f"a linear radius puts {value:g} at ({end[0]:g}, {end[1]:g})"
    if not frame.near(rays[0], "x1", "y1", frame.centre):
        report(rays[0], f"the ray of {who} starts at {where(rays[0], 'x1', 'y1')}, not at the centre")
    if not frame.near(rays[0], "x2", "y2", end):
        report(rays[0], f"the ray of {who} ends at {where(rays[0], 'x2', 'y2')}; {shape}")
    if len(dots) == 1 and not frame.near(dots[0], "cx", "cy", end):
        report(dots[0], f"the dot of {who} is at {where(dots[0], 'cx', 'cy')}; {shape}")


def parts(page):
    """The first chart, everything in it, and its category groups."""
    chart = page.all(having="data-polar-chart")[0]
    inside = [t for t in page.tags if t is chart or chart in t.above()]
    return chart, inside, [t for t in inside if t.name == "g" and "data-polar-category" in t]


def data(page):
    """What two variants of one chart must agree on, or None if it cannot be read."""
    if not page.all(having="data-polar-chart"):
        return None
    chart, _, groups = parts(page)
    frame = [chart.num(f"data-polar-{k}") for k in NUMBERS[:-1]]
    if None in frame:
        return None
    rows = sorted((index_of(g), g.get("data-polar-category"), str(g.num("data-polar-value")),
                   g.get("data-polar-focal", "").casefold() == "true") for g in groups)
    return frame, chart.get("data-polar-clockwise", "").casefold(), rows


def claims(page: cc.Page) -> bool:
    # Every file handed to this checker is meant to be a polar chart.
    return True


def inspect(page: cc.Page, report: cc.Report) -> None:
    page = Strict(page.path, page.source)
    charts = page.all(having="data-polar-chart")
    if not charts:
        report(None, "missing data-polar-chart: there is no chart to check")
        return
    if len(charts) > 1:
        report(charts[1], f"there are {len(charts)} data-polar-chart elements; one file holds one chart")
    chart, inside, groups = parts(page)
    if chart.name != "svg":
        report(chart, f"data-polar-chart is on a <{chart.name}>; it must be on the <svg>")
    stylesheets(page, report)
    cc.drift(page, report, lambda t: f"the <{t.name}> in the chart" if t in inside else None)
    contents(page, chart, inside, report)

    meta = metadata(chart, report)
    count = len(groups)
    frame = Frame(meta, count)
    marks = {part: [t for t in inside if role(t) == part] for part in ("background", "rule", "ring", "spoke")}
    for part in ("background", "rule"):
        if len(marks[part]) > 1:
            report(marks[part][1], f"there are {len(marks[part])} {part} elements; at most one")
    for back in marks["background"]:
        if ((back.get("width", "").strip(), back.get("height", "").strip()) != ("100%", "100%")
                or back.num("x") not in (0, None) or back.num("y") not in (0, None)):
            report(back, "the background must cover the full chart: width and height 100%, no offset")
    for rule in marks["rule"]:
        stroke(rule, 0.8, "the rule", report)
    rings(marks["ring"], frame, chart, report)

    if not 4 <= count <= 8:
        report(chart, f"there are {count} categories; a polar chart takes 4 to 8")
    indices = sorted(index_of(g) for g in groups)
    if indices != list(range(count)):
        report(chart, f"the category indices are {indices}; they must be 0..{count - 1}")
    names = [g.get("data-polar-category").strip() for g in groups]
    if len(set(names)) != len(names):
        report(chart, "two categories share a name")
    focal = [g for g in groups if g.get("data-polar-focal", "").casefold() == "true"]
    if len(focal) > 1:
        report(focal[1], f"{len(focal)} categories are focal; at most one")
    spokes(marks["spoke"], frame, chart, report)
    for group in groups:
        category(group, inside, meta, frame, report)


def main(argv: list[str]) -> int:
    if argv in ([], ["--all"]):
        argv = [str(p) for p in sorted(cc.EXAMPLES.glob("example-polar*.html"))]
    first = []

    def against_first(page, report):
        inspect(page, report)
        found = data(page)
        if found is not None:
            first.append(found)
            if found != first[0]:
                report(None, "variant data drift: this file declares other data than the first one given")

    return cc.run("polar chart", claims, against_first,
                  "rays and dots on a linear radius, values printed as declared", argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
