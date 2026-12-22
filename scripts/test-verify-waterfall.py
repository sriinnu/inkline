#!/usr/bin/env python3
"""Cases for verify-waterfall.py: one honest walk, spoiled one way at a time."""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import Cases

PAPER, TINT, MUTED, INK = "#f7f5f0", "rgba(71,90,107,0.15)", "#475a6b", "#1b2733"
BASE = 400


def signed(v: Decimal) -> str:
    return f"+{v:f}" if v > 0 else f"{v:f}"


def chart(steps=("64", "-38", "22"), start="240", px=1.0, mid=None, extra="", before="", after="", css="",
          paint=None, paper=PAPER) -> str:
    """The honest walk at `px` pixels per unit. `extra` lands on the first step's bar.

    `mid` is the number of steps before a subtotal; `paint` maps a bar number to
    (fill, stroke).
    """
    rows = [("total", Decimal(start))]
    for i, step in enumerate(map(Decimal, steps)):
        if i == mid:
            rows.append(("subtotal", None))
        rows.append(("delta", step))
    rows.append(("total", None))
    level, marks = Decimal(0), []
    for i, (role, value) in enumerate(rows):
        value = level if value is None else value
        low, high = sorted((level, level + value)) if role == "delta" else (Decimal(0), value)
        level = level + value if role == "delta" else value
        x, top, bottom = 100 + 144 * i, BASE - px * float(high), BASE - px * float(low)
        fill, stroke = ("rgba(27,39,51,0.08)", INK) if role != "delta" else (TINT if value > 0 else paper, MUTED)
        fill, stroke = (paint or {}).get(i, (fill, stroke))
        text = signed(value) if role == "delta" else f"{value:f}"
        label_y = bottom + 12 if role == "delta" and value < 0 else top - 8
        marks.append(f'<rect {extra if i == 1 else ""} x="{x}" y="{top:g}" width="96" height="{bottom - top:g}" '
                     f'fill="{fill}" stroke="{stroke}" data-role="{role}" data-value="{text}" data-name="Bar {i}"/>\n'
                     f'<text x="{x + 48}" y="{label_y:g}" text-anchor="middle">{text.replace("-", "−")}</text>\n')
        if i < len(rows) - 1:
            y = BASE - px * float(level)
            marks.append(f'<line x1="{x + 96}" y1="{y:g}" x2="{x + 144}" y2="{y:g}" data-carry="{level:f}"/>\n')
    return (f"<!DOCTYPE html><style>:root {{ --color-paper: {paper}; }} {css}</style>"
            f"<svg><desc>Waterfall chart.</desc>\n{before}{''.join(marks)}{after}</svg>")


CHART = chart()                      # 240 +64 -38 +22 = 288
CENTS = chart(("64000000.1", "-38000000.1", "22000000.1"), "240000000.1", px=1e-6)


def swap(old, new, source=CHART) -> str:
    assert old in source, old
    return source.replace(old, new, 1)


t = Cases("verify-waterfall")
t.shipped()
t.command()
t.movers(chart, "bar 'Bar 1'")

t.passes("an honest walk", CHART)
t.passes("with a subtotal", chart(mid=2))
t.passes("one focal bar", chart(paint={2: ("rgba(13,122,106,0.12)", "#0d7a6a")}))
t.passes("the dark theme", chart(paper="#1b2733", paint={1: ("rgba(195,200,204,0.15)", "#c3c8cc"),
                                                         2: ("#1b2733", "#c3c8cc"),
                                                         3: ("rgba(195,200,204,0.15)", "#c3c8cc")}))
t.passes("dollars and cents", CENTS)
t.passes("fractions", chart(("0.064", "-0.038", "0.022"), "0.240", px=1000))
t.passes("an exponent means the same number", swap('data-value="240"', 'data-value="2.40e2"'))

t.fails("a step that does not add up", swap('data-value="+64"', 'data-value="+70"'), "'Bar 4'", "must conserve")
t.fails("one cent out at the end", swap('data-value="288000000.2"', 'data-value="288000000.21"', CENTS), "must conserve")
t.fails("one ten-billionth out", swap('data-value="0.288"', 'data-value="0.2880000001"',
                                      chart(("0.064", "-0.038", "0.022"), "0.240", px=1000)), "must conserve")
t.fails("below the floor", chart(("-300", "100")), "'Bar 1'", "below the zero floor")
t.fails("an overflowing total", chart().replace('data-value="240"', 'data-value="1.6e308"')
        .replace('data-value="+64"', 'data-value="+1.6e308"'), "must remain finite")
