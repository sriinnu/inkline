#!/usr/bin/env python3
"""Check the twelve types of ADR 0018 and the thread figures of ADR 0019 against the data they declare.

Each figure names what it measures in ``data-*`` attributes (see the data contract in
its ``references/type-*.md``). This script recomputes positions, sums and links from
those attributes, compares them with the marks, the printed values and the ends of the
lines, and applies the type's budget. It shares no code with the builder, so a drawing bug
cannot hide behind the same bug here.

It does not read names, prose, legends, cards or arrowheads, and it cannot tell whether
the declared data is true. Look at the picture for those.

    python3 scripts/verify-type-contracts.py --all
    python3 scripts/verify-type-contracts.py path/to/diagram.html ...
"""

from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "skills/inkline/assets"
TOL = 0.6
# The rows of references/layout-budget.md; the test compares the two.
BUDGET = {
    "trace": {"spans": 12, "levels": 4, "focal": 1}, "event-model": {"elements": 14, "columns": 7, "lanes": 3},
    "bowtie": {"threats": 5, "consequences": 5, "barriers": 3, "threads": 40}, "distribution": {"bins": 20, "percentiles": 4},
    "causal-loop": {"variables": 9, "links": 12, "loops": 4}, "flame": {"boxes": 24, "levels": 5, "focal": 1},
    "schematic-map": {"regions": 6, "sites": 12, "routes": 8}, "value-stream": {"steps": 7, "waits": 6, "threads": 40},
    "pid": {"items": 16, "loops": 3}, "single-line": {"feeders": 8, "busbars": 2},
    "fan": {"bands": 3, "limits": 1, "time-steps": 24}, "quantum-circuit": {"qubits": 6, "columns": 10, "gates": 16},
    "threads": {"threads": 40, "gates": 6},
}


class Figure:
    """The contract group of one figure: its declarations, marks and printed text."""

    def __init__(self, root: ET.Element, key: str):
        self.root, self.key, self.errors = root, key, []
        self.marks = [e for e in root.iter() if e is not root]
        self.texts = [(n(e, "x"), n(e, "y"), "".join(e.itertext())) for e in self.marks if e.tag == "text"]
        self.explained: set[int] = set()

    def fail(self, message: str):
        self.errors.append(message)

    def num(self, name: str) -> float:
        return float(self.root.get(f"data-{name}", "nan"))

    def all(self, name: str) -> list[ET.Element]:
        return [e for e in self.marks if e.get(f"data-{name}") is not None]

    def near(self, got: float, want: float, what: str, tol: float = TOL):
        if not abs(got - want) <= tol:  # a missing number (nan) fails too
            self.fail(f"{what} is {got:g}, expected {want:g}")

    def budget(self, count: int, what: str, least: int = 1):
        most = BUDGET[self.key][what]
        if not least <= count <= most:
            self.fail(f"{count} {what}, budget is {least} to {most}")

    def printed(self, want: str, where, what: str):
        """Some whole text at ``where(x, y)`` matches the regular expression ``want``."""
        hits = {i for i, (x, y, t) in enumerate(self.texts) if where(x, y) and re.fullmatch(want, t)}
        self.explained |= hits
        if not hits:
            self.fail(f"{what} is not printed as declared")

    def unexplained(self, pattern: str, ticks=lambda x, y, t: False):
        """A printed value that no declared mark accounts for, unless it is a correct axis tick."""
        for i, (x, y, t) in enumerate(self.texts):
            if i not in self.explained and re.search(pattern, t) and not ticks(x, y, t):
                self.fail(f'printed "{t}" matches no declared value')

    def drawn(self, e: ET.Element, want: list[tuple[float, float]], what: str):
        got = points(e.get("d", ""))
        if len(got) != len(want) or any(math.dist(a, b) > TOL for a, b in zip(got, want)):
            self.fail(f"{what} is not drawn at its declared values")

    def joins(self, line: ET.Element, a: ET.Element, b: ET.Element, what: str, slack: float = 1.5):
        """The line starts on the outline of ``a`` and ends on the outline of ``b``."""
        pts = points(line.get("d", ""))
        for name, end, e in (("start", pts[0], a), ("end", pts[-1], b)):
            if gap(e, *end) > slack:
                self.fail(f"{what} does not {name} at its box")


def gap(e: ET.Element, x: float, y: float) -> float:
    """Distance from a point to the outline of a mark (to the anchor area for a bare label)."""
    if e.tag == "circle":
        return abs(math.dist((n(e, "cx"), n(e, "cy")), (x, y)) - n(e, "r"))
    if e.tag == "text":
        return max(0.0, math.dist((n(e, "x"), n(e, "y")), (x, y)) - 80)
    if e.get("data-pipe"):
        pts = points(e.get("d", ""))
        return min(math.dist((x, y), (min(max(x, min(a[0], b[0])), max(a[0], b[0])), min(max(y, min(a[1], b[1])), max(a[1], b[1])))) for a, b in zip(pts, pts[1:]))
    if e.tag == "path":
        xs, ys = zip(*points(e.get("d", "")))
        x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
    else:
        x1, y1 = n(e, "x"), n(e, "y")
        x2, y2 = x1 + n(e, "width"), y1 + n(e, "height")
    if x1 < x < x2 and y1 < y < y2:
        return min(x - x1, x2 - x, y - y1, y2 - y)
    return math.dist((x, y), (min(max(x, x1), x2), min(max(y, y1), y2)))


def within(e: ET.Element):
    """Where-test for text inside a rectangle or circle."""
    if e.tag == "circle":
        return lambda x, y: math.dist((x, y), (n(e, "cx"), n(e, "cy"))) <= n(e, "r")
    return lambda x, y: n(e, "x") <= x <= n(e, "x") + n(e, "width") and n(e, "y") <= y <= n(e, "y") + n(e, "height")


