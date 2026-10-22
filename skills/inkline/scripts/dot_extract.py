#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from Graphviz DOT text.

Trust boundary: this program parses bounded text. It never runs `dot` or any
Graphviz tool, never lays out or renders the graph, and never fetches, opens,
or executes anything a URL, image, or include-like attribute names. Every ID,
label, and attribute value is untrusted data and is emitted only as inert
text. Coordinates, colors, fonts, and links are counted and discarded.

The grammar is DOT as Graphviz documents it: `[strict] graph|digraph [ID] {}`,
node, edge, and attribute statements, `ID = ID` assignments, subgraphs, edge
chains (`a -> b -> c`), subgraph endpoints, quoted and HTML IDs, `+` string
concatenation, ports (collapsed to their node), and C/C++/`#` comments.
Subgraphs named `cluster*` become containers. HTML labels are flattened to
text; record labels become a title plus fields. Inputs may be .dot or .gv
files, several graphs per file, or Markdown with fenced ``dot``/``graphviz``
blocks.

Usage:
    python3 dot_extract.py <file> [--diagram N|all] [--json]
                           [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, malformed, or over limits.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, NoReturn


MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_TOKENS = 500_000
MAX_NESTING = 40
MAX_NODES = 2000
MAX_EDGES = 5000
MAX_LABEL_CHARS = 2000
MARKDOWN_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
FENCE_LANGUAGES = {"dot", "graphviz", "gv"}
DEFAULT_BUDGET = (9, 12)
BUDGETS = {"dependency graph": (9, 14)}

KEYWORDS = {"strict", "graph", "digraph", "subgraph", "node", "edge"}
# Attributes that carry content. Everything else is layout or styling and is
# counted, never interpreted.
NODE_CONTENT = {"label", "shape", "xlabel", "style"}
EDGE_CONTENT = {
    "label", "xlabel", "headlabel", "taillabel", "style", "dir", "arrowhead", "arrowtail",
}
LINK_ATTRIBUTES = {
    "url", "href", "target", "tooltip", "edgeurl", "edgehref", "edgetarget", "edgetooltip",
    "headurl", "headhref", "headtarget", "headtooltip", "tailurl", "tailhref", "tailtarget",
    "tailtooltip", "labelurl", "labelhref", "labeltarget", "labeltooltip", "image", "imagepath",
    "fontpath", "stylesheet", "id",
}
SHAPES = {
    "box": "rect", "rect": "rect", "rectangle": "rect", "square": "rect", "plain": "text",
    "plaintext": "text", "none": "text", "underline": "text", "ellipse": "ellipse", "oval": "ellipse",
    "circle": "circle", "doublecircle": "circle", "point": "point", "egg": "ellipse",
    "diamond": "rhombus", "mdiamond": "rhombus", "cylinder": "cylinder", "note": "note",
    "tab": "folder", "folder": "folder", "box3d": "cube", "component": "component",
    "hexagon": "hexagon", "octagon": "hexagon", "doubleoctagon": "hexagon",
    "tripleoctagon": "hexagon", "parallelogram": "parallelogram", "trapezium": "trapezoid",
    "invtrapezium": "trapezoid", "house": "pentagon", "invhouse": "pentagon",
    "pentagon": "pentagon", "septagon": "hexagon", "triangle": "triangle",
    "invtriangle": "triangle", "msquare": "rect", "mcircle": "circle", "record": "record",
    "mrecord": "record", "star": "star", "cds": "asymmetric", "larrow": "asymmetric",
    "rarrow": "asymmetric", "lpromoter": "asymmetric", "rpromoter": "asymmetric",
}
ARROWHEADS = {
    "normal": "arrow", "vee": "arrow", "open": "arrow", "inv": "arrow", "crow": "arrow",
    "empty": "inheritance", "onormal": "inheritance", "diamond": "composition",
    "odiamond": "aggregation", "ediamond": "aggregation", "dot": "circle", "odot": "circle",
    "invdot": "circle", "invodot": "circle", "tee": "cross", "box": "arrow", "obox": "arrow",
    "none": "none", "halfopen": "arrow",
}
EDGE_STYLES = {"dashed": "dashed", "dotted": "dotted", "bold": "thick", "solid": "solid"}


def _configure_stdout_utf8() -> None:
    """Emit digests as UTF-8 even when Windows selects a legacy codepage."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="strict")


class ExtractError(Exception):
    """An input the extractor refuses. `main()` reports it and exits 2."""


def _fail(message: str) -> NoReturn:
    raise ExtractError(message)


@dataclass
class Node:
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
class Edge:
    id: str
    source: str
    target: str
    label: str = ""
    style: str = "solid"
    arrowhead: str = "arrow"
    bidirectional: bool = False
    undirected: bool = False
    order: int = 0


@dataclass
class Diagram:
    index: int
    kind: str
    source_line: int
    name: str = ""
    strict: bool = False
    direction: str = "TD"
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    unsupported_lines: list[int] = field(default_factory=list)
    discarded: dict[str, int] = field(
        default_factory=lambda: {
            "style_directives": 0,
            "click_handlers": 0,
            "unsupported_statements": 0,
            "layout_edges": 0,
            "ports": 0,
        }
    )
    _nodes_by_id: dict[str, Node] = field(default_factory=dict, init=False, repr=False)
    _explicit_labels: set[str] = field(default_factory=set, init=False, repr=False)

    @property
    def node_map(self) -> dict[str, Node]:
        return self._nodes_by_id

    def add_node(self, node_id: str, parent: str | None = None, container: bool = False) -> Node:
        existing = self._nodes_by_id.get(node_id)
        if existing is not None:
            # Graphviz moves a node into the most recent cluster that names it.
            if parent is not None and existing.parent is None and parent != node_id:
                existing.parent = parent
                existing.depth = self._depth_for(parent)
                self._attach(parent, node_id)
            existing.container = existing.container or container
            return existing
        if len(self.nodes) >= MAX_NODES:
            _fail(f"node limit exceeded (max {MAX_NODES})")
        node = Node(
            id=node_id,
            label=node_id,
            shape="container" if container else "ellipse",
            parent=parent,
            depth=self._depth_for(parent),
            container=container,
        )
        self.nodes.append(node)
        self._nodes_by_id[node_id] = node
        if parent is not None:
            self._attach(parent, node_id)
        return node

    def _depth_for(self, parent: str | None) -> int:
        if parent is None:
            return 0
        parent_node = self._nodes_by_id.get(parent)
        return (parent_node.depth + 1) if parent_node is not None else 1

    def _attach(self, parent: str, child: str) -> None:
        parent_node = self._nodes_by_id.get(parent)
        if parent_node is not None and child not in parent_node.children:
            parent_node.children.append(child)
            parent_node.container = True

    def add_edge(self, source: str, target: str, **values: Any) -> Edge:
        if len(self.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        edge = Edge(id=f"e{len(self.edges) + 1}", source=source, target=target,
                    order=len(self.edges) + 1, **values)
        self.edges.append(edge)
        return edge


# --------------------------------------------------------------------------- #
# Lexer
# --------------------------------------------------------------------------- #


@dataclass
class Token:
    kind: str  # id, str, html, punct, edgeop
    value: str
    line: int


BARE_ID = re.compile(r"[^\W\d]\w*")
NUMERAL = re.compile(r"-?(?:\.\d+|\d+(?:\.\d*)?)")


def tokenize(text: str, first_line: int = 1) -> list[Token]:
    tokens: list[Token] = []
    position, line, length = 0, first_line, len(text)
    line_start = True

    def push(kind: str, value: str, at: int) -> None:
        if len(tokens) >= MAX_TOKENS:
            _fail(f"token limit exceeded (max {MAX_TOKENS})")
        tokens.append(Token(kind, value, at))

    while position < length:
        char = text[position]
        if char == "\n":
            line += 1
            position += 1
            line_start = True
            continue
        if char in " \t\r\f\v﻿":
            position += 1
            continue
        if char == "#" and line_start:
            # Preprocessor output lines; Graphviz discards them.
            end = text.find("\n", position)
            position = length if end < 0 else end
            continue
        line_start = False
        if text.startswith("//", position):
            end = text.find("\n", position)
            position = length if end < 0 else end
            continue
        if text.startswith("/*", position):
            end = text.find("*/", position + 2)
            if end < 0:
                _fail(f"line {line}: unterminated comment")
            line += text.count("\n", position, end)
            position = end + 2
            continue
        if text.startswith("->", position) or text.startswith("--", position):
            push("edgeop", text[position : position + 2], line)
            position += 2
            continue
        if char in "{}[];,=:+":
            push("punct", char, line)
            position += 1
            continue
        if char == '"':
            start_line = line
            cursor = position + 1
            parts: list[str] = []
            while True:
                if cursor >= length:
                    _fail(f"line {start_line}: unterminated string")
                current = text[cursor]
                if current == "\\" and cursor + 1 < length:
                    following = text[cursor + 1]
                    if following == '"':
                        parts.append('"')
                    elif following == "\n":
                        line += 1  # line continuation
                    elif following == "\r" and text.startswith("\n", cursor + 2):
                        line += 1
                        cursor += 1
                    else:
                        parts.append("\\" + following)
                    cursor += 2
                    continue
                if current == '"':
                    break
                if current == "\n":
                    line += 1
                parts.append(current)
                cursor += 1
            push("str", "".join(parts), start_line)
            position = cursor + 1
            continue
        if char == "<":
            start_line = line
            depth, cursor = 0, position
            while True:
                if cursor >= length:
                    _fail(f"line {start_line}: unterminated HTML label")
                current = text[cursor]
                if current == "<":
                    depth += 1
                elif current == ">":
                    depth -= 1
                    if depth == 0:
                        break
                elif current == "\n":
                    line += 1
                cursor += 1
            push("html", text[position + 1 : cursor], start_line)
            position = cursor + 1
            continue
        number = NUMERAL.match(text, position)
        if number and (char.isdigit() or char in ".-"):
            push("id", number.group(0), line)
            position = number.end()
            continue
        bare = BARE_ID.match(text, position)
        if bare:
            push("id", bare.group(0), line)
            position = bare.end()
            continue
        _fail(f"line {line}: unexpected character {char!r}" if char.isprintable() and ord(char) < 128
              else f"line {line}: unexpected character U+{ord(char):04X}")
    return tokens


# --------------------------------------------------------------------------- #
# Labels
# --------------------------------------------------------------------------- #


def _flatten_html(value: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    text = re.sub(r"</(?:tr|p|div)\s*>", "\n", text, flags=re.I)
    text = re.sub(r"</t[dh]\s*>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]*>", "", text)
    text = html.unescape(text)
    lines = [" ".join(part.split()) for part in text.splitlines()]
    return "\n".join(part for part in lines if part)


def _escaped_text(value: str, names: dict[str, str]) -> str:
    """Expand DOT escString sequences without interpreting anything else."""

    def replace(match: re.Match[str]) -> str:
        code = match.group(1)
        if code in "nlr":
            return "\n"
        if code in names:
            return names[code]
        if code == "\\":
            return "\\"
        return code

    text = re.sub(r"\\(.)", replace, value, flags=re.S)
    text = html.unescape(text)
    return "\n".join(" ".join(part.split()) for part in text.splitlines()).strip()


def _bounded(text: str) -> str:
    return text if len(text) <= MAX_LABEL_CHARS else text[:MAX_LABEL_CHARS] + "…"


def _record_fields(value: str) -> list[str]:
    """Split a record label on `|`, dropping braces and `<port>` anchors."""
    fields: list[str] = []
    current: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char == "\\" and index + 1 < len(value):
            current.append(value[index + 1] if value[index + 1] in "{}|<> " else value[index : index + 2])
            index += 2
            continue
        if char in "{}|":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
        index += 1
    fields.append("".join(current))
    cleaned = []
    for item in fields:
        item = re.sub(r"^\s*<[^>]*>", "", item)
        item = item.replace("\\n", " ").replace("\\l", " ").replace("\\r", " ")
        item = " ".join(html.unescape(item).split())
        if item:
            cleaned.append(item)
    return cleaned


# --------------------------------------------------------------------------- #
# Parser
# --------------------------------------------------------------------------- #


@dataclass
class SourceBlock:
    index: int
    tokens: list[Token]
    source_line: int
    kind: str
    name: str
    strict: bool


@dataclass
class Scope:
    node: dict[str, Token]
    edge: dict[str, Token]
    cluster: str | None
    # True only directly inside the cluster's braces, where `label=` names it.
    owns_cluster: bool = False


class Parser:
    def __init__(self, diagram: Diagram, tokens: list[Token]) -> None:
        self.diagram = diagram
        self.tokens = tokens
        self.position = 0
        self.directed = diagram.kind == "digraph"
        self.seen_edges: set[tuple[str, str]] = set()
        self.invisible_nodes: set[str] = set()

    # -- token helpers ---------------------------------------------------- #

    def peek(self, offset: int = 0) -> Token | None:
        index = self.position + offset
        return self.tokens[index] if index < len(self.tokens) else None

    def line(self) -> int:
        token = self.peek() or (self.tokens[-1] if self.tokens else None)
        return token.line if token else self.diagram.source_line

    def take(self) -> Token:
        token = self.peek()
        if token is None:
            _fail(f"line {self.line()}: unexpected end of graph")
        self.position += 1
        return token

    def is_punct(self, value: str, offset: int = 0) -> bool:
        token = self.peek(offset)
        return token is not None and token.kind == "punct" and token.value == value

    def is_keyword(self, value: str, offset: int = 0) -> bool:
        token = self.peek(offset)
        return token is not None and token.kind == "id" and token.value.casefold() == value

    def expect(self, value: str) -> Token:
        token = self.take()
        if token.kind != "punct" or token.value != value:
            _fail(f"line {token.line}: expected '{value}'")
        return token

    def take_id(self) -> Token:
        token = self.take()
        if token.kind not in {"id", "str", "html"} or (
            token.kind == "id" and token.value.casefold() in KEYWORDS
        ):
            _fail(f"line {token.line}: expected an ID")
        if token.kind == "str":
            parts = [token.value]
            while self.is_punct("+"):
                self.position += 1
                following = self.take()
                if following.kind != "str":
                    _fail(f"line {following.line}: '+' must join two quoted strings")
                parts.append(following.value)
            return Token("str", "".join(parts), token.line)
        return token

    # -- grammar ---------------------------------------------------------- #

    def parse(self) -> None:
        while self.is_keyword("strict") or self.is_keyword("graph") or self.is_keyword("digraph"):
            self.position += 1
            if self.is_punct("{"):
                break
        if not self.is_punct("{"):
            self.take_id()  # graph name, already recorded on the block
        self.expect("{")
        self.statements(Scope({}, {}, None), 1)
        self.expect("}")

    def statements(self, scope: Scope, depth: int) -> set[str]:
        if depth > MAX_NESTING:
            _fail(f"line {self.line()}: subgraphs nested deeper than {MAX_NESTING}")
        members: set[str] = set()
        while not self.is_punct("}"):
            if self.peek() is None:
                _fail(f"line {self.line()}: missing '}}'")
            if self.is_punct(";"):
                self.position += 1
                continue
            members |= self.statement(scope, depth)
            if self.is_punct(";"):
                self.position += 1
        return members

    def statement(self, scope: Scope, depth: int) -> set[str]:
        token = self.peek()
        assert token is not None
        lowered = token.value.casefold() if token.kind == "id" else ""
        if lowered in {"graph", "node", "edge"} and self.is_punct("[", 1):
            self.position += 1
            attributes = self.attribute_lists()
            if lowered == "graph":
                self.graph_attributes(attributes, scope)
            else:
                target = scope.node if lowered == "node" else scope.edge
                target.update(attributes)
                self.count_discarded(attributes, NODE_CONTENT if lowered == "node" else EDGE_CONTENT)
            return set()
        if lowered in {"graph", "node", "edge"}:
            _fail(f"line {token.line}: '{lowered}' must be followed by an attribute list")
        if lowered in {"digraph", "strict"}:
            _fail(f"line {token.line}: nested '{lowered}' is not allowed")
        if lowered == "subgraph" or self.is_punct("{"):
            members = self.subgraph(scope, depth)
            if self.peek() is not None and self.peek().kind == "edgeop":
                self.edge_chain([members], token.line, scope, depth)
            return members
        if token.kind in {"id", "str", "html"} and self.is_punct("=", 1):
            key = self.take_id()
            self.position += 1
            value = self.take_id()
            self.graph_attributes({key.value.casefold(): value}, scope)
            return set()
        node_id = self.node_reference()
        if self.peek() is not None and self.peek().kind == "edgeop":
            self.ensure_node(node_id, scope)
            return self.edge_chain([{node_id}], token.line, scope, depth)
        created = node_id not in self.diagram.node_map
        node = self.diagram.add_node(node_id, scope.cluster)
        attributes = dict(scope.node) if created else {}
        if self.is_punct("["):
            attributes.update(self.attribute_lists())
        self.apply_node(node, attributes)
        return {node_id}

    def ensure_node(self, node_id: str, scope: Scope) -> None:
        """Create a node with the scope's defaults, as Graphviz does on first mention."""
        created = node_id not in self.diagram.node_map
        node = self.diagram.add_node(node_id, scope.cluster)
        if created and scope.node:
            self.apply_node(node, dict(scope.node), count=False)

    def node_reference(self) -> str:
        token = self.take_id()
        node_id = token.value if token.kind != "html" else _flatten_html(token.value)
        if self.is_punct(":"):
            self.diagram.discarded["ports"] += 1
            self.position += 1
            self.take_id()
            if self.is_punct(":"):
                self.position += 1
                self.take_id()
        return node_id

    def subgraph(self, scope: Scope, depth: int) -> set[str]:
        name = ""
        if self.is_keyword("subgraph"):
            self.position += 1
            if not self.is_punct("{"):
                name_token = self.take_id()
                name = name_token.value
        self.expect("{")
        cluster = scope.cluster
        if name.casefold().startswith("cluster"):
            node = self.diagram.add_node(name, scope.cluster, container=True)
            node.shape = "container"
            if name not in self.diagram._explicit_labels:
                node.label = re.sub(r"^cluster[_\-\s]*", "", name, flags=re.I) or name
            cluster = name
        inner = Scope(dict(scope.node), dict(scope.edge), cluster, cluster != scope.cluster)
        members = self.statements(inner, depth + 1)
        self.expect("}")
        return members

    def attribute_lists(self) -> dict[str, Token]:
        attributes: dict[str, Token] = {}
        while self.is_punct("["):
            self.position += 1
            while not self.is_punct("]"):
                if self.peek() is None:
                    _fail(f"line {self.line()}: missing ']'")
                key = self.take_id()
                if self.is_punct("="):
                    self.position += 1
                    value = self.take_id()
                else:
                    value = Token("id", "true", key.line)
                attributes[key.value.casefold()] = value
                if self.is_punct(",") or self.is_punct(";"):
                    self.position += 1
            self.expect("]")
        return attributes

    def count_discarded(self, attributes: dict[str, Token], content: set[str]) -> None:
        if any(key in LINK_ATTRIBUTES for key in attributes):
            self.diagram.discarded["click_handlers"] += 1
        if any(key not in content and key not in LINK_ATTRIBUTES for key in attributes):
            self.diagram.discarded["style_directives"] += 1

    def graph_attributes(self, attributes: dict[str, Token], scope: Scope) -> None:
        for key, token in attributes.items():
            if key == "label":
                text = self.label_text(token, {"G": self.diagram.name})
                if scope.cluster is None:
                    if text:
                        self.diagram.meta["title"] = text
                elif not scope.owns_cluster:
                    self.diagram.discarded["style_directives"] += 1
                else:
                    cluster = self.diagram.node_map[scope.cluster]
                    if text:
                        cluster.label = text
                        self.diagram._explicit_labels.add(scope.cluster)
            elif key == "rankdir" and scope.cluster is None:
                value = token.value.upper()
                self.diagram.direction = {"TB": "TD", "LR": "LR", "RL": "RL", "BT": "BT"}.get(value, "TD")
            elif key in LINK_ATTRIBUTES:
                self.diagram.discarded["click_handlers"] += 1
            else:
                self.diagram.discarded["style_directives"] += 1

    def label_text(self, token: Token, names: dict[str, str]) -> str:
        if token.kind == "html":
            return _bounded(_flatten_html(token.value))
        return _bounded(_escaped_text(token.value, names))

    def apply_node(self, node: Node, attributes: dict[str, Token], count: bool = True) -> None:
        if not attributes:
            return
        if count:
            self.count_discarded(attributes, NODE_CONTENT)
        shape_token = attributes.get("shape")
        shape_name = shape_token.value.casefold() if shape_token else ""
        if shape_token is not None and not node.container:
            node.shape = SHAPES.get(shape_name, "rect")
        style = attributes.get("style")
        if style is not None and "invis" in style.value.casefold():
            self.invisible_nodes.add(node.id)
            node.shape = "invisible"
        label = attributes.get("label")
        if label is not None and not node.container:
            if shape_name in {"record", "mrecord"} and label.kind != "html":
                fields = _record_fields(label.value.replace("\\N", node.id))
                if fields:
                    node.label = _bounded(fields[0])
                    node.fields = [_bounded(item) for item in fields[1:]]
            else:
                text = self.label_text(label, {"N": node.id, "G": self.diagram.name})
                node.label = text
            self.diagram._explicit_labels.add(node.id)
        xlabel = attributes.get("xlabel")
        if xlabel is not None:
            text = self.label_text(xlabel, {"N": node.id, "G": self.diagram.name})
            if text and f"xlabel: {text}" not in node.fields:
                node.fields.append(f"xlabel: {text}")

    def edge_chain(self, first: list[set[str]], line: int, scope: Scope, depth: int) -> set[str]:
        groups = list(first)
        while self.peek() is not None and self.peek().kind == "edgeop":
            operator = self.take()
            if self.directed and operator.value == "--":
                _fail(f"line {operator.line}: '--' edge in a digraph")
            if not self.directed and operator.value == "->":
                _fail(f"line {operator.line}: '->' edge in an undirected graph")
            if self.is_keyword("subgraph") or self.is_punct("{"):
                groups.append(self.subgraph(scope, depth))
            else:
                node_id = self.node_reference()
                self.ensure_node(node_id, scope)
                groups.append({node_id})
        attributes = dict(scope.edge)
        if self.is_punct("["):
            attributes.update(self.attribute_lists())
        if attributes:
            self.count_discarded(attributes, EDGE_CONTENT)
        order = {node.id: index for index, node in enumerate(self.diagram.nodes)}
        for sources, targets in zip(groups, groups[1:]):
            for source in sorted(sources, key=order.get):
                for target in sorted(targets, key=order.get):
                    self.add_edge(source, target, attributes)
        members: set[str] = set()
        for group in groups:
            members |= group
        return members

    def add_edge(self, source: str, target: str, attributes: dict[str, Token]) -> None:
        style_token = attributes.get("style")
        style_value = style_token.value.casefold() if style_token else ""
        if "invis" in style_value:
            self.diagram.discarded["layout_edges"] += 1
            return
        if self.diagram.strict:
            key = (source, target) if self.directed else tuple(sorted((source, target)))
            if key in self.seen_edges:
                return
            self.seen_edges.add(key)
        names = {"T": source, "H": target, "G": self.diagram.name,
                 "E": f"{source}{'->' if self.directed else '--'}{target}"}
        label = ""
        for key in ("label", "xlabel"):
            if key in attributes:
                label = self.label_text(attributes[key], names)
                if label:
                    break
        ends = [
            f"{key[:-5]} '{self.label_text(attributes[key], names)}'"
            for key in ("taillabel", "headlabel")
            if key in attributes and self.label_text(attributes[key], names)
        ]
        if ends and len(self.diagram.notes) < 200:
            self.diagram.notes.append(f"edge {source} → {target} ends: {', '.join(ends)}")
        style = next((EDGE_STYLES[part] for part in re.split(r"[\s,]+", style_value) if part in EDGE_STYLES), "solid")
        direction = attributes["dir"].value.casefold() if "dir" in attributes else ("forward" if self.directed else "none")
        head = attributes["arrowhead"].value.casefold() if "arrowhead" in attributes else "normal"
        tail = attributes["arrowtail"].value.casefold() if "arrowtail" in attributes else "normal"
        if direction == "back":
            source, target = target, source
            head = tail
        arrowhead = ARROWHEADS.get(re.sub(r"^[lr]", "", head), "arrow")
        undirected = direction == "none"
        if undirected:
            arrowhead = "none"
        self.diagram.add_edge(
            source,
            target,
            label=label,
            style=style,
            arrowhead=arrowhead,
            bidirectional=direction == "both",
            undirected=undirected,
        )


def split_blocks(tokens: list[Token], start_index: int, source_line: int) -> list[SourceBlock]:
    blocks: list[SourceBlock] = []
    position = 0
    while position < len(tokens):
        start = position
        strict = False
        token = tokens[position]
        if token.kind == "id" and token.value.casefold() == "strict":
            strict = True
            position += 1
        if position >= len(tokens) or tokens[position].kind != "id" or tokens[position].value.casefold() not in {"graph", "digraph"}:
            line = tokens[position].line if position < len(tokens) else token.line
            _fail(f"line {line}: expected 'graph' or 'digraph'")
        kind = tokens[position].value.casefold()
        position += 1
        name = ""
        if position < len(tokens) and tokens[position].kind in {"id", "str", "html"}:
            name = tokens[position].value if tokens[position].kind != "html" else _flatten_html(tokens[position].value)
            position += 1
        if position >= len(tokens) or tokens[position].kind != "punct" or tokens[position].value != "{":
            _fail(f"line {token.line}: expected '{{' after the graph header")
        depth = 0
        while position < len(tokens):
            current = tokens[position]
            if current.kind == "punct" and current.value == "{":
                depth += 1
                if depth > MAX_NESTING + 1:
                    _fail(f"line {current.line}: subgraphs nested deeper than {MAX_NESTING}")
            elif current.kind == "punct" and current.value == "}":
                depth -= 1
                if depth == 0:
                    position += 1
                    break
            position += 1
        else:
            _fail(f"line {token.line}: graph is missing its closing '}}'")
        blocks.append(
            SourceBlock(start_index + len(blocks), tokens[start:position], token.line, kind, name, strict)
        )
    return blocks


def _read_bounded(path: Path) -> str:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)
    except OSError as error:
        _fail(f"{path}: {error.strerror or 'cannot read'}")
    if len(data) > MAX_SOURCE_BYTES:
        _fail(f"source exceeds the {MAX_SOURCE_BYTES // (1024 * 1024)} MiB limit")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        _fail(f"{path.name}: source is not valid UTF-8 text")


