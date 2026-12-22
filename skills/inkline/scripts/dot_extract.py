#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from Graphviz DOT text.

Trust boundary: this reads bounded text and nothing else. No Graphviz tool is
run, nothing a URL or image attribute names is opened, and every ID and label
stays inert data. Positions, colors, fonts and links are counted and dropped.

It reads the documented DOT grammar from .dot and .gv files, or from fenced
``dot``/``graphviz``/``gv`` blocks in Markdown. Subgraphs named `cluster*`
become containers, ports collapse to their node, HTML labels become plain text
and record labels become a title plus fields.

Usage:
    python3 dot_extract.py <file> [--diagram N|all] [--json]
                           [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, malformed, or over limits.
"""

from __future__ import annotations

import html
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from board_ir import (BoardError as ExtractError, TextEdge, TextNode, block_list,  # noqa: E402
                      cell, configure_stdout_utf8, count_lines, count_links, finding_lines,
                      graph_facts, graph_json, graph_tables, link_count, listed, loops,
                      read_text, run_text_import, text_name)


MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_TOKENS = 500_000
MAX_NESTING = 40
MAX_NODES = 2000
MAX_EDGES = 5000
MAX_LABEL_CHARS = 2000
MAX_END_NOTES = 200
MARKDOWN_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
FENCE_LANGUAGES = {"dot", "graphviz", "gv"}
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*([\w-]*)")

KEYWORDS = {"strict", "graph", "digraph", "subgraph", "node", "edge"}
ID_KINDS = {"id", "str", "html"}
# Attributes that carry content; anything else is layout or styling.
NODE_CONTENT = {"label", "shape", "xlabel", "style"}
EDGE_CONTENT = {"label", "xlabel", "headlabel", "taillabel", "style", "dir",
                "arrowhead", "arrowtail"}
LINK_ATTRIBUTES = {"url", "href", "target", "tooltip", "image", "imagepath",
                   "fontpath", "stylesheet", "id"} | {
    end + name for end in ("edge", "head", "tail", "label")
    for name in ("url", "href", "target", "tooltip")}

SHAPES = {name: shape for shape, names in {
    "rect": "box rect rectangle square msquare",
    "text": "plain plaintext none underline",
    "ellipse": "ellipse oval egg",
    "circle": "circle doublecircle mcircle",
    "point": "point",
    "rhombus": "diamond mdiamond",
    "cylinder": "cylinder",
    "note": "note",
    "folder": "tab folder",
    "cube": "box3d",
    "component": "component",
    "hexagon": "hexagon octagon doubleoctagon tripleoctagon septagon",
    "parallelogram": "parallelogram",
    "trapezoid": "trapezium invtrapezium",
    "pentagon": "house invhouse pentagon",
    "triangle": "triangle invtriangle",
    "record": "record mrecord",
    "star": "star",
    "asymmetric": "cds larrow rarrow lpromoter rpromoter",
}.items() for name in names.split()}
ARROWHEADS = {name: head for head, names in {
    "arrow": "normal vee open inv crow box obox halfopen",
    "inheritance": "empty onormal",
    "composition": "diamond",
    "aggregation": "odiamond ediamond",
    "circle": "dot odot invdot invodot",
    "cross": "tee",
    "none": "none",
}.items() for name in names.split()}
EDGE_STYLES = {"dashed": "dashed", "dotted": "dotted", "bold": "thick", "solid": "solid"}
DIRECTIONS = {"TB": "TD", "LR": "LR", "RL": "RL", "BT": "BT"}


# --- tokens ------------------------------------------------------------------


class Token(NamedTuple):
    kind: str  # id, str, html, punct, edgeop
    value: str
    line: int


LEXEME = re.compile(
    r"(?P<newline>\n)|(?P<space>[ \t\r\f\v\ufeff]+)|(?P<hash>#[^\n]*)|(?P<remark>//[^\n]*)"
    r"|(?P<block>/\*)|(?P<edgeop>->|--)|(?P<punct>[{}\[\];,=:+])"
    r'|(?P<str>")|(?P<html><)'
    r"|(?P<id>-?(?:\.\d+|\d+(?:\.\d*)?)|[^\W\d]\w*)")
QUOTED = re.compile(r'"([^"\\]*(?:\\.[^"\\]*)*)"', re.S)
ANGLE = re.compile(r"[<>]")


def _unquote(match: re.Match[str]) -> str:
    """Only an escaped quote or line break is resolved here; labels keep the rest."""
    code = match.group(1)
    if code == '"':
        return code
    return "" if code in ("\n", "\r\n") else match.group(0)


def _html_end(text: str, start: int) -> int | None:
    depth = 0
    for bracket in ANGLE.finditer(text, start):
        depth += 1 if bracket.group() == "<" else -1
        if depth == 0:
            return bracket.end()
    return None


def _unexpected(char: str, line: int) -> ExtractError:
    shown = repr(char) if char.isprintable() and ord(char) < 128 else f"U+{ord(char):04X}"
    return ExtractError(f"line {line}: unexpected character {shown}")


def tokenize(text: str, first_line: int = 1) -> list[Token]:
    tokens: list[Token] = []
    position, line, at_line_start = 0, first_line, True
    while position < len(text):
        match = LEXEME.match(text, position)
        kind = match.lastgroup if match else None
        # '#' is a preprocessor line only when nothing precedes it on the line.
        if kind is None or (kind == "hash" and not at_line_start):
            raise _unexpected(text[position], line)
        value, end = match.group(), match.end()
        if kind == "newline":
            line, at_line_start, position = line + 1, True, end
            continue
        if kind != "space":
            at_line_start = False
        began = line
        if kind == "block":
            close = text.find("*/", end)
            if close < 0:
                raise ExtractError(f"line {line}: unterminated comment")
            line += text.count("\n", position, close)
            end = close + 2
        elif kind == "str":
            quoted = QUOTED.match(text, position)
            if not quoted:
                raise ExtractError(f"line {line}: unterminated string")
            value = re.sub(r"\\(\r\n|.)", _unquote, quoted.group(1), flags=re.S)
            end = quoted.end()
            line += quoted.group().count("\n")
        elif kind == "html":
            end = _html_end(text, position)
            if end is None:
                raise ExtractError(f"line {line}: unterminated HTML label")
            value = text[position + 1:end - 1]
            line += value.count("\n")
        if kind in ("edgeop", "punct", "str", "html", "id"):
            if len(tokens) >= MAX_TOKENS:
                raise ExtractError(f"token limit exceeded (max {MAX_TOKENS})")
            tokens.append(Token(kind, value, began))
        position = end
    return tokens


# --- labels ------------------------------------------------------------------


def _squeeze(text: str) -> list[str]:
    return [" ".join(line.split()) for line in text.splitlines()]


def _flatten_html(value: str) -> str:
    for pattern, replacement in ((r"<br\s*/?>|</(?:tr|p|div)\s*>", "\n"),
                                 (r"</t[dh]\s*>", " "), (r"<[^>]*>", "")):
        value = re.sub(pattern, replacement, value, flags=re.I)
    return "\n".join(filter(None, _squeeze(html.unescape(value))))


def _escaped_text(value: str, names: dict[str, str]) -> str:
    """Expand the DOT escString codes; any other escaped character stands for itself."""

    def expand(match: re.Match[str]) -> str:
        code = match.group(1)
        return "\n" if code in "nlr" else names.get(code, code)

    text = html.unescape(re.sub(r"\\(.)", expand, value, flags=re.S))
    return "\n".join(_squeeze(text)).strip()


def _bounded(text: str) -> str:
    return text if len(text) <= MAX_LABEL_CHARS else text[:MAX_LABEL_CHARS] + "…"


def _label(token: Token, names: dict[str, str]) -> str:
    if token.kind == "html":
        return _bounded(_flatten_html(token.value))
    return _bounded(_escaped_text(token.value, names))


def _record_fields(value: str) -> list[str]:
    """Cells of a record label, without braces or `<port>` anchors."""
    cells = [""]
    for piece in re.findall(r"\\.|[{}|]|[^{}|\\]+|\\", value, flags=re.S):
        if piece in ("{", "}", "|"):
            cells.append("")
        elif len(piece) == 2 and piece[0] == "\\" and piece[1] in "{}|<> ":
            cells[-1] += piece[1]
        else:
            cells[-1] += piece
    cleaned = []
    for item in cells:
        item = re.sub(r"\\[nlr]", " ", re.sub(r"^\s*<[^>]*>", "", item))
        if item := " ".join(html.unescape(item).split()):
            cleaned.append(item)
    return cleaned


# --- the graph ---------------------------------------------------------------


@dataclass
class Diagram:
    index: int
    kind: str
    source_line: int
    name: str = ""
    strict: bool = False
    direction: str = "TD"
    nodes: list[TextNode] = field(default_factory=list)
    edges: list[TextEdge] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    unsupported_lines: list[int] = field(default_factory=list)
    discarded: dict[str, int] = field(default_factory=lambda: dict.fromkeys(
        ("style_directives", "click_handlers", "unsupported_statements",
         "layout_edges", "ports"), 0))
    node_map: dict[str, TextNode] = field(default_factory=dict)

    def add_node(self, node_id: str, parent: str | None, container: bool = False) -> TextNode:
        node = self.node_map.get(node_id)
        if node is None:
            if len(self.nodes) >= MAX_NODES:
                raise ExtractError(f"node limit exceeded (max {MAX_NODES})")
            node = TextNode(node_id, node_id, "container" if container else "ellipse",
                            container=container)
            self.nodes.append(node)
            self.node_map[node_id] = node
        else:
            node.container = node.container or container
            # Graphviz moves a loose node into the first cluster that names it.
            if node.parent is not None or parent == node_id:
                return node
        if parent is not None:
            owner = self.node_map[parent]
            node.parent, node.depth = parent, owner.depth + 1
            if node_id not in owner.children:
                owner.children.append(node_id)
                owner.container = True
        return node

    def add_edge(self, source: str, target: str, **values: Any) -> None:
        if len(self.edges) >= MAX_EDGES:
            raise ExtractError(f"edge limit exceeded (max {MAX_EDGES})")
        order = len(self.edges) + 1
        self.edges.append(TextEdge(f"e{order}", source, target, order=order, **values))


# --- the grammar -------------------------------------------------------------


@dataclass
class SourceBlock:
    index: int
    tokens: list[Token]
    source_line: int
    kind: str
    name: str
    strict: bool


class Scope(NamedTuple):
    """Defaults and containment in force between one pair of braces."""

    node: dict[str, Token]
    edge: dict[str, Token]
    cluster: str | None = None
    # True only directly inside the cluster's braces, where `label=` names it.
    owns_cluster: bool = False


class Parser:
    def __init__(self, diagram: Diagram, tokens: list[Token]) -> None:
        self.diagram = diagram
        self.tokens = tokens
        self.position = 0
        self.directed = diagram.kind == "digraph"
        self.seen_edges: set[tuple[str, ...]] = set()
        self.invisible_nodes: set[str] = set()
        self.named: set[str] = set()  # nodes whose label the source chose

    # tokens

    def peek(self, offset: int = 0) -> Token | None:
        index = self.position + offset
        return self.tokens[index] if index < len(self.tokens) else None

    def line(self) -> int:
        return (self.peek() or self.tokens[-1]).line

    def at(self, value: str, offset: int = 0) -> bool:
        token = self.peek(offset)
        return token is not None and token.kind == "punct" and token.value == value

    def at_keyword(self, *words: str) -> bool:
        token = self.peek()
        return token is not None and token.kind == "id" and token.value.casefold() in words

    def at_edge(self) -> bool:
        token = self.peek()
        return token is not None and token.kind == "edgeop"

    def accept(self, *values: str) -> bool:
        if any(self.at(value) for value in values):
            self.position += 1
            return True
        return False

    def take(self) -> Token:
        token = self.peek()
        if token is None:
            raise ExtractError(f"line {self.line()}: unexpected end of graph")
        self.position += 1
        return token

    def expect(self, value: str) -> None:
        token = self.take()
        if token.kind != "punct" or token.value != value:
            raise ExtractError(f"line {token.line}: expected '{value}'")

    def take_id(self) -> Token:
        token = self.take()
        if token.kind not in ID_KINDS or (
                token.kind == "id" and token.value.casefold() in KEYWORDS):
            raise ExtractError(f"line {token.line}: expected an ID")
        if token.kind != "str":
            return token
        parts = [token.value]
        while self.accept("+"):
            following = self.take()
            if following.kind != "str":
                raise ExtractError(
                    f"line {following.line}: '+' must join two quoted strings")
            parts.append(following.value)
        return Token("str", "".join(parts), token.line)

    # statements

    def parse(self) -> None:
        while self.at_keyword("strict", "graph", "digraph"):
            self.position += 1
            if self.at("{"):
                break
        if not self.at("{"):
            self.take_id()  # the graph's name is already on the block
        self.expect("{")
        self.body(Scope({}, {}), 1)

    def body(self, scope: Scope, depth: int) -> set[str]:
        """Statements up to and including the closing brace; returns the nodes named."""
        if depth > MAX_NESTING:
            raise ExtractError(
                f"line {self.line()}: subgraphs nested deeper than {MAX_NESTING}")
        members: set[str] = set()
        while not self.accept("}"):
            if self.peek() is None:
                raise ExtractError(f"line {self.line()}: missing '}}'")
            if self.accept(";"):
                continue
            members |= self.statement(scope, depth)
            self.accept(";")
        return members

    def statement(self, scope: Scope, depth: int) -> set[str]:
        token = self.tokens[self.position]
        word = token.value.casefold() if token.kind == "id" else ""
        if word in ("graph", "node", "edge"):
            self.defaults(word, scope)
            return set()
        if word in ("digraph", "strict"):
            raise ExtractError(f"line {token.line}: nested '{word}' is not allowed")
        if word == "subgraph" or self.at("{"):
            members = self.subgraph(scope, depth)
            if self.at_edge():
                self.edge_chain(members, scope, depth)
            return members
        if token.kind in ID_KINDS and self.at("=", 1):
            key = self.take_id()
            self.position += 1
            self.graph_attributes({key.value.casefold(): self.take_id()}, scope)
            return set()
        node_id = self.node_reference()
        if self.at_edge():
            self.mention(node_id, scope)
            return self.edge_chain({node_id}, scope, depth)
        created = node_id not in self.diagram.node_map
        node = self.diagram.add_node(node_id, scope.cluster)
        attributes = dict(scope.node) if created else {}
        attributes.update(self.attribute_lists())
        self.apply_node(node, attributes)
        return {node_id}

    def defaults(self, word: str, scope: Scope) -> None:
        line = self.take().line
        if not self.at("["):
            raise ExtractError(
                f"line {line}: '{word}' must be followed by an attribute list")
        attributes = self.attribute_lists()
        if word == "graph":
            self.graph_attributes(attributes, scope)
            return
        getattr(scope, word).update(attributes)
        self.count_discarded(attributes, NODE_CONTENT if word == "node" else EDGE_CONTENT)

    def mention(self, node_id: str, scope: Scope) -> None:
        """An edge endpoint takes the scope's node defaults when it first appears."""
        created = node_id not in self.diagram.node_map
        node = self.diagram.add_node(node_id, scope.cluster)
        if created:
            self.apply_node(node, scope.node, count=False)

    def node_reference(self) -> str:
        token = self.take_id()
        node_id = _flatten_html(token.value) if token.kind == "html" else token.value
        if self.accept(":"):
            self.diagram.discarded["ports"] += 1
            self.take_id()
            if self.accept(":"):
                self.take_id()
        return node_id

    def subgraph(self, scope: Scope, depth: int) -> set[str]:
        name = ""
        if self.at_keyword("subgraph"):
            self.position += 1
            if not self.at("{"):
                name = self.take_id().value
        self.expect("{")
        cluster = scope.cluster
        if name.casefold().startswith("cluster"):
            node = self.diagram.add_node(name, scope.cluster, container=True)
            node.shape = "container"
            if name not in self.named:
                node.label = re.sub(r"^cluster[_\-\s]*", "", name, flags=re.I) or name
            cluster = name
        inner = Scope(dict(scope.node), dict(scope.edge), cluster, cluster != scope.cluster)
        return self.body(inner, depth + 1)

    def attribute_lists(self) -> dict[str, Token]:
        attributes: dict[str, Token] = {}
        while self.accept("["):
            while not self.accept("]"):
                if self.peek() is None:
                    raise ExtractError(f"line {self.line()}: missing ']'")
                key = self.take_id()
                value = self.take_id() if self.accept("=") else Token("id", "true", key.line)
                attributes[key.value.casefold()] = value
                self.accept(",", ";")
        return attributes

    # attributes

    def count_discarded(self, attributes: dict[str, Token], content: set[str]) -> None:
        keys = set(attributes)
        if keys & LINK_ATTRIBUTES:
            self.diagram.discarded["click_handlers"] += 1
        if keys - content - LINK_ATTRIBUTES:
            self.diagram.discarded["style_directives"] += 1

    def graph_attributes(self, attributes: dict[str, Token], scope: Scope) -> None:
        for key, token in attributes.items():
            if key == "label":
                self.graph_label(token, scope)
            elif key == "rankdir" and scope.cluster is None:
                self.diagram.direction = DIRECTIONS.get(token.value.upper(), "TD")
            elif key in LINK_ATTRIBUTES:
                self.diagram.discarded["click_handlers"] += 1
            else:
                self.diagram.discarded["style_directives"] += 1

    def graph_label(self, token: Token, scope: Scope) -> None:
        """It titles the graph or names a cluster; in a plain subgraph it is styling."""
        text = _label(token, {"G": self.diagram.name})
        if scope.cluster is None:
            if text:
                self.diagram.meta["title"] = text
        elif not scope.owns_cluster:
            self.diagram.discarded["style_directives"] += 1
        elif text:
            self.diagram.node_map[scope.cluster].label = text
            self.named.add(scope.cluster)

    def apply_node(self, node: TextNode, attributes: dict[str, Token],
                   count: bool = True) -> None:
        if count:
            self.count_discarded(attributes, NODE_CONTENT)
        shape = attributes["shape"].value.casefold() if "shape" in attributes else None
        if shape is not None and not node.container:
            node.shape = SHAPES.get(shape, "rect")
        if "style" in attributes and "invis" in attributes["style"].value.casefold():
            self.invisible_nodes.add(node.id)
            node.shape = "invisible"
        names = {"N": node.id, "G": self.diagram.name}
        if "label" in attributes and not node.container:
            label = attributes["label"]
            if shape in ("record", "mrecord") and label.kind != "html":
                if cells := _record_fields(label.value.replace("\\N", node.id)):
                    node.label, *node.fields = map(_bounded, cells)
            else:
                node.label = _label(label, names)
            self.named.add(node.id)
        if "xlabel" in attributes:
            text = _label(attributes["xlabel"], names)
            if text and f"xlabel: {text}" not in node.fields:
                node.fields.append(f"xlabel: {text}")

    # edges

    def edge_chain(self, first: set[str], scope: Scope, depth: int) -> set[str]:
        groups = [first]
        while self.at_edge():
            operator = self.take()
            if operator.value != ("->" if self.directed else "--"):
                graph = "a digraph" if self.directed else "an undirected graph"
                raise ExtractError(
                    f"line {operator.line}: '{operator.value}' edge in {graph}")
            if self.at_keyword("subgraph") or self.at("{"):
                groups.append(self.subgraph(scope, depth))
            else:
                node_id = self.node_reference()
                self.mention(node_id, scope)
                groups.append({node_id})
        attributes = {**scope.edge, **self.attribute_lists()}
        self.count_discarded(attributes, EDGE_CONTENT)
        order = {node.id: index for index, node in enumerate(self.diagram.nodes)}
        for sources, targets in zip(groups, groups[1:]):
            targets = sorted(targets, key=order.__getitem__)
            for source in sorted(sources, key=order.__getitem__):
                for target in targets:
                    self.connect(source, target, attributes)
        return set().union(*groups)

    def connect(self, source: str, target: str, attributes: dict[str, Token]) -> None:
        def value(key: str, default: str) -> str:
            return attributes[key].value.casefold() if key in attributes else default

        styles = value("style", "")
        if "invis" in styles:
            self.diagram.discarded["layout_edges"] += 1
            return
        if self.diagram.strict:
            pair = (source, target) if self.directed else tuple(sorted((source, target)))
            if pair in self.seen_edges:
                return
            self.seen_edges.add(pair)
        joint = "->" if self.directed else "--"
        names = {"T": source, "H": target, "G": self.diagram.name,
                 "E": f"{source}{joint}{target}"}
        text = {key: _label(attributes[key], names)
                for key in ("label", "xlabel", "taillabel", "headlabel") if key in attributes}
        ends = [f"{end} '{text[end + 'label']}'" for end in ("tail", "head")
                if text.get(end + "label")]
        if ends and len(self.diagram.notes) < MAX_END_NOTES:
            self.diagram.notes.append(f"edge {source} → {target} ends: {', '.join(ends)}")
        direction = value("dir", "forward" if self.directed else "none")
        head = value("arrowhead", "normal")
        if direction == "back":
            source, target, head = target, source, value("arrowtail", "normal")
        arrowhead = ARROWHEADS.get(re.sub(r"^[lr]", "", head), "arrow")
        self.diagram.add_edge(
            source, target,
            label=text.get("label") or text.get("xlabel") or "",
            style=next((EDGE_STYLES[part] for part in re.split(r"[\s,]+", styles)
                        if part in EDGE_STYLES), "solid"),
            arrowhead="none" if direction == "none" else arrowhead,
            bidirectional=direction == "both",
            undirected=direction == "none",
        )


# --- files -------------------------------------------------------------------


def split_blocks(tokens: list[Token], start_index: int = 0) -> list[SourceBlock]:
    """Cut the token stream into graphs by matching each one's braces."""
    blocks: list[SourceBlock] = []
    position, total = 0, len(tokens)

    def word(at: int) -> str:
        return tokens[at].value.casefold() if at < total and tokens[at].kind == "id" else ""

    while position < total:
        start, first = position, tokens[position]
        strict = word(position) == "strict"
        position += strict
        kind = word(position)
        if kind not in ("graph", "digraph"):
            line = tokens[position].line if position < total else first.line
            raise ExtractError(f"line {line}: expected 'graph' or 'digraph'")
        position += 1
        name = ""
        if position < total and tokens[position].kind in ID_KINDS:
            token = tokens[position]
            name = _flatten_html(token.value) if token.kind == "html" else token.value
            position += 1
        if not (position < total and tokens[position][:2] == ("punct", "{")):
            raise ExtractError(f"line {first.line}: expected '{{' after the graph header")
        depth = 0
        for position in range(position, total):
            token = tokens[position]
            if token.kind != "punct" or token.value not in "{}":
                continue
            depth += 1 if token.value == "{" else -1
            if depth > MAX_NESTING + 1:
                raise ExtractError(
                    f"line {token.line}: subgraphs nested deeper than {MAX_NESTING}")
            if depth == 0:
                break
        else:
            raise ExtractError(f"line {first.line}: graph is missing its closing '}}'")
        position += 1
        blocks.append(SourceBlock(start_index + len(blocks), tokens[start:position],
                                  first.line, kind, name, strict))
    return blocks


def _markdown_blocks(text: str) -> list[SourceBlock]:
    blocks: list[SourceBlock] = []
    lines = iter(enumerate(text.splitlines(), 1))
    for number, line in lines:
        fence = FENCE.match(line)
        if not fence:
            continue
        marker, language = fence.group(1), fence.group(2).casefold()
        body: list[str] = []
        for _, inner in lines:  # consumes the closing fence too
            if inner.strip().startswith(marker):
                break
            body.append(inner)
        if language in FENCE_LANGUAGES:
            blocks += split_blocks(tokenize("\n".join(body), number + 1), len(blocks))
    return blocks


def load_blocks(path: Path) -> list[SourceBlock]:
    text = read_text(path, MAX_SOURCE_BYTES, lambda error: error.strerror or "cannot read")
    if path.suffix.casefold() in MARKDOWN_SUFFIXES:
        blocks = _markdown_blocks(text)
    else:
        blocks = split_blocks(tokenize(text))
    if not blocks:
        raise ExtractError("no DOT graph found (expected 'graph' or 'digraph', "
                           "or a ```dot fence in Markdown)")
    return blocks


def parse_block(block: SourceBlock) -> Diagram:
    diagram = Diagram(block.index, block.kind, block.source_line,
                      name=block.name, strict=block.strict)
    if block.name:
        diagram.meta["graph id"] = _bounded(block.name)
    parser = Parser(diagram, block.tokens)
    parser.parse()
    dropped = diagram.discarded
    for count, note in (
        (len(parser.invisible_nodes), "invisible node(s) (style=invis) are layout spacers; "
                                      "drop them unless an edge needs them"),
        (dropped["layout_edges"], "invisible edge(s) dropped as layout-only"),
        (dropped["ports"], "port reference(s) collapsed to their node"),
    ):
        if count:
            diagram.notes.append(f"{count} {note}")
    count_links(diagram.node_map, diagram.edges)
    return diagram


# --- analysis and output -----------------------------------------------------


def _type_candidates(diagram: Diagram, shapes: dict[str, int], groups: int) -> list[str]:
    records = shapes.get("record", 0)
    if records and records * 2 >= len(diagram.nodes) - shapes.get("container", 0):
        uml = (any(edge.arrowhead == "inheritance" for edge in diagram.edges)
               or any("(" in item for node in diagram.nodes for item in node.fields))
        both = ["UML class", "ER / data model"]
        return both if uml else both[::-1]
    if diagram.kind == "graph":
        return ["architecture", "dependency graph"]
    hints = ["flowchart"] if shapes.get("rhombus") else []
    hints += ["architecture"] if groups else []
    return list(dict.fromkeys([*hints, "dependency graph", "flowchart", "architecture"]))


def analyze(diagram: Diagram) -> dict[str, Any]:
    facts = graph_facts(diagram.nodes, diagram.edges)
    leaves = facts["leaves"]
    drawable = sum(node.shape != "invisible" for node in leaves)
    # Only a digraph says which way things flow.
    flowing = leaves if diagram.kind == "digraph" else []
    candidates = _type_candidates(diagram, facts["shapes"], facts["containers"])
    node_budget, edge_budget = (9, 14) if candidates[0] == "dependency graph" else (9, 12)
    return {
        "nodes_total": len(diagram.nodes),
        "nodes_drawable": drawable,
        "containers": facts["containers"],
        "leaves": len(leaves),
        "edges_total": len(diagram.edges),
        "edges_labeled": facts["edges_labeled"],
        "edges_dangling": 0,
        "max_depth": facts["max_depth"],
        "shapes": facts["shape_order"],
        "has_cycle": loops((edge.source, edge.target) for edge in diagram.edges
                           if not edge.undirected),
        "hubs": facts["hubs"],
        "entry_points": [text_name(n) for n in flowing if n.out_degree and not n.in_degree][:6],
        "terminals": [text_name(n) for n in flowing if n.in_degree and not n.out_degree][:6],
        "orphans": [text_name(n) for n in leaves
                    if not link_count(n) and n.shape != "invisible"][:6],
        "type_candidates": candidates,
        "collapsible_groups": facts["collapsible_groups"],
        "node_budget": node_budget,
        "edge_budget": edge_budget,
        "over_node_budget": drawable > node_budget,
        "over_edge_budget": len(diagram.edges) > edge_budget,
    }


def _summary(diagram: Diagram) -> list[str]:
    info = analyze(diagram)
    out = [
        "",
        f"## Diagram {diagram.index} — {diagram.kind}" + (" (strict)" if diagram.strict else ""),
        "",
        "- source layout: discarded (positions, sizes, ranks ignored); "
        f"direction: {diagram.direction}",
        *count_lines(info),
    ]
    if diagram.meta:
        out.append("- meta: " + "; ".join(f"{k}: {cell(v)}" for k, v in diagram.meta.items()))
    styles, links = (diagram.discarded[key] for key in ("style_directives", "click_handlers"))
    if styles or links:
        out.append(f"- discarded: {styles} style/layout attribute list(s), "
                   f"{links} link/tooltip attribute list(s)")
    if diagram.notes:
        out.append(f"- notes: {listed(diagram.notes[:8], '; ')}")
    return out + finding_lines(info)


def digest(path: Path, blocks: list[SourceBlock], selected: list[Diagram], max_rows: int) -> str:
    out = [f"# DOT IR — {path.name}", "", block_list(blocks, selected, parse_block)]
    for diagram in selected:
        out += _summary(diagram)
        out += graph_tables(diagram.nodes, diagram.edges, max_rows, parent=cell)
    out.append("")
    return "\n".join(out)


def _record(diagram: Diagram) -> dict[str, Any]:
    head = ("index", "kind", "strict", "source_line", "direction")
    body = ("meta", "discarded", "unsupported_lines")
    return {
        **{key: getattr(diagram, key) for key in head},
        "analysis": analyze(diagram),
        **{key: getattr(diagram, key) for key in body},
        "fragments": [],
        "notes": diagram.notes,
        "nodes": [asdict(node) for node in diagram.nodes],
        "edges": [asdict(edge) for edge in diagram.edges],
    }


def to_json(path: Path, blocks: list[SourceBlock], selected: list[Diagram]) -> str:
    return graph_json(path, len(blocks), [_record(diagram) for diagram in selected])


def main(argv: list[str] | None = None) -> int:
    try:
        run_text_import(
            argv,
            description=__doc__.split("\n")[0],
            file_help=".dot or .gv file, or Markdown with dot/graphviz fences",
            load=load_blocks, parse=parse_block, digest=digest, to_json=to_json,
            reason=lambda error: error.strerror or "write failed")
    except (ExtractError, RecursionError) as error:
        reason = "input nests too deeply" if isinstance(error, RecursionError) else error
        print(f"dot_extract: {reason}", file=sys.stderr)
        raise SystemExit(2) from None
    return 0


if __name__ == "__main__":
    configure_stdout_utf8()
    raise SystemExit(main())
