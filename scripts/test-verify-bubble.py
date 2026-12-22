#!/usr/bin/env python3
"""Cases for verify-bubble.py: one honest chart, spoiled one way at a time."""
from __future__ import annotations

import sys
from math import sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import Cases

# name: x, y, size. Enough honest peers that one liar cannot sway the medians.
DATA = {"Edge": (100, 1, 400), "Queue": (200, 2, 100), "Batch": (300, .5, 225), "Webhook": (400, 3, 25),
        "Cache": (250, .8, 300), "Ingest": (350, 2.4, 150), "Ledger": (450, 1.2, 60), "Stream": (150, 1.5, 900)}
X, Y, R = (lambda v: 80 + 1.76 * v), (lambda v: 420 - 95 * v), (lambda v: 1.4 * sqrt(v))
AXES = [("x", 0), ("x", 500), ("y", 0), ("y", 4)]


def circle(name, x, y, size, extra="", **drawn) -> str:
    """`drawn` replaces attributes; None removes one."""
    attrs = {"data-name": name, "data-x": x, "data-y": y, "data-size": size,
             "cx": round(X(x), 1), "cy": round(Y(y), 1), "r": round(R(size), 1), "stroke": "#475a6b"}
    attrs.update({k.replace("_", "-"): v for k, v in drawn.items()})
    return f"<circle {extra} {' '.join(f'{k}={chr(34)}{v}{chr(34)}' for k, v in attrs.items() if v is not None)}/>\n"


def tick(axis, value, shown=None, bind=None, at=None, extra="") -> str:
    at = (X(value) if axis == "x" else Y(value) + 4) if at is None else at
    where = f'x="{at}" y="440"' if axis == "x" else f'x="72" y="{at}"'
    bind = f'data-value="{value}"' if bind is None else bind
    return f'<text data-tick="{axis}" {bind} {where} {extra}>{value if shown is None else shown}</text>\n'


def tag(name, x, y, text=None, extra="") -> str:
    return f'<text data-name="{name}" {extra} x="{x}" y="{y}">{name.upper() if text is None else text}</text>\n'


TICKS = "".join(tick(*a) for a in AXES)


def page(body: str, css: str = "", desc: str = "Bubble chart.") -> str:
    return f"<!DOCTYPE html><style>{css}</style><svg><title>t</title><desc>{desc}</desc>\n{body}</svg>"


def chart(change=None, more="", ticks=TICKS, extra="", before="", after="", css="", data=None, **drawn) -> str:
    """The honest chart; `drawn` and `extra` apply to the bubble named by `change`."""
    data = data or DATA
    change = change or "Stream"
    rows = sorted(data.items(), key=lambda kv: -kv[1][2])
    marks = "".join(circle(n, *v, **(dict(drawn, extra=extra) if n == change else {})) for n, v in rows)
    return page(before + marks + after + more + ticks, css)


t = Cases("verify-bubble")
t.shipped()
t.command()
t.movers(chart, "bubble 'Stream'")

# Honest charts.
t.passes("an honest chart", chart())
t.passes("one accent", chart(stroke="#0d7a6a"))
t.passes("single quotes", chart().replace('"', "'"))
t.passes("a y axis that grows downward",
         page("".join(circle(n, *v, cy=40 + 95 * v[1]) for n, v in sorted(DATA.items(), key=lambda kv: -kv[1][2]))
              + tick("x", 0) + tick("x", 500) + tick("y", 0, at=44) + tick("y", 4, at=424)))
t.passes("a false bubble in a comment", chart(more=f"<!-- {circle('Ghost', 1, 1, 1, cx=900)} -->"))
t.passes("a circle that is only decoration", chart(more='<circle cx="1" cy="1" r="3"/>'))
t.passes("a bracket inside an attribute", chart(extra='data-note=">"'))
t.passes("the first of two radii is the honest one", chart(extra='r="42"', r=90))

# Position.
t.fails("a nudge in x", chart(cx=X(150) + 8), "'Stream'", "x=150", "peers", only=True)
t.fails("a nudge in y", chart(cy=Y(1.5) - 6), "'Stream'", "y=1.5", "peers")
t.fails("a nudge behind a bracket", chart(cx=X(150) + 8, extra='data-note=">"'), "'Stream'", "peers", only=True)
t.fails("a nudge in capitals", chart(cx=X(150) + 8).replace("<circle", "<CIRCLE").replace(" cx=", " CX="), "'Stream'")
t.fails("one shared x value", chart(data={n: (100, *v[1:]) for n, v in DATA.items()}), "x axis", "no usable scale")
t.fails("every bubble in one column",
        page("".join(circle(n, *v, cx=500) for n, v in DATA.items()) + TICKS), "x axis", "no usable scale")
