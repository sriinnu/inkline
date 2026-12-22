#!/usr/bin/env python3
"""Cases for verify-sankey.py: one honest flow, spoiled one way at a time."""
from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import Cases

# name: x, y, height, printed value, value line (x, y, anchor). 0.1px per unit.
NODES = {
    "Visits": (80, 60, 200, "2,000", (70, 160, "end")),
    "Signup": (400, 60, 120, "1,200", (406, 52, "middle")),
    "Bounce": (400, 220, 80, "800", (406, 212, "middle")),
    "Paid": (720, 60, 120, "1,200", (740, 120, "start")),
    "Lost": (720, 220, 80, "800", (740, 260, "start")),
}
# x0, top0, x1, top1, height
FLOWS = [(92, 60, 400, 60, 120), (92, 180, 400, 220, 80), (412, 60, 720, 60, 120), (412, 220, 720, 220, 80)]
FILL = 'fill="rgba(79,93,117,0.18)"'


def ribbon(x0, top0, x1, top1, h, h1=None, mid=None, bend=0, extra=FILL, d=None) -> str:
    """`h1` tapers the far end, `mid` slants the controls, `bend` moves one control."""
    h1 = h if h1 is None else h1
    mid = (x0 + x1) / 2 if mid is None else mid
    d = d or (f"M {x0},{top0} C {mid},{top0 + bend} {mid},{top1} {x1},{top1} "
              f"L {x1},{top1 + h1} C {mid},{top1 + h1} {mid},{top0 + h} {x0},{top0 + h} Z")
    return f'<path d="{d}" {extra}/>\n'


def node(name, x=None, y=None, h=None, value=None, at=None, attrs='width="12" fill="#1b2733"') -> str:
    nx, ny, nh, nvalue, (tx, ty, anchor) = NODES[name]
    x, y, h = (nx if x is None else x), (ny if y is None else y), (nh if h is None else h)
    value = nvalue if value is None else value
    at = tx if at is None else at
    return (f'<rect x="{x}" y="{y}" height="{h}" {attrs}/>\n'
            f'<text x="{at}" y="{ty}" text-anchor="{anchor}">{value}</text>\n')


def chart(nodes=None, flows=None, more="", before="", after="", css="", svg="", paper="") -> str:
    """`nodes` maps a name to node() arguments; `flows` maps an index to ribbon() ones."""
    names = ("x0", "top0", "x1", "top1", "h")
    drawn = "".join(ribbon(**{**dict(zip(names, f)), **(flows or {}).get(i, {})}) for i, f in enumerate(FLOWS))
    marks = "".join(node(n, **(nodes or {}).get(n, {})) for n in NODES)
    return (f"<!DOCTYPE html><html><head><style>{css}</style></head><body><svg {svg}><title>t</title>"
            f'<desc>Sankey.</desc>\n<rect width="100%" height="100%" fill="{paper or "#f7f5f0"}"/>\n'
            f"{before}{drawn}{marks}{after}{more}</svg></body></html>")


def one(**change) -> str:
    return chart(flows={0: change})


def bar(**change) -> str:
    return chart(nodes={"Signup": change})


def wide(value: str, more: str = "") -> str:
    return one(extra=f'{FILL} stroke="#000" stroke-width="{value}" {more}')


def hairline(extra: str) -> str:
    return chart(more=f'<path d="M 92,300 L 400,300" stroke="#000" {extra}/>')


t = Cases("verify-sankey")
t.shipped()
t.command()
t.passes("an honest flow", chart())
t.ignores("another type's example", chart().replace("Sankey.", "Bars."), name="example-bar.html")

# The five promises.
t.fails("a tapered ribbon", one(h1=100), "change in width")
t.fails("a node taller than its flow", bar(h=140, value="1,400"), "tall but the flow")
t.fails("a stage that falls short", chart(nodes={"Lost": {"h": 60, "value": "600"}},
                                          flows={3: {"h": 60}}), "every stage")
t.fails("a leak", chart(flows={2: {"h": 90}}), "takes in", "puts out")
t.fails("a mislabelled value", bar(value="1,900"), "off the scale", only=True)
t.fails("a control on the endpoint", one(mid=92), "midline")
t.fails("a control off its edge", one(bend=6), "control point 1", "edge ends")
t.fails("an end that overruns its bar", chart(flows={0: {"h": 150}}), "touches nothing")
t.fails("an unattached ribbon", chart(more=ribbon(150, 320, 300, 320, 20)), "touches nothing")

# Something to check, and only what can be checked.
t.fails("no bars", chart(nodes={n: {"attrs": 'width="30"'} for n in NODES}), "neither a node bar")
t.fails("nothing but paper", "<svg><title>Sankey</title></svg>", "Nothing here could be checked")
t.fails("no ribbons", chart(flows={i: {"d": "M 0,0", "extra": 'fill="none" stroke-dasharray="2"'}
                                   for i in range(4)}), "carries no flow")
