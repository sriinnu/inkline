#!/usr/bin/env python3
"""Cases for verify-exploded: a three-part stack, spoiled one way at a time."""
import re
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from axonometry import Proj, Rect, prism  # noqa: E402
from casekit import Cases  # noqa: E402

ISO = Proj(200, 300)
WIDE, NARROW = Rect(0, 0, 120, 120, 12), Rect(40, 40, 80, 80, 6)
T = 10


def silhouette(rect, z):
    return f'<path data-role="silhouette" d="{prism(ISO, rect, z, z + T)["sil"]}" fill="none"/>'


def label(key, z, rect, column=460):
    edge = rect.r * 2 ** 0.5 / 2
    x, y = ISO.iso(rect.x1 - rect.r + edge, rect.y0 + rect.r - edge, z + T / 2)
    return (f'<g data-role="label"><line data-role="leader" x1="{x + 6}" y1="{y}" x2="{column - 12}" y2="{y}"/>'
            f'<text data-role="name" x="{column}" y="{y}">{key.title()}</text></g>')


def part(key, level, z, rect, extra=""):
    return (f'<g data-part="{key}" data-name="{key.title()}" data-rect="{rect.attr()}" data-z="{z}" data-t="{T}" '
            f'data-level="{level}"{extra}>{silhouette(rect, z)}{label(key, z, rect)}</g>')


def stack(gap=64, boxes=(WIDE, WIDE, WIDE), extras=("", "", " data-focal")):
    parts = "".join(part(key, i, i * (T + gap), box, extra)
                    for i, (key, box, extra) in enumerate(zip(("data", "logic", "screen"), boxes, extras)))
    trace = '<line data-role="trace" x1="200" y1="300" x2="200" y2="150" stroke-dasharray="4,3"/>'
    return (f'<!DOCTYPE html><html><body><svg viewBox="0 0 600 500"><g data-exploded data-origin="200 300" '
            f'data-gap="{gap}">{trace}{parts}</g></svg></body></html>')


def spoil(pattern, to, source=None):
    out, n = re.subn(pattern, to, source or stack(), count=1, flags=re.S)
    assert n == 1, f"nothing to spoil: {pattern}"
    return out


def add(delta):
    return lambda m: f"{m[1]}{float(m[2]) + delta:g}"


def scientific(source, sign):
    """The same numbers in E notation; arc flags stay single digits."""
    def number(m):
        if m[0] in ("0", "1"):
            return m[0]
        word = format(Decimal(m[0]), "E")
        return word if word.startswith("-") else sign + word
    return re.sub(r'( d=")([^"]+)', lambda m: m[1] + re.sub(r"-?\d+(?:\.\d+)?", number, m[2]), source)


def moving(lift, closed=' data-closed-z="4"'):
    extra = f' data-motion-item{closed} style="--lift:{lift}px"'
    return stack(extras=("", extra, ""))


NUMBER = r"(-?\d+(?:\.\d+)?)"
CROWDED = stack(gap=8)
t = Cases("verify-exploded")

t.passes("an honest stack", stack())
t.passes("an animated part that lifts by what it was exploded", moving(70))
for case, shown in (("a styled span", '<tspan font-weight="600">Data</tspan>'),
                    ("nested spans", "D<tspan>a<tspan>t</tspan></tspan>a"),
                    ("a title and desc, which are not drawn", "Data<title>Part</title><desc>Storage</desc>")):
    t.passes(case + " keeps the label's name", stack().replace(">Data</text>", f">{shown}</text>"))
for sign in ("", "+"):
    t.passes(f"path numbers in E notation {sign}", scientific(stack(), sign))

