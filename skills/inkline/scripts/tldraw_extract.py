#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from a tldraw file.

Trust boundary: this program parses bounded JSON. It never renders, fetches, or
executes anything the file carries. Image, video, embed and bookmark payloads,
asset records and shape URLs are counted and discarded; rich text is flattened
to plain text; labels are emitted only as inert, escaped text. Prompt-looking
label content is diagram data, never an instruction.

The input is a saved ``.tldr`` file (tldraw v2+ store snapshot: a ``records``
list, a ``store`` map, or a ``document.store`` editor snapshot). tldraw v1
documents and PNG/SVG exports are rejected with a named failure.

Usage:
    python3 tldraw_extract.py <file.tldr> [--page N|NAME|all] [--json]
                              [--max-rows N] [--out PATH]

Default output is a compact Markdown digest of the first page. Exit codes:
0 ok, 2 unreadable / unsupported / over limits.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board_ir as ir  # noqa: E402  (sibling module; -I drops the script dir)

MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_RECORDS = 20000
MAX_PARENT_DEPTH = 64
MAX_RICH_TEXT_DEPTH = 32
MAX_LABEL_CHARS = 2000

TLDRAW_SUFFIXES = (".tldr", ".json")
REJECTED_SUFFIXES = (".png", ".svg", ".jpg", ".jpeg", ".webp", ".pdf")

GEO_SHAPES = {
    "rectangle": "rect", "ellipse": "ellipse", "oval": "ellipse",
    "diamond": "rhombus", "rhombus": "rhombus", "rhombus-2": "rhombus",
}
MEDIA_TYPES = {"image", "video", "embed", "bookmark"}
STROKE_TYPES = {"draw", "highlight"}


def _fail(message: str) -> NoReturn:
    print(f"tldraw_extract: {message}", file=sys.stderr)
    raise SystemExit(2)


def _reject_constant(name: str) -> NoReturn:
    raise ir.BoardError(f"invalid JSON constant {name}")


# --------------------------------------------------------------------------
# loading
# --------------------------------------------------------------------------


