#!/usr/bin/env python3
"""Cases for verify-treemap.py: one honest treemap, spoiled one way at a time."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import Cases

# name: x, y, width, height, share. The areas are the shares; E is a sliver.
CELLS = {"A": (0, 0, 300, 400, "50"), "B": (300, 0, 300, 240, "30"), "C": (300, 240, 180, 160, "12"),
         "D": (480, 240, 104, 160, "6.93"), "E": (584, 240, 16, 160, "1.07")}
KOREAN = "남아메리카 인구 구성 비율 요약"
JAPANESE = "南アメリカ人口構成比率の概要"


def cell(name, x=None, y=None, w=None, h=None, share=None, extra="", mask="", rx=2, copies=1) -> str:
    """A mask and a body of one size. `share=False` leaves the share out."""
    given = (x, y, w, h, share)
    x, y, w, h, share = (old if new is None else new for old, new in zip(CELLS[name], given))
    box = f'x="{x}" y="{y}" height="{h}" rx="{rx}"' + (f' width="{w}"' if w != "" else "")
    stated = "" if share is False else f'data-share="{share}"'
    return (f'<rect {box} {mask} fill="#f7f5f0"/>\n'
            + f'<rect {extra} {box} {stated} fill="#eee"/>\n' * copies)


def label(x=348, y=264, words="South America", extra="") -> str:
    return f'<text x="{x}" y="{y}" font-size="12" {extra}>{words}</text>\n'


def chart(cells=None, text=None, mark=592, more="", extra="", before="", after="", css="") -> str:
    """`cells` maps a name to cell() arguments; `extra` goes on A's body."""
    cells = dict(cells or {})
    cells["A"] = {"extra": extra, **cells.get("A", {})}
    drawn = "".join(cell(n, **cells.get(n, {})) for n in CELLS)
    words = text if text is not None else label()
    return (f"<!DOCTYPE html><style>{css}</style><svg><title>t</title><desc>Treemap.</desc>\n{before}{drawn}{after}"
            f'<text x="16" y="24" font-size="13">Asia · 50% of world</text>\n{words}'
            f'<circle cx="{mark}" cy="300" r="5"/>\n{more}</svg>')


def one(name, **change) -> str:
    return chart(cells={name: change})


t = Cases("verify-treemap")
t.shipped()
t.command()
t.movers(chart, "cell 300x400")
t.passes("an honest treemap", chart())
t.ignores("another type's example", chart().replace("Treemap.", "Marimekko."), name="example-marimekko.html")

# The estimator, in em.
for words, em, mono in ((KOREAN, 15.4, False), (JAPANESE, 14.0, False), ("주문 v2.1", 5.0, False),
                        ("API 게이트웨이 v2", 9.2, False), ("주문（원본）", 6.0, False), ("한글e\u0301", 2.6, False),
                        ("한글e\u20dd", 2.6, False), ("", 0.0, False), ("주문 v2.1", 5.1, True)):
    got = t.checker.estimated_advance(words, mono)
    t.holds(f"advance of {words!r}, mono={mono}", abs(got - em) < 1e-9, f"{got} not {em}")

# Area.
t.fails("a cell drawn too small", one("B", w=240), "240x240", "relative")
t.fails("a cell drawn too large", one("A", w=420), "420x400", "declares")
t.fails("a sliver drawn too large", one("E", w=24), "24x160", "declares")
t.fails("a sliver drawn too small", one("E", w=8), "8x160", "declares")
t.fails("shares short of the whole", one("A", share="40"), "not approximately 100%")

# Metadata.
t.fails("a cell without a share", one("E", share=False), "no data-share", only=True)
for value in ("unknown", "0", "-1", "NaN", "Infinity", "101"):
    t.fails(f"share {value}", one("A", share=value), "invalid share metadata")
t.fails("mask and body disagree", one("A", mask='data-share="42"'), "conflicting data-share")
t.fails("a cell painted three times", one("A", copies=2), "duplicate rects")
t.fails("nothing marked as a cell",
        chart(cells={n: {"rx": 3, "share": False} for n in CELLS}), "at least 3 parseable")
t.passes("a share marks a cell whatever its corners", chart(cells={"E": {"rx": 3}}))
t.fails("a declared cell below the area floor", one("E", w=2), "cell 2x160")
t.fails("a declared cell past the width limit", one("E", w=901), "cell 901x160")
t.fails("a declared cell past the height limit", one("E", h=461), "cell 16x461")
for width in ("", "wide", "NaN", "Infinity", "0", "-1"):
    t.fails(f"declared width {width!r}", one("A", w=width), "data-share rect")

# Labels and marks.
for name, words in (("Korean", KOREAN), ("Japanese", JAPANESE),
                    ("long", "South America and the Caribbean Basin")):
    t.fails(f"a {name} label too wide", chart(text=label(words=words)), "overflows", "right", only=True)
t.passes("combining marks add no width", chart(text=label(words="e\u0301" * 18)))
t.fails("a label off the left", chart(text=label(extra='text-anchor="end"')), "overflows", "left")
t.fails("a label off the top", chart(text=label(y=244)), "overflows", "top")
t.fails("a marker wider than its sliver", chart(cells={"E": {"w": 8}}, mark=588), "information marker overflows")
t.fails("a label contradicting its share", chart().replace("50% of world", "42% of world"), "same fact")
t.fails("two percentages in one cell", chart().replace("50% of world", "50% of world, or 42%"),
        "conflicting percentage claims")

sys.exit(t.done())