FENCE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})\s*([\w-]*)[^\n]*$")


def load_blocks(path: Path) -> list[SourceBlock]:
    text = _read_bounded(path)
    if path.suffix.casefold() not in MARKDOWN_SUFFIXES:
        blocks = split_blocks(tokenize(text), 0, 1)
    else:
        blocks = []
        lines = text.splitlines()
        index = 0
        while index < len(lines):
            match = FENCE.match(lines[index])
            if not match:
                index += 1
                continue
            marker, language = match.group(2), match.group(3).casefold()
            body_start = index + 1
            end = body_start
            while end < len(lines) and not lines[end].strip().startswith(marker):
                end += 1
            if language in FENCE_LANGUAGES:
                body = "\n".join(lines[body_start:end])
                blocks.extend(split_blocks(tokenize(body, body_start + 1), len(blocks), body_start + 1))
            index = end + 1
    if not blocks:
        _fail("no DOT graph found (expected 'graph' or 'digraph', or a ```dot fence in Markdown)")
    return blocks


def parse_block(block: SourceBlock) -> Diagram:
    diagram = Diagram(block.index, block.kind, block.source_line, name=block.name, strict=block.strict)
    if block.name:
        diagram.meta["graph id"] = _bounded(block.name)
    parser = Parser(diagram, block.tokens)
    parser.parse()
    if parser.invisible_nodes:
        diagram.notes.append(
            f"{len(parser.invisible_nodes)} invisible node(s) (style=invis) are layout spacers; drop them unless an edge needs them"
        )
    if diagram.discarded["layout_edges"]:
        diagram.notes.append(f"{diagram.discarded['layout_edges']} invisible edge(s) dropped as layout-only")
    if diagram.discarded["ports"]:
        diagram.notes.append(f"{diagram.discarded['ports']} port reference(s) collapsed to their node")
    _finalize_degrees(diagram)
    return diagram