def around(x0: float, y0: float, dx: float, dy: float):
    return lambda x, y: abs(x - x0) <= dx and abs(y - y0) <= dy


def number(text: str) -> float:
    m = re.fullmatch(r"-?\d+(?:\.\d+)?", text)
    return float(m[0]) if m else float("nan")


def d(e: ET.Element, name: str, kind=str):
    return kind(e.get(f"data-{name}", "nan" if kind is float else ""))


def n(e: ET.Element, name: str) -> float:
    return float(e.get(name, "nan"))


def points(path: str) -> list[tuple[float, float]]:
    values = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", path)]
    return list(zip(values[::2], values[1::2]))


def route(path: str) -> list[tuple[float, float]]:
    """The points a path visits: the end of every M, L, A and C command, without its controls."""
    out = []
    for command, tail in re.findall(r"([A-Za-z])([^A-Za-z]*)", path):
        values = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", tail)]
        if command not in "MLAC" or len(values) != {"M": 2, "L": 2, "A": 7, "C": 6}[command]:
            raise ValueError(f"thread uses path command {command}{tail.strip()}")
        out.append((values[-2], values[-1]))
    return out


def crossing(path: str, x: float) -> list[float]:
    """Heights at which a path runs level through the vertical line at ``x``."""
    pts = route(path)
    return [a[1] for a, b in zip(pts, pts[1:]) if abs(a[1] - b[1]) < 0.01 and min(a[0], b[0]) - 0.01 <= x <= max(a[0], b[0]) + 0.01]


def apart(heights: list[float], least: float = 5) -> bool:
    """Threads can be counted: no two run closer than ``least``."""
    ordered = sorted(heights)
    return all(b - a >= least - 0.01 for a, b in zip(ordered, ordered[1:]))


def bar(e: ET.Element) -> tuple[float, float, float]:
    return n(e, "x") + n(e, "width") / 2, n(e, "y"), n(e, "y") + n(e, "height")


def floats(text: str) -> list[float]:
    return [float(v) for v in text.split()]


def check_trace(fig: Figure):
    spans = {d(e, "span"): e for e in fig.all("span")}
    fig.budget(len(spans), "spans")
    fig.budget(sum(d(e, "status") == "error" for e in spans.values()), "focal", 0)
    x0, k, unit, depth = fig.num("x0"), fig.num("scale"), fig.root.get("data-unit", ""), {}
    for sid, e in spans.items():
        start, dur, parent = d(e, "start", float), d(e, "dur", float), d(e, "parent")
        fig.near(n(e, "x"), x0 + start * k, f"span {sid} start x")
        fig.near(n(e, "width"), dur * k, f"span {sid} width")
        mid = n(e, "y") + n(e, "height") / 2
        note = r" · \w+" if d(e, "status") == "error" else ""
        fig.printed(f"{dur:g} {unit}{note}", lambda x, y: abs(y - mid) < 10, f"span {sid} duration")
        depth[sid] = depth.get(parent, 0) + 1
        if parent:
            p = spans.get(parent)
            if p is None:
                fig.fail(f"span {sid} has unknown parent {parent}")
            elif start < d(p, "start", float) or start + dur > d(p, "start", float) + d(p, "dur", float):
                fig.fail(f"span {sid} runs outside its parent {parent}")
    path = sorted((e for e in spans.values() if d(e, "critical")), key=lambda e: d(e, "start", float))
    for a, b in zip(path, path[1:]):
        if d(a, "start", float) + d(a, "dur", float) != d(b, "start", float):
            fig.fail(f"critical path breaks between {d(a, 'span')} and {d(b, 'span')}")
    fig.budget(max(depth.values()), "levels")
    if path and (d(path[0], "start", float) > 0 or d(path[-1], "start", float) + d(path[-1], "dur", float) != fig.num("total")):
        fig.fail("critical path does not run from the start to the end")
    fig.near(sum(d(e, "dur", float) for e in path), fig.num("critical-total"), "critical path total")
    fig.unexplained(rf"^\d+(\.\d+)? {unit}\b", lambda x, y, t: y < min(n(e, "y") for e in spans.values()) and abs(x0 + number(t.split()[0]) * k - x) <= TOL)
    fig.near(max((d(e, "start", float) + d(e, "dur", float) for e in spans.values()), default=0), fig.num("total"), "run total")


def check_flame(fig: Figure):
    frames = {d(e, "frame"): e for e in fig.all("frame")}
    fig.budget(len(frames), "boxes")
    fig.budget(len({d(e, "depth") for e in frames.values()}), "levels")
    fig.budget(sum(d(e, "focal") == "true" for e in frames.values()), "focal", 0)
    roots = [e for e in frames.values() if not d(e, "parent")]
    if len(roots) != 1:
        fig.fail(f"{len(roots)} root frames, needs exactly one")
        return
    whole = d(roots[0], "value", float)
    fig.near(whole, fig.num("total"), "root value")
    kids: dict[str, list[ET.Element]] = {}
    top = min((n(e, "y") for e in frames.values()), default=0)
    for fid, e in frames.items():
        fig.near(n(e, "width"), d(e, "value", float) * fig.num("scale"), f"frame {fid} width")
        fig.near(n(e, "y"), top + d(e, "depth", float) * fig.num("row"), f"frame {fid} depth")
        share = 100 * d(e, "value", float) / whole
        fig.printed(rf"{d(e, 'value')} {fig.root.get('data-unit')}( · {share:.0f}%)?", within(e), f"frame {fid} value")
        if d(e, "parent"):
            kids.setdefault(d(e, "parent"), []).append(e)
    for pid, children in kids.items():
        p = frames.get(pid)
        if p is None:
            fig.fail(f"unknown parent frame {pid}")
            continue
        if sum(d(c, "value", float) for c in children) > d(p, "value", float):
            fig.fail(f"children of {pid} add up to more than {pid}")
        edge = n(p, "x")
        for c in sorted(children, key=lambda c: n(c, "x")):
            if n(c, "x") < edge - TOL:
                fig.fail(f"frame {d(c, 'frame')} overlaps its neighbour or starts before {pid}")
            edge = n(c, "x") + n(c, "width")
        if edge > n(p, "x") + n(p, "width") + TOL:
            fig.fail(f"children run past the end of {pid}")
        if any(d(c, "depth", float) != d(p, "depth", float) + 1 for c in children):
            fig.fail(f"a child of {pid} is not one row below it")
    fig.unexplained(r"^\d+ \w+( · \d+%)?$")
    leaves = [e for f, e in frames.items() if f not in kids]
    focal = [e for e in frames.values() if d(e, "focal")]
    if focal and (focal[0] not in leaves or d(focal[0], "value", float) < max(d(e, "value", float) for e in leaves)):
        fig.fail(f"focal frame {d(focal[0], 'frame')} is not the widest leaf")


