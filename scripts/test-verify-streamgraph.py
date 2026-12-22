#!/usr/bin/env python3
"""Cases for verify-streamgraph.py: one honest stream, spoiled one way at a time."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import Cases

PX, MIDLINE = 1.25, 230
XS = [80 + 80 * i for i in range(6)]
# Bottom of the stack first. No digits in names: a legend entry prints one number.
ROWS = {"Docs": [8, 9, 7, 6, 0, 0], "Unit": [58, 60, 62, 61, 64, 66], "Suite": [12, 15, 19, 26, 34, 45]}


def stacked(rows, order=None, shift=(0,) * 6) -> dict:
    """name -> (top ys, bottom ys). `order[i]` restacks period i; `shift` moves whole periods."""
    edges = {name: ([], []) for name in rows}
    for i in range(6):
        y = MIDLINE + sum(v[i] for v in rows.values()) * PX / 2 + shift[i]
        for name in (order or {}).get(i, list(rows)):
            edges[name][1].append(y)
            y -= rows[name][i] * PX
            edges[name][0].append(y)
    return edges


def curve(points) -> str:
    out = []
    for i, (p1, p2) in enumerate(zip(points, points[1:])):
        p0, p3 = points[max(i - 1, 0)], points[min(i + 2, len(points) - 1)]
        c1 = [p1[k] + (p2[k] - p0[k]) / 6 for k in (0, 1)]
        c2 = [p2[k] - (p3[k] - p1[k]) / 6 for k in (0, 1)]
        out.append(f"C {c1[0]:.1f} {c1[1]:.1f}, {c2[0]:.1f} {c2[1]:.1f}, {p2[0]:g} {p2[1]:.1f}")
    return " ".join(out)


def path_d(top, bottom, xs=XS) -> str:
    over, under = list(zip(xs, top)), list(zip(xs, bottom))[::-1]
    return (f"M {over[0][0]} {over[0][1]:.1f} {curve(over)} "
            f"L {under[0][0]} {under[0][1]:.1f} {curve(under)} Z")


def layer(name, values, d, extra="") -> str:
    given = ",".join(map(str, values))
    return f'<path {extra} data-layer="{name}" data-values="{given}" d="{d}" fill="#1b2733"/>\n'


def entry(name, total=None, text=None, extra="") -> str:
    total = sum(ROWS[name]) if total is None else total
    text = f"{name} · {total} min" if text is None else text
    return f'<text {extra} data-layer="{name}" data-total="{total}" x="40" y="496">{text}</text>\n'


def caption(i, x=None, text=None, period=None, extra="") -> str:
    period = f"W0{i + 1}" if period is None else period
    x = 80 + 80 * i if x is None else x
    return (f'<text {extra} data-period="{period}" data-index="{i}" x="{x}" y="440">'
            f"{period if text is None else text}</text>\n")


def page(body, css="", desc="Streamgraph.") -> str:
    return f"<!DOCTYPE html><style>{css}</style><svg><title>t</title><desc>{desc}</desc>\n{body}</svg>"


def chart(rows=ROWS, edges=None, xs=XS, extra="", before="", after="", more="", css="", d=None) -> str:
    """The honest chart. `extra` and `d` apply to the Docs layer; `xs` to the Unit layer."""
    edges = edges or stacked(rows)
    paths = "".join(
        layer(name, v, d if d and name == "Docs" else path_d(*edges[name], xs=xs if name == "Unit" else XS),
              extra if name == "Docs" else "")
        for name, v in rows.items())
    words = "".join(caption(i) for i in range(6))
    words += "".join(entry(name, sum(v)) for name, v in rows.items())
    return page(before + paths + after + words + more, css)


HONEST = chart()
DOCS_D = path_d(*stacked(ROWS)["Docs"])


def swap(old, new, source=HONEST) -> str:
    assert old in source, old
    return source.replace(old, new, 1)


def values(given, source=HONEST) -> str:
    return swap('data-values="8,9,7,6,0,0"', f'data-values="{given}"', source)


t = Cases("verify-streamgraph")
t.shipped()
t.command()
t.movers(chart, "layer 'Docs'")

# Honest charts.
t.passes("an honest stream", HONEST)
t.passes("a period where the whole stream pinches to nothing",
         chart({"Docs": [8, 6, 0, 5, 8, 9], "Unit": [30, 20, 0, 24, 30, 33]}))
t.passes("single quotes", HONEST.replace('"', "'"))
t.passes("a rotated axis title that is not bound",
         chart(more='<text transform="rotate(-90)" x="24" y="230">MINUTES</text>'))
t.passes("a path that is only scenery", chart(more='<path d="M 0 0 L 4 4 Z"/>'))
t.passes("a commented-out layer", chart(more=f"<!-- {layer('Ghost', [1], 'M 0 0 Z')} -->"))
t.passes("a note beside name and total", swap("Docs · 30 min", "Docs · 30 min · paused"))
t.passes("a quoted > before the bindings", chart(extra='data-n=">"'))
t.passes("the first of two paths is the honest one", swap(' fill="#1b2733"', ' d="M 0 0 Z"'))
t.passes("a transform inside a CSS comment", chart(css="path {\n /*\n transform: scale(2);\n */\n}"))
t.passes("text-transform on a caption",
         swap("<text  data-period", '<text style="text-transform: uppercase" data-period'))

# One scale.
tall = swap(">Docs · 30 min<", ">Docs · 35 min<", swap('total="30"', 'total="35"', values("8,9,12,6,0,0")))
t.fails("a value the thickness contradicts", tall, "'Docs'", "period 2", "value 12", only=True)
t.fails("the same in single quotes", tall.replace('"', "'"), "'Docs'", "period 2")
pinch = swap(">Docs · 30 min<", ">Docs · 34 min<", swap('total="30"', 'total="34"', values("8,9,7,6,4,0")))
t.fails("a pinch declared as nonzero", pinch, "'Docs'", "period 4", "value 4", only=True)
t.fails("the first of two value lists is false",
        swap('data-values="8,9,7', 'data-values="0,0,6,7,9,8" data-values="8,9,7'), "'Docs'", "period", only=True)
flat = "".join(layer(n, [0, 0, 0], path_d([1] * 3, [1] * 3, XS[:3])) for n in "AB")
t.fails("every value zero", page(flat), "every declared value is zero")

# Tiling, midline, curves, columns.
lifted = stacked(ROWS)
lifted["Suite"] = tuple([y - 6 for y in edge] for edge in lifted["Suite"])
t.fails("a band floated off its neighbour", chart(edges=lifted), "'Suite'", "6.0 px above layer 'Unit'")
t.fails("two bands swapped in one period", chart(edges=stacked(ROWS, order={3: ["Docs", "Suite", "Unit"]})),
        "must tile")
totals = [sum(v[i] for v in ROWS.values()) for i in range(6)]
pinned = [420 - (MIDLINE + total * PX / 2) for total in totals]
t.fails("a baseline pinned to the bottom", chart(edges=stacked(ROWS, shift=pinned)), "not symmetric", only=True)
control = DOCS_D.split("C ")[1].split(",")[0]
x, y = control.split()
t.fails("a bulged curve", chart(d=swap(control, f"{x} {float(y) - 8}", DOCS_D)),
        "'Docs'", "top edge bends", only=True)
t.fails("a band on its own columns", chart(xs=[v + 12 for v in XS]), "'Unit'", "one set of period columns")

# Path grammar.
line = "M 80 100 L 160 100 L 240 100 L 240 120 Z"
t.fails("a relative command", chart(d=swap("M ", "m ", DOCS_D)), "'Docs'", "command 'm'")
t.fails("an H command", chart(d="M 80 100 H 160 L 240 100 Z"), "'Docs'", "command 'H'")
t.fails("straight tops", chart(d=line), "'Docs'", "one L")
t.fails("two subpaths", chart(d="M 80 100 L 160 100 Z M 80 120 L 160 120 Z"), "'Docs'", "one M")
t.fails("two periods", chart(d=path_d([1, 1], [2, 2], XS[:2])), "'Docs'", "at least three")
t.fails("a short command", chart(d="M 80 100 C 1 2 Z"), "'Docs'", "count of numbers")
t.fails("the first of two paths is false", swap(' d="', ' d="M 0 0 Z" d="'), "'Docs'", "one L")
t.fails("an unquoted path, read as a browser reads it",
        chart(more="<path data-layer=bare data-values=1,2 d=M08Z/>"), "'bare'", "outside absolute")
right = path_d(*stacked(ROWS)["Docs"], xs=XS[::-1])
t.fails("a top edge drawn right to left", chart(d=right), "'Docs'", "left to right")

# Legend.
t.fails("a printed total that differs", swap("Docs · 30 min", "Docs · 28 min"), "'Docs'", "declares 30", only=True)
t.fails("the same behind a quoted >",
        swap('data-layer="Docs" data-total', 'data-n=">" data-layer="Docs" data-total',
             swap("Docs · 30 min", "Docs · 28 min")), "'Docs'", "declares 30", only=True)
t.fails("a total that is not the sum", swap("Docs · 30", "Docs · 34", swap('total="30"', 'total="34"')),
        "'Docs'", "sum to 30")
t.fails("the first of two totals is false", swap('total="30"', 'total="34" data-total="30"'), "sum to 30")
t.fails("no readable total", swap('total="30"', 'total=""'), "'Docs'", "no readable data-total")
t.fails("no entry", swap(entry("Docs"), ""), "'Docs'", "no legend entry", only=True)
t.fails("an entry for nothing", chart(more=entry("Unit").replace("Unit", "Ghost")), "'Ghost'", "no path")
t.fails("a second entry", chart(more=entry("Docs")), "second legend entry", "'Docs'")
t.fails("a digit in a name", chart({"Docs": ROWS["Docs"], "Unit": ROWS["Unit"], "E2E": ROWS["Suite"]}),
        "'E2E'", "one number")
t.fails("another band's name", swap("Docs · 30", "Unit · 30"), "'Docs'", "does not name", only=True)
t.fails("two band names", swap("Docs · 30", "Docs and Unit · 30"), "'Docs'", "also prints 'Unit'", only=True)
t.passes("a name inside a longer name", chart({"Unit": ROWS["Docs"], "Unit tests": ROWS["Unit"]}))

# Captions.
third = caption(2)
t.fails("a missing caption", swap(third, ""), "no caption for period 2")
t.fails("a second caption", chart(more=caption(1)), "second caption for period 1")
t.fails("a caption off its column", swap(third, caption(2, x=320.5)), "period 2", "x=320.5", "x=240", only=True)
t.fails("a caption with other text", swap(third, caption(2, text="W04")), "reads 'W04'", "'W03'")
t.fails("a caption for no column", chart(more=caption(8)), "data-index='8'", "not a column")
t.fails("half a binding", swap(' data-period="W01"', ""), "both data-index")

# Moving or redrawing a mark.
t.fails("a moved caption", swap(third, caption(2, extra='data-n=">" transform="translate(0 40)"')),
        "label 'W03'", "its own")
t.fails("a moved legend entry", swap(entry("Docs"), entry("Docs", extra='style="/* x */translate: 0 4px"')),
        "label 'Docs", "its own")
t.fails("a path replaced by CSS d", chart(extra="style=\"d: path('M0 0 Z')\""), "'Docs'", "(d)")
t.fails("a stylesheet d", chart(css="path { d: path('M0 0Z') }"), "stylesheet", "`d`")

# Broken input and scope.
t.fails("no values", swap(' data-values="8,9,7,6,0,0"', ""), "'Docs'", "missing data-values")
for bad in ("8,nine,7,6,0,0", "8,nan,7,6,0,0"):
    t.fails(f"values {bad}", values(bad), "'Docs'", "finite")
t.fails("a negative value", values("8,-9,7,6,0,0"), "'Docs'", "negative")
t.fails("fewer values than vertices", values("8,9,7,6,0"), "'Docs'", "5 values", "6 period")
t.fails("two paths for one layer", chart(more=layer("Docs", ROWS["Docs"], DOCS_D)), "second path", "'Docs'")
t.fails("one layer", chart({"Docs": ROWS["Docs"]}), "only 1")
t.fails("claimed by name", page('<path d="M 0 0 Z"/>', desc="A figure."), "only 0")
t.fails("claimed by a late description", page("", css="/*" + "x" * 4200 + "*/", desc="A stream graph."),
        "only 0", name="f.html")
t.fails("a broken quote is the only sign",
        page('<path data-note="x data-layer="Docs" d="M 0 0 Z"/>', desc="A figure."), "only 0", name="f.html")
t.ignores("a commented-out layer alone", page('<!-- <path data-layer="g"/> -->', desc="A figure."))
for kind in ("line", "slopegraph", "sankey", "treemap"):
    t.ignores(f"the shipped {kind}", (cc.EXAMPLES / f"example-{kind}.html").read_text(encoding="utf-8"),
              name=f"example-{kind}.html")

sys.exit(t.done())