# --------------------------------------------------------------------------- #
# Analysis and output (same shape as mermaid_extract.py)
# --------------------------------------------------------------------------- #


def _finalize_degrees(diagram: Diagram) -> None:
    nodes = diagram.node_map
    for edge in diagram.edges:
        if edge.source in nodes:
            nodes[edge.source].out_degree += 1
        if edge.target in nodes:
            nodes[edge.target].in_degree += 1


def _has_cycle(nodes: list[Node], edges: list[Edge]) -> bool:
    adjacency: dict[str, list[str]] = {node.id: [] for node in nodes}
    for edge in edges:
        if edge.source in adjacency and edge.target in adjacency and not edge.undirected:
            adjacency[edge.source].append(edge.target)
    WHITE, GREY, BLACK = 0, 1, 2
    colors = {node.id: WHITE for node in nodes}

    def visit(start: str) -> bool:
        stack: list[tuple[str, Any]] = [(start, iter(adjacency[start]))]
        colors[start] = GREY
        while stack:
            node_id, targets = stack[-1]
            for target in targets:
                if colors.get(target, BLACK) == GREY:
                    return True
                if colors.get(target, BLACK) == WHITE:
                    colors[target] = GREY
                    stack.append((target, iter(adjacency.get(target, []))))
                    break
            else:
                colors[node_id] = BLACK
                stack.pop()
        return False

    return any(colors[node.id] == WHITE and visit(node.id) for node in nodes)


