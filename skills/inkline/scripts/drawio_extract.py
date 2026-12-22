#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from a draw.io file.

The deterministic half of the draw.io import: it decodes raw XML, deflate+base64
payloads and PNG or SVG exports with an embedded diagram, resolves every shape
to absolute coordinates and reports structural signals. It makes no design
decision; board_ir.py holds what the board importers share.

Usage:
    python3 drawio_extract.py <file.drawio> [--page N|NAME] [--json]
                             [--max-rows N] [--out PATH]

The default output is a Markdown digest; ``--json`` emits the full IR.
Exit codes: 0 ok, 2 unreadable or unsupported input.
"""

from __future__ import annotations

import argparse
import base64
import html
import math
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn
from urllib.parse import unquote
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I drops the script dir

import board_ir as ir  # noqa: E402

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_XML_BYTES = 64 * 1024 * 1024
MAX_PAGES = 100
MAX_CELLS_PER_PAGE = 10000

_escape_inline = ir.escape_inline


class PayloadTooLarge(ValueError):
    """Compressed data expands beyond the supported limit."""


def _fail(message: str) -> NoReturn:
    print(f"drawio_extract: {message}", file=sys.stderr)
    raise SystemExit(2)


def _too_large(what: str) -> NoReturn:
    _fail(f"{what} exceeds the {MAX_XML_BYTES // (1024 * 1024)} MiB limit")


# --- containers and payloads --------------------------------------------------


def _decompress_limited(data: bytes, wbits: int, limit: int = MAX_XML_BYTES) -> bytes:
    """Never produce more than limit + 1 bytes, whatever the input claims."""
    stream = zlib.decompressobj(wbits)
    output = stream.decompress(data, limit + 1)
    if len(output) > limit:
        raise PayloadTooLarge(f"decoded payload exceeds {limit} bytes")
    if not stream.eof:
        raise zlib.error("incomplete compressed payload")
    return output


def _inflate(payload: str) -> str | None:
    """Undo draw.io's URL-encode, deflate, base64 pipeline."""
    try:
        raw = base64.b64decode(payload, validate=False)
    except ValueError:
        return None
    for wbits in (-15, 15, 47):
        try:
            data = _decompress_limited(raw, wbits)
        except PayloadTooLarge:
            _too_large("decoded diagram")
        except zlib.error:
            continue
        return unquote(data.decode("utf-8", "replace"))
    return None


def _png_chunks(data: bytes):
    position = len(PNG_MAGIC)
    while position + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        end = position + 8 + length
        if end + 4 > len(data):
            _fail("PNG has a truncated metadata chunk")
        yield kind, data[position + 8:end]
        if kind == b"IEND":
            return
        position = end + 4


def _png_embedded_xml(data: bytes) -> str | None:
    for kind, body in _png_chunks(data):
        if kind not in (b"tEXt", b"zTXt", b"iTXt"):
            continue
        key, _, value = body.partition(b"\x00")
        if key.lower() != b"mxfile":
            continue
        try:
            if kind == b"zTXt":  # one method byte, then zlib
                value = _decompress_limited(value[1:], 15)
            elif kind == b"iTXt":  # flag, method, language, translated key, text
                compressed = value[:1] == b"\x01"
                value = value[2:].split(b"\x00", 2)[-1]
                if compressed:
                    value = _decompress_limited(value, 15)
        except PayloadTooLarge:
            _too_large("embedded PNG diagram")
        except (ValueError, zlib.error):
            _fail("PNG has invalid compressed draw.io metadata")
        return unquote(value.decode("utf-8", "replace"))
    return None


def _svg_embedded_xml(text: str) -> str | None:
    for match in re.finditer(r"\bcontent\s*=\s*([\"'])(.*?)\1", text, re.I | re.S):
        candidate = html.unescape(match.group(2))
        if "<mxfile" in candidate or "<mxGraphModel" in candidate:
            return candidate
    return None


