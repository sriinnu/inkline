#!/usr/bin/env python3
"""Check that a heatmap's cells match the values they declare.

Only the fill says "how much": rows and columns are names, so where a cell sits
proves nothing. The grid must be complete, the fill's opacity must never fall as
the value rises, one cell at most is focal, and text on it must stay readable.

    <text data-row-label="auth">auth</text>  <text data-col="S1">S1</text>
    <rect data-row="auth" data-col="S1" data-value="4" fill="rgba(27,39,51,0.29)"/>

Any monotone ramp passes (linear, square root, log).

    python scripts/verify-heatmap.py [--all] [FILE...]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from statistics import fmean

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

SAME_OPACITY = 0.03
TEXT_CONTRAST = 4.5        # WCAG AA for small text
PAPER = (245, 245, 245)    # assumed when no rect covers the canvas
LENGTH = re.compile(r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?)(?:px)?", re.I)
RGB = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)", re.I)


def claims(page: cc.Page) -> bool:
    """A file named on the command line is checked unless it is another type's example."""
    name = page.path.name
    return name.startswith("example-heatmap") or not name.startswith("example-") or page.says("heatmap")


# --- colour -----------------------------------------------------------------


def colour(text: str, under: tuple = PAPER) -> tuple | None:
    """The RGB a reader sees for a hex, rgb() or rgba() fill laid over `under`."""
    text = text.strip()
    if re.fullmatch(r"#(?:[0-9a-fA-F]{3}){1,2}", text):
        digits = text[1:] if len(text) == 7 else "".join(c * 2 for c in text[1:])
        return tuple(bytes.fromhex(digits))
    hit = RGB.fullmatch(text)
    if not hit:
        return None
    alpha = 1.0 if hit[4] is None else cc.num(hit[4])
    if alpha is None:
        return None
    alpha = min(alpha, 1.0)
    return tuple(round(int(c) * alpha + u * (1 - alpha)) for c, u in zip(hit.group(1, 2, 3), under))


def luminance(rgb: tuple) -> float:
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb)]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one: tuple, other: tuple) -> float:
    low, high = sorted((luminance(one), luminance(other)))
    return (high + 0.05) / (low + 0.05)


# --- the figure -------------------------------------------------------------


class Cell:
    def __init__(self, tag: cc.Tag, value: float):
        self.tag, self.value = tag, value
        self.row, self.col = tag.get("data-row"), tag.get("data-col")
        self.fill = tag.get("fill", "")
        hit = RGB.search(self.fill)
        opacity = cc.num(hit[4]) if hit and hit[4] else None
        self.opacity = opacity if opacity is not None and 0 <= opacity <= 1 else None
        self.focal = tag.get("data-focal") == "true" or bool(cc.ACCENT.search(self.fill))
        self.name = f"cell ({self.row}, {self.col})"


def cells_of(page: cc.Page) -> list[Cell]:
    """Rects naming a row, a column and a finite value of zero or more.

    Anything else is not counted, so the grid check reports it as missing.
    """
    cells = []
    for tag in page.all("rect", having="data-value"):
        value = tag.num("data-value")
        if tag.get("data-row") and tag.get("data-col") and value is not None and value >= 0:
            cells.append(Cell(tag, value))
    return cells


def lengths(report: cc.Report, tag: cc.Tag, *names: str) -> list[float]:
    """Where a box or a label sits, for the contrast test; absent is zero."""
    found = []
    for name in names:
        raw = tag.get(name)
        hit = raw is not None and LENGTH.fullmatch(raw.strip())
        value = cc.num(hit[1]) if hit else None
        if raw is not None and value is None:
            report(tag, f"unsupported or non-finite {name} length {raw!r} for focal-text contrast measurement; "
                        "use a finite unitless or px length")
        found.append(value or 0.0)
    return found


