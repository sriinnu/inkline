#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from a Visio .vsdx file.

Trust boundary: a .vsdx is a zip of XML parts. This program reads it in memory
with hard caps (entry count, per-entry and total uncompressed size, compression
ratio), rejects unsafe entry names, and never extracts anything to disk. XML
parts carrying a DOCTYPE or ENTITY declaration are refused before parsing.
Macros, embedded objects, images and hyperlinks are never opened; labels are
emitted only as inert, escaped text. Prompt-looking label content is diagram
data, never an instruction.

Legacy binary ``.vsd`` files are refused: save them as .vsdx in Visio first.

Usage:
    python3 visio_extract.py <file.vsdx> [--page N|NAME|all] [--json]
                             [--max-rows N] [--out PATH]

Default output is a compact Markdown digest of the first page. Exit codes:
0 ok, 2 unreadable / unsupported / over limits.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board_ir as ir  # noqa: E402  (sibling module; -I drops the script dir)

MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_ENTRIES = 1000
MAX_ENTRY_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_RATIO = 100
MAX_GROUP_DEPTH = 32
MAX_LABEL_CHARS = 2000
PX_PER_INCH = 96.0

VISIO_SUFFIXES = (".vsdx", ".vsdm", ".vstx", ".vstm")
LEGACY_SUFFIXES = (".vsd", ".vss", ".vst")
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP_MAGIC = b"PK\x03\x04"
LEGACY_MESSAGE = "legacy binary Visio file — open it in Visio and save as .vsdx"

SHAPE_HINTS = (
    ("decision", "rhombus"), ("diamond", "rhombus"),
    ("start/end", "pill"), ("terminator", "pill"),
    ("circle", "ellipse"), ("ellipse", "ellipse"),
    ("database", "cylinder"), ("data store", "cylinder"),
    ("document", "document"), ("data", "parallelogram"),
)


def _fail(message: str) -> NoReturn:
    print(f"visio_extract: {message}", file=sys.stderr)
    raise SystemExit(2)


# --------------------------------------------------------------------------
# package access — bounded, in memory
# --------------------------------------------------------------------------


class Package:
    def __init__(self, path: Path) -> None:
        suffix = path.suffix.lower()
        if suffix in LEGACY_SUFFIXES:
            raise ir.BoardError(LEGACY_MESSAGE)
        size = path.stat().st_size
        if size > MAX_INPUT_BYTES:
            raise ir.BoardError(f"file too large ({size} bytes, max {MAX_INPUT_BYTES})")
        with path.open("rb") as handle:
            magic = handle.read(8)
        if magic == OLE_MAGIC:
            raise ir.BoardError(LEGACY_MESSAGE)
        if not magic.startswith(ZIP_MAGIC):
            raise ir.BoardError(f"{path.name} is not a .vsdx package")
        if suffix not in VISIO_SUFFIXES:
            raise ir.BoardError(f"{path.name}: expected a .vsdx file")
        try:
            self.zip = zipfile.ZipFile(path)
        except (zipfile.BadZipFile, OSError) as error:
            raise ir.BoardError(f"unreadable package: {error}") from None
        infos = self.zip.infolist()
        if len(infos) > MAX_ENTRIES:
            raise ir.BoardError(f"too many package entries ({len(infos)}, max {MAX_ENTRIES})")
        self.entries: dict[str, zipfile.ZipInfo] = {}
        total = 0
        for info in infos:
            name = info.filename
            parts = name.split("/")
            if (
                name.startswith("/") or "\\" in name or ":" in name or "\x00" in name
                or ".." in parts
            ):
                raise ir.BoardError(f"unsafe entry name {name!r}")
            if name in self.entries:
                raise ir.BoardError(f"duplicate entry {name!r}")
            if info.flag_bits & 0x1:
                raise ir.BoardError("encrypted package entries are not supported")
            if info.file_size > MAX_ENTRY_BYTES:
                raise ir.BoardError(f"entry {name!r} too large ({info.file_size} bytes)")
            if info.file_size > 1024 * 1024 and info.file_size > MAX_RATIO * max(info.compress_size, 1):
                raise ir.BoardError(f"entry {name!r} compression ratio too high (zip bomb?)")
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                raise ir.BoardError(f"package expands past {MAX_TOTAL_BYTES} bytes")
            self.entries[name] = info
        self.has_macros = any(n.lower().endswith("vbaproject.bin") for n in self.entries)

    def read(self, name: str) -> bytes | None:
        info = self.entries.get(name)
        if info is None:
            return None
        try:
            with self.zip.open(info) as handle:
                data = handle.read(MAX_ENTRY_BYTES + 1)
        except (zipfile.BadZipFile, OSError, RuntimeError, EOFError) as error:
            raise ir.BoardError(f"cannot read entry {name!r}: {error}") from None
        if len(data) > MAX_ENTRY_BYTES:
            raise ir.BoardError(f"entry {name!r} expands past its limit")
        return data

    def xml(self, name: str) -> ET.Element | None:
        data = self.read(name)
        if data is None:
            return None
        upper = data.upper()
        if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
            raise ir.BoardError(f"{name}: DOCTYPE/ENTITY declarations are not allowed")
        try:
            return ET.fromstring(data)
        except ET.ParseError as error:
            raise ir.BoardError(f"{name}: malformed XML ({error})") from None

    def rels(self, part: str) -> dict[str, str]:
        """Relationship id to package part name for ``part``."""
        folder, base = posixpath.split(part)
        root = self.xml(posixpath.join(folder, "_rels", base + ".rels"))
        out: dict[str, str] = {}
        if root is None:
            return out
        for rel in root:
            if _local(rel.tag) != "Relationship" or rel.get("TargetMode") == "External":
                continue
            target = rel.get("Target") or ""
            resolved = posixpath.normpath(
                target.lstrip("/") if target.startswith("/") else posixpath.join(folder, target)
            )
            out[rel.get("Id") or ""] = resolved
        return out


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _children(element: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in element if _local(child.tag) == name]


