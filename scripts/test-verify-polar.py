#!/usr/bin/env python3
"""Cases for verify-polar.py: one honest chart, spoiled one way at a time."""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import HERE, Cases
from pageshell import PAPER_MONO

# Four categories clockwise from twelve o'clock on R=100: value -> ray end.
ENDS = [(0, None), (25, (125, 100)), (50, (100, 150)), (100, (0, 100))]
SPOKES = [(100, 0), (200, 100), (100, 200), (0, 100)]


def category(i, value, end) -> str:
    marks = "" if end is None else (
        f'<line data-polar-ray="" x1="100" y1="100" x2="{end[0]}" y2="{end[1]}" stroke-width="2"/>'
        f'<circle data-polar-marker="" cx="{end[0]}" cy="{end[1]}" r="4" stroke-width="1.2"/>')
    return (f'<g data-polar-category="c{i}" data-polar-index="{i}" data-polar-value="{value}">'
            f'{marks}<text data-polar-value-label="">{value}</text></g>')


def ring(r, extra='fill="none" stroke-width="0.8"') -> str:
    return f'<circle data-polar-ring="" cx="100" cy="100" r="{r}" {extra}/>'


def spoke(i, x, y) -> str:
    return f'<line data-polar-spoke="" data-polar-index="{i}" x1="100" y1="100" x2="{x}" y2="{y}" stroke-width="0.8"/>'


RULE = '<line data-polar-rule="" x1="0" y1="210" x2="200" y2="210" stroke-width="0.8"/>'
CHART = (
    '<!DOCTYPE html><html><body>'
    '<svg data-polar-chart="" data-polar-cx="100" data-polar-cy="100" data-polar-radius="100" '
    'data-polar-min="0" data-polar-max="100" data-polar-start-angle="-90" data-polar-clockwise="true" '
    'data-polar-radius-encoding="linear" data-polar-inner-radius="0">'
    '<rect data-polar-background="" width="100%" height="100%" fill="white"/>'
    + "".join(ring(r) for r in (20, 40, 60, 80, 100))
    + "".join(spoke(i, *p) for i, p in enumerate(SPOKES))
    + "".join(category(i, *v) for i, v in enumerate(ENDS))
    + '</svg></body></html>'
)
LABEL = '<text data-polar-value-label="">25</text>'
ONE = 'data-polar-category="c1"'


def swap(old, new, source=CHART) -> str:
    assert old in source, old
    return source.replace(old, new, 1)


def add(markup) -> str:
    return swap("</svg>", markup + "</svg>")


def sheet(css, body="<body>") -> str:
    return swap("<body>", f"<head><style>{css}</style></head>{body}")


def labelled(attrs, group="") -> str:
    """The 25 label with attributes, optionally under attributes on its category."""
    source = swap(LABEL, f'<text data-polar-value-label="" {attrs}>25</text>')
    return swap(ONE, f"{ONE} {group}", source)


def inside_div(style) -> str:
    return swap("</body>", "</div></body>", swap("<body>", f'<body><div style="{style}">'))


t = Cases("verify-polar")
t.shipped()
t.passes("an honest chart", CHART)
t.passes("the one rule", add(RULE))

