#!/usr/bin/env python3
"""Cases for verify-beeswarm.py: one honest swarm, spoiled one way at a time."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import HERE, Cases

INK, MID = "rgba(27,39,51,0.55)", 230
ACCENT = {"fill": "rgba(13,122,106,0.55)", "stroke": "#0d7a6a"}


def X(value) -> float:
    return 80 + 2 * value


def dot(value, row=0, extra="", **drawn) -> str:
    """One dot, `row` dodge pitches off the midline. `drawn` replaces attributes; None removes one."""
    attrs = {"data-value": value, "cx": X(value), "cy": MID + 10 * row, "r": 4, "fill": INK, "stroke": "#475a6b"}
    attrs.update({k.replace("_", "-"): v for k, v in drawn.items()})
    return f"<circle {extra} {' '.join(f'{k}={chr(34)}{v}{chr(34)}' for k, v in attrs.items() if v is not None)}/>\n"


def swarm(n=24, depth=1) -> str:
    """n honest dots at 10, 20, ...; `depth` of them share each value."""
    return "".join(dot(10 * (i // depth + 1), (i % depth + 1) // 2 * (1 if i % 2 else -1)) for i in range(n))


def tick(value, at=None, shown=None, bind=None, axis="x", extra="") -> str:
    bind = f'data-value="{value}"' if bind is None else bind
    return (f'<text data-tick="{axis}" {bind} x="{X(value) if at is None else at}" y="440" {extra}>'
            f"{value if shown is None else shown}</text>\n")


def label(name, x, text=None, extra="") -> str:
    return f'<text data-name="{name}" {extra} x="{x}" y="150">{name.upper() if text is None else text}</text>\n'


TICKS = "".join(map(tick, (0, 100, 200, 400)))


def page(body, css="", desc="Beeswarm.") -> str:
    return f"<!DOCTYPE html><style>{css}</style><svg><title>t</title><desc>{desc}</desc>\n{body}</svg>"


def chart(more="", ticks=TICKS, extra="", before="", after="", css="", n=23, **drawn) -> str:
    """n anonymous dots and one more at 300, to which `extra` and `drawn` apply."""
    return page(before + swarm(n) + dot(300, extra=extra, **drawn) + after + more + ticks, css)


t = Cases("verify-beeswarm")
t.shipped()
t.command()
t.movers(chart, "the dot for value 300")

# Honest charts.
t.passes("an honest swarm", chart())
t.passes("one accent", chart(**ACCENT))
t.passes("single quotes", chart().replace('"', "'"))
t.passes("a false dot in a comment", chart(more=f"<!-- {dot(100, cx=900)} -->"))
t.passes("a circle that is only decoration", chart(more='<circle cx="1" cy="1" r="3"/>'))
t.passes("dots sharing a value dodge", chart(more=dot(300, 1)))
t.passes("negative and zero values", chart(more=dot(0, 2) + dot(-50)))
t.passes("exactly 20 dots", page(swarm(20) + TICKS))
t.passes("exactly 300 dots", page(swarm(300, 5) + TICKS))
t.passes("a fully stacked swarm", page(swarm(24, 3) + TICKS))
apart = "".join(dot(i * 10, cy=150 + i * 10) for i in range(24))
t.passes("dots spread down the page", page(apart + TICKS))
t.passes("a value axis that runs right to left",
         page("".join(dot(i * 10, cx=1000 - X(i * 10)) for i in range(24))
              + "".join(tick(v, at=1000 - X(v)) for v in (0, 100, 400))))

# Position.
t.fails("a nudge along the axis", chart(cx=X(300) + 8), "value 300", "peers", only=True)
t.fails("one value at two places", chart(more=dot(300, 1, cx=X(300) + 6)), "value 300", "two dots")
t.fails("one shared position",
        page("".join(dot(i * 10, cx=500, cy=150 + i * 10) for i in range(24))
             + "".join(tick(v, at=500) for v in (0, 100))), "no usable scale")
t.fails("one value only", page("".join(dot(100, row) for row in (0, 1, -1, 2)) + TICKS), "1 distinct value")

# The marks.
t.fails("overprint", chart(more=dot(300, cy=MID + 5)), "overlap")
t.fails("a bigger accent dot", chart(**ACCENT, r=6), "value 300", "shared r=4")
t.fails("a second fill", chart(fill="rgba(27,39,51,0.30)"), "value 300", "swarm uses")
t.fails("no fill", chart(fill=None), "value 300", "no fill")
for ink in ("#0d7a6a", "#4cc4ad", "rgba(76,196,173,1)"):
    t.fails(f"a second accent {ink}", chart(**ACCENT, more=dot(320, stroke=ink)), "value 320", "second accent")

# Labels.
t.passes("a label in capitals", chart(data_name="req-a", more=label("req-a", X(300))))
t.passes("a closing tag inside an attribute",
         chart(data_name="req-a", more=label("req-a", X(300), '<tspan data-n="</text>">req-a</tspan>')))
t.fails("a label for nothing", chart(more=label("ghost", 100)), "'ghost'", "no circle")
t.fails("a label with another name on it", chart(data_name="a", more=label("a", X(300), "b")), "'a'", "reads")
t.fails("two labels", chart(data_name="a", more=label("a", X(300)) * 2), "'a'", "second label")
t.fails("a label without x", chart(data_name="a", more=label("a", "")), "'a'", "no readable x")
t.fails("a named dot without a label", chart(data_name="a"), "'a'", "no label")
t.fails("labels swapped between outliers",
        chart(data_name="a", more=dot(400, data_name="b") + label("a", X(400)) + label("b", X(300))),
        "'a'", "nearer 'b'")
t.fails("two dots with one name", chart(data_name="a", more=dot(400, data_name="a") + label("a", X(300))),
        "second dot", "'a'", only=True)
t.fails("an empty name", chart(data_name=""), "empty data-name", only=True)
seven = "".join(dot(320 + 10 * i, data_name=f"d{i}") + label(f"d{i}", X(320 + 10 * i)) for i in range(7))
t.fails("seven named dots", chart(more=seven), "7 dots carry data-name")

# Ticks.
two = tick(0) + tick(100)
t.fails("a tick that prints another number", chart(ticks=two + tick(400, shown=300)), "declares 400", "'300'")
t.fails("a tick with two numbers", chart(ticks=two + tick(400, shown="400 of 512,000")), "declares 400")
t.fails("a tick off the scale", chart(ticks=two + tick(400, at=760)), "tick 400", "at 760")
t.fails("a tick without a value", chart(ticks=two + tick(400, bind="")), "no readable data-value")
t.fails("a tick without a position", chart(ticks=two + tick(400, at="")), "no readable x")
t.fails("a tick on the swarm axis", chart(more=tick(100, axis="y")), "'y'")
t.fails("one tick", chart(ticks=tick(0)), "1 bound tick")
t.fails("a moved tick", chart(ticks=two + tick(400, extra='style="translate: 60px"')), "tick '400'", "its own")
t.fails("a moved label", chart(data_name="a", more=label("a", X(300), extra='transform="translate(40)"')),
        "label 'A'", "its own")
t.fails("geometry replaced in CSS", chart(css="circle { cx: 9px }"), "stylesheet", "`cx`")

# Budget and broken input.
t.fails("19 dots", page(swarm(19) + TICKS), "19 dots", "20 to 300")
t.fails("301 dots", page(swarm(301, 5) + TICKS), "301 dots", "20 to 300")
t.fails("no centre", chart(cx=None), "'300'", "missing cx")
t.fails("a NaN centre", chart(cx="NaN"), "'300'", "finite")
t.fails("radius zero", chart(r=0), "r=0", "no area")
t.fails("an unclosed quote", chart() + '<circle data-value="9 cx="1', "cannot be parsed", only=True)
t.fails("three dots", page(dot(100) + dot(200, 1) + dot(300, -1) + TICKS), "only 3")

# Whose file is it?
t.fails("claimed by name, nothing inside", "<svg></svg>", "only 0")
t.fails("claimed by description", page("", desc="A beeswarm of requests."), "only 0", name="figure.html")
t.ignores("data-value on text alone, as a bubble chart writes it",
          page('<circle cx="1" cy="1" r="4" data-size="9"/>' + tick(100), desc="Bubble chart."))
for kind in ("scatter", "slopegraph"):
    t.ignores(f"the shipped {kind}", (cc.EXAMPLES / f"example-{kind}.html").read_text(encoding="utf-8"))
ours = [str(p) for p in sorted(cc.EXAMPLES.glob("example-beeswarm*.html"))]
for kind in ("slopegraph", "bump", "bubble"):
    ran = subprocess.run([sys.executable, "-I", str(HERE / f"verify-{kind}.py"), *ours],
                         capture_output=True, text=True)
    t.holds(f"verify-{kind} leaves our examples alone",
            ran.returncode == 0 and "found to check" in ran.stdout, ran.stdout)

sys.exit(t.done())
