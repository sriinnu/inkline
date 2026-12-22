#!/usr/bin/env python3
"""Check that a marimekko draws the amounts it declares.

Each segment is `<rect data-column data-segment data-amount>`. A bound <text>
carries data-role (label, caption or key) and data-column, data-segment or
both. A column's width is its share of the total, a segment's height its share
of the column, so its area is its share of everything. The layout rules are in
references/type-treemap.md, "Marimekko".

    verify-marimekko.py FILE...   |   verify-marimekko.py --all
"""
from __future__ import annotations

import re
import sys
import unicodedata
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

PX = 0.5          # rounding slack for any coordinate
SHARE = 0.08      # relative error allowed on a width, height or area
POINTS = 1.0      # percentage points a printed share may be off
NUMBER = re.compile(r"[-+]?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)(?:e[-+]?\d+)?", re.I)
# chartcheck leaves width and height to the page, but here they are the data.
SIZED = re.compile(r"(?:^|[{;}])\s*(?:-\w+-)?(width|height)\s*:", re.I)


class Segment:
    def __init__(self, tag: cc.Tag, amount: float, box: list[float]):
        self.tag, self.line, self.amount = tag, tag.line, amount
        self.column, self.series = tag.get("data-column"), tag.get("data-segment")
        self.x, self.y, self.w, self.h = box
        self.name = f"segment {self.column} × {self.series}"

    def holds(self, x: float, y: float, slack: float = 0) -> bool:
        return (self.x - slack <= x <= self.x + self.w + slack
                and self.y - slack <= y <= self.y + self.h + slack)

    def overflow(self, left, top, right, bottom, slack: float) -> str:
        sides = {"left": self.x - left, "top": self.y - top,
                 "right": right - self.x - self.w, "bottom": bottom - self.y - self.h}
        return " / ".join(f"{over:.1f} {side}" for side, over in sides.items() if over > slack)


class Column:
    def __init__(self, name: str, segments: list[Segment]):
        self.name = name
        self.segments = sorted(segments, key=lambda s: s.y)
        first = self.segments[0]
        self.x, self.w, self.line = first.x, first.w, first.line
        self.top = first.y
        self.bottom = max(s.y + s.h for s in self.segments)
        self.total = sum(s.amount for s in self.segments)


def bound_text(tag: cc.Tag) -> bool:
    return tag.name == "text" and any(k in tag for k in ("data-column", "data-segment", "data-role"))


def claims(page: cc.Page) -> bool:
    return (page.path.name.startswith("example-marimekko")
            or bool(page.all("rect", having="data-segment"))
            or (not page.all(having="data-segment") and page.mentions("data-segment"))
            or page.says("marimekko", "mekko", "mosaic chart"))


def read_segments(page: cc.Page, report: cc.Report) -> list[Segment]:
    found: dict[tuple, Segment] = {}
    for tag in page.all("rect", having="data-segment"):
        column, series = tag.get("data-column"), tag.get("data-segment")
        amount = tag.num("data-amount")
        box = [tag.num(k) for k in ("x", "y", "width", "height")]
        what = f"segment {column} × {series}"
        if not column or not series:
            report(tag, f"{what}: a segment must name both its column and its series")
        elif "data-amount" not in tag:
            report(tag, f"{what} declares no data-amount")
        elif amount is None or amount <= 0:
            report(tag, f"{what} declares data-amount={tag.get('data-amount')!r}; it must be a number above zero")
        elif None in box or box[2] <= 0 or box[3] <= 0:
            report(tag, f"{what} has missing or unparseable x, y, width or height")
        elif (column, series) in found:
            report(tag, f"a second rect declares {what} (first at line {found[column, series].line})")
        else:
            found[column, series] = Segment(tag, amount, box)
    return list(found.values())


