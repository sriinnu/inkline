#!/usr/bin/env python3
"""verify-marimekko: one honest chart, spoiled one way at a time."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit
import chartcheck as cc

t = casekit.Cases("verify-marimekko")

TOP, HEIGHT, GUTTER = 40, 380, 4
WIDTHS = {"A": 495.556, "B": 297.333, "C": 99.111}
LEFT = {"A": 40, "B": 40 + 495.556 + GUTTER, "C": 40 + 495.556 + GUTTER + 297.333 + GUTTER}
DATA = {"A": [("Linux", 300), ("macOS", 200)], "B": [("Linux", 240), ("Windows", 60)], "C": [("Linux", 100)]}
ACCENTED = ' stroke="#0d7a6a" fill="rgba(13,122,106,0.16)"'


def text(body: str, x: float, y: float, **data) -> str:
    bound = "".join(f' data-{k}="{v}"' for k, v in data.items())
    return f'<text{bound} x="{x:g}" y="{y:g}" font-size="9" font-family="monospace" text-anchor="{"middle" if data["role"] == "caption" else "start"}">{body}</text>'


def segment(column: str, series: str, amount: float, y: float, h: float, extra="", **box) -> str:
    box = {"x": LEFT[column], "y": y, "width": WIDTHS[column], "height": h, **box}
    drawn = " ".join(f'{k}="{v:g}"' for k, v in box.items())
    paint = ACCENTED if series == "macOS" else ' fill="#1b2733"'
    return (f'<rect {drawn} fill="#fff"/>'
            f'<rect {extra} data-column="{column}" data-segment="{series}" data-amount="{amount}" {drawn}{paint}/>')


CAPTIONS = [text(f"{c} · {share}%", LEFT[c] + WIDTHS[c] / 2, 438, column=c, role="caption")
            for c, share in (("A", 56), ("B", 33), ("C", 11))]
KEYS = [text(s, 272 + 90 * i, 497, segment=s, role="key") for i, s in enumerate(("Linux", "macOS", "Windows"))]
LABELS = [text(body, LEFT[c] + 16, TOP + dy, column=c, segment=s, role="label")
          for body, c, s, dy in (("300 min · 60%", "A", "Linux", 28), ("200 min · 40%", "A", "macOS", 256),
                                 ("60 min · 20%", "B", "Windows", 332))]


def chart(data=DATA, extra="", before="", after="", css="", tail="", title="Marimekko fixture.") -> str:
    marks, first = [], True
    for column, rows in data.items():
        y, total = TOP, sum(v for _, v in rows)
        for series, amount in rows:
            h = HEIGHT * amount / total
            marks.append(segment(column, series, amount, y, h, extra if first else ""))
            y, first = y + h, False
    return (f'<svg viewBox="0 0 1000 500"><style>svg {{ width: 100%; }} .eyebrow {{ text-transform: uppercase; }}\n{css}</style>'
            f'<desc>{title}</desc><rect width="100%" height="100%" fill="#f7f7f4"/>'
            f'{before}{"".join(marks)}{"".join(LABELS)}{after}{"".join(CAPTIONS + KEYS)}{tail}</svg>')


HONEST = chart()
A_LINUX = segment("A", "Linux", 300, TOP, 228)
B_WINDOWS = segment("B", "Windows", 60, TOP + 304, 76)


def swap(old: str, new: str, base: str = HONEST) -> str:
    assert old in base, old
    return base.replace(old, new, 1)


def a_linux(y=TOP, h=228, amount=300, **box) -> str:
    return swap(A_LINUX, segment("A", "Linux", amount, y, h, **box))


def widen(width: float) -> str:
    """Column A drawn at another width, with B and C moved along to keep the gutters."""
    drawn = HONEST.replace(f'width="{WIDTHS["A"]:g}"', f'width="{width:g}"')
    for column in "BC":
        drawn = drawn.replace(f'x="{LEFT[column]:g}"', f'x="{LEFT[column] + width - WIDTHS["A"]:g}"')
    return drawn


def relabel(body: str, column="A", series="Linux", x=None, y=TOP + 28, role="label") -> str:
    x = LEFT["A"] + 16 if x is None else x
    return swap(LABELS[0], text(body, x, y, column=column, segment=series, role=role))


def marker(cx: float, cy: float) -> str:
    return chart(tail=f'<circle cx="{cx:g}" cy="{cy:g}" r="5"/>')


# honest drawings
t.passes("an honest chart, with scenery rects", HONEST)
t.shipped()
t.passes("no focal segment", swap(ACCENTED, ' fill="#1b2733"'))
t.passes("a printed share within a point", relabel("300 min · 60.4%"))
t.passes("a marker inside its segment", marker(LEFT["A"] + 200, TOP + 100))
t.passes("a commented-out rect is not live", chart(tail="<!--" + segment("A", "BSD", 9, TOP, 5) + "-->"))
t.passes("a repeated attribute counts the first time", swap('data-amount="300"', 'data-amount="300" data-amount="9"'))
t.fails("a repeated attribute, false value first", swap('data-amount="300"', 'data-amount="900" data-amount="300"'),
        "column 'A' is")
t.passes("upper-case names", swap('data-amount="300"', 'DATA-AMOUNT="300"'))
t.passes("a quoted > does not end a tag", swap('data-amount="300"', 'data-note=">" data-amount="300"'))
t.fails("a quoted > hides no lie", swap('data-amount="300"', 'data-note=">" data-amount="900"'), "column 'A' is")

# geometry against amounts
t.fails("a column too wide", widen(600), "column 'A' is 600 wide")
t.fails("a segment narrower than its column", swap(f'data-amount="200" x="40" y="268" width="{WIDTHS["A"]:g}"',
                                                    'data-amount="200" x="40" y="268" width="400"'), "segment A × macOS", "full width")
t.fails("a boundary off its share", a_linux(h=260), "segment A × Linux is 260 px tall")
t.fails("an area off its share", widen(700), "segment A × Linux draws", "300 of 900")
t.fails("a gap", a_linux(h=200), "starts 28 px below the end of A × Linux")
t.fails("an overlap", a_linux(h=250), "above the end of A × Linux")
t.fails("a short column", swap(B_WINDOWS, segment("B", "Windows", 60, TOP + 304, 46)), "column 'B'", "full plot height")
t.fails("an unequal gutter", swap(segment("C", "Linux", 100, TOP, HEIGHT),
                                  segment("C", "Linux", 100, TOP, HEIGHT, x=LEFT["C"] + 12)), "gutter before column 'C'")
t.fails("overlapping columns", swap(segment("C", "Linux", 100, TOP, HEIGHT),
                                    segment("C", "Linux", 100, TOP, HEIGHT, x=LEFT["C"] - 20)), "columns never overlap")

flipped = chart({**DATA, "B": [("macOS", 60), ("Linux", 240)]})
t.fails("two series trade places", flipped, "column 'B' draws 'macOS' above 'Linux'", "other way round")
t.holds("series order is reported once", sum("other way round" in f for f in t.look(flipped)) == 1)
t.fails("a second focal segment", swap('data-amount="300"', 'stroke="#4cc4ad" data-amount="300"'), "one focal segment")

# segments that cannot be verified
t.fails("a second rect", chart(tail=A_LINUX), "second rect declares segment A × Linux")
for value in ("0", "lots", "NaN"):
    t.fails(f"an amount of {value}", swap('data-amount="300"', f'data-amount="{value}"'), "segment A × Linux", value)
t.fails("no amount", swap(' data-amount="300"', ""), "declares no data-amount")
t.fails("no column", swap('data-column="A" data-segment', "data-segment"), "both its column")
t.fails("no geometry", swap('data-amount="300" x="40"', 'data-amount="300" x="left"'), "missing or unparseable")

# captions, keys, labels, markers
t.fails("a caption off centre", swap(CAPTIONS[0], text("A · 56%", 100, 438, column="A", role="caption")), "centred")
t.fails("a caption naming another column", swap(">A · 56%<", ">Z · 56%<"), "does not name")
t.fails("a caption's wrong share", swap("A · 56%", "A · 40%"), "prints 40%", "55.6%")
t.fails("a missing caption", swap(CAPTIONS[2], ""), "column 'C' has no caption")
t.fails("a second caption", chart(tail=CAPTIONS[0]), "second caption")
t.fails("a caption for no column", chart(tail=text("Q", 1, 438, column="Q", role="caption")), "which no segment declares")
t.fails("a key for no series", chart(tail=text("BSD", 1, 497, segment="BSD", role="key")), "names series 'BSD'")
t.fails("a second key", chart(tail=KEYS[0]), "second legend key")
t.fails("a key reading something else", swap(">Windows</text>", ">Win</text>"), "reads 'Win'")
t.fails("a missing key", swap(KEYS[2], ""), "series 'Windows' has no legend key")
t.fails("a label outside its segment", relabel("300 min", y=TOP + 300), "outside the", "A × Linux")
t.fails("a label too long for its segment",
        chart(tail=text("one hundred minutes on Linux runners", LEFT["C"] + 4, TOP + 100,
                        column="C", segment="Linux", role="label")), "overflows", "C × Linux", "right")
t.fails("a label's wrong amount", relabel("250 min · 60%"), "prints 250", "data-amount=300")
t.fails("a label's wrong share", relabel("300 min · 70%"), "prints 70%", "60.0%")
t.fails("a label for no segment", relabel("1", column="C", series="Windows"), "which no rect declares")
t.fails("an unknown role", relabel("300", role="note"), "data-role='note'")
t.fails("no role", swap(' data-role="label"', ""), "data-role=None")
t.fails("a marker crossing its edge", marker(LEFT["C"] + 2, TOP + 100), "marker overflows", "C × Linux", "left")

# nothing may move or resize a checked mark
t.movers(lambda **kw: chart(**kw), "segment A × Linux")
t.fails("a translated label", swap('data-role="label"', 'data-role="label" style="translate: 0 9px"'), "the label", "its own")
t.fails("a transformed caption", swap('data-role="caption"', 'data-role="caption" style="transform: scale(2)"'),
        "the label", "inline style")
t.fails("a transformed marker", chart(tail=f'<circle transform="scale(2)" cx="{LEFT["A"] + 200}" cy="140" r="5"/>'),
        "information marker", "its own")
t.fails("a stylesheet x", chart(css=".a { x: 9px }"), "stylesheet", "`x`")
for extra in ('style="width: 9px"', 'style="/**/height: 9px"'):
    t.fails(f"segment with {extra}", chart(extra=extra), "segment A × Linux", "resized by its own")
t.fails("an ancestor resizing", chart(before='<g style="height: 50%">', after="</g>"), "enclosing <g>", "height")
for rule in ("rect { width: 9px }", "[data-segment] { height: 9px }", "svg > * { width: 9px }",
             "rect { /**/ width: 9px }", ".bar:hover { width: 9px }"):
    paint = ' class="bar"' if ".bar" in rule else ""
    t.fails(f"stylesheet {rule}", chart(css=rule, extra=paint), "can resize a segment")
t.passes("sizes that cannot reach a segment",
         chart(css=".card-dot { width: 7px; height: 7px } .legend text { height: 1em }"))
t.passes("a transform inside a comment",
         chart(css="/* transform: scale(2); rect { width: 1px } */", extra='style="fill: #1b2733 /* transform: x */"'))

# what is and is not a marimekko
bare = '<svg viewBox="0 0 10 10"></svg>'
t.fails("the name alone claims a file", bare, "0 verifiable column(s)")
t.fails("the description alone claims a file", "<svg><desc>A mosaic chart.</desc></svg>", "0 verifiable",
        name="example-other.html")
t.fails("one column is not a marimekko", chart({"A": DATA["A"]}), "1 verifiable column(s)")
t.fails("data-segment claims any file", a_linux(h=260), "260 px tall", name="example-other.html")
t.fails("a broken quote is not a pass", '<svg><rect data-note=">" x="40 data-segment="Linux" y="1"/></svg>',
        "no complete <rect>", name="example-other.html")
t.ignores("a commented-out rect", f"<svg><!--{A_LINUX}--></svg>")
t.ignores("a treemap's data-share", '<svg><rect data-share="0.5" width="1" height="1"/></svg>')
t.ignores("data-segment on text only", '<svg><text data-segment="x">x</text></svg>')
t.ignores("a beeswarm", '<svg><circle data-value="3" cx="1" cy="1" r="3"/></svg>')
for path in sorted(cc.EXAMPLES.glob("example-treemap*.html")):
    t.ignores(path.name, path.read_text(encoding="utf-8"), name=path.name)

t.command()
sys.exit(t.done())
