#!/usr/bin/env python3
"""Cases for verify-ridgeline.py: one honest stack of ridges, spoiled one way at a time."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import HERE, Cases

X0, DX, UNIT = 200, 20, 10      # first bin, bin spacing, axis units per bin


def hump(bins, ridge) -> list[int]:
    peak = 1 + ridge % max(1, bins - 2)
    return [0 if j in (0, bins - 1) else max(0, 12 - 3 * abs(j - peak)) for j in range(bins)]


def attrs(given: dict) -> str:
    """None removes an attribute."""
    return " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in given.items() if v is not None)


def path_d(points) -> str:
    return "M" + " L".join(f"{x:g},{y:g}" for x, y in points) + " Z"


def ridge(s, bins=13, pitch=40, amp=2.0, values=None, ys=None, xs=None, rule=None, name_label=None,
          range_label=None, extra="", line_extra="", text_extra="", **path) -> str:
    """Ridge `s` with its rule and two labels. The dicts and `path` replace attributes."""
    who, base = f"r{s}", 100 + s * pitch
    values = values or hump(bins, s)
    xs = xs or [X0 + i * DX for i in range(len(values))]
    ys = ys or [base - amp * v for v in hump(bins, s)]
    live = [i for i, v in enumerate(values) if v > 0]
    drawn = {"data-ridge": who, "data-baseline": base, "data-bins": ",".join(map(str, values)),
             "d": path_d(zip(xs, ys)), "stroke": "#0d7a6a" if s == 0 else "#475a6b",
             "stroke-width": 2.4 if s == 0 else 1.2}
    drawn.update({k.replace("_", "-"): v for k, v in path.items()})
    line = {"data-ridge": who, "data-role": "baseline", "x1": X0, "y1": base,
            "x2": X0 + (bins - 1) * DX, "y2": base, **(rule or {})}
    name = {"data-ridge": who, "data-role": "name", "x": 180, "y": base + 3.5, **(name_label or {})}
    span = {"data-ridge": who, "data-role": "range", "x": 500, "y": base + 3.5, **(range_label or {})}
    name_text = name.pop("text", who)
    span_text = span.pop("text", f"{live[0] * UNIT}–{live[-1] * UNIT} ms")
    return (f"<line {line_extra} {attrs(line)}/>\n<path {extra} {attrs(drawn)}/>\n"
            f"<text {text_extra} {attrs(name)}>{name_text}</text>\n<text {attrs(span)}>{span_text}</text>\n")


def tick(index, at=None, shown=None, **over) -> str:
    """The caption under bin `index * 12`."""
    value = index * 12 * UNIT
    drawn = {"data-tick": index, "data-bin": value, "x": X0 + index * 12 * DX if at is None else at, "y": 900}
    drawn.update({k.replace("_", "-"): v for k, v in over.items()})
    return f"<text {attrs(drawn)}>{value if shown is None else shown}</text>\n"


TICKS = tick(0) + tick(1)


def page(body, css="", desc="Ridgeline.") -> str:
    return f"<!DOCTYPE html><style>{css}</style><svg><title>t</title><desc>{desc}</desc>\n{body}</svg>"


def chart(n=5, bins=13, pitch=40, amp=2.0, ticks=TICKS, more="", before="", after="", css="", **change) -> str:
    """The honest chart; `change` (see ridge) applies to ridge r1."""
    ridges = "".join(ridge(s, bins, pitch, amp, **(change if s == 1 else {})) for s in range(n))
    return page(before + ridges + after + more + ticks, css)


HONEST_YS = [140 - 2 * v for v in hump(13, 1)]
XS = [X0 + i * DX for i in range(13)]
HONEST_D = path_d(zip(XS, HONEST_YS))
TALL = [140 - 3 * v for v in hump(13, 1)]      # the defect the type exists to prevent


def bent(index, y) -> list:
    return HONEST_YS[:index] + [y] + HONEST_YS[index + 1:]


t = Cases("verify-ridgeline")
t.shipped()
t.command()
t.movers(chart, "ridge 'r1'")

# Honest charts.
t.passes("an honest chart", chart())
t.passes("another grid, pitch and amplitude", chart(n=4, pitch=55, amp=3.0))
t.passes("single quotes", chart().replace('"', "'"))
t.passes("a lowercase z, which has no relative form", chart(d=HONEST_D[:-1] + "z"))
t.passes("a coordinate in scientific notation", chart(d=HONEST_D.replace("L240,", "L2.4e2,")))
t.passes("a quoted > before the bindings", chart(extra='data-n=">"'))
t.passes("the first of two outlines is the honest one", chart(extra=f'd="{HONEST_D}"', d="M0,0 Z"))
t.passes("text-transform on a label", chart(text_extra='style="text-transform: uppercase; display: block"'))
t.passes("a closing tag inside an attribute", chart(name_label={"text": '<tspan data-n="</text>">r1</tspan>'}))
t.passes("a CSS comment that mentions transform", chart(css="/* old:\n transform: none */"))

# One amplitude.
t.fails("one ridge on its own scale", chart(ys=TALL), "'r1'", "one amplitude", only=True)
t.fails("its own scale behind a quoted >", chart(ys=TALL, extra='data-n=">"'), "'r1'", "one amplitude")
t.fails("its own scale in capitals", chart(ys=TALL).replace("<path", "<PATH").replace(" d=", " D="),
        "'r1'", "one amplitude")
t.fails("the first of two outlines is the false one", chart(extra=f'd="{path_d(zip(XS, TALL))}"'),
        "'r1'", "one amplitude")
t.fails("a falsified exponent", chart(d=HONEST_D.replace("240,116", "240,1.2e2")), "one amplitude")
t.fails("a falsified bin", chart(values=hump(13, 1)[:3] + [2] + hump(13, 1)[4:]), "'r1'", "one amplitude")
flat = "".join(f'<path data-ridge="z{s}" data-baseline="{s * 40}" data-bins="0,0" '
               f'd="M0,{s * 40} L9,{s * 40} Z"/>' for s in range(3))
t.fails("every bin zero", page(flat), "every declared bin is zero")

# Path grammar.
t.fails("a spline", chart(d=HONEST_D.replace(" L240,", " C220,140 230,134 240,")), "'r1'", "invents peaks")
t.fails("relative commands", chart(d="M200,140 l20,-18 l20,18 z"), "'r1'", "relative")
t.fails("implicit repetition", chart(d=HONEST_D.replace(" L240,", " 240,")), "'r1'", "explicit command")
t.fails("a second subpath", chart(d=HONEST_D.replace(" L240,", " M240,")), "'r1'", "one M")
t.fails("an unreadable path", chart(d="M banana"), "'r1'", "relative")
t.fails("junk in a path", chart(d="M 1;2"), "'r1'", "cannot be read")
t.fails("an empty path", chart(d=""), "'r1'", "cannot be read")
t.fails("more bins than vertices", chart(values=hump(13, 1) + [0]), "'r1'", "14 bins", "13 vertices")

# Rows.
t.fails("a baseline off the pitch",
        chart(data_baseline=148, ys=[y + 8 for y in HONEST_YS], rule={"y1": 148, "y2": 148},
              name_label={"y": 151.5}, range_label={"y": 151.5}), "'r1'", "fixed pitch", only=True)
t.fails("two ridges on one baseline", chart(data_baseline=100), "same baseline")
t.fails("a clipped end", chart(ys=bent(12, 132)), "'r1'", "off its baseline")
t.fails("a dip below the baseline", chart(ys=bent(11, 146)), "'r1'", "below its baseline")
t.fails("a rule off its row", chart(rule={"y1": 132, "y2": 132}), "'r1'", "y=132", only=True)
t.fails("a sloped rule", chart(rule={"y2": 148}), "'r1'", "not horizontal")
t.fails("a short rule", chart(rule={"x2": 300}), "'r1'", "does not span")
t.fails("no rule", chart(rule={"data-role": None}), "'r1'", "no baseline rule", only=True)
t.fails("an unbound rule", chart(more='<line data-role="baseline"/>'), "no data-ridge")
t.fails("a rule for nothing", chart(more='<line data-role="baseline" data-ridge="zz"/>'), "'zz'", "no path")
t.fails("a ridge sampled on its own x", chart(xs=XS[:5] + [304] + XS[6:]), "'r1'", "own x positions")
t.fails("bins out of order", page("".join(ridge(s, xs=XS[::-1]) for s in range(3)) + TICKS),
        "strictly increasing")
t.fails("a peak past the row two above", chart(amp=8.0), "occluded")

# Accent.
t.fails("two accents", chart(stroke="#4cc4ad", stroke_width=2.4), "2 ridges carry the accent")
t.fails("no accent", chart().replace("#0d7a6a", "#475a6b").replace('"2.4"', '"1.2"'), "0 ridges")
t.fails("an accent at plain weight", chart().replace('stroke-width="2.4"', 'stroke-width="1.2"'),
        "'r0'", "takes 2.4")

# Labels.
t.fails("a name on a neighbour's row", chart(name_label={"y": 183.5}), "name label of ridge 'r1'", "'r2'")
t.fails("a label without y", chart(name_label={"y": None}), "'r1'", "no readable y")
t.fails("another name on the label", chart(name_label={"text": "r2"}), "'r1'", "reads 'r2'")
t.fails("no range label", chart(range_label={"data-ridge": None}), "'r1'", "no range label")
t.fails("a range wider than the mass", chart(range_label={"text": "0–120 ms"}), "'r1'", "tick scale")
t.fails("a range high end first", chart(range_label={"text": "40–10 ms"}), "'r1'", "high end first")
t.fails("a range that is not two numbers", chart(range_label={"text": "fast"}), "'r1'", "low–high")
t.fails("a second name label", chart(more='<text data-ridge="r1" data-role="name" y="143.5">r1</text>'),
        "second name label")
t.fails("a label for nothing", chart(more='<text data-ridge="zz" data-role="name">zz</text>'), "'zz'")
t.fails("an unknown role", chart(more='<text data-ridge="r1" data-role="note">x</text>'), "'note'")

# Ticks.
t.fails("a tick that prints another number", chart(ticks=tick(0) + tick(1, shown=999)), "declares", "'999'")
t.fails("a tick off the bins", chart(ticks=tick(0) + tick(1, at=445)), "not a bin position")
t.fails("a tick without a value", chart(more=tick(2, data_bin=None)), "no data-bin")
t.fails("a tick with no index", chart(more=tick(2, data_tick="last")), "'last'")
t.fails("a repeated tick", chart(more=tick(1)), "second tick")
t.fails("one tick", chart(ticks=tick(0)), "1 readable bin tick")
t.fails("a bent x-axis", chart(more=tick(2, at=320, data_bin=90, shown=90)), "straight line")

# Moving or redrawing a mark.
for where in ("extra", "line_extra"):
    t.fails(f"a moved mark ({where})", chart(**{where: 'style="translate: 0 8px"'}), "'r1'", "its own")
t.fails("a moved label", chart(text_extra='data-n=">" transform="translate(0 56)"'), "label 'r1'", "its own")
t.fails("an outline replaced by CSS d", chart(extra="style=\"d: path('M0 0 Z')\""), "'r1'", "(d)")
t.fails("a rule replaced in CSS", chart(css="line { y1: 3 }"), "stylesheet", "`y1`")
t.fails("a stylesheet d", chart(css="path {\n /* x */ d: path('M0 0Z') }"), "stylesheet", "`d`")

# Budget and broken input.
for n, bins, said in ((13, 13, "13 ridges"), (2, 13, "2 ridges"), (5, 41, "41 bins"), (5, 7, "7 bins")):
    t.fails(said, chart(n=n, bins=bins, ticks=TICKS), said, "takes")
t.fails("no data-ridge", chart(data_ridge=None), "no data-ridge")
t.fails("no data-bins", chart(data_bins=None), "'r1'", "no data-bins")
t.fails("a negative bin", chart(data_bins="0,-1,0"), "'r1'", "negative")
t.fails("a bin that is not a number", chart(data_bins="0,six,0"), "'r1'", "comma list")
t.fails("no baseline", chart(data_baseline=None), "'r1'", "no data-baseline")
t.fails("two outlines for one ridge", chart(more=ridge(1)), "one ridge, one outline")
t.fails("a broken quote", chart().replace('data-baseline="140"', 'data-baseline="140'), "'r1'")
hidden = "<path data-ridge='a' data-baseline='1' data-bins=\"0,1,0 d='M0 0'/>"
t.fails("a broken quote is the only sign", page(hidden, desc="Latency."), "no complete <path>", name="f.html")
t.ignores("the same, commented out", page(f"<!-- {hidden} -->", desc="Latency."), name="f.html")
t.fails("claimed by description, nothing inside", page("", desc="A joyplot."), "only 0", name="f.html")

# Neighbours keep to their own files.
ours = [str(p) for p in sorted(cc.EXAMPLES.glob("example-ridgeline*.html"))]
for kind in ("slopegraph", "bump", "streamgraph"):
    ran = subprocess.run([sys.executable, "-I", str(HERE / f"verify-{kind}.py"), *ours],
                         capture_output=True, text=True)
    t.holds(f"verify-{kind} leaves our examples alone",
            ran.returncode == 0 and "example-ridgeline" not in ran.stdout, ran.stdout)
    t.ignores(f"the shipped {kind}", (cc.EXAMPLES / f"example-{kind}.html").read_text(encoding="utf-8"))

sys.exit(t.done())