def group(segments: list[Segment], report: cc.Report) -> list[Column]:
    by_name: dict[str, list] = {}
    for segment in segments:
        by_name.setdefault(segment.column, []).append(segment)
    columns = sorted((Column(name, group) for name, group in by_name.items()), key=lambda c: c.x)
    for column in columns:
        for s in column.segments:
            if abs(s.x - column.x) > PX or abs(s.w - column.w) > PX:
                report(s.tag, f"{s.name} is drawn at x={s.x:g}, {s.w:g} wide; its column starts at "
                              f"x={column.x:g}, {column.w:g} wide, and a segment takes the full width of its column")
    return columns


def check_plot(columns: list[Column], report: cc.Report) -> bool:
    """One height, one gutter. Shares are only meaningful when both hold."""
    ok = True

    def fail(column: Column, message: str) -> None:
        nonlocal ok
        ok = False
        report(column.line, message)

    first = columns[0]
    for c in columns[1:]:
        if abs(c.top - first.top) > PX or abs(c.bottom - first.bottom) > PX:
            fail(c, f"column {c.name!r} runs from y={c.top:g} to {c.bottom:g}, not {first.top:g} to "
                    f"{first.bottom:g}; every column takes the full plot height")
    gutter = None
    for left, right in zip(columns, columns[1:]):
        gap = right.x - left.x - left.w
        if gap < -PX:
            fail(right, f"column {right.name!r} overlaps {left.name!r} by {-gap:g} px; columns never overlap")
        elif gutter is None:
            gutter = gap
        elif abs(gap - gutter) > PX:
            fail(right, f"the gutter before column {right.name!r} is {gap:g} px but the first gutter is {gutter:g} px")
    return ok


def check_tiling(columns: list[Column], report: cc.Report) -> None:
    for column in columns:
        for above, below in zip(column.segments, column.segments[1:]):
            gap = below.y - above.y - above.h
            if abs(gap) > PX:
                report(below.tag, f"{below.name} starts {abs(gap):g} px {'below' if gap > 0 else 'above'} "
                                  f"the end of {above.column} × {above.series}; segments tile their column")


def check_shares(columns: list[Column], report: cc.Report) -> None:
    grand = sum(c.total for c in columns)
    width = sum(c.w for c in columns)
    area = sum(s.w * s.h for c in columns for s in c.segments)

    def off(drawn: float, declared: float) -> bool:
        return abs(drawn - declared) > SHARE * declared

    for c in columns:
        if off(c.w / width, c.total / grand):
            report(c.line, f"column {c.name!r} is {c.w:g} wide, {c.w / width:.1%} of the columns, "
                           f"but holds {c.total:g} of {grand:g} ({c.total / grand:.1%})")
        for s in c.segments:
            if off(s.h / (c.bottom - c.top), s.amount / c.total):
                report(s.tag, f"{s.name} is {s.h:g} px tall, {s.h / (c.bottom - c.top):.1%} of its column, "
                              f"but declares {s.amount:g} of {c.total:g} ({s.amount / c.total:.1%})")
            if off(s.w * s.h / area, s.amount / grand):
                report(s.tag, f"{s.name} draws {s.w * s.h / area:.1%} of the area but {s.amount:g} "
                              f"of {grand:g} is {s.amount / grand:.1%}")


def check_order(columns: list[Column], report: cc.Report) -> None:
    """Series keep one vertical order, so a colour can be followed across."""
    seen: dict[tuple, str] = {}
    for column in columns:
        names = [s.series for s in column.segments]
        for i, upper in enumerate(names):
            for lower in names[i + 1:]:
                if (lower, upper) in seen:
                    report(column.line, f"column {column.name!r} draws {upper!r} above {lower!r}, but column "
                                        f"{seen[lower, upper]!r} draws them the other way round")
                    return
                seen.setdefault((upper, lower), column.name)


def extent(tag: cc.Tag, text: str):
    """The box a label probably covers, from an estimate of its glyph widths."""
    x, y = tag.num("x"), tag.num("y")
    size = cc.num(tag.get("font-size", "12"))
    if x is None or y is None or size is None or not text:
        return None
    narrow = 0.62 if "mono" in tag.get("font-family", "").lower() else 0.60
    width = size * sum(1.0 if unicodedata.east_asian_width(ch) in "WF" else narrow
                       for ch in text if unicodedata.category(ch) not in ("Mn", "Me"))
    left = x - width * {"middle": 0.5, "end": 1.0}.get(tag.get("text-anchor"), 0.0)
    return left, y - size * 0.74, left + width, y


