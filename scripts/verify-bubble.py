#!/usr/bin/env python3
"""Check that a bubble chart draws the three numbers behind every bubble.

A bubble states x, y and size. Position is easy to nudge and area is easy to
fake (scale the radius instead and a value 6 times larger looks 36 times
larger), so both are measured against the other bubbles in the same figure:

    <circle data-name="Edge" data-x="100" data-y="1" data-size="400" cx cy r>
    <text data-name="Edge" data-role="label" x y>EDGE</text>
    <text data-tick="x" data-value="500" x y>500</text>

An axis may run either way, and whether it starts at zero is for the source
line to say. A figure that is wrong by the same factor everywhere looks
consistent from here.

    python scripts/verify-bubble.py --all | FILE...
"""
from __future__ import annotations

import sys
from math import dist, sqrt
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

SLACK = 1.0        # px; coordinates are rounded to 0.1, whole pixels still pass
TICK_SLACK = 6.0   # px; a y label hangs about 4 px below its gridline
NEEDED = ("data-x", "data-y", "data-size", "cx", "cy", "r")


def claims(page: cc.Page) -> bool:
    return (page.path.name.startswith("example-bubble") or page.mentions("data-size")
            or page.says("bubble chart", "bubble plot"))


class Bubble:
    def __init__(self, tag: cc.Tag):
        self.tag, self.line, self.name = tag, tag.line, tag.get("data-name")
        self.x, self.y, self.size, self.cx, self.cy, self.r = (tag.num(k) for k in NEEDED)

    @property
    def centre(self):
        return self.cx, self.cy


def read(page: cc.Page, report: cc.Report) -> list[Bubble]:
    good = []
    for tag in page.all("circle", having="data-size"):
        b = Bubble(tag)
        absent = [k for k in NEEDED if k not in tag]
        if b.name is None:
            report(tag, "a bubble has data-size but no data-name, so nothing can refer to it")
        elif absent:
            report(tag, f"bubble {b.name!r} is missing {', '.join(absent)}")
        elif None in (b.x, b.y, b.size, b.cx, b.cy, b.r):
            report(tag, f"bubble {b.name!r} has an attribute that is not a finite number")
        elif b.size <= 0 or b.r <= 0:
            report(tag, f"bubble {b.name!r} has size {b.size:g} and radius {b.r:g}; an area can only show "
                        "a positive value. Leave the item out and say so in the source line")
        else:
            good.append(b)
    return good


def axis(bubbles, value, place, which, report) -> cc.Scale | None:
    scale = cc.Scale((getattr(b, value), getattr(b, place)) for b in bubbles)
    if not scale.usable:
        report(bubbles[0], f"the {which} axis has no usable scale: every bubble shares one value or one position")
        return None
    for i, expected in scale.strays(SLACK):
        b = bubbles[i]
        if expected is None:
            report(b, f"bubble {b.name!r} is the only one with a different {which} value, so no other bubble "
                      "can confirm where it belongs")
        else:
            report(b, f"bubble {b.name!r} declares {which}={getattr(b, value):g} and is drawn at "
                      f"{getattr(b, place):g}, but its peers put that value at {expected:.1f}")
    return scale


def areas(bubbles, report) -> None:
    ink = [b.r ** 2 / b.size for b in bubbles]
    for i, b in enumerate(bubbles):
        fair = sqrt(median(ink[:i] + ink[i + 1:]) * b.size)
        if abs(b.r - fair) > SLACK:
            report(b, f"bubble {b.name!r} has radius {b.r:g}; for size {b.size:g} the shared area scale gives {fair:.1f}")


def stacking(bubbles, report) -> None:
    for i, under in enumerate(bubbles):
        for over in bubbles[i + 1:]:
            hidden = under.r + over.r - dist(under.centre, over.centre) > 0.5
            if hidden and under.r < over.r:
                report(under, f"bubble {under.name!r} is painted before the larger {over.name!r} and disappears "
                              "under it; draw the largest first")


def labels(page, bubbles, report) -> None:
    centres, used = {b.name: b.centre for b in bubbles}, set()
    for tag in page.all("text", having="data-name"):
        name, at = tag.get("data-name"), (tag.num("x"), tag.num("y"))
        if name not in centres:
            report(tag, f"a label names {name!r}, but there is no such bubble")
        elif name in used:
            report(tag, f"bubble {name!r} has two labels")
        elif tag.words.casefold() != name.casefold():
            report(tag, f"the label of bubble {name!r} reads {tag.words!r}")
        elif None in at:
            report(tag, f"the label of bubble {name!r} has no readable position")
        else:
            closest = min(centres, key=lambda n: dist(at, centres[n]) - 0.5 * (n == name))
            if closest != name:
                report(tag, f"the label of bubble {name!r} sits closer to {closest!r}")
        used.add(name)


def ticks(page, scales, report) -> None:
    seen = {"x": set(), "y": set()}
    for tag in page.all("text", having="data-tick"):
        which, value = tag.get("data-tick"), tag.num("data-value")
        if which not in seen:
            report(tag, f"data-tick is {which!r}; it must be x or y")
            continue
        at = tag.num(which)
        if value is None or at is None:
            report(tag, f"a tick on the {which} axis has no readable data-value or position")
            continue
        if cc.printed(tag.words) != value:
            report(tag, f"a tick on the {which} axis declares {value:g} and prints {tag.words!r}")
            continue
        seen[which].add(value)
        scale = scales[which]
        if scale and abs(at - scale.at(value)) > TICK_SLACK:
            report(tag, f"the {which} tick {value:g} is drawn at {at:g}, but the bubbles put it at {scale.at(value):.1f}")
    for which, values in seen.items():
        if len(values) < 2:
            report(None, f"the {which} axis has {len(values)} bound tick(s); two are needed to read a scale")


def inspect(page: cc.Page, report: cc.Report) -> None:
    bubbles = read(page, report)
    if len(bubbles) < 4:
        report(None, f"only {len(bubbles)} readable bubble(s); four are needed to test a scale "
                     "(an unclosed quote also hides a circle)")
        return
    cc.drift(page, report, lambda t: (
        f"bubble {t.get('data-name')!r}" if t.name == "circle" and "data-size" in t
        else f"the label {t.words!r}" if t.name == "text" and ("data-name" in t or "data-tick" in t) else None))
    scales = {"x": axis(bubbles, "x", "cx", "x", report), "y": axis(bubbles, "y", "cy", "y", report)}
    areas(bubbles, report)
    for extra in [b for b in bubbles if cc.ACCENT.search(b.tag.get("stroke", ""))][1:]:
        report(extra, f"bubble {extra.name!r} is a second accent; one bubble may carry it")
    stacking(bubbles, report)
    labels(page, bubbles, report)
    ticks(page, scales, report)


if __name__ == "__main__":
    sys.exit(cc.run("bubble chart", claims, inspect, "positions on one scale and areas in proportion"))