t.fails("an underflowing value", swap('data-value="+64"', 'data-value="+1e-1000000000"'), "not a number")
t.fails("a value that is no number", swap('data-value="+22"', 'data-value="lots"'), "'Bar 3'", "'lots'")
t.fails("an unsigned step", swap('data-value="+22"', 'data-value="22"'), "'Bar 3'", "explicit sign")
t.fails("a zero step", swap('data-value="+22"', 'data-value="+0"'), "'Bar 3'", "zero delta")
t.fails("a zero start", swap('data-value="240"', 'data-value="0"'), "totals must be positive")
t.fails("an unknown role", swap('data-role="delta"', 'data-role="gain"'), "'gain'")
t.fails("no contract", CHART.replace('data-role="', 'data-was="'), "data contract is missing")
t.fails("too few bars", chart(()), "only 2 bar(s)")
t.fails("too many bars", chart(("1",) * 7), "budget of 8")
t.fails("a walk that starts with a step", swap('data-role="total"', 'data-role="delta"'), "first bar")
t.fails("a walk that ends with a subtotal", swap('data-role="total" data-value="288"', 'data-role="subtotal" data-value="288"'),
        "last bar")
t.fails("a total inside", swap('data-role="delta"', 'data-role="total"'), "call a resting point a subtotal")
t.fails("two subtotals", chart(("64", "-38", "22", "5")).replace('data-role="delta"', 'data-role="subtotal"', 2), "2 subtotals")
t.fails("no steps", CHART.replace('data-role="delta"', 'data-role="subtotal"'), "no step bars")
t.fails("a bar without geometry", swap('width="96" ', ""), "'Bar 0'", "no readable x, y, width and height")
t.fails("a flat bar", swap('height="64"', 'height="0"'), "'Bar 1'", "positive, finite")

t.fails("a total drawn too tall", swap('y="112" width="96" height="288"', 'y="80" width="96" height="320"'),
        "top edge of bar 'Bar 4'", "scale puts")
t.fails("a stretched step", swap('height="64"', 'height="84"'), "bottom edge of bar 'Bar 1'")
t.fails("a step raised at the top only", swap('y="96" width="96" height="64"', 'y="86" width="96" height="74"'),
        "top edge of bar 'Bar 1'")

carry = '<line x1="340" y1="96" x2="388" y2="96" data-carry="304"/>'
t.fails("a missing carry", swap(carry, ""), "'Bar 1' and 'Bar 2'", "no carry spans it")
t.fails("two carries in one gap", swap(carry, carry * 2), "2 carries")
t.fails("a carry at the wrong level", swap(carry, carry.replace('"96"', '"120"')), "level sits at")
t.fails("a carry declaring another total", swap('data-carry="266"', 'data-carry="288"'), "declares 288", "266")
t.fails("one cent out on a carry", swap('data-carry="240000000.1"', 'data-carry="240000000.11"', CENTS), "carry declares")
t.fails("a NaN carry", swap('data-carry="240"', 'data-carry="nan"'), "non-numeric data-carry")
t.fails("a sloping carry", swap(carry, carry.replace('y2="96"', 'y2="99"')), "slopes")

t.fails("a wrong printed number", swap(">+64<", ">+46<"), "'Bar 1'", "value +64")
t.fails("one cent out in print", swap(">+64000000.1<", ">+64000000.11<", CENTS), "no printed label")
t.fails("a fall printed without its sign", swap(">−38<", ">38<"), "value -38", "explicit sign")
t.fails("the label moved elsewhere", swap('<text x="436"', '<text x="5"'), "'Bar 2'", "no printed label")
t.fails("a label faded out", swap('<text x="436"', '<text opacity="0" x="436"'), "'Bar 2'", "no printed label")

t.fails("a fall wearing the rise tint", chart(paint={2: (TINT, MUTED)}), "'Bar 2'", "hollow paper")
t.fails("both directions alike", chart(paint={2: (TINT, MUTED)}), "share the same fill")
t.fails("two rise fills", chart(paint={3: ("#eee", MUTED)}), "increases must share one fill")
for ink in ("#0d7a6a", "#4cc4ad", "rgb(13,122,106)"):
    t.fails(f"two accents {ink}", chart(paint={1: (TINT, ink), 3: (TINT, ink)}), "at most one bar")

sys.exit(t.done())
