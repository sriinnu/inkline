#!/usr/bin/env python3
"""Check that a ridgeline draws every ridge at one and the same amplitude.

Silhouettes are compared down a column, so a ridge given its own scale or its
own headroom lies while looking fine. Each ridge is a polygon over shared bins:

    <line data-ridge="api" data-role="baseline" x1 y1 x2 y2>
    <path data-ridge="api" data-baseline="320" data-bins="0,4,9,0" d="M.. L.. Z">
    <text data-ridge="api" data-role="name" x y>api</text>
    <text data-ridge="api" data-role="range" x y>40–440 ms</text>
    <text data-tick="0" data-bin="40" x y>40</text>

Baselines step down at one pitch, edges are straight, no peak reaches the row
two above, one ridge carries the accent, and each printed range is read off
the bin ticks. What the bins measure is the source line's business.

    python scripts/verify-ridgeline.py --all | FILE...
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

DRAWN = 0.06                 # px; a vertex, after rounding to one decimal
RULE = 0.5                   # px; baseline rules and tick captions
LABEL_DROP = 3.5             # px; a label's baseline sits this far below its row
RIDGES, BINS = (3, 12), (8, 40)
WEIGHT = {True: 2.4, False: 1.2}   # stroke width, by whether the ridge is the accent
RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*[–-]\s*(\d+(?:\.\d+)?)\s*(\S.*)?$")
TOKEN = re.compile(r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)|([A-Za-z])|[\s,]+|(.)")
# chartcheck refuses CSS that moves a mark; these also rewrite an outline or a rule.
RESHAPE = re.compile(r"(?:^|[{;}])\s*(d|[xy][12])\s*:", re.I)


def claims(page: cc.Page) -> bool:
    return (page.path.name.startswith("example-ridgeline") or page.mentions("data-bins")
            or page.says("ridgeline", "ridge line", "joyplot"))


def outline(d: str):
    """(points, None) for absolute `M x,y L x,y ... Z`, else (None, what is wrong)."""
    steps = []                                  # [command, [numbers]]
    for number, command, junk in TOKEN.findall(d):
        if junk or (number and (not steps or cc.num(number) is None)):
            return None, "has path data that cannot be read"
        if command:
            steps.append([command, []])
        elif number:
            steps[-1][1].append(float(number))
    commands = "".join(c for c, _ in steps)
    shape = "/".join(commands)
    if not steps:
        return None, "has path data that cannot be read"
    if any(c.islower() and c != "z" for c in commands):   # z takes no coordinates
        return None, f"uses relative path commands ({shape}); write absolute M, L and Z"
    if set(commands.upper()) - set("MLZ"):
        return None, f"draws {shape}; bins are joined by straight segments only, a curve invents peaks"
    if not re.fullmatch(r"ML*[Zz]", commands):
        return None, f"draws {shape}; write one M, then L, then one closing Z"
    if any(len(n) != (0 if c in "Zz" else 2) for c, n in steps):
        return None, "needs one explicit command per vertex, each with one x,y pair"
    return [tuple(n) for _, n in steps[:-1]], None


class Ridge:
    def __init__(self, tag, values, baseline, points):
        self.tag, self.name = tag, tag.get("data-ridge")
        self.values, self.baseline, self.points = values, baseline, points
        self.xs = [round(x, 3) for x, _ in points]
        self.accent = bool(cc.ACCENT.search(tag.get("stroke", "")))

    def __str__(self):
        return f"ridge {self.name!r}"


def read(page: cc.Page, report: cc.Report) -> list[Ridge]:
    ridges, seen = [], set()
    for tag in page.all("path"):
        name = tag.get("data-ridge")
        if name is None:
            if "data-bins" in tag:
                report(tag, "a path declares data-bins but no data-ridge, so no label can name it")
            continue
        said = f"ridge {name!r}"
        if name in seen:
            report(tag, f"a second path declares data-ridge={name!r}; one ridge, one outline")
            continue
        seen.add(name)
        values = [cc.num(v) for v in tag.get("data-bins", "").split(",")]
        baseline = tag.num("data-baseline")
        if "data-bins" not in tag:
            report(tag, f"{said} has no data-bins to check its outline against")
        elif None in values:
            report(tag, f"{said} declares data-bins={tag.get('data-bins')!r}, not a comma list of numbers")
        elif min(values) < 0:
            report(tag, f"{said} declares a negative bin")
        elif baseline is None:
            report(tag, f"{said} has no data-baseline, the zero its amplitude is measured from")
        else:
            points, wrong = outline(tag.get("d", ""))
            if wrong:
                report(tag, f"{said} {wrong}")
            elif len(points) != len(values):
                report(tag, f"{said} declares {len(values)} bins and draws {len(points)} vertices")
            elif points:
                ridges.append(Ridge(tag, values, baseline, points))
    return ridges


def bound(tag: cc.Tag) -> str | None:
    if tag.name in ("path", "line") and "data-ridge" in tag:
        return f"ridge {tag.get('data-ridge')!r}"
    if tag.name == "text" and ("data-ridge" in tag or "data-tick" in tag):
        return f"the label {tag.words!r}"
    return None


def reshaping(page, report) -> None:
    for tag in page.tags:
        css = tag.text if tag.name == "style" else tag.get("style", "") if bound(tag) else ""
        css = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), css, flags=re.S)
        hit = RESHAPE.search(css)
        if hit and tag.name == "style":
            report(tag.line + css.count("\n", 0, hit.start(1)),
                   f"the stylesheet sets `{hit[1]}`, which can redraw a checked mark; remove it")
        elif hit:
            report(tag, f"{bound(tag)} is redrawn by its inline style ({hit[1]}); "
                        "write the shape into the attributes")


def shared_bins(ridges, report) -> bool:
    first = ridges[0]
    if first.xs != sorted(set(first.xs)):
        report(first.tag, f"{first} samples x positions that are not strictly increasing")
        return False
    own = [r for r in ridges[1:]
           if len(r.xs) != len(first.xs) or any(abs(a - b) > 0.01 for a, b in zip(r.xs, first.xs))]
    for r in own:
        report(r.tag, f"{r} samples its own x positions; all ridges must share one x-scale")
    return not own


def rows(ridges, report) -> float | None:
    """Even baselines and outlines that rest on them. Returns the pitch."""
    stack = sorted(ridges, key=lambda r: r.baseline)
    if len({r.baseline for r in stack}) != len(stack):
        report(None, "two ridges declare the same baseline")
        return None
    top = stack[0].baseline
    pitch = (stack[-1].baseline - top) / (len(stack) - 1)
    for i, r in enumerate(stack):
        if abs(r.baseline - (top + i * pitch)) > 0.01:
            report(r.tag, f"{r} declares baseline {r.baseline:g}, but the fixed pitch of {pitch:g} "
                          f"puts row {i + 1} at {top + i * pitch:g}")
    for r in ridges:
        for end, (_, y) in (("first", r.points[0]), ("last", r.points[-1])):
            if abs(y - r.baseline) > DRAWN:
                report(r.tag, f"{r} starts or ends off its baseline: the {end} vertex is at y={y:g}, "
                              f"the baseline at {r.baseline:g}")
        lowest = max(y for _, y in r.points)
        if lowest - r.baseline > DRAWN:
            report(r.tag, f"{r} draws a vertex at y={lowest:g}, below its baseline {r.baseline:g}")
    return pitch


def rules(page, ridges, report) -> None:
    by_name, ruled = {r.name: r for r in ridges}, set()
    left, right = min(ridges[0].xs), max(ridges[0].xs)
    for tag in page.all("line"):
        if tag.get("data-role") != "baseline":
            continue
        name = tag.get("data-ridge")
        ruled.add(name)
        x1, y1, x2, y2 = (tag.num(k) for k in ("x1", "y1", "x2", "y2"))
        if name is None:
            report(tag, "a baseline rule declares no data-ridge")
        elif name not in by_name:
            report(tag, f"a baseline rule names ridge {name!r}, which no path declares")
        elif y1 is None or y2 is None or abs(y1 - y2) > RULE:
            report(tag, f"the baseline rule of ridge {name!r} is not horizontal")
        else:
            if abs(y1 - by_name[name].baseline) > RULE:
                report(tag, f"the baseline rule of ridge {name!r} is drawn at y={y1:g}, "
                            f"but the ridge declares {by_name[name].baseline:g}")
            if None in (x1, x2) or abs(min(x1, x2) - left) > RULE or abs(max(x1, x2) - right) > RULE:
                report(tag, f"the baseline rule of ridge {name!r} does not span x={left:g} to {right:g}")
    for r in ridges:
        if r.name not in ruled:
            report(r.tag, f"{r} has no baseline rule (a line with data-role=\"baseline\")")


def amplitude(ridges, report) -> None:
    # One vote per ridge: pooling vertices would let a busy ridge set the scale that judges it.
    votes = [median((r.baseline - y) / v for v, (_, y) in zip(r.values, r.points) if v > 0)
             for r in ridges if any(r.values)]
    if not votes:
        report(None, "every declared bin is zero, so there is no amplitude to check")
        return
    unit = median(votes)
    if unit <= 0:
        report(None, f"the ridges give an amplitude of {unit:g} px per unit; it must be positive")
        return
    for r in ridges:
        for v, (x, y) in zip(r.values, r.points):
            if abs(y - (r.baseline - unit * v)) > DRAWN:
                report(r.tag, f"{r} draws its {v:g} bin at x={x:g}, y={y:g}; the one amplitude "
                              f"({unit:.4g} px per unit) puts it at {r.baseline - unit * v:g}")
                break


def focus(ridges, report) -> None:
    accents = sum(r.accent for r in ridges)
    if accents != 1:
        report(None, f"{accents} ridges carry the accent stroke; exactly one must")
    for r in ridges:
        width, want = r.tag.num("stroke-width"), WEIGHT[r.accent]
        if width is None or abs(width - want) > 1e-9:
            report(r.tag, f"{r} has stroke-width={r.tag.get('stroke-width')!r}; "
                          f"{'the accent ridge' if r.accent else 'a plain ridge'} takes {want:g}")


def bin_scale(page, bins, report):
    """x position -> x-axis value, as the printed bin ticks define it."""
    ticks = {}
    for tag in page.all("text", having="data-tick"):
        index, value, x = tag.get("data-tick"), tag.num("data-bin"), tag.num("x")
        if not index.isdecimal():
            report(tag, f"data-tick={index!r} is not a tick index")
        elif int(index) in ticks:
            report(tag, f"a second tick with data-tick={index!r}")
        elif value is None:
            report(tag, f"the tick {tag.words!r} has no data-bin")
        elif cc.num(tag.words) != value:
            report(tag, f"the tick declares data-bin={value:g} and prints {tag.words!r}")
        elif x is None or all(abs(x - at) > RULE for at in bins):
            report(tag, f"the tick {value:g} is drawn at x={tag.get('x')!r}, which is not a bin position")
        else:
            ticks[int(index)] = (x, value, tag)
    ordered = [ticks[i] for i in sorted(ticks)]
    if len(ordered) < 2:
        report(None, f"{len(ordered)} readable bin tick(s); two are needed to read the x-axis")
        return None
    (x0, v0, _), (x1, v1, _) = ordered[0], ordered[-1]
    if abs(x1 - x0) < 1e-9:
        report(None, "the first and last bin ticks share one x position")
        return None
    slope = (v1 - v0) / (x1 - x0)
    for x, value, tag in ordered:
        if abs(v0 + slope * (x - x0) - value) > 0.5:
            report(tag, f"the tick {value:g} at x={x:g} is off the straight line the end ticks set")
            return None
    return lambda x: v0 + slope * (x - x0)


def range_label(tag, ridge, scale, report) -> None:
    said, hit = f"{ridge} prints the range {tag.words!r}", RANGE.match(tag.words)
    live = [x for v, (x, _) in zip(ridge.values, ridge.points) if v > 0]
    if not hit:
        report(tag, f"{said}; write it as low–high")
    elif scale is None:
        report(tag, f"{said}, which cannot be checked without a readable x-axis")
    elif not live:
        report(tag, f"{said} but all its bins are zero")
    else:
        low, high, want = float(hit[1]), float(hit[2]), (scale(live[0]), scale(live[-1]))
        if low > high:
            report(tag, f"{said}, high end first")
        elif abs(low - want[0]) > 0.5 or abs(high - want[1]) > 0.5:
            report(tag, f"{said}, but its nonzero bins run {want[0]:g} to {want[1]:g} on the tick scale")


def labels(page, ridges, scale, report) -> None:
    by_name, seen = {r.name: r for r in ridges}, set()
    for tag in page.all("text", having="data-ridge"):
        name, role, y = tag.get("data-ridge"), tag.get("data-role"), tag.num("y")
        if (name, role) in seen:
            report(tag, f"a second {role} label for ridge {name!r}")
            continue
        seen.add((name, role))
        if name not in by_name:
            report(tag, f"a {role} label names ridge {name!r}, which no path declares")
        elif role not in ("name", "range"):
            report(tag, f"a label of ridge {name!r} has data-role={role!r}, not name or range")
        else:
            ridge = by_name[name]
            if y is None:
                report(tag, f"the {role} label of ridge {name!r} has no readable y")
            else:
                away = lambda r: abs(y - (r.baseline + LABEL_DROP))
                closest = min(ridges, key=away)
                if away(closest) < away(ridge):
                    report(tag, f"the {role} label of ridge {name!r} is drawn at y={y:g}, "
                                f"nearer the row of {closest.name!r}")
            if role == "range":
                range_label(tag, ridge, scale, report)
            elif tag.words != name:
                report(tag, f"the name label of ridge {name!r} reads {tag.words!r}")
    for r in ridges:
        for role in ("name", "range"):
            if (r.name, role) not in seen:
                report(r.tag, f"{r} prints no {role} label")


def inspect(page: cc.Page, report: cc.Report) -> None:
    # An unclosed quote turns a whole tag into text, so look for the binding first.
    if page.mentions("data-bins") and not page.all("path", having="data-bins"):
        report(None, "data-bins is declared but no complete <path> carries it; check the quotes")
        return
    ridges = read(page, report)
    if len(ridges) < 2:
        report(None, f"only {len(ridges)} readable ridge(s); each needs data-ridge, data-bins and data-baseline")
        return
    for count, (few, many), what in ((len(ridges), RIDGES, "ridges"), (len(ridges[0].values), BINS, "bins")):
        if not few <= count <= many:
            report(None, f"{count} {what}; a ridgeline takes {few} to {many}")
    cc.drift(page, report, bound)
    reshaping(page, report)
    shared = shared_bins(ridges, report)
    pitch = rows(ridges, report)
    if pitch is not None:
        rules(page, ridges, report)
        for r in ridges:
            rise = r.baseline - min(y for _, y in r.points)
            if rise >= 2 * pitch:
                report(r.tag, f"{r} rises {rise:g} px, to the row two above (pitch {pitch:g}), and is "
                              "occluded; widen the pitch, do not shrink one ridge")
    amplitude(ridges, report)
    focus(ridges, report)
    labels(page, ridges, bin_scale(page, ridges[0].xs, report) if shared else None, report)


if __name__ == "__main__":
    sys.exit(cc.run("ridgeline", claims, inspect, "one amplitude on evenly pitched baselines"))
