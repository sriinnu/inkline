#!/usr/bin/env python3
"""Check that a treemap's areas are the shares its cells declare.

Area is the only encoding, so each cell states its share and is measured
against it in relative terms: a slip that is noise on a 59% cell is a quarter
of a 0.5% one. Labels and information marks must stay inside their cell.

    <rect data-share="18.29" x y width height rx="2"/>   one per cell, may sit
    <rect x y width height rx="2" fill="paper"/>          on a mask of equal size

Text width is estimated from the font size, rounded up, so no browser is needed.

    python scripts/verify-treemap.py --all | FILE...
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

# Advance per character in em, measured on IBM Plex in Chromium and rounded up.
MONO, SANS, WIDE, ASCENT = 0.62, 0.60, 1.00, 0.74
AREA_PERCENT = 8.0   # relative; a 4px grid cannot do much better on a sliver
TOTAL = (99.0, 101.0)
# An undeclared rx=2 rect counts as a cell only between these sizes.
SMALLEST_AREA, WIDEST, TALLEST = 400.0, 900.0, 460.0
SLACK = 1.0
MARK_SLACK = 0.01


def claims(page: cc.Page) -> bool:
    """A file named on the command line is checked unless it is another type's example."""
    name = page.path.name
    return name.startswith("example-treemap") or not name.startswith("example-") or page.says("treemap")


def estimated_advance(text: str, mono: bool) -> float:
    """Width in em. Accents that stack add nothing; CJK glyphs are a full em."""
    return sum(WIDE if unicodedata.east_asian_width(c) in "WF" else MONO if mono else SANS
               for c in text if unicodedata.category(c) not in ("Mn", "Me"))


class Cell:
    def __init__(self, tag: cc.Tag, box: tuple):
        self.tag = tag
        self.x, self.y, self.w, self.h = box
        self.area = self.w * self.h
        self.share: float | None = None
        self.wrong: list[str] = []
        self.rects: list[cc.Tag] = []
        self.words: list[str] = []
        self.name = f"cell {self.w:g}x{self.h:g} at {self.x:g},{self.y:g}"

    def declare(self, tag: cc.Tag) -> None:
        self.rects.append(tag)
        if "data-share" not in tag:
            return
        share = tag.num("data-share")
        if share is None:
            self.wrong.append(f"data-share {tag.get('data-share')!r} is not a finite number")
        elif not 0 < share <= 100:
            self.wrong.append(f"data-share {share:g} is not above 0 and at most 100")
        elif self.share is not None and abs(share - self.share) > 1e-9:
            self.wrong.append(f"its two rects declare conflicting data-share values {self.share:g} and {share:g}")
        else:
            self.share = share

    def holds(self, x: float, y: float) -> bool:
        return self.x - SLACK <= x <= self.x + self.w + SLACK and self.y - SLACK <= y <= self.y + self.h + SLACK

    def spills(self, left, top, right, bottom, slack) -> str:
        over = {"left": self.x - left, "top": self.y - top,
                "right": right - self.x - self.w, "bottom": bottom - self.y - self.h}
        return " / ".join(f"{by:.1f} {side}" for side, by in over.items() if by > slack)


def cells_of(page: cc.Page, report: cc.Report) -> list[Cell]:
    cells: list[Cell] = []
    for tag in page.all("rect"):
        declared = "data-share" in tag
        if not declared and tag.get("rx") != "2":
            continue
        box = tuple(tag.num(k) for k in ("x", "y", "width", "height"))
        if None in box or (declared and (box[2] <= 0 or box[3] <= 0)):
            if declared:
                drawn = " ".join(f"{k}={tag.get(k)!r}" for k in ("x", "y", "width", "height"))
                report(tag, f"a data-share rect needs finite x and y and a positive width and height; got {drawn}")
            continue
        twin = next((c for c in cells if all(abs(a - b) < 0.01 for a, b in zip((c.x, c.y, c.w, c.h), box))), None)
        if twin is None:
            twin = Cell(tag, box)
            cells.append(twin)
        twin.declare(tag)
    return [c for c in cells if c.share is not None or c.wrong
            or (c.area >= SMALLEST_AREA and c.w <= WIDEST and c.h <= TALLEST)]