def numbers(text: str):
    """Every printed number, and whether a percent sign follows it."""
    for hit in NUMBER.finditer(text):
        value = cc.num(hit[0])
        if value is not None:
            yield value, text[hit.end():].lstrip().startswith("%")


def check_label(tag, text, segment: Segment, total: float, report) -> None:
    x, y = tag.num("x"), tag.num("y")
    if x is None or y is None or not segment.holds(x, y, 1):
        report(tag, f"label {text!r} is anchored at ({tag.get('x')}, {tag.get('y')}), outside the "
                    f"{segment.w:g}x{segment.h:g} {segment.name}")
        return
    box = extent(tag, text)
    spill = segment.overflow(*box, 1) if box else ""
    if spill:
        report(tag, f"label {text!r} overflows its {segment.w:g}x{segment.h:g} {segment.name} by {spill}; "
                    "drop it and name the series in the legend")
    share = segment.amount / total * 100
    for value, percent in numbers(text):
        if percent and abs(value - share) > POINTS:
            report(tag, f"label {text!r} prints {value:g}% but {segment.name} is {share:.1f}% of its column")
        elif not percent and abs(value - segment.amount) > 0.001:
            report(tag, f"label {text!r} prints {value:g} but {segment.name} declares data-amount={segment.amount:g}")


def check_texts(page: cc.Page, columns: list[Column], report: cc.Report) -> None:
    """Every bound string sits where it belongs and says what it is bound to."""
    segments = {(s.column, s.series): s for c in columns for s in c.segments}
    by_name = {c.name: c for c in columns}
    series = {name for _, name in segments}
    grand = sum(c.total for c in columns)
    captions, keys = set(), set()

    for tag in filter(bound_text, page.tags):
        text = " ".join(tag.words.split())
        role, column, name = tag.get("data-role"), tag.get("data-column"), tag.get("data-segment")
        if role == "label":
            segment = segments.get((column, name))
            if segment is None:
                report(tag, f"label {text!r} binds segment {column} × {name}, which no rect declares")
            else:
                check_label(tag, text, segment, by_name[segment.column].total, report)
        elif role == "caption":
            target = by_name.get(column)
            if target is None:
                report(tag, f"caption {text!r} binds column {column!r}, which no segment declares")
                continue
            if column in captions:
                report(tag, f"a second caption for column {column!r}")
                continue
            captions.add(column)
            x, centre = tag.num("x"), target.x + target.w / 2
            if x is None or abs(x - centre) > PX:
                report(tag, f"the caption for column {column!r} is anchored at x={tag.get('x')} "
                            f"but the column is centred at x={centre:g}")
            if column not in text:
                report(tag, f"the caption for column {column!r} reads {text!r}, which does not name it")
            share = target.total / grand * 100
            for value, percent in numbers(text):
                if percent and abs(value - share) > POINTS:
                    report(tag, f"the caption for column {column!r} prints {value:g}% but the column is {share:.1f}%")
        elif role == "key":
            if name not in series:
                report(tag, f"legend key {text!r} names series {name!r}, which no segment declares")
            elif name in keys:
                report(tag, f"a second legend key for series {name!r}")
            else:
                keys.add(name)
                if name not in text:
                    report(tag, f"the legend key for series {name!r} reads {text!r}, which does not name it")
        else:
            report(tag, f"the bound text {text!r} declares data-role={role!r}; use label, caption or key")

    for c in columns:
        if c.name not in captions:
            report(c.line, f"column {c.name!r} has no caption (data-role=\"caption\" with data-column)")
    for name in sorted(series - keys):
        report(None, f"series {name!r} has no legend key (data-role=\"key\" with data-segment)")


