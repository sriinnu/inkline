#!/usr/bin/env python3
"""Shared IR, analysis, and digest for the board importers (tldraw, Visio).

Both sources are canvases of positioned shapes with bound connectors, like
draw.io and Excalidraw, so this module mirrors those extractors' IR and digest
shape: nodes with boxes, edges with endpoints, containers with members, pages.
Nothing here renders, fetches, or executes its input; labels stay inert text
and are escaped wherever they reach Markdown.
"""

from __future__ import annotations

import html
import json
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

MAX_NODES = 2000
MAX_EDGES = 5000
NODE_BUDGET = 9
EDGE_BUDGET = 12


class BoardError(ValueError):
    """A one-line reason the source cannot be imported; the caller exits 2."""


def configure_stdout_utf8() -> None:
    """Emit digests as UTF-8 even when Windows selects a legacy codepage."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="strict")


@dataclass
class Node:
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
    dashed: bool = False
    container: bool = False
    children: list[str] = field(default_factory=list)
    groups: list[str] = field(default_factory=list)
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
    waypoints: int = 0
    stroke: str = ""


@dataclass
class Page:
    index: int
    id: str
    name: str
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    discarded: dict[str, int] = field(default_factory=dict)

    @property
    def node_map(self) -> dict[str, Node]:
        return {node.id: node for node in self.nodes}

    def drop(self, key: str, count: int = 1) -> None:
        self.discarded[key] = self.discarded.get(key, 0) + count

    def add_node(self, node: Node) -> None:
        if len(self.nodes) >= MAX_NODES:
            raise BoardError(f"node limit exceeded (max {MAX_NODES})")
        self.nodes.append(node)

    def add_edge(self, edge: Edge) -> None:
        if len(self.edges) >= MAX_EDGES:
            raise BoardError(f"edge limit exceeded (max {MAX_EDGES})")
        self.edges.append(edge)


def clean_label(value: Any) -> str:
    """Plain text with control characters removed and whitespace normalized."""
    if not isinstance(value, str):
        return ""
    text = value.replace("\r\n", "\n").replace("\r", "\n").replace(" ", "\n")
    text = "".join(ch for ch in text if ch == "\n" or ch == "\t" or ch >= " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line).strip()


def finite(value: Any, what: str) -> float:
    """A geometry value as a finite float; absent or non-numeric reads as 0."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    try:
        number = float(value)
    except OverflowError:
        raise BoardError(f"invalid geometry: {what} is out of range") from None
    if not math.isfinite(number):
        raise BoardError(f"invalid geometry: {what} must be finite")
    return number


def nest(page: Page, parent_of: dict[str, str]) -> None:
    """Attach each node to its container and set depth, refusing cycles."""
    nodes = page.node_map
    for child, parent in parent_of.items():
        if child in nodes and parent in nodes and child != parent:
            nodes[child].parent = parent
            nodes[parent].children.append(child)
            nodes[parent].container = True
    for node in page.nodes:
        depth, seen, cursor = 0, {node.id}, node.parent
        while cursor is not None:
            if cursor in seen:
                raise BoardError("container cycle in the source")
            seen.add(cursor)
            depth += 1
            cursor = nodes[cursor].parent
        node.depth = depth


def count_degrees(page: Page) -> None:
    nodes = page.node_map
    for edge in page.edges:
        source = nodes.get(edge.source or "")
        target = nodes.get(edge.target or "")
        if edge.bidirectional or edge.undirected:
            for endpoint in (source, target):
                if endpoint is not None:
                    endpoint.in_degree += 1
                    endpoint.out_degree += 1
        else:
            if source is not None:
                source.out_degree += 1
            if target is not None:
                target.in_degree += 1


# --------------------------------------------------------------------------
# structural analysis — signals, not decisions
# --------------------------------------------------------------------------


def _has_cycle(nodes: list[Node], edges: list[Edge]) -> bool:
    adjacency: dict[str, list[str]] = {node.id: [] for node in nodes}
    for edge in edges:
        # Two-way and undirected links are not feedback loops, so only one-way edges count.
        if edge.source and edge.target and edge.source in adjacency and not (
            edge.bidirectional or edge.undirected
        ):
            adjacency[edge.source].append(edge.target)
    WHITE, GREY, BLACK = 0, 1, 2
    color = {node.id: WHITE for node in nodes}

    def visit(start: str) -> bool:
        stack = [(start, iter(adjacency.get(start, [])))]
        color[start] = GREY
        while stack:
            node_id, targets = stack[-1]
            advanced = False
            for target in targets:
                state = color.get(target, BLACK)
                if state == GREY:
                    return True
                if state == WHITE:
                    color[target] = GREY
                    stack.append((target, iter(adjacency.get(target, []))))
                    advanced = True
                    break
            if not advanced:
                color[node_id] = BLACK
                stack.pop()
        return False

    return any(color[node.id] == WHITE and visit(node.id) for node in nodes)


