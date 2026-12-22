#!/usr/bin/env python3
"""What the board importers share: the graph model, its signals and its digest.

draw.io, Excalidraw, tldraw and Visio are all boxes joined by connectors. Each
extractor reads its own format into a Page; everything after that lives here.
Labels come from strangers: they are kept as text and escaped for Markdown.

The text-graph importers (Mermaid, DOT) have no geometry, so they use the second
half: their own node and edge, plus the digest, JSON and command line they share.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any, Callable, Iterable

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


def tidy_lines(text: str) -> str:
    """Drop control characters, collapse runs of blanks and drop empty lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if ch >= " " or ch in "\n\t")
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line).strip()


def clean_label(value: Any) -> str:
    return tidy_lines(value.replace("\u2028", "\n")) if isinstance(value, str) else ""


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
        seen, cursor = {node.id}, node.parent
        while cursor is not None:
            if cursor in seen:
                raise BoardError("container cycle in the source")
            seen.add(cursor)
            cursor = nodes[cursor].parent
        node.depth = len(seen) - 1


def count_degrees(page: Page) -> None:
    """A two-way or undirected link counts both ways at both ends."""
    nodes = page.node_map
    for edge in page.edges:
        mutual = edge.bidirectional or edge.undirected
        for end, leaving in ((edge.source, True), (edge.target, False)):
            node = nodes.get(end or "")
            if node is None:
                continue
            node.out_degree += 1 if mutual or leaving else 0
            node.in_degree += 1 if mutual or not leaving else 0


# --- structural signals: they inform a choice, they don't make it -----------


def loops(links: Iterable[tuple[str, str]]) -> bool:
    """Whether these directed (source, target) pairs close a cycle."""
    graph: TopologicalSorter = TopologicalSorter()
    for source, target in links:
        graph.add(target, source)
    try:
        graph.prepare()
    except CycleError:
        return True
    return False


def has_cycle(page: Page, one_way_only: bool = True) -> bool:
    """one_way_only: two-way and undirected links are not read as feedback loops."""
    ids = page.node_map
    links: list[tuple[str, str]] = []
    for edge in page.edges:
        if not (edge.source and edge.target and edge.source in ids):
            continue
        if one_way_only and (edge.bidirectional or edge.undirected):
            continue
        links.append((edge.source, edge.target))
        if edge.bidirectional and edge.target in ids:
            links.append((edge.target, edge.source))
    return loops(links)