def check_distribution(fig: Figure):
    bins = sorted(fig.all("bin"), key=lambda e: d(e, "bin", float))
    fig.budget(len(bins), "bins")
    fig.budget(len(fig.all("quantile")), "percentiles")
    x0, k, base, ky = (fig.num(a) for a in ("x0", "scale", "baseline", "count-scale"))
    total = sum(d(e, "count", float) for e in bins)
    fig.near(total, fig.num("n"), "sum of bin counts")
    for a, b in zip(bins, bins[1:]):
        if d(a, "hi") != d(b, "lo"):
            fig.fail(f"gap between bins {d(a, 'bin')} and {d(b, 'bin')}")
    for e in bins:
        i, count = d(e, "bin"), d(e, "count", float)
        fig.near(n(e, "x"), x0 + d(e, "lo", float) * k, f"bin {i} x")
        fig.near(n(e, "width"), (d(e, "hi", float) - d(e, "lo", float)) * k, f"bin {i} width")
        fig.near(n(e, "height"), count * ky, f"bin {i} height")
        fig.near(n(e, "y") + n(e, "height"), base, f"bin {i} base")
        fig.printed(f"{count:g}", around(n(e, "x") + n(e, "width") / 2, n(e, "y") - 6, n(e, "width") / 2, 4), f"bin {i} count")

    def quantile(p: float) -> float:
        need, seen = p / 100 * total, 0.0
        for e in bins:
            count, lo, hi = d(e, "count", float), d(e, "lo", float), d(e, "hi", float)
            if count and seen + count >= need:
                return lo + (need - seen) / count * (hi - lo)
            seen += count
        return float("nan")

    for e in fig.all("quantile"):
        p, v = d(e, "quantile", float), d(e, "value", float)
        fig.near(v, quantile(p), f"p{p:g}", 0.1)
        fig.near(n(e, "x1"), x0 + v * k, f"p{p:g} mark")
        fig.printed(rf"p{p:g} (= )?{round(v)}( \w+)?", lambda x, y: abs(x - n(e, "x1")) <= TOL, f"p{p:g}")
    if not {"50"} <= {d(e, "quantile") for e in fig.all("quantile")} or len(fig.all("box")) != 1:
        fig.fail("needs a median mark and one box for the middle half")
    for e in fig.all("box"):
        lo, hi = d(e, "lo", float), d(e, "hi", float)
        fig.near(lo, quantile(25), "box start", 0.1)
        fig.near(hi, quantile(75), "box end", 0.1)
        fig.near(n(e, "x"), x0 + lo * k, "box x")
        fig.near(n(e, "width"), (hi - lo) * k, "box width")
    for e in fig.all("mean"):
        mean = sum((d(b, "lo", float) + d(b, "hi", float)) / 2 * d(b, "count", float) for b in bins) / total
        fig.near(d(e, "mean", float), mean, "mean", 0.1)
        fig.near(n(e, "x1"), x0 + mean * k, "mean mark")
        fig.printed(rf"mean {math.floor(mean + 0.5)}( \w+)?", lambda x, y: abs(x - n(e, "x1")) < 20, "mean")

    def tick(x, y, t):
        v = number(t)
        return abs(x0 + v * k - x) <= TOL if y > base else x < x0 and abs(base - v * ky + 3 - y) <= TOL

    fig.unexplained(r"^(p\d+|mean)\b|^\d+$", tick)


def check_fan(fig: Figure):
    x0, dx, base, k, now = (fig.num(a) for a in ("x0", "step", "baseline", "scale", "now"))
    series = {d(e, "series"): e for e in fig.all("series")}
    bands = fig.all("band")
    fig.budget(len(bands), "bands")
    fig.budget(len(fig.all("threshold")), "limits", 0)
    if not {"actual", "median"} <= series.keys():
        fig.fail("needs an actual and a median series")
        return
    actual, median = (floats(d(series[s], "values")) for s in ("actual", "median"))
    fig.near(now, len(actual) - 1, "today")

    fig.budget(len(actual) + len(median), "time-steps")

    def at(values, first):
        return [(x0 + (first + i) * dx, base - v * k) for i, v in enumerate(values)]

    def end_label(name, value):
        fig.printed(rf"{name}\s+{value:g}", lambda x, y: x > x0 + (now + len(median)) * dx and abs(y - 3 - (base - value * k)) <= TOL, f"{name} at the right edge")

    fig.drawn(series["actual"], at(actual, 0), "actual series")
    fig.drawn(series["median"], at([actual[-1]] + median, now), "median series")
    end_label("median", median[-1])
    outer = None
    for e in bands:  # declared widest first
        name, lo, hi = d(e, "band"), floats(d(e, "lo")), floats(d(e, "hi"))
        widths = [b - a for a, b in zip(lo, hi)]
        if widths != sorted(widths):
            fig.fail(f"band {name} narrows as the forecast gets longer")
        if not all(a <= m <= b for a, m, b in zip(lo, median, hi)):
            fig.fail(f"median leaves band {name}")
        if outer and not all(a <= c and f <= b for a, b, c, f in zip(*outer, lo, hi)):
            fig.fail(f"band {name} is not inside the wider band")
        outer = (lo, hi)
        fig.drawn(e, at([actual[-1]] + hi, now) + at(lo, now + 1)[::-1], f"band {name}")
        low, high = name.split("-")
        end_label(low, lo[-1])
        end_label(high, hi[-1])
    for e in fig.all("threshold"):
        fig.near(n(e, "y1"), base - d(e, "threshold", float) * k, "threshold line")
        fig.printed(rf".*\b{d(e, 'threshold')}", lambda x, y: 0 < n(e, "y1") - y < 14, "threshold")
    if fig.root.get("data-limit") and [d(e, "threshold") for e in fig.all("threshold")] != [fig.root.get("data-limit")]:
        fig.fail("the declared limit has no line")
    fig.unexplained(r"\d", lambda x, y, t: x < x0 and abs(base - number(t) * k + 3 - y) <= TOL)