def analyze(page: Page) -> dict[str, Any]:
    nodes, edges = page.nodes, page.edges
    node_map = page.node_map
    drawable = [n for n in nodes if n.shape != "text" and (n.label or n.children)]
    containers = [n for n in nodes if n.children]
    leaves = [n for n in nodes if not n.children]
    shapes: dict[str, int] = {}
    for node in nodes:
        shapes[node.shape] = shapes.get(node.shape, 0) + 1

    def name_of(node: Node) -> str:
        return node.label.replace("\n", " · ") or node.id

    ranked = sorted(leaves, key=lambda n: n.in_degree + n.out_degree, reverse=True)
    hubs = [
        {"id": n.id, "label": name_of(n), "degree": n.in_degree + n.out_degree}
        for n in ranked[:5]
        if n.in_degree + n.out_degree > 0
    ]
    sources = [name_of(n) for n in leaves if n.out_degree and not n.in_degree]
    sinks = [name_of(n) for n in leaves if n.in_degree and not n.out_degree]
    orphans = [
        name_of(n) for n in leaves
        if not n.in_degree and not n.out_degree and not n.container and n.label
    ]

    candidates: list[str] = []
    if shapes.get("rhombus"):
        candidates.append("flowchart")
    if shapes.get("ellipse", 0) >= max(2, len(leaves) // 3) and edges:
        candidates.append("state")
    if containers:
        candidates.append("nested")
    if edges and not _has_cycle(nodes, edges) and len(sources) == 1:
        candidates.append("tree")
    candidates.append("architecture")
    seen: set[str] = set()
    candidates = [c for c in candidates if not (c in seen or seen.add(c))]

    collapsible = [
        {
            "id": c.id,
            "label": name_of(c),
            "children": len(c.children),
            "child_labels": [
                name_of(node_map[child]) for child in c.children
                if child in node_map and node_map[child].label
            ][:8],
        }
        for c in containers
        if all(not node_map[child].children for child in c.children if child in node_map)
    ]
    group_members: dict[str, list[Node]] = {}
    for node in nodes:
        if node.groups:
            group_members.setdefault(node.groups[-1], []).append(node)
    for group_id, members in group_members.items():
        if len(members) >= 2:
            collapsible.append({
                "id": group_id,
                "label": f"group ({len(members)} members)",
                "children": len(members),
                "child_labels": [name_of(m) for m in members if m.label][:8],
            })
    collapsible.sort(key=lambda c: c["children"], reverse=True)

    return {
        "nodes_total": len(nodes),
        "nodes_drawable": len(drawable),
        "containers": len(containers),
        "leaves": len(leaves),
        "edges_total": len(edges),
        "edges_labeled": sum(1 for e in edges if e.label),
        "edges_dangling": sum(1 for e in edges if not (e.source and e.target)),
        "max_depth": max((n.depth for n in nodes), default=0),
        "shapes": dict(sorted(shapes.items(), key=lambda kv: (-kv[1], kv[0]))),
        "has_cycle": _has_cycle(nodes, edges),
        "hubs": hubs,
        "entry_points": sources[:6],
        "terminals": sinks[:6],
        "orphans": orphans[:6],
        "type_candidates": candidates[:3],
        "collapsible_groups": collapsible[:8],
        "over_node_budget": len(drawable) > NODE_BUDGET,
        "over_edge_budget": len(edges) > EDGE_BUDGET,
    }


# --------------------------------------------------------------------------
# rendering the digest
# --------------------------------------------------------------------------


def _escape_markdown(text: str) -> str:
    encoded = html.escape(text, quote=False)
    return re.sub(r"([\\`*{}\[\]()#+\-.!_|>])", r"\\\1", encoded)


def escape_inline(text: str) -> str:
    return _escape_markdown(" · ".join(text.splitlines()))


def escape_table(text: str) -> str:
    return _escape_markdown(" ⏎ ".join(text.splitlines()))


def page_bounds(page: Page) -> tuple[float, float, float, float]:
    boxes = [(n.x, n.y, n.x + n.w, n.y + n.h) for n in page.nodes if n.w and n.h]
    if any(not math.isfinite(value) for box in boxes for value in box):
        raise BoardError("invalid geometry: bounding box overflow")
    if not boxes:
        return (0.0, 0.0, 0.0, 0.0)
    bounds = (
        min(b[0] for b in boxes), min(b[1] for b in boxes),
        max(b[2] for b in boxes), max(b[3] for b in boxes),
    )
    width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
    ratio = width / height if height > 0 else 0
    if not all(math.isfinite(value) for value in (width, height, ratio)):
        raise BoardError("invalid geometry: canvas arithmetic overflow")
    return bounds


def digest(title: str, path: Path, pages: list[Page], selected: list[Page],
           max_rows: int, notes: list[str] | None = None) -> str:
    out = [f"# {title} IR — {escape_inline(path.name)}", ""]
    out.append(
        f"{len(pages)} page(s): "
        + ", ".join(
            f"[{p.index}] {escape_inline(p.name)} ({len(p.nodes)}n/{len(p.edges)}e)"
            for p in pages
        )
    )
    for note in notes or []:
        out.append(f"- {escape_inline(note)}")
    for page in selected:
        info = analyze(page)
        x0, y0, x1, y1 = page_bounds(page)
        out += ["", f"## Page {page.index} — {escape_inline(page.name)}", ""]
        out.append(
            f"- source canvas: {int(x1 - x0)}×{int(y1 - y0)} px "
            f"(aspect {((x1 - x0) / (y1 - y0)):.2f})"
            if y1 > y0 else "- source canvas: empty"
        )
        out.append(
            f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable "
            f"/ {info['containers']} containers, depth {info['max_depth']}"
        )
        out.append(
            f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, "
            f"{info['edges_dangling']} dangling), cycle: {info['has_cycle']}"
        )
        out.append(f"- shapes: {info['shapes']}")
        out.append(f"- type candidates: {', '.join(info['type_candidates'])}")
        out.append(
            f"- budget: nodes {'OVER' if info['over_node_budget'] else 'ok'} (max {NODE_BUDGET}), "
            f"edges {'OVER' if info['over_edge_budget'] else 'ok'} (max {EDGE_BUDGET})"
        )
        dropped = {key: count for key, count in sorted(page.discarded.items()) if count}
        if dropped:
            out.append("- discarded: " + ", ".join(
                f"{count} {key.replace('_', ' ')}" for key, count in dropped.items()
            ))
        if info["hubs"]:
            out.append("- hubs (focal candidates): " + ", ".join(
                f"{escape_inline(h['label'])}({h['degree']})" for h in info["hubs"]
            ))
        for key, label in (("entry_points", "entry points"), ("terminals", "terminals"),
                           ("orphans", "unconnected")):
            if info[key]:
                out.append(f"- {label}: {', '.join(escape_inline(v) for v in info[key])}")
        if info["collapsible_groups"]:
            out.append("- collapsible groups (simplify here first):")
            for group in info["collapsible_groups"]:
                kids = ", ".join(escape_inline(label) for label in group["child_labels"])
                out.append(f"  - {escape_inline(group['label'])} — {group['children']} children: {kids}")

        out += ["", "### Nodes", "", "| id | label | shape | depth | parent | deg | box |",
                "|---|---|---|---|---|---|---|"]
        listed = [n for n in page.nodes if n.label or n.children]
        for node in listed[:max_rows]:
            out.append(
                f"| {escape_table(node.id)} | {escape_table(node.label)} | "
                f"{escape_table(node.shape)} | {node.depth} | "
                f"{escape_table(node.parent or '-')} | {node.in_degree}/{node.out_degree} | "
                f"{int(node.x)},{int(node.y)} {int(node.w)}×{int(node.h)} |"
            )
        if len(listed) > max_rows:
            out.append(f"| … | +{len(listed) - max_rows} more (use --json) | | | | | |")

        out += ["", "### Edges", "", "| source | target | label | style |", "|---|---|---|---|"]
        names = {n.id: (n.label.split("\n")[0] or n.id) for n in page.nodes}
        for edge in page.edges[:max_rows]:
            marks = [mark for mark, on in (("dashed", edge.dashed), ("bidir", edge.bidirectional),
                                           ("undirected", edge.undirected)) if on]
            out.append(
                f"| {escape_table(names.get(edge.source or '', '?'))} | "
                f"{escape_table(names.get(edge.target or '', '?'))} | "
                f"{escape_table(edge.label) or '-'} | {' '.join(marks) or '-'} |"
            )
        if len(page.edges) > max_rows:
            out.append(f"| … | +{len(page.edges) - max_rows} more (use --json) | | |")
    out.append("")
    return "\n".join(out)


def to_json(path: Path, pages: list[Page], selected: list[Page],
            notes: list[str] | None = None) -> str:
    payload = {
        "source": str(path),
        "pages_total": len(pages),
        "notes": list(notes or []),
        "pages": [
            {
                "id": p.id,
                "name": p.name,
                "index": p.index,
                "bounds": dict(zip(("x0", "y0", "x1", "y1"), page_bounds(p))),
                "analysis": analyze(p),
                "discarded": p.discarded,
                "nodes": [asdict(n) for n in p.nodes],
                "edges": [asdict(e) for e in p.edges],
            }
            for p in selected
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def select_pages(pages: list[Page], selector: str | None) -> list[Page]:
    if not pages:
        raise BoardError("the source has no pages")
    if selector is None:
        return pages[:1]
    if selector == "all":
        return pages
    if selector.isdecimal():
        index = int(selector)
        match = [p for p in pages if p.index == index]
        if not match:
            raise BoardError(f"no page with index {index} (have 0..{len(pages) - 1})")
        return match
    match = [p for p in pages if p.name.casefold() == selector.casefold()]
    if not match:
        names = ", ".join(p.name for p in pages)
        raise BoardError(f"no page named {selector!r} (have: {names})")
    return match


def write_output(text: str, out: str | None) -> None:
    if out:
        try:
            Path(out).write_text(text, encoding="utf-8")
        except OSError as error:
            raise BoardError(f"cannot write {out}: {error.strerror or error}") from None
        print(f"wrote {out} ({len(text)} bytes)")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
