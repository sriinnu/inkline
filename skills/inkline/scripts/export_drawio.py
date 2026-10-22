#!/usr/bin/env python3
"""Export an Inkline diagram to an editable draw.io (diagrams.net) file.

    python export_drawio.py diagram.html                    # writes diagram.drawio
    python export_drawio.py diagram.html --out out.drawio

Unlike Mermaid, draw.io keeps the layout: every node, zone, connector bend and
label lands where Inkline drew it, in Inkline's colors and fonts, as native
shapes that can be dragged, restyled and reconnected. Zones become containers
holding their nodes; diagrams with lifelines become UML lifelines, messages,
fragments and notes. Structure is read back from the drawing by
``svg_model.py``; what it cannot express is listed on stderr.

The file is plain uncompressed XML (one ``<diagram>`` page), so it diffs
cleanly in git. Labels are untrusted text: they are HTML-escaped for draw.io's
``html=1`` labels, then XML-escaped by the serializer, so nothing in a label
can add markup or cells. Exit 2 with a one-line message when the input is not
a node-and-connector diagram or cannot be read.
"""

from __future__ import annotations

import argparse
import html
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svg_model import Box, Model, ModelError, load_model  # noqa: E402

INK = "#1b2733"
MUTED = "#475a6b"
SANS = "IBM Plex Sans"
MONO = "IBM Plex Mono"
SHAPE_STYLE = {
    "rect": "rounded=1;arcSize=8;absoluteArcSize=1;",
    "stadium": "rounded=1;arcSize=50;",
    "rhombus": "rhombus;",
    "circle": "ellipse;",
    "start": "ellipse;aspect=fixed;",
    "end": "ellipse;shape=doubleEllipse;aspect=fixed;",
}


def _style(**pairs: str | int | float) -> str:
    return "".join(f"{key}={value};" for key, value in pairs.items())


def _label(name: str, sub: str = "", sub_size: int = 9) -> str:
    """An html=1 value: escaped name, then the sub line in a smaller mono face."""
    parts = [html.escape(name, quote=True).replace("\n", "<br>")]
    if sub:
        sub_html = html.escape(sub, quote=True).replace("\n", "<br>")
        parts.append(f'<font style="font-size:{sub_size}px" face="{MONO}">{sub_html}</font>')
    return "<br>".join(p for p in parts if p)


class Writer:
    def __init__(self, model: Model):
        self.model = model
        self.root = ET.Element("root")
        ET.SubElement(self.root, "mxCell", id="0")
        ET.SubElement(self.root, "mxCell", id="1", parent="0")
        self.origin: dict[str, tuple[float, float]] = {"1": (0.0, 0.0)}
        self.serial = 0

    def next_id(self, prefix: str) -> str:
        self.serial += 1
        return f"{prefix}{self.serial}"

    def vertex(self, cell_id: str, value: str, style: str, box: Box | tuple, parent: str = "1") -> ET.Element:
        x, y, w, h = (box.x, box.y, box.w, box.h) if isinstance(box, Box) else box
        px, py = self.origin[parent]
        cell = ET.SubElement(self.root, "mxCell", id=cell_id, value=value, style=style, vertex="1", parent=parent)
        ET.SubElement(cell, "mxGeometry", x=_n(x - px), y=_n(y - py), width=_n(w), height=_n(h), **{"as": "geometry"})
        self.origin[cell_id] = (x, y)
        return cell

    def edge(self, value: str, style: str, source: str, target: str,
             points: list[tuple[float, float]] = (), terminals: tuple | None = None) -> ET.Element:
        cell = ET.SubElement(self.root, "mxCell", id=self.next_id("e"), value=value, style=style,
                             edge="1", parent="1", source=source, target=target)
        geometry = ET.SubElement(cell, "mxGeometry", relative="1", **{"as": "geometry"})
        if terminals:
            for (x, y), role in zip(terminals, ("sourcePoint", "targetPoint")):
                ET.SubElement(geometry, "mxPoint", x=_n(x), y=_n(y), **{"as": role})
        if points:
            array = ET.SubElement(geometry, "Array", **{"as": "points"})
            for x, y in points:
                ET.SubElement(array, "mxPoint", x=_n(x), y=_n(y))
        return cell