def check_value_stream(fig: Figure):
    steps, waits, x0, k = fig.all("step"), fig.all("rung"), fig.num("x0"), fig.num("scale")
    unit = fig.root.get("data-unit", "")
    fig.budget(len(steps), "steps")
    fig.budget(len(waits), "waits", 0)
    if len(waits) != len(steps) - 1:
        fig.fail(f"{len(waits)} waits between {len(steps)} steps")
    work, wait = [d(e, "value", float) for e in steps], [d(e, "value", float) for e in waits]
    fig.near(sum(work), fig.num("work"), "work total")
    fig.near(sum(wait), fig.num("wait"), "wait total")
    fig.near(fig.num("work") + fig.num("wait"), fig.num("lead"), "work plus wait")
    if any(int(d(e, "queue")) > len(waits) for e in fig.all("queue")):
        fig.fail("a thread waits in a queue that does not exist")
    fig.budget(len(fig.all("queue")), "threads", 0)
    t = 0.0
    for i, step in enumerate(steps):
        sid, x1 = d(step, "step"), x0 + t * k
        fig.near(n(step, "x"), x1, f"start of {sid}")
        fig.near(n(step, "width"), work[i] * k, f"width of {sid}")
        fig.printed(f"{work[i]:g} {unit}", lambda x, y: x1 - 1 <= x <= x1 + work[i] * k + 1 and y < n(step, "y"), f"work of {sid}")
        t += work[i]
        if i >= len(waits):
            continue
        a, b, label = x0 + t * k, x0 + (t + wait[i]) * k, waits[i]
        middle = n(step, "y") + n(step, "height") / 2
        queue = [e for e in fig.all("queue") if d(e, "queue") == str(i + 1)]
        own = [route(e.get("d", "")) for e in queue if d(e, "thread") == "own"]
        if len(own) != 1 or math.dist(own[0][0], (a, middle)) > TOL or math.dist(own[0][-1], (b, middle)) > TOL:
            fig.fail(f"the feature's thread does not span wait {i + 1}")
        others = [route(e.get("d", "")) for e in queue if d(e, "thread") != "own"]
        if any(math.dist(pts[-1], (b, middle)) > TOL or not a - TOL <= pts[0][0] <= b for pts in others):
            fig.fail(f"a thread of queue {i + 1} does not lead to the next step")
        if not apart([pts[0][1] for pts in own + others]):
            fig.fail(f"threads of queue {i + 1} run together")
        size = d(label, "queued")  # empty when nobody counted the queue: only the feature's thread is drawn
        if len(queue) != (float(size) if size else 1):
            fig.fail(f"queue {i + 1} draws {len(queue)} threads, declared {size or 'none'}")
        if "".join(label.itertext()) != f"{d(label, 'value')} {unit}" or abs(n(label, "x") - (a + b) / 2) > TOL:
            fig.fail(f"wait {i + 1} is not printed as declared, under its threads")
        if size:
            fig.printed(rf"{size} [a-z ]+", around(n(label, "x"), n(label, "y") + 20, 1, 6), f"size of queue {i + 1}")
        t += wait[i]
    axis = max((y for _, y, text in fig.texts if re.fullmatch(rf"0|\d+ {unit}", text)), default=0)
    ticks = [(x, text) for x, y, text in fig.texts if y == axis]
    if len(ticks) < 2 or any(abs(x - x0 - k * number(text.removesuffix(f" {unit}"))) > TOL for x, text in ticks):
        fig.fail("an axis tick is not at its value")
    share = 100 * fig.num("work") / fig.num("lead")
    fig.printed(rf"{fig.num('work'):g} {unit} \D*{fig.num('lead'):g} {unit} \D*{share:.0f}%\D*", lambda x, y: True, "summary")