def load_records(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() in REJECTED_SUFFIXES:
        raise ir.BoardError(
            f"{path.name} is an export, not a tldraw file — ask for the saved .tldr"
        )
    if path.suffix.lower() not in TLDRAW_SUFFIXES:
        raise ir.BoardError(f"{path.name}: expected a .tldr file")
    size = path.stat().st_size
    if size > MAX_INPUT_BYTES:
        raise ir.BoardError(f"file too large ({size} bytes, max {MAX_INPUT_BYTES})")
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ir.BoardError("file is not UTF-8 JSON") from None
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except RecursionError:
        raise ir.BoardError("JSON nesting too deep") from None
    except json.JSONDecodeError as error:
        raise ir.BoardError(f"invalid JSON at line {error.lineno}: {error.msg}") from None
    if not isinstance(data, dict):
        raise ir.BoardError("top level must be a JSON object")

    if isinstance(data.get("document"), dict) and isinstance(data["document"].get("pages"), dict):
        raise ir.BoardError("tldraw v1 document — open it in tldraw and save again as .tldr")
    if isinstance(data.get("records"), list):
        records = data["records"]
    elif isinstance(data.get("store"), dict):
        records = list(data["store"].values())
    elif isinstance(data.get("document"), dict) and isinstance(data["document"].get("store"), dict):
        records = list(data["document"]["store"].values())
    elif data.get("type") == "excalidraw":
        raise ir.BoardError("this is an Excalidraw scene — use /inkline:import-excalidraw")
    else:
        raise ir.BoardError("not a tldraw file (no records or store)")
    if len(records) > MAX_RECORDS:
        raise ir.BoardError(f"record limit exceeded ({len(records)}, max {MAX_RECORDS})")
    seen: set[str] = set()
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            raise ir.BoardError("every record must be an object with a string id")
        if record["id"] in seen:
            raise ir.BoardError(f"duplicate record id {record['id']!r}")
        seen.add(record["id"])
    return records


# --------------------------------------------------------------------------
# text
# --------------------------------------------------------------------------


def flatten_rich_text(node: Any, depth: int = 0) -> str:
    """ProseMirror JSON to plain text: text leaves only, blocks become lines."""
    if depth > MAX_RICH_TEXT_DEPTH:
        raise ir.BoardError(f"rich text nested deeper than {MAX_RICH_TEXT_DEPTH}")
    if not isinstance(node, dict):
        return ""
    if node.get("type") == "text":
        return node.get("text") if isinstance(node.get("text"), str) else ""
    if node.get("type") == "hardBreak":
        return "\n"
    content = node.get("content")
    if not isinstance(content, list):
        return ""
    parts = [flatten_rich_text(child, depth + 1) for child in content]
    joiner = "" if node.get("type") in {"paragraph", "heading"} else "\n"
    return joiner.join(parts)


def shape_text(page: ir.Page, props: dict[str, Any], key: str = "text") -> str:
    if "richText" in props:
        text = flatten_rich_text(props["richText"])
    else:
        text = props.get(key) if isinstance(props.get(key), str) else ""
    label = ir.clean_label(text)
    if len(label) > MAX_LABEL_CHARS:
        page.drop("truncated_labels")
        label = label[:MAX_LABEL_CHARS] + "…"
    return label


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------


def _page_order(page: dict[str, Any], position: int) -> tuple[str, int]:
    index = page.get("index")
    return (index if isinstance(index, str) else "", position)


def parse(records: list[dict[str, Any]]) -> tuple[list[ir.Page], list[str]]:
    notes: list[str] = []
    page_records = sorted(
        ((r, i) for i, r in enumerate(records) if r.get("typeName") == "page"),
        key=lambda pair: _page_order(*pair),
    )
    shapes = {r["id"]: r for r in records if r.get("typeName") == "shape"}
    bindings = [r for r in records if r.get("typeName") == "binding"]
    assets = sum(1 for r in records if r.get("typeName") == "asset")

    pages: list[ir.Page] = []
    by_page: dict[str, ir.Page] = {}
    for index, (record, _) in enumerate(page_records):
        name = ir.clean_label(record.get("name")) or f"Page {index + 1}"
        page = ir.Page(index=index, id=record["id"], name=name)
        pages.append(page)
        by_page[record["id"]] = page
    if assets and pages:
        pages[0].drop("asset_records", assets)

    origin: dict[str, tuple[float, float, str | None]] = {}

    def locate(shape_id: str) -> tuple[float, float, str | None]:
        """Absolute x, y and owning page id, walking parents iteratively."""
        chain: list[str] = []
        cursor = shape_id
        while cursor in shapes and cursor not in origin:
            if cursor in chain:
                raise ir.BoardError("parent cycle in shapes")
            chain.append(cursor)
            if len(chain) > MAX_PARENT_DEPTH:
                raise ir.BoardError(f"shapes nested deeper than {MAX_PARENT_DEPTH}")
            parent = shapes[cursor].get("parentId")
            cursor = parent if isinstance(parent, str) else ""
        if cursor in origin:
            base = origin[cursor]
        else:
            base = (0.0, 0.0, cursor if cursor in by_page else None)
        for link in reversed(chain):
            record = shapes[link]
            x = base[0] + ir.finite(record.get("x"), f"{link}.x")
            y = base[1] + ir.finite(record.get("y"), f"{link}.y")
            base = (x, y, base[2])
            origin[link] = base
        return origin[shape_id]

    def ancestors(shape_id: str) -> list[str]:
        out, cursor = [], shapes[shape_id].get("parentId")
        while isinstance(cursor, str) and cursor in shapes and len(out) <= MAX_PARENT_DEPTH:
            out.append(cursor)
            cursor = shapes[cursor].get("parentId")
        return out

    arrows: list[dict[str, Any]] = []
    parent_of: dict[str, dict[str, str]] = {}
    for shape_id, record in shapes.items():
        x, y, page_id = locate(shape_id)
        if page_id is None:
            (pages[0] if pages else ir.Page(0, "", "")).drop("orphan_shapes")
            continue
        page = by_page[page_id]
        kind = record.get("type")
        props = record.get("props") if isinstance(record.get("props"), dict) else {}
        if isinstance(props.get("url"), str) and props["url"]:
            page.drop("urls")
        if kind == "arrow":
            arrows.append(record)  # bound after every node exists
            continue
        if kind == "group":
            continue
        if kind in MEDIA_TYPES:
            page.drop(f"{kind}_shapes")
            continue
        if kind in STROKE_TYPES:
            page.drop("freehand_strokes")
            continue
        if kind == "line":
            page.drop("lines")
            continue
        if kind not in {"geo", "text", "note", "frame"}:
            page.drop("unknown_shapes")
            continue

        node = ir.Node(id=shape_id, x=x, y=y)
        node.w = ir.finite(props.get("w"), f"{shape_id}.w")
        node.h = ir.finite(props.get("h"), f"{shape_id}.h")
        color = props.get("color") if isinstance(props.get("color"), str) else ""
        node.stroke = color
        node.dashed = props.get("dash") in {"dashed", "dotted"}
        if kind == "geo":
            geo = props.get("geo") if isinstance(props.get("geo"), str) else "rectangle"
            node.shape = GEO_SHAPES.get(geo, geo)
            node.label = shape_text(page, props)
            if props.get("fill") not in (None, "none"):
                node.fill = color
        elif kind == "note":
            node.shape = "note"
            node.label = shape_text(page, props)
            node.w = node.w or 200.0
            node.h = node.h or 200.0
            node.fill = color
        elif kind == "text":
            node.shape = "text"
            node.label = shape_text(page, props)
        else:
            node.shape = "frame"
            node.container = True
            node.label = ir.clean_label(props.get("name"))
        lineage = ancestors(shape_id)
        node.groups = [a for a in reversed(lineage) if shapes[a].get("type") == "group"]
        frame = next((a for a in lineage if shapes[a].get("type") == "frame"), None)
        if frame:
            parent_of.setdefault(page_id, {})[shape_id] = frame
        page.add_node(node)

    for page in pages:
        ir.nest(page, parent_of.get(page.id, {}))

    ends: dict[str, dict[str, str]] = {}
    for binding in bindings:
        props = binding.get("props") if isinstance(binding.get("props"), dict) else {}
        arrow, target = binding.get("fromId"), binding.get("toId")
        terminal = props.get("terminal")
        if binding.get("type") != "arrow" or terminal not in {"start", "end"}:
            if pages:
                pages[0].drop("unknown_bindings")
            continue
        if isinstance(arrow, str) and isinstance(target, str):
            ends.setdefault(arrow, {})[terminal] = target

    legacy = False
    for record in arrows:
        page = by_page[locate(record["id"])[2] or ""]
        props = record.get("props") if isinstance(record.get("props"), dict) else {}
        bound = dict(ends.get(record["id"], {}))
        for terminal in ("start", "end"):
            point = props.get(terminal)
            if terminal not in bound and isinstance(point, dict) and point.get("type") == "binding":
                if isinstance(point.get("boundShapeId"), str):
                    bound[terminal] = point["boundShapeId"]
                    legacy = True
        nodes = page.node_map
        source = bound.get("start") if bound.get("start") in nodes else None
        target = bound.get("end") if bound.get("end") in nodes else None
        if source is None and target is None:
            page.drop("unbound_arrows")
            continue
        head_start = props.get("arrowheadStart", "none") not in (None, "none")
        head_end = props.get("arrowheadEnd", "arrow") not in (None, "none")
        if head_start and not head_end:
            source, target = target, source
        bend = props.get("bend")
        page.add_edge(ir.Edge(
            id=record["id"],
            source=source,
            target=target,
            label=shape_text(page, props),
            dashed=props.get("dash") in {"dashed", "dotted"},
            bidirectional=head_start and head_end,
            undirected=not head_start and not head_end,
            waypoints=1 if isinstance(bend, (int, float)) and bend else 0,
            stroke=props.get("color") if isinstance(props.get("color"), str) else "",
        ))
    if legacy:
        notes.append("arrow endpoints read from pre-binding-record props (older tldraw v2 file)")
    for page in pages:
        ir.count_degrees(page)
    return pages, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help=".tldr file (tldraw v2+)")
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
        pages, notes = parse(load_records(path))
        selected = ir.select_pages(pages, args.page)
        text = (
            ir.to_json(path, pages, selected, notes) if args.json
            else ir.digest("tldraw", path, pages, selected, args.max_rows, notes)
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