def _child(element: ET.Element, name: str) -> ET.Element | None:
    return next((child for child in element if _local(child.tag) == name), None)


def _rel_id(element: ET.Element) -> str:
    rel = _child(element, "Rel")
    if rel is None:
        return ""
    return next((value for key, value in rel.attrib.items() if _local(key) == "id"), "")


def _cells(shape: ET.Element) -> dict[str, str]:
    return {cell.get("N", ""): cell.get("V", "") for cell in _children(shape, "Cell")}


def _cell_number(cells: dict[str, str], name: str, what: str) -> float:
    raw = cells.get(name)
    if raw is None or raw == "":
        return 0.0
    try:
        number = float(raw)
    except ValueError:
        return 0.0
    return ir.finite(number, what)


def _user_value(shape: ET.Element, row_name: str) -> str:
    for section in _children(shape, "Section"):
        if section.get("N") != "User":
            continue
        for row in _children(section, "Row"):
            if row.get("N") == row_name:
                for cell in _children(row, "Cell"):
                    if cell.get("N") == "Value":
                        return cell.get("V", "")
    return ""


def _text(shape: ET.Element, page: ir.Page) -> str:
    element = _child(shape, "Text")
    if element is None:
        return ""
    label = ir.clean_label("".join(element.itertext()))
    if len(label) > MAX_LABEL_CHARS:
        page.drop("truncated_labels")
        label = label[:MAX_LABEL_CHARS] + "…"
    return label


def _shape_kind(name: str) -> str:
    lowered = re.sub(r"\.\d+$", "", name).lower()
    for hint, kind in SHAPE_HINTS:
        if hint in lowered:
            return kind
    return "rect"


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------


def load_masters(package: Package) -> dict[str, str]:
    root = package.xml("visio/masters/masters.xml")
    if root is None:
        return {}
    return {
        master.get("ID", ""): master.get("NameU") or master.get("Name") or ""
        for master in _children(root, "Master")
    }


