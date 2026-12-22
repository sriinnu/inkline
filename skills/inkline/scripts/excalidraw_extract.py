#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from an Excalidraw scene.

Trust boundary: this program parses bounded JSON. It never renders, fetches or
runs anything a scene carries. Links, embed URLs and file payloads are counted
and dropped; labels are inert, escaped text, and label content that looks like
an instruction is diagram data.

The input is a saved ``.excalidraw`` (or ``.excalidraw.json``) scene. PNG and
SVG exports are refused by name.

Usage:
    python3 excalidraw_extract.py <file.excalidraw> [--json]
                                  [--max-rows N] [--out PATH]

The default output is a Markdown digest; ``--json`` emits the full IR.
Exit codes: 0 ok, 2 unreadable, unsupported or over limits.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I drops the script dir

import board_ir as ir  # noqa: E402

MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_ELEMENTS = 10000

# Element type -> node shape. Arrows and lines are edges; text folds into its
# container; anything else is counted and dropped.
NODE_SHAPES = {
    "rectangle": "rect",
    "ellipse": "ellipse",
    "diamond": "rhombus",
    "image": "image",
    "embeddable": "embed",
    "iframe": "embed",
}
EDGE_TYPES = {"arrow", "line"}
CONTAINER_TYPES = {"frame", "magicframe"}
DISCARDED = ("freedraw_strokes", "image_payloads", "links", "embeds",
             "deleted_elements", "unknown_elements")

_escape_inline = ir.escape_inline
Element = dict[str, Any]


def _fail(message: str) -> NoReturn:
    print(f"excalidraw_extract: {message}", file=sys.stderr)
    raise SystemExit(2)


def clean_label(value: Any) -> str:
    return ir.tidy_lines(value) if isinstance(value, str) else ""


def _string(element: Element, key: str) -> str:
    value = element.get(key, "")
    return value if isinstance(value, str) else ""


def load_scene_data(path: Path) -> Element:
    suffix = path.suffix.casefold()
    if suffix in (".png", ".svg"):
        _fail(f"{path.name}: PNG/SVG exports are not supported; save the scene "
              "as .excalidraw and import that file")
    if suffix not in (".excalidraw", ".json"):
        _fail(f"{path.name}: not an Excalidraw file")
    try:
        with path.open("rb") as source:
            data = source.read(MAX_INPUT_BYTES + 1)
    except OSError as error:
        _fail(f"{path}: {error}")
    if len(data) > MAX_INPUT_BYTES:
        _fail(f"source exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MiB limit")
    try:
        document = json.loads(
            data.decode("utf-8"),
            parse_constant=lambda token: _fail(f"invalid geometry: {token} is not finite"),
        )
    except ValueError:
        _fail(f"{path.name}: not valid Excalidraw JSON")
    except RecursionError:
        _fail(f"{path.name}: Excalidraw JSON nesting exceeds the parser limit")
    if not isinstance(document, dict) or document.get("type") != "excalidraw":
        _fail(f"{path.name}: not an Excalidraw scene (missing type: excalidraw)")
    elements = document.get("elements")
    if not isinstance(elements, list):
        _fail(f"{path.name}: scene has no elements array")
    if len(elements) > MAX_ELEMENTS:
        _fail(f"element limit exceeded (max {MAX_ELEMENTS})")
    return document


def _live_elements(document: Element, scene: ir.Page) -> list[Element]:
    """Elements with a string id and type that the author has not deleted."""
    elements = [e for e in document["elements"]
                if isinstance(e, dict) and isinstance(e.get("id"), str)]
    if len({e["id"] for e in elements}) < len(elements):
        _fail("duplicate element id")
    live = []
    for element in elements:
        if not isinstance(element.get("type"), str):
            _fail("invalid element type: expected a string")
        if element.get("isDeleted"):
            scene.drop("deleted_elements")
        else:
            live.append(element)
    return live


def _node(element: Element, shape: str, label: str) -> ir.Node:
    box = [ir.finite(element.get(key, 0), key) for key in ("x", "y", "width", "height")]
    groups = element.get("groupIds")
    return ir.Node(
        element["id"], label, shape, None, 0, *box,
        fill=_string(element, "backgroundColor"),
        stroke=_string(element, "strokeColor"),
        dashed=element.get("strokeStyle") in ("dashed", "dotted"),
        container=shape == "frame",
        groups=[g for g in groups if isinstance(g, str)] if isinstance(groups, list) else [],
    )