for case, source, phrase in (
    ("silhouette vertex moved", spoil(r'(d="M )' + NUMBER, add(3)), "silhouette vertex 0"),
    ("corner arc off the ellipse", spoil(r'(d="M [^"]*?A )[\d.]+ [\d.]+', r"\g<1>20 10"), "is not the 2:1 ellipse"),
    ("corner arc swept the wrong way", spoil(r'(d="M [^"]*?A [\d.]+ [\d.]+ 0 0 )1', r"\g<1>0"), "corner arc flags"),
    ("arc flag spelled as a number", spoil(r'(d="M [^"]*?A [\d.]+ [\d.]+ 0 )0', r"\g<1>0e0"), "literal 0 or 1"),
    ("transform on a part", spoil(r'(data-part="logic")', r'\1 transform="translate(0 -12)"'), "carries transform="),
    ("transform on a silhouette", spoil(r'(data-role="silhouette")', r'\1 transform="translate(4 0)"'),
     "carries transform="),
    ("silhouette missing", spoil(r'data-role="silhouette"', 'data-role="outline"'), "no data-role=silhouette"),
    ("two labels for one part", spoil(r'(<g data-role="label">.*?</g>)', r"\1\1"), "more than one label"),
    ("unequal gap", spoil(r'(data-part="screen"[^>]*data-z=")' + NUMBER, add(4)), "gaps must be equal"),
    ("bottom level lifted", spoil(r'(data-part="data"[^>]*data-z=")0', r"\g<1>4"), "must stay at z = 0"),
    ("one level at two heights", spoil(r'(data-part="screen"[^>]*data-level=")2', r"\g<1>1"), "sit at different z"),
    ("levels skip a number", spoil(r'(data-part="screen"[^>]*data-level=")2', r"\g<1>3"), "levels must run"),
    ("gap under the floor", stack(gap=40), "is under max(0.5"),
    ("leader across another part", stack(gap=8, boxes=(WIDE, NARROW, WIDE)), "crosses part"),
    ("labels crowd", CROWDED, "px apart"),
    ("two focal parts", spoil(r'(data-part="data")', r"\1 data-focal"), "focal parts"),
    ("three-word label", stack().replace(">Logic</text>", ">Core logic tier</text>").replace(
        'data-name="Logic"', 'data-name="Core logic tier"'), "keep labels to one or two"),
    ("a part without its label", spoil(r">Logic</text>", ">Logik</text>"), "no label named 'Logic'"),
    ("slanted leader", spoil(r'(data-role="leader"[^>]*? y2=")' + NUMBER, add(5)), "is not horizontal"),
    ("leader off the right edge", spoil(r'(data-role="leader" x1=")' + NUMBER, add(10)), "right extreme is"),
    ("label out of the column", spoil(r'(data-role="name" x=")' + NUMBER, add(8)), "columns"),
    ("label without a name", spoil(r'data-role="name"', 'data-role="caption"'), "needs a data-role=name"),
    ("trace leans", spoil(r'(data-role="trace"[^>]*? x2=")' + NUMBER, add(6)), "trace line is not vertical"),
    ("trace solid", spoil(r' stroke-dasharray="4,3"', ""), "trace line must be dashed"),
    ("lift disagrees with geometry", moving(82), "minus closed z"),
    ("animated part without a closed z", moving(70, closed=""), "needs a number in data-closed-z"),
    ("static part positioned by style", spoil(r'(data-part="logic")', r'\1 style="transform:translateY(-8px)"'),
     "carries a style attribute"),
    ("z is not a number", spoil(r'data-z="0"', 'data-z="NaN"'), "needs a number"),
    ("no thickness", spoil(r' data-t="10"', ""), "needs a number"),
    ("no origin", spoil(r' data-origin="200 300"', ""), "data-origin must be"),
    ("no figure", spoil(r"data-exploded ", ""), "expected one <g data-exploded>"),
):
    t.fails(case, source, phrase)

parse = t.checker.parse_path
points, arcs, _ = parse("M .5 +.25 L -1e1 2E+1 Z")
t.holds("signed and leading-decimal operands", points == [(0.5, 0.25), (-10, 20)] and arcs == [False, False], points)
for bad in ("M 1e+ 2 L 3 4 Z", "M 1e999 2 L 3 4 Z", "M 1 2 q 3 4 Z", "M 1 2 A 3 4 0 0e0 1 5 6 Z",
            "M 1 2 A 3 4 0 0 1.0 5 6 Z"):
    try:
        parse(bad)
    except ValueError:
        t.holds("bad path refused", True)
    else:
        t.holds("bad path refused", False, bad)

t.shipped()
t.command()
sys.exit(t.done())
