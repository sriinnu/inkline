#!/usr/bin/env python3
"""Cases for verify-dumbbell.py: its axis rule, its contrast sums, its reading of the reference."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from math import inf, nan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import HERE, Cases

t = Cases("verify-dumbbell")
d = t.checker


def refused(values) -> bool:
    try:
        d.resolve_domain(values)
    except d.DomainError:
        return True
    return False


# values: expected (floor, ceil), or None where only containment matters
DOMAINS = [
    ([0, 0, 0, 0], (0, 1)),
    ([0, 5, 12], (0, 20)),
    ([-12, -5, 0], (-20, 0)),
    ([18, 66, 71], (0, 100)),
    ([-71, -18], (-100, 0)),
    ([-20, 5, 40], (-20, 50)),
    ([7, 7], (0, 10)),
    ([4e-13, 9e-13], (0, 1e-12)),
    ([0.0004, 0.0009], None),
    ([-9e-13, -4e-13], None),
    ([-4e-13, 9e-13], None),
    ([0, 9e-13], None),
    ([-9e-13, 0], None),
    ([4e-100, 9e-100], None),
    ([1e-13, 1e-13], None),
]
for values, expected in DOMAINS:
    floor, ceiling = d.resolve_domain(values)
    if expected:
        t.holds(f"domain of {values}", (floor, ceiling) == expected, (floor, ceiling))
    drawn = [d.scale(v, floor, ceiling) for v in values]
    t.holds(f"{values} stay inside the domain and the plot",
            floor <= min(values) and max(values) <= ceiling and ceiling > floor
            and all(d.PLOT_X0 <= x <= d.PLOT_X0 + d.PLOT_WIDTH for x in drawn), drawn)

t.holds("all-zero data sits on the floor", d.scale(0, *d.resolve_domain([0])) == d.PLOT_X0)
for values in ([], [1, nan], [1, inf], [-1.5e308, 1.5e308]):
    t.holds(f"{values} is refused", refused(values))
t.holds("observed extremes are truncation", d.is_truncated([18, 66, 34, 71], 18, 71))
t.holds("resolved bounds are not", not d.is_truncated([18, 66, 34, 71], 0, 100))
floor, ceiling = d.resolve_domain([10, 30, 40, 80])
narrow, wide = (d.scale(b, floor, ceiling) - d.scale(a, floor, ceiling) for a, b in ((10, 30), (40, 80)))
t.holds("twice the gap in data is twice the gap drawn", abs(wide / narrow - 2) < 1e-9)

for theme, (paper, ink, alpha) in d.THEMES.items():
    t.holds(f"{theme} connector reaches 3:1", d.contrast(d.composite(ink, alpha, paper), paper) >= 3)
    t.holds(f"{theme} dot outline reaches 3:1", d.contrast(ink, paper) >= 3)
t.holds("a 25% hairline does not", d.contrast(d.composite("#1b2733", 0.25, "#f7f5f0"), "#f7f5f0") < 3)
t.holds("a pale tan does not", d.contrast("#e8b48a", "#f7f5f0") < 3)
t.holds("a mid grey is too faint for text", d.contrast("#7a8399", "#f7f5f0") < 4.5)

TOKENS = "rgba(27,39,51,0.55) rgba(247,245,240,0.40)"
with tempfile.TemporaryDirectory() as folder:
    ref = Path(folder) / "type-bar.md"
    for case, text, phrase in [
        ("no dumbbell section", "# Bar\n", "no dumbbell section"),
        ("no connector values", "Dumbbell: floor and ceil.", "light connector"),
        ("one connector value", "Dumbbell floor ceil rgba(27,39,51,0.55)", "dark connector"),
        ("no bounds named", f"Dumbbell ceiling {TOKENS}", "floor and ceil"),
        ("all there", f"Dumbbell floor ceil {TOKENS}", ""),
    ]:
        ref.write_text(text, encoding="utf-8")
        found = d.check_reference(ref)
        t.holds(case, any(phrase in f for f in found) if phrase else not found, found)
    t.holds("a missing reference", d.check_reference(Path(folder) / "nope.md"))

    def status(*args: str) -> int:
        return subprocess.run([sys.executable, "-I", str(HERE / "verify-dumbbell.py"), *args],
                              capture_output=True).returncode

    t.holds("the shipped reference exits 0", status() == 0)
    ref.write_text("# Bar\n", encoding="utf-8")
    t.holds("a stripped reference exits 1", status("--reference", str(ref)) == 1)
    ref.write_bytes(b"\xff\xfe\x00")
    t.holds("an unreadable reference exits 2", status("--reference", str(ref)) == 2)
    t.holds("an unknown option exits 2", status("--nope") == 2)

sys.exit(t.done())