def check_event_model(fig: Figure):
    legal = {("screen", "command"), ("command", "event"), ("event", "read"), ("read", "screen"), ("read", "command")}
    items = {d(e, "element"): e for e in fig.all("element")}
    fig.budget(len(items), "elements")
    fig.budget(len({d(e, "col") for e in items.values()}), "columns")
    rows: dict[str, set[float]] = {}
    for eid, e in items.items():
        fig.near(n(e, "x"), fig.num("x0") + d(e, "col", float) * fig.num("step"), f"{eid} column")
        rows.setdefault({"read": "command"}.get(d(e, "kind"), d(e, "kind")), set()).add(n(e, "y"))
    fig.budget(len(rows), "lanes")
    for lane, ys in rows.items():
        if len(ys) > 1:
            fig.fail(f"{lane} lane is drawn at {len(ys)} heights")
    if len(set().union(*rows.values()) if rows else ()) != len(rows):
        fig.fail("two lanes share a height")
    into = set()
    for e in fig.all("from"):
        a, b = items.get(d(e, "from")), items.get(d(e, "to"))
        if a is None or b is None:
            fig.fail(f"link {d(e, 'from')} to {d(e, 'to')} has an unknown end")
            continue
        into.add(d(e, "to"))
        fig.joins(e, a, b, f"link {d(e, 'from')} to {d(e, 'to')}")
        if (d(a, "kind"), d(b, "kind")) not in legal:
            fig.fail(f"a {d(a, 'kind')} may not lead to a {d(b, 'kind')} ({d(e, 'from')} to {d(e, 'to')})")
        if d(b, "col", float) < d(a, "col", float):
            fig.fail(f"link {d(e, 'from')} to {d(e, 'to')} goes back in time")
    for eid, e in items.items():
        if d(e, "kind") in ("event", "read") and eid not in into:
            fig.fail(f"{d(e, 'kind')} {eid} comes from nothing")


def check_bowtie(fig: Figure):
    events, threads = fig.all("event"), fig.all("path")
    if len(events) != 1:
        fig.fail(f"{len(events)} top events, needs exactly one")
        return
    cx, cy, r = (n(events[0], a) for a in ("cx", "cy", "r"))
    owners = {(side, d(e, side)) for side in ("threat", "consequence") for e in fig.all(side)}
    if any((d(e, "side"), d(e, "path")) not in owners for e in threads) or any(d(e, "barrier") not in {o[1] for o in owners} for e in fig.all("barrier")):
        fig.fail("a thread or barrier belongs to no threat or consequence")
    fig.budget(len(threads), "threads")
    attempts, leaks = 0.0, 0
    for side in ("threat", "consequence"):
        labels = fig.all(side)
        fig.budget(len(labels), f"{side}s")
        for label in labels:
            pid = d(label, side)
            lines = [route(e.get("d", "")) for e in threads if (d(e, "side"), d(e, "path")) == (side, pid)]
            paths = [e.get("d", "") for e in threads if (d(e, "side"), d(e, "path")) == (side, pid)]
            free = [abs(math.dist(pts[-1], (cx, cy)) - r) < 2.5 for pts in lines] if side == "threat" else None
            if side == "threat":
                attempts += d(label, "count", float)
                if len(lines) != d(label, "count", float) or "".join(label.itertext()) != d(label, "count"):
                    fig.fail(f"{pid} draws {len(lines)} threads, declared {d(label, 'count')}")
            else:
                if any(math.dist(pts[0], (cx, cy)) > r for pts in lines) or len(lines) != fig.num("through"):
                    fig.fail(f"{pid} does not receive every leak")
            bars = sorted((e for e in fig.all("barrier") if d(e, "barrier") == pid), key=lambda e: n(e, "x"))
            if not bars:
                fig.fail(f"{side} {pid} has no barrier; draw the gap as a weak one")
                continue
            fig.budget(len(bars), "barriers")
            if [d(e, "order") for e in bars] != [str(i + 1) for i in range(len(bars))]:
                fig.fail(f"barriers of {pid} are not drawn in order")
            stopped = 0
            for e in bars:
                x, top, bottom = bar(e)
                ends = [pts for pts in lines if 0 <= x - pts[-1][0] <= 12]
                stopped += len(ends)
                if not d(e, "stops").isdigit() or len(ends) != int(d(e, "stops")):
                    fig.fail(f"{len(ends)} threads end at a barrier of {pid}, declared {d(e, 'stops')}")
                crossings = [y for p in paths for y in crossing(p, x)]
                if any(not top < y < bottom for y in crossings + [pts[-1][1] for pts in ends]):
                    fig.fail(f"a thread of {pid} misses its barrier")
                if len(crossings) != len(lines) - stopped or not apart(crossings):
                    fig.fail(f"threads past a barrier of {pid} cannot be counted")
                if d(e, "state") not in ("ok", "weak"):
                    fig.fail(f"a barrier of {pid} has no state")
                elif bool(e.get("stroke-dasharray")) != (d(e, "state") == "weak"):
                    fig.fail(f"a barrier of {pid} is not drawn in its state")
                fig.printed(r".*[A-Za-z].*", around(x, bottom + 18, 1, 4), f"name of a barrier of {pid}")
                fig.printed(rf"stops {d(e, 'stops')}" if d(e, "state") == "ok" else r"(?!stops).+", around(x, bottom + 34, 1, 4), f"what a barrier of {pid} stops")
            left = len(lines) - stopped
            if side == "threat":
                leaks += left
                if sum(free) != left:
                    fig.fail(f"{left} threads of {pid} get through, {sum(free)} reach the event")
            else:
                if left != d(label, "count", float) or "".join(label.itertext()) != f"after {left} of {fig.num('through'):g} leaks":
                    fig.fail(f"{pid} is hit by {left} leaks, printed or declared otherwise")
    fig.near(attempts, fig.num("attempts"), "attempts")
    fig.near(leaks, fig.num("through"), "leaks")
    fig.printed(f"{leaks}", within(events[0]), "number of leaks")


