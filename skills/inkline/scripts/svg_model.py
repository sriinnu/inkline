#!/usr/bin/env python3
"""Read the node-and-connector structure back out of an Inkline diagram.

Shared by ``export_mermaid.py`` and ``export_drawio.py``. Inkline diagrams are
hand-placed SVG with no semantic markup, so structure is recovered from
geometry, the same way a reader sees it:

* a stroked or filled box that holds text is a **node**; a box that holds other
  boxes is a **container** (zone); a band flush with its parent's edges is a
  compartment of that node, not a child;
* a line or path with an arrow marker is an **edge**, attached to the box its
  endpoints touch; an unmarked line counts only when both ends land on boxes;
* free text is an edge label when it sits on a connector, a container label
  when it heads a zone, and otherwise goes to the ledger;
* two or more dashed vertical lines hanging from boxes make it a **sequence**:
  the boxes are participants, horizontal arrows are messages, operator frames
  (loop / alt / opt / par / critical / break) and side boxes become fragments
  and notes.

Nothing is rendered or executed. Labels are kept as plain text; the exporters
escape them for their output format. Anything the model cannot express is
listed in ``Model.ledger`` so the caller can print it.
"""

from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_svg import (  # noqa: E402  (shipped next to this file)
    ensure_xmlns,
    extract_first_svg,
    normalize_html_entities,
    sanitize_xml_comments,
    xmlify_attributes,
)

MAX_SOURCE_BYTES = 16 * 1024 * 1024
MAX_ELEMENTS = 50_000
MAX_NODES = 2_000
MAX_EDGES = 5_000

SNAP = 14.0          # how far a connector end may sit from the box it attaches to
LABEL_GAP = 20.0     # how far a label's box may sit from the connector it names
MIN_BOX = 20.0       # smaller boxes are masks, pills, swatches and activation bars
PSEUDO_MAX = 20.0    # circles up to this diameter are start / end markers
LIFELINE_MIN = 80.0
FRAME_OPERATORS = ("loop", "alt", "opt", "par", "critical", "break")
SKIP_TAGS = {"defs", "marker", "pattern", "clippath", "mask", "symbol", "title", "desc", "style",
             "script", "metadata", "lineargradient", "radialgradient", "filter", "foreignobject"}
NUMBER_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
TRANSLATE_RE = re.compile(r"^\s*translate\(\s*([-+.\deE]+)(?:[\s,]+([-+.\deE]+))?\s*\)\s*$")
UNSAFE_XML_RE = re.compile(r"<!ENTITY|<!DOCTYPE[^>]*\[", re.IGNORECASE)  # an internal subset can define entities
ROOT_VARS_RE = re.compile(r":root\s*(?:\[[^\]]*\]\s*)?\{([^}]*)\}")
CSS_VAR_RE = re.compile(r"--([\w-]+)\s*:\s*([^;]+)")
VAR_RE = re.compile(r"var\(\s*--([\w-]+)\s*(?:,\s*([^)]+))?\)")
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.IGNORECASE | re.DOTALL)
INHERITED = ("fill", "stroke", "stroke-width", "stroke-dasharray", "font-size", "font-weight",
             "font-family", "text-anchor", "marker-end", "marker-start", "letter-spacing", "opacity")
STYLE_PROPS = INHERITED + ("display", "visibility", "fill-opacity", "stroke-opacity")


class ModelError(ValueError):
    """The input cannot be read as a node-and-connector diagram."""


@dataclass
class Text:
    x: float
    y: float
    content: str
    size: float
    weight: int
    anchor: str
    alpha: float
    used: bool = False

    @property
    def box(self) -> tuple[float, float, float, float]:
        width = len(self.content) * self.size * 0.62
        left = self.x - width / 2 if self.anchor == "middle" else self.x - width if self.anchor == "end" else self.x
        return left, self.y - self.size * 0.8, left + width, self.y + self.size * 0.2

    @property
    def center(self) -> tuple[float, float]:
        x0, y0, x1, y1 = self.box
        return (x0 + x1) / 2, (y0 + y1) / 2


