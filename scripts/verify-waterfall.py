#!/usr/bin/env python3
"""Check that a waterfall conserves its running total and draws it.

A start total, signed steps and an end total that reconciles. A walk that does
not add up renders just as neatly as one that does, so each mark declares its
number and the drawing is recomputed from the declarations:

    <rect data-role="total|delta|subtotal" data-value="+64" data-name="Headcount">
    <line data-carry="304">        the running total, carried across one gap
    <text text-anchor="middle">+64</text>   8px above the bar, 12px below a fall

Declared and printed numbers are compared exactly, so cents and fractions count;
only pixels get a tolerance. The start bar sets the scale and the baseline.

    python scripts/verify-waterfall.py --all | FILE...
"""
from __future__ import annotations

import math
import re
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

SLACK = 0.75        # px; whole-pixel rounding misses by 0.5 at most
REACH = 2.0         # px a carry may stop short of the bars it joins
SIGNS = {"+": 1, "-": -1, "−": -1}
# paper colour -> (fill of an increase, stroke of any step) in the shipped themes
THEMES = {"#1b2733": ("rgba(195,200,204,0.15)", "#c3c8cc"),
          "#f7f5f0": ("rgba(71,90,107,0.15)", "#475a6b")}


def exact(text: str) -> tuple[Fraction | None, bool]:
    """(value, was a sign written). Values a float cannot hold are refused."""
    text = text.strip()
    sign = SIGNS.get(text[:1])
    try:
        number = Decimal(text[1:].strip() if sign else text)
        size = float(number)
        # A tiny exponent would build an enormous denominator, so look first.
        if not math.isfinite(size) or (size == 0 and not number.is_zero()):
            return None, bool(sign)
    except (InvalidOperation, ValueError, OverflowError):
        return None, bool(sign)
    return (sign or 1) * (Fraction(number) if size else Fraction(0)), bool(sign)


class Bar:
    def __init__(self, tag: cc.Tag, name: str, value: Fraction, box: list[float]):
        self.tag, self.role, self.name, self.value = tag, tag.get("data-role"), name, value
        self.x, self.y, w, h = box
        self.right, self.bottom, self.h = self.x + w, self.y + h, h

    @property
    def is_step(self) -> bool:
        return self.role == "delta"


def read(page: cc.Page, report: cc.Report) -> list[Bar]:
    bars: list[Bar] = []
    for tag in page.all("rect", having="data-role"):
        role, name = tag.get("data-role"), tag.get("data-name", f"#{len(bars) + 1}")
        raw = tag.get("data-value", "")
        value, signed = exact(raw)
        box = [tag.num(k) for k in ("x", "y", "width", "height")]
        if role not in ("total", "delta", "subtotal"):
            report(tag, f"bar {name!r} declares the unknown data-role {role!r}")
        elif value is None:
            report(tag, f"bar {name!r} declares data-value {raw!r}, which is not a number")
        else:
            if role == "delta" and not signed:
                report(tag, f"bar {name!r} is a step and must write an explicit sign; data-value is {raw!r}")
            if None in box:
                report(tag, f"bar {name!r} has no readable x, y, width and height")
            elif min(box[2:]) <= 0 or not all(map(math.isfinite, (box[0] + box[2], box[1] + box[3]))):
                report(tag, f"bar {name!r} must have a positive, finite width and height")
            else:
                bars.append(Bar(tag, name, value, box))
    return bars