def host(cells: list[Cell], x: float, y: float) -> Cell | None:
    return min((c for c in cells if c.holds(x, y)), key=lambda c: c.area, default=None)


def fit(page: cc.Page, report: cc.Report, cells: list[Cell]) -> dict:
    """Check every label and information mark; return the tags found inside cells."""
    hosted = {}
    for tag in page.all("text"):
        x, y, words = tag.num("x"), tag.num("y"), tag.words
        size = cc.num(tag.get("font-size", "12"))
        cell = None if None in (x, y, size) or not words else host(cells, x, y)
        if cell is None:
            continue
        hosted[tag] = f"the label {words[:38]!r}"
        cell.words.append(words)
        width = size * estimated_advance(words, "mono" in tag.get("font-family", "").lower())
        left = x - width * {"middle": 0.5, "end": 1}.get(tag.get("text-anchor"), 0)
        spill = cell.spills(left, y - size * ASCENT, left + width, y - size * ASCENT + size, SLACK)
        if spill:
            report(tag, f"label {words[:38]!r} overflows its {cell.w:g}x{cell.h:g} cell by {spill}; drop it or "
                        "merge the cell into a named Other")
    for tag in page.all("circle"):
        cx, cy, r = tag.num("cx"), tag.num("cy"), tag.num("r")
        # Information marks are discs of 8 to 12px; other circles are texture.
        cell = None if None in (cx, cy, r) or not 4 <= r <= 6 else host(cells, cx, cy)
        if cell is None:
            continue
        hosted[tag] = "an information marker"
        spill = cell.spills(cx - r, cy - r, cx + r, cy + r, MARK_SLACK)
        if spill:
            report(tag, f"information marker overflows its {cell.w:g}x{cell.h:g} cell by {spill}; name the "
                        "sliver in the legend instead")
    return hosted


def shares(report: cc.Report, cells: list[Cell]) -> None:
    for c in cells:
        for why in c.wrong:
            report(c.tag, f"{c.name} has invalid share metadata: {why}")
        if len(c.rects) > 2:
            report(c.tag, f"{c.name} is painted by {len(c.rects)} duplicate rects; a mask and a body are two")
    unstated = [c for c in cells if c.share is None and not c.wrong]
    for c in unstated:
        report(c.tag, f"{c.name} has no data-share, so its area cannot be checked")
    if unstated or any(c.wrong for c in cells):
        return
    total, drawn = sum(c.share for c in cells), sum(c.area for c in cells)
    if not TOTAL[0] <= total <= TOTAL[1]:
        report(None, f"the data-share values total {total:g}%, not approximately 100%")
        return
    for c in cells:
        got, want = c.area / drawn * 100, c.share / total * 100
        off = (got - want) / want * 100
        if abs(off) > AREA_PERCENT:
            report(c.tag, f"{c.name} draws {got:.2f}% of the area but declares {want:.2f}% "
                          f"({off:+.1f}% relative)")
        said = sorted({cc.num(n) for n in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*%", " ".join(c.words))})
        if len(said) > 1:
            report(c.tag, f"{c.name} has conflicting percentage claims: {', '.join(f'{p:g}%' for p in said)}")
        elif said and abs(said[0] - want) > 1.0:  # one point covers a rounded integer
            report(c.tag, f"{c.name} is labelled {said[0]:g}% but declares {want:.2f}%; the label and "
                          "data-share must state the same fact")


def inspect(page: cc.Page, report: cc.Report) -> None:
    cells = cells_of(page, report)
    if len(cells) < 3:
        report(None, f"expected at least 3 parseable treemap cells, found {len(cells)}")
        return
    bound = fit(page, report, cells)
    for c in cells:
        bound.update(dict.fromkeys(c.rects, c.name))
    cc.drift(page, report, bound.get)
    shares(report, cells)


if __name__ == "__main__":
    # Findings quote labels in any script; a cp1252 console must not crash on them.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(cc.run("treemap", claims, inspect, "areas match the declared shares and labels fit"))