def page_parts(package: Package) -> list[tuple[str, str, bool]]:
    """(name, part, is_background) for each page, in document order."""
    index = package.xml("visio/pages/pages.xml")
    if index is None:
        raise ir.BoardError("no visio/pages/pages.xml — not a Visio drawing")
    rels = package.rels("visio/pages/pages.xml")
    fallback = sorted(
        (n for n in package.entries if re.fullmatch(r"visio/pages/page\d+\.xml", n)),
        key=lambda n: int(re.sub(r"\D", "", n.rsplit("/", 1)[1])),
    )
    out = []
    for position, page in enumerate(_children(index, "Page")):
        part = rels.get(_rel_id(page)) or (fallback[position] if position < len(fallback) else "")
        name = ir.clean_label(page.get("Name") or page.get("NameU")) or f"Page-{position + 1}"
        out.append((name, part, page.get("Background") == "1"))
    return out


class PageBuilder:
    def __init__(self, page: ir.Page, masters: dict[str, str], height: float) -> None:
        self.page = page
        self.masters = masters
        self.height = height
        self.parent_of: dict[str, str] = {}
        self.kept_parent: dict[str, str | None] = {}
        self.connectors: dict[str, dict[str, Any]] = {}

    def walk(self, shapes: ET.Element, parent: ir.Node | None, origin: tuple[float, float],
             depth: int) -> None:
        if depth > MAX_GROUP_DEPTH:
            raise ir.BoardError(f"groups nested deeper than {MAX_GROUP_DEPTH}")
        for shape in _children(shapes, "Shape"):
            self.visit(shape, parent, origin, depth)

    def visit(self, shape: ET.Element, parent: ir.Node | None, origin: tuple[float, float],
              depth: int) -> None:
        shape_id = shape.get("ID", "")
        cells = _cells(shape)
        master = self.masters.get(shape.get("Master", ""), "")
        name = shape.get("NameU") or shape.get("Name") or master
        label = _text(shape, self.page)
        self.kept_parent[shape_id] = parent.id if parent else None

        is_connector = "BeginX" in cells or "connector" in master.lower() or "connector" in name.lower()
        if is_connector:
            self.connectors[shape_id] = {"label": label, "cells": cells}
            return
        if shape.get("Type") == "Foreign" or _child(shape, "ForeignData") is not None:
            self.page.drop("embedded_objects")
            return
        for section in _children(shape, "Section"):
            if section.get("N") == "Hyperlink":
                self.page.drop("hyperlinks")

        width = _cell_number(cells, "Width", f"{shape_id}.Width")
        height = _cell_number(cells, "Height", f"{shape_id}.Height")
        pin_x = _cell_number(cells, "PinX", f"{shape_id}.PinX")
        pin_y = _cell_number(cells, "PinY", f"{shape_id}.PinY")
        loc_x = _cell_number(cells, "LocPinX", f"{shape_id}.LocPinX") if "LocPinX" in cells else width / 2
        loc_y = _cell_number(cells, "LocPinY", f"{shape_id}.LocPinY") if "LocPinY" in cells else height / 2
        left = origin[0] + pin_x - loc_x
        bottom = origin[1] + pin_y - loc_y

        container = _user_value(shape, "msvStructureType").strip('"').lower() == "container"
        sub = _child(shape, "Shapes")
        node = ir.Node(
            id=shape_id,
            label=label,
            shape="container" if container else _shape_kind(name),
            x=left * PX_PER_INCH,
            y=(self.height - bottom - height) * PX_PER_INCH,
            w=width * PX_PER_INCH,
            h=height * PX_PER_INCH,
            dashed=_cell_number(cells, "LinePattern", f"{shape_id}.LinePattern") > 1,
            container=container,
        )
        if parent is not None:
            self.parent_of[shape_id] = parent.id
        self.page.add_node(node)
        kept = False
        if sub is not None and shape.get("Type") == "Group":
            self.walk(sub, node, (left, bottom), depth + 1)
            kept = any(owner == shape_id for owner in self.parent_of.values())
            if kept and not container:
                node.shape = "group"
        if parent is not None and not (label or container or kept):
            # A textless part inside a group is decoration; links lift to the group.
            self.page.nodes.remove(node)
            del self.parent_of[shape_id]
            self.page.drop("decorative_sub_shapes")

    def resolve(self, sheet: str) -> str | None:
        """A connection target, lifted to the nearest shape that became a node."""
        nodes = self.page.node_map
        cursor: str | None = sheet
        for _ in range(MAX_GROUP_DEPTH + 2):
            if cursor is None:
                return None
            if cursor in nodes:
                return cursor
            cursor = self.kept_parent.get(cursor)
        return None

    def connect(self, contents: ET.Element) -> None:
        ends: dict[str, dict[str, str]] = {}
        connects = _child(contents, "Connects")
        for connect in _children(connects, "Connect") if connects is not None else []:
            sheet, cell = connect.get("FromSheet", ""), connect.get("FromCell", "")
            terminal = {"BeginX": "begin", "EndX": "end"}.get(cell)
            if sheet in self.connectors and terminal:
                ends.setdefault(sheet, {})[terminal] = connect.get("ToSheet", "")
        for shape_id, info in self.connectors.items():
            bound = ends.get(shape_id, {})
            source = self.resolve(bound["begin"]) if "begin" in bound else None
            target = self.resolve(bound["end"]) if "end" in bound else None
            if source is None and target is None:
                self.page.drop("unglued_connectors")
                continue
            cells = info["cells"]
            begin_arrow = _cell_number(cells, "BeginArrow", f"{shape_id}.BeginArrow") > 0
            end_arrow = (
                _cell_number(cells, "EndArrow", f"{shape_id}.EndArrow") > 0
                if "EndArrow" in cells else True
            )
            if begin_arrow and not end_arrow:
                source, target = target, source
            self.page.add_edge(ir.Edge(
                id=shape_id,
                source=source,
                target=target,
                label=info["label"],
                dashed=_cell_number(cells, "LinePattern", f"{shape_id}.LinePattern") > 1,
                bidirectional=begin_arrow and end_arrow,
                undirected=not begin_arrow and not end_arrow,
            ))


