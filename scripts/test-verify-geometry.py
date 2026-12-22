#!/usr/bin/env python3
"""Cases for verify-geometry.py: covered label plates and badly routed connectors."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import HERE, Cases


def svg(*marks: str) -> str:
    return f'<!DOCTYPE html><html><body><svg viewBox="0 0 400 200">{"".join(marks)}</svg></body></html>'


def rect(x, y, width, height, extra: str = "") -> str:
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" {extra}/>'


def arrow(d: str, extra: str = "") -> str:
    return f'<path d="{d}" fill="none" stroke="#475a6b" marker-end="url(#arrow)" {extra}/>'


def moved(shift: str, *marks: str) -> str:
    return f'<g transform="translate({shift})">{"".join(marks)}</g>'


NODE = rect(100, 60, 160, 64, 'rx="6" fill="#fff" stroke="#1b2733"')
SHORT_NODE = rect(100, 60, 160, 40, 'fill="#fff" stroke="#1b2733"')
BADGE = rect(108, 68, 32, 12)
CLIPPED = ("label plate", "painted before node")
RIDES, STACKS = ("runs along the", "border of node"), ("runs on top of",)


def plate(x, y=80, width=48, height=12, extra: str = "") -> str:
    return rect(x, y, width, height, extra)


# case -> the drawing. All of these are right.
HONEST = {
    "a plate over a node painted before it": svg(NODE, plate(240)),
    "a badge inside its own node": svg(BADGE, NODE),
    "a zone eyebrow on the zone painted first": svg(rect(80, 40, 240, 120), plate(160, 34, 60)),
    "a plate clear of every node": svg(plate(10, 10), NODE),
    "a plate abutting a node edge": svg(plate(52), NODE),
    "a 128px plate over an earlier node": svg(NODE, plate(180, width=128)),
    "a 16px header bar is no plate": svg(plate(80, width=188, height=16), NODE),
    "panels translated clear of each other": svg(plate(50, width=80), moved("300 0", rect(100, 70, 100, 60))),
    "an earlier node under a translated plate": svg(rect(100, 70, 100, 60), moved("-200 0", plate(350, width=80))),
    "a badge translated with its node": svg(moved("300 0", BADGE, NODE)),
    "leaving the side of a node": svg(arrow("M 260,84 H 332 Q 340,84 340,76 V 20"), NODE),
    "a diagonal without a marker": svg('<line x1="10" y1="10" x2="60" y2="40" stroke="#000"/>'),
    "a radial loop spoke": svg(arrow("M 10 10 L 60 40", 'class="spoke"')),
    "a chain joined head to tail": svg(arrow("M 60,60 C 60,0 180,0 180,60"), arrow("M 180,60 C 180,0 300,0 300,60"), NODE),
    "the same panel twice, side by side": svg(*(moved(f"{x} 0", arrow("M 260,84 H 300"), NODE) for x in (0, 400))),
    "an axis along an unstroked fill": svg(rect(100, 60, 160, 64, 'fill="#eee"'), arrow("M 100,40 V 200")),
    "ports 10px apart on a 40px edge": svg(arrow("M 260,72 H 300"), arrow("M 260,82 H 280 Q 288,82 288,90 V 140"),
                                           SHORT_NODE),
    "one perpendicular crossing": svg(arrow("M 10,50 H 90"), arrow("M 50,10 V 90")),
    "two separate crossings": svg(arrow("M 10,50 H 90"), arrow("M 30,10 V 90 H 70 V 10")),
    "a diagonal under a rotate is not judged": svg('<g transform="rotate(45)">', arrow("M 10 10 L 60 40"), "</g>"),
    "a commented-out connector": svg("<!-- ", arrow("M 10 10 L 60 40"), " -->"),
}

# case -> (drawing, phrases one finding must hold). Each is a single mistake.
SPOILED = {
    "a plate clipped by a later node": (svg(plate(240), NODE), *CLIPPED, "8"),
    "a 128px plate clipped by a later node": (svg(plate(180, width=128), NODE), *CLIPPED),
    "a plate translated onto a node": (svg(moved("-200 0", plate(350, width=80)), rect(100, 70, 100, 60)), *CLIPPED),
    "nested translations accumulate": (
        svg(moved("-100 0", moved("-100 0", plate(350, width=80))), rect(100, 70, 100, 60)), *CLIPPED),
    "an element translation adds to its group": (
        svg(moved("-100 0", plate(350, width=80, extra='transform="translate(-100 0)"')), rect(100, 70, 100, 60)),
        *CLIPPED),
    "riding the top border": (svg(arrow("M 180,60 H 332 Q 340,60 340,52 V 20"), NODE), *RIDES, "top"),
    "riding the side border": (svg(arrow("M 260,80 V 180"), NODE), *RIDES, "right"),
    "a diagonal line": (svg('<line x1="10" y1="10" x2="60" y2="40" marker-end="url(#a)"/>'), "diagonal segment"),
    "a diagonal marked at its start": (svg('<line x1="10" y1="10" x2="60" y2="40" marker-start="url(#a)"/>'),
                                       "diagonal segment"),
    "a diagonal after compact arc flags": (svg(arrow("M 20,20 A 8 8 0 0128 28 L 60 60")), "diagonal segment"),
    "a relative diagonal": (svg(arrow("m 10 10 h 20 l 30 30")), "diagonal segment"),
    "landing on a corner": (svg(arrow("M 40,60 H 100"), NODE), "of the", "corner of node"),
    "ports 10px apart on a 64px edge": (
        svg(arrow("M 260,80 H 300"), arrow("M 260,90 H 280 Q 288,90 288,98 V 140"), NODE), "attaches 10px from"),
    "two stacked on one trunk": (svg(arrow("M 20,200 H 52 Q 60,200 60,192 V 100"),
                                     arrow("M 20,240 H 52 Q 60,240 60,232 V 120")), *STACKS),
    "a shared curved run": (svg(arrow("M 10,100 Q 50,100 50,60 H 90"), arrow("M 10,110 V 100 Q 50,100 50,60 V 20")),
                            *STACKS),
    "a short fork from one point": (svg(arrow("M 10,50 H 16 V 10"), arrow("M 10,50 H 16 V 90")), *STACKS),
    "a path cut short": (svg(arrow("M 10 10 L 20")), "cannot parse"),
    "a path starting with a number": (svg(arrow("12 M 10 10")), "cannot parse"),
}


def command_line(t: Cases) -> None:
    def status(*args: str) -> int:
        return subprocess.run([sys.executable, "-I", str(HERE / f"{t.script}.py"), *args],
                              capture_output=True).returncode

    with tempfile.TemporaryDirectory() as folder:
        clean, dirty = Path(folder) / "clean.html", Path(folder) / "dirty.html"
        clean.write_text(svg(NODE), encoding="utf-8")
        dirty.write_text(SPOILED["a diagonal line"][0], encoding="utf-8")
        t.holds("a clean file exits 0", status(str(clean)) == 0)
        t.holds("a finding exits 1", status(str(clean), str(dirty)) == 1)
        t.holds("a missing file exits 2", status(str(Path(folder) / "absent.html")) == 2)
    t.holds("no arguments exits 2", status() == 2)


def main() -> int:
    t = Cases("verify-geometry")
    for case, source in HONEST.items():
        t.passes(case, source)
    for case, (source, *phrases) in SPOILED.items():
        t.fails(case, source, *phrases, only=True)
    # A fork off one port breaks two rules at once.
    fork = svg(arrow("M 260,84 H 300"), arrow("M 260,84 H 280 Q 288,84 288,92 V 120"), NODE)
    t.fails("a fork from one port is stacked", fork, *STACKS)
    t.fails("a fork from one port shares it", fork, "attaches 0px from")
    t.holds("and gives just those two", len(t.look(fork)) == 2, str(t.look(fork)))
    # Chain joints, zones, panels and long plates as the examples really draw them.
    for name in ("architecture", "swimlane", "high-level", "queue-animated", "medallion", "db-schema",
                 "dp-integration", "sequence-oauth"):
        found = cc.examine(cc.EXAMPLES / f"example-{name}.html", t.checker.claims, t.checker.inspect)
        t.holds(f"shipped {name}", found == [], str(found))
    command_line(t)
    return t.done()


if __name__ == "__main__":
    sys.exit(main())
