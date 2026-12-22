#!/usr/bin/env python3
"""Check that a bump chart draws the ranks it declares.

Each series is `<path data-series data-ranks d>`: straight absolute M/L
segments, one vertex and one dot per snapshot. Labels are <text data-series
data-end="first|last" data-role="name|rank">, snapshot captions <text
data-axis="0.." data-state>. Every vertex sits on one rank grid, and each
snapshot ranks its series 1 to N. The layout rules are in
references/type-line.md, "Bump chart".

    verify-bump.py FILE...   |   verify-bump.py --all
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

EXACT = 0.01    # px: ranks are ordinal, so only float formatting is forgiven
PX = 0.5        # px a caption may sit off its column
BASELINE = 3.5  # px a label's baseline sits below its vertex
SNAPSHOTS, SERIES = (3, 6), (4, 8)
ENDS = {"first": 0, "last": -1}
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?", re.I)
COMMAND = re.compile(r"[achlmqstvz]", re.I)
# A path's shape as a CSS property, which chartcheck does not list.
SHAPE = re.compile(r"(?:^|[{;}])\s*(?:-\w+-)?(d)\s*:", re.I)


class Series:
    def __init__(self, tag: cc.Tag, ranks: list[int], points: list[tuple]):
        self.tag, self.name = tag, tag.get("data-series")
        self.ranks = ranks
        self.xs, self.ys = [x for x, _ in points], [y for _, y in points]
        self.focal = bool(cc.ACCENT.search(tag.get("stroke", "")))


def claims(page: cc.Page) -> bool:
    return (page.path.name.startswith("example-bump") or page.mentions("data-ranks")
            or page.says("bump chart"))


def vertices(d: str) -> tuple[list[str], list[tuple]] | None:
    """(commands, points), or None for path data that cannot be read."""
    # Numbers go first, so the `e` of 4.4e2 is not taken for a command.
    if COMMAND.sub("", NUMBER.sub("", d)).strip(" \t\r\n\f,"):
        return None
    values = [cc.num(n) for n in NUMBER.findall(d)]
    if not values or len(values) % 2 or None in values:
        return None
    return COMMAND.findall(d), list(zip(values[::2], values[1::2]))


def read_path(tag: cc.Tag) -> Series | str:
    """The series a path declares, or what is wrong with it."""
    name, declared = tag.get("data-series"), tag.get("data-ranks")
    if declared is None:
        return f"series {name!r} declares data-series but no data-ranks"
    try:
        ranks = [int(part) for part in declared.split(",")]
    except ValueError:
        return f"series {name!r} has data-ranks={declared!r}; a rank is not a rank unless it is a whole number"
    read = vertices(tag.get("d", ""))
    if read is None:
        return f"series {name!r} has a path this checker cannot read"
    commands, points = read
    drawn = "/".join(commands)
    if any(c.islower() for c in commands):
        return f"series {name!r} uses relative path commands ({drawn}); write absolute M and L"
    if commands != ["M"] + ["L"] * (len(points) - 1):
        return f"series {name!r} draws {drawn}; snapshots are joined by straight segments only (M then L)"
    if len(points) != len(ranks):
        return f"series {name!r} declares {len(ranks)} ranks but draws {len(points)} points"
    return Series(tag, ranks, points)


def read_series(page: cc.Page, report: cc.Report) -> list[Series]:
    found = []
    for tag in page.all("path"):
        if "data-series" in tag:
            series = read_path(tag)
            if isinstance(series, str):
                report(tag, series)
            else:
                found.append(series)
        elif "data-ranks" in tag:
            report(tag, "a <path> declares data-ranks but no data-series")
    return found


def check_movement(page: cc.Page, report: cc.Report) -> None:
    def bound(tag: cc.Tag) -> str | None:
        if tag.name == "path" and "data-series" in tag:
            return f"series {tag.get('data-series')!r}"
        if tag.name == "text" and ("data-series" in tag or "data-axis" in tag):
            return f"the label {tag.words[:20]!r}"
        if tag.name == "circle":
            return f"the dot at ({tag.get('cx')}, {tag.get('cy')})"
        return None

    cc.drift(page, report, bound)
    styled = [(tag, t.get("style", "")) for tag in page.tags if bound(tag) for t in (tag, *tag.above())]
    for where, css in styled + [(sheet, sheet.text) for sheet in page.all("style")]:
        if SHAPE.search(re.sub(r"/\*.*?\*/", " ", css, flags=re.S)):
            report(where, "a style sets `d`, which redraws a checked path; remove it")


def check_columns(series: list[Series], report: cc.Report) -> None:
    first = series[0]
    xs = [round(x, 3) for x in first.xs]
    drawn = "/".join(f"{x:g}" for x in xs)
    if sorted(set(xs)) != xs:
        report(first.tag, f"series {first.name!r} visits columns at x={drawn}, which does not strictly increase")
        return
    for s in series[1:]:
        if [round(x, 3) for x in s.xs] != xs:
            report(s.tag, f"series {s.name!r} visits columns at x={'/'.join(f'{x:g}' for x in s.xs)}, "
                          f"not {drawn}; every series must visit the same snapshots")


def check_grid(series: list[Series], report: cc.Report) -> None:
    grid = cc.Scale((rank, y) for s in series for rank, y in zip(s.ranks, s.ys))
    if not grid.usable or grid.slope < 0:
        report(None, "no downward rank grid fits the vertices: rank 1 belongs at the top, "
                     "each further rank one fixed step lower")
        return
    for s in series:
        for rank, y in zip(s.ranks, s.ys):
            if rank < 1:
                report(s.tag, f"series {s.name!r} declares rank {rank}; ranks count from 1")
            elif abs(y - grid.at(rank)) > EXACT:
                report(s.tag, f"series {s.name!r} draws rank {rank} at y={y:g}, "
                              f"but the figure's grid puts that rank at y={grid.at(rank):g}")
    for column in range(len(series[0].ranks)):
        holders: dict[int, list] = {}
        for s in series:
            if column < len(s.ranks):
                holders.setdefault(s.ranks[column], []).append(s.name)
        for rank, names in sorted(holders.items()):
            if len(names) > 1:
                report(None, f"snapshot {column + 1} ranks {' and '.join(map(repr, names))} all #{rank}; "
                             "apply the tie-break so one series holds each rank")
        for rank in range(1, len(series) + 1):
            if rank not in holders:
                report(None, f"snapshot {column + 1} has no series at rank #{rank} of {len(series)}")


def check_marks(series: list[Series], page: cc.Page, report: cc.Report) -> None:
    """Dots, and the two focus cues: accent with weight 2.4 and larger dots."""
    dots = [(c.num("cx"), c.num("cy"), c.num("r")) for c in page.all("circle")]
    dots = [d for d in dots if None not in d]
    focal = sum(s.focal for s in series)
    if focal != 1:
        report(None, f"{focal} series carry the accent stroke; it marks exactly one editorially focal series")
    for s in series:
        kind = "focal" if s.focal else "non-focal"
        width, radius = (2.4, 4) if s.focal else (1.2, 3)
        if s.tag.num("stroke-width") != width:
            report(s.tag, f"series {s.name!r} has stroke-width={s.tag.get('stroke-width')} but a {kind} "
                          f"series takes {width:g}; weight is a focus cue")
        for rank, x, y in zip(s.ranks, s.xs, s.ys):
            radii = [r for cx, cy, r in dots if abs(cx - x) <= EXACT and abs(cy - y) <= EXACT]
            if not radii:
                report(s.tag, f"series {s.name!r} has no dot at its rank-{rank} vertex ({x:g},{y:g})")
            elif radius not in radii:
                report(s.tag, f"series {s.name!r} has a dot of r={radii[0]:g} at ({x:g},{y:g}), but a {kind} "
                              f"series takes r={radius}; dot size is a focus cue")


def check_label(tag: cc.Tag, series: list[Series], own: Series, end: str, report: cc.Report) -> None:
    """One label: outboard of its end, on its own row, saying what it is bound to."""
    at, role = ENDS[end], tag.get("data-role")
    what = f"the {end} {role} label for series {own.name!r}"
    x, y = tag.num("x"), tag.num("y")
    if x > own.xs[at] + EXACT if end == "first" else x < own.xs[at] - EXACT:
        report(tag, f"{what} is drawn at x={x:g}, inboard of the {end} endpoint at x={own.xs[at]:g}")
    distance = abs(y - own.ys[at] - BASELINE)
    for other in series:
        if other.name != own.name and abs(y - other.ys[at] - BASELINE) < distance:
            report(tag, f"{what} is drawn at y={y:g}, nearer {other.name!r}'s endpoint than its own")
            break
    words = tag.words
    if role == "name" and words != own.name:
        report(tag, f"a name label bound to series {own.name!r} reads {words!r}")
    elif role == "rank":
        shown = re.fullmatch(r"#(\d+)", words)
        if not shown:
            report(tag, f"series {own.name!r} prints its {end} rank as {words!r}; write '#' and the rank")
        elif int(shown[1]) != own.ranks[at]:
            report(tag, f"series {own.name!r} prints {end} rank {words!r} but declares rank {own.ranks[at]}")


def check_labels(series: list[Series], page: cc.Page, report: cc.Report) -> None:
    by_name = {s.name: s for s in series}
    seen, gutters = set(), {}
    for tag in page.all("text", having="data-series"):
        name, end, role = key = tuple(tag.get(k) for k in ("data-series", "data-end", "data-role"))
        if key in seen:
            report(tag, f"a second {end} {role} label for series {name!r}")
            continue
        seen.add(key)
        unplaced = [a for a in ("x", "y") if tag.num(a) is None]
        if name not in by_name:
            report(tag, f"a {role} label names series {name!r}, which no path declares")
        elif end not in ENDS:
            report(tag, f"label for series {name!r} has data-end={end!r}; use 'first' or 'last'")
        elif unplaced:
            report(tag, f"the {end} {role} label for series {name!r} has no readable {' or '.join(unplaced)}, "
                        "so the browser draws it at 0")
        else:
            gutters.setdefault((end, str(role)), []).append(tag)
            check_label(tag, series, by_name[name], end, report)

    for s in series:
        for end in ENDS:
            for role in ("name", "rank"):
                if (s.name, end, role) not in seen:
                    report(s.tag, f"series {s.name!r} prints no {end} {role} label")

    # Labels of one end and role form a column. The figure sets its x by majority.
    for (end, role), tags in sorted(gutters.items()):
        tally = Counter(t.num("x") for t in tags)
        gutter = max(sorted(tally), key=tally.get)
        for tag in tags:
            if abs(tag.num("x") - gutter) > EXACT:
                report(tag, f"the {end} {role} label for series {tag.get('data-series')!r} is drawn at "
                            f"x={tag.num('x'):g}, off the x={gutter:g} gutter its peers share")


def check_captions(series: list[Series], page: cc.Page, report: cc.Report) -> None:
    columns = series[0].xs
    seen: dict[int, cc.Tag] = {}
    for tag in page.all("text", having="data-axis"):
        axis = tag.get("data-axis")
        if not re.fullmatch(r"\d+", axis) or int(axis) >= len(columns):
            report(tag, f"a snapshot caption has data-axis={axis!r}, not a column index 0..{len(columns) - 1}")
        elif int(axis) in seen:
            report(tag, f"a second caption for snapshot {int(axis) + 1}")
        else:
            seen[int(axis)] = tag
    for index, column in enumerate(columns):
        number = index + 1
        tag = seen.get(index)
        if tag is None:
            report(None, f'no caption for snapshot {number} (data-axis="{index}")')
            continue
        words, state = tag.words, tag.get("data-state")
        if tag.num("x") is None or abs(tag.num("x") - column) > PX:
            report(tag, f"the caption for snapshot {number} ({words[:20]!r}) is drawn at x={tag.get('x')} "
                        f"but its column is at x={column:g}")
        if state is None:
            report(tag, f"the caption for snapshot {number} ({words[:20]!r}) has no data-state")
        elif words != state:
            report(tag, f"the caption for snapshot {number} reads {words[:20]!r} but declares data-state={state!r}")
    shown = [tag.words for tag in seen.values()]
    if len(shown) == len(columns) and len(set(shown)) < len(shown):
        report(None, "two snapshot captions read the same")


def inspect(page: cc.Page, report: cc.Report) -> None:
    series = read_series(page, report)
    if len(series) < 2:
        report(None, f"presents as a bump chart but declares {len(series)} verifiable series; each needs a <path> "
                     "with data-series, data-ranks and straight M/L path data")
        return
    for what, count, (low, high) in (("series", len(series), SERIES), ("snapshots", len(series[0].xs), SNAPSHOTS)):
        if not low <= count <= high:
            report(None, f"{count} {what}, outside the budget of {low}-{high}")
    check_movement(page, report)
    check_columns(series, report)
    check_grid(series, report)
    check_marks(series, page, report)
    check_labels(series, page, report)
    check_captions(series, page, report)


if __name__ == "__main__":
    sys.exit(cc.run("bump chart", claims, inspect, "every vertex on one rank grid and every label matches it"))