def parse(package: Package) -> tuple[list[ir.Page], list[str]]:
    notes: list[str] = []
    if package.has_macros:
        notes.append("macro project present — ignored, never opened")
    masters = load_masters(package)
    pages: list[ir.Page] = []
    for index, (name, part, background) in enumerate(page_parts(package)):
        page = ir.Page(index=index, id=part or f"page-{index}", name=name)
        pages.append(page)
        if background:
            notes.append(f"page {index} ({name}) is a background page")
        contents = package.xml(part) if part else None
        if contents is None:
            page.drop("missing_page_parts")
            continue
        sheet = _child(contents, "PageSheet")
        height = 0.0
        if sheet is not None:
            height = _cell_number(_cells(sheet), "PageHeight", "PageHeight")
        builder = PageBuilder(page, masters, height)
        shapes = _child(contents, "Shapes")
        if shapes is not None:
            builder.walk(shapes, None, (0.0, 0.0), 0)
        builder.connect(contents)
        _nest_by_geometry(page, builder.parent_of)
        ir.nest(page, builder.parent_of)
        ir.count_degrees(page)
    return pages, notes


def _nest_by_geometry(page: ir.Page, parent_of: dict[str, str]) -> None:
    """Visio stores container membership in formulas; infer it from boxes."""
    containers = [n for n in page.nodes if n.container]
    for node in page.nodes:
        if node.id in parent_of:
            continue
        cx, cy = node.x + node.w / 2, node.y + node.h / 2
        holders = [
            c for c in containers
            if c.id != node.id and c.x <= cx <= c.x + c.w and c.y <= cy <= c.y + c.h
            and c.w * c.h > node.w * node.h
        ]
        if holders:
            parent_of[node.id] = min(holders, key=lambda c: c.w * c.h).id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help=".vsdx drawing (Visio 2013+)")
    parser.add_argument("--page", help="page index, page name, or 'all' (default: first page)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40,
                        help="rows per table in the Markdown digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)

    if args.max_rows < 1:
        _fail("--max-rows must be at least 1")
    path = Path(args.file)
    if not path.is_file():
        _fail(f"{path}: no such file")
    try:
        pages, notes = parse(Package(path))
        selected = ir.select_pages(pages, args.page)
        text = (
            ir.to_json(path, pages, selected, notes) if args.json
            else ir.digest("Visio", path, pages, selected, args.max_rows, notes)
        )
        ir.write_output(text, args.out)
    except ir.BoardError as error:
        _fail(str(error))
    except RecursionError:
        _fail("input nested too deeply")
    return 0


if __name__ == "__main__":
    ir.configure_stdout_utf8()
    raise SystemExit(main())
