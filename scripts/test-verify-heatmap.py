#!/usr/bin/env python3
"""Cases for verify-heatmap.py: one honest grid, spoiled one way at a time."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import HERE, Cases

ROWS, COLS = ("auth", "billing"), ("S1", "S2", "S3")
# (row, col): value, opacity. One value repeats; (billing, S3) is focal.
CELLS = {("auth", "S1"): (4, "0.29"), ("auth", "S2"): (5, "0.36"), ("auth", "S3"): (9, "0.65"),
         ("billing", "S1"): (1, "0.07"), ("billing", "S2"): (5, "0.36"), ("billing", "S3"): (47, "0.85")}
FOCAL = ("billing", "S3")


def rect(key, value=None, fill=None, x=None, extra="", row=None, col=None) -> str:
    old, opacity = CELLS[key]
    r, c = ROWS.index(key[0]), COLS.index(key[1])
    ink = "13,122,106" if key == FOCAL else "27,39,51"
    focal = 'data-focal="true"' if key == FOCAL else ""
    return (f'<rect {extra} data-row="{row or key[0]}" data-col="{col or key[1]}" '
            f'data-value="{old if value is None else value}" {focal} x="{160 + 120 * c if x is None else x}" '
            f'y="{64 + 60 * r}" width="116" height="56" fill="{fill or f"rgba({ink},{opacity})"}"/>\n')


def chart(change=None, drop=(), rows=ROWS, cols=COLS, paper="#f7f5f0", ink="#111111", more="",
          extra="", before="", after="", css="") -> str:
    """`change` maps a cell to rect() arguments; `extra` goes on (auth, S1)."""
    change = dict(change or {})
    change[("auth", "S1")] = {"extra": extra, **change.get(("auth", "S1"), {})}
    axes = "".join(f'<text data-row-label="{n}" x="148" y="96">{n}</text>\n' for n in rows)
    axes += "".join(f'<text data-col="{n}" x="218" y="52">{n}</text>\n' for n in cols)
    cells = "".join(rect(k, **change.get(k, {})) for k in CELLS if k not in drop)
    return (f"<!DOCTYPE html><style>{css}</style><svg><title>t</title><desc>Heatmap.</desc>\n"
            f'<rect width="100%" height="100%" fill="{paper}"/>\n{axes}{before}{cells}{after}'
            f'<text x="458" y="149" fill="{ink}">47%</text>\n{more}</svg>')


def one(key=("auth", "S1"), **change) -> str:
    return chart(change={key: change})


t = Cases("verify-heatmap")
t.shipped()
t.movers(chart, "cell (auth, S1)")
t.passes("an honest grid", chart())
t.ignores("another type's example", chart().replace("Heatmap.", "Bars."), name="example-bar.html")

# The grid.
t.fails("a missing cell", chart(drop=[("auth", "S2")]), "expected 6 cells", "found 5")
t.fails("a cell drawn twice", one(("auth", "S2"), col="S1"), "duplicate cell (auth, S1)")
t.fails("an undeclared row", one(row="search"), "undeclared row 'search'")
t.fails("an undeclared column", one(col="S9"), "undeclared column 'S9'")
t.fails("no axis labels", chart(rows=(), cols=()), "missing declared row/column")
t.fails("a row declared twice", chart(rows=(*ROWS, "auth")), "duplicate axis declarations")
t.fails("no cells", chart().replace("data-row=", "data-was="), "no parseable heatmap cells")
for value in ("nan", "inf", "-1", "1e400", "many"):
    t.fails(f"value {value}", one(value=value), "expected 6 cells")
for factor in (250_000_000, 10_000_000_000):
    t.passes(f"counts times {factor}",
             re.sub(r'data-value="(\d+)"', lambda m: f'data-value="{int(m[1]) * factor}"', chart()))

# The ramp and the focal cell.
t.fails("two focal cells", one(extra='data-focal="true"'), "at most 1")
t.fails("a second accent fill", one(fill="rgba(13,122,106,0.29)"), "at most 1")
t.fails("higher value, lighter shade", one(("auth", "S3"), fill="rgba(27,39,51,0.10)"), "never falls")
t.fails("one value, two shades", one(("auth", "S2"), fill="rgba(27,39,51,0.55)"), "inconsistent opacities")
t.fails("a fill without opacity", one(fill="#f0eeec"), "no parseable rgba fill")

# Text on the focal cell.
t.fails("pale text on the accent", chart(ink="#f7f5f0"), "below WCAG AA")
t.passes("nearly opaque ink", chart(ink="rgba(17,17,17,0.98)"))
t.fails("faint ink", chart(ink="rgba(17,17,17,0.2)"), "below WCAG AA")
# The canvas decides: ink that passes over light paper fails over dark.
t.fails("dark ink over dark paper", chart(paper="#1b2733"), "below WCAG AA")
pixels = lambda source: re.sub(r'\b(x|y|width|height)="(\d+)"', r'\1="\2px"', source)
t.passes("lengths in px", pixels(chart()))
t.fails("pale text, lengths in px", pixels(chart(ink="#ffffff")), "below WCAG AA")
t.fails("pale text, exponent lengths",
        re.sub(r'\b(x|y|width|height)="(\d+)"', lambda m: f'{m[1]}="{float(m[2]):.4e}px"', chart(ink="#ffffff")),
        "below WCAG AA")
for length in ("520%", "unknown", "nan", "1e400px"):
    t.fails(f"focal x {length}", one(FOCAL, x=length), "focal-text contrast measurement")


# The command line: with nothing named, the shipped examples are checked.
def status(*args: str) -> int:
    script = str(HERE / "verify-heatmap.py")
    return subprocess.run([sys.executable, "-I", script, *args], capture_output=True).returncode


t.holds("no arguments checks the examples", status() == 0)
t.holds("--all exits 0", status("--all") == 0)
t.holds("findings exit 1", status(str(cc.EXAMPLES / "index.html")) == 1)
t.holds("a missing file exits 2", status(str(cc.EXAMPLES / "absent.html")) == 2)

sys.exit(t.done())
