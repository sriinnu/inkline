#!/usr/bin/env python3
"""Check that a slopegraph draws the values it declares.

Each series is `<line data-series data-from data-to x1 y1 x2 y2>`. Its labels
are <text data-series data-end="from|to">, a value by default or a name with
data-role="name"; the state captions are <text data-axis="from|to" data-state>.
Both axes must share one linear scale, or the slopes cannot be compared. The
layout rules are in references/type-line.md, "Slopegraph".

A value scale that runs downward is accepted, because a rank chart wants it.

    verify-slopegraph.py FILE...   |   verify-slopegraph.py --all
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

PY = 1.0        # px an endpoint may sit off the shared scale
SLOPE = 1.0     # px the two axes' slopes may disagree across the whole range
PX = 0.5        # px for the origin, a caption's x and a label's row
VALUE = 0.001   # printed against declared
ENDS = ("from", "to")
DECLARED = re.compile(r"<line\b[^>]*\bdata-series\s*=", re.I)
# A line's own endpoints as CSS properties, which chartcheck does not list.
ENDPOINT = re.compile(r"(?:^|[{;}])\s*(?:-\w+-)?([xy][12])\s*:", re.I)


class Series:
    def __init__(self, tag: cc.Tag, numbers: list[float]):
        self.tag, self.name = tag, tag.get("data-series")
        self.value = dict(zip(ENDS, numbers[:2]))
        x1, y1, x2, y2 = numbers[2:]
        self.x, self.y = {"from": x1, "to": x2}, {"from": y1, "to": y2}


def claims(page: cc.Page) -> bool:
    # The source is searched as well as the tree: a broken quote leaves no <line> to find.
    return (page.path.name.startswith("example-slopegraph")
            or bool(DECLARED.search(page.live))
            or bool(page.all("line", having="data-series"))
            or page.says("slopegraph", "slope graph"))


def read_series(page: cc.Page, report: cc.Report) -> list[Series]:
    needed = ("data-from", "data-to", "x1", "y1", "x2", "y2")
    found = []
    for tag in page.all("line", having="data-series"):
        name = tag.get("data-series")
        missing = [k for k in needed if k not in tag]
        numbers = [tag.num(k) for k in needed]
        if missing:
            report(tag, f"series {name!r} is missing {', '.join(missing)}")
        elif None in numbers:
            report(tag, f"series {name!r} has a value or coordinate that is not a finite number")
        else:
            found.append(Series(tag, numbers))
    return found


def bound_name(tag: cc.Tag) -> str | None:
    if tag.name == "line" and "data-series" in tag:
        return f"series {tag.get('data-series')!r}"
    if tag.name == "text" and ("data-series" in tag or "data-axis" in tag):
        return f"the label {tag.words[:20]!r}"
    return None


def check_endpoint_css(page: cc.Page, report: cc.Report) -> None:
    styled = [(tag, t.get("style", "")) for tag in page.tags if bound_name(tag)
              for t in (tag, *tag.above())]
    for where, css in styled + [(sheet, sheet.text) for sheet in page.all("style")]:
        hit = ENDPOINT.search(re.sub(r"/\*.*?\*/", " ", css, flags=re.S))
        if hit:
            report(where, f"a style sets `{hit[1]}`, which can move a checked line; remove it")


def check_axes(series: list[Series], report: cc.Report) -> None:
    for end, attribute in zip(ENDS, ("x1", "x2")):
        if len({round(s.x[end], 3) for s in series}) > 1:
            drawn = ", ".join(f"{s.name} at {s.x[end]:g}" for s in series)
            report(series[0].tag, f"series do not share one {attribute}: {drawn}")


def check_scale(series: list[Series], report: cc.Report) -> None:
    """One value-to-y map for both axes. Each fault here hides the ones below it."""
    points = [(s.value[end], s.y[end]) for end in ENDS for s in series]
    left, right = cc.Scale(points[:len(series)]), cc.Scale(points[len(series):])
    at = series[0].tag
    fitted = [s for s in (left, right) if s.slope is not None]
    if not all(s.usable for s in fitted):
        report(at, "a value axis has a zero or non-finite scale: different values are drawn at one height")
        return
    if not fitted:
        report(at, "neither axis has two distinct values, so no slope here can be verified")
        return
    if len(fitted) == 2:
        values = [v for v, _ in points]
        drift = abs(left.slope - right.slope) * (max(values) - min(values))
        if drift > SLOPE:
            report(at, f"the two axes are not on the same scale: {left.slope:.4g} px/unit on the left, "
                       f"{right.slope:.4g} on the right, up to {drift:.1f} px apart for one value")
            return
        # Compared in mid-range: at value zero, large values would differ by rounding alone.
        middle = (max(values) + min(values)) / 2
        offset = abs(left.at(middle) - right.at(middle))
        if offset > PX:
            report(at, f"the two axes share a scale but not an origin, {offset:.1f} px apart")
            return
    for i, expected in cc.Scale(points).strays(PY):
        if expected is None:
            continue
        end, s = ENDS[i // len(series)], series[i % len(series)]
        value, drawn = points[i]
        report(s.tag, f"series {s.name!r} draws its {end} endpoint ({value:g}) at y={drawn:g}, but the other "
                      f"points put {value:g} at y={expected:.1f}")


def read_labels(series: list[Series], page: cc.Page, report: cc.Report) -> dict:
    """Labels by (series, end, role), each checked for standing on its own row."""
    names = {s.name for s in series}
    labels: dict[tuple, cc.Tag] = {}
    for tag in page.all("text", having="data-series"):
        if "data-end" not in tag:
            continue
        name, end, role = tag.get("data-series"), tag.get("data-end"), tag.get("data-role", "value")
        if (name, end, role) in labels:
            report(tag, f"a second {end} {role} label for series {name!r}")
            continue
        labels[name, end, role] = tag
        if name not in names:
            report(tag, f"a {role} label names series {name!r}, which no line declares")
        elif end not in ENDS:
            report(tag, f"label for series {name!r} has data-end={end!r}; use 'from' or 'to'")
        elif (y := tag.num("y")) is not None:
            # Strictly nearer: equal values honestly share a row.
            own = min(abs(y - s.y[end]) for s in series if s.name == name)
            for other in series:
                if other.name != name and abs(y - other.y[end]) < own - PX:
                    report(tag, f"the {end} {role} label for series {name!r} is drawn at y={y:g}, "
                                f"nearer {other.name!r} than its own endpoint")
                    break
    return labels


def check_labels(series: list[Series], page: cc.Page, report: cc.Report) -> None:
    labels = read_labels(series, page, report)
    for s in series:
        for end in ENDS:
            tag = labels.get((s.name, end, "value"))
            if tag is None:
                report(s.tag, f"series {s.name!r} prints no {end} endpoint value")
            elif (shown := cc.printed(tag.words)) is None:
                report(tag, f"the {end} label for {s.name!r} reads {tag.words[:28]!r}, not one number")
            elif abs(shown - s.value[end]) > VALUE:
                report(tag, f"series {s.name!r} prints {tag.words!r} at its {end} endpoint "
                            f"but declares {s.value[end]:g}")
            tag = labels.get((s.name, end, "name"))
            if tag is None:
                report(s.tag, f'series {s.name!r} has no {end} name label (data-role="name")')
            elif tag.words != s.name:
                report(tag, f"a name label bound to series {s.name!r} reads {tag.words[:28]!r}")


def check_captions(series: list[Series], page: cc.Page, report: cc.Report) -> None:
    seen: dict[str, cc.Tag] = {}
    for tag in page.all("text", having="data-axis"):
        end = tag.get("data-axis")
        if end not in ENDS:
            report(tag, f"a state caption has data-axis={end!r}; use 'from' or 'to'")
        elif end in seen:
            report(tag, f"a second {end!r} state caption")
        else:
            seen[end] = tag
    for end in ENDS:
        if end not in seen:
            report(None, f"no {end!r} state caption (data-axis={end!r})")
            continue
        tag, x = seen[end], series[0].x[end]
        words, state = tag.words, tag.get("data-state")
        if tag.num("x") is None or abs(tag.num("x") - x) > PX:
            report(tag, f"the {end!r} state caption ({words[:20]!r}) is drawn at x={tag.get('x')} "
                        f"but its axis is at x={x:g}")
        if state is None:
            report(tag, f"the {end!r} state caption ({words[:20]!r}) has no data-state")
        elif words != state:
            report(tag, f"the {end!r} state caption reads {words[:20]!r} but declares data-state={state!r}")
    if len(seen) == 2 and seen["from"].words and seen["from"].words == seen["to"].words:
        report(seen["to"], f"both state captions read {seen['to'].words!r}")


def inspect(page: cc.Page, report: cc.Report) -> None:
    if DECLARED.search(page.live) and not page.all("line", having="data-series"):
        report(None, "declares data-series on a <line> but no complete <line> could be parsed; "
                     "look for an unclosed quote")
        return
    series = read_series(page, report)
    if len(series) < 2:
        report(None, f"presents as a slopegraph but declares {len(series)} verifiable series; each needs a <line> "
                     "with data-series, data-from, data-to, x1, y1, x2 and y2")
        return
    cc.drift(page, report, bound_name)
    check_endpoint_css(page, report)
    check_axes(series, report)
    check_scale(series, report)
    check_labels(series, page, report)
    check_captions(series, page, report)


if __name__ == "__main__":
    sys.exit(cc.run("slopegraph", claims, inspect, "one scale on both axes and every label matches its line"))