def _type_candidates(diagram: Diagram, shapes: dict[str, int], clusters: int) -> list[str]:
    records = shapes.get("record", 0)
    leaves = sum(count for shape, count in shapes.items() if shape != "container")
    if records and records * 2 >= leaves:
        uml = any(edge.arrowhead in {"inheritance", "realization"} for edge in diagram.edges) or any(
            "(" in item for node in diagram.nodes for item in node.fields
        )
        return ["UML class", "ER / data model"] if uml else ["ER / data model", "UML class"]
    if diagram.kind == "graph":
        return ["architecture", "dependency graph"]
    candidates: list[str] = []
    if shapes.get("rhombus"):
        candidates.append("flowchart")
    if clusters:
        candidates.append("architecture")
    candidates += ["dependency graph", "flowchart", "architecture"]
    return list(dict.fromkeys(candidates))


def analyze(diagram: Diagram) -> dict[str, Any]:
    containers = [node for node in diagram.nodes if node.container or node.children]
    leaves = [node for node in diagram.nodes if not (node.container or node.children)]
    shapes: dict[str, int] = {}
    for node in diagram.nodes:
        shapes[node.shape] = shapes.get(node.shape, 0) + 1

    def name(node: Node) -> str:
        return node.label.replace("\n", " · ") or node.id

    hubs = [
        {"id": node.id, "label": name(node), "degree": node.in_degree + node.out_degree}
        for node in sorted(leaves, key=lambda item: (item.in_degree + item.out_degree, item.id), reverse=True)[:5]
        if node.in_degree + node.out_degree > 0
    ]
    directed = diagram.kind == "digraph"
    entry_points = [name(node) for node in leaves if directed and node.out_degree and not node.in_degree]
    terminals = [name(node) for node in leaves if directed and node.in_degree and not node.out_degree]
    orphans = [
        name(node) for node in leaves
        if not node.in_degree and not node.out_degree and node.shape != "invisible"
    ]
    candidates = _type_candidates(diagram, shapes, len(containers))
    node_budget, edge_budget = BUDGETS.get(candidates[0], DEFAULT_BUDGET)
    collapsible = [
        {
            "id": node.id,
            "label": name(node),
            "children": len(node.children),
            "child_labels": [name(diagram.node_map[child]) for child in node.children if child in diagram.node_map][:8],
        }
        for node in containers
        if node.children
    ]
    collapsible.sort(key=lambda item: item["children"], reverse=True)
    drawable = sum(1 for node in leaves if node.shape != "invisible")
    return {
        "nodes_total": len(diagram.nodes),
        "nodes_drawable": drawable,
        "containers": len(containers),
        "leaves": len(leaves),
        "edges_total": len(diagram.edges),
        "edges_labeled": sum(bool(edge.label) for edge in diagram.edges),
        "edges_dangling": 0,
        "max_depth": max((node.depth for node in diagram.nodes), default=0),
        "shapes": dict(sorted(shapes.items(), key=lambda item: (-item[1], item[0]))),
        "has_cycle": _has_cycle(diagram.nodes, diagram.edges),
        "hubs": hubs,
        "entry_points": entry_points[:6],
        "terminals": terminals[:6],
        "orphans": orphans[:6],
        "type_candidates": candidates,
        "collapsible_groups": collapsible[:8],
        "node_budget": node_budget,
        "edge_budget": edge_budget,
        "over_node_budget": drawable > node_budget,
        "over_edge_budget": len(diagram.edges) > edge_budget,
    }