def check_threads(fig: Figure):
    """A figure of countable threads: every printed count is the number of lines drawn."""
    threads, gates, tallies = fig.all("thread"), fig.all("gate"), fig.all("tally")
    tags = [set(d(e, "tags").split()) for e in threads]
    fig.budget(len(threads), "threads")
    fig.budget(len(gates), "gates")
    if len(threads) != fig.num("total"):
        fig.fail(f"{len(threads)} threads drawn, declared {fig.num('total'):g}")
    for end, name in ((0, "start"), (-1, "end")):
        ends = [route(e.get("d", ""))[end] for e in threads]
        if any(math.dist(a, b) < 4.99 for i, a in enumerate(ends) for b in ends[i + 1:]):
            fig.fail(f"threads run together at their {name}")
    for gate in gates:
        name, (x, top, bottom) = d(gate, "gate"), bar(gate)
        heights = [crossing(e.get("d", ""), x) for e in threads]
        inside = [[y for y in ys if top < y < bottom] for ys in heights]
        if [bool(ys) for ys in inside] != [d(gate, "tags") in t for t in tags]:
            fig.fail(f"gate {name} does not hold exactly its threads")
        if not apart([y for ys in inside for y in ys]):
            fig.fail(f"threads run together in gate {name}")
    sums: dict[str, float] = {}
    for e in tallies:
        count, text = d(e, "count", float), "".join(e.itertext())
        drawn = sum(d(e, "set") in t for t in tags)
        if count != drawn:
            fig.fail(f"tally {d(e, 'tally')} declares {count:g}, {drawn} threads carry it")
        if not re.search(rf"(?<!\d){count:g}(?!\d)", text):
            fig.fail(f'tally {d(e, "tally")} prints "{text}", declared {count:g}')
        sums[d(e, "of")] = sums.get(d(e, "of"), 0) + count
    if not tallies:
        fig.fail("no count is printed")
    for name, total in sums.items():
        fig.near(total, fig.num("total"), f"sum of the {name} counts")
    for e in fig.all("returns"):
        source = [t for t in threads if d(t, "thread") == d(e, "returns")]
        if len(source) != 1 or math.dist(route(source[0].get("d", ""))[-1], route(e.get("d", ""))[0]) > TOL:
            fig.fail(f"the return does not continue thread {d(e, 'returns')}")


def check_causal_loop(fig: Figure):
    names = {d(e, "var"): e for e in fig.all("var")}
    variables = set(names)
    links = {(d(e, "from"), d(e, "to")): d(e, "sign") for e in fig.all("link")}
    loops = fig.all("loop")
    fig.budget(len(variables), "variables")
    fig.budget(len(links), "links")
    fig.budget(len(loops), "loops")

    def reach(var, pt):  # distance to the name (about 7px a character) or to the stock box
        e = names[var]
        if e.tag == "rect":
            return gap(e, *pt)
        half = 3.5 * len("".join(e.itertext()))
        return math.dist((max(abs(pt[0] - n(e, "x")) - half, 0), max(abs(pt[1] - n(e, "y") + 4) - 8, 0)), (0, 0))

    signs = {d(e, "sign-of"): e for e in fig.all("sign-of")}
    for e in fig.all("link"):
        a, b, sign = d(e, "from"), d(e, "to"), signs.get(f"{d(e, 'from')}-{d(e, 'to')}")
        pts = points(e.get("d", ""))
        if sign is None or "".join(sign.itertext()) != {"plus": "+", "minus": "−"}.get(d(e, "sign")):
            fig.fail(f"link {a} to {b} does not print its sign")
        elif math.dist((n(sign, "x"), n(sign, "y")), pts[-1]) > 44:
            fig.fail(f"sign of {a} to {b} is not at its arrowhead")
        for var, pt in ((a, pts[0]), (b, pts[-1])):
            if var in names and (reach(var, pt) > 28 or min(names, key=lambda v: reach(v, pt)) != var):
                fig.fail(f"link {a} to {b} is not drawn to {var}")
    if sum(t == "delay" for _, _, t in fig.texts) != len(fig.all("delay")):
        fig.fail("delayed links and delay labels differ in number")
    used = set()
    for (a, b), sign in links.items():
        if not {a, b} <= variables:
            fig.fail(f"link {a} to {b} has an unknown end")
        if sign not in ("plus", "minus"):
            fig.fail(f"link {a} to {b} has no sign")
    for e in loops:
        lid, members = d(e, "loop"), d(e, "members").split()
        fig.printed(lid, within(e), f"badge of loop {lid}")
        pairs = list(zip(members, members[1:] + members[:1]))
        missing = [p for p in pairs if p not in links]
        if missing:
            fig.fail(f"loop {lid} is not closed: no link {' to '.join(missing[0])}")
            continue
        used.update(pairs)
        letter = "B" if sum(links[p] == "minus" for p in pairs) % 2 else "R"
        if lid[:1] != letter:
            fig.fail(f"loop {lid} has the wrong letter: its signs make it {letter}")
    for a, b in links.keys() - used:
        fig.fail(f"link {a} to {b} is in no named loop")