SPOILED = [
    # values and geometry
    ("a donut hub", swap('inner-radius="0"', 'inner-radius="25"'), "inner-radius is 25"),
    ("sqrt radius", CHART.replace('x2="125"', 'x2="150"').replace('cx="125"', 'cx="150"'), "'c1'", "linear radius"),
    ("a dot off its ray", swap('cx="125"', 'cx="135"'), "dot of category 'c1'"),
    ("a ray from off centre", swap('data-polar-ray="" x1="100"', 'data-polar-ray="" x1="90"'), "not at the centre"),
    ("a NaN ray end", swap('x2="125"', 'x2="NaN"'), "'c1'", "NaN"),
    ("a ray on zero", swap('<text data-polar-value-label="">0</text>',
                           '<line data-polar-ray="" x1="100" y1="100" x2="100" y2="100"/>'
                           '<text data-polar-value-label="">0</text>'), "'c0'", "zero"),
    ("a positive value with no ray", swap('<line data-polar-ray="" x1="100" y1="100" x2="125" y2="100" stroke-width="2"/>', ""),
     "'c1'", "one of each"),
    ("out of range", swap('data-polar-value="100"', 'data-polar-value="101"'), "101", "outside the scale 0..100"),
    ("a value that is not a number", swap('data-polar-value="25"', 'data-polar-value="x"'), "'c1'", "finite number"),
    ("duplicate index", swap('data-polar-index="3" data-polar-value', 'data-polar-index="2" data-polar-value'), "indices"),
    ("duplicate name", swap('data-polar-category="c2"', 'data-polar-category=" c1 "'), "share a name"),
    ("two focal", CHART.replace('data-polar-index="2" data-polar-value', 'data-polar-focal="true" data-polar-index="2" data-polar-value')
     .replace(ONE, f'{ONE} data-polar-focal="true"'), "focal; at most one"),
    ("three categories", swap(category(3, *ENDS[3]), ""), "3 categories"),
    ("missing metadata", swap('data-polar-max="100" ', ""), "missing data-polar-max"),
    ("metadata that is no number", swap('data-polar-cx="100"', 'data-polar-cx="inf"'), "data-polar-cx", "finite"),
    ("bad direction", swap('clockwise="true"', 'clockwise="yes"'), "not true or false"),
    ("sqrt encoding", swap('encoding="linear"', 'encoding="sqrt"'), "only linear"),
    ("nonzero minimum", swap('min="0"', 'min="5"'), "data-polar-min is 5"),
    ("zero maximum", swap('max="100"', 'max="0"'), "must be positive"),
    ("negative radius", swap('radius="100"', 'radius="-1"'), "data-polar-radius is -1"),
    # frame: rings, spokes, rule, background
    ("a filled ring", add(ring(80, 'fill="red" stroke-width="0.8"')), "filled with red"),
    ("a ring off the grid", add(ring(70)), "radius 70", "20% step"),
    ("a ring off centre", swap('cx="100" cy="100" r="20"', 'cx="90" cy="100" r="20"'), "not on the chart centre"),
    ("a thick ring", add(ring(80, 'fill="none" stroke-width="40"')), "stroke-width 40"),
    ("a ring thickened by style", swap(ring(80), ring(80, 'fill="none" stroke-width="0.8" style="stroke-width: 40"')), "stroke-width 40"),
    ("a missing ring", swap(ring(20), ""), "4 grid rings"),
    ("two rings at one radius", swap('r="20"', 'r="40"'), "do not cover"),
    ("tiny duplicate rings", re.sub(r'r="(20|40|60|80|100)"', 'r="0.5"', swap('radius="100"', 'radius="1"')),
     "do not cover"),
    ("a missing spoke", swap(spoke(3, 0, 100), ""), "spokes are indexed [0, 1, 2]"),
    ("a turned spoke", swap(spoke(1, 200, 100), spoke(1, 190, 130)), "spoke 1 ends at (190, 130)"),
    ("a thick spoke", swap('x2="200" y2="100" stroke-width="0.8"', 'x2="200" y2="100" stroke-width="9"'), "spoke 1", "stroke-width 9"),
    ("a thick rule", add(swap('"0.8"', '"40"', RULE)), "the rule has stroke-width 40"),
    ("two rules", add(RULE + RULE), "2 rule elements"),
    ("a partial background", swap('width="100%"', 'width="50%"'), "cover the full chart"),
    ("an oversized dot", swap('cy="100" r="4"', 'cy="100" r="40"'), "radius 40", "must be 4"),
    ("a thick dot", swap('r="4" stroke-width="1.2"', 'r="4" stroke-width="40"'), "dot of category 'c1'", "stroke-width 40"),
    ("a thick ray", swap('stroke-width="2"', 'stroke-width="40"'), "ray of category 'c1'", "stroke-width 40"),
    # things that may not be drawn
    ("a wedge", add('<path data-polar-wedge="" d="M0 0"/>'), "<path>", "wedge"),
    ("a polygon", add('<polygon points="100,100 100,20 180,100" fill="red"/>'), "<polygon>", "wedge"),
    ("a use reference", add('<use href="#w"/>'), "<use>", "may be drawn"),
    ("a nested svg", add("<svg></svg>"), "<svg>", "may be drawn"),
    ("a filled circle", add('<circle cx="100" cy="100" r="80" fill="red"/>'), "not a ring or a category dot"),
    ("a second rect", add('<rect width="50%" height="50%"/>'), "not the background"),
    ("a bare line", add('<line x1="100" y1="100" x2="200" y2="100" stroke-width="80"/>'), "not a spoke"),
    ("a ray outside a category", add('<line data-polar-ray="" x1="0" y1="0" x2="1" y2="1"/>'), "not a spoke, a category ray"),
    ("a marker url", swap('data-polar-ray=""', 'data-polar-ray="" marker-end="url(#tip)"'), "through marker-end"),
    ("a paint url", swap('fill="white"', 'fill="url(#g)"'), "through fill"),
    ("a chart on a div", swap("</svg>", "</div>", swap('<svg data-polar-chart=""', '<div data-polar-chart=""')), "must be on the <svg>"),
    ("no chart", "<svg></svg>", "missing data-polar-chart"),
    ("two charts", swap("</body>", '<svg data-polar-chart=""></svg></body>'), "2 data-polar-chart"),
    ("a stray end tag", add('</bogus><polygon points="0,0"/>'), "mismatched closing tag </bogus>"),
    ("an unclosed chart", CHART.split("</svg>")[0], "never closed"),
    ("repeated ray width", swap('stroke-width="2"', 'stroke-width="40" stroke-width="2"'), "<line> repeats", "stroke-width"),
    ("repeated dot radius", swap('r="4"', 'r="40" r="4"'), "<circle> repeats the attribute r"),
    ("repeated ring fill", swap('fill="none"', 'fill="red" fill="none"'), "repeats the attribute fill"),
    # restyling the marks
    ("a transform", swap('<g data-polar-category="c1"', '<g transform="scale(10)" data-polar-category="c1"'), "enclosing <g>"),
    ("a class", swap('data-polar-marker=""', 'data-polar-marker="" class="m"'), "class attribute"),
    *((f"inline style {s}", swap('data-polar-marker=""', f'data-polar-marker="" style="{s}"'), "style attribute")
      for s in ("r:40px", "cx:1000px;cy:1000px", "translate:100px 0", "offset-distance:100%")),
    ("an external stylesheet", swap("<body>", '<head><link rel="stylesheet" href="https://example.com/c.css"></head><body>'),
     "only Google Fonts"),
    ("the mono file as a picture", sheet(PAPER_MONO.replace("@font-face", "svg").replace("src:", "background:")), "loads another file"),
    ("another font file", sheet(PAPER_MONO.replace("v1.000", "main")), "loads another file"),
    ("a wider universal rule", sheet("* { box-sizing: border-box; margin: 0; }"), "can reach into the chart"),
    ("an import", sheet("@import url(https://attacker.invalid/p.css);"), "loads another file"),
    ("css stroke width", sheet("[data-polar-ray]{stroke-width:40!important}"), "paint or geometry"),
    ("css dot radius", sheet("circle[data-polar-marker]{r:40px}"), "paint or geometry"),
    ("css dot position", sheet("circle[data-polar-marker]{cx:1000px;cy:1000px}"), "paint or geometry"),
    ("css all shorthand", sheet("[data-polar-ray]{all:initial!important}"), "selector", "reach into the chart"),
    ("css scale", sheet("[data-polar-ray]{scale:10}"), "selector", "reach into the chart"),
    ("css on svg beyond layout", sheet("svg{width:10%}"), "selector `svg`"),
    # values a reader cannot see
    ("a blank label", swap(LABEL, '<text data-polar-value-label="">  </text>'), "finite number"),
    ("a wrong label", swap(LABEL, '<text data-polar-value-label="">26</text>'), "declares 25 and prints 26"),
    ("no label", swap(LABEL, ""), "0 value labels"),
    *((f"label with {a}", labelled(a), "is hidden") for a in (
        "hidden", 'aria-hidden="true"', 'style="display: none"', 'style="visibility: hidden"', 'style="opacity: 0"',
        'display=" NONE "', 'visibility=" HiDdEn "', 'opacity=" 0.0 "')),
    *((f"category with {a}", swap(ONE, f"{ONE} {a}"), "is hidden") for a in (
        'visibility="hidden"', 'display="none"', 'opacity="0"', 'opacity="0%"', 'opacity="-1"', 'opacity="-10%"')),
    ("display none cannot be undone", labelled('display="inline" visibility="visible"', 'display="none"'), "is hidden"),
    ("opacity zero cannot be undone", labelled('opacity="1"', 'opacity="0"'), "is hidden"),
    ("inherit keeps hidden", labelled('visibility="inherit"', 'visibility="hidden"'), "is hidden"),
    ("a hidden wrapper", inside_div("display:none"), "is hidden"),
    *((f"wrapper {s}", inside_div(s), "is hidden") for s in (
        "display:none!important; display:block", "display: none ! important ; display:block",
        "visibility:hidden !important; visibility:visible")),
    *((f"stylesheet {css}", sheet(css, '<body class="wrapper">'), "can hide the chart") for css in (
        "body { display:none; }", "body { visibility:hidden; }", ":root { opacity:0%; }",
        ".wrapper { opacity:-1; }", "body { display:none!important; display:block; }")),
]
for case, source, *phrases in SPOILED:
    t.fails(case, source, *phrases)