def shaped(bars: list[Bar], report: cc.Report) -> bool:
    """Is this a walk at all: a total, steps, a total?"""
    if len(bars) < 3:
        report(None, f"only {len(bars)} bar(s); a waterfall needs a start total, a step and an end total")
        return False
    if len(bars) > 8:
        report(None, f"{len(bars)} bars exceed the budget of 8")
    for bar, which in ((bars[0], "first"), (bars[-1], "last")):
        if bar.role != "total":
            report(bar.tag, f"the {which} bar, {bar.name!r}, is a {bar.role}; it must be a total")
            return False
    inner = bars[1:-1]
    for bar in inner:
        if bar.role == "total":
            report(bar.tag, f"bar {bar.name!r} is a total inside the walk; call a resting point a subtotal")
            return False
    rests = [b for b in inner if b.role == "subtotal"]
    if len(rests) > 1:
        report(rests[1].tag, f"{len(rests)} subtotals make two walks; at most one is allowed")
    if not any(b.is_step for b in inner):
        report(None, "there are no step bars between the totals; that is a bar chart, not a waterfall")
        return False
    for bar in bars:
        if not bar.is_step and bar.value <= 0:
            report(bar.tag, f"bar {bar.name!r} is a {bar.role} of {float(bar.value):g}; totals must be positive")
            return False
        if bar.is_step and bar.value == 0:
            report(bar.tag, f"bar {bar.name!r} is a zero delta; leave it out and mention it in the source line")
    return True


def walk(bars: list[Bar], report: cc.Report):
    """(level before, level after) for each bar, or None if the sums break."""
    running = bars[0].value
    levels, sound = [(Fraction(0), running)], True
    for bar in bars[1:]:
        before = running
        if bar.is_step:
            running += bar.value
            try:
                float(running)
            except OverflowError:
                report(bar.tag, f"after bar {bar.name!r} the running total must remain finite, and does not")
                return None
            if running < 0:
                report(bar.tag, f"bar {bar.name!r} takes the running total to {float(running):g}; "
                                "the walk cannot go below the zero floor")
                sound = False
        else:
            if running != bar.value:
                report(bar.tag, f"bar {bar.name!r} declares {float(bar.value):.12g} but the walk arrives at "
                                f"{float(running):.12g}; the running total must conserve")
                sound = False
            before = running = bar.value
        levels.append((before, running))
    return levels if sound else None


def bars_drawn(bars, levels, report):
    """A function from level to y, after holding every bar edge to it."""
    base, unit = bars[0].bottom, bars[0].h / float(bars[0].value)

    def height(level) -> float:
        return base - unit * float(level)

    for bar, (before, after) in zip(bars, levels):
        low, high = sorted((before, after)) if bar.is_step else (0, bar.value)
        if unit <= 0 or not all(map(math.isfinite, (unit, height(low), height(high)))):
            report(bar.tag, f"bar {bar.name!r}: the start bar gives no finite, usable scale")
            return None
        for edge, drawn, level in (("top", bar.y, high), ("bottom", bar.bottom, low)):
            if abs(drawn - height(level)) > SLACK:
                report(bar.tag, f"the {edge} edge of bar {bar.name!r} is drawn at y={drawn:g}, but the shared "
                                f"scale puts the {float(level):g} level at y={height(level):.1f}")
    return height


def carries(page, bars, levels, height, report) -> None:
    lines = []
    for tag in page.all("line", having="data-carry"):
        value, _ = exact(tag.get("data-carry"))
        ends = [tag.num(k) for k in ("x1", "y1", "x2", "y2")]
        if value is None or None in ends:
            report(tag, f"a carry has non-numeric data-carry or coordinates ({tag.get('data-carry')!r})")
        elif abs(ends[1] - ends[3]) > 1e-9:
            report(tag, f"the carry of {tag.get('data-carry')} slopes from y={ends[1]:g} to y={ends[3]:g}; "
                        "a carry is horizontal")
        else:
            lines.append((*sorted((ends[0], ends[2])), ends[1], value, tag))
    for left, right, (_, level) in zip(bars, bars[1:], levels):
        gap = f"the gap between {left.name!r} and {right.name!r}"
        here = [c for c in lines
                if left.x <= c[0] <= left.right + REACH and right.x - REACH <= c[1] <= right.right]
        if len(here) != 1:
            what = "no carry spans it" if not here else f"{len(here)} carries cross it; it has one running total"
            report(right.tag, f"{gap}: {what}")
            continue
        _, _, y, value, tag = here[0]
        if value != level:
            report(tag, f"{gap}: the carry declares {tag.get('data-carry')} but the running total "
                        f"between these bars is {float(level):.12g}")
        if abs(y - height(level)) > SLACK:
            report(tag, f"{gap}: the carry is drawn at y={y:g} but the {float(level):g} level "
                        f"sits at y={height(level):.1f}")