t.fails("a swatch-sized rect in the plot", chart(more='<rect x="200" y="100" width="16" height="8"/>'),
        "neither a node bar")
t.passes("a legend swatch", chart(more='<rect x="200" y="490" width="16" height="8"/>'))
t.fails("a bar below the plot", chart(more='<rect x="200" y="490" width="12" height="40"/>'), "neither a node bar")
t.fails("an unreadable path", one(d="M 1,2 Q 3,4 5,6"), "neither a readable ribbon")
t.fails("lowercase relative commands", one(d=f"m 92,60 c {'1,1 ' * 3}l 1,1 c {'1,1 ' * 3}z"),
        "neither a readable ribbon")
t.fails("a filled path that is no ribbon", chart(more='<path d="M 0,0 L 9,9"/>'), "neither a readable ribbon")
t.passes("exponents and plus signs", one(d="M +92,6e1 C 246,60 246,60 400,60 L 400,1.8e2 C 246,180 246,180 "
                                          "92,180 Z"))

# Transforms, clips and hiding.
for extra in ('transform="translate(0 9)"', 'clip-path="url(#c)"', 'mask="url(#m)"'):
    t.fails(f"ribbon with {extra}", one(extra=f"{FILL} {extra}"), "draws somewhere other")
t.fails("a moved group", chart(before='<g transform="scale(2)">', after="</g>"), "transform")
t.fails("a CSS clip path", chart(css="body{clip-path: inset(1px)}"), "clip path")
t.fails("display none", chart(before='<g display="none">', after="</g>"), "hidden element")
t.fails("visibility collapse", one(extra=f'{FILL} visibility="collapse"'), "hidden element")
for value in ("0", "0%", ".0", "+0", "0e5", "-1"):
    t.fails(f"opacity {value}", one(extra=f'{FILL} opacity="{value}"'), "fully transparent")
t.fails("opacity banana", one(extra=f'{FILL} opacity="banana"'), "not a number")
t.passes("opacity 0.55", one(extra=f'{FILL} opacity="0.55"'))

# Markup outside the known set.
for name, source in {
    "a link": chart(before='<a fill-opacity="0">', after="</a>"),
    "a switch": chart(before="<switch>", after="</switch>"),
}.items():
    t.fails(name, source, "does not read")
t.fails("an unknown attribute", one(extra=f'{FILL} systemLanguage="fr"'), "systemlanguage", "does not read")
t.fails("marks inside defs", chart(before="<defs>", after="</defs>"), "inside <defs>")
t.fails("a nested svg", chart(more="<svg></svg>"), "second <svg>")
t.fails("a paint server", one(extra='fill="url(#p)"'), "paint server")
t.fails("an inline style", one(extra=f'{FILL} style="stroke-width:30px"'), "style")
t.fails("a single-quoted style", one(extra=f"{FILL} style='stroke-width:30px'"), "style")
t.fails("a class", one(extra=f'{FILL} class="fat"'), "class")
for where in ("svg", "g"):
    source = chart(svg='style="stroke-width:30"') if where == "svg" else chart(before='<g style="x:1">', after="</g>")
    t.fails(f"style on <{where}>", source, "style")
for attr in ('stroke-width="30"', 'fill="none"', 'fill-opacity="0"', 'opacity="0.5"'):
    t.fails(f"svg sets {attr}", chart(svg=attr), "every descendant inherits")
t.fails("a charref in a value", bar(value="&#57;,900"), "off the scale")
t.passes("a bracket in a quoted attribute", chart(svg='aria-labelledby="a>b"'))
t.fails("the first of two fills wins", one(extra=f'fill="none" {FILL}'), "paints no fill")

# Stylesheets.
for css in ("path { stroke-width: 30px }", "rect{fill:none}", "svg { opacity: .5 }",
            "body { fill-opacity: 0 }", "path { stroke: red }", "* { transform: scale(2) }",
            "path { fill/* c */: none }"):
    t.fails(f"css {css}", chart(css=css), "sets")
t.passes("page layout rules", chart(css="svg { width: 100%; max-width: 100%; display: block } h1 { color: red }"))

# Strokes read as volume.
t.fails("a fat stroke on a ribbon", wide("30"), "reads as volume")
for width in ("1px", ".5", "+1", "1e0"):
    t.passes(f"stroke width {width}", wide(width))
for width in ("1em", "abc", "1.2.3", ""):
    t.fails(f"stroke width {width!r}", wide(width), "cannot be measured")
t.fails("a fat line", chart(more='<line x1="0" y1="0" x2="9" y2="9" stroke-width="30"/>'), "reads as volume")
t.passes("a dashed hairline", hairline('fill="none" stroke-dasharray="4 3" stroke-width="0.75"'))
t.fails("a fat dashed line", hairline('fill="none" stroke-dasharray="4 3" stroke-width="30"'), "reads as volume")
t.fails("an undashed hairline", hairline('fill="none"'), "neither a readable ribbon")
for dash in ("4,3", "2", "4px 3px", "4em 3em", "4% 3%", "4CAP 3Q",
             *(f"4{u} 3{u}" for u in "cap lh ic rex rlh ric vi vb dvh svw lvmin cqw cqmin".split())):
    t.passes(f"dash {dash}", hairline(f'fill="none" stroke-dasharray="{dash}"'))
