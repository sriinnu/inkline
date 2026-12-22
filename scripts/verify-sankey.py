#!/usr/bin/env python3
"""Check that a sankey's ribbons carry the volumes printed beside its nodes.

Band thickness is the data, so five things must hold: a ribbon is as wide at
both ends, what enters a node leaves it, every column carries the same total,
a node is as tall as its printed value says, and both Bezier controls sit on
the midline so ribbons meet their bars flat.

    <path d="M x0,top0 C mid,top0 mid,top1 x1,top1 L x1,bot1 C mid,bot1 mid,bot0 x0,bot0 Z"/>
    <rect x y width="12" height/>   with a value line such as 5,200 min beside it

All of it is read from raw coordinates, so anything that could make the picture
differ from them is refused first: the checker allows the elements, attributes
and CSS it knows, and rejects the rest.

`--all` also requires the three variants to share one geometry, and any svg
code block in type-sankey.md to be copied from the light example.

    python scripts/verify-sankey.py --all | FILE...
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from statistics import median_high

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

VARIANTS = ("example-sankey.html", "example-sankey-dark.html", "example-sankey-full.html")
REFERENCE = cc.ROOT / "skills/inkline/references/type-sankey.md"

PAINTING = frozenset("svg g desc title defs pattern circle rect path line text".split())
TAGS = PAINTING | frozenset(
    "html head meta link style body main header figure section article footer div h1 h2 h3 p span".split())
ATTRS = frozenset(
    "aria-label aria-labelledby charset class content cx cy d fill font-family font-size font-style font-weight "
    "height href id lang letter-spacing name opacity patternunits r rel role rx stroke stroke-width "
    "text-anchor viewbox width x x1 x2 xmlns y y1 y2 fill-opacity stroke-dasharray stroke-opacity "
    "stroke-linecap style transform clip-path mask visibility".split())
LENGTHS = ("x", "y", "width", "height", "x1", "y1", "x2", "y2", "cx", "cy", "r")
INHERITED = ("stroke-width", "fill", "fill-opacity", "opacity")
# A CSS rule that reaches the drawing may set these and nothing else.
SAFE_CSS = ("box-sizing", "display", "margin", "max-width", "min-width", "padding", "width")
CSS_TARGETS = PAINTING | {"tspan", "use", "image", "polygon", "polyline", "ellipse"}
HIDERS = (
    (re.compile(r"\bclip-path\s*:", re.I), "a clip path"),
    (re.compile(r"\bdisplay\s*:\s*none", re.I), "display: none"),
    (re.compile(r"\bvisibility\s*:\s*(?:hidden|collapse)", re.I), "hidden visibility"),
)

NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
LENGTH = re.compile(rf"({NUMBER})\s*([a-z%]*)", re.I)
PX = {"": 1.0, "px": 1.0, "pt": 96 / 72, "pc": 16.0, "in": 96.0, "cm": 96 / 2.54, "mm": 96 / 25.4, "q": 96 / 101.6}
# Every CSS length unit: a dash pattern survives in any of them.
UNIT = re.compile(r"(?:r?(?:em|ex|cap|ch|ic|lh)|[sld]?v(?:w|h|i|b|min|max)|cq(?:w|h|i|b|min|max)"
                  r"|cm|mm|q|in|pc|pt|px|%)?", re.I)
PATH_TOKEN = re.compile(rf"{NUMBER}|[A-Za-z]")
VALUE_LINE = re.compile(r"(\d[\d,]*(?:\.\d+)?)(?![\d,.])")

BAR_WIDTH, BAR_HEIGHT, BAND = (5.0, 14.0), 2.0, (30.0, 480.0)
SWATCH = (16.0, 8.0)
HAIRLINE = 2.0
COLUMN, TOUCH = 1.5, 2.0
RIBBON_SLACK = CONTROL_SLACK = 0.5
NODE_SLACK, COLUMN_SLACK, SCALE_PERCENT = 0.75, 1.0, 4.0


def claims(page: cc.Page) -> bool:
    """A file named on the command line is checked unless it is another type's example."""
    name = page.path.name
    return name.startswith("example-sankey") or not name.startswith("example-") or page.says("sankey")


# --- values as a browser reads them -------------------------------------------


def px(text) -> float | None:
    """A length in pixels; None for what depends on a font or viewport."""
    hit = LENGTH.fullmatch((text or "").strip())
    unit = hit and hit[2].lower()
    return cc.num(float(hit[1]) * PX[unit]) if hit and unit in PX else None