t.fails("no peer can confirm the position",
        chart("Lone", cx=700, data={"A": (100, 1, 400), "B": (100, 2, 100), "C": (100, .5, 225), "Lone": (300, 3, 25)}),
        "'Lone'", "no other bubble")

# Area.
t.fails("radius in proportion instead of area",
        page("".join(circle(n, *v, r=v[2] / 22) for n, v in DATA.items()) + TICKS), "area scale")
t.fails("one bubble too large", chart(r=R(900) + 6), "'Stream'", "area scale")
t.fails("the first of two radii is the false one", chart(extra=f'r="{R(900) + 6}"'), "'Stream'", "area scale")
t.fails("size zero", chart(more=circle("Void", 250, 2.5, 0)), "'Void'", "positive")
t.fails("radius zero", chart(more=circle("Flat", 250, 2.5, 300, r=0)), "'Flat'", "positive")

# Accent and painting order.
for ink in ("#0d7a6a", "#4cc4ad", "rgba(13,122,106,0.9)"):
    t.fails(f"a second accent {ink}", chart(stroke="#0d7a6a", more=circle("Rogue", 480, 3.5, 20, stroke=ink)),
            "'Rogue'", "second accent")
big, small = circle("Big", 100, 1, 400), circle("Small", 110, 1.1, 100)
rest = "".join(circle(n, *DATA[n]) for n in ("Batch", "Webhook", "Ledger")) + TICKS
t.passes("the larger bubble is painted first", page(big + small + rest))
t.fails("the larger bubble covers the smaller", page(small + big + rest), "'Small'", "'Big'")
t.passes("equal bubbles overlap in any order", page(circle("P", 200, 2, 100) + circle("Q", 205, 2.05, 100) + rest))

# Labels.
near = (X(100), Y(1) - 34)
t.passes("a label in capitals", chart(more=tag("Edge", *near)))
t.passes("a closing tag inside an attribute", chart(more=tag("Edge", *near, '<tspan data-n="</text>">EDGE</tspan>')))
t.fails("a label for nothing", chart(more=tag("Phantom", *near)), "'Phantom'", "no such bubble")
t.fails("a label with another name on it", chart(more=tag("Edge", *near, "QUEUE")), "'Edge'", "'QUEUE'")
t.fails("a label at another bubble", chart(more=tag("Edge", X(200), Y(2) - 4)), "'Edge'", "'Queue'")
t.fails("two labels", chart(more=tag("Edge", *near) + tag("Edge", *near)), "'Edge'", "two labels")
t.fails("a label without a position", chart(more=tag("Edge", "", "")), "'Edge'", "no readable position")
t.fails("a moved label", chart(more=tag("Edge", *near, extra='transform="translate(4)"')), "label 'EDGE'", "its own")

# Ticks.
first = "".join(tick(*a) for a in AXES if a != ("x", 500))
t.fails("a tick that prints another number", chart(ticks=first + tick("x", 500, shown=400)), "declares 500", "'400'")
t.fails("a tick with two numbers", chart(ticks=first + tick("x", 500, shown="500 (512,000)")), "declares 500")
t.fails("a tick off the scale", chart(ticks=first + tick("x", 500, at=760)), "x tick 500", "at 760")
t.fails("a tick without a value", chart(ticks=first + tick("x", 500, bind="")), "no readable data-value")
t.fails("a tick on no axis", chart(more=tick("z", 1)), "'z'")
t.fails("one tick on an axis", chart(ticks=first), "x axis", "1 bound tick")
t.fails("a moved tick", chart(ticks=first + tick("x", 500, extra='style="translate: 9px"')), "label '500'", "its own")

# Broken input is a finding, not silence.
t.fails("no name", chart(data_name=None), "no data-name")
t.fails("no centre", chart(cx=None), "'Stream'", "missing cx")
t.fails("a NaN centre", chart(cx="NaN"), "'Stream'", "finite")
t.fails("an unquoted value", chart(more='<circle data-size=broken cx="1" cy="1" r="1"/>'), "no data-name")
t.fails("too few bubbles", chart(data={n: DATA[n] for n in ("Edge", "Queue", "Batch")}), "only 3")
t.fails("an unclosed quote", '<svg><circle data-size="9 cx="1" cy="1" r="1"/></svg>', "only 0", name="figure.html")

# Whose file is it?
t.ignores("a slopegraph", '<svg><desc>Slopegraph.</desc><line data-series="a"/></svg>')
t.ignores("a commented-out bubble", f"<svg><!-- {big} --></svg>")
t.fails("a bubble chart by description only", page("", desc="Bubble plot of cost."), "only 0", name="cost.html")

sys.exit(t.done())