def inside(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def check_map(fig: Figure):
    regions = {d(e, "region"): points(d(e, "points")) for e in fig.all("region")}
    sites = {d(e, "site"): e for e in fig.all("site")}
    fig.budget(len(regions), "regions")
    fig.budget(len(sites), "sites")
    fig.budget(len(fig.all("route")), "routes", 0)
    for e in fig.all("region"):
        fig.drawn(e, regions[d(e, "region")], f"region {d(e, 'region')}")
    for sid, e in sites.items():
        if d(e, "in") not in regions or not inside(n(e, "cx"), n(e, "cy"), regions[d(e, "in")]):
            fig.fail(f"site {sid} is outside its region")
    for e in fig.all("route"):
        rid, pts, ends = d(e, "route"), points(d(e, "points")), d(e, "ends").split()
        fig.drawn(e, pts, f"route {rid}")
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if min(abs(x1 - x2), abs(y1 - y2), abs(abs(x1 - x2) - abs(y1 - y2))) > TOL:
                fig.fail(f"route {rid} turns at an angle other than 45 or 90 degrees")
        for sid, (x, y) in zip(ends, (pts[0], pts[-1])):
            if sid not in sites or abs(n(sites[sid], "cx") - x) > TOL or abs(n(sites[sid], "cy") - y) > TOL:
                fig.fail(f"route {rid} does not end at {sid}")
        if d(e, "carries") == "personal" and all(s in sites for s in ends):
            home = {d(sites[s], "in") for s in ends}
            if len(home) > 1 or not all(inside(x, y, regions[next(iter(home))]) for x, y in pts):
                fig.fail(f"route {rid} carries personal data out of its region")


def check_pid(fig: Figure):
    tags = [d(e, "tag") for e in fig.all("tag")]
    where = {d(e, "tag"): e for e in fig.all("tag")}
    fig.budget(len(tags), "items")
    for tag, e in where.items():
        if e.tag == "text":  # an end of the drawing, named in words
            continue
        if d(e, "mount"):
            for part in tag.split("-"):
                fig.printed(part, within(e), f"tag {tag}")
            if (d(e, "mount") == "panel") != any(m.tag == "line" and abs(n(m, "x1") - n(e, "cx") + n(e, "r")) <= TOL and abs(n(m, "y1") - n(e, "cy")) <= TOL for m in fig.marks):
                fig.fail(f"{tag} is not drawn where it is mounted")
        else:
            xs = [x for x, _ in points(e.get("d", ""))] or [n(e, "cx") or 0] if e.tag != "rect" else [n(e, "x") + n(e, "width") / 2]
            mid = (min(xs) + max(xs)) / 2
            fig.printed(rf"{tag}\b.*", lambda x, y: abs(x - mid) <= 1, f"tag {tag}")
    for tag in {t for t in tags if tags.count(t) > 1}:
        fig.fail(f"tag {tag} is used twice")
    pipes, signals = fig.all("pipe"), fig.all("signal")
    ids = {d(e, "pipe") for e in pipes}
    known = where | {d(e, "pipe"): e for e in pipes}
    for e in pipes + signals:
        name = d(e, "pipe") or d(e, "signal")
        for end in (d(e, "from"), d(e, "to")):
            if end not in where and end not in ids:
                fig.fail(f"{name} ends at unknown item {end}")
        if bool(e.get("stroke-dasharray")) != (e in signals):
            fig.fail(f"{name}: pipes are solid and signals are dashed")
        if e.tag == "line":
            e.set("d", f"M {e.get('x1')} {e.get('y1')} L {e.get('x2')} {e.get('y2')}")
        if d(e, "from") in known and d(e, "to") in known:  # a signal may stop at the actuator on top of a valve
            fig.joins(e, known[d(e, "from")], known[d(e, "to")], name, 28 if e in signals else 1.5)
    for e in signals:
        pts = points(e.get("d", ""))
        for end, (x, y) in ((d(e, "from"), pts[0]), (d(e, "to"), pts[-1])):
            c = where.get(end)
            if c is not None and c.tag == "circle" and abs(((n(c, "cx") - x) ** 2 + (n(c, "cy") - y) ** 2) ** 0.5 - n(c, "r")) > 1:
                fig.fail(f"signal {d(e, 'signal')} does not touch {end}")
    controllers = 0
    for tag in tags:
        letters, _, loop = tag.partition("-")
        if not re.fullmatch(r"[A-Z]{2,4}", letters) or "C" not in letters[1:]:
            continue
        controllers += 1
        sources = [d(e, "from") for e in signals if d(e, "to") == tag]
        outputs = [d(e, "to") for e in signals if d(e, "from") == tag]
        if not any(re.fullmatch(rf"{letters[0]}[ET]+-{loop}", s) for s in sources):
            fig.fail(f"controller {tag} reads no {letters[0]}T-{loop}")
        if not any(re.fullmatch(rf"{letters[0]}C?V-{loop}", o) for o in outputs):
            fig.fail(f"controller {tag} moves no {letters[0]}V-{loop}")
    fig.budget(controllers, "loops", 0)


def check_single_line(fig: Figure):
    buses = {d(e, "bus"): e for e in fig.all("volts")}
    breakers = {d(e, "breaker"): e for e in fig.all("breaker") if e.tag == "rect"}
    equipment = {d(e, "equipment"): e for e in fig.all("equipment")}
    feeders = fig.all("feeder")
    fig.budget(len(feeders), "feeders")
    fig.budget(len(buses), "busbars")
    sums = {"load": 0.0, "firm": 0.0, "variable": 0.0}
    for e in feeders:
        fid, x = d(e, "feeder"), n(e, "x1")
        bus, cut, box = buses.get(d(e, "bus")), breakers.get(d(e, "breaker")), equipment.get(fid)
        if bus is None or box is None:
            fig.fail(f"feeder {fid} is missing its busbar or equipment")
            continue
        fig.near(n(e, "y1"), n(bus, "y") + n(bus, "height"), f"feeder {fid} start at the busbar")
        fig.near(n(e, "y2"), n(box, "y"), f"feeder {fid} end at its equipment")
        fig.near(x, n(box, "x") + n(box, "width") / 2, f"feeder {fid} x")
        shown = [t for tx, ty, t in fig.texts if within(box)(tx, ty) and "kW" in t]
        m = re.match(r"(?:(\d+) × )?(\d+) kW\b", shown[0]) if shown else None
        fig.near(int(m[1] or 1) * int(m[2]) if m else float("nan"), d(e, "kw", float), f"power printed on {fid}")
        if cut is None:
            fig.fail(f"feeder {fid} has no breaker")
        elif abs(n(cut, "x") + n(cut, "width") / 2 - x) > TOL or not n(e, "y1") < n(cut, "y") < n(e, "y2"):
            fig.fail(f"breaker {d(e, 'breaker')} is not on feeder {fid}")
        if d(e, "role") not in sums:
            fig.fail(f"feeder {fid} has unknown role {d(e, 'role')}")
        else:
            sums[d(e, "role")] += d(e, "kw", float)
    fig.near(sums["load"], fig.num("load"), "sum of loads")
    fig.near(sums["firm"], fig.num("firm"), "sum of firm sources")
    fig.near(fig.num("load") - fig.num("firm"), fig.num("net"), "load less firm sources")
    if fig.num("net") > fig.num("transformer-kva"):
        fig.fail("net peak is above the transformer rating")
    summary = [float(v) for e in fig.all("role") if d(e, "role") == "summary" for v in re.findall(r"\d+", "".join(e.itertext()))]
    want = [d(e, "kw", float) for role in ("load", "firm") for e in feeders if d(e, "role") == role] + [fig.num("net"), fig.num("transformer-kva")]
    if summary != want:
        fig.fail("the summary does not print the declared numbers")
    for _, _, t in fig.texts:
        for value, unit in re.findall(r"(\d+) (kVA|V)\b", t):
            if float(value) != fig.num({"kVA": "transformer-kva", "V": "bus-v"}[unit]):
                fig.fail(f'printed "{t}" matches no declared value')
    for bid, e in breakers.items():
        fig.printed(bid, around(n(e, "x") + 28, n(e, "y") + 13, 4, 2), f"breaker {bid}")


def check_quantum(fig: Figure):
    wires = {int(d(e, "qubit")): n(e, "y1") for e in fig.all("qubit")}
    gates = sorted(fig.all("gate"), key=lambda e: d(e, "col", float))
    fig.budget(len(gates), "gates")
    fig.budget(len(wires), "qubits")
    fig.budget(len({d(e, "col") for e in gates}), "columns")
    ends = {int(d(e, "qubit")): n(e, "x2") for e in fig.all("qubit")}
    dots = {(n(e, "cx"), n(e, "cy")) for e in fig.marks if e.tag == "circle" and not d(e, "gate")}
    fig.near(len(wires), fig.num("qubits"), "number of qubits")
    busy: set[tuple[float, int]] = set()
    measured: dict[int, float] = {}
    for e in gates:
        gate, col, target = d(e, "gate"), d(e, "col", float), int(d(e, "target"))
        x, y = (n(e, "cx"), n(e, "cy")) if e.tag == "circle" else (n(e, "x") + n(e, "width") / 2, n(e, "y") + n(e, "height") / 2)
        fig.near(x, fig.num("x0") + col * fig.num("step"), f"{gate} in column {col:g} x")
        fig.near(y, wires.get(target, float("nan")), f"{gate} in column {col:g} wire")
        control = d(e, "control")
        if ends.get(target, 0) < x - TOL:
            fig.fail(f"wire {target} stops before {gate} in column {col:g}")
        if gate not in ("CX", "M"):
            fig.printed(gate, within(e), f"{gate} in column {col:g}")
        if control:
            dot = (x, wires.get(int(control)))
            if dot not in dots:
                fig.fail(f"{gate} in column {col:g} has no dot on qubit {control}")
            dots.discard(dot)
        span = range(min(target, int(control)), max(target, int(control)) + 1) if control else [target]
        for q in span:
            if (col, q) in busy:
                fig.fail(f"two gates meet on qubit {q} in column {col:g}")
            busy.add((col, q))
        if target in measured:
            fig.fail(f"{gate} acts on qubit {target} after it was measured")
        if gate == "M":
            measured[target] = col
        elif control and gate != "CX" and int(control) not in measured:
            fig.fail(f"{gate} depends on bit {control} before it is measured")
    if dots:
        fig.fail("a control dot belongs to no gate")


CHECKS = {"trace": check_trace, "flame": check_flame, "distribution": check_distribution, "fan": check_fan, "value-stream": check_value_stream,
          "event-model": check_event_model, "bowtie": check_bowtie, "causal-loop": check_causal_loop, "schematic-map": check_map, "pid": check_pid,
          "single-line": check_single_line, "quantum-circuit": check_quantum, "threads": check_threads}
TYPE_IDS = [{"fan": "fan-chart", "threads": "flowchart-threads"}.get(key, key) for key in CHECKS]

EXTRA = {"example-pattern-multi-agent": "threads"}  # single light pages that carry a contract


def check_text(text: str, expect: str | None = None) -> list[str]:
    """Findings for one HTML page. ``expect`` names the contract the page must carry."""
    svgs = re.findall(r"<svg\b.*?</svg>", text, re.S)
    try:
        roots = [ET.fromstring(re.sub(r'\sxmlns="[^"]+"', "", svg, count=1)) for svg in svgs]
    except ET.ParseError as error:
        return [f"svg does not parse: {error}"]
    errors, found = [], set()
    for group in (g for svg in roots for g in svg.iter("g")):
        for key, check in CHECKS.items():
            if group.get(f"data-{key}") is not None:
                found.add(key)
                fig = Figure(group, key)
                try:
                    check(fig)
                except (ValueError, IndexError, TypeError, KeyError, ZeroDivisionError) as error:
                    fig.fail(f"{key} declaration is incomplete: {error}")
                errors += fig.errors
    if not found or (expect and expect not in found):
        errors.append(f"no {expect or 'known'} type contract found (expected a <g data-...> group)")
    return errors


def expected_contract(name: str) -> str | None:
    """The contract an example must carry, from its file name."""
    stem = re.sub(r"(-dark|-full)?\.html$", "", name)
    return ({f"example-{t}": key for t, key in zip(TYPE_IDS, CHECKS)} | EXTRA).get(stem)


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip())
        return 2
    paths = [ASSETS / f"example-{t}{v}.html" for t in TYPE_IDS for v in ("", "-dark", "-full")] + [ASSETS / f"{stem}.html" for stem in EXTRA] if argv == ["--all"] else [Path(a) for a in argv]
    bad = 0
    for path in paths:
        errors = check_text(path.read_text(encoding="utf-8"), expected_contract(path.name)) if path.exists() else ["file is missing"]
        bad += bool(errors)
        for error in errors:
            print(f"FAIL {path.name}: {error}")
    print(f"{'FAIL' if bad else 'OK'} type contracts: {len(paths)} file(s) checked, {bad} with findings")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