def load_mxfile(path: Path) -> str:
    """The <mxfile> or bare <mxGraphModel> XML of any supported input."""
    size = path.stat().st_size
    if size > MAX_INPUT_BYTES:
        _fail(f"{path.name}: input is {size} bytes; maximum is "
              f"{MAX_INPUT_BYTES // (1024 * 1024)} MiB")
    data = path.read_bytes()
    if data.startswith(PNG_MAGIC):
        return _png_embedded_xml(data) or _fail(f"{path.name}: PNG has no embedded draw.io diagram")
    text = data.decode("utf-8-sig", "replace").strip()
    if "<mxfile" in text or "<mxGraphModel" in text:
        return text
    if "<svg" in text[:2000]:
        return _svg_embedded_xml(text) or _fail(f"{path.name}: SVG has no embedded draw.io diagram")
    inflated = _inflate(text)
    if inflated and "<mxGraphModel" in inflated:
        return inflated
    _fail(f"{path.name}: not a draw.io file (no mxfile, mxGraphModel, or payload)")


def _parse_xml(xml: str, source: str) -> ET.Element:
    """Declarations are refused outright: they can expand or fetch data."""
    upper = xml.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        _fail(f"{source}: DTD and entity declarations are not supported")
    try:
        return ET.fromstring(xml)
    except (ET.ParseError, ValueError) as error:
        _fail(f"{source}: malformed XML ({error})")


# --- styles, labels and shapes ------------------------------------------------


def parse_style(style: str | None) -> dict[str, str]:
    parts = (part.strip().partition("=") for part in (style or "").split(";") if part.strip())
    return {key.strip(): value.strip() if sep else "1" for key, sep, value in parts}


def clean_label(value: str | None) -> str:
    """draw.io labels are often HTML fragments; flatten them to text lines."""
    text = re.sub(r"<br\s*/?>|</p\s*>|</div\s*>", "\n", value or "", flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("\xa0", " ")
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line).strip()


# Style key or shape= prefix -> canonical shape; the first match wins.
SHAPES = dict(
    swimlane="swimlane", ellipse="ellipse", rhombus="rhombus", triangle="triangle",
    cylinder="cylinder", cylinder3="cylinder", hexagon="hexagon", cloud="cloud",
    actor="actor", umlActor="actor", note="note", card="card", step="step",
    process="process", parallelogram="parallelogram", document="document",
    datastore="cylinder", umlLifeline="lifeline", umlFrame="frame", table="table",
    tableRow="table-row", partialRectangle="table-row", image="image", text="text",
    group="group",
)
STENCILS = {
    "aws": "aws", "azure": "azure", "gcp": "gcp", "kubernetes": "kubernetes",
    "cisco": "network", "veeam": "infra", "flowchart": "flowchart", "bpmn": "bpmn",
    "er": "er", "sysml": "uml", "archimate": "archimate",
}


def classify_shape(style: dict[str, str]) -> str:
    raw = style.get("shape", "")
    if not raw:
        return next((name for key, name in SHAPES.items() if key in style), "rect")
    for key, name in SHAPES.items():
        if raw.startswith(key):
            return name
    for stencil, family in STENCILS.items():
        if raw.startswith(f"mxgraph.{stencil}"):
            return f"icon:{family}"
    return f"shape:{raw}"


def shape_family(shape: str) -> str:
    if shape.startswith("icon:"):
        return shape.split(":", 1)[1]
    return "custom" if shape.startswith("shape:") else shape


# --- one page -------------------------------------------------------------------


@dataclass
class Node:
    """Field order is the JSON key order."""

    id: str
    label: str = ""
    shape: str = "rect"
    parent: str | None = None
    depth: int = 0
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    fill: str = ""
    stroke: str = ""
    font_color: str = ""
    dashed: bool = False
    rounded: bool = False
    container: bool = False
    children: list[str] = field(default_factory=list)
    link: str = ""
    attrs: dict[str, str] = field(default_factory=dict)
    in_degree: int = 0
    out_degree: int = 0


