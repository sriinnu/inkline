#!/usr/bin/env python3
"""Check that a streamgraph's bands are as thick as the values they declare.

The envelope is the total and each band its share, on one scale about one
level midline. A band is one path: its top left to right in cubics, a line
down, then its bottom right to left:

    <path data-layer="Unit" data-values="58,60,62" d="M C C L C C Z">
    <text data-layer="Unit" data-total="180" x y>Unit · 180 min</text>
    <text data-index="0" data-period="W01" x y>W01</text>

Bands must tile without gap or overlap, and control points must be uniform
Catmull-Rom (1/6 of the chord) through the vertices, so nothing between two
values is free to editorialise. Band and period budgets are editorial, not
checked here; neither is one wrong factor applied everywhere.

    python scripts/verify-streamgraph.py --all | FILE...
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

SEAM = 0.5       # px between one band's top and the next one's bottom
DRIFT = 1.0      # px of thickness or midline; neighbours round a shared edge separately
BEND = 0.75      # px between a control point and where the vertices put it
ARITY = {"M": 2, "L": 2, "C": 6, "Z": 0}
TOKEN = re.compile(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|([A-Za-z])|[\s,]+|(.)")
# chartcheck refuses CSS that moves a mark; `d` also rewrites a path.
RESHAPE = re.compile(r"(?:^|[{;}])\s*(d)\s*:", re.I)


def claims(page: cc.Page) -> bool:
    return (page.path.name.startswith("example-streamgraph") or page.mentions("data-layer")
            or page.says("streamgraph", "stream graph"))


def boundaries(d: str):
    """((top, bottom), None) as lists of cubic segments in drawn order, else (None, reason).

    A boundary is [(start, control, control, end), ...].
    """
    steps = []                                      # [command, [numbers]]
    for number, command, junk in TOKEN.findall(d):
        if junk:
            return None, "contains characters outside absolute M/C/L/Z path data"
        if command:
            if command not in ARITY:
                return None, f"uses path command {command!r}; only absolute M, C, L and Z can be checked"
            steps.append([command, []])
        elif number:
            if not steps or cc.num(number) is None:
                return None, "has a number that cannot be read"
            steps[-1][1].append(float(number))
    if any(len(numbers) != ARITY[c] for c, numbers in steps):
        return None, "has a command with the wrong count of numbers"
    shape = "".join(c for c, _ in steps)
    hit = re.fullmatch(r"M(C*)L(C*)Z", shape)
    if not hit:
        return None, "must be exactly one M, curves, one L, curves and one Z"
    if len(hit[1]) != len(hit[2]) or len(hit[1]) < 2:
        return None, (f"draws {len(hit[1]) + 1} top and {len(hit[2]) + 1} bottom vertices; "
                      "each edge needs one per period, at least three")
    edges, at = ([], []), None
    for command, n in steps[:-1]:
        if command == "C":
            edge.append((at, (n[0], n[1]), (n[2], n[3]), (n[4], n[5])))
        else:
            edge = edges[command == "L"]
        at = (n[-2], n[-1])
    return edges, None


class Layer:
    def __init__(self, tag, values, edges):
        self.tag, self.name, self.values, self.edges = tag, tag.get("data-layer"), values, edges
        top, bottom = ([e[0][0]] + [seg[3] for seg in e] for e in edges)
        self.top, self.bottom = top, bottom[::-1]      # both left to right
        self.columns = [round(x, 3) for x, _ in top]

    def thickness(self, i):
        return self.bottom[i][1] - self.top[i][1]

    def __str__(self):
        return f"layer {self.name!r}"


def read(page: cc.Page, report: cc.Report) -> list[Layer]:
    layers, seen = [], set()
    for tag in page.all("path", having="data-layer"):
        said = f"layer {tag.get('data-layer')!r}"
        if tag.get("data-layer") in seen:
            report(tag, f"a second path declares data-layer={tag.get('data-layer')!r}")
            continue
        absent = [k for k in ("data-values", "d") if k not in tag]
        values = [cc.num(v) for v in tag.get("data-values", "").split(",")]
        if absent:
            report(tag, f"{said} is missing {', '.join(absent)}")
            continue
        if None in values:
            report(tag, f"{said} declares a value that is not a finite number")
            continue
        if min(values) < 0:
            report(tag, f"{said} declares a negative value; a band is a size")
            continue
        edges, wrong = boundaries(tag.get("d"))
        if wrong:
            report(tag, f"{said}'s path {wrong}")
            continue
        layer = Layer(tag, values, edges)
        back = [round(x, 3) for x, _ in layer.bottom]
        if len(values) != len(layer.top):
            report(tag, f"{said} declares {len(values)} values but draws {len(layer.top)} period vertices")
        elif layer.columns != sorted(set(layer.columns)):
            report(tag, f"{said}'s top edge does not run left to right over distinct columns")
        elif back != layer.columns:
            report(tag, f"{said}'s bottom edge does not run right to left over the top edge's columns")
        else:
            seen.add(layer.name)
            layers.append(layer)
    return layers


def bound(tag: cc.Tag) -> str | None:
    if tag.name == "path" and "data-layer" in tag:
        return f"layer {tag.get('data-layer')!r}"
    if tag.name == "text" and any(k in tag for k in ("data-layer", "data-period", "data-index")):
        return f"the label {tag.words!r}"
    return None


def reshaping(page, report) -> None:
    for tag in page.tags:
        css = tag.text if tag.name == "style" else tag.get("style", "") if bound(tag) else ""
        css = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), css, flags=re.S)
        hit = RESHAPE.search(css)
        if hit and tag.name == "style":
            report(tag.line + css.count("\n", 0, hit.start(1)),
                   "the stylesheet sets `d`, which can redraw a checked path; remove it")
        elif hit:
            report(tag, f"{bound(tag)} is redrawn by its inline style (d); write the shape into the attribute")


def same_columns(layers, report) -> bool:
    first = layers[0]
    own = [y for y in layers[1:] if y.columns != first.columns]
    for layer in own:
        report(layer.tag, f"{layer} is sampled at x={layer.columns} and {first} at x={first.columns}; "
                          "all bands must share one set of period columns")
    return not own


def scale(layers, report) -> None:
    ratios = [y.thickness(i) / v for y in layers for i, v in enumerate(y.values) if v > 0]
    if not ratios:
        report(None, "every declared value is zero, so no thickness can be checked")
        return
    unit = median(ratios)
    if unit <= 0:
        report(None, "the bands are drawn inside out: their lower edge is above their upper edge")
        return
    for layer in layers:
        off, i = max((abs(layer.thickness(i) - v * unit), i) for i, v in enumerate(layer.values))
        if off > DRIFT:
            v = layer.values[i]
            report(layer.tag, f"{layer} draws {layer.thickness(i):.1f} px at period {i} where its declared "
                              f"value {v:g} is {v * unit:.1f} px on the shared scale")


def stacking(layers, report) -> None:
    stack = sorted(layers, key=lambda y: -sum(p[1] for p in y.bottom) / len(y.bottom))
    periods = range(len(stack[0].top))
    for below, above in zip(stack, stack[1:]):
        gap, i = max(((above.bottom[i][1] - below.top[i][1], i) for i in periods), key=lambda g: abs(g[0]))
        if abs(gap) > SEAM:
            report(above.tag, f"{above}'s bottom boundary sits {abs(gap):.1f} px "
                              f"{'below' if gap > 0 else 'above'} {below}'s top at period {i}; bands "
                              "must tile without gap or overlap, in one order")
    middle = [(stack[-1].top[i][1] + stack[0].bottom[i][1]) / 2 for i in periods]
    level = median(middle)
    off, i = max((abs(m - level), i) for i, m in enumerate(middle))
    if off > DRIFT:
        report(stack[0].tag, f"the baseline is not symmetric: at period {i} the envelope's midline is "
                             f"{off:.1f} px off the shared one")


def curves(layer, report) -> None:
    worst = (BEND,)
    for side, edge in zip(("top", "bottom"), layer.edges):
        points = [edge[0][0]] + [seg[3] for seg in edge]
        for i, (p1, c1, c2, p2) in enumerate(edge):
            p0, p3 = points[max(i - 1, 0)], points[min(i + 2, len(points) - 1)]
            off = max(max(abs(c1[k] - (p1[k] + (p2[k] - p0[k]) / 6)),
                          abs(c2[k] - (p2[k] - (p3[k] - p1[k]) / 6))) for k in (0, 1))
            if off > worst[0]:
                worst = (off, side, i)
    if len(worst) > 1:
        off, side, i = worst
        report(layer.tag, f"{layer}'s {side} edge bends away from its vertices: in segment {i} a control "
                          f"point is {off:.1f} px from Catmull-Rom at 1/6 chord")


def captions(page, columns, report) -> None:
    seen = set()
    for tag in page.all("text"):
        if "data-index" not in tag and "data-period" not in tag:
            continue
        raw, period, x = tag.get("data-index"), tag.get("data-period"), tag.num("x")
        index = tag.num("data-index")
        if raw is None or period is None:
            report(tag, f"the caption {tag.words!r} must carry both data-index (its column) and data-period")
        elif index is None or index not in range(len(columns)):
            report(tag, f"a caption declares data-index={raw!r}, which is not a column (0 to {len(columns) - 1})")
        elif int(index) in seen:
            report(tag, f"a second caption for period {int(index)}")
        else:
            i = int(index)
            seen.add(i)
            if x is None or abs(x - columns[i]) > 0.5:
                report(tag, f"the caption for period {i} ({tag.words!r}) is drawn at x={tag.get('x')} "
                            f"but its column is at x={columns[i]:g}")
            if tag.words != period:
                report(tag, f"the caption for period {i} reads {tag.words!r} but declares data-period={period!r}")
    for i in range(len(columns)):
        if i not in seen:
            report(None, f"no caption for period {i}")


def legend(page, layers, report) -> None:
    by_name, seen = {y.name: y for y in layers}, set()
    # Longest first, so "Unit" is not found inside "Unit tests".
    names = [n for n in sorted(by_name, key=len, reverse=True) if n]
    any_name = re.compile("|".join(map(re.escape, names)) or r"(?!)")
    for tag in page.all("text", having="data-layer"):
        name, total = tag.get("data-layer"), tag.num("data-total")
        said = f"the legend entry for {name!r}"
        if name not in by_name:
            report(tag, f"a legend entry names layer {name!r}, which no path declares")
        elif name in seen:
            report(tag, f"a second legend entry for layer {name!r}")
        elif total is None:
            report(tag, f"{said} has no readable data-total")
            seen.add(name)
        else:
            seen.add(name)
            added = sum(by_name[name].values)
            if abs(total - added) > 0.001:
                report(tag, f"layer {name!r} declares a total of {total:g} but its values sum to {added:g}")
            shown = cc.printed(tag.words)
            if shown is None:
                report(tag, f"{said} reads {tag.words!r}; it must print one number, with no digits in the name")
            elif abs(shown - total) > 0.001:
                report(tag, f"{said} prints {tag.words!r} but declares {total:g}")
            written = set(any_name.findall(tag.words))
            if name not in written:
                report(tag, f"{said} prints {tag.words!r}, which does not name that layer")
            elif written - {name}:
                others = ", ".join(map(repr, sorted(written - {name})))
                report(tag, f"{said} also prints {others}; one entry names one band")
    for layer in layers:
        if layer.name not in seen:
            report(layer.tag, f"{layer} has no legend entry (a text with data-layer and data-total)")


def inspect(page: cc.Page, report: cc.Report) -> None:
    layers = read(page, report)
    if len(layers) < 2:
        report(None, f"only {len(layers)} readable layer(s); each band needs data-layer, data-values "
                     "and an M/C/L/Z path")
        return
    cc.drift(page, report, bound)
    reshaping(page, report)
    if same_columns(layers, report):
        scale(layers, report)
        stacking(layers, report)
        for layer in layers:
            curves(layer, report)
        captions(page, layers[0].columns, report)
    legend(page, layers, report)


if __name__ == "__main__":
    sys.exit(cc.run("streamgraph", claims, inspect, "bands tiled on one scale about one midline"))
