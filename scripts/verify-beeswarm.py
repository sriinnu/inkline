#!/usr/bin/env python3
"""Check that a beeswarm puts every dot exactly at the value it declares.

A dot is bound to its value along x; its y offset only packs the swarm, so
crowding is resolved up or down and never by sliding a dot sideways:

    <circle data-value="120" cx cy r fill stroke data-name="req-a">
    <text data-name="req-a" x y>REQ-A</text>
    <text data-tick="x" data-value="100" x y>100</text>

Dots may not overlap, all share one radius, all but the accent one share one
fill, and at most six are named. There is no y tick: that axis has no scale.
A figure wrong by one factor everywhere looks consistent from here.

    python scripts/verify-beeswarm.py --all | FILE...
"""
from __future__ import annotations

import re
import sys
from math import dist
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

SLACK = 1.0          # px; coordinates are rounded to 0.1, whole pixels still pass
TICK_SLACK = 6.0     # px; a tick caption need not sit dead on its gridline
FEWEST, MOST, NAMED = 20, 300, 6
# Looked for in the raw source, so a circle too broken to parse is still seen.
BOUND_CIRCLE = re.compile(r"<circle\b[^<>]*?(?<![\w-])data-value\s*=", re.I)


def claims(page: cc.Page) -> bool:
    # data-value on <text> is also how bubble charts bind ticks, so only a circle counts.
    return (page.path.name.startswith("example-beeswarm") or page.says("beeswarm")
            or bool(page.all("circle", having="data-value") or BOUND_CIRCLE.search(page.live)))


class Dot:
    def __init__(self, tag: cc.Tag):
        self.tag, self.line, self.name = tag, tag.line, tag.get("data-name")
        self.value, self.cx, self.cy, self.r = (tag.num(k) for k in ("data-value", "cx", "cy", "r"))
        self.accent = bool(cc.ACCENT.search(tag.get("stroke", "")))

    def __str__(self):
        return f"the dot for value {self.value:g}"


def read(page: cc.Page, report: cc.Report) -> list[Dot]:
    tags = page.all("circle", having="data-value")
    if len(BOUND_CIRCLE.findall(page.live)) > len(tags):
        report(None, "a <circle> declares data-value but cannot be parsed; check its quotes")
    good = []
    for tag in tags:
        dot, said = Dot(tag), f"a dot declaring data-value={tag.get('data-value')!r}"
        absent = [k for k in ("cx", "cy", "r") if k not in tag]
        if absent:
            report(tag, f"{said} is missing {', '.join(absent)}")
        elif None in (dot.value, dot.cx, dot.cy, dot.r):
            report(tag, f"{said} has an attribute that is not a finite number")
        elif dot.r <= 0:
            report(tag, f"{said} has r={dot.r:g}; a dot with no area cannot be seen")
        else:
            good.append(dot)
    return good


def bound(tag: cc.Tag) -> str | None:
    if tag.name == "circle" and "data-value" in tag:
        return f"the dot for value {tag.get('data-value')}"
    if tag.name == "text" and "data-tick" in tag:
        return f"the tick {tag.words!r}"
    if tag.name == "text" and "data-name" in tag:
        return f"the label {tag.words!r}"
    return None


def positions(dots, report) -> cc.Scale | None:
    at = {}
    for dot in dots:
        at.setdefault(dot.value, []).append(dot)
    points = []
    for value, same in sorted(at.items()):
        shared = median(d.cx for d in same)
        for dot in same:
            if abs(dot.cx - shared) > SLACK:
                report(dot.tag, f"two dots declare the value {value:g} but are drawn at cx={dot.cx:g} and "
                                f"cx={shared:g}; dodge them up or down, not along the value axis")
        points.append((value, shared))
    scale = cc.Scale(points)
    if not scale.usable:
        report(None, "the value axis has no usable scale: distinct values share one position")
        return None
    for i, expected in scale.strays(SLACK):
        value, drawn = points[i]
        dot = at[value][0]
        report(dot.tag, f"{dot} is drawn at cx={drawn:g}, but its peers put that value at {expected:.1f}; "
                        "never move a dot along the value axis to make room")
    return scale