def _escape_markdown(text: str) -> str:
    encoded = html.escape(text, quote=False)
    return re.sub(r"([\\`*{}\[\]()#+\-.!_|>])", r"\\\1", encoded)


def _escape_table(text: str) -> str:
    return _escape_markdown(text.replace("\n", " ⏎ "))


def _block_summary(block: SourceBlock, selected: list[Diagram]) -> str:
    diagram = next((item for item in selected if item.index == block.index), None)
    if diagram is None:
        try:
            diagram = parse_block(block)
        except ExtractError as error:
            return f"[{block.index}] unparsed: {_escape_markdown(str(error))}"
    return f"[{diagram.index}] {diagram.kind} ({len(diagram.nodes)}n/{len(diagram.edges)}e)"


def digest(path: Path, blocks: list[SourceBlock], selected: list[Diagram], max_rows: int) -> str:
    output = [f"# DOT IR — {path.name}", ""]
    output.append(f"{len(blocks)} diagram(s): " + ", ".join(_block_summary(block, selected) for block in blocks))
    for diagram in selected:
        info = analyze(diagram)
        output.extend(
            [
                "",
                f"## Diagram {diagram.index} — {diagram.kind}" + (" (strict)" if diagram.strict else ""),
                "",
                f"- source layout: discarded (positions, sizes, ranks ignored); direction: {diagram.direction}",
                f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
                f"{info['containers']} containers, depth {info['max_depth']}",
                f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, "
                f"{info['edges_dangling']} dangling), cycle: {info['has_cycle']}",
                f"- shapes: {info['shapes']}",
                f"- type candidates: {', '.join(info['type_candidates'])}",
                f"- budget: nodes {'OVER' if info['over_node_budget'] else 'ok'} (max {info['node_budget']}), "
                f"edges {'OVER' if info['over_edge_budget'] else 'ok'} (max {info['edge_budget']})",
            ]
        )
        if diagram.meta:
            output.append("- meta: " + "; ".join(f"{key}: {_escape_table(value)}" for key, value in diagram.meta.items()))
        if diagram.discarded["style_directives"] or diagram.discarded["click_handlers"]:
            output.append(
                f"- discarded: {diagram.discarded['style_directives']} style/layout attribute list(s), "
                f"{diagram.discarded['click_handlers']} link/tooltip attribute list(s)"
            )
        if diagram.notes:
            output.append(f"- notes: {'; '.join(_escape_markdown(note) for note in diagram.notes[:8])}")
        if info["hubs"]:
            output.append(
                "- hubs (focal candidates): "
                + ", ".join(f"{_escape_markdown(hub['label'])}({hub['degree']})" for hub in info["hubs"])
            )
        if info["entry_points"]:
            output.append(f"- entry points: {', '.join(_escape_markdown(label) for label in info['entry_points'])}")
        if info["terminals"]:
            output.append(f"- terminals: {', '.join(_escape_markdown(label) for label in info['terminals'])}")
        if info["orphans"]:
            output.append(f"- unconnected: {', '.join(_escape_markdown(label) for label in info['orphans'])}")
        if info["collapsible_groups"]:
            output.append("- collapsible groups (simplify here first):")
            for group in info["collapsible_groups"]:
                output.append(
                    f"  - {_escape_markdown(group['label'])} — {group['children']} children: "
                    + ", ".join(_escape_markdown(label) for label in group["child_labels"])
                )
        output.extend(["", "### Nodes", "", "| id | label | shape | depth | parent | deg | fields |",
                       "|---|---|---|---|---|---|---|"])
        for node in diagram.nodes[:max_rows]:
            output.append(
                f"| {_escape_table(node.id)} | {_escape_table(node.label)} | {node.shape} | "
                f"{node.depth} | {_escape_table(node.parent) if node.parent else '-'} | "
                f"{node.in_degree}/{node.out_degree} | {_escape_table('; '.join(node.fields)) or '-'} |"
            )
        if len(diagram.nodes) > max_rows:
            output.append(f"| … | +{len(diagram.nodes) - max_rows} more (use --json) | | | | | |")
        output.extend(["", "### Edges", "", "| source | target | label | style |", "|---|---|---|---|"])
        names = {node.id: node.label.split("\n")[0] for node in diagram.nodes}
        for edge in diagram.edges[:max_rows]:
            marks = [edge.style, edge.arrowhead]
            if edge.bidirectional:
                marks.append("bidir")
            if edge.undirected:
                marks.append("undirected")
            output.append(
                f"| {_escape_table(names.get(edge.source, edge.source))} | "
                f"{_escape_table(names.get(edge.target, edge.target))} | "
                f"{_escape_table(edge.label) or '-'} | {' '.join(marks)} |"
            )
        if len(diagram.edges) > max_rows:
            output.append(f"| … | +{len(diagram.edges) - max_rows} more (use --json) | | |")
    output.append("")
    return "\n".join(output)


