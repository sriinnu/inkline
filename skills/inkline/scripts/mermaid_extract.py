#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from Mermaid text.

The source is a stranger's file. Text is parsed within fixed limits and nothing
in it is rendered, fetched or run: click targets and styling are counted and
dropped, and labels stay inert text. Statements that the newer grammars do not
model are listed by line number.

Usage:
    python mermaid_extract.py <file> [--diagram N|all] [--json]
                              [--max-rows N] [--out PATH]

Input is .mmd, .mermaid, or Markdown with fenced ``mermaid`` blocks.
Exit codes: 0 success, 2 unreadable, unsupported, malformed, or over limits.
"""

from __future__ import annotations

import csv
import html
import html.entities
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterator, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))

from board_ir import (BoardError as ExtractError, TextEdge as Edge, TextNode as Node,  # noqa: E402
                      block_list, cell, configure_stdout_utf8, count_lines, count_links,
                      escape_markdown, finding_lines, graph_facts, graph_json, graph_tables,
                      link_count, listed, loops, read_text, run_text_import, text_name)

MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_NODES = 2000
MAX_EDGES = 5000
# Real statements run to a few hundred characters. The cap bounds the work of
# rescanning one while its quotes or brackets are still open.
MAX_STATEMENT_CHARS = 4096
FRONTMATTER_MAX_LINES = 40
SUPPORTED_KINDS = (
    "flowchart, sequenceDiagram, stateDiagram(-v2), erDiagram, gantt, "
    "classDiagram, quadrantChart, timeline, journey, kanban, sankey, treemap, "
    "radar-beta, xychart, mindmap, C4*, architecture-beta, pie, gitGraph"
)
UNSUPPORTED_KINDS = {"requirementdiagram", "block", "block-beta", "packet", "packet-beta", "zenuml"}
MARKDOWN_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
MERMAID_SUFFIXES = {".mmd", ".mermaid"}

Lines = list[tuple[int, str]]


def _fail(message: str) -> NoReturn:
    raise ExtractError(message)


# --- model -------------------------------------------------------------------


@dataclass
class Diagram:
    index: int
    kind: str
    source_line: int
    direction: str = "TD"
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    fragments: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    unsupported_lines: list[int] = field(default_factory=list)
    discarded: dict[str, int] = field(default_factory=lambda: dict.fromkeys(
        ("style_directives", "click_handlers", "unsupported_statements"), 0))
    node_map: dict[str, Node] = field(default_factory=dict)
    # State ids whose label is still to be built from their `id : text` lines.
    described: set[str] = field(default_factory=set)

    def add_node(self, node_id: str, label: str = "", shape: str = "rect",
                 parent: str | None = None, container: bool = False) -> Node:
        """Declare a node, or refine one already seen: a later mention may name,
        shape or place it, never blank it."""
        node = self.node_map.get(node_id)
        if node is None:
            if len(self.nodes) >= MAX_NODES:
                _fail(f"node limit exceeded (max {MAX_NODES})")
            node = Node(node_id, label or node_id, shape, container=container)
            self.nodes.append(node)
            self.node_map[node_id] = node
            if parent is not None:
                self._place(node, parent)
            return node
        if label and label != node_id:
            node.label = label
            self.described.discard(node_id)
        if shape != "rect" or not node.shape:
            node.shape = shape
        if parent is not None and node.parent is None:
            self._place(node, parent)
        node.container = node.container or container
        return node

    def _place(self, node: Node, parent: str) -> None:
        node.parent = parent
        holder = self.node_map.get(parent)
        node.depth = holder.depth + 1 if holder else 1
        if holder and node.id not in holder.children:
            holder.children.append(node.id)
            holder.container = True

    def add_edge(self, source: str, target: str, label: str = "", style: str = "solid",
                 arrowhead: str = "arrow", bidirectional: bool = False,
                 undirected: bool = False) -> Edge:
        if len(self.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        order = len(self.edges) + 1
        edge = Edge(f"e{order}", source, target, label, style, arrowhead,
                    bidirectional, undirected, order)
        self.edges.append(edge)
        return edge


# --- source ------------------------------------------------------------------


@dataclass
class SourceBlock:
    index: int
    text: str
    source_line: int


def _fenced_blocks(name: str, source: str) -> list[SourceBlock]:
    blocks: list[SourceBlock] = []
    closer: re.Pattern[str] | None = None
    body: list[str] = []
    first = 0
    for number, line in enumerate(source.splitlines(), 1):
        if closer is None:
            opened = re.match(r"^\s*(`{3,}|~{3,})\s*mermaid\s*$", line, re.I)
            if opened:
                fence = opened.group(1)
                closer = re.compile(rf"^\s*{fence[0]}{{{len(fence)},}}\s*$")
                body, first = [], number + 1
        elif closer.match(line):
            blocks.append(SourceBlock(len(blocks), "\n".join(body), first))
            closer = None
        else:
            body.append(line)
    if closer is not None:
        _fail(f"{name}: unterminated mermaid fence starting at line {first - 1}")
    if not blocks:
        _fail(f"{name}: no fenced mermaid block found")
    return blocks


def load_blocks(path: Path) -> list[SourceBlock]:
    suffix = path.suffix.casefold()
    if suffix not in MERMAID_SUFFIXES | MARKDOWN_SUFFIXES:
        _fail(f"{path.name}: not a Mermaid file")
    source = read_text(path, MAX_SOURCE_BYTES, str)
    if suffix in MERMAID_SUFFIXES:
        return [SourceBlock(0, source, 1)]
    return _fenced_blocks(path.name, source)


def _frontmatter_length(lines: list[str]) -> int:
    """How many leading lines a closed `---` frontmatter block takes."""
    start = next((i for i, line in enumerate(lines) if line.strip()), None)
    if start is None or lines[start].strip() != "---":
        return 0
    for end in range(start + 1, min(len(lines), start + FRONTMATTER_MAX_LINES + 1)):
        if lines[end].strip() == "---":
            return end + 1
    return 0


def _visible_lines(block: SourceBlock) -> Lines:
    """The block's lines with frontmatter, directives and comments blanked, so
    that line numbers survive."""
    lines = block.text.splitlines()
    config = _frontmatter_length(lines)
    in_directive = False
    visible: Lines = []
    for offset, raw in enumerate(lines):
        text = raw.strip()
        if offset < config:
            kept = ""
        elif in_directive:
            in_directive, kept = "}%%" not in text, ""
        elif text.startswith("%%"):
            in_directive = text.startswith("%%{") and "}%%" not in text
            kept = ""
        else:
            kept = raw.rstrip()
        visible.append((block.source_line + offset, kept))
    return visible


# --- quoting and nesting -----------------------------------------------------

ENTITY = re.compile(r"(?<!&)#(\d{1,7}|x[0-9A-Fa-f]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")
OPENER_OF = {"]": "[", ")": "(", "}": "{"}


def _entity(match: re.Match[str]) -> str:
    """Mermaid writes entities as `#59;`, `#x3B;` and `#quot;`."""
    code = match.group(1)
    if code[0].isdigit() or re.fullmatch(r"x[0-9A-Fa-f]+", code):
        return f"&#{code};"
    return f"&{code};" if f"{code};" in html.entities.html5 else match.group(0)


def _wrapped(text: str, marks: str) -> bool:
    return len(text) >= 2 and text[0] == text[-1] and text[0] in marks


def clean_label(value: str) -> str:
    """Flatten Mermaid label markup without interpreting it."""
    text = value.strip()
    markdown = _wrapped(text, "`")
    if _wrapped(text, "\"'`"):
        text = text[1:-1]
    if _wrapped(text, "`"):
        markdown, text = True, text[1:-1]
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(ENTITY.sub(_entity, text))
    if markdown:
        # Elsewhere `*x*` and `snake_case` are literal text.
        for emphasis in (r"\*\*(.*?)\*\*", r"__(.*?)__", r"(?<!\w)[*_](.*?)[*_](?!\w)"):
            text = re.sub(emphasis, r"\1", text)
    text = text.replace('\\"', '"').replace("\\'", "'")
    return "\n".join(part.strip() for part in text.splitlines()).strip()


def _scan(text: str) -> tuple[str, bool]:
    """Return `text` with quoted and bracketed spans blanked, position for
    position, and whether every quote and bracket was closed."""
    shown = list(text)
    brackets: list[str] = []
    quote = ""
    escaped = False
    for index, char in enumerate(text):
        hide = True
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
        elif char in "\"'`":
            quote = char
        elif char in "[({":
            brackets.append(char)
        elif char in "])}":
            if brackets and brackets[-1] == OPENER_OF[char]:
                brackets.pop()
        else:
            hide = bool(brackets)
        if hide:
            shown[index] = " "
    return "".join(shown), not (quote or brackets)


def _split_at(text: str, mask: str, delimiter: str) -> list[str]:
    cuts = [-1, *(i for i, char in enumerate(mask) if char == delimiter), len(text)]
    return [text[start + 1:end] for start, end in zip(cuts, cuts[1:])]


def _split_top_level(text: str, delimiter: str) -> list[str]:
    return _split_at(text, _scan(text)[0], delimiter)


def _statement_too_long(line_number: int) -> NoReturn:
    _fail(f"statement at line {line_number} exceeds the {MAX_STATEMENT_CHARS}-character limit")


def _logical_statements(lines: Lines) -> Lines:
    """Split on top-level semicolons, joining lines while a quote or bracket is
    open. Only the open statement is carried over, and it is capped first."""
    statements: Lines = []
    held = ""
    start = 0
    for number, raw in lines:
        if held:
            held = f"{held}\n{raw}"
        elif raw.strip():
            held, start = raw, number
        else:
            continue
        mask, complete = _scan(held)
        pieces = _split_at(held, mask, ";")
        held = "" if complete else pieces.pop()
        for piece in pieces:
            if len(piece) > MAX_STATEMENT_CHARS:
                _statement_too_long(start)
            statements.append((start, piece))
        if len(held) > MAX_STATEMENT_CHARS:
            _statement_too_long(start)
    if held:
        _fail(f"unterminated statement at line {start}")
    return statements


def _bounded_statements(lines: Lines, header: int) -> Lines:
    """Every statement is capped before any of them is parsed."""
    statements = list(_body(lines, header))
    for number, text in statements:
        if len(text) > MAX_STATEMENT_CHARS:
            _statement_too_long(number)
    return statements


def _body(lines: Lines, header: int) -> Iterator[tuple[int, str]]:
    """The non-blank lines after the header, for the line-per-statement grammars."""
    return ((number, raw.strip()) for number, raw in lines[header + 1:] if raw.strip())


# --- node expressions --------------------------------------------------------

# (opening, closing, family); the first match wins, so longer marks come first.
SHAPES = tuple(tuple(row.split()) for row in (
    "((( ))) circle", "(( )) circle", "([ ]) stadium", "{{ }} hexagon", "[( )] cylinder",
    "[[ ]] subroutine", "[/ /] parallelogram", "[\\ \\] parallelogram", "[/ \\] trapezoid",
    "[\\ /] trapezoid", "[ ] rect", "( ) round", "{ } rhombus", "> ] asymmetric",
))
# Names accepted by `@{ shape: ... }`, grouped by the family they are drawn as.
SHAPE_NAMES = {
    "rect": "rect rectangle proc process",
    "round": "rounded event",
    "stadium": "stadium pill terminal",
    "circle": "circle circ sm-circ small-circle start dbl-circ double-circle fr-circ framed-circle stop",
    "cylinder": "cyl cylinder database db h-cyl horizontal-cylinder lin-cyl lined-cylinder",
    "rhombus": "diam decision diamond question",
    "hexagon": "hex hexagon prepare",
    "subroutine": "fr-rect framed-rectangle subproc subprocess subroutine",
    "parallelogram": "lean-r lean-l in-out lean-right lean-left out-in",
    "trapezoid": "trap-t trap-b trapezoid inv-trapezoid manual priority",
}
FAMILY_OF = {name: family for family, names in SHAPE_NAMES.items() for name in names.split()}


def classify_shape(expression: str) -> str:
    """Return the shape family of a node suffix such as `[("store")]`."""
    return next((shape for opening, closing, shape in SHAPES
                 if expression.startswith(opening) and expression.endswith(closing)), "rect")


def _strip_class_suffix(text: str) -> str:
    """Drop a `:::class` attachment; source styling is not carried over."""
    start = _scan(text)[0].find(":::")
    if start == -1:
        return text
    end = start + 3
    while end < len(text) and (text[end].isalnum() or text[end] in "_-"):
        end += 1
    return (text[:start] + text[end:]).strip()


def _attribute_block(text: str) -> tuple[str, str] | None:
    """(label, shape) from `@{ ... }`. Image URLs, icon names and renderer
    settings stay behind."""
    if not (text.startswith("@{") and text.endswith("}")):
        return None
    given: dict[str, str] = {}
    for attribute in _split_top_level(text[2:-1], ","):
        key, colon, value = attribute.partition(":")
        key = key.strip().casefold()
        if colon and re.fullmatch(r"[a-z][a-z0-9_-]*", key):
            given[key] = clean_label(value)
    name = given.get("shape", "").casefold()
    name = name or ("image" if "img" in given else "icon" if "icon" in given else "rect")
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        name = "rect"
    return given.get("label", ""), FAMILY_OF.get(name, name)


def _parse_node_expression(expression: str) -> tuple[str, str, str] | None:
    """(id, label, shape) of `id`, `id[label]` or `id@{...}`; None if it is neither."""
    text = _strip_class_suffix(expression.strip().rstrip(";").strip())
    found = re.match(r"[\w.:-]+", text)
    if found is None:
        return None
    node_id, rest = found.group(0), text[found.end():].strip()
    if not rest:
        return node_id, node_id, "rect"
    attributes = _attribute_block(rest)
    if attributes is not None:
        return node_id, attributes[0] or node_id, attributes[1]
    for opening, closing, _ in SHAPES:
        if rest.startswith(opening) and rest.endswith(closing):
            label = rest[len(opening):len(rest) - len(closing)]
            return node_id, clean_label(label), classify_shape(rest)
    return None


# --- flowchart links ---------------------------------------------------------


@dataclass
class _Link:
    start: int
    end: int
    label: str
    style: str
    arrowhead: str
    bidirectional: bool
    undirected: bool


def _link(start: int, end: int, label: str, token: str) -> _Link:
    """Read stroke and arrowheads off the operator characters."""
    ends = ("x", "o")
    return _Link(
        start, end, label,
        style="dashed" if "." in token else "thick" if "=" in token else "solid",
        arrowhead="cross" if token.endswith("x") else "circle" if token.endswith("o") else "arrow",
        bidirectional=(token.startswith("<") and token.endswith(">"))
        or (token.startswith(ends) and token.endswith(ends)),
        undirected=">" not in token and not token.endswith(ends),
    )


SOLID_CLOSE = r"-{2,}>|--[xo]|=+>|={2,}|-{3,}"
DOTTED_CLOSE = r"\.-+[>xo]|\.-+"


def _with_text(stroke: str, short: str, compact: str, closing: str) -> re.Pattern[str]:
    """A link carrying text between its two halves, as `-- text -->` or `--text-->`.
    The spaced form takes one blank each side, so the boundaries are unambiguous."""
    return re.compile(
        rf"(?P<opening><{short}|(?<![\w.:-])[xo]{stroke}|{stroke})"
        rf"(?:\s.+?\s|(?![-=.\s]){compact}+?)"
        rf"(?P<closing>{closing})"
    )


# A compact solid label holds no blanks, so `A --o B --> C` stays two links. A
# dotted one may: its closing `.` cannot be produced by a dash or equals run.
TEXT_LINKS = (
    _with_text(r"(?:--|==)", r"(?:--|==)", r"[^\s|<>]", SOLID_CLOSE),
    _with_text(r"-\.", r"-\.", r"[^\n|<>]", DOTTED_CLOSE),
)
LINK_JUST_BEFORE = re.compile(rf"(?:{DOTTED_CLOSE}|{SOLID_CLOSE})(?:\|[^|\n]*\|)?\s*$")
BARE_LINK = re.compile(
    r"[xo][-=.]+[xo]|<[-=.]+>|-+\.-+>|=+>|-+(?:>|x|o)|-+\.-+|={3,}|-{3,}"
)


def _links(text: str, mask: str) -> list[_Link]:
    links: list[_Link] = []
    for pattern in TEXT_LINKS:
        for match in pattern.finditer(mask):
            start, opening = match.start(), match.group("opening")
            before = mask[:start]
            if opening[0] in "xo" and (not before.strip() or LINK_JUST_BEFORE.search(before)):
                # That x or o is the node before the link, not a left marker.
                start, opening = start + 1, opening[1:]
            # Read the label from the source: the mask has blanked quoted text.
            label = clean_label(text[match.end("opening"):match.start("closing")])
            links.append(_link(start, match.end(), label, opening + match.group("closing")))
    for match in BARE_LINK.finditer(mask):
        if any(link.start <= match.start() < link.end for link in links):
            continue
        end, label = match.end(), ""
        if text[end:end + 1] == "|":
            close = text.find("|", end + 1)
            if close != -1:
                end, label = close + 1, clean_label(text[end + 1:close])
        links.append(_link(match.start(), end, label, match.group()))
    return sorted(links, key=lambda link: link.start)


# --- flowchart, sequence, state, ER ------------------------------------------

STYLE_PREFIXES = ("style ", "classdef ", "class ", "linkstyle ")


def _discard_nonsemantic(diagram: Diagram, text: str) -> bool:
    lowered = text.casefold()
    if lowered.startswith(STYLE_PREFIXES):
        diagram.discarded["style_directives"] += 1
    elif lowered.startswith("click "):
        diagram.discarded["click_handlers"] += 1
    else:
        return False
    return True


def _declare_group(diagram: Diagram, text: str, parent: str | None) -> list[str] | None:
    """Declare the `a & b` nodes at one end of a link."""
    ids: list[str] = []
    for part in _split_top_level(text.strip(), "&"):
        parsed = _parse_node_expression(part)
        if parsed is None:
            return None
        diagram.add_node(*parsed, parent)
        ids.append(parsed[0])
    return ids


def _subgraph(diagram: Diagram, spec: str, parent: str | None) -> str:
    parsed = _parse_node_expression(spec)
    if parsed is None:
        count = sum(node.container for node in diagram.nodes) + 1
        parsed = f"subgraph-{count}", clean_label(spec), ""
    diagram.add_node(parsed[0], parsed[1], "container", parent, container=True)
    return parsed[0]


def _parse_flowchart(diagram: Diagram, lines: Lines, header: int) -> None:
    open_groups: list[str] = []
    for number, raw in _logical_statements(lines[header + 1:]):
        text = raw.strip()
        if not text or _discard_nonsemantic(diagram, text):
            continue
        lowered = text.casefold()
        parent = open_groups[-1] if open_groups else None
        if lowered.startswith("direction "):
            direction = text.split(maxsplit=1)[1].upper()
            if parent is None and direction in {"TD", "TB", "LR", "RL", "BT"}:
                diagram.direction = direction
        elif lowered.startswith("subgraph "):
            open_groups.append(_subgraph(diagram, text.split(maxsplit=1)[1].strip(), parent))
        elif lowered == "end":
            del open_groups[-1:]
        else:
            _statement(diagram, text, parent, number)


def _statement(diagram: Diagram, text: str, parent: str | None, number: int) -> None:
    """One flowchart statement: a chain of links, or a lone node."""
    mask = _scan(text)[0]
    links = _links(text, mask)
    if not links:
        if re.search(r"(?:--|==|-.).*?(?:>|x|o|-)", mask):
            _fail(f"malformed edge at line {number}")
        parsed = _parse_node_expression(text)
        if parsed is not None:
            diagram.add_node(*parsed, parent)
        return
    starts = [0, *(link.end for link in links)]
    ends = [*(link.start for link in links), len(text)]
    groups = [_declare_group(diagram, text[a:b], parent) for a, b in zip(starts, ends)]
    if None in groups:
        _fail(f"malformed edge at line {number}")
    for link, sources, targets in zip(links, groups, groups[1:]):
        for source in sources:
            for target in targets:
                diagram.add_edge(source, target, link.label, link.style, link.arrowhead,
                                 link.bidirectional, link.undirected)


PARTICIPANT = re.compile(
    r"""^(?:create\s+)?(?P<role>participant|actor)\s+
        (?: "(?P<double>[^"]+)" | '(?P<single>[^']+)' | (?P<bare>[\w.:-]+) )
        (?:\s+as\s+(?P<alias>.+))?$""",
    re.I | re.X,
)
# An end may be a quoted participant's several words; matching it lazily keeps
# `A-->>B` from swallowing the dashes.
_PARTY = r"([\w.:-]+?(?: [\w.:-]+)*?)"
MESSAGE = re.compile(
    rf"^{_PARTY}(?:\(\))?\s*(<<--?>>|--?>>|--?>|--?\)|--?x)"
    rf"\s*[+-]?\s*(?:\(\))?{_PARTY}\s*:\s*(.*)$"
)


def _participant(diagram: Diagram, found: re.Match[str]) -> None:
    quoted = found["double"] or found["single"]
    # `"Display name" as A` is addressed as A; `A as Display name` likewise.
    node_id = (found["alias"] or quoted) if quoted else found["bare"]
    label = quoted or found["alias"] or found["bare"]
    shape = "actor" if found["role"].casefold() == "actor" else "lifeline"
    diagram.add_node(node_id, clean_label(label), shape)


def _message(diagram: Diagram, found: re.Match[str]) -> None:
    source, arrow, target, label = found.groups()
    for end in (source, target):
        if end not in diagram.node_map:
            diagram.add_node(end, end, "lifeline")
    if arrow.endswith("x"):
        head = "cross"
    elif arrow.endswith(")"):
        head = "async"
    else:
        head = "arrow" if arrow.endswith(">>") else "none"
    dashed = arrow.startswith(("--", "<<--"))
    diagram.add_edge(source, target, clean_label(label), "dashed" if dashed else "solid", head,
                     bidirectional=arrow.startswith("<<"), undirected=head == "none")


def _parse_sequence(diagram: Diagram, lines: Lines, header: int) -> None:
    frames: list[dict[str, Any]] = []
    for number, text in _body(lines, header):
        if _discard_nonsemantic(diagram, text):
            continue
        lowered = text.casefold()
        if found := PARTICIPANT.match(text):
            _participant(diagram, found)
        elif found := re.match(r"^(alt|opt|loop|par|critical|break)\b\s*(.*)$", text, re.I):
            frame = {"kind": found[1].casefold(), "label": clean_label(found[2]),
                     "line": number, "depth": len(frames), "regions": []}
            diagram.fragments.append(frame)
            frames.append(frame)
        elif frames and (found := re.match(r"^(else|and|option)\b\s*(.*)$", text, re.I)):
            frames[-1]["regions"].append(clean_label(found[2]))
        elif lowered == "end":
            del frames[-1:]
        elif lowered.startswith(("activate ", "deactivate ", "+", "-")):
            continue
        elif lowered.startswith("note "):
            _, colon, note = text.partition(":")
            diagram.notes.append(clean_label(note if colon else text[5:]))
        elif found := MESSAGE.match(text):
            _message(diagram, found)
        elif re.search(r"<<--?>>|--?>>|--?>|--?\)|--?x", text):
            _fail(f"malformed edge at line {number}")


DIRECTION = re.compile(r"^direction\s+(TD|TB|LR|RL|BT)$", re.I)


def _state_end(diagram: Diagram, token: str, role: str, parent: str | None) -> str | None:
    value = _strip_class_suffix(token.strip())
    if value == "[*]":
        # Every `[*]` is its own start or end marker.
        count = sum(node.id.startswith(f"__{role}") for node in diagram.nodes)
        node_id = f"__{role}_{count + 1}"
        diagram.add_node(node_id, f"[{role}]", role, parent)
        return node_id
    parsed = _parse_node_expression(value)
    if parsed is None:
        return None
    node_id, label, shape = parsed
    diagram.add_node(node_id, label, "state" if shape == "rect" else shape, parent)
    return node_id


def _transition(diagram: Diagram, text: str, parent: str | None, number: int) -> None:
    left, right = text.split("-->", 1)
    label = ""
    if colon := re.search(r"(?<!:):(?!:)", right):
        right, label = right[:colon.start()], right[colon.end():]
    source = _state_end(diagram, left, "start", parent)
    target = _state_end(diagram, right, "end", parent)
    if source is None or target is None:
        _fail(f"malformed edge at line {number}")
    diagram.add_edge(source, target, clean_label(label))


def _parse_state(diagram: Diagram, lines: Lines, header: int) -> None:
    open_states: list[str] = []
    # Collected `id : text` lines, joined once at the end rather than per line.
    told: dict[str, list[str]] = {}
    for number, text in _body(lines, header):
        if _discard_nonsemantic(diagram, text):
            continue
        parent = open_states[-1] if open_states else None
        if text == "}":
            del open_states[-1:]
        elif parent is None and (found := DIRECTION.match(text)):
            diagram.direction = found[1].upper()
        elif found := re.match(r"^state\s+([\w.:-]+)\s*\{$", text, re.I):
            diagram.add_node(found[1], found[1], "container", parent, container=True)
            open_states.append(found[1])
        elif found := re.match(r'^state\s+"(.*?)"\s+as\s+([\w.:-]+)\s*(\{)?$', text, re.I):
            label, node_id, brace = found.groups()
            diagram.add_node(node_id, clean_label(label), "container" if brace else "state",
                             parent, container=bool(brace))
            # A renaming alias drops earlier descriptions; later ones build on it.
            if node_id not in diagram.described:
                told.pop(node_id, None)
            if brace:
                open_states.append(node_id)
        elif found := re.match(r"^state\s+([\w.:-]+)\s+<<(fork|join|choice)>>$", text, re.I):
            diagram.add_node(found[1], found[1], found[2].casefold(), parent)
        elif "-->" in text:
            _transition(diagram, text, parent, number)
        elif found := re.match(r"^([A-Za-z_][\w.-]*)\s*:\s*(.+)$", text):
            node_id, label = found[1], clean_label(found[2])
            if node_id not in told:
                node = diagram.node_map.get(node_id)
                told[node_id] = [node.label] if node and node.label != node_id else []
            told[node_id].append(label)
            diagram.add_node(node_id, label, "state", parent)
            diagram.described.add(node_id)
        elif found := re.match(r"^state\s+([\w.:-]+)$", text, re.I):
            diagram.add_node(found[1], found[1], "state", parent)
    for node_id in diagram.described:
        if joined := "\n".join(told[node_id]):
            diagram.node_map[node_id].label = joined


RELATIONSHIP = re.compile(
    r"^([A-Za-z_][\w.-]*)\s+(\S*(?:--|\.\.)\S*)\s+([A-Za-z_][\w.-]*)\s*(?::\s*(.*))?$"
)


def _relationship(diagram: Diagram, found: re.Match[str]) -> None:
    source, cardinality, target, label = found.groups()
    for end in (source, target):
        diagram.add_node(end, end, "table")
    stroke = "--" if "--" in cardinality else ".."
    left, _, right = cardinality.partition(stroke)
    parts = [f"{left} {stroke} {right}".strip()]
    if label:
        parts.append(clean_label(label))
    diagram.add_edge(source, target, " · ".join(parts), "dashed" if stroke == ".." else "solid",
                     "cardinality", undirected=True)


def _parse_er(diagram: Diagram, lines: Lines, header: int) -> None:
    entity: Node | None = None
    for number, text in _body(lines, header):
        if _discard_nonsemantic(diagram, text):
            continue
        if text == "}":
            entity = None
        elif entity is None and (found := DIRECTION.match(text)):
            diagram.direction = found[1].upper()
        elif found := re.match(r"^([A-Za-z_][\w.-]*)\s*\{$", text):
            entity = diagram.add_node(found[1], found[1], "table")
        elif entity is not None:
            entity.fields.append(clean_label(text))
        elif found := RELATIONSHIP.match(text):
            _relationship(diagram, found)
        elif "--" in text or ".." in text:
            _fail(f"malformed edge at line {number}")


# --- the other grammars ------------------------------------------------------


def _record_unsupported(diagram: Diagram, line_number: int) -> None:
    """Keep a ledger entry for a statement the grammar does not model."""
    diagram.discarded["unsupported_statements"] += 1
    diagram.unsupported_lines.append(line_number)


def _accessibility_meta(diagram: Diagram, text: str) -> bool:
    match = re.match(r"^(accTitle|accDescr)\s*:\s*(.+)$", text, re.I)
    if match is None:
        return False
    key = "accessible title" if match.group(1).casefold() == "acctitle" else "accessible description"
    diagram.meta[key] = clean_label(match.group(2))
    return True


GANTT_TAGS = ("done", "active", "crit", "milestone", "vert")
# Mermaid's gantt lexer matches these keywords case-sensitively, so a task named
# "Weekday standups" or "Title review" stays a task.
GANTT_META = ("title", "dateFormat", "axisFormat", "excludes", "includes", "weekday")
GANTT_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# Renderer configuration with no content: counted with the style directives.
GANTT_RENDERER = ("todaymarker", "tickinterval", "displaymode", "topaxis", "inclusiveenddates")
GANTT_ID = re.compile(r"[A-Za-z0-9_][\w-]*")
GANTT_DURATION = re.compile(r"\d+(?:\.\d+)?\s*[A-Za-z]+")


def _gantt_references(value: str, keyword: str, line_number: int) -> list[str]:
    references = value[len(keyword) :].split()
    if not references or not all(GANTT_ID.fullmatch(item) for item in references):
        _fail(f"malformed task at line {line_number}")
    return references


def _parse_gantt(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    section: str | None = None
    previous: str | None = None
    explicit_ids: set[str] = set()
    # (dependency, task, label, style, line) resolved after every task is known.
    pending: list[tuple[str, str, str, str, int]] = []
    for line_number, text in _bounded_statements(lines, header_position):
        lowered = text.casefold()
        keyword = lowered.split(maxsplit=1)[0]
        if lowered.startswith("click "):
            diagram.discarded["click_handlers"] += 1
            continue
        if keyword in GANTT_RENDERER:
            diagram.discarded["style_directives"] += 1
            continue
        if _accessibility_meta(diagram, text):
            continue
        word, _, rest = text.partition(" ")
        if word in GANTT_META and (word != "weekday" or rest.strip().casefold() in GANTT_WEEKDAYS):
            diagram.meta[word] = clean_label(rest.strip())
            continue
        if keyword == "section":
            label = clean_label(text.split(maxsplit=1)[1]) if " " in text else ""
            section = f"section-{sum(node.container for node in diagram.nodes) + 1}"
            diagram.add_node(section, label or section, "container", container=True)
            continue
        name, separator, spec = text.partition(":")
        if not separator or not name.strip():
            _record_unsupported(diagram, line_number)
            continue
        tokens = [token.strip() for token in spec.split(",")]
        tags: list[str] = []
        while tokens and tokens[0].casefold() in GANTT_TAGS:
            tags.append(tokens.pop(0).casefold())
        if not tokens or len(tokens) > 3 or not all(tokens):
            _fail(f"malformed task at line {line_number}")
        task_id = None
        if len(tokens) == 3:
            task_id = tokens.pop(0)
            if not GANTT_ID.fullmatch(task_id):
                _fail(f"malformed task at line {line_number}")
        start = tokens[0] if len(tokens) == 2 else None
        end = tokens[-1]
        node_id = task_id or f"__task_{len(diagram.nodes) + 1}"
        if task_id is not None:
            if task_id in explicit_ids:
                _fail(f"duplicate task id `{task_id}` at line {line_number}")
            explicit_ids.add(task_id)
        shape = "milestone" if "milestone" in tags else "marker" if "vert" in tags else "task"
        node = diagram.add_node(node_id, clean_label(name), shape, section)
        if task_id is not None:
            node.fields.append(f"id: {task_id}")
        if start is None:
            if previous is None:
                node.fields.append("start: unspecified")
            else:
                node.fields.append("start: after previous task")
                pending.append((previous, node_id, "after (implicit)", "dashed", line_number))
        elif start.casefold().startswith("after "):
            references = _gantt_references(start, "after ", line_number)
            node.fields.append("start: after " + " ".join(references))
            for reference in references:
                pending.append((reference, node_id, "after", "solid", line_number))
        else:
            node.fields.append(f"start: {clean_label(start)}")
        if end.casefold().startswith("until "):
            references = _gantt_references(end, "until ", line_number)
            node.fields.append("end: until " + " ".join(references))
            for reference in references:
                pending.append((node_id, reference, "until", "solid", line_number))
        elif GANTT_DURATION.fullmatch(end):
            node.fields.append(f"duration: {end.replace(' ', '')}")
        else:
            node.fields.append(f"end: {clean_label(end)}")
        if tags:
            node.fields.append("status: " + ", ".join(tags))
        previous = node_id

    for source, target, label, style, line_number in pending:
        for reference in (source, target):
            if reference not in diagram.node_map or diagram.node_map[reference].container:
                _fail(f"unknown task id `{reference}` at line {line_number}")
        diagram.add_edge(source, target, label, style)


# A class name starts with a letter or underscore (any script) and may hold inner
# dashes; it never ends in one, so `order-item-->Cart` still splits at the arrow.
CLASS_NAME = r"[^\W\d](?:[\w-]*\w)?"
# Generic arguments: type names, commas, dots, brackets and nested tildes only.
CLASS_GENERIC_BODY = r"~[\w,.\[\]~]*?~"
CLASS_GENERIC = rf"(?:{CLASS_GENERIC_BODY})?"
CLASS_RELATIONSHIP = re.compile(
    rf"^({CLASS_NAME}){CLASS_GENERIC}\s*(?:\"([^\"]*)\"\s*)?"
    r"(<\||\*|o|<)?(--|\.\.)(\|>|\*|o|>)?"
    rf"\s*(?:\"([^\"]*)\"\s*)?({CLASS_NAME}){CLASS_GENERIC}\s*(?::\s*(.*))?$"
)
CLASS_LOLLIPOP = re.compile(
    rf"^{CLASS_NAME}\s*(?:\(\)\s*(?:--|\.\.)|(?:--|\.\.)\s*\(\))\s*{CLASS_NAME}"
)
CLASS_DECLARATION = re.compile(
    rf"^class\s+({CLASS_NAME})({CLASS_GENERIC_BODY})?"
    r"(?:\s*\[\s*\"([^\"]*)\"\s*\])?(:::[\w-]+)?\s*"
    r"(?:\{(.*?)(\})?)?\s*$"
)
CLASS_MARKERS = {
    "<|": "inheritance",
    "|>": "inheritance",
    "*": "composition",
    "o": "aggregation",
    "<": "association",
    ">": "association",
}


GENERIC_ARGUMENTS = re.compile(r"<[^<>]*>")
SAFE_GENERIC_ARGUMENTS = re.compile(r"<[\w ,.\[\]]*>")


def _class_generics(text: str) -> str:
    """Render Mermaid's `List~int~` generic notation as `List<int>`.

    A tilde that opens an identifier is an opening bracket; any other tilde
    closes one, so nested generics like `List~List~int~~` stay balanced. The
    rewrite only happens when every bracketed argument is plain type text, so
    a label can never gain markup-like `<...>` from tildes; otherwise the
    tildes are kept as written.
    """
    output = []
    for index, character in enumerate(text):
        if character != "~":
            output.append(character)
            continue
        following = text[index + 1 : index + 2]
        output.append("<" if following.isalnum() or following == "_" else ">")
    rewritten = "".join(output)
    probe = rewritten
    while GENERIC_ARGUMENTS.search(probe):
        if any(not SAFE_GENERIC_ARGUMENTS.fullmatch(m.group(0)) for m in GENERIC_ARGUMENTS.finditer(probe)):
            return text
        probe = GENERIC_ARGUMENTS.sub("", probe)
    return text if "<" in probe or ">" in probe else rewritten


def _class_text(value: str) -> str:
    return _class_generics(clean_label(value))


def _class_node(
    diagram: Diagram, node_id: str, parent: str | None = None, label: str = ""
) -> Node:
    """Add or reuse a class without overwriting an annotation-derived shape."""
    existing = diagram.node_map.get(node_id)
    shape = existing.shape if existing is not None else "class"
    return diagram.add_node(node_id, label or node_id, shape, parent)


def _class_member(node: Node, value: str) -> None:
    # A leading `~` is the package/internal visibility marker, not a generic.
    text = value.strip()
    visibility = "~" if text.startswith("~") else ""
    member = visibility + _class_text(text[len(visibility) :])
    if member:
        node.fields.append(member)


def _class_annotation(diagram: Diagram, node: Node, value: str, line_number: int) -> None:
    annotation = value.strip().casefold()
    if re.fullmatch(r"[a-z][a-z0-9 _-]{0,31}", annotation):
        node.shape = re.sub(r"[ _]+", "-", annotation)
    else:
        _record_unsupported(diagram, line_number)


def _parse_class(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    namespaces: list[str] = []
    current: Node | None = None
    for line_number, text in _bounded_statements(lines, header_position):
        lowered = text.casefold()
        if current is not None:
            if text == "}":
                current = None
                continue
            annotation = re.fullmatch(r"<<(.+)>>", text)
            if annotation:
                _class_annotation(diagram, current, annotation.group(1), line_number)
            else:
                _class_member(current, text)
            continue
        if text == "}":
            if namespaces:
                namespaces.pop()
            continue
        parent = namespaces[-1] if namespaces else None
        # `class` declares a class in this grammar, so only these are styling.
        if lowered.startswith(("style ", "classdef ", "cssclass ", "linkstyle ")):
            diagram.discarded["style_directives"] += 1
            continue
        if lowered.startswith(("click ", "link ", "callback ")):
            diagram.discarded["click_handlers"] += 1
            continue
        if _accessibility_meta(diagram, text):
            continue
        direction_match = re.match(r"^direction\s+(TD|TB|LR|RL|BT)$", text, re.I)
        if direction_match:
            diagram.direction = direction_match.group(1).upper()
            continue
        namespace = re.match(r"^namespace\s+([A-Za-z_][\w.-]*)\s*\{$", text)
        if namespace:
            node_id = namespace.group(1)
            diagram.add_node(node_id, node_id, "container", parent, container=True)
            namespaces.append(node_id)
            continue
        declaration = CLASS_DECLARATION.match(text)
        if declaration:
            node_id, generic, label, style, opening, closing = declaration.groups()
            display = _class_text(label) if label is not None else node_id + _class_generics(generic or "")
            node = _class_node(diagram, node_id, parent, display)
            if style:
                diagram.discarded["style_directives"] += 1
            inline = (opening or "").strip()
            if inline:
                annotation = re.fullmatch(r"<<(.+)>>", inline)
                if annotation:
                    _class_annotation(diagram, node, annotation.group(1), line_number)
                else:
                    _class_member(node, inline)
            if opening is not None and closing is None:
                current = node
            continue
        relationship = CLASS_RELATIONSHIP.match(text)
        if relationship:
            source, source_card, left, line, right, target_card, target, label = relationship.groups()
            _class_node(diagram, source)
            _class_node(diagram, target)
            if left and not right:
                # Normalize so the relationship marker always sits at the target.
                source, target = target, source
                source_card, target_card = target_card, source_card
            marker = right or left
            dashed = line == ".."
            if marker is None:
                arrowhead = "none"
            else:
                arrowhead = CLASS_MARKERS[marker]
                if dashed and arrowhead == "inheritance":
                    arrowhead = "realization"
                elif dashed and arrowhead == "association":
                    arrowhead = "dependency"
            label_parts = []
            if source_card or target_card:
                label_parts.append(
                    f"{clean_label(source_card or '') or '?'} {line} "
                    f"{clean_label(target_card or '') or '?'}"
                )
            if label:
                label_parts.append(_class_text(label))
            diagram.add_edge(
                source,
                target,
                " · ".join(part for part in label_parts if part),
                "dashed" if dashed else "solid",
                arrowhead,
                bidirectional=bool(left and right),
                undirected=marker is None,
            )
            continue
        if CLASS_LOLLIPOP.match(text):
            _record_unsupported(diagram, line_number)
            continue
        note = re.match(rf'^note\s+(?:for\s+{CLASS_NAME}\s+)?"(.*)"$', text, re.I)
        if note:
            diagram.notes.append(clean_label(note.group(1)))
            continue
        stereotype = re.match(rf"^<<(.+?)>>\s*({CLASS_NAME})$", text)
        if stereotype:
            node = _class_node(diagram, stereotype.group(2), parent)
            _class_annotation(diagram, node, stereotype.group(1), line_number)
            continue
        member = re.match(rf"^({CLASS_NAME})\s*:\s*(.+)$", text)
        if member:
            node = _class_node(diagram, member.group(1))
            _class_member(node, member.group(2))
            continue
        if "--" in text or ".." in text:
            _fail(f"malformed edge at line {line_number}")
        _record_unsupported(diagram, line_number)
    if current is not None:
        _fail(f"unterminated class block `{current.id}`")


QUADRANT_NUMBER = re.compile(r"-?(?:\d+(?:\.\d*)?|\.\d+)")
QUADRANT_POINT = re.compile(
    r"^(.+?)\s*(:::[\w-]+)?\s*:\s*\[([^\],]*),([^\]]*)\]\s*(.*)$"
)


def _quadrant_axis(diagram: Diagram, axis: str, value: str) -> None:
    low, separator, high = value.partition("-->")
    diagram.meta[f"{axis} low"] = clean_label(low)
    if separator:
        diagram.meta[f"{axis} high"] = clean_label(high)


def _quadrant_of(x: float, y: float) -> str:
    if x == 0.5 or y == 0.5:
        return "on axis"
    if y > 0.5:
        return "quadrant-1" if x > 0.5 else "quadrant-2"
    return "quadrant-4" if x > 0.5 else "quadrant-3"


def _parse_quadrant(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    points: list[tuple[Node, str]] = []
    for line_number, text in _bounded_statements(lines, header_position):
        lowered = text.casefold()
        if lowered.startswith(("classdef ", "style ")):
            diagram.discarded["style_directives"] += 1
            continue
        if _accessibility_meta(diagram, text):
            continue
        title = re.match(r"^title\s+(.+)$", text, re.I)
        if title:
            diagram.meta["title"] = clean_label(title.group(1))
            continue
        axis = re.match(r"^([xy])-axis\s+(.+)$", text, re.I)
        if axis:
            _quadrant_axis(diagram, f"{axis.group(1).casefold()}-axis", axis.group(2))
            continue
        quadrant = re.match(r"^quadrant-([1-4])\s+(.+)$", text, re.I)
        if quadrant:
            diagram.meta[f"quadrant-{quadrant.group(1)}"] = clean_label(quadrant.group(2))
            continue
        point = QUADRANT_POINT.match(text)
        if point:
            name, style, raw_x, raw_y, trailing = point.groups()
            coordinates = []
            for raw in (raw_x.strip(), raw_y.strip()):
                if not QUADRANT_NUMBER.fullmatch(raw):
                    _fail(f"malformed point at line {line_number}")
                coordinates.append(float(raw) + 0.0)
            x, y = coordinates
            if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
                _fail(f"point out of range at line {line_number} (x and y must be within 0..1)")
            if style or trailing:
                # `:::class` and inline `radius:` / `color:` styling.
                diagram.discarded["style_directives"] += 1
            node = diagram.add_node(
                f"point-{len(diagram.nodes) + 1}", clean_label(name), "point"
            )
            node.fields.extend([f"x: {x:g}", f"y: {y:g}"])
            points.append((node, _quadrant_of(x, y)))
            continue
        if re.search(r":\s*\[", text):
            _fail(f"malformed point at line {line_number}")
        _record_unsupported(diagram, line_number)
    for node, quadrant_name in points:
        label = diagram.meta.get(quadrant_name)
        node.fields.append(f"{quadrant_name} ({label})" if label else quadrant_name)


def _record_lines(
    diagram: Diagram, lines: Lines, header_position: int
) -> Any:
    """Yield (line, raw, stripped) body lines for the record grammars.

    Kanban, treemap, mindmap and timeline carry structure in indentation, so
    the raw line comes along. Accessibility text, including a multi-line
    `accDescr { ... }` block, goes to `meta` as inert context.
    """
    description: list[str] | None = None
    opened_at = 0
    for line_number, raw in lines[header_position + 1 :]:
        text = raw.strip()
        if len(text) > MAX_STATEMENT_CHARS:
            _statement_too_long(line_number)
        if description is not None:
            closed = text.endswith("}")
            description.append(text[:-1] if closed else text)
            if closed:
                diagram.meta["accessible description"] = clean_label(
                    "\n".join(part for part in description if part.strip())
                )
                description = None
            continue
        if not text or _accessibility_meta(diagram, text):
            continue
        block = re.match(r"^accDescr\s*\{(.*)$", text, re.I)
        if block:
            remainder = block.group(1).strip()
            if remainder.endswith("}"):
                diagram.meta["accessible description"] = clean_label(remainder[:-1])
            else:
                description, opened_at = [remainder], line_number
            continue
        yield line_number, raw, text
    if description is not None:
        _fail(f"unterminated accDescr block at line {opened_at}")


def _record_title(diagram: Diagram, text: str) -> bool:
    match = re.match(r"^title\s+(.+)$", text, re.I)
    if match:
        diagram.meta["title"] = clean_label(match.group(1))
        return True
    return False


def _indent(raw: str) -> int:
    return len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip())


def _number(text: str, line_number: int, what: str) -> float:
    try:
        value = float(text.strip())
    except ValueError:
        _fail(f"malformed {what} at line {line_number}")
    if value != value or value in (float("inf"), float("-inf")):
        _fail(f"malformed {what} at line {line_number}")
    return value + 0.0


def _format_number(value: float) -> str:
    return str(int(value)) if value.is_integer() else repr(value)


def _discard_directive(diagram: Diagram, text: str) -> bool:
    """Discard `classDef` and `click ... href|call` without eating labels.

    Record grammars hold free-text items ("Style guide review"), so the
    flowchart prefix list would drop real content.
    """
    if re.match(r"^classDef\s+\S+\s", text):
        diagram.discarded["style_directives"] += 1
        return True
    if re.match(r"^click\s+\S+\s+(?:href|call)\b", text):
        diagram.discarded["click_handlers"] += 1
        return True
    return False


def _strip_all_class_suffixes(text: str) -> str:
    while True:
        stripped = _strip_class_suffix(text)
        if stripped == text:
            return text
        text = stripped


def _unquote(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _section(diagram: Diagram, text: str) -> str | None:
    heading = re.match(r"^section\s+(.+)$", text, re.I)
    if heading is None:
        return None
    section = f"section-{sum(node.container for node in diagram.nodes) + 1}"
    diagram.add_node(section, clean_label(heading.group(1)), "container", container=True)
    return section


def _parse_timeline(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    header = re.match(r"^timeline\s+(LR|TD)\b", lines[header_position][1].strip(), re.I)
    if header:
        diagram.direction = header.group(1).upper()
    section: str | None = None
    period: Node | None = None
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if _record_title(diagram, text):
            continue
        heading = _section(diagram, text)
        if heading is not None:
            section, period = heading, None
            continue
        if text.startswith(":"):
            # A continuation line adds events to the period above it.
            if period is None:
                _record_unsupported(diagram, line_number)
                continue
            period.fields.extend(clean_label(item) for item in text[1:].split(":") if item.strip())
            continue
        name, *events = text.split(":")
        count = sum(node.shape == "period" for node in diagram.nodes) + 1
        period = diagram.add_node(f"period-{count}", clean_label(name), "period", section)
        period.fields.extend(clean_label(item) for item in events if item.strip())


def _parse_journey(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    section: str | None = None
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if _record_title(diagram, text):
            continue
        heading = _section(diagram, text)
        if heading is not None:
            section = heading
            continue
        step = re.match(r"^(.+?)\s*:\s*([^:]+?)\s*(?::\s*(.*))?$", text)
        if step is None:
            _record_unsupported(diagram, line_number)
            continue
        name, score, actors = step.groups()
        count = sum(node.shape == "step" for node in diagram.nodes) + 1
        node = diagram.add_node(f"step-{count}", clean_label(name), "step", section)
        node.fields.append(f"score: {_format_number(_number(score, line_number, 'journey score'))}")
        names = [clean_label(actor) for actor in (actors or "").split(",") if actor.strip()]
        if names:
            node.fields.append("actors: " + ", ".join(names))


def _metadata_pairs(text: str) -> list[str]:
    pairs: list[str] = []
    for part in _split_top_level(text, ","):
        key, separator, value = part.partition(":")
        if separator and key.strip():
            pairs.append(f"{key.strip()}: {clean_label(_unquote(value))}")
    return pairs


def _parse_kanban(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    column: str | None = None
    column_indent: int | None = None
    for _line_number, raw, text in _record_lines(diagram, lines, header_position):
        if _discard_directive(diagram, text):
            continue
        metadata: list[str] = []
        attached = re.match(r"^(.*?)\s*@\{(.*)\}\s*$", text)
        if attached:
            text, metadata = attached.group(1), _metadata_pairs(attached.group(2))
        text = _strip_all_class_suffixes(text)
        item = re.match(r"^([\w.-]+)?\s*\[(.*)\]$", text)
        node_id, label = (item.group(1), item.group(2)) if item else (None, text)
        indent = _indent(raw)
        # The least-indented lines are columns; anything deeper is a card.
        if column is None or column_indent is None or indent <= column_indent:
            column_indent = indent if column_indent is None else min(column_indent, indent)
            node_id = node_id or f"column-{sum(node.shape == 'column' for node in diagram.nodes) + 1}"
            column = diagram.add_node(node_id, clean_label(label), "column", container=True).id
            continue
        node_id = node_id or f"card-{sum(node.shape == 'card' for node in diagram.nodes) + 1}"
        diagram.add_node(node_id, clean_label(label), "card", column).fields.extend(metadata)


def _parse_sankey(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    totals: dict[str, dict[str, float]] = {}
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        try:
            row = next(csv.reader([text]))
        except csv.Error:
            _fail(f"malformed sankey row at line {line_number}")
        if len(row) != 3 or not row[0].strip() or not row[1].strip():
            _fail(f"malformed sankey row at line {line_number}")
        source, target = clean_label(row[0]), clean_label(row[1])
        value = _number(row[2], line_number, "sankey value")
        for name in (source, target):
            diagram.add_node(name, name, "flow")
            totals.setdefault(name, {"in": 0.0, "out": 0.0})
        totals[source]["out"] += value
        totals[target]["in"] += value
        diagram.add_edge(source, target, _format_number(value))
    for name, flow in totals.items():
        diagram.node_map[name].fields.extend(
            f"{key}: {_format_number(round(total, 6))}" for key, total in flow.items() if total
        )


def _parse_treemap(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    stack: list[tuple[int, str]] = []
    for line_number, raw, text in _record_lines(diagram, lines, header_position):
        if _discard_directive(diagram, text) or _record_title(diagram, text):
            continue
        text = _strip_all_class_suffixes(text)
        entry = re.match(r'^("(?:[^"\\]|\\.)*"|[^:]+?)\s*(?::\s*(.+))?$', text)
        if entry is None:
            _record_unsupported(diagram, line_number)
            continue
        indent = _indent(raw)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1] if stack else None
        node_id = f"cell-{len(diagram.nodes) + 1}"
        label, value = clean_label(entry.group(1)), entry.group(2)
        if value is None:
            diagram.add_node(node_id, label, "group", parent, container=True)
            stack.append((indent, node_id))
        else:
            node = diagram.add_node(node_id, label, "leaf", parent)
            node.fields.append(f"value: {_format_number(_number(value, line_number, 'treemap value'))}")


def _id_label_pairs(text: str) -> list[tuple[str, str, str]]:
    """Split `a["A"]{...}, b` into (id, label, trailing) triples."""
    pairs = []
    for part in _split_top_level(text, ","):
        match = re.match(r'^\s*([\w.-]+)\s*(?:\[\s*"?(.*?)"?\s*\])?\s*(.*?)\s*$', part)
        if match:
            node_id, label, rest = match.groups()
            pairs.append((node_id, clean_label(label) if label else node_id, rest))
    return pairs


def _parse_radar(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    axes: list[tuple[str, str]] = []
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if _record_title(diagram, text):
            continue
        axis = re.match(r"^axis\s+(.+)$", text, re.I)
        if axis:
            axes.extend((node_id, label) for node_id, label, _ in _id_label_pairs(axis.group(1)))
            diagram.meta["axes"] = " · ".join(label for _, label in axes)
            continue
        option = re.match(r"^(showLegend|max|min|graticule|ticks)\s+(\S+)$", text)
        if option:
            diagram.meta[option.group(1)] = clean_label(option.group(2))
            continue
        curve = re.match(r"^curve\s+(.+)$", text, re.I)
        if curve is None:
            _record_unsupported(diagram, line_number)
            continue
        labels = dict(axes)
        for node_id, label, rest in _id_label_pairs(curve.group(1)):
            body = re.match(r"^\{(.*)\}$", rest)
            if body is None:
                _fail(f"malformed radar curve at line {line_number}")
            node = diagram.add_node(node_id, label, "series")
            for index, item in enumerate(part for part in body.group(1).split(",") if part.strip()):
                key, separator, value = item.partition(":")
                if separator:
                    axis_label = labels.get(key.strip(), clean_label(key))
                else:
                    value = key
                    axis_label = axes[index][1] if index < len(axes) else f"axis {index + 1}"
                node.fields.append(f"{axis_label}: {_format_number(_number(value, line_number, 'radar value'))}")


def _parse_xychart(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    if re.search(r"\bhorizontal\b", lines[header_position][1], re.I):
        diagram.meta["orientation"] = "horizontal"
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if _record_title(diagram, text):
            continue
        axis = re.match(r"^([xy])-axis\b\s*(.*)$", text, re.I)
        if axis:
            name, rest = f"{axis.group(1).casefold()}-axis", axis.group(2)
            categories = re.match(r"^(.*?)\s*\[(.*)\]$", rest)
            numeric = re.match(r"^(.*?)\s*([-+]?[\d.]+)\s*-->\s*([-+]?[\d.]+)$", rest)
            if categories:
                rest = categories.group(1)
                diagram.meta[f"{name} categories"] = " · ".join(
                    clean_label(item) for item in _split_top_level(categories.group(2), ",")
                )
            elif numeric:
                rest = numeric.group(1)
                low, high = (
                    _format_number(_number(value, line_number, "axis range"))
                    for value in numeric.group(2, 3)
                )
                diagram.meta[f"{name} range"] = f"{low} --> {high}"
            if rest.strip():
                diagram.meta[name] = clean_label(rest)
            continue
        series = re.match(r'^(bar|line)\s*("(?:[^"\\]|\\.)*")?\s*\[(.*)\]$', text, re.I)
        if series is None:
            _record_unsupported(diagram, line_number)
            continue
        kind, name, values = series.groups()
        kind = kind.casefold()
        count = sum(node.shape == kind for node in diagram.nodes) + 1
        node = diagram.add_node(f"{kind}-{count}", clean_label(name) if name else f"{kind} {count}", kind)
        node.fields.append(
            "values: "
            + ", ".join(
                _format_number(_number(value, line_number, f"{kind} value"))
                for value in values.split(",")
                if value.strip()
            )
        )


MINDMAP_SHAPES = {
    "((": ("))", "circle"),
    "))": ("((", "bang"),
    "{{": ("}}", "hexagon"),
    "[": ("]", "square"),
    "(": (")", "rounded"),
    ")": ("(", "cloud"),
}


def _mindmap_node(text: str) -> tuple[str | None, str, str]:
    for opening, (closing, shape) in MINDMAP_SHAPES.items():
        match = re.match(rf"^([^\[\](){{}}]*?){re.escape(opening)}(.*){re.escape(closing)}$", text)
        if match:
            return (match.group(1).strip() or None), match.group(2), shape
    return None, text, "default"


def _parse_mindmap(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    stack: list[tuple[int, str]] = []
    last: Node | None = None
    roots = 0
    for _line_number, raw, text in _record_lines(diagram, lines, header_position):
        icon = re.search(r"::icon\((.*?)\)", text)
        text = re.sub(r"::icon\(.*?\)", "", text).strip()
        styled = re.search(r"\s*:::[\w\s-]*$", text)
        if styled:
            diagram.discarded["style_directives"] += 1
            text = text[: styled.start()].strip()
        if not text:
            # `::icon(...)` on its own line decorates the node above it.
            if icon and last is not None:
                last.fields.append(f"icon: {clean_label(icon.group(1))}")
            continue
        indent = _indent(raw)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        source_id, label, shape = _mindmap_node(text)
        node_id = (
            source_id
            if source_id and source_id not in diagram.node_map
            else f"topic-{len(diagram.nodes) + 1}"
        )
        node = diagram.add_node(node_id, clean_label(label), shape)
        node.fields.append(f"level: {len(stack)}")
        if icon:
            node.fields.append(f"icon: {clean_label(icon.group(1))}")
        if stack:
            diagram.add_edge(stack[-1][1], node_id)
        else:
            roots += 1
            if roots > 1:
                diagram.notes.append(f"extra root `{node.label}`")
        stack.append((indent, node_id))
        last = node


C4_BOUNDARIES = {
    "Boundary": ("alias", "label", "type"),
    "Enterprise_Boundary": ("alias", "label"),
    "System_Boundary": ("alias", "label"),
    "Container_Boundary": ("alias", "label"),
    "Deployment_Node": ("alias", "label", "type", "description"),
    "Deployment_Node_L": ("alias", "label", "type", "description"),
    "Deployment_Node_R": ("alias", "label", "type", "description"),
    "Node": ("alias", "label", "type", "description"),
    "Node_L": ("alias", "label", "type", "description"),
    "Node_R": ("alias", "label", "type", "description"),
}
C4_STYLES = re.compile(
    r"^(?:UpdateElementStyle|UpdateRelStyle|UpdateLayoutConfig|UpdateBoundaryStyle|"
    r"AddElementTag|AddRelTag|Lay_\w+)$"
)


def _c4_args(text: str) -> list[str]:
    """Positional arguments only; `$name=value` options are styling."""
    return [_unquote(part) for part in _split_top_level(text, ",") if not part.strip().startswith("$")]


def _c4_fields(values: dict[str, str], keys: tuple[str, ...]) -> list[str]:
    return [f"{key}: {clean_label(values[key])}" for key in keys if values.get(key, "").strip()]


def _parse_c4(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    containers: list[str] = []
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if text == "}":
            if containers:
                containers.pop()
            continue
        if _record_title(diagram, text):
            continue
        call = re.match(r"^(\w+)\s*\((.*)\)\s*(\{)?$", text)
        if call is None:
            _record_unsupported(diagram, line_number)
            continue
        macro, arguments, opening = call.groups()
        args = _c4_args(arguments)
        parent = containers[-1] if containers else None
        if C4_STYLES.match(macro):
            diagram.discarded["style_directives"] += 1
            continue
        if macro in C4_BOUNDARIES:
            values = dict(zip(C4_BOUNDARIES[macro], args))
            if not values.get("alias", "").strip():
                _fail(f"malformed C4 boundary at line {line_number}")
            shape = "deployment node" if "Node" in macro else "boundary"
            node = diagram.add_node(
                values["alias"], clean_label(values.get("label", values["alias"])), shape, parent, container=True
            )
            node.fields.extend(_c4_fields(values, ("type", "description")))
            if opening:
                containers.append(node.id)
            continue
        relation = re.match(r"^(Bi)?Rel(Index)?(?:_(Back|U|Up|D|Down|L|Left|R|Right|Neighbor))?$", macro)
        if relation:
            if relation.group(2):
                args = args[1:]
            if len(args) < 2 or not args[0].strip() or not args[1].strip():
                _fail(f"malformed C4 relationship at line {line_number}")
            source, target = args[0].strip(), args[1].strip()
            if relation.group(3) == "Back":
                source, target = target, source
            label = clean_label(args[2]) if len(args) > 2 else ""
            if len(args) > 3 and args[3].strip():
                label = f"{label} [{clean_label(args[3])}]".strip()
            diagram.add_edge(source, target, label, bidirectional=bool(relation.group(1)))
            continue
        element = re.match(r"^(Person|System|Container|Component)(Db|Queue)?(_Ext)?$", macro)
        if element is None:
            _record_unsupported(diagram, line_number)
            continue
        base, store, external = element.groups()
        if not args or not args[0].strip():
            _fail(f"malformed C4 element at line {line_number}")
        keys = (
            ("alias", "label", "description")
            if base in ("Person", "System")
            else ("alias", "label", "technology", "description")
        )
        values = dict(zip(keys, args))
        node = diagram.add_node(
            values["alias"].strip(), clean_label(values.get("label", values["alias"])), base.casefold(), parent
        )
        node.fields.extend(_c4_fields(values, ("technology", "description")))
        if store:
            node.fields.append(f"store: {store.casefold()}")
        if external:
            node.fields.append("external")
    # Mermaid tolerates relationships declared before their endpoints; one that
    # never resolves is a source gap, so it is reported rather than invented.
    for edge in diagram.edges:
        for endpoint in (edge.source, edge.target):
            if endpoint not in diagram.node_map:
                diagram.notes.append(f"relationship references undeclared `{endpoint}`")


ARCHITECTURE_DECLARATION = re.compile(
    r"^(group|service|junction)\s+([\w-]+)(?:\((.*?)\))?(?:\[(.*?)\])?(?:\s+in\s+([\w-]+))?$"
)
ARCHITECTURE_EDGE = re.compile(
    r"^([\w-]+)(?:\{group\})?:([TBLR])\s*(<)?--(>)?\s*([TBLR]):([\w-]+)(?:\{group\})?$"
)


def _parse_architecture(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if _record_title(diagram, text):
            continue
        match = ARCHITECTURE_DECLARATION.match(text)
        if match:
            kind, node_id, icon, label, parent = match.groups()
            if parent is not None and parent not in diagram.node_map:
                _fail(f"undeclared parent group `{parent}` at line {line_number}")
            node = diagram.add_node(node_id, clean_label(label or node_id), kind, parent, container=kind == "group")
            if icon:
                node.fields.append(f"icon: {clean_label(icon)}")
            continue
        match = ARCHITECTURE_EDGE.match(text)
        if match:
            source, source_side, back, forward, target_side, target = match.groups()
            for endpoint in (source, target):
                if endpoint not in diagram.node_map:
                    _fail(f"edge references undeclared `{endpoint}` at line {line_number}")
            arrowhead = "arrow" if forward or back else "none"
            if back and not forward:
                # `a:L <-- R:b` points at `a`; store it source-to-target.
                source, target = target, source
            diagram.add_edge(
                source,
                target,
                arrowhead=arrowhead,
                bidirectional=bool(back and forward),
                undirected=arrowhead == "none",
            )
            continue
        if "--" in text:
            _fail(f"malformed edge at line {line_number}")
        _record_unsupported(diagram, line_number)


def _parse_pie(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    header = re.match(r"^pie\b\s*(showData)?\s*(?:title\s+(.*))?$", lines[header_position][1].strip(), re.I)
    if header and header.group(1):
        diagram.meta["showData"] = "true"
    if header and header.group(2):
        diagram.meta["title"] = clean_label(header.group(2))
    values: list[tuple[Node, float]] = []
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if _record_title(diagram, text):
            continue
        if text.casefold() == "showdata":
            diagram.meta["showData"] = "true"
            continue
        slice_match = re.match(r'^("(?:[^"\\]|\\.)*")\s*:\s*(\S+)$', text)
        if slice_match is None:
            # Pie has no other statements, so anything else is a broken slice.
            _fail(f"malformed pie slice at line {line_number}")
        value = _number(slice_match.group(2), line_number, "pie value")
        if value < 0:
            _fail(f"malformed pie value at line {line_number}")
        node = diagram.add_node(f"slice-{len(diagram.nodes) + 1}", clean_label(slice_match.group(1)), "slice")
        node.fields.append(f"value: {_format_number(value)}")
        values.append((node, value))
    total = sum(value for _, value in values)
    for node, value in values:
        node.fields.append(f"share: {round(100 * value / total, 1) if total else 0:g}%")


GIT_NAME = r'"[^"]+"|[^\s"]+'
GIT_STATEMENT = re.compile(r"^(commit|branch|checkout|switch|merge|cherry-pick)(?![\w-])\s*(.*)$")
GIT_OPTION = re.compile(r'(id|tag|type|msg|order|parent)\s*:\s*("(?:[^"\\]|\\.)*"|[^\s"]+)\s*')
GIT_COMMIT_TYPES = ("NORMAL", "REVERSE", "HIGHLIGHT")
GIT_OPTIONS = {
    "commit": ("id", "tag", "type", "msg"),
    "merge": ("id", "tag", "type"),
    "cherry-pick": ("id", "tag", "parent"),
    "branch": ("order",),
}
GIT_SHAPES = ("commit", "merge", "cherry-pick")


def _git_options(statement: str, text: str, line_number: int) -> dict[str, str]:
    options: dict[str, str] = {}
    position = 0
    while position < len(text):
        match = GIT_OPTION.match(text, position)
        if match is None or match.group(1) not in GIT_OPTIONS.get(statement, ()):
            _fail(f"malformed {statement} options at line {line_number}")
        options[match.group(1)] = _unquote(match.group(2))
        position = match.end()
    commit_type = options.get("type")
    if commit_type is not None and commit_type not in GIT_COMMIT_TYPES:
        _fail(f"unknown commit type `{commit_type}` at line {line_number}")
    return options


def _parse_gitgraph(
    diagram: Diagram, lines: Lines, header_position: int
) -> None:
    """Branches become lanes (containers) and commits become nodes on them.

    Each commit gets a parent edge; a merge gets a second, labelled edge from
    the merged branch's head and a cherry-pick a dashed one from its source.
    The rules Mermaid enforces (known branch, no self-merge, unique commit id)
    fail here too, so a broken history is reported rather than redrawn.
    """
    header = re.match(r"^gitGraph\s*(LR|TB|BT)?\s*:?\s*$", lines[header_position][1].strip(), re.I)
    if header is None:
        _fail(f"malformed gitGraph header at line {lines[header_position][0]}")
    if header.group(1):
        diagram.direction = "TD" if header.group(1).upper() == "TB" else header.group(1).upper()
    lanes: dict[str, str] = {}
    heads: dict[str, str | None] = {}
    order: dict[str, float] = {}
    owner: dict[str, str] = {}
    current = "main"

    def open_lane(name: str, head: str | None) -> None:
        lane = f"branch-{len(lanes) + 1}"
        while lane in diagram.node_map:
            lane += "_"
        diagram.add_node(lane, clean_label(name), "lane", container=True)
        lanes[name], heads[name] = lane, head
        order.setdefault(name, len(lanes) - 1)

    def add_commit(options: dict[str, str], shape: str, default_label: str, line_number: int) -> str:
        count = sum(node.shape in GIT_SHAPES for node in diagram.nodes) + 1
        commit_id = options.get("id") or f"commit-{count}"
        if commit_id in diagram.node_map:
            _fail(f"duplicate commit id `{commit_id}` at line {line_number}")
        label = options.get("msg") or options.get("id") or default_label or commit_id
        node = diagram.add_node(commit_id, clean_label(label), shape, lanes[current])
        if options.get("type", "NORMAL") != "NORMAL":
            node.fields.append(f"type: {options['type']}")
        if "tag" in options:
            node.fields.append(f"tag: {clean_label(options['tag'])}")
        if heads[current] is not None:
            diagram.add_edge(heads[current], commit_id)
        heads[current], owner[commit_id] = commit_id, current
        return commit_id

    open_lane(current, None)
    for line_number, _raw, text in _record_lines(diagram, lines, header_position):
        if _record_title(diagram, text):
            continue
        match = GIT_STATEMENT.match(text)
        if match is None:
            _record_unsupported(diagram, line_number)
            continue
        statement, rest = match.groups()
        if statement == "commit":
            add_commit(_git_options(statement, rest, line_number), "commit", "", line_number)
            continue
        if statement == "cherry-pick":
            options = _git_options(statement, rest, line_number)
            picked = options.get("id")
            if picked is None or picked not in owner:
                _fail(f"cherry-pick of unknown commit at line {line_number}")
            if owner[picked] == current:
                _fail(f"cherry-pick of `{picked}` onto its own branch at line {line_number}")
            commit_id = add_commit(
                {"tag": options["tag"]} if "tag" in options else {}, "cherry-pick", f"pick {picked}", line_number
            )
            diagram.node_map[commit_id].fields.append(f"picked: {clean_label(picked)}")
            diagram.add_edge(picked, commit_id, label="cherry-pick", style="dashed")
            continue
        name_match = re.match(rf"^({GIT_NAME})\s*(.*)$", rest)
        if name_match is None:
            _fail(f"{statement} needs a branch name at line {line_number}")
        name, remainder = _unquote(name_match.group(1)), name_match.group(2)
        if statement == "branch":
            if name in lanes:
                _fail(f"branch `{name}` already exists at line {line_number}")
            options = _git_options(statement, remainder, line_number)
            open_lane(name, heads[current])
            if "order" in options:
                order[name] = _number(options["order"], line_number, "branch order")
            current = name
        elif statement in ("checkout", "switch"):
            if remainder.strip():
                _fail(f"malformed {statement} at line {line_number}")
            if name not in lanes:
                _fail(f"{statement} of unknown branch `{name}` at line {line_number}")
            current = name
        else:
            if name not in lanes:
                _fail(f"merge of unknown branch `{name}` at line {line_number}")
            if name == current:
                _fail(f"cannot merge branch `{name}` into itself at line {line_number}")
            source = heads[name]
            if source is None or source == heads[current]:
                _fail(f"merge of `{name}` brings no new commits at line {line_number}")
            commit_id = add_commit(_git_options(statement, remainder, line_number), "merge", f"merge {name}", line_number)
            diagram.add_edge(source, commit_id, label="merge")
    positions = list(lanes)
    names = sorted(lanes, key=lambda branch: (order[branch], positions.index(branch)))
    diagram.meta["branches"] = " · ".join(clean_label(branch) for branch in names)
    diagram.meta["main branch"] = "main"


# --- kinds -------------------------------------------------------------------


def _flow_types(diagram: Diagram, shapes: dict[str, int]) -> list[str]:
    return ["flowchart" if shapes.get("rhombus") else "architecture", "architecture"]


def _class_types(diagram: Diagram, shapes: dict[str, int]) -> list[str]:
    # With no operations and no inheritance, a class diagram is a data model.
    uml = any("(" in member for node in diagram.nodes for member in node.fields) or any(
        edge.arrowhead in {"inheritance", "realization"} for edge in diagram.edges)
    types = ["UML class", "ER / data model"]
    return types if uml else types[::-1]


def _xy_types(diagram: Diagram, shapes: dict[str, int]) -> list[str]:
    return ["line" if shapes.get("line") and not shapes.get("bar") else "bar", "line"]


@dataclass(frozen=True)
class Kind:
    name: str
    parse: Callable[[Diagram, Lines, int], None]
    header: str
    direction: str  # empty: the header states it
    types: tuple[str, ...] | Callable[[Diagram, dict[str, int]], list[str]]
    # Node and edge ceilings, from the target type's complexity budget.
    budget: tuple[int, int] = (9, 12)
    # Records are complete on their own, so "unconnected" would mislead.
    records: bool = False


_END = r"(?![\w-])"
KINDS = {kind.name: kind for kind in (
    Kind("flowchart", _parse_flowchart, r"(?:flowchart|graph)\s+(TD|TB|LR|RL|BT)\b", "", _flow_types),
    Kind("sequenceDiagram", _parse_sequence, r"sequenceDiagram\b", "LR", ("sequence",)),
    # The legacy header shares the v2 grammar; only Mermaid's renderer differs.
    Kind("stateDiagram-v2", _parse_state, rf"stateDiagram(?:-v2)?{_END}", "TD", ("state machine",)),
    Kind("erDiagram", _parse_er, r"erDiagram\b", "TD", ("ER / data model",)),
    Kind("gantt", _parse_gantt, r"gantt\b", "LR", ("gantt",), (12, 12), True),
    Kind("classDiagram", _parse_class, r"classDiagram(?:-v2)?\b", "TD", _class_types, (7, 8)),
    Kind("quadrantChart", _parse_quadrant, r"quadrantChart\b", "none", ("quadrant",), (12, 12), True),
    Kind("timeline", _parse_timeline, rf"timeline{_END}", "LR", ("timeline",), records=True),
    Kind("journey", _parse_journey, rf"journey{_END}", "LR", ("user journey",), records=True),
    Kind("kanban", _parse_kanban, rf"kanban{_END}", "LR", ("kanban",), (12, 12), True),
    Kind("sankey", _parse_sankey, rf"sankey(?:-beta)?{_END}", "LR", ("Sankey",), (8, 12)),
    Kind("treemap-beta", _parse_treemap, rf"treemap(?:-beta)?{_END}", "TD", ("treemap",), (8, 12), True),
    Kind("radar-beta", _parse_radar, rf"radar-beta{_END}", "none", ("radar",), (5, 12), True),
    Kind("xychart", _parse_xychart, rf"xychart(?:-beta)?{_END}", "TD", _xy_types, records=True),
    Kind("mindmap", _parse_mindmap, rf"mindmap{_END}", "TD", ("tree", "nested")),
    Kind("C4Context", _parse_c4, rf"C4Context{_END}", "TD", ("architecture",)),
    Kind("C4Container", _parse_c4, rf"C4Container{_END}", "TD", ("architecture",)),
    Kind("C4Component", _parse_c4, rf"C4Component{_END}", "TD", ("architecture",)),
    Kind("C4Dynamic", _parse_c4, rf"C4Dynamic{_END}", "TD", ("architecture", "sequence")),
    Kind("C4Deployment", _parse_c4, rf"C4Deployment{_END}", "TD", ("deployment", "architecture")),
    Kind("architecture-beta", _parse_architecture, rf"architecture-beta{_END}", "TD",
         ("architecture", "deployment")),
    Kind("pie", _parse_pie, rf"pie{_END}", "none", ("bar",), (8, 12), True),
    Kind("gitGraph", _parse_gitgraph, rf"gitGraph{_END}", "LR", ("swimlane", "timeline")),
)}


def _detect(lines: Lines) -> tuple[Kind, str, int]:
    """(kind, direction, header position) from the first non-blank line."""
    for position, (number, raw) in enumerate(lines):
        if text := raw.strip():
            break
    else:
        _fail("not a Mermaid file")
    for kind in KINDS.values():
        if found := re.match(kind.header, text, re.I):
            return kind, kind.direction or found[1].upper(), position
    token = text.split(maxsplit=1)[0]
    if token.casefold() in UNSUPPORTED_KINDS:
        _fail(f"unsupported diagram kind: `{token}` (supported: {SUPPORTED_KINDS})")
    _fail(f"not a Mermaid file at line {number}")


def parse_block(block: SourceBlock) -> Diagram:
    lines = _visible_lines(block)
    kind, direction, position = _detect(lines)
    diagram = Diagram(block.index, kind.name, block.source_line, direction)
    kind.parse(diagram, lines, position)
    count_links(diagram.node_map, diagram.edges)
    return diagram


# --- analysis and output -----------------------------------------------------


def analyze(diagram: Diagram) -> dict[str, Any]:
    kind = KINDS[diagram.kind]
    facts = graph_facts(diagram.nodes, diagram.edges)
    leaves, shapes = facts["leaves"], facts["shapes"]
    loose = [] if kind.records else [text_name(n) for n in leaves if not link_count(n)]
    types = kind.types(diagram, shapes) if callable(kind.types) else kind.types
    node_budget, edge_budget = kind.budget
    return {
        "nodes_total": len(diagram.nodes),
        "nodes_drawable": len(leaves),
        "containers": facts["containers"],
        "leaves": len(leaves),
        "edges_total": len(diagram.edges),
        "edges_labeled": facts["edges_labeled"],
        "edges_dangling": 0,
        "max_depth": facts["max_depth"],
        "shapes": facts["shape_order"],
        "has_cycle": loops((e.source, e.target) for e in diagram.edges
                           if e.source in diagram.node_map and e.target in diagram.node_map),
        "hubs": facts["hubs"],
        "entry_points": [text_name(n) for n in leaves if n.out_degree and not n.in_degree][:6],
        "terminals": [text_name(n) for n in leaves if n.in_degree and not n.out_degree][:6],
        "orphans": loose[:6],
        "type_candidates": list(dict.fromkeys(types)),
        "collapsible_groups": facts["collapsible_groups"],
        "node_budget": node_budget,
        "edge_budget": edge_budget,
        "over_node_budget": len(leaves) > node_budget,
        "over_edge_budget": len(diagram.edges) > edge_budget,
    }


def _summary(diagram: Diagram) -> list[str]:
    info = analyze(diagram)
    counts = count_lines(info)
    out = [
        "",
        f"## Diagram {diagram.index} — {diagram.kind}",
        "",
        f"- source layout: none (Mermaid is layout-free); direction: {diagram.direction}",
        *counts,
    ]
    if diagram.meta:
        out.append("- meta: " + "; ".join(f"{k}: {cell(v)}" for k, v in diagram.meta.items()))
    styles, clicks = (diagram.discarded[key] for key in ("style_directives", "click_handlers"))
    if styles or clicks:
        out.append(f"- discarded: {styles} style directives, {clicks} click handlers")
    if lines := diagram.unsupported_lines:
        more = f" … +{len(lines) - 12} more" if len(lines) > 12 else ""
        out.append(f"- unsupported (not in IR; ledger each): {len(lines)} statement(s) at line(s) "
                   + ", ".join(map(str, lines[:12])) + more)
    if diagram.fragments:
        out.append("- fragments: " + ", ".join(
            f"{frame['kind']}({escape_markdown(frame['label'] or 'unlabeled')})"
            for frame in diagram.fragments))
    if diagram.notes:
        out.append(f"- notes: {listed(diagram.notes[:6], '; ')}")
    return out + finding_lines(info)


def digest(path: Path, blocks: list[SourceBlock], selected: list[Diagram], max_rows: int) -> str:
    out = [f"# Mermaid IR — {path.name}", "", block_list(blocks, selected, parse_block)]
    for diagram in selected:
        out += _summary(diagram)
        out += graph_tables(diagram.nodes, diagram.edges, max_rows)
    out.append("")
    return "\n".join(out)


def _record(diagram: Diagram) -> dict[str, Any]:
    head = ("index", "kind", "source_line", "direction")
    body = ("meta", "discarded", "unsupported_lines", "fragments", "notes")
    return {
        **{key: getattr(diagram, key) for key in head},
        "analysis": analyze(diagram),
        **{key: getattr(diagram, key) for key in body},
        "nodes": [asdict(node) for node in diagram.nodes],
        "edges": [asdict(edge) for edge in diagram.edges],
    }


def to_json(path: Path, blocks: list[SourceBlock], selected: list[Diagram]) -> str:
    return graph_json(path, len(blocks), [_record(diagram) for diagram in selected])


def main(argv: list[str] | None = None) -> int:
    try:
        run_text_import(
            argv,
            description="Extract a normalized intermediate representation (IR) from Mermaid text.",
            file_help=".mmd, .mermaid, or Markdown with mermaid fences",
            load=load_blocks, parse=parse_block, digest=digest, to_json=to_json,
            reason=lambda error: error)
    except ExtractError as error:
        print(f"mermaid_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    return 0


if __name__ == "__main__":
    configure_stdout_utf8()
    raise SystemExit(main())
