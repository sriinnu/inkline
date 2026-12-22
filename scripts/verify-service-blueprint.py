#!/usr/bin/env python3
"""Check that a service blueprint's cells sit where their layer and stage say.

A stage header is a rect with data-stage; a cell is a rect with data-stage and
data-name inside a data-blueprint-layer group; the line of visibility is a line
with data-role="visibility". A wrong row or column still renders, so layer
order, the line, the column grid, the census, the one focal cell and the printed
names are all read against those declarations.

    python scripts/verify-service-blueprint.py --all | FILE...
"""
from __future__ import annotations

import re
import sys
from importlib import import_module
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

colour = import_module("verify-dumbbell")  # its composite() and contrast()

LAYERS = ("evidence", "customer", "frontstage", "backstage", "support")  # top to bottom
REQUIRED = ("customer", "frontstage", "backstage")
ABOVE_LINE, BELOW_LINE = LAYERS[:3], LAYERS[3:]
MAX_STAGES = 6
SLACK = 2.0  # px
RULE_LINES = ("visibility", "interaction", "internal-interaction")

_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_SIZE = re.compile(r"(?:^|[{;}])\s*(width|height)\s*:", re.I)
_PAINT = re.compile(r"(?:^|;)\s*(opacity|stroke-opacity|stroke|stroke-width|display|visibility)\s*:", re.I)
_RGBA = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)", re.I)
_HEX = re.compile(r"#([0-9a-f]{3}|[0-9a-f]{6})", re.I)
_QUOTED = re.compile(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""")
_PSEUDO = re.compile(r"::?([\w-]+)\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)")


class Cell(NamedTuple):
    tag: cc.Tag
    layer: str
    stage: str
    name: str
    x: float
    y: float
    w: float
    h: float

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def focal(self) -> bool:
        return self.tag.get("data-focal", "").lower() == "true"

    def __str__(self) -> str:
        return f"{self.layer} cell {self.name!r}"


class Column(NamedTuple):
    tag: cc.Tag
    stage: str
    x: float
    w: float

    @property
    def right(self) -> float:
        return self.x + self.w


def claims(page: cc.Page) -> bool:
    return True  # only ever given blueprints; --all selects them by name


def layer_of(tag: cc.Tag) -> str | None:
    return next((t.get("data-blueprint-layer") for t in (tag, *tag.above()) if t.get("data-blueprint-layer")), None)


def read(page: cc.Page, report) -> tuple[list[Column], list[Cell]]:
    columns, cells = [], []
    for tag in page.all("rect", having="data-stage"):
        stage, name = tag.get("data-stage"), tag.get("data-name")
        x, y, w, h = (tag.num(k) for k in ("x", "y", "width", "height"))
        if x is None or w is None or w <= 0:
            report(tag, f"the mark for stage {stage!r} has no finite x and positive width")
        elif name is None:
            columns.append(Column(tag, stage, x, w))
        elif y is None or h is None or h <= 0:
            report(tag, f"cell {name!r} has no finite y and positive height")
        elif layer_of(tag) is None:
            report(tag, f"cell {name!r} is not inside a data-blueprint-layer group, so its row is undeclared")
        else:
            cells.append(Cell(tag, layer_of(tag), stage, name, x, y, w, h))
    return columns, cells


# --- rows -------------------------------------------------------------------


def layer_order(cells: list[Cell], report) -> None:
    rows: dict[str, list[Cell]] = {}
    for cell in cells:
        rows.setdefault(cell.layer, []).append(cell)
    for layer in rows:
        if layer not in LAYERS:
            report(rows[layer][0].tag, f"data-blueprint-layer={layer!r} is not one of {', '.join(LAYERS)}")
    for layer in REQUIRED:
        if layer not in rows:
            report(None, f"layer order: there is no {layer} row")
    declared = [layer for layer in LAYERS if layer in rows]
    drawn = sorted((layer for layer in rows if layer in LAYERS), key=lambda k: min(c.y for c in rows[k]))
    if drawn != declared:
        report(None, f"layer order: the rows are drawn {', '.join(drawn)} from the top; "
                     f"they must run {', '.join(declared)}")
        return
    for upper, lower in zip(declared, declared[1:]):
        top = min(c.y for c in rows[lower])
        for cell in rows[upper]:
            if cell.bottom > top + SLACK:
                report(cell.tag, f"layer order: {cell} ends at y={cell.bottom:g}, "
                                 f"inside the {lower} row that starts at y={top:g}")


# --- the line of visibility -------------------------------------------------


def paint(text: str) -> tuple[str, float] | None:
    """(#rrggbb, alpha) for a hex or rgba() colour, else None."""
    text = text.strip()
    if hit := _HEX.fullmatch(text):
        digits = hit[1].lower()
        return "#" + (digits if len(digits) == 6 else "".join(c * 2 for c in digits)), 1.0
    hit = _RGBA.fullmatch(text)
    if not hit or (alpha := cc.num(hit[4])) is None:
        return None
    return "#" + "".join(f"{min(int(v), 255):02x}" for v in hit.groups()[:3]), alpha


def shown(line: cc.Tag, paper: str) -> tuple[str | None, str]:
    """The opaque colour the browser paints, or None and why it cannot be measured."""
    if hit := _PAINT.search(_COMMENT.sub(" ", line.get("style", ""))):
        return None, f"its inline style sets {hit[1].lower()}; use attributes so contrast can be measured"
    if (line.get("display", "").strip().lower() == "none"
            or line.get("visibility", "").strip().lower() in ("hidden", "collapse")):
        return None, "it is hidden by display or visibility"
    if "stroke-width" in line and not (line.num("stroke-width") or 0) > 0:
        return None, f"stroke-width={line.get('stroke-width')!r} draws nothing"
    base = paint(line.get("stroke", ""))
    if base is None:
        return None, f"stroke={line.get('stroke')!r} is not a hex or rgba() colour"
    ink, alpha = base
    for key in ("stroke-opacity", "opacity"):
        if key in line:
            value = line.num(key)
            if value is None or not 0 <= value <= 1:
                return None, f"{key}={line.get(key)!r} is not a number from 0 to 1"
            alpha *= value
    return colour.composite(ink, alpha, paper), ""


def visibility(page: cc.Page, columns: list[Column], cells: list[Cell], report) -> None:
    lines = [t for t in page.all("line") if t.get("data-role") == "visibility"]
    if len(lines) != 1:
        report(None, f'visibility: found {len(lines)} lines with data-role="visibility"; there must be exactly one')
    if not lines:
        return
    line = lines[0]
    x1, x2, y1, y2 = (line.num(k) for k in ("x1", "x2", "y1", "y2"))
    if None in (x1, x2, y1, y2):
        report(line, "visibility: the line lacks finite x1, x2, y1 and y2")
        return
    if abs(y1 - y2) > 1:
        report(line, f"visibility: the line runs from y={y1:g} to y={y2:g}; it must be horizontal")
    y = (y1 + y2) / 2
    if columns:
        left, right = min(c.x for c in columns), max(c.right for c in columns)
        if min(x1, x2) > left + SLACK or max(x1, x2) < right - SLACK:
            report(line, f"visibility: the line covers x={min(x1, x2):g} to {max(x1, x2):g} "
                         f"and must span the stages, x={left:g} to {right:g}")
    front = [c.bottom for c in cells if c.layer == "frontstage"]
    back = [c.y for c in cells if c.layer == "backstage"]
    if front and back and not max(front) - SLACK <= y <= min(back) + SLACK:
        report(line, f"visibility: the line is at y={y:g}; it must lie between the frontstage bottom "
                     f"(y={max(front):g}) and the backstage top (y={min(back):g})")
    for cell in cells:
        if cell.layer in ABOVE_LINE and cell.bottom > y + SLACK:
            report(cell.tag, f"visibility: {cell} reaches y={cell.bottom:g}, below the line at y={y:g}")
        elif cell.layer in BELOW_LINE and cell.y < y - SLACK:
            report(cell.tag, f"visibility: {cell} starts at y={cell.y:g}, above the line at y={y:g}")
    paper = re.search(r"--color-paper\s*:\s*(#[0-9a-fA-F]{6})", page.live)
    if not paper:
        report(line, "visibility: the file declares no --color-paper, so the line's contrast is unknown")
        return
    seen, why = shown(line, paper[1].lower())
    if seen is None:
        report(line, f"visibility: {why}")
    elif (ratio := colour.contrast(seen, paper[1].lower())) < 3:
        report(line, f"visibility: the line's contrast is {ratio:.3f}:1 on paper; WCAG 1.4.11 asks 3:1")


# --- columns ----------------------------------------------------------------


def grid(columns: list[Column], cells: list[Cell], report) -> None:
    if not columns:
        report(None, "stage grid: no rect declares a stage header (data-stage without data-name)")
        return
    stages: dict[str, Column] = {}
    for column in columns:
        if stages.setdefault(column.stage, column) is not column:
            report(column.tag, f"stage grid: a second header declares stage {column.stage!r}")
    ordered = sorted(stages.values(), key=lambda c: c.x)
    if len(ordered) > MAX_STAGES:
        report(None, f"budget: {len(ordered)} stages are drawn; at most {MAX_STAGES} stages fit one blueprint")
    widths = sorted({round(c.w, 4) for c in ordered})
    if len(widths) > 1:
        report(None, f"stage grid: column widths must be equal; the headers are {widths} wide")
    gutters = [round(b.x - a.right, 4) for a, b in zip(ordered, ordered[1:])]
    if len(set(gutters)) > 1:
        report(None, f"stage grid: gutters must be equal; they are {gutters}")
    if any(g < 0 for g in gutters):
        report(None, f"stage grid: columns overlap; the gutters are {gutters}")
    for cell in cells:
        column = stages.get(cell.stage)
        if column is None:
            report(cell.tag, f"stage grid: {cell} declares stage {cell.stage!r}, which has no header")
            continue
        if abs(cell.x - column.x) > SLACK:
            report(cell.tag, f"stage grid: {cell} is at x={cell.x:g}; its stage column is at x={column.x:g}")
        if cell.x + cell.w > column.right + SLACK:
            report(cell.tag, f"stage grid: {cell} ends at x={cell.x + cell.w:g}, "
                             f"past its stage column, which ends at x={column.right:g}")


def census(columns: list[Column], cells: list[Cell], report) -> None:
    held: dict[tuple, Cell] = {}
    for cell in cells:
        if held.setdefault((cell.layer, cell.stage), cell) is not cell:
            report(cell.tag, f"census: a second {cell.layer} cell is drawn for stage {cell.stage!r}")
    for stage in dict.fromkeys(c.stage for c in sorted(columns, key=lambda c: c.x)):
        for layer in REQUIRED:
            cell = held.get((layer, stage))
            if cell is None:
                report(None, f"census: stage {stage!r} has no {layer} cell; "
                             "where nothing happens, draw one named — or Not applicable")
            elif not cell.name.strip():
                report(cell.tag, f"census: the {layer} cell of stage {stage!r} has a blank data-name")


# --- what the reader sees ---------------------------------------------------


def fills(rect: cc.Tag) -> list[str]:
    values = [rect.get(k) for k in ("fill", "stroke") if k in rect]
    for declaration in rect.get("style", "").split(";"):
        prop, _, value = declaration.partition(":")
        if prop.strip().lower() in ("fill", "stroke"):
            values.append(value.strip())
    return values


def focal(page: cc.Page, cells: list[Cell], report) -> None:
    """The accent is what the reader sees, so it counts whatever data-focal says."""
    chosen = [c for c in cells if c.focal]
    if len(chosen) > 1:
        report(chosen[1].tag, f"focal: {len(chosen)} cells set data-focal; at most one may")
    rows = [r for r in page.all("rect") if layer_of(r)]
    accents = set(re.findall(r"--color-accent\s*:\s*(#[0-9a-fA-F]{6})", page.live.lower())[:1])
    for rect in rows:
        if rect.get("data-focal", "").lower() == "true":
            accents |= {p[0] for p in map(paint, fills(rect)) if p and p[0] != "#ffffff"}
    spots = {(c.x, c.y) for c in chosen}
    for rect in rows:
        name, spot = rect.get("data-name"), (rect.num("x"), rect.num("y"))
        if rect.get("data-focal", "").lower() == "true" or (name is None and spot in spots):
            continue  # the focal cell, or the underlay beneath it
        for value in fills(rect):
            if cc.ACCENT.search(value) or (paint(value) or ("",))[0] in accents:
                mark = f"cell {name!r}" if name is not None else f"the rect at x={spot[0]}, y={spot[1]}"
                report(rect, f"focal: {mark} is painted with the accent ({value}) but is not the data-focal cell")
                break


def printed_names(page: cc.Page, cells: list[Cell], report) -> None:
    labels = [(t.num("x"), t.num("y"), " ".join(t.words.split())) for t in page.all("text")]
    for cell in cells:
        inside = " ".join(words for x, y, words in labels if x is not None and y is not None
                          and cell.x - 1 <= x <= cell.x + cell.w + 1 and cell.y - 1 <= y <= cell.bottom + 6)
        if cell.name not in inside:
            report(cell.tag, f"printed: {cell} declares that name but its box prints {inside!r}")


# --- marks moved or resized behind the attributes ---------------------------


def bound(tag: cc.Tag) -> str | None:
    if tag.name == "rect" and "data-name" in tag:
        return f"cell {tag.get('data-name')!r}"
    if tag.name == "rect" and "data-stage" in tag:
        return f"the stage header {tag.get('data-stage')!r}"
    if tag.name == "text":
        return f"the text {tag.words!r}"
    if tag.name == "line" and tag.get("data-role") in RULE_LINES:
        return f"the {tag.get('data-role')} line"
    return None


def split(text: str, separators: str) -> list[str]:
    """Split on separators that are not inside parentheses."""
    parts, depth = [""], 0
    for char in text:
        depth += (char == "(") - (char == ")")
        if depth == 0 and char in separators:
            parts.append("")
        else:
            parts[-1] += char
    return [p.strip() for p in parts if p.strip()]


def reaches(selectors: str, rects: list[cc.Tag]) -> bool:
    """Can one of these selectors style one of these rects? When unsure, yes."""
    # Quoted and bracketed text is data: the "#fff" in [fill="#fff"] is no id.
    bare = re.sub(r"\[[^\]]*\]", "[]", _QUOTED.sub("", selectors))
    for selector in split(bare, ","):
        subject = split(selector, " >+~\t\r\n")[-1]
        choices = [arg for kind, arg in _PSEUDO.findall(subject) if kind in ("is", "where", "matches", "-webkit-any", "-moz-any")]
        subject = _PSEUDO.sub("", subject)
        element = re.match(r"[A-Za-z][\w-]*", subject)
        if element and element[0].lower() != "rect" or not all(reaches(c, rects) for c in choices):
            continue
        classes, ids = set(re.findall(r"\.([\w-]+)", subject)), set(re.findall(r"#([\w-]+)", subject))
        if any(classes <= set(r.get("class", "").split()) and ids <= {r.get("id")} for r in rects):
            return True
    return False


def resized(page: cc.Page, report) -> None:
    """CSS width or height redraws a rect at a size its attributes do not state."""
    rects = page.all("rect", having="data-stage")
    for rect in rects:
        if hit := _SIZE.search(_COMMENT.sub(" ", rect.get("style", ""))):
            report(rect, f"{bound(rect)} sets its size in CSS (inline {hit[1].lower()}); "
                         "state width and height as attributes")
    for sheet in page.all("style"):
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", _COMMENT.sub(" ", sheet.text)):
            if (hit := _SIZE.search(body)) and reaches(selectors, rects):
                report(sheet, f"the stylesheet rule `{selectors.strip()}` sets {hit[1].lower()}, which can "
                              "resize a cell or stage header; state sizes as attributes")


def inspect(page: cc.Page, report: cc.Report) -> None:
    cc.drift(page, report, bound)
    resized(page, report)
    columns, cells = read(page, report)
    if not cells:
        report(None, "no rect declares both data-stage and data-name inside a layer, so there is no blueprint to check")
        return
    layer_order(cells, report)
    visibility(page, columns, cells, report)
    grid(columns, cells, report)
    census(columns, cells, report)
    focal(page, cells, report)
    printed_names(page, cells, report)


def main(argv: list[str]) -> int:
    if argv == ["--all"]:
        argv = [str(p) for p in sorted(cc.EXAMPLES.glob("example-service-blueprint*.html"))]
    return cc.run("service blueprint", claims, inspect, "every cell on its own layer and stage", argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