def marks(dots, report) -> None:
    """Overlap, radius, fill and accent: what a dot may look like."""
    for i, a in enumerate(dots):
        for b in dots[i + 1:]:
            hidden = a.r + b.r - dist((a.cx, a.cy), (b.cx, b.cy))
            if hidden > 0.5:
                report(a.tag, f"the dots for values {a.value:g} and {b.value:g} overlap by {hidden:.1f} px")
    radius = median(d.r for d in dots)
    fills = {}
    for dot in dots:
        if abs(dot.r - radius) > 0.01:
            report(dot.tag, f"{dot} has r={dot.r:g}; every dot, the accent too, takes the shared r={radius:g}")
        if dot.accent:
            continue
        if "fill" not in dot.tag:
            report(dot.tag, f"{dot} declares no fill, so the one-fill rule cannot be checked")
        else:
            fills.setdefault("".join(dot.tag.get("fill").split()).casefold(), []).append(dot)
    if len(fills) > 1:
        usual = max(fills.values(), key=len)
        for dot in (d for group in fills.values() if group is not usual for d in group):
            report(dot.tag, f"{dot} has fill={dot.tag.get('fill')!r} while the swarm uses "
                            f"{usual[0].tag.get('fill')!r}; a tone would read as a second value")
    for extra in [d for d in dots if d.accent][1:]:
        report(extra.tag, f"{extra} is a second accent; one dot may carry it")


def labels(page, dots, report) -> None:
    named = [d for d in dots if d.name is not None]
    if len(named) > NAMED:
        report(None, f"{len(named)} dots carry data-name; label at most {NAMED}")
    at, spoiled = {}, set()
    for dot in named:
        if not dot.name.strip():
            report(dot.tag, f"{dot} has an empty data-name")
            spoiled.add(dot.name)
        elif dot.name in at:
            report(dot.tag, f"a second dot declares data-name {dot.name!r}; one name, one dot")
            spoiled.add(dot.name)
        else:
            at[dot.name] = dot
    used = set()
    for tag in page.all("text", having="data-name"):
        name, x = tag.get("data-name"), tag.num("x")
        if name in spoiled:
            continue
        if name not in at:
            report(tag, f"a label names dot {name!r}, which no circle declares")
        elif name in used:
            report(tag, f"a second label for dot {name!r}")
        else:
            used.add(name)
            if tag.words.casefold() != name.casefold():
                report(tag, f"the label of dot {name!r} reads {tag.words!r}")
            elif x is None:
                report(tag, f"the label of dot {name!r} has no readable x")
            else:
                # Only named dots compete, and only along x: a leader lifts a label past anonymous ones.
                closest = min((n for n in at if n not in spoiled),
                              key=lambda n: abs(x - at[n].cx) - 0.5 * (n == name))
                if closest != name:
                    report(tag, f"the label of dot {name!r} is drawn at x={x:g}, nearer {closest!r}")
    for name, dot in at.items():
        if name not in used and name not in spoiled:
            report(dot.tag, f"dot {name!r} is named but no label is bound to it")


def ticks(page, scale, report) -> None:
    seen = set()
    for tag in page.all("text", having="data-tick"):
        value, x = tag.num("data-value"), tag.num("x")
        if tag.get("data-tick") != "x":
            report(tag, f"a tick has data-tick={tag.get('data-tick')!r}; only the value axis, x, has a scale")
        elif value is None:
            report(tag, f"the tick {tag.words!r} has no readable data-value")
        elif (shown := cc.printed(tag.words)) is None or abs(shown - value) > 0.001:
            report(tag, f"a tick declares {value:g} and prints {tag.words!r}; print that one number")
        elif x is None:
            report(tag, f"the tick {value:g} has no readable x")
        else:
            seen.add(value)
            if scale and abs(x - scale.at(value)) > TICK_SLACK:
                report(tag, f"the tick {value:g} is drawn at {x:g}, but the dots put it at {scale.at(value):.1f}")
    if len(seen) < 2:
        report(None, f"the value axis has {len(seen)} bound tick(s); two are needed to read a scale")


def inspect(page: cc.Page, report: cc.Report) -> None:
    dots = read(page, report)
    distinct = len({d.value for d in dots})
    if len(dots) < 4 or distinct < 4:
        report(None, f"only {len(dots)} readable dot(s) on {distinct} distinct value(s); "
                     "four values are needed to test a scale")
        return
    if not FEWEST <= len(dots) <= MOST:
        report(None, f"{len(dots)} dots; a beeswarm takes {FEWEST} to {MOST}")
    cc.drift(page, report, bound)
    scale = positions(dots, report)
    marks(dots, report)
    labels(page, dots, report)
    ticks(page, scale, report)


if __name__ == "__main__":
    sys.exit(cc.run("beeswarm", claims, inspect, "every dot at its value and none overlapping"))