def alpha(text: str) -> float | None:
    """A CSS alpha value, clamped to 0..1 as the browser does; None if unreadable."""
    hit = re.fullmatch(rf"({NUMBER})(%?)", text.strip())
    return max(0.0, min(1.0, float(hit[1]) / (100 if hit[2] else 1))) if hit else None


def colour_alpha(colour: str) -> float | None:
    colour = colour.strip().lower()
    if colour in ("none", "transparent"):
        return 0.0
    if re.fullmatch(r"#[0-9a-f]+", colour):
        digits = colour[1:]
        if len(digits) in (4, 8):
            return int(digits[-len(digits) // 4:] * (2 if len(digits) == 4 else 1), 16) / 255
        return 1.0 if len(digits) in (3, 6) else None
    call = re.fullmatch(r"[a-z-]+\((.*)\)", colour, re.S)
    if not call:
        return 1.0
    if "/" in call[1]:
        return alpha(call[1].split("/", 1)[1])
    parts = call[1].split(",")
    if len(parts) == 4:
        return alpha(parts[3])
    return 1.0 if len(parts) in (1, 3) else None


def paint(tag: cc.Tag) -> float | None:
    """0 when the interior is invisible, more when it shows, None when unknowable."""
    fill = colour_alpha(tag.get("fill", ""))
    over = tag.get("fill-opacity", "").strip()
    opacity = alpha(over) if over else 1.0
    return None if fill is None or opacity is None else fill * opacity


def dashed(pattern: str) -> bool:
    """Does stroke-dasharray really break the line? A bad value draws it solid."""
    lengths = []
    for token in filter(None, re.split(r"[,\s]+", pattern)):
        hit = re.fullmatch(rf"({NUMBER})(.*)", token)
        if not hit or not UNIT.fullmatch(hit[2]) or float(hit[1]) < 0:
            return False
        lengths.append(float(hit[1]))
    if len(lengths) % 2:
        lengths *= 2
    return any(lengths[::2]) and any(lengths[1::2])


def stroke(tag: cc.Tag) -> float | None:
    return px(tag.attrs["stroke-width"]) if "stroke-width" in tag else 1.0


def full_bleed(tag: cc.Tag) -> bool:
    return tag.get("width", "").strip() == "100%" == tag.get("height", "").strip()


def is_bar(tag: cc.Tag) -> bool:
    x, y, w, h = (px(tag.get(k, "0")) for k in ("x", "y", "width", "height"))
    return (tag.name == "rect" and None not in (x, y, w, h) and BAR_WIDTH[0] <= w <= BAR_WIDTH[1]
            and h >= BAR_HEIGHT and BAND[0] <= y and y + h <= BAND[1])


# --- can the file be read at all ----------------------------------------------


def readable(page: cc.Page, report: cc.Report) -> None:
    drawings = 0
    for tag in page.tags:
        name = f"<{tag.name}>"
        for attr, what in (("transform", "transform"), ("clip-path", "clip path"), ("mask", "mask")):
            if attr in tag:
                report(tag, f"{name} has a {what}, so it draws somewhere other than its coordinates say")
        hidden = tag.get("visibility", "").strip().lower() in ("hidden", "collapse")
        if hidden or tag.get("display", "").strip() == "none":
            report(tag, f"{name} is a hidden element that would still be counted")
        for pattern, what in HIDERS:
            if pattern.search(tag.get("style", "")) or (tag.name == "style" and pattern.search(tag.text)):
                report(tag, f"{name} uses {what}, so the drawing and its coordinates can disagree")
        if "opacity" in tag:
            shown = alpha(tag.get("opacity"))
            if shown is None:
                report(tag, f"{name} has opacity={tag.get('opacity')!r}, which is not a number")
            elif shown == 0:
                report(tag, f"{name} is fully transparent and would still be counted")
        if tag.name not in TAGS:
            report(tag, f"{name} is an element this checker does not read; it could hide, copy or move a ribbon")
            continue
        unknown = sorted(set(tag.attrs) - ATTRS)
        if unknown:
            report(tag, f"{name} carries {', '.join(unknown)}, which this checker does not read")
        if tag.name in PAINTING:
            indirect = [k for k in ("style", "class") if k in tag]
            if indirect:
                report(tag, f"{name} carries {' and '.join(indirect)}, which can set paint or stroke width "
                            "out of sight; use plain attributes")
            if paint(tag) is None:
                report(tag, f"{name} has a fill this checker cannot read: fill={tag.get('fill')!r} "
                            f"fill-opacity={tag.get('fill-opacity')!r}")
        if tag.name in ("svg", "g"):
            for attr in INHERITED:
                if attr in tag:
                    report(tag, f"{name} sets {attr}={tag.get(attr)!r}, which every descendant inherits")
        drawings += tag.name == "svg"
        if tag.name == "svg" and drawings > 1:
            report(tag, "the file nests a second <svg> (or has two), which can rescale everything inside it")
        if any(t.name == "defs" for t in tag.above()) and tag.name in ("path", "rect", "line"):
            report(tag, f"{name} is inside <defs>, so it is counted but never drawn")
        for attr in LENGTHS:
            if attr in tag and not (full_bleed(tag) and attr in ("width", "height")) and px(tag.get(attr)) is None:
                report(tag, f"{name} has {attr}={tag.get(attr)!r}, which is not a length in absolute units")
        for attr in () if full_bleed(tag) else ("fill", "stroke"):
            if tag.get(attr, "").strip().lower().startswith("url("):
                report(tag, f"{name} takes its {attr} from a paint server, which may draw nothing")
        if tag.name in ("path", "rect", "svg", "g", "line") and ("stroke-width" in tag or tag.name == "line"):
            width = stroke(tag)
            if width is None:
                report(tag, f"{name} has stroke-width={tag.get('stroke-width')!r}, which cannot be measured")
            elif width > HAIRLINE:
                report(tag, f"{name} is stroked {width:g}px wide, which reads as volume; keep it to {HAIRLINE:g}px")
        if tag.name == "rect" and not full_bleed(tag):
            x, y, w, h = (px(tag.get(k, "0")) for k in ("x", "y", "width", "height"))
            swatch = (w, h) == SWATCH and y is not None and y >= BAND[1]
            if not (swatch or is_bar(tag)):
                report(tag, f"rect {tag.get('width')}x{tag.get('height')} at y={tag.get('y', '0')} is neither a "
                            "node bar, a legend swatch below the plot, nor the full-size paper")


def stylesheets(page: cc.Page, report: cc.Report) -> None:
    for sheet in page.all("style"):
        css = re.sub(r"/\*.*?\*/", " ", sheet.text, flags=re.S)
        for prop in INHERITED:
            if re.search(rf"(?<![\w-]){prop}\s*:", css, re.I):
                report(sheet, f"the stylesheet sets {prop}, which reaches marks without appearing on them")
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            words = {w.lower() for w in re.findall(r"[a-z][\w-]*", selector, re.I)}
            if "*" not in selector and not words & CSS_TARGETS:
                continue
            for declaration in body.split(";"):
                prop, colon, _ = declaration.partition(":")
                if colon and prop.strip() and prop.strip().lower() not in SAFE_CSS:
                    report(sheet, f"the rule for {selector.strip()!r} sets {prop.strip()!r}; a rule that reaches "
                                  f"the drawing may set only {', '.join(SAFE_CSS)}")


# --- the figure ---------------------------------------------------------------


class Bar:
    def __init__(self, tag: cc.Tag):
        self.tag = tag
        self.x, self.y, self.w, self.h = (px(tag.get(k, "0")) for k in ("x", "y", "width", "height"))
        self.right, self.bottom = self.x + self.w, self.y + self.h
        self.printed: list[tuple[float, str]] = []
        self.incoming = self.outgoing = 0.0

    @property
    def name(self) -> str:
        label = f" ({self.printed[0][1]!r})" if self.printed else ""
        return f"node at {self.x:g},{self.y:g}{label}"

    def holds(self, top: float, bottom: float) -> bool:
        return self.y - TOUCH <= top and bottom <= self.bottom + TOUCH


class Ribbon:
    def __init__(self, tag: cc.Tag, n: list[float]):
        self.tag = tag
        self.x0, self.top0, self.x1, self.top1 = n[0], n[1], n[6], n[7]
        self.bot1, self.bot0 = n[9], n[15]
        self.controls = [(n[2], n[3], n[1]), (n[4], n[5], n[7]), (n[10], n[11], n[9]), (n[12], n[13], n[15])]
        self.leaving, self.arriving = self.bot0 - self.top0, self.bot1 - self.top1
        self.name = f"ribbon ({self.x0:g},{self.top0:g}) to ({self.x1:g},{self.top1:g})"


def bars_of(page: cc.Page) -> list[Bar]:
    return [Bar(t) for t in page.all("rect") if is_bar(t) and paint(t) != 0]


def ribbons_of(page: cc.Page, report: cc.Report) -> list[Ribbon]:
    ribbons = []
    for tag in page.all("path"):
        tokens = PATH_TOKEN.findall(tag.get("d", ""))
        commands = "".join(t for t in tokens if t.isalpha())
        numbers = [float(t) for t in tokens if not t.isalpha()]
        if commands in ("MCLCZ", "MCLCz") and len(numbers) == 16:
            if paint(tag) == 0:
                report(tag, f"a ribbon paints no fill (fill={tag.get('fill')!r}), leaving a gap that the sums "
                            "still count")
            else:
                ribbons.append(Ribbon(tag, numbers))
            continue
        # The one other path allowed: a dashed hairline for a link with no volume.
        width = stroke(tag)
        if (tag.get("fill", "").strip().lower() == "none" and dashed(tag.get("stroke-dasharray", ""))
                and width is not None and width <= HAIRLINE):
            continue
        report(tag, f"<path> is neither a readable ribbon (M C L C Z with 16 numbers; found "
                    f"{commands or 'no commands'} with {len(numbers)}) nor a dashed, unfilled hairline")
    return ribbons


def values(page: cc.Page, report: cc.Report, bars: list[Bar]) -> None:
    """A value line sits left of, above or right of its node, as its anchor says."""
    for tag in page.all("text"):
        x, y, words = px(tag.get("x")), px(tag.get("y")), tag.words
        hit = VALUE_LINE.match(words)
        if x is None or y is None or not hit:
            continue
        anchor = tag.get("text-anchor", "start")
        if anchor == "end":
            near = [b for b in bars if b.x - 60 <= x <= b.x - 2 and b.y - 4 <= y <= b.bottom + 20]
        elif anchor == "middle":
            near = [b for b in bars if abs(x - b.x - b.w / 2) <= 8 and b.y - 40 <= y <= b.y - 2]
        else:
            near = [b for b in bars if b.right + 2 <= x <= b.right + 60 and b.y - 4 <= y <= b.bottom + 20]
        if len(near) > 1:
            report(tag, f"the value line {words!r} could label {len(near)} different node bars")
        elif near:
            near[0].printed.append((cc.num(hit[1]), words))


def shapes(report: cc.Report, bars: list[Bar], ribbons: list[Ribbon]) -> None:
    for r in ribbons:
        middle = (r.x0 + r.x1) / 2
        for i, (x, y, edge) in enumerate(r.controls, 1):
            if abs(x - middle) > CONTROL_SLACK:
                report(r.tag, f"{r.name}: control point {i} is at x={x:g}, not the midline {middle:g}, so the "
                              "ribbon meets its node bar at a slant")
            if abs(y - edge) > CONTROL_SLACK:
                report(r.tag, f"{r.name}: control point {i} is at y={y:g} but its edge ends at y={edge:g}")
        if abs(r.leaving - r.arriving) > RIBBON_SLACK:
            report(r.tag, f"{r.name} leaves at {r.leaving:.2f}px and arrives at {r.arriving:.2f}px, a change "
                          "in width along the run")
        leaves = [b for b in bars if abs(r.x0 - b.right) <= TOUCH and b.holds(r.top0, r.bot0)]
        arrives = [b for b in bars if abs(r.x1 - b.x) <= TOUCH and b.holds(r.top1, r.bot1)]
        for bar in leaves:
            bar.outgoing += r.leaving
        for bar in arrives:
            bar.incoming += r.arriving
        if not (leaves and arrives):
            report(r.tag, f"{r.name} touches nothing where it {'arrives' if leaves else 'leaves'}, so no node "
                          "counts it")


def balance(report: cc.Report, bars: list[Bar]) -> None:
    for b in bars:
        if b.incoming and b.outgoing and abs(b.incoming - b.outgoing) > NODE_SLACK:
            report(b.tag, f"{b.name} takes in {b.incoming:.2f}px and puts out {b.outgoing:.2f}px; show a loss "
                          "as a node in the last column")
        for side, total in (("in", b.incoming), ("out", b.outgoing)):
            if total and abs(total - b.h) > NODE_SLACK:
                report(b.tag, f"{b.name} is {b.h:.2f}px tall but the flow {side} is {total:.2f}px; a node is as "
                              "tall as the flow through it")
    columns: list[list] = []
    for b in sorted(bars, key=lambda b: b.x):
        if columns and b.x - columns[-1][0] <= COLUMN:
            columns[-1][1] += b.h
        else:
            columns.append([b.x, b.h])
    for x, total in columns[1:]:
        if abs(total - columns[0][1]) > COLUMN_SLACK:
            report(None, f"the column at x={x:g} carries {total:.2f}px and the one at x={columns[0][0]:g} "
                         f"carries {columns[0][1]:.2f}px; every stage of a sankey shows the same whole")


def scale(report: cc.Report, bars: list[Bar]) -> None:
    for b in bars:
        if len(b.printed) > 1:
            shown = " and ".join(repr(text) for _, text in b.printed)
            report(b.tag, f"{b.name} has more than one value printed beside it: {shown}")
        if not b.printed or not b.printed[0][0]:
            report(b.tag, f"{b.name} has no readable value beside it, so its height proves nothing")
    valued = [(b, b.printed[0][0]) for b in bars if b.printed and b.printed[0][0]]
    if len(valued) < 3:
        return
    per_unit = median_high(b.h / v for b, v in valued)
    for b, value in valued:
        off = (b.h / value / per_unit - 1) * 100
        if abs(off) > SCALE_PERCENT:
            report(b.tag, f"{b.name} is {b.h:.2f}px for {value:g}, {off:+.1f}% off the scale of the other nodes")


def inspect(page: cc.Page, report: cc.Report) -> None:
    readable(page, report)
    stylesheets(page, report)
    if report.lines:
        return
    bars, ribbons = bars_of(page), ribbons_of(page, report)
    if len(bars) < 3:
        report(None, f"only {len(bars)} node bar(s) (rects {BAR_WIDTH[0]:g} to {BAR_WIDTH[1]:g}px wide inside "
                     "the plot). Nothing here could be checked")
    if len(ribbons) < 2:
        report(None, f"only {len(ribbons)} readable ribbon(s), so the drawing carries no flow")
    if len(bars) < 3 or len(ribbons) < 2:
        return
    values(page, report, bars)
    shapes(report, bars, ribbons)
    balance(report, bars)
    scale(report, bars)


# --- across files -------------------------------------------------------------


def geometry(path: Path) -> set[str]:
    page = cc.Page(path, path.read_text(encoding="utf-8"))
    return ({f"bar {b.x:g} {b.y:g} {b.w:g} {b.h:g}" for b in bars_of(page)}
            | {f"ribbon {r.x0:g} {r.top0:g} {r.bot0:g} {r.x1:g} {r.top1:g} {r.bot1:g}"
               for r in ribbons_of(page, cc.Report(path))})


def variants(folder: Path) -> list[str]:
    """One figure in three skins: only colours may differ."""
    light = geometry(folder / VARIANTS[0])
    findings = []
    for name in VARIANTS[1:]:
        other = geometry(folder / name)
        if other != light:
            sample = "; ".join(sorted(other ^ light)[:3])
            findings.append(f"{name}: geometry differs from {VARIANTS[0]}, for example {sample}")
    return findings


def excerpts(folder: Path, reference: Path) -> list[str]:
    """Nothing renders a code sample, so it must be a literal piece of the example."""
    if not reference.exists():
        return [f"missing type reference: {reference.name}"]
    squash = lambda text: " ".join(text.split())
    light = squash((folder / VARIANTS[0]).read_text(encoding="utf-8"))
    return [f"{reference.name}: {squash(element[0])[:72]!r} is not in {VARIANTS[0]}. Paste a real excerpt"
            for block in re.findall(r"```svg\n(.*?)```", reference.read_text(encoding="utf-8"), re.S)
            for element in re.finditer(r"<(rect|text|path)\b[^>]*?(?:/>|>.*?</\1>)", block, re.S | re.I)
            if squash(element[0]) not in light]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    across = []
    if "--all" in argv:
        missing = [name for name in VARIANTS if not (cc.EXAMPLES / name).exists()]
        if missing:
            print(f"error: --all expects the three shipped variants; missing {', '.join(missing)}", file=sys.stderr)
            return 2
        across = variants(cc.EXAMPLES) + excerpts(cc.EXAMPLES, REFERENCE)
        for line in across:
            print(line)
    code = cc.run("sankey", claims, inspect, "flow conserved and ribbons the width their nodes print", argv)
    return max(code, int(bool(across)))


if __name__ == "__main__":
    sys.exit(main())