def _add_nodes(scene: ir.Page, live: list[Element], bound: dict[str, str | None]) -> None:
    """bound maps each foldable element to its bound text, if it has any."""
    frames = 0
    for element in live:
        kind = element["type"]
        if _string(element, "link"):
            scene.drop("links")
        if kind in EDGE_TYPES or kind in ("selection", "laser"):
            continue
        if kind == "text":
            container = element.get("containerId")
            if isinstance(container, str) and container in bound:
                continue
            shape, label = "text", clean_label(element.get("text"))
        elif kind in CONTAINER_TYPES:
            frames += 1
            shape = "frame"
            label = clean_label(element.get("name")) or f"Frame {frames}"
        elif kind in NODE_SHAPES:
            shape, label = NODE_SHAPES[kind], bound[element["id"]] or ""
            # Only the box of an image or embed crosses the trust boundary.
            if shape in ("image", "embed"):
                scene.drop("image_payloads" if shape == "image" else "embeds")
        else:
            scene.drop("freedraw_strokes" if kind == "freedraw" else "unknown_elements")
            continue
        scene.add_node(_node(element, shape, label))


def _join_frames(scene: ir.Page, live: list[Element]) -> None:
    """Excalidraw frames don't nest, so every member sits at depth 1."""
    nodes = scene.node_map
    for element in live:
        frame = element.get("frameId")
        parent = nodes.get(frame) if isinstance(frame, str) else None
        member = nodes.get(element["id"])
        if parent is None or parent.shape != "frame" or member is None or member is parent:
            continue
        member.parent, member.depth = parent.id, 1
        parent.children.append(member.id)


def _edge(element: Element, label: str, nodes: dict[str, ir.Node]) -> ir.Edge:
    def binding(key: str) -> str | None:
        value = element.get(key)
        bound = value.get("elementId") if isinstance(value, dict) else None
        return bound if isinstance(bound, str) and bound in nodes else None

    start = element.get("startArrowhead")
    end = element.get("endArrowhead", "arrow" if element["type"] == "arrow" else None)
    for name, head in (("startArrowhead", start), ("endArrowhead", end)):
        if head is not None and not isinstance(head, str):
            _fail(f"invalid {name}: expected a string or null")
    source, target = binding("startBinding"), binding("endBinding")
    # A lone start arrowhead points back from the end binding.
    if start and not end:
        source, target = target, source
    points = element.get("points")
    return ir.Edge(
        element["id"], source, target, label,
        dashed=element.get("strokeStyle") in ("dashed", "dotted"),
        bidirectional=bool(start) and bool(end),
        undirected=not start and not end,
        waypoints=max(len(points) - 2, 0) if isinstance(points, list) else 0,
        stroke=_string(element, "strokeColor"),
    )


def parse_scene(path: Path, document: Element) -> ir.Page:
    name = path.stem.removesuffix(".excalidraw")
    scene = ir.Page(0, "", name, discarded=dict.fromkeys(DISCARDED, 0))
    live = _live_elements(document, scene)

    # Only shapes and arrows carry a label. Text bound to anything else (a
    # frame, a freedraw, a missing id) stays its own node.
    foldable = {e["id"] for e in live if e["type"] in NODE_SHAPES or e["type"] in EDGE_TYPES}
    texts: dict[str, list[str]] = {}
    for element in live:
        container = element.get("containerId")
        if element["type"] == "text" and isinstance(container, str) and container in foldable:
            text = clean_label(element.get("text"))
            if text:
                texts.setdefault(container, []).append(text)
    bound = {key: "\n".join(texts.get(key, [])) for key in foldable}

    _add_nodes(scene, live, bound)
    _join_frames(scene, live)
    nodes = scene.node_map
    for element in live:
        if element["type"] in EDGE_TYPES:
            scene.add_edge(_edge(element, bound[element["id"]], nodes))
    ir.count_degrees(scene)
    return scene


def analyze(scene: ir.Page) -> dict[str, Any]:
    return ir.analyze(scene, is_orphan=lambda n: n.shape != "frame", one_way_only=False)


def digest(path: Path, scene: ir.Page, max_rows: int) -> str:
    info = analyze(scene)
    name = ir.escape_inline(scene.name)
    return "\n".join([
        f"# Excalidraw IR — {ir.escape_inline(path.name)}",
        "",
        f"1 scene: {name} ({len(scene.nodes)}n/{len(scene.edges)}e)",
        "",
        *ir.report(f"## Scene — {name}", scene, info, ir.page_bounds(scene), max_rows,
                   after_budget=ir.discarded_lines(scene.discarded.items())),
        "",
    ])


def to_json(path: Path, scene: ir.Page) -> str:
    return ir.dumps({
        "source": str(path),
        "scene": {"name": scene.name,
                  **ir.page_payload(scene, ir.page_bounds(scene), analyze(scene))},
    })


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract a normalized intermediate representation (IR) from an Excalidraw scene.")
    parser.add_argument("file", help=".excalidraw / .excalidraw.json scene")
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
        scene = parse_scene(path, load_scene_data(path))
        text = to_json(path, scene) if args.json else digest(path, scene, args.max_rows)
        ir.write_output(text, args.out, reason=str)
    except ir.BoardError as error:
        _fail(str(error))
    return 0


if __name__ == "__main__":
    ir.configure_stdout_utf8()
    raise SystemExit(main())