def to_json(path: Path, blocks: list[SourceBlock], selected: list[Diagram]) -> str:
    return json.dumps(
        {
            "source": str(path),
            "diagrams_total": len(blocks),
            "diagrams": [
                {
                    "index": diagram.index,
                    "kind": diagram.kind,
                    "strict": diagram.strict,
                    "source_line": diagram.source_line,
                    "direction": diagram.direction,
                    "analysis": analyze(diagram),
                    "meta": diagram.meta,
                    "discarded": diagram.discarded,
                    "unsupported_lines": diagram.unsupported_lines,
                    "fragments": [],
                    "notes": diagram.notes,
                    "nodes": [asdict(node) for node in diagram.nodes],
                    "edges": [asdict(edge) for edge in diagram.edges],
                }
                for diagram in selected
            ],
        },
        indent=2,
        ensure_ascii=False,
    )


def select_blocks(blocks: list[SourceBlock], selector: str | None) -> list[SourceBlock]:
    if selector is None:
        return blocks[:1]
    if selector == "all":
        return blocks
    if selector.isdigit():
        index = int(selector)
        selected = [block for block in blocks if block.index == index]
        if not selected:
            _fail(f"no diagram with index {index} (have 0..{len(blocks) - 1})")
        return selected
    _fail("--diagram must be an index or 'all'")


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except ExtractError as error:
        print(f"dot_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    except RecursionError:
        print("dot_extract: input nests too deeply", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help=".dot or .gv file, or Markdown with dot/graphviz fences")
    parser.add_argument("--diagram", help="diagram index or 'all' (default: first diagram)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40, help="rows per table in the Markdown digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        _fail("--max-rows must be at least 1")
    path = Path(args.file)
    if not path.is_file():
        _fail(f"{path}: no such file")
    blocks = load_blocks(path)
    selected = [parse_block(block) for block in select_blocks(blocks, args.diagram)]
    output = to_json(path, blocks, selected) if args.json else digest(path, blocks, selected, args.max_rows)
    if args.out:
        try:
            Path(args.out).write_text(output, encoding="utf-8")
        except OSError as error:
            _fail(f"cannot write {args.out}: {error.strerror or 'write failed'}")
        print(f"wrote {args.out} ({len(output)} bytes)")
    else:
        sys.stdout.write(output if output.endswith("\n") else output + "\n")
    return 0


if __name__ == "__main__":
    _configure_stdout_utf8()
    raise SystemExit(main())