def information_markers(page: cc.Page, segments: list[Segment]):
    """(circle, host segment) for each disc the size of an information marker."""
    for tag in page.all("circle"):
        cx, cy, r = tag.num("cx"), tag.num("cy"), tag.num("r")
        if None in (cx, cy, r) or not 4 <= r <= 6:
            continue
        hosts = [s for s in segments if s.holds(cx, cy)]
        if hosts:
            yield tag, min(hosts, key=lambda s: s.w * s.h)


def reaches(selector: str, segments: list[Segment]) -> bool:
    """Could this CSS selector style a segment? Errs towards yes."""
    for part in selector.split(","):
        if re.search(r"\brect\b|\*", part, re.I):
            return True
        subject = re.sub(r"::?[\w-]+(?:\([^)]*\))?", "", (re.split(r"[\s>+~]+", part.strip()) or [""])[-1])
        if re.match(r"[a-z]", subject, re.I):
            continue
        for mark, value in re.findall(r"([.#\[])\s*([\w-]+)", subject):
            for s in segments:
                if (mark == "." and value in s.tag.get("class", "").split()
                        or mark == "#" and value == s.tag.get("id")
                        or mark == "[" and value.lower() in s.tag.attrs):
                    return True
    return False


def check_resizing(page: cc.Page, segments: list[Segment], report: cc.Report, bound) -> None:
    def blank(css: str) -> str:
        return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), css, flags=re.S)

    for tag in page.tags:
        name = bound(tag)
        if not name:
            continue
        for owner in (tag, *(t for t in tag.above() if t.name in ("g", "svg", "a"))):
            hit = SIZED.search(blank(owner.get("style", "")))
            if hit:
                whose = "its own" if owner is tag else f"the enclosing <{owner.name}>'s"
                report(tag, f"{name} is resized by {whose} inline style ({hit[1].lower()}); "
                            "write the size into the attributes instead")
                break
    for sheet in page.all("style"):
        css = blank(sheet.text)
        for hit in SIZED.finditer(css):
            opening = css.rfind("{", 0, hit.start(1))
            selector = css[max(css.rfind("{", 0, opening), css.rfind("}", 0, opening)) + 1:opening]
            if opening >= 0 and reaches(selector, segments):
                report(sheet.line + css.count("\n", 0, hit.start(1)),
                       f"the stylesheet sets `{hit[1].lower()}` on {selector.strip()!r}, "
                       "which can resize a segment; remove it")


def inspect(page: cc.Page, report: cc.Report) -> None:
    if not page.all(having="data-segment") and page.mentions("data-segment"):
        report(None, "declares data-segment but no complete <rect> could be parsed; look for an unbalanced quote")
        return
    segments = read_segments(page, report)
    columns = group(segments, report)
    if len(columns) < 2:
        report(None, f"presents as a marimekko but declares {len(columns)} verifiable column(s); each segment needs "
                     "a <rect> with data-column, data-segment, data-amount, x, y, width and height")
        return

    names = {s.tag: s.name for s in segments}
    names.update({tag: f"an information marker in {host.name}"
                  for tag, host in information_markers(page, segments)})

    def bound(tag: cc.Tag) -> str | None:
        return f"the label {tag.words[:24]!r}" if bound_text(tag) else names.get(tag)

    cc.drift(page, report, bound)
    check_resizing(page, segments, report, bound)
    if check_plot(columns, report):
        check_tiling(columns, report)
        check_shares(columns, report)
    check_order(columns, report)
    for s in [s for s in segments if cc.ACCENT.search(s.tag.get("stroke", ""))][1:]:
        report(s.tag, f"{s.name} takes the accent stroke, but one focal segment is the maximum")
    check_texts(page, columns, report)
    for tag, host in information_markers(page, segments):
        cx, cy, r = tag.num("cx"), tag.num("cy"), tag.num("r")
        spill = host.overflow(cx - r, cy - r, cx + r, cy + r, 0.01)
        if spill:
            report(tag, f"information marker overflows its {host.w:g}x{host.h:g} {host.name} by {spill}; "
                        "drop it and identify the segment in the legend")


if __name__ == "__main__":
    sys.exit(cc.run("marimekko", claims, inspect, "widths, heights and areas match their amounts"))