def shape_hints(facts: dict[str, Any]) -> list[str]:
    """Diagram types that the drawn shapes alone point at."""
    shapes = facts["shapes"]
    hints = ["flowchart"] if shapes.get("rhombus") else []
    if shapes.get("ellipse", 0) >= max(2, len(facts["leaves"]) // 3) and facts["page"].edges:
        hints.append("state")
    return hints


def looks_like_tree(facts: dict[str, Any]) -> bool:
    return bool(facts["page"].edges) and not facts["cyclic"] and len(facts["sources"]) == 1


def board_hints(facts: dict[str, Any]) -> list[str]:
    return [
        *shape_hints(facts),
        *(["nested"] if facts["containers"] else []),
        *(["tree"] if looks_like_tree(facts) else []),
        "architecture",
    ]


def name_of(node: Node) -> str:
    return node.label.replace("\n", " · ") or node.id


def analyze(
    page: Page,
    *,
    family: Callable[[str], str] = str,
    hints: Callable[[dict[str, Any]], list[str]] = board_hints,
    is_orphan: Callable[[Node], bool] = lambda n: bool(not n.container and n.label),
    one_way_only: bool = True,
    shape_order: Callable[[tuple[str, int]], Any] = lambda item: (-item[1], item[0]),
) -> dict[str, Any]:
    nodes, edges, by_id = page.nodes, page.edges, page.node_map
    drawable = [n for n in nodes if n.shape != "text" and (n.label or n.children)]
    containers = [n for n in nodes if n.children]
    leaves = [n for n in nodes if not n.children]
    shapes: dict[str, int] = {}
    for node in nodes:
        kind = family(node.shape)
        shapes[kind] = shapes.get(kind, 0) + 1

    def degree(node: Node) -> int:
        return node.in_degree + node.out_degree

    hubs = [
        {"id": n.id, "label": name_of(n), "degree": degree(n)}
        for n in sorted(leaves, key=degree, reverse=True)[:5]
        if degree(n) > 0
    ]
    sources = [name_of(n) for n in leaves if n.out_degree and not n.in_degree]
    sinks = [name_of(n) for n in leaves if n.in_degree and not n.out_degree]
    orphans = [name_of(n) for n in leaves if not degree(n) and is_orphan(n)]
    cyclic = has_cycle(page, one_way_only)
    facts = {"page": page, "shapes": shapes, "containers": containers,
             "leaves": leaves, "sources": sources, "cyclic": cyclic}

    # Containers of leaves, then explicit groups: the first things to merge.
    clusters = [
        (c.id, name_of(c), [by_id[i] for i in c.children if i in by_id], len(c.children))
        for c in containers
        if not any(by_id[i].children for i in c.children if i in by_id)
    ]
    groups: dict[str, list[Node]] = {}
    for node in nodes:
        if getattr(node, "groups", None):
            groups.setdefault(node.groups[-1], []).append(node)
    clusters += [
        (key, f"group ({len(members)} members)", members, len(members))
        for key, members in groups.items()
        if len(members) >= 2
    ]
    clusters.sort(key=lambda cluster: cluster[3], reverse=True)
    collapsible = [
        {"id": key, "label": label, "children": count,
         "child_labels": [name_of(m) for m in members if m.label][:8]}
        for key, label, members, count in clusters[:8]
    ]

    return {
        "nodes_total": len(nodes),
        "nodes_drawable": len(drawable),
        "containers": len(containers),
        "leaves": len(leaves),
        "edges_total": len(edges),
        "edges_labeled": sum(1 for e in edges if e.label),
        "edges_dangling": sum(1 for e in edges if not (e.source and e.target)),
        "max_depth": max((n.depth for n in nodes), default=0),
        "shapes": dict(sorted(shapes.items(), key=shape_order)),
        "has_cycle": cyclic,
        "hubs": hubs,
        "entry_points": sources[:6],
        "terminals": sinks[:6],
        "orphans": orphans[:6],
        "type_candidates": list(dict.fromkeys(hints(facts)))[:3],
        "collapsible_groups": collapsible,
        "over_node_budget": len(drawable) > NODE_BUDGET,
        "over_edge_budget": len(edges) > EDGE_BUDGET,
    }


# --- output ------------------------------------------------------------------


def escape_markdown(text: str) -> str:
    return re.sub(r"([\\`*{}\[\]()#+\-.!_|>])", r"\\\1", html.escape(text, quote=False))


def escape_inline(text: str) -> str:
    return escape_markdown(" · ".join(text.splitlines()))


def escape_table(text: str) -> str:
    return escape_markdown(" ⏎ ".join(text.splitlines()))


def page_bounds(
    page: Page,
    overflow: str = "canvas arithmetic overflow",
    check_ratio: bool = True,
) -> tuple[float, float, float, float]:
    """Finite corners are not enough: their span and aspect can still overflow."""
    boxes = [(n.x, n.y, n.x + n.w, n.y + n.h) for n in page.nodes if n.w and n.h]
    if not all(math.isfinite(value) for box in boxes for value in box):
        raise BoardError("invalid geometry: bounding box overflow")
    if not boxes:
        return (0.0, 0.0, 0.0, 0.0)
    left, top, right, bottom = zip(*boxes)
    x0, y0, x1, y1 = min(left), min(top), max(right), max(bottom)
    width, height = x1 - x0, y1 - y0
    ratio = width / height if check_ratio and height > 0 else 0
    if not all(math.isfinite(value) for value in (width, height, ratio)):
        raise BoardError(f"invalid geometry: {overflow}")
    return (x0, y0, x1, y1)


def discarded_lines(counts: Iterable[tuple[str, int]]) -> list[str]:
    dropped = [f"{count} {key.replace('_', ' ')}" for key, count in counts if count]
    return [f"- discarded: {', '.join(dropped)}"] if dropped else []


def _more(total: int, shown: int, columns: int) -> list[str]:
    if total <= shown:
        return []
    return [f"| … | +{total - shown} more (use --json) |" + " |" * (columns - 2)]


def report(
    heading: str,
    page: Page,
    info: dict[str, Any],
    bounds: tuple[float, float, float, float],
    max_rows: int,
    after_shapes: Iterable[str] = (),
    after_budget: Iterable[str] = (),
) -> list[str]:
    """One page of the Markdown digest."""
    x0, y0, x1, y1 = bounds
    canvas = (
        f"{int(x1 - x0)}×{int(y1 - y0)} px (aspect {(x1 - x0) / (y1 - y0):.2f})"
        if y1 > y0 else "empty"
    )

    def budget(key: str) -> str:
        return "OVER" if info[key] else "ok"

    def listing(values: Iterable[str]) -> str:
        return ", ".join(escape_inline(value) for value in values)

    out = [
        heading,
        "",
        f"- source canvas: {canvas}",
        f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable "
        f"/ {info['containers']} containers, depth {info['max_depth']}",
        f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, "
        f"{info['edges_dangling']} dangling), cycle: {info['has_cycle']}",
        f"- shapes: {info['shapes']}",
        *after_shapes,
        f"- type candidates: {', '.join(info['type_candidates'])}",
        f"- budget: nodes {budget('over_node_budget')} (max {NODE_BUDGET}), "
        f"edges {budget('over_edge_budget')} (max {EDGE_BUDGET})",
        *after_budget,
    ]
    if info["hubs"]:
        out.append("- hubs (focal candidates): " + ", ".join(
            f"{escape_inline(hub['label'])}({hub['degree']})" for hub in info["hubs"]
        ))
    for key, title in (("entry_points", "entry points"), ("terminals", "terminals"),
                       ("orphans", "unconnected")):
        if info[key]:
            out.append(f"- {title}: {listing(info[key])}")
    if info["collapsible_groups"]:
        out.append("- collapsible groups (simplify here first):")
        out += [
            f"  - {escape_inline(g['label'])} — {g['children']} children: {listing(g['child_labels'])}"
            for g in info["collapsible_groups"]
        ]

    listed = [n for n in page.nodes if n.label or n.children]
    out += ["", "### Nodes", "", "| id | label | shape | depth | parent | deg | box |",
            "|---|---|---|---|---|---|---|"]
    out += [
        f"| {escape_table(n.id)} | {escape_table(n.label)} | {escape_table(n.shape)} | "
        f"{n.depth} | {escape_table(n.parent or '-')} | {n.in_degree}/{n.out_degree} | "
        f"{int(n.x)},{int(n.y)} {int(n.w)}×{int(n.h)} |"
        for n in listed[:max_rows]
    ]
    out += _more(len(listed), max_rows, 7)

    names = {n.id: n.label.split("\n")[0] or n.id for n in page.nodes}
    out += ["", "### Edges", "", "| source | target | label | style |", "|---|---|---|---|"]
    for edge in page.edges[:max_rows]:
        marks = " ".join(mark for mark, on in (
            ("dashed", edge.dashed), ("bidir", edge.bidirectional),
            ("undirected", edge.undirected)) if on)
        out.append(
            f"| {escape_table(names.get(edge.source or '', '?'))} | "
            f"{escape_table(names.get(edge.target or '', '?'))} | "
            f"{escape_table(edge.label) or '-'} | {marks or '-'} |"
        )
    return out + _more(len(page.edges), max_rows, 4)


def overview(title: str, path: Path, pages: list[Page]) -> list[str]:
    counts = ", ".join(
        f"[{p.index}] {escape_inline(p.name)} ({len(p.nodes)}n/{len(p.edges)}e)" for p in pages
    )
    return [f"# {title} IR — {escape_inline(path.name)}", "", f"{len(pages)} page(s): {counts}"]


def digest(title: str, path: Path, pages: list[Page], selected: list[Page],
           max_rows: int, notes: list[str] | None = None) -> str:
    out = overview(title, path, pages)
    out += [f"- {escape_inline(note)}" for note in notes or []]
    for page in selected:
        out.append("")
        out += report(
            f"## Page {page.index} — {escape_inline(page.name)}",
            page, analyze(page), page_bounds(page), max_rows,
            after_budget=discarded_lines(sorted(page.discarded.items())),
        )
    out.append("")
    return "\n".join(out)


def page_payload(page: Page, bounds: tuple[float, float, float, float],
                 info: dict[str, Any], extra: str = "discarded") -> dict[str, Any]:
    """The JSON tail every importer writes for one page."""
    return {
        "bounds": dict(zip(("x0", "y0", "x1", "y1"), bounds)),
        "analysis": info,
        extra: getattr(page, extra),
        "nodes": [asdict(node) for node in page.nodes],
        "edges": [asdict(edge) for edge in page.edges],
    }


def dumps(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False)


def to_json(path: Path, pages: list[Page], selected: list[Page],
            notes: list[str] | None = None) -> str:
    return dumps({
        "source": str(path),
        "pages_total": len(pages),
        "notes": list(notes or []),
        "pages": [
            {"id": p.id, "name": p.name, "index": p.index,
             **page_payload(p, page_bounds(p), analyze(p))}
            for p in selected
        ],
    })


def select_pages(pages: list[Page], selector: str | None,
                 fold: Callable[[str], str] = str.casefold) -> list[Page]:
    """selector is a page index, a page name or 'all'; None means the first page."""
    if not pages:
        raise BoardError("the source has no pages")
    if selector is None:
        return pages[:1]
    if selector == "all":
        return pages
    if selector.isdecimal():
        match = [p for p in pages if p.index == int(selector)]
        if not match:
            raise BoardError(f"no page with index {int(selector)} (have 0..{len(pages) - 1})")
        return match
    match = [p for p in pages if fold(p.name) == fold(selector)]
    if not match:
        names = ", ".join(p.name for p in pages)
        raise BoardError(f"no page named {selector!r} (have: {names})")
    return match


def write_output(text: str, out: str | None,
                 reason: Callable[[OSError], Any] = lambda e: e.strerror or e) -> None:
    if not out:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return
    try:
        Path(out).write_text(text, encoding="utf-8")
    except OSError as error:
        raise BoardError(f"cannot write {out}: {reason(error)}") from None
    print(f"wrote {out} ({len(text)} bytes)")


# --- text graphs -------------------------------------------------------------
# Field order is the JSON key order.


@dataclass
class TextNode:
    id: str
    label: str = ""
    shape: str = "rect"
    parent: str | None = None
    depth: int = 0
    container: bool = False
    children: list[str] = field(default_factory=list)
    fields: list[str] = field(default_factory=list)
    in_degree: int = 0
    out_degree: int = 0


@dataclass
class TextEdge:
    id: str
    source: str
    target: str
    label: str = ""
    style: str = "solid"
    arrowhead: str = "arrow"
    bidirectional: bool = False
    undirected: bool = False
    order: int = 0


def read_text(path: Path, limit: int, why: Callable[[OSError], Any]) -> str:
    """The file as UTF-8, refusing to take in more than `limit` bytes."""
    try:
        with path.open("rb") as source:
            data = source.read(limit + 1)
    except OSError as error:
        raise BoardError(f"{path}: {why(error)}") from None
    if len(data) > limit:
        raise BoardError(f"source exceeds the {limit // (1024 * 1024)} MiB limit")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise BoardError(f"{path.name}: source is not valid UTF-8 text") from None


def count_links(nodes: dict[str, TextNode], edges: list[TextEdge]) -> None:
    for edge in edges:
        if edge.source in nodes:
            nodes[edge.source].out_degree += 1
        if edge.target in nodes:
            nodes[edge.target].in_degree += 1


def text_name(node: TextNode) -> str:
    return node.label.replace("\n", " · ") or node.id


def link_count(node: TextNode) -> int:
    return node.in_degree + node.out_degree


def graph_facts(nodes: list[TextNode], edges: list[TextEdge]) -> dict[str, Any]:
    """The counts and candidates both text grammars report the same way."""
    by_id = {node.id: node for node in nodes}
    groups = [node for node in nodes if node.container or node.children]
    leaves = [node for node in nodes if not (node.container or node.children)]
    shapes: dict[str, int] = {}
    for node in nodes:
        shapes[node.shape] = shapes.get(node.shape, 0) + 1
    busiest = sorted(leaves, key=lambda node: (link_count(node), node.id), reverse=True)[:5]
    collapsible = [
        {"id": group.id, "label": text_name(group), "children": len(group.children),
         "child_labels": [text_name(by_id[child]) for child in group.children
                          if child in by_id][:8]}
        for group in sorted(groups, key=lambda group: len(group.children), reverse=True)
        if group.children
    ]
    return {
        "containers": len(groups),
        "leaves": leaves,
        "shapes": shapes,
        "edges_labeled": sum(bool(edge.label) for edge in edges),
        "max_depth": max((node.depth for node in nodes), default=0),
        "shape_order": dict(sorted(shapes.items(), key=lambda item: (-item[1], item[0]))),
        "hubs": [{"id": node.id, "label": text_name(node), "degree": link_count(node)}
                 for node in busiest if link_count(node)],
        "collapsible_groups": collapsible[:8],
    }


def cell(text: str) -> str:
    return escape_markdown(text.replace("\n", " ⏎ "))


def listed(values: Iterable[str], joiner: str = ", ") -> str:
    return joiner.join(escape_markdown(value) for value in values)


def count_lines(info: dict[str, Any]) -> list[str]:
    verdict = {key: "OVER" if info[f"over_{key}_budget"] else "ok" for key in ("node", "edge")}
    return [
        f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
        f"{info['containers']} containers, depth {info['max_depth']}",
        f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, "
        f"{info['edges_dangling']} dangling), cycle: {info['has_cycle']}",
        f"- shapes: {info['shapes']}",
        f"- type candidates: {', '.join(info['type_candidates'])}",
        f"- budget: nodes {verdict['node']} (max {info['node_budget']}), "
        f"edges {verdict['edge']} (max {info['edge_budget']})",
    ]


def finding_lines(info: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if info["hubs"]:
        out.append("- hubs (focal candidates): " + ", ".join(
            f"{escape_markdown(hub['label'])}({hub['degree']})" for hub in info["hubs"]))
    for title, key in (("entry points", "entry_points"), ("terminals", "terminals"),
                       ("unconnected", "orphans")):
        if info[key]:
            out.append(f"- {title}: {listed(info[key])}")
    if info["collapsible_groups"]:
        out.append("- collapsible groups (simplify here first):")
        out.extend(f"  - {escape_markdown(group['label'])} — {group['children']} children: "
                   f"{listed(group['child_labels'])}" for group in info["collapsible_groups"])
    return out


def _table(title: str, columns: tuple[str, ...], rows: list[str], limit: int) -> list[str]:
    out = ["", f"### {title}", "", f"| {' | '.join(columns)} |", "|" + "---|" * len(columns),
           *rows[:limit]]
    if len(rows) > limit:
        out.append(f"| … | +{len(rows) - limit} more (use --json) |" + " |" * (len(columns) - 2))
    return out


def graph_tables(nodes: list[TextNode], edges: list[TextEdge], limit: int,
                 parent: Callable[[str], str] = str) -> list[str]:
    names = {node.id: node.label.split("\n")[0] for node in nodes}
    node_rows = [
        f"| {cell(node.id)} | {cell(node.label)} | {node.shape} | {node.depth} | "
        f"{parent(node.parent) if node.parent else '-'} | {node.in_degree}/{node.out_degree} | "
        f"{cell('; '.join(node.fields)) or '-'} |"
        for node in nodes
    ]
    edge_rows = []
    for edge in edges:
        marks = [edge.style, edge.arrowhead]
        marks += ["bidir"] if edge.bidirectional else []
        marks += ["undirected"] if edge.undirected else []
        ends = " | ".join(cell(names.get(end, end)) for end in (edge.source, edge.target))
        edge_rows.append(f"| {ends} | {cell(edge.label) or '-'} | {' '.join(marks)} |")
    return [
        *_table("Nodes", ("id", "label", "shape", "depth", "parent", "deg", "fields"),
                node_rows, limit),
        *_table("Edges", ("source", "target", "label", "style"), edge_rows, limit),
    ]


def block_list(blocks: list[Any], selected: list[Any], parse: Callable[[Any], Any]) -> str:
    """One entry per block. An unselected block is parsed only to be named, so
    its failure is listed rather than ending the run."""
    parsed = {diagram.index: diagram for diagram in selected}

    def entry(block: Any) -> str:
        try:
            diagram = parsed.get(block.index) or parse(block)
        except BoardError as error:
            return f"[{block.index}] unparsed: {escape_markdown(str(error))}"
        return f"[{diagram.index}] {diagram.kind} ({len(diagram.nodes)}n/{len(diagram.edges)}e)"

    return f"{len(blocks)} diagram(s): " + ", ".join(entry(block) for block in blocks)


def graph_json(path: Path, total: int, records: list[dict[str, Any]]) -> str:
    return json.dumps({"source": str(path), "diagrams_total": total, "diagrams": records},
                      indent=2, ensure_ascii=False)


def select_blocks(blocks: list[Any], selector: str | None) -> list[Any]:
    """Choose before parsing, so that a bad block fails only when selected."""
    if selector is None:
        return blocks[:1]
    if selector == "all":
        return blocks
    if not selector.isdecimal():
        raise BoardError("--diagram must be an index or 'all'")
    index = int(selector)
    if index >= len(blocks):
        raise BoardError(f"no diagram with index {index} (have 0..{len(blocks) - 1})")
    return [blocks[index]]


def run_text_import(
    argv: list[str] | None,
    *,
    description: str,
    file_help: str,
    load: Callable[[Path], list[Any]],
    parse: Callable[[Any], Any],
    digest: Callable[[Path, list[Any], list[Any], int], str],
    to_json: Callable[[Path, list[Any], list[Any]], str],
    reason: Callable[[OSError], Any],
) -> None:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("file", help=file_help)
    parser.add_argument("--diagram", help="diagram index or 'all' (default: first diagram)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40,
                        help="rows per table in the Markdown digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        raise BoardError("--max-rows must be at least 1")
    path = Path(args.file)
    if not path.is_file():
        raise BoardError(f"{path}: no such file")
    blocks = load(path)
    selected = [parse(block) for block in select_blocks(blocks, args.diagram)]
    text = (to_json(path, blocks, selected) if args.json
            else digest(path, blocks, selected, args.max_rows))
    write_output(text, args.out, reason=reason)