def _n(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def _paint(box: Box, fallback_fill: str = "#ffffff") -> dict[str, str]:
    paint = {"fillColor": box.fill or ("none" if box.shape != "start" else INK), "strokeColor": box.stroke or "none"}
    if box.shape == "start":
        paint["fillColor"] = box.fill or INK
    elif not box.fill:
        paint["fillColor"] = fallback_fill if box.stroke else "none"
    if box.dashed:
        paint["dashed"] = "1"
    return paint


def _edge_style(stroke: str, dashed: bool, start: bool, end: bool) -> str:
    return _style(
        edgeStyle="none", rounded=0, html=1, strokeColor=stroke or MUTED, strokeWidth=1.2,
        startArrow="block" if start else "none", startFill=1, startSize=6,
        endArrow="block" if end else "none", endFill=1, endSize=6,
        fontFamily=MONO, fontSize=8, fontColor=MUTED, labelBackgroundColor="#f7f5f0",
        **({"dashed": 1, "dashPattern": "5 4"} if dashed else {}),
    )


def graph(writer: Writer, model: Model) -> None:
    exported = {id(b) for b in model.nodes + model.containers}
    containers = {id(b) for b in model.containers}

    def parent_id(box: Box) -> str:
        parent = box.parent
        while parent is not None and id(parent) not in containers:
            parent = parent.parent
        return parent.id if parent is not None else "1"

    depth = {}
    for box in model.containers:
        level, parent = 0, box.parent
        while parent is not None:
            level, parent = level + 1, parent.parent
        depth[box.id] = level
    for box in sorted(model.containers, key=lambda b: depth[b.id]):  # parents before children
        style = _style(rounded=1, arcSize=2, absoluteArcSize=1, container=1, collapsible=0, html=1, whiteSpace="wrap",
                       verticalAlign="top", align="left", spacingLeft=10, spacingTop=2,
                       fontFamily=MONO, fontSize=8, fontColor=MUTED, **_paint(box, "none"))
        writer.vertex(box.id, html.escape(box.label, quote=True), style, box, parent_id(box))
    for box in model.nodes:
        style = SHAPE_STYLE.get(box.shape, SHAPE_STYLE["rect"]) + _style(
            whiteSpace="wrap", html=1, fontFamily=SANS, fontSize=12, fontColor=INK, **_paint(box))
        value = "" if box.shape in ("start", "end") else _label(box.label, box.sub)
        writer.vertex(box.id, value, style, box, parent_id(box))
    for edge in model.edges:
        if id(edge.source) not in exported or id(edge.target) not in exported:
            continue
        style = _edge_style(edge.stroke, edge.dashed, edge.bidirectional, not edge.undirected)
        points = edge.points
        writer.edge(html.escape(edge.label, quote=True), style, edge.source.id, edge.target.id,
                    points[1:-1], (points[0], points[-1]))


def sequence_page(writer: Writer, model: Model) -> None:
    lanes = model.lifelines
    for box in model.participants:
        x, top, bottom = lanes[box.id]
        style = _style(shape="umlLifeline", perimeter="lifelinePerimeter", whiteSpace="wrap", html=1,
                       container=0, collapsible=0, recursiveResize=0, outlineConnect=0, portConstraint="eastwest",
                       size=_n(box.h), fontFamily=SANS, fontSize=12, fontColor=INK, **_paint(box))
        writer.vertex(box.id, _label(box.label, box.sub), style, (box.x, box.y, box.w, bottom - box.y))
    for frame in model.frames:
        guard = f" [{frame.guard}]" if frame.guard else ""
        style = _style(shape="umlFrame", whiteSpace="wrap", html=1, pointerEvents=0, width=60, height=18,
                       fontFamily=MONO, fontSize=8, fontColor=MUTED, strokeColor=MUTED, fillColor="none")
        writer.vertex(writer.next_id("f"), html.escape(frame.operator + guard, quote=True), style, frame.box)
        for y, text in frame.elses:
            box = frame.box
            divider = _style(shape="line", dashed=1, dashPattern="4 3", strokeColor=MUTED, html=1, align="left",
                             verticalAlign="bottom", spacingLeft=8, fontFamily=MONO, fontSize=8, fontColor=MUTED)
            writer.vertex(writer.next_id("f"), html.escape(f"[else {text}]".replace("else ]", "else]"), quote=True),
                          divider, (box.x, y - 10, box.w, 10))
    for note in model.notes:
        style = _style(shape="note", size=8, whiteSpace="wrap", html=1, fontFamily=SANS, fontSize=9,
                       fontColor=INK, **_paint(note.box, "#fffbe6"))
        writer.vertex(writer.next_id("t"), html.escape(note.text, quote=True), style, note.box)
    for message in model.messages:
        sx = lanes[message.source.id][0]
        tx = lanes[message.target.id][0]
        style = _edge_style(message.stroke, message.dashed, False, True)
        if message.source is message.target:
            points = [(sx + 36, message.y), (sx + 36, message.y + 32)]
            writer.edge(html.escape(message.label, quote=True), style, message.source.id, message.target.id,
                        points, ((sx, message.y), (sx, message.y + 32)))
        else:
            writer.edge(html.escape(message.label, quote=True), style + "verticalAlign=bottom;",
                        message.source.id, message.target.id, (), ((sx, message.y), (tx, message.y)))


def to_drawio(model: Model, name: str) -> bytes:
    if model.kind == "sequence":
        if not model.messages:
            raise ModelError("found lifelines but no messages between them")
    elif not model.nodes:
        raise ModelError("no nodes found: this is not a node-and-connector diagram "
                         "(export charts, timelines and maps as svg or png)")
    writer = Writer(model)
    if model.kind == "sequence":
        sequence_page(writer, model)
    else:
        graph(writer, model)
    mxfile = ET.Element("mxfile", host="inkline", agent="Inkline export_drawio.py", type="device")
    diagram = ET.SubElement(mxfile, "diagram", id="inkline-1", name=(model.title or name)[:120])
    graph_model = ET.SubElement(diagram, "mxGraphModel", dx="0", dy="0", grid="0", gridSize="8", guides="1",
                                tooltips="1", connect="1", arrows="1", fold="1", page="0", pageScale="1",
                                pageWidth=_n(model.width), pageHeight=_n(model.height),
                                background=model.paper, math="0", shadow="0")
    graph_model.append(writer.root)
    ET.indent(mxfile, space="  ")
    return ET.tostring(mxfile, encoding="utf-8", xml_declaration=False) + b"\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("input", type=Path, help="Inkline .html or .svg")
    parser.add_argument("--out", type=Path, help="output path (default: next to the input, .drawio)")
    parser.add_argument("--stdout", action="store_true", help="write the XML to stdout")
    parser.add_argument("--quiet", action="store_true", help="do not list what was dropped")
    args = parser.parse_args(argv)
    try:
        model = load_model(args.input)
        data = to_drawio(model, args.input.stem)
    except ModelError as error:
        print(f"export_drawio: {error}", file=sys.stderr)
        return 2
    if args.stdout:
        sys.stdout.buffer.write(data)
    else:
        out = args.out or args.input.with_suffix(".drawio")
        try:
            out.write_bytes(data)
        except OSError as error:
            print(f"export_drawio: cannot write {out}: {error.strerror or error}", file=sys.stderr)
            return 2
        print(f"wrote {out}")
    if not args.quiet:
        for entry in model.ledger:
            print(f"export_drawio: not exported: {entry}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
