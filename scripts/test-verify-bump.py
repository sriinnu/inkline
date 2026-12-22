#!/usr/bin/env python3
"""verify-bump: one honest chart, spoiled one way at a time."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit
import chartcheck as cc

t = casekit.Cases("verify-bump")


def chart(count=4, columns=4, extra="", before="", after="", css="", title="Fixture.") -> str:
    """`count` series whose ranks rotate; s0 is focal and takes `extra`."""
    xs = [200 + 150 * i for i in range(columns)]
    parts = [f'<text data-axis="{i}" data-state="T{i}" x="{x}" y="560">T{i}</text>' for i, x in enumerate(xs)]
    for s in range(count):
        ranks = [(s + c) % count + 1 for c in range(columns)]
        ys = [100 + 40 * (rank - 1) for rank in ranks]
        stroke, width, radius = ("#0d7a6a", 2.4, 4) if s == 0 else ("#1b2733", 1.2, 3)
        d = "M" + " L".join(f"{x},{y}" for x, y in zip(xs, ys))
        parts.append(f'<path {extra if s == 0 else ""} data-series="s{s}" data-ranks="{",".join(map(str, ranks))}" '
                     f'd="{d}" stroke="{stroke}" stroke-width="{width}"/>')
        parts += [f'<circle cx="{x}" cy="{y}" r="{radius}"/>' for x, y in zip(xs, ys)]
        for end, at, name_x, rank_x in (("first", 0, xs[0] - 48, xs[0] - 16), ("last", -1, xs[-1] + 48, xs[-1] + 16)):
            key = f'data-series="s{s}" data-end="{end}"'
            parts.append(f'<text {key} data-role="name" x="{name_x}" y="{ys[at] + 3.5:g}">s{s}</text>')
            parts.append(f'<text {key} data-role="rank" x="{rank_x}" y="{ys[at] + 3.5:g}">#{ranks[at]}</text>')
    return f'<svg><style>{css}</style><desc>{title}</desc>{before}{"".join(parts)}{after}</svg>'


HONEST = chart()
D = "M200,100 L350,140 L500,180 L650,220"       # the focal series: ranks 1,2,3,4
NAME = 'data-series="s0" data-end="first" data-role="name" x="152" y="103.5"'
CAPTION = '<text data-axis="2" data-state="T2" x="500" y="560">T2</text>'


def swap(old: str, new: str, base: str = HONEST) -> str:
    assert old in base, old
    return base.replace(old, new, 1)


def path(d: str) -> str:
    return swap(D, d)


def name(old: str, new: str) -> str:
    return swap(NAME, NAME.replace(old, new))


# honest drawings
t.passes("an honest chart", HONEST)
t.shipped()
t.passes("scientific notation", path("M2e2,1e2 L3.5e2,1.4e2 L5e2,1.8e2 L6.5e2,2.2e2"))
t.passes("a trailing decimal point", path("M200.,100. L350.e0,140. L500.,180. L650.,220."))
t.passes("single-quoted attributes", HONEST.replace('"', "'"))

# paths
t.fails("a spline", path("M200,100 C260,100 290,140 350,140 L500,180 L650,220"), "straight segments only")
t.fails("relative commands", path("M200,100 l150,40 l150,40 l150,40"), "relative path commands")
t.fails("unreadable data", path("M banana"), "'s0'", "cannot read")
t.fails("an unknown command", path("M200,100 X350,140 L500,180 L650,220"), "cannot read")
t.fails("no ranks", swap(' data-ranks="1,2,3,4"', ""), "'s0'", "no data-ranks")
t.fails("ranks without a series", swap(' data-series="s0" data-ranks', " data-ranks"), "no data-series")
t.fails("a rank in words", swap('data-ranks="1,2,3,4"', 'data-ranks="1,2,four,4"'), "not a rank")
t.fails("fewer ranks than points", swap('data-ranks="1,2,3,4"', 'data-ranks="1,2,3"'), "declares 3 ranks but draws 4")
t.fails("a false rank in single quotes", swap('data-ranks="1,2,3,4"', 'data-ranks="1,2,3,5"').replace('"', "'"),
        "grid puts that rank")

# the grid and the columns
t.fails("a vertex off its row", path("M200,100 L350,140 L500,174 L650,220"), "rank 3 at y=174", "grid puts")
t.fails("a tie", swap('data-ranks="2,3,4,1"', 'data-ranks="2,3,4,4"'), "snapshot 4", "all #4")
t.fails("an empty rank", swap('data-ranks="2,3,4,1"', 'data-ranks="2,3,4,4"'), "no series at rank #1")
t.fails("rank zero", swap('data-ranks="1,2,3,4"', 'data-ranks="0,2,3,4"'), "ranks count from 1")
t.fails("a private column", path("M200,100 L350,140 L506,180 L650,220"), "visit the same snapshots")
t.fails("columns out of order", path("M350,100 L200,140 L500,180 L650,220"), "does not strictly increase")
flat = '<svg>' + "".join(f'<path data-series="{n}" data-ranks="{r},{r},{r}" d="M1,9 L2,9 L3,9"/>'
                         for n, r in (("a", 1), ("b", 2))) + "</svg>"
t.fails("every rank on one height", flat, "no downward rank grid")

# budgets
t.fails("nine series", chart(9), "9 series", "budget of 4-8")
t.fails("three series", chart(3), "3 series", "budget")
t.fails("seven snapshots", chart(4, 7), "7 snapshots", "budget of 3-6")
t.fails("two snapshots", chart(4, 2), "2 snapshots", "budget")

# focus and dots
t.fails("two accents", swap('stroke="#1b2733" stroke-width="1.2"', 'stroke="#4cc4ad" stroke-width="2.4"'),
        "exactly one editorially focal")
t.fails("focal at plain weight", swap('stroke-width="2.4"', 'stroke-width="1.2"'), "'s0'", "focus cue")
t.fails("a missing dot", swap('<circle cx="500" cy="180" r="4"/>', ""), "no dot at its rank-3")
t.fails("a small focal dot", swap('cx="650" cy="220" r="4"', 'cx="650" cy="220" r="3"'), "dot size")

# labels
t.fails("a rank that differs", swap(">#1</text>", ">#3</text>"), "prints first rank '#3'", "declares rank 1")
t.fails("a rank without its sign", swap(">#1</text>", ">1</text>"), "'#' and the rank")
t.fails("a name that differs", swap(">s0</text>", ">sO</text>"), "bound to series 's0' reads 'sO'")
t.fails("a label on another row", name('y="103.5"', 'y="143.5"'), "name label for series 's0'", "nearer 's1'")
t.fails("a missing label", swap(f'<text {NAME}>s0</text>', ""), "'s0' prints no first name label")
t.fails("a second label", swap("</svg>", f"<text {NAME}>s0</text></svg>"), "second first name label")
t.fails("a label for no path", swap('data-series="s0" data-end="first"', 'data-series="zz" data-end="first"'),
        "'zz'", "no path declares")
t.fails("an unknown end", name('end="first"', 'end="middle"'), "data-end='middle'")
for case, old, new in (("no y", ' y="103.5"', ""), ("an empty y", 'y="103.5"', 'y=""')):
    t.fails(case, name(old, new), "no readable y")
for case, new in (("no x", ""), ("an infinite x", ' x="1e400"')):
    t.fails(case, name(' x="152"', new), "no readable x")
t.fails("a label inside the plot", name('x="152"', 'x="260"'), "inboard of the first endpoint")
t.fails("a last label inside the plot", swap('data-role="rank" x="666"', 'data-role="rank" x="600"'),
        "inboard of the last endpoint")
t.fails("a whole gutter inside the plot", HONEST.replace('x="152"', 'x="260"'), "'s2'", "inboard of the first")
t.fails("a label off its peers' gutter", name('x="152"', 'x="120"'), "off the x=152 gutter")

# captions
t.fails("caption words changed", swap(">T0</text>", ">T1</text>"), "reads 'T1'", "data-state='T0'")
t.fails("two captions alike", swap(">T0</text>", ">T1</text>"), "captions read the same")
t.fails("a missing caption", swap(CAPTION, ""), "no caption for snapshot 3")
t.fails("a second caption", swap(CAPTION, CAPTION * 2), "second caption for snapshot 3")
t.fails("a caption off its column", swap('x="500" y="560"', 'x="520" y="560"'), "snapshot 3", "column is at x=500")
t.fails("a caption without data-state", swap(' data-state="T2"', ""), "no data-state")
t.fails("a caption for no column", swap('data-axis="2"', 'data-axis="9"'), "data-axis='9'")

# nothing may move a checked mark
t.movers(lambda **kw: chart(**kw), "series 's0'")
for extra in ('style="translate: 0 9px"', 'style="y: 9px"', 'style="offset: path(\'M0,0\') 100%"'):
    t.fails(f"path with {extra}", chart(extra=extra), "series 's0'", "inline style")
t.fails("an inline d", chart(extra='style="d: path(\'M0,0 L9,9\')"'), "sets `d`")
t.fails("a stylesheet d", chart(css="path { d: path('M0,0') }"), "sets `d`")
t.fails("a stylesheet y", chart(css="path { y: 9px }"), "stylesheet", "`y`")
t.fails("a moved label", swap('data-role="name" x="152"', 'data-role="name" transform="scale(2)" x="152"'),
        "the label 's0'", "its own")
t.fails("a moved dot", swap("<circle ", '<circle transform="scale(2)" '), "the dot at", "its own")

# what is and is not a bump chart
t.fails("the description alone claims a file", "<svg><desc>A bump chart.</desc></svg>",
        "0 verifiable series", name="example-other.html")
t.fails("data-ranks claims any file", path("M200,101 L350,140 L500,180 L650,220"), "grid puts", name="example-other.html")
t.ignores("a commented-out path", '<svg><!-- <path data-ranks="1,2"/> --></svg>')
t.ignores("a slopegraph", (cc.EXAMPLES / "example-slopegraph.html").read_text(encoding="utf-8"))
shipped = cc.EXAMPLES / "example-bump.html"
slopegraph = casekit.Cases("verify-slopegraph")
t.holds("the slopegraph checker skips the bump chart",
        slopegraph.look(shipped.read_text(encoding="utf-8"), shipped.name) is None)

t.command()
sys.exit(t.done())