for case, source in [
    ("a visible child of a hidden category", labelled('visibility="visible"', 'visibility="hidden"')),
    ("initial restores visibility", labelled('visibility="initial"', 'visibility="hidden"')),
    ("a hidden sibling of the chart", swap("<svg ", "<div hidden><br/></div><svg ")),
    ("the page's own mono face", sheet(PAPER_MONO)),
    ("border-box on everything", sheet("* { box-sizing: border-box; }")),
    ("ordinary stylesheet layout", sheet("body { display:flex; opacity:50%; visibility:visible; }")),
    ("the layout rule on svg", sheet("svg { width: 100%; min-width: 900px; display: block; }")),
    ("google fonts", swap("<body>", '<head><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=A"></head><body>')),
    ("an important visible wins", inside_div("display:block!important; display:none")),
    ("percent opacity", swap(ONE, f'{ONE} opacity="50%"')),
    ("invalid opacity is ignored", swap(ONE, f'{ONE} opacity="invalid"')),
    ("a visible, faded category", swap(ONE, f'{ONE} visibility="visible" opacity="0.5"')),
]:
    t.passes(case, source)


def command(*sources: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as folder:
        paths = [Path(folder) / f"v{i}.html" for i in range(len(sources))]
        for path, source in zip(paths, sources):
            path.write_text(source, encoding="utf-8")
        run = subprocess.run([sys.executable, "-I", str(HERE / "verify-polar.py"), *map(str, paths)],
                             capture_output=True, text=True)
        return run.returncode, run.stdout + run.stderr


code, out = command(CHART, CHART)
t.holds("matching variants exit 0", code == 0, out)
code, out = command(CHART, CHART.replace('data-polar-value="25"', 'data-polar-value="26"'), CHART)
t.holds("variant drift is reported on the file that differs", code == 1 and "v1.html: variant data drift" in out, out)
code, out = command(CHART, swap('inner-radius="0"', 'inner-radius="25"'))
t.holds("a finding names its file", code == 1 and "v1.html:1: data-polar-inner-radius" in out, out)
t.holds("no arguments checks the shipped examples", command()[0] == 0)
with tempfile.TemporaryDirectory() as folder:
    absent = str(Path(folder) / "absent.html")
    t.holds("a missing file exits 2", subprocess.run(
        [sys.executable, "-I", str(HERE / "verify-polar.py"), absent], capture_output=True).returncode == 2)

sys.exit(t.done())