@dataclass
class Edge:
    id: str
    source: str | None
    target: str | None
    label: str = ""
    dashed: bool = False
    bidirectional: bool = False
    undirected: bool = False
    style_name: str = ""
    waypoints: int = 0
    stroke: str = ""


@dataclass
class Page(ir.Page):
    hidden_cells: int = 0


@dataclass
class Cell:
    element: ET.Element
    value: str
    attrs: dict[str, str]

    def get(self, key: str) -> str | None:
        return self.element.get(key)


def _num(element: ET.Element | None, key: str) -> float:
    if element is None:
        return 0.0
    try:
        value = float(element.get(key, "0") or 0)
    except (OverflowError, ValueError):
        return 0.0
    if not math.isfinite(value):
        _fail(f"invalid geometry: {key} must be finite")
    return value


def _cells(root: ET.Element, index: int) -> dict[str, Cell]:
    """Cells by id in document order, unwrapping <object> and <UserObject>."""
    if len(root) > MAX_CELLS_PER_PAGE:
        _fail(f"page {index}: cell limit exceeded (max {MAX_CELLS_PER_PAGE})")
    cells: dict[str, Cell] = {}
    for element in root:
        if element.tag == "mxCell":
            inner, cell_id, value, attrs = element, element.get("id"), element.get("value", ""), {}
        elif element.tag in ("object", "UserObject"):
            inner = element.find("mxCell")
            if inner is None:
                continue
            cell_id = element.get("id") or inner.get("id")
            value = element.get("label", "")
            attrs = {k: v for k, v in element.attrib.items()
                     if k not in ("id", "label", "placeholders")}
        else:
            continue
        if not cell_id:
            continue
        if cell_id in cells:
            _fail(f"page {index}: duplicate cell id")
        cells[cell_id] = Cell(inner, value, attrs)
    return cells


def _hidden(cells: dict[str, Cell]) -> set[str]:
    """A cell is hidden when it, or an ancestor such as a layer, has visible="0"."""
    known: dict[str, bool] = {}
    for start in cells:
        chain: dict[str, None] = {}
        current, result = start, False
        while current in cells and current not in chain:
            if current in known:
                result = known[current]
                break
            chain[current] = None
            if cells[current].get("visible") == "0":
                result = True
                break
            current = cells[current].get("parent") or ""
        known.update(dict.fromkeys(chain, result))
    return {cell_id for cell_id, hidden in known.items() if hidden}


def _node(cell_id: str, cell: Cell, style: dict[str, str]) -> Node:
    geometry = cell.element.find("mxGeometry")
    return Node(
        id=cell_id,
        label=clean_label(cell.value),
        shape=classify_shape(style),
        parent=cell.get("parent"),
        x=_num(geometry, "x"),
        y=_num(geometry, "y"),
        w=_num(geometry, "width"),
        h=_num(geometry, "height"),
        fill=style.get("fillColor", ""),
        stroke=style.get("strokeColor", ""),
        font_color=style.get("fontColor", ""),
        dashed=style.get("dashed") == "1",
        rounded=style.get("rounded") == "1",
        container=style.get("container") == "1" or "swimlane" in style,
        link=cell.attrs.get("link", ""),
        attrs={k: v for k, v in cell.attrs.items() if k not in ("link", "tooltip")},
    )


def _resolve(page: Page, offsets: dict[str, tuple[float, float]]) -> None:
    """Turn parent-relative geometry into absolute boxes, whatever the cell order."""
    nodes = page.node_map
    done: dict[str, tuple[float, float, int]] = {}
    for node in page.nodes:
        chain: dict[str, Node] = {}
        current: Node | None = node
        while current is not None and current.id not in done:
            if current.id in chain:
                _fail(f"page {page.index}: parent cycle")
            chain[current.id] = current
            current = nodes.get(current.parent or "")
        x, y, depth = (0.0, 0.0, -1) if current is None else done[current.id]
        for current in reversed(chain.values()):
            dx, dy = current.x, current.y
            parent = nodes.get(current.parent or "")
            if parent is not None and current.id in offsets:
                # Relative geometry is a fraction of the parent's size plus an offset.
                dx, dy = dx * parent.w + offsets[current.id][0], dy * parent.h + offsets[current.id][1]
            x, y, depth = dx + x, dy + y, depth + 1
            if not (math.isfinite(x) and math.isfinite(y)):
                _fail(f"page {page.index}: geometry overflow")
            done[current.id] = (x, y, depth)
    for node in page.nodes:
        node.x, node.y, node.depth = done[node.id]
        parent = nodes.get(node.parent or "")
        if parent is not None:
            parent.children.append(node.id)
            parent.container = True