@dataclass
class Box:
    x: float
    y: float
    w: float
    h: float
    shape: str = "rect"          # rect | stadium | rhombus | circle | start | end
    fill: str = ""
    stroke: str = ""
    dashed: bool = False
    id: str = ""
    label: str = ""
    sub: str = ""
    tag: str = ""
    container: bool = False
    parent: "Box | None" = None
    texts: list[Text] = field(default_factory=list)

    @property
    def area(self) -> float:
        return self.w * self.h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    def contains_point(self, px: float, py: float, slack: float = 0.0) -> bool:
        return self.x - slack <= px <= self.x + self.w + slack and self.y - slack <= py <= self.y + self.h + slack

    def contains_box(self, other: "Box") -> bool:
        return (self.x - 1 <= other.x and self.y - 1 <= other.y and other.x + other.w <= self.x + self.w + 1
                and other.y + other.h <= self.y + self.h + 1 and other.area < self.area)

    def outside_distance(self, px: float, py: float) -> float:
        dx = max(self.x - px, 0.0, px - self.x - self.w)
        dy = max(self.y - py, 0.0, py - self.y - self.h)
        return math.hypot(dx, dy)

    def border_distance(self, px: float, py: float) -> float:
        if not self.contains_point(px, py):
            return self.outside_distance(px, py)
        return min(px - self.x, self.x + self.w - px, py - self.y, self.y + self.h - py)

    @property
    def text(self) -> str:
        return "\n".join(part for part in (self.label, self.sub) if part)


@dataclass
class Connector:
    points: list[tuple[float, float]]
    stroke: str
    dashed: bool
    head_end: bool
    head_start: bool


@dataclass
class Edge:
    source: Box
    target: Box
    points: list[tuple[float, float]]
    label: str = ""
    stroke: str = ""
    dashed: bool = False
    bidirectional: bool = False
    undirected: bool = False


@dataclass
class Message:
    source: Box
    target: Box
    y: float
    label: str = ""
    dashed: bool = False
    stroke: str = ""


@dataclass
class Frame:
    operator: str
    guard: str
    y0: float
    y1: float
    box: Box
    elses: list[tuple[float, str]] = field(default_factory=list)


@dataclass
class Note:
    over: list[Box]
    side: str              # over | right
    y: float
    text: str
    box: Box


@dataclass
class Model:
    kind: str                       # graph | sequence
    title: str
    width: float
    height: float
    paper: str
    nodes: list[Box] = field(default_factory=list)
    containers: list[Box] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    participants: list[Box] = field(default_factory=list)
    lifelines: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    messages: list[Message] = field(default_factory=list)
    frames: list[Frame] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    ledger: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- colors
def parse_color(value: str, variables: dict[str, str], paper: tuple[int, int, int] | None = None) -> tuple[str, float]:
    """Resolve a CSS color to (#rrggbb, alpha); ('', 0) for none or unknown.

    Translucent colors are flattened over the paper color, since draw.io styles
    take opaque hex.
    """
    value = (value or "").strip()
    for _ in range(4):
        if "var(" not in value:
            break
        value = VAR_RE.sub(lambda m: variables.get(m.group(1), m.group(2) or "").strip(), value)
    lowered = value.lower()
    if not lowered or lowered in ("none", "transparent", "currentcolor", "inherit") or lowered.startswith("url("):
        return "", 0.0
    rgb: tuple[int, int, int] | None = None
    alpha = 1.0
    if lowered.startswith("#"):
        digits = lowered[1:]
        if len(digits) in (3, 4):
            digits = "".join(ch * 2 for ch in digits)
        if len(digits) in (6, 8) and all(ch in "0123456789abcdef" for ch in digits):
            rgb = (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))
            if len(digits) == 8:
                alpha = int(digits[6:8], 16) / 255
    elif lowered.startswith(("rgb(", "rgba(")):
        numbers = [float(n) for n in NUMBER_RE.findall(lowered)]
        if len(numbers) >= 3:
            rgb = tuple(max(0, min(255, round(n))) for n in numbers[:3])  # type: ignore[assignment]
            if len(numbers) >= 4:
                alpha = max(0.0, min(1.0, numbers[3]))
    elif lowered in ("white", "black"):
        rgb = (255, 255, 255) if lowered == "white" else (0, 0, 0)
    if rgb is None:
        return "", 0.0
    if alpha < 1 and paper is not None:
        rgb = tuple(round(c * alpha + p * (1 - alpha)) for c, p in zip(rgb, paper))  # type: ignore[assignment]
    return "#{:02x}{:02x}{:02x}".format(*rgb), alpha


def _hex_rgb(value: str) -> tuple[int, int, int]:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