for dash in ("banana", "0", "0 0", "none", "-4 3", "4foo 3foo", "4 3foo", "4bar", "4000 0"):
    t.fails(f"solid dash {dash}", hairline(f'fill="none" stroke-dasharray="{dash}"'), "neither a readable ribbon")

# Fill must show, and be readable.
for colour in ("rgb(79 93 117 / 0.18)", "rgb(79 93 117)", "rgba(79 93 117 / 18%)", "#4f5d752e", "#2d31"):
    t.passes(f"ribbon fill {colour}", one(extra=f'fill="{colour}"'))
for colour in ("none", "transparent", "rgb(79 93 117 / 0)", "#4f5d7500", "hsl(215 20% 38% / 0)", "rgba(1,2,3,0)",
               "#2d314200"):
    t.fails(f"ribbon fill {colour}", one(extra=f'fill="{colour}"'), "paints no fill")
for colour in ("rgba(1,2,3,x)", "#2d314"):
    t.fails(f"ribbon fill {colour}", one(extra=f'fill="{colour}"'), "cannot read")
for over in ("abc", "1.2.3"):
    t.fails(f"fill-opacity {over}", one(extra=f'{FILL} fill-opacity="{over}"'), "cannot read")
for over in ("200%", "0.9"):
    t.passes(f"fill-opacity {over}", one(extra=f'{FILL} fill-opacity="{over}"'))
t.fails("fill-opacity -0.5", one(extra=f'{FILL} fill-opacity="-0.5"'), "paints no fill")
for attrs in ('fill="none"', 'fill="transparent"', 'fill="rgba(0,0,0,0)"', 'fill-opacity="0"'):
    t.fails(f"an invisible node, {attrs}", bar(attrs=f'width="12" {attrs}'), "touches nothing")

# Lengths are read as the browser reads them.
for width in ("12px", "+12", "9pt"):
    t.passes(f"bar width {width}", bar(attrs=f'width="{width}"'))
for width in ("12em", "12%", "12vw"):
    t.fails(f"bar width {width}", bar(attrs=f'width="{width}"'), "absolute units")
t.passes("x and height in px", bar(x="400px", h="120px"))
for at in ("740px", "7.4e2"):
    t.passes(f"label at {at}", chart(nodes={"Paid": {"at": at}}))
t.fails("label at 33em", chart(nodes={"Paid": {"at": "33em"}}), "absolute units")
t.fails("px label with a false value", chart(nodes={"Paid": {"at": "740px", "value": "2,400"}}), "off the scale")

# Value lines.
t.fails("a blank value", bar(value=""), "no readable value")
t.fails("two value lines", chart(more='<text x="70" y="180" text-anchor="end">9,999</text>'), "more than one value")
t.fails("a value line between two nodes",
        chart(more='<rect x="400" y="190" width="12" height="10"/><text x="420" y="198">5</text>'),
        "could label 2")

# Across the three variants and the reference.
with tempfile.TemporaryDirectory() as folder:
    copy = Path(folder)
    for name in t.checker.VARIANTS:
        shutil.copy(cc.EXAMPLES / name, copy / name)
    reference = copy / "type-sankey.md"
    light = (copy / t.checker.VARIANTS[0]).read_text(encoding="utf-8")
    real = next(line.strip() for line in light.splitlines() if line.strip().startswith("<rect"))
    reference.write_text(f"```svg\n{real}\n```\n", encoding="utf-8")
    t.holds("variants agree", t.checker.variants(copy) == [], t.checker.variants(copy))
    t.holds("a literal excerpt passes", t.checker.excerpts(copy, reference) == [])
    nudged = real.replace("<rect", '<rect data-nudged="1"')
    reference.write_text(f"```svg\n{nudged}\n```\n", encoding="utf-8")
    t.holds("a nudged excerpt fails", "real excerpt" in " ".join(t.checker.excerpts(copy, reference)))
    t.holds("a missing reference fails", t.checker.excerpts(copy, copy / "none.md"))

    dark = copy / t.checker.VARIANTS[1]
    source = dark.read_text(encoding="utf-8")
    bars = t.checker.bars_of(cc.Page(dark, source))
    moved = source.replace(f'height="{bars[0].tag.get("height")}"', 'height="27.43"', 1)
    dark.write_text(moved, encoding="utf-8")
    t.holds("a drifted variant fails", "geometry differs" in " ".join(t.checker.variants(copy)))

    dark.unlink()
    shipped, cc.EXAMPLES = cc.EXAMPLES, copy
    with contextlib.redirect_stderr(io.StringIO()):
        status = t.checker.main(["--all"])
    cc.EXAMPLES = shipped
    t.holds("a missing variant exits 2", status == 2, status)

sys.exit(t.done())