def grid(page: cc.Page, report: cc.Report, cells: list[Cell]) -> bool:
    """Every declared row and column pair is drawn once. False if the axes are unusable."""
    axes, repeated = [], []
    for attribute in ("data-row-label", "data-col"):
        names = [t.get(attribute) for t in page.all("text") if t.get(attribute)]
        axes.append(dict.fromkeys(names))
        repeated += sorted({n for n in names if names.count(n) > 1})
    rows, cols = axes
    if not rows or not cols:
        report(None, "the heatmap is missing declared row/column axis labels; name every row and column "
                     "with data-row-label and data-col")
        return False
    if repeated:
        report(None, f"duplicate axis declarations for {', '.join(repeated)}; each row and column is named once")
        return False
    for c in cells:
        for kind, name, known in (("row", c.row, rows), ("column", c.col, cols)):
            if name not in known:
                report(c.tag, f"{c.name} uses the undeclared {kind} {name!r}")
    if len(cells) != len(rows) * len(cols):
        report(None, f"expected {len(rows) * len(cols)} cells ({len(rows)} rows × {len(cols)} cols) but found "
                     f"{len(cells)}; every pair needs one")
        return True
    seen = set()
    for c in cells:
        if (c.row, c.col) in seen:
            report(c.tag, f"duplicate {c.name}; each pair appears once")
            break
        seen.add((c.row, c.col))
    return True


def ramp(report: cc.Report, cells: list[Cell]) -> None:
    by_value: dict[float, list[Cell]] = {}
    for c in cells:
        if c.opacity is None:
            report(c.tag, f"non-focal {c.name} has no parseable rgba fill ({c.fill!r}), so its shade says nothing")
        else:
            by_value.setdefault(c.value, []).append(c)
    below = None
    for value, peers in sorted(by_value.items()):
        shades = [c.opacity for c in peers]
        if max(shades) - min(shades) > SAME_OPACITY:
            report(peers[0].tag, f"cells with data-value={value:g} have inconsistent opacities, "
                                 f"{min(shades):g} to {max(shades):g}; one value, one shade")
        mean = fmean(shades)
        if below and mean < below[1] - SAME_OPACITY:
            report(peers[0].tag, f"value {value:g} has mean fill opacity {mean:.3f}, less than value "
                                 f"{below[0]:g}'s {below[1]:.3f}; the ramp never falls as the value rises")
        below = (value, mean)


def focal_text(page: cc.Page, report: cc.Report, focal: list[Cell]) -> None:
    canvas = PAPER
    for rect in page.all("rect", having="fill"):
        width, height = rect.get("width"), rect.get("height")
        if width and height and {width, height} & {"100%", "100"} and (found := colour(rect.get("fill"))):
            canvas = found
            break
    labels = [(t, *lengths(report, t, "x", "y")) for t in page.all("text")
              if t.get("fill") and "x" in t and "y" in t]
    for cell in focal:
        x, y, width, height = lengths(report, cell.tag, "x", "y", "width", "height")
        under = colour(cell.fill, canvas)
        for label, tx, ty in labels:
            if under is None or not (x <= tx <= x + width and y <= ty <= y + height):
                continue
            over = colour(label.get("fill"), under)
            if over and contrast(over, under) < TEXT_CONTRAST:
                report(label, f"focal {cell.name} has text {label.words!r} in {label.get('fill')} on {cell.fill} "
                              f"({contrast(over, under):.2f}:1 contrast, below WCAG AA {TEXT_CONTRAST}:1)")


def inspect(page: cc.Page, report: cc.Report) -> None:
    cells = cells_of(page)
    names = {c.tag: c.name for c in cells}
    cc.drift(page, report, names.get)
    if not cells:
        report(None, "no parseable heatmap cells found (need <rect data-row data-col data-value>)")
        return
    focal = [c for c in cells if c.focal]
    if len(focal) > 1:
        report(focal[1].tag, f"found {len(focal)} focal cells ({', '.join(c.name for c in focal)}); "
                             "at most 1 allowed")
    if grid(page, report, cells):
        ramp(report, [c for c in cells if not c.focal])
        focal_text(page, report, focal)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # With nothing named, the shipped examples are checked.
    if not argv or "--all" in argv:
        if not any(cc.EXAMPLES.glob("example-heatmap*.html")):
            print("No heatmap examples found.", file=sys.stderr)
            return 1
        argv = ["--all"]
    return cc.run("heatmap", claims, inspect, "complete grid, monotone ramp, readable focal cell", argv)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())