# ---------------------------------------------------------------- CSS
def _class_rules(page: str) -> dict[str, dict[str, str]]:
    """Map single classes to the declarations top-level rules give them."""
    rules: dict[str, dict[str, str]] = {}
    for block in STYLE_BLOCK_RE.findall(page):
        css = re.sub(r"/\*.*?\*/", "", block, flags=re.DOTALL)
        depth, cursor, top = 0, 0, []
        for index, ch in enumerate(css):  # keep only depth-0 text: @media dark blocks are skipped
            if ch == "{":
                if depth == 0:
                    top.append(css[cursor:index + 1])
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    cursor = index + 1
                    top.append("}")
            elif depth == 1:
                top[-1] += ch
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", "".join(top)):
            if selector.strip().startswith("@"):
                continue
            decls = _declarations(body)
            for part in selector.split(","):
                compound = part.strip().split()[-1] if part.strip() else ""
                if re.search(r"[:\[#>~+]", compound):
                    continue
                for cls in re.findall(r"\.([\w-]+)", compound):
                    rules.setdefault(cls, {}).update(decls)
    return rules


def _declarations(body: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for decl in body.split(";"):
        name, sep, value = decl.partition(":")
        name = name.strip().lower()
        value = value.replace("!important", "").strip()
        if sep and name in STYLE_PROPS:
            out[name] = value
        elif sep and name == "font":  # shorthand: [style] [weight] size[/line] family
            size = re.search(r"(\d+(?:\.\d+)?)px", value)
            weight = re.search(r"\b(bold|[1-9]00)\b", value.split("px")[0])
            if size:
                out["font-size"] = size.group(1)
            if weight:
                out["font-weight"] = weight.group(1)
    return out


def _root_variables(page: str) -> dict[str, str]:
    variables: dict[str, str] = {}
    for block in STYLE_BLOCK_RE.findall(page):
        for body in ROOT_VARS_RE.findall(block):
            for name, value in CSS_VAR_RE.findall(body):
                variables.setdefault(name, value.strip())  # first (light) value wins
    return variables


# ---------------------------------------------------------------- geometry
def _num(value: str | None, default: float = 0.0) -> float:
    match = NUMBER_RE.match((value or "").strip())
    if not match:
        return default
    number = float(match.group(0))
    return number if math.isfinite(number) else default


def path_points(d: str) -> list[tuple[float, float]]:
    """Vertices of a path: segment endpoints, curves reduced to their ends."""
    tokens = PATH_TOKEN_RE.findall(d or "")
    points: list[tuple[float, float]] = []
    x = y = sx = sy = 0.0
    command = ""
    index = 0
    arity = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "a": 7, "z": 0}
    while index < len(tokens):
        token = tokens[index]
        if token.isalpha():
            command = token
            index += 1
            if command in "Zz":
                x, y = sx, sy
                points.append((x, y))
                command = ""
            continue
        if not command:
            break
        need = arity[command.lower()]
        args = tokens[index:index + need]
        if len(args) < need:
            break
        values = [float(a) for a in args]
        index += need
        relative = command.islower()
        low = command.lower()
        if low == "h":
            x = x + values[0] if relative else values[0]
        elif low == "v":
            y = y + values[0] if relative else values[0]
        else:
            ox, oy = x, y
            nx, ny = values[-2], values[-1]
            x, y = (x + nx, y + ny) if relative else (nx, ny)
            if low in ("c", "q"):  # sample the curve so labels on its bow still attach
                ctrl = [(values[i] + (ox if relative else 0), values[i + 1] + (oy if relative else 0))
                        for i in range(0, need - 2, 2)]
                hull = [(ox, oy), *ctrl, (x, y)]
                for t in (0.25, 0.5, 0.75):
                    level = hull
                    while len(level) > 1:
                        level = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(level, level[1:])]
                    points.append(level[0])
        if low == "m":
            sx, sy = x, y
            command = "l" if relative else "L"
        points.append((x, y))
    deduped: list[tuple[float, float]] = []
    for point in points:
        if not deduped or math.dist(point, deduped[-1]) > 0.5:
            deduped.append(point)
    return deduped