def _edge(cell_id: str, cell: Cell, notes: list[str], nodes: dict[str, Node]) -> Edge:
    style = parse_style(cell.get("style"))
    geometry = cell.element.find("mxGeometry")
    points = [] if geometry is None else geometry.findall(".//mxPoint")
    source, target = cell.get("source"), cell.get("target")
    tail = style.get("startArrow", "none") not in ("none", "0", "")
    head = style.get("endArrow", "classic") not in ("none", "0", "")
    # The arrowheads, not the drawing order, say which way the relation points.
    if tail and not head:
        source, target = target, source
    return Edge(
        id=cell_id,
        source=source if source in nodes else None,
        target=target if target in nodes else None,
        label=" / ".join(part for part in (clean_label(cell.value), *notes) if part),
        dashed=style.get("dashed") == "1",
        bidirectional=tail and head,
        undirected=not tail and not head,
        style_name=style.get("shape", "") or ("orthogonal" if style.get("edgeStyle") else ""),
        waypoints=sum(1 for point in points if point.get("as") is None),
        stroke=style.get("strokeColor", ""),
    )


def _model(diagram: ET.Element, index: int) -> ET.Element | None:
    model = diagram.find(".//mxGraphModel")
    if model is not None:
        return model
    text = (diagram.text or "").strip()
    inflated = _inflate(text) if text else None
    if not inflated:
        return None
    model = _parse_xml(inflated, f"page {index}")
    return model if model.tag == "mxGraphModel" else model.find(".//mxGraphModel")


def parse_page(diagram: ET.Element, index: int) -> Page:
    page = Page(index=index, id=diagram.get("id") or f"page-{index}",
                name=diagram.get("name") or f"Page-{index + 1}")
    model = _model(diagram, index)
    root = None if model is None else model.find("root")
    if root is None:
        return page
    cells = _cells(root, index)
    hidden = _hidden(cells)
    page.hidden_cells = sum(
        1 for cell_id in hidden
        if cells[cell_id].get("vertex") == "1" or cells[cell_id].get("edge") == "1"
    )
    shown = {cell_id: cell for cell_id, cell in cells.items() if cell_id not in hidden}

    edge_notes: dict[str, list[str]] = {}
    offsets: dict[str, tuple[float, float]] = {}
    for cell_id, cell in shown.items():
        if cell.get("edge") == "1" or cell.get("vertex") != "1":
            continue
        style = parse_style(cell.get("style"))
        parent = cell.get("parent")
        owner = cells.get(parent or "")
        # An edge label is a vertex hanging off an edge: fold it into the edge.
        if (owner and owner.get("edge") == "1") or "edgeLabel" in style:
            text = clean_label(cell.value)
            if parent and text:
                edge_notes.setdefault(parent, []).append(text)
            continue
        geometry = cell.element.find("mxGeometry")
        if geometry is not None and geometry.get("relative") == "1":
            offset = geometry.find("mxPoint[@as='offset']")
            offsets[cell_id] = (_num(offset, "x"), _num(offset, "y"))
        page.nodes.append(_node(cell_id, cell, style))
    _resolve(page, offsets)

    nodes = page.node_map
    page.edges = [
        _edge(cell_id, cell, edge_notes.get(cell_id, []), nodes)
        for cell_id, cell in shown.items() if cell.get("edge") == "1"
    ]
    ir.count_degrees(page)
    return page