def printed_values(page, bars, report) -> None:
    hiding = ("style", "display", "visibility", "opacity", "fill-opacity")
    texts = [t for t in page.all("text")
             if t.get("text-anchor") == "middle" and not any(k in t for k in hiding)
             and t.num("x") is not None and t.num("y") is not None]
    for bar in bars:
        x, y = (bar.x + bar.right) / 2, bar.bottom + 12 if bar.is_step and bar.value < 0 else bar.y - 8
        said = [exact(t.words) for t in texts if abs(t.num("x") - x) <= SLACK and abs(t.num("y") - y) <= SLACK]
        if not any(value == bar.value and (signed or not bar.is_step) for value, signed in said):
            wanted = f"{float(bar.value):+g} with an explicit sign" if bar.is_step else f"{float(bar.value):g}"
            report(bar.tag, f"bar {bar.name!r}: no printed label states its value {wanted} "
                            f"at ({x:g}, {y:g})")


def treatments(page, bars, report) -> None:
    accented = [b for b in bars if cc.ACCENT.search(b.tag.get("stroke", ""))]
    if len(accented) > 1:
        names = ", ".join(repr(b.name) for b in accented)
        report(accented[1].tag, f"{names} all take the accent; at most one bar may be focal")
    steps = [b for b in bars if b.is_step and b not in accented]
    found = re.search(r"--color-paper\s*:\s*(#[0-9a-fA-F]{6})", page.live)
    paper = found[1].lower() if found else None
    if paper in THEMES:
        # Checked against the theme, not only against each other: a walk with
        # one rise and one fall swapped would still be self-consistent.
        tint, stroke = THEMES[paper]
        for bar in steps:
            fill = re.sub(r"\s+", "", bar.tag.get("fill", "").lower())
            if fill != (tint if bar.value > 0 else paper) or bar.tag.get("stroke", "").lower() != stroke:
                report(bar.tag, f"bar {bar.name!r} is filled {fill!r}: increases require the muted tint and "
                                "decreases require hollow paper, both over the muted stroke")
    rises = {b.tag.get("fill", "") for b in steps if b.value > 0}
    falls = {b.tag.get("fill", "") for b in steps if b.value < 0}
    for which, fills in (("increases", rises), ("decreases", falls)):
        if len(fills) > 1:
            report(None, f"{which} must share one fill; found {sorted(fills)}")
    if len(rises) == 1 and rises == falls:
        report(None, f"increases and decreases share the same fill {next(iter(rises))!r}; "
                     "the sign must survive greyscale")


def claims(page: cc.Page) -> bool:
    # Every file handed to this checker is meant to be a waterfall.
    return True


def inspect(page: cc.Page, report: cc.Report) -> None:
    bars = read(page, report)
    if not bars:
        report(None, "no bar declares data-role and data-value, so the waterfall data contract is missing")
        return
    if not shaped(bars, report):
        return
    cc.drift(page, report, lambda t: (
        f"bar {t.get('data-name')!r}" if t.name == "rect" and "data-role" in t
        else f"the carry of {t.get('data-carry')}" if t.name == "line" and "data-carry" in t else None))
    levels = walk(bars, report)
    if levels is None:
        return
    height = bars_drawn(bars, levels, report)
    if height:
        carries(page, bars, levels, height, report)
    printed_values(page, bars, report)
    treatments(page, bars, report)


def main(argv: list[str]) -> int:
    if argv == ["--all"]:
        argv = [str(p) for p in sorted(cc.EXAMPLES.glob("example-waterfall*.html"))]
    return cc.run("waterfall", claims, inspect, "the running total conserved and drawn where it is declared", argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