def _segment_distance(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _rect_segment_distance(rect: tuple[float, float, float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    x0, y0, x1, y1 = rect
    for t in (i / 16 for i in range(17)):  # a crossing segment is at distance 0
        px, py = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        if x0 <= px <= x1 and y0 <= py <= y1:
            return 0.0
    corners = ((x0, y0), (x1, y0), (x0, y1), (x1, y1))
    best = min(_segment_distance(c, a, b) for c in corners)
    for px, py in (a, b):
        best = min(best, math.hypot(max(x0 - px, 0, px - x1), max(y0 - py, 0, py - y1)))
    return best


# ---------------------------------------------------------------- reading
class _Reader:
    def __init__(self, page: str, variables: dict[str, str], classes: dict[str, dict[str, str]]):
        self.page = page
        self.variables = variables
        self.classes = classes
        self.paper_hex = ""
        self.boxes: list[Box] = []
        self.connectors: list[Connector] = []
        self.plain_lines: list[Connector] = []
        self.texts: list[Text] = []
        self.skipped_transforms = 0
        self.count = 0

    def style_of(self, element: ET.Element, inherited: dict[str, str]) -> dict[str, str]:
        style = dict(inherited)
        style.pop("opacity", None)
        style.pop("display", None)
        for name in STYLE_PROPS:
            value = element.get(name)
            if value is not None:
                style[name] = value.strip()
        for cls in (element.get("class") or "").split():
            style.update(self.classes.get(cls, {}))
        style.update(_declarations(element.get("style") or ""))
        return style

    def visible(self, style: dict[str, str]) -> bool:
        if style.get("display", "").lower() == "none" or style.get("visibility", "").lower() == "hidden":
            return False
        return _num(style.get("opacity"), 1.0) > 0.05

    def color(self, value: str | None) -> tuple[str, float]:
        paper = _hex_rgb(self.paper_hex) if self.paper_hex else (247, 245, 240)
        return parse_color(value or "", self.variables, paper)

    def walk(self, element: ET.Element, inherited: dict[str, str], dx: float, dy: float, width: float, height: float):
        for child in element:
            if not isinstance(child.tag, str):
                continue
            self.count += 1
            if self.count > MAX_ELEMENTS:
                raise ModelError(f"element limit exceeded (max {MAX_ELEMENTS})")
            tag = child.tag.rsplit("}", 1)[-1].lower()
            if tag in SKIP_TAGS:
                continue
            style = self.style_of(child, inherited)
            if not self.visible(style):
                continue
            ox, oy = dx, dy
            transform = child.get("transform")
            if transform:
                moved = TRANSLATE_RE.match(transform)
                if not moved:
                    self.skipped_transforms += 1
                    continue
                ox += _num(moved.group(1))
                oy += _num(moved.group(2))
            if tag in ("g", "a", "switch"):
                self.walk(child, {k: v for k, v in style.items() if k in INHERITED}, ox, oy, width, height)
            elif tag == "svg":
                continue  # nested icons
            elif tag == "rect":
                self.rect(child, style, ox, oy, width, height)
            elif tag in ("circle", "ellipse"):
                self.ellipse(child, style, ox, oy)
            elif tag == "polygon":
                self.polygon(child, style, ox, oy)
            elif tag in ("line", "path", "polyline"):
                self.line(child, tag, style, ox, oy)
            elif tag == "text":
                self.text(child, style, ox, oy)

    def _paint(self, style: dict[str, str]) -> tuple[str, float, str, float, bool]:
        fill, fill_alpha = self.color(style.get("fill", "#000000"))
        stroke, stroke_alpha = self.color(style.get("stroke"))
        if _num(style.get("stroke-width"), 1.0) <= 0:
            stroke, stroke_alpha = "", 0.0
        dashed = style.get("stroke-dasharray", "none").strip().lower() not in ("", "none", "0")
        return fill, fill_alpha, stroke, stroke_alpha, dashed

    def rect(self, element, style, dx, dy, width, height):
        raw_w, raw_h = element.get("width", ""), element.get("height", "")
        if raw_w.strip().endswith("%") or raw_h.strip().endswith("%"):
            if not self.paper_hex:
                self.paper_hex = self.color(style.get("fill"))[0]
            return
        x, y = _num(element.get("x")) + dx, _num(element.get("y")) + dy
        w, h = _num(raw_w), _num(raw_h)
        if w < MIN_BOX or h < MIN_BOX or w * h >= 0.95 * width * height:
            return
        fill, fill_alpha, stroke, stroke_alpha, dashed = self._paint(style)
        if not stroke and (not fill or w >= 0.95 * width):
            return  # unstroked full-width bands are lane shading
        rx = _num(element.get("rx") or element.get("ry"))
        shape = "stadium" if rx >= min(w, h) / 2 - 6 and rx >= 12 else "rect"
        self.boxes.append(Box(x, y, w, h, shape, fill if fill_alpha > 0 else "", stroke, dashed))

    def ellipse(self, element, style, dx, dy):
        cx, cy = _num(element.get("cx")) + dx, _num(element.get("cy")) + dy
        rx = _num(element.get("r") or element.get("rx"))
        ry = _num(element.get("r") or element.get("ry"))
        if rx < 4 or ry < 4:
            return
        fill, fill_alpha, stroke, _, dashed = self._paint(style)
        if not stroke and not fill:
            return
        shape = "circle"
        if 2 * max(rx, ry) <= PSEUDO_MAX:
            shape = "start" if fill and fill_alpha > 0.5 else "end"
        self.boxes.append(Box(cx - rx, cy - ry, 2 * rx, 2 * ry, shape, fill, stroke, dashed))

    def polygon(self, element, style, dx, dy):
        numbers = [float(n) for n in NUMBER_RE.findall(element.get("points") or "")]
        points = [(numbers[i] + dx, numbers[i + 1] + dy) for i in range(0, len(numbers) - 1, 2)]
        if len(points) != 4:
            return
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w < MIN_BOX or h < MIN_BOX:
            return
        fill, _, stroke, _, dashed = self._paint(style)
        mid_x, mid_y = min(xs) + w / 2, min(ys) + h / 2
        diamond = sum(1 for px, py in points if abs(px - mid_x) < 2 or abs(py - mid_y) < 2) == 4
        self.boxes.append(Box(min(xs), min(ys), w, h, "rhombus" if diamond else "rect", fill, stroke, dashed))

    def line(self, element, tag, style, dx, dy):
        if tag == "line":
            points = [(_num(element.get("x1")), _num(element.get("y1"))), (_num(element.get("x2")), _num(element.get("y2")))]
        elif tag == "polyline":
            numbers = [float(n) for n in NUMBER_RE.findall(element.get("points") or "")]
            points = [(numbers[i], numbers[i + 1]) for i in range(0, len(numbers) - 1, 2)]
        else:
            points = path_points(element.get("d") or "")
        points = [(x + dx, y + dy) for x, y in points]
        if len(points) < 2:
            return
        _, _, stroke, _, dashed = self._paint(style)
        fill, fill_alpha = self.color(style.get("fill", "#000000"))
        head_end = style.get("marker-end", "none").lower() not in ("", "none")
        head_start = style.get("marker-start", "none").lower() not in ("", "none")
        if not stroke or (tag != "line" and fill and fill_alpha > 0.2 and not head_end and not head_start):
            return  # filled shapes and icons are not connectors
        connector = Connector(points, stroke, dashed, head_end, head_start)
        (self.connectors if head_end or head_start else self.plain_lines).append(connector)

    def text(self, element, style, dx, dy):
        lines: list[tuple[float, float, str]] = []
        x, y = _num(element.get("x")) + dx, _num(element.get("y")) + dy
        head = (element.text or "").strip()
        current = [head] if head else []
        line_x, line_y = x, y
        for span in element:
            if not isinstance(span.tag, str) or span.tag.rsplit("}", 1)[-1].lower() != "tspan":
                continue
            starts_line = span.get("x") is not None or span.get("y") is not None or span.get("dy") is not None
            if starts_line and current:
                lines.append((line_x, line_y, " ".join(current)))
                current = []
            if span.get("x") is not None:
                line_x = _num(span.get("x")) + dx
            if span.get("y") is not None:
                line_y = _num(span.get("y")) + dy
            elif span.get("dy") is not None:
                line_y += _num(span.get("dy"))
            part = "".join(span.itertext()).strip()
            if part:
                current.append(part)
            if (span.tail or "").strip():
                current.append(span.tail.strip())
        if current:
            lines.append((line_x, line_y, " ".join(current)))
        size = _num(style.get("font-size"), 12.0) or 12.0
        weight_raw = style.get("font-weight", "400").lower()
        weight = 700 if weight_raw == "bold" else int(_num(weight_raw, 400))
        anchor = style.get("text-anchor", "start").lower()
        _, alpha = self.color(style.get("fill", "#000000"))
        # export_svg.py splits rgba() fills into fill + fill-opacity, so read both.
        alpha *= _num(style.get("fill-opacity"), 1.0)
        alpha *= _num(style.get("opacity"), 1.0) * _num(element.get("opacity"), 1.0)
        for lx, ly, content in lines:
            content = re.sub(r"\s+", " ", content).strip()
            if content:
                self.texts.append(Text(lx, ly, content, size, weight, anchor, alpha))


def _dedupe(boxes: list[Box]) -> list[Box]:
    """A node is drawn as a paper underlay plus a styled twin: keep one."""
    kept: dict[tuple[int, int, int, int], Box] = {}
    for box in boxes:
        key = (round(box.x), round(box.y), round(box.w), round(box.h))
        prior = kept.get(key)
        if prior is None:
            kept[key] = box
            continue
        if box.stroke:
            prior.stroke, prior.dashed = box.stroke, box.dashed
        if box.fill:
            prior.fill = box.fill
        if box.shape != "rect":
            prior.shape = box.shape
    return list(kept.values())


def _is_compartment(child: Box, parent: Box) -> bool:
    flush = sum((abs(child.x - parent.x) <= 2, abs(child.x + child.w - parent.x - parent.w) <= 2,
                 abs(child.y - parent.y) <= 2, abs(child.y + child.h - parent.y - parent.h) <= 2))
    return flush >= 3 or child.w >= parent.w - 4


def _name_and_sub(texts: list[Text]) -> tuple[str, str, str]:
    """Pick the name (largest, boldest), the tag (small caps pill) and the rest."""
    live = [t for t in texts if t.alpha >= 0.15]
    if not live:
        return "", "", ""
    name = max(live, key=lambda t: (t.size, t.weight, -t.y))
    tags = [t for t in live if t is not name and t.size <= 7.5 and t.y < name.y]
    rest = sorted((t for t in live if t is not name and t not in tags and t.size >= 6), key=lambda t: (t.y, t.x))
    return name.content, " ".join(t.content for t in rest), " ".join(t.content for t in tags)


def _load_svg(path: Path) -> tuple[str, str]:
    try:
        size = path.stat().st_size
    except OSError as error:
        raise ModelError(f"cannot read {path.name}: {error.strerror or error}") from error
    if size > MAX_SOURCE_BYTES:
        raise ModelError(f"input is over {MAX_SOURCE_BYTES // (1024 * 1024)} MiB")
    try:
        page = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ModelError(f"cannot read {path.name} as UTF-8 text") from error
    if UNSAFE_XML_RE.search(page):
        raise ModelError("input declares entities (DOCTYPE internal subset); refusing to parse it")
    try:
        svg = extract_first_svg(page)
        svg = ensure_xmlns(normalize_html_entities(xmlify_attributes(sanitize_xml_comments(svg))))
    except ValueError as error:
        raise ModelError(str(error)) from error
    if UNSAFE_XML_RE.search(svg):
        raise ModelError("SVG declares entities; refusing to parse it")
    return page, svg


def load_model(path: Path) -> Model:
    page, svg = _load_svg(path)
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as error:
        raise ModelError(f"SVG is not well-formed: {error}") from error
    view = [float(n) for n in NUMBER_RE.findall(root.get("viewBox") or "")]
    if len(view) != 4 or view[2] <= 0 or view[3] <= 0:
        raise ModelError("SVG has no usable viewBox")
    width, height = view[2], view[3]
    title_el = next((el for el in root if isinstance(el.tag, str) and el.tag.rsplit("}", 1)[-1] == "title"), None)
    title = re.sub(r"\s+", " ", "".join(title_el.itertext())).strip() if title_el is not None else ""

    reader = _Reader(page, _root_variables(page), _class_rules(page))
    reader.walk(root, {}, -view[0], -view[1], width, height)
    model = Model("graph", title, width, height, reader.paper_hex or "#f7f5f0")
    if reader.skipped_transforms:
        model.ledger.append(f"{reader.skipped_transforms} rotated, scaled or skewed group(s) not exported")

    boxes = _dedupe(reader.boxes)
    texts = reader.texts
    legend = next((t for t in texts if t.content.strip().upper().startswith("LEGEND")), None)
    if legend is not None:
        cut = legend.y - 14
        dropped = [t for t in texts if t.y >= cut]
        texts = [t for t in texts if t.y < cut]
        boxes = [b for b in boxes if b.y < cut]
        reader.connectors = [c for c in reader.connectors if all(p[1] < cut for p in c.points)]
        model.ledger.append(f"legend not exported ({len(dropped) - 1} item(s))")

    # A dot inside a ring is one end marker.
    markers = [b for b in boxes if b.shape in ("start", "end")]
    inner = {id(dot) for dot in markers for ring in markers
             if dot is not ring and ring.contains_box(dot)}
    for ring in markers:
        if any(ring.contains_box(dot) for dot in markers if id(dot) in inner):
            ring.shape = "end"
    boxes = [b for b in boxes if id(b) not in inner]

    # Nest boxes; fold compartments (header bands, rows) into their node.
    boxes.sort(key=lambda b: b.area)
    for index, box in enumerate(boxes):
        box.parent = next((other for other in boxes[index + 1:]
                           if other.contains_box(box) and other.shape not in ("start", "end")), None)
    folded = {id(b) for b in boxes if b.parent is not None and not b.parent.container and _is_compartment(b, b.parent)}
    for box in boxes:
        while box.parent is not None and id(box.parent) in folded:
            box.parent = box.parent.parent
    boxes = [b for b in boxes if id(b) not in folded]
    for box in boxes:
        if box.parent is not None:
            box.parent.container = True

    # Text belongs to the smallest box holding its center.
    by_area = sorted(boxes, key=lambda b: b.area)
    for text in texts:
        cx, cy = text.center
        owner = next((b for b in by_area if b.contains_point(cx, cy)), None)
        if owner is not None:
            owner.texts.append(text)
            text.used = True

    lifelines = _lifelines(boxes, reader.plain_lines)
    if len(lifelines) >= 2:
        model.kind = "sequence"
        _build_sequence(model, boxes, lifelines, reader.connectors, texts)
    else:
        _build_graph(model, boxes, reader.connectors, reader.plain_lines, texts)

    free = [t for t in texts if not t.used and t.alpha >= 0.15 and t.content != title]
    if free:
        sample = ", ".join(repr(t.content) for t in free[:5]) + (" …" if len(free) > 5 else "")
        model.ledger.append(f"{len(free)} free text(s) not exported: {sample}")
    if len(model.nodes) > MAX_NODES or len(model.edges) > MAX_EDGES:
        raise ModelError(f"diagram is over the node ({MAX_NODES}) or edge ({MAX_EDGES}) limit")
    return model


def _label_boxes(boxes: list[Box], ledger: list[str]) -> None:
    nameless = 0
    for box in boxes:
        own = box.texts
        if box.container:
            heads = sorted((t for t in own if t.y <= box.y + 26), key=lambda t: (t.y, abs(t.x - box.cx)))
            if heads:
                box.label = heads[0].content
            rest = [t for t in own if not heads or t is not heads[0]]
            for t in rest:
                t.used = False  # may still be an edge label inside the zone
        else:
            box.label, box.sub, box.tag = _name_and_sub(own)
            if not box.label and box.shape not in ("start", "end"):
                nameless += 1
    if nameless:
        ledger.append(f"{nameless} box(es) without text kept with empty labels")


def _attach(point: tuple[float, float], boxes: list[Box]) -> Box | None:
    best, best_score = None, SNAP
    for box in boxes:
        if box.container:
            score = box.border_distance(*point) + 6
        else:
            score = box.outside_distance(*point)
        if score <= best_score:
            best, best_score = box, score
    return best


def _build_graph(model: Model, boxes: list[Box], connectors: list[Connector], plain: list[Connector], texts: list[Text]):
    _label_boxes(boxes, model.ledger)
    live = [b for b in boxes if b.label or b.container or b.shape in ("start", "end")]
    unattached = 0
    for connector in connectors + plain:
        source = _attach(connector.points[0], live)
        target = _attach(connector.points[-1], live)
        marked = connector.head_end or connector.head_start
        if source is None or target is None or (source is target and len(connector.points) < 3):
            unattached += marked
            continue
        if not marked and (source.container or target.container):
            continue  # unmarked lines touching zones are dividers
        points = connector.points
        if connector.head_start and not connector.head_end:
            source, target, points = target, source, points[::-1]
        model.edges.append(Edge(source, target, points, "", connector.stroke, connector.dashed,
                                bidirectional=connector.head_end and connector.head_start, undirected=not marked))
    if unattached:
        model.ledger.append(f"{unattached} connector(s) not attached to a box at both ends, not exported")
    _place_labels(model.edges, [t for t in texts if not t.used])
    used = {id(e.source) for e in model.edges} | {id(e.target) for e in model.edges}
    model.containers = [b for b in live if b.container]
    model.nodes = [b for b in live if not b.container and (b.label or id(b) in used)]
    dropped = [b for b in live if not b.container and b not in model.nodes]
    if dropped:
        model.ledger.append(f"{len(dropped)} unconnected marker(s) not exported")
    _number(model)


def _place_labels(edges: list, texts: list[Text]) -> None:
    for text in texts:
        best, best_distance = None, LABEL_GAP
        for edge in edges:
            points = edge.points
            for a, b in zip(points, points[1:]):
                distance = _rect_segment_distance(text.box, a, b)
                if distance < best_distance:
                    best, best_distance = edge, distance
        if best is not None:
            best.label = f"{best.label} {text.content}".strip()
            text.used = True


def _number(model: Model) -> None:
    for index, box in enumerate(sorted(model.containers, key=lambda b: (b.y, b.x)), 1):
        box.id = f"z{index}"
    for index, box in enumerate(sorted(model.nodes, key=lambda b: (b.y, b.x)), 1):
        box.id = f"n{index}"
    model.containers.sort(key=lambda b: b.id and int(b.id[1:]))
    model.nodes.sort(key=lambda b: int(b.id[1:]))


# ---------------------------------------------------------------- sequence
def _lifelines(boxes: list[Box], plain: list[Connector]) -> list[tuple[Box, Connector]]:
    found: list[tuple[Box, Connector]] = []
    for line in plain:
        (x1, y1), (x2, y2) = line.points[0], line.points[-1]
        if len(line.points) != 2 or abs(x1 - x2) > 0.5 or abs(y2 - y1) < LIFELINE_MIN or not line.dashed:
            continue
        top = min(y1, y2)
        head = next((b for b in boxes if abs(b.cx - x1) <= 6 and abs(b.y + b.h - top) <= 16), None)
        if head is not None and all(head is not other for other, _ in found):
            found.append((head, line))
    return found


def _build_sequence(model: Model, boxes: list[Box], lifelines, connectors: list[Connector], texts: list[Text]):
    participants = sorted((box for box, _ in lifelines), key=lambda b: b.cx)
    for index, box in enumerate(participants, 1):
        box.id = f"p{index}"
        box.label, box.sub, box.tag = _name_and_sub(box.texts)
        line = next(l for b, l in lifelines if b is box)
        ys = [p[1] for p in line.points]
        model.lifelines[box.id] = (line.points[0][0], min(ys), max(ys))
    model.participants = participants
    xs = {box.id: model.lifelines[box.id][0] for box in participants}

    def lane(x: float) -> Box | None:
        best = min(participants, key=lambda b: abs(xs[b.id] - x))
        return best if abs(xs[best.id] - x) <= SNAP else None

    others = [b for b in boxes if b not in participants]
    # Mirrored footer actors repeat a participant's label under its lifeline.
    footers = [b for b in others if any(abs(b.cx - xs[p.id]) <= 6 and b.y >= model.lifelines[p.id][2] - 16 for p in participants)]
    for box in footers:
        for text in box.texts:
            text.used = True
    others = [b for b in others if b not in footers]

    unattached = 0
    for connector in connectors:
        points = connector.points
        start, end = points[0], points[-1]
        if connector.head_start and not connector.head_end:
            start, end = end, start
        source, target = lane(start[0]), lane(end[0])
        if source is None or target is None:
            unattached += 1
            continue
        if source is target and len(points) < 3:
            unattached += 1
            continue
        model.messages.append(Message(source, target, min(start[1], end[1]), "", connector.dashed, connector.stroke))
    if unattached:
        model.ledger.append(f"{unattached} arrow(s) not between lifelines, not exported")

    for box in others:
        operator = next((t for t in sorted(box.texts, key=lambda t: (t.y, t.x))
                         if t.content.strip().lower() in FRAME_OPERATORS and t.y <= box.y + 20), None)
        if operator is not None:
            head = [t for t in box.texts if t is not operator and t.y <= box.y + 20]
            guards = sorted((t for t in box.texts if t not in head and t is not operator
                             and t.content.startswith("[") and t.x <= box.x + 48), key=lambda t: t.y)
            for t in box.texts:
                t.used = t is operator or t in head or t in guards  # the rest are message labels
            if guards and not head:
                head, guards = [guards[0]], guards[1:]
            guard = " ".join(t.content for t in head).strip("[] ")
            elses = [(t.y, re.sub(r"^else\b\s*[·:-]?\s*", "", t.content.strip("[] "), flags=re.IGNORECASE)) for t in guards]
            model.frames.append(Frame(operator.content.strip().lower(), guard, box.y, box.y + box.h, box, elses))
            continue
        text = " ".join(t.content for t in sorted(box.texts, key=lambda t: (t.y, t.x)))
        if not text:
            continue
        covered = [p for p in participants if box.x - 4 <= xs[p.id] <= box.x + box.w + 4]
        if covered:
            model.notes.append(Note(covered, "over", box.y, text, box))
        else:
            left = [p for p in participants if xs[p.id] < box.x]
            anchor = left[-1] if left else participants[0]
            model.notes.append(Note([anchor], "right" if left else "left", box.y, text, box))

    # A message label sits just above its arrow, or beside a self-loop.
    shaped = []
    for message in model.messages:
        if message.source is message.target:
            x = xs[message.source.id]
            shaped.append(_Shape(message, [(x, message.y), (x + 60, message.y), (x + 60, message.y + 32)]))
        else:
            shaped.append(_Shape(message, [(xs[message.source.id], message.y), (xs[message.target.id], message.y)]))
    _place_labels(shaped, [t for t in texts if not t.used])
    for shape in shaped:
        shape.message.label = shape.label
    model.messages.sort(key=lambda m: m.y)


@dataclass
class _Shape:
    message: Message
    points: list[tuple[float, float]]
    label: str = ""