def parse_file(path: Path) -> list[Page]:
    root = _parse_xml(load_mxfile(path), path.name)
    if root.tag == "mxGraphModel":
        wrapper = ET.Element("diagram", {"name": path.stem, "id": "single"})
        wrapper.append(root)
        return [parse_page(wrapper, 0)]
    diagrams = root.findall("diagram")
    if not diagrams:
        _fail(f"{path.name}: mxfile contains no <diagram> pages")
    if len(diagrams) > MAX_PAGES:
        _fail(f"page limit exceeded (max {MAX_PAGES})")
    return [parse_page(diagram, index) for index, diagram in enumerate(diagrams)]


# --- signals and output -------------------------------------------------------


def _lanes_line_up(boxes: list[Node], tolerance: float = 8.0) -> bool:
    """Lanes share a left edge and width, or a top edge and height."""
    def level(key: str) -> bool:
        values = [getattr(box, key) for box in boxes]
        return max(values) - min(values) <= tolerance

    return len(boxes) >= 2 and ((level("x") and level("w")) or (level("y") and level("h")))


def _hints(facts: dict) -> list[str]:
    """Candidate diagram types, strongest signal first."""
    shapes, page = facts["shapes"], facts["page"]
    lanes = [n for n in page.nodes if n.shape == "swimlane" and n.children]
    cloud = any(f in shapes for f in ("aws", "azure", "gcp", "kubernetes", "network"))
    rules = (
        ("sequence", shapes.get("lifeline")),
        ("er", shapes.get("table") or shapes.get("er")),
        ("swimlane", _lanes_line_up(lanes)),
    )
    hints = [name for name, hit in rules if hit] + ir.shape_hints(facts)
    rules = (
        ("architecture", cloud),
        ("nested", facts["containers"] and not shapes.get("swimlane")),
        ("tree", ir.looks_like_tree(facts)),
        ("architecture", page.edges),
    )
    hints += [name for name, hit in rules if hit]
    return hints or ["architecture"]


def analyze(page: Page) -> dict:
    return ir.analyze(page, family=shape_family, hints=_hints, is_orphan=lambda n: True,
                      one_way_only=False, shape_order=lambda item: -item[1])


def page_bounds(page: Page) -> tuple[float, float, float, float]:
    return ir.page_bounds(page, "canvas span overflow", check_ratio=False)


def digest(path: Path, pages: list[Page], selected: list[Page], max_rows: int) -> str:
    out = ir.overview("draw.io", path, pages)
    for page in selected:
        hidden = ([f'- hidden cells skipped: {page.hidden_cells} (visible="0" on the cell or its layer)']
                  if page.hidden_cells else [])
        out.append("")
        out += ir.report(f"## Page {page.index} — {ir.escape_inline(page.name)}", page,
                         analyze(page), page_bounds(page), max_rows, after_shapes=hidden)
    out.append("")
    return "\n".join(out)


def to_json(path: Path, pages: list[Page], selected: list[Page]) -> str:
    return ir.dumps({
        "source": str(path),
        "pages_total": len(pages),
        "pages": [
            {"id": p.id, "name": p.name, "index": p.index,
             **ir.page_payload(p, page_bounds(p), analyze(p), "hidden_cells")}
            for p in selected
        ],
    })


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract a normalized intermediate representation (IR) from a draw.io file.")
    parser.add_argument("file", help=".drawio / .xml / .drawio.png / .drawio.svg")
    parser.add_argument("--page", help="page index, page name, or 'all' (default: first page)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40,
                        help="rows per table in the Markdown digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        parser.error("--max-rows must be at least 1")

    path = Path(args.file)
    if not path.is_file():
        _fail(f"{path}: no such file")
    try:
        pages = parse_file(path)
        selected = ir.select_pages(pages, args.page, fold=str.lower)
        text = (to_json(path, pages, selected) if args.json
                else digest(path, pages, selected, args.max_rows))
        ir.write_output(text, args.out, reason=str)
    except ir.BoardError as error:
        _fail(str(error))
    return 0


if __name__ == "__main__":
    ir.configure_stdout_utf8()
    raise SystemExit(main())
