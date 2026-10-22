#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from Mermaid text.

Trust boundary: this program parses bounded text. It never evaluates, renders,
fetches, or executes Mermaid, JavaScript, URLs, directives, or label content.
Every label and directive value is untrusted data. Click targets and styling are
counted and discarded; retained labels are emitted only as inert text.

Supported grammars are flowchart/graph, sequenceDiagram, stateDiagram (legacy
header) and stateDiagram-v2, erDiagram, gantt, classDiagram, quadrantChart,
timeline, journey, kanban, sankey, treemap, radar-beta, xychart, mindmap, the C4
family, architecture-beta, and pie. Statements the gantt, classDiagram,
quadrantChart, and newer record/chart parsers do not model are counted with
their line numbers for the fidelity ledger instead of being silently dropped.
Inputs may be .mmd, .mermaid, or Markdown files containing fenced ``mermaid``
blocks.

Usage:
    python3 mermaid_extract.py <file> [--diagram N|all] [--json]
                               [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, unsupported, malformed, or over limits.
"""

from __future__ import annotations

import argparse
import csv
import html
import html.entities
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, NoReturn


MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_NODES = 2000
MAX_EDGES = 5000
# One logical flowchart statement, whether it spans lines or shares a line
# with others. Real statements are a few hundred characters at most; the cap
# keeps per-statement parsing work bounded.
MAX_STATEMENT_CHARS = 4096
SUPPORTED_KINDS = (
    "flowchart, sequenceDiagram, stateDiagram(-v2), erDiagram, gantt, "
    "classDiagram, quadrantChart, timeline, journey, kanban, sankey, treemap, "
    "radar-beta, xychart, mindmap, C4*, architecture-beta, pie, gitGraph"
)
UNSUPPORTED_KINDS = {
    "requirementdiagram",
    "block",
    "block-beta",
    "packet",
    "packet-beta",
    "zenuml",
}
# Drawable-node and edge ceilings per grammar, taken from the target type's
# complexity budget; every other grammar keeps the generic 9-node/12-edge one.
BUDGETS = {
    "gantt": (12, 12),
    "classDiagram": (7, 8),
    "quadrantChart": (12, 12),
    "kanban": (12, 12),
    "sankey": (8, 12),
    "treemap-beta": (8, 12),
    "radar-beta": (5, 12),
    "pie": (8, 12),
}
DEFAULT_BUDGET = (9, 12)
MARKDOWN_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
MERMAID_SUFFIXES = {".mmd", ".mermaid"}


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
    direction: str = "TD"
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    fragments: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    unsupported_lines: list[int] = field(default_factory=list)
    discarded: dict[str, int] = field(
        default_factory=lambda: {
            "style_directives": 0,
            "click_handlers": 0,
            "unsupported_statements": 0,
        }
    )
    _nodes_by_id: dict[str, Node] = field(default_factory=dict, init=False, repr=False)
    _state_descriptions: dict[str, list[str]] = field(default_factory=dict, init=False, repr=False)

    @property
    def node_map(self) -> dict[str, Node]:
        return self._nodes_by_id

    def add_node(
        self,
        node_id: str,
        label: str = "",
        shape: str = "rect",
        parent: str | None = None,
        container: bool = False,
    ) -> Node:
        existing = self._nodes_by_id.get(node_id)
        if existing is not None:
            if label and (label != node_id or existing.label == existing.id):
                existing.label = label
                if label != node_id:
                    self._state_descriptions.pop(node_id, None)
            if shape != "rect" or not existing.shape:
                existing.shape = shape
            if parent is not None and existing.parent is None:
                existing.parent = parent
                existing.depth = self._depth_for(parent)
                self._attach(parent, node_id)
            existing.container = existing.container or container
            return existing
        if len(self.nodes) >= MAX_NODES:
            _fail(f"node limit exceeded (max {MAX_NODES})")
        node = Node(
            id=node_id,
            label=label or node_id,
            shape=shape,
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

    def add_edge(
        self,
        source: str,
        target: str,
        label: str = "",
        style: str = "solid",
        arrowhead: str = "arrow",
        bidirectional: bool = False,
        undirected: bool = False,
    ) -> Edge:
        if len(self.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        edge = Edge(
            id=f"e{len(self.edges) + 1}",
            source=source,
            target=target,
            label=label,
            style=style,
            arrowhead=arrowhead,
            bidirectional=bidirectional,
            undirected=undirected,
            order=len(self.edges) + 1,
        )
        self.edges.append(edge)
        return edge


@dataclass
class SourceBlock:
    index: int
    text: str
    source_line: int


# Mermaid's own entity codes: `#59;` (decimal), `#x3B;` (hex) and `#quot;`
# (named). They become HTML references so `html.unescape` decodes them.
MERMAID_ENTITY = re.compile(r"(?<!&)#(\d{1,7}|x[0-9A-Fa-f]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")


def _mermaid_entity(match: re.Match[str]) -> str:
    code = match.group(1)
    if code[0].isdigit() or (code[0] == "x" and len(code) > 1 and all(c in "0123456789abcdefABCDEF" for c in code[1:])):
        return f"&#{code};"
    return f"&{code};" if f"{code};" in html.entities.html5 else match.group(0)


def clean_label(value: str) -> str:
    """Flatten Mermaid label markup without interpreting it."""
    text = value.strip()
    markdown = len(text) >= 2 and text[0] == text[-1] == "`"
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`":
        text = text[1:-1]
    if len(text) >= 2 and text.startswith("`") and text.endswith("`"):
        markdown, text = True, text[1:-1]
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = MERMAID_ENTITY.sub(_mermaid_entity, text)
    text = html.unescape(text)
    if markdown:
        # Only a "`markdown string`" label is Markdown; in a plain label
        # `*x*` or `snake_case_name` is literal text.
        text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
        text = re.sub(r"__(.*?)__", r"\1", text)
        text = re.sub(r"(?<!\w)[*_](.*?)[*_](?!\w)", r"\1", text)
    text = text.replace("\\\"", '"').replace("\\'", "'")
    return "\n".join(part.strip() for part in text.splitlines()).strip()


def _read_bounded(path: Path) -> str:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)
    except OSError as error:
        _fail(f"{path}: {error}")
    if len(data) > MAX_SOURCE_BYTES:
        _fail(
            f"source exceeds the {MAX_SOURCE_BYTES // (1024 * 1024)} MiB limit"
        )
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        _fail(f"{path.name}: source is not valid UTF-8 text")


def load_blocks(path: Path) -> list[SourceBlock]:
    suffix = path.suffix.casefold()
    if suffix not in MERMAID_SUFFIXES | MARKDOWN_SUFFIXES:
        _fail(f"{path.name}: not a Mermaid file")
    source = _read_bounded(path)
    if suffix in MERMAID_SUFFIXES:
        return [SourceBlock(0, source, 1)]

    blocks: list[SourceBlock] = []
    lines = source.splitlines()
    start: int | None = None
    fence = ""
    content: list[str] = []
    for line_number, line in enumerate(lines, 1):
        if start is None:
            match = re.match(r"^\s*(`{3,}|~{3,})\s*mermaid\s*$", line, re.I)
            if match:
                start = line_number + 1
                fence = match.group(1)
                content = []
            continue
        if re.match(rf"^\s*{re.escape(fence[0])}{{{len(fence)},}}\s*$", line):
            blocks.append(SourceBlock(len(blocks), "\n".join(content), start))
            start = None
            fence = ""
            content = []
        else:
            content.append(line)
    if start is not None:
        _fail(f"{path.name}: unterminated mermaid fence starting at line {start - 1}")
    if not blocks:
        _fail(f"{path.name}: no fenced mermaid block found")
    return blocks


FRONTMATTER_MAX_LINES = 40


def _frontmatter_end(lines: list[str]) -> int:
    """Return the last line index of a leading `---` frontmatter block, or -1."""
    first = next(
        (index for index, line in enumerate(lines) if line.strip()),
        None,
    )
    if first is None or lines[first].strip() != "---":
        return -1
    limit = min(len(lines), first + FRONTMATTER_MAX_LINES + 1)
    for index in range(first + 1, limit):
        if lines[index].strip() == "---":
            return index
    return -1


def _prepared_lines(block: SourceBlock) -> list[tuple[int, str]]:
    prepared: list[tuple[int, str]] = []
    in_directive = False
    lines = block.text.splitlines()
    frontmatter_end = _frontmatter_end(lines)
    for offset, raw in enumerate(lines):
        line_number = block.source_line + offset
        stripped = raw.strip()
        if offset <= frontmatter_end:
            # Mermaid's `--- title: ... ---` frontmatter is source config; the
            # redraw discards it the same way it discards `%%{init}%%`.
            prepared.append((line_number, ""))
            continue
        if in_directive:
            if "}%%" in stripped:
                in_directive = False
            prepared.append((line_number, ""))
            continue
        if stripped.startswith("%%{"):
            if "}%%" not in stripped:
                in_directive = True
            prepared.append((line_number, ""))
            continue
        if stripped.startswith("%%"):
            prepared.append((line_number, ""))
            continue
        prepared.append((line_number, raw.rstrip()))
    return prepared


def _kind_and_direction(
    lines: list[tuple[int, str]],
) -> tuple[str, str, int]:
    for position, (line_number, raw) in enumerate(lines):
        text = raw.strip()
        if not text:
            continue
        match = re.match(r"^(flowchart|graph)\s+(TD|TB|LR|RL|BT)\b", text, re.I)
        if match:
            return "flowchart", match.group(2).upper(), position
        if re.match(r"^sequenceDiagram\b", text, re.I):
            return "sequenceDiagram", "LR", position
        # The legacy `stateDiagram` header shares the v2 grammar (Mermaid only
        # swaps renderers), so both parse and route as one kind.
        if re.match(r"^stateDiagram(?:-v2)?(?![\w-])", text, re.I):
            return "stateDiagram-v2", "TD", position
        if re.match(r"^erDiagram\b", text, re.I):
            return "erDiagram", "TD", position
        if re.match(r"^gantt\b", text, re.I):
            return "gantt", "LR", position
        if re.match(r"^classDiagram(?:-v2)?\b", text, re.I):
            return "classDiagram", "TD", position
        if re.match(r"^quadrantChart\b", text, re.I):
            return "quadrantChart", "none", position
        for pattern, kind, direction in HEADERS:
            if re.match(rf"^{pattern}(?![\w-])", text, re.I):
                return kind, direction, position
        token = text.split(maxsplit=1)[0]
        if token.casefold() in UNSUPPORTED_KINDS:
            _fail(
                f"unsupported diagram kind: `{token}` (supported: {SUPPORTED_KINDS})"
            )
        _fail(f"not a Mermaid file at line {line_number}")
    _fail("not a Mermaid file")


def _top_level_mask(text: str) -> str:
    """Keep top-level syntax positions and blank quoted/bracketed content."""
    output = list(text)
    stack: list[str] = []
    quote: str | None = None
    escaped = False
    pairs = {"]": "[", ")": "(", "}": "{"}
    for index, character in enumerate(text):
        if quote is not None:
            output[index] = " "
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in "\"'`":
            quote = character
            output[index] = " "
            continue
        if character in "[({":
            stack.append(character)
            output[index] = " "
            continue
        if character in "])}":
            if stack and stack[-1] == pairs[character]:
                stack.pop()
            output[index] = " "
            continue
        if stack:
            output[index] = " "
    return "".join(output)


def _split_top_level(text: str, delimiter: str) -> list[str]:
    mask = _top_level_mask(text)
    parts: list[str] = []
    start = 0
    for index, character in enumerate(mask):
        if character == delimiter:
            parts.append(text[start:index])
            start = index + 1
    parts.append(text[start:])
    return parts


def _statement_complete(text: str) -> bool:
    """Return whether quotes and node delimiters close within a statement."""
    stack: list[str] = []
    quote: str | None = None
    escaped = False
    pairs = {"]": "[", ")": "(", "}": "{"}
    for character in text:
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in "\"'`":
            quote = character
        elif character in "[({":
            stack.append(character)
        elif character in "])}":
            if stack and stack[-1] == pairs[character]:
                stack.pop()
    return quote is None and not stack


def _statement_too_long(line_number: int) -> NoReturn:
    _fail(
        f"statement at line {line_number} exceeds the "
        f"{MAX_STATEMENT_CHARS}-character limit"
    )


def _logical_statements(
    lines: list[tuple[int, str]],
) -> list[tuple[int, str]]:
    """Join multiline Mermaid strings before parsing semicolon statements."""
    logical: list[tuple[int, str]] = []
    pending: list[str] = []
    start_line = 0
    for line_number, raw in lines:
        if not pending and not raw.strip():
            continue
        if not pending:
            start_line = line_number
        pending.append(raw)
        combined = "\n".join(pending)
        statements = _split_top_level(combined, ";")
        complete = _statement_complete(combined)
        # Everything before the last top-level semicolon is finished even while
        # a quote or bracket after it stays open, so only that open statement is
        # carried to the next line. Each statement is bounded on its own, and
        # the open one is bounded before the next line joins and rescans it.
        for statement in statements if complete else statements[:-1]:
            if len(statement) > MAX_STATEMENT_CHARS:
                _statement_too_long(start_line)
            logical.append((start_line, statement))
        if complete:
            pending = []
            continue
        if len(statements[-1]) > MAX_STATEMENT_CHARS:
            _statement_too_long(start_line)
        pending = [statements[-1]]
    if pending:
        _fail(f"unterminated statement at line {start_line}")
    return logical


SHAPE_FOR_DELIMITERS = (
    ("(((", ")))", "circle"),
    ("((", "))", "circle"),
    ("([", "])", "stadium"),
    ("{{", "}}", "hexagon"),
    ("[(", ")]", "cylinder"),
    ("[[", "]]", "subroutine"),
    ("[/", "/]", "parallelogram"),
    ("[\\", "\\]", "parallelogram"),
    ("[/", "\\]", "trapezoid"),
    ("[\\", "/]", "trapezoid"),
    ("[", "]", "rect"),
    ("(", ")", "round"),
    ("{", "}", "rhombus"),
    (">", "]", "asymmetric"),
)

EXPANDED_SHAPE_FAMILIES = {
    "rect": "rect",
    "rectangle": "rect",
    "proc": "rect",
    "process": "rect",
    "rounded": "round",
    "event": "round",
    "stadium": "stadium",
    "pill": "stadium",
    "terminal": "stadium",
    "circle": "circle",
    "circ": "circle",
    "sm-circ": "circle",
    "small-circle": "circle",
    "start": "circle",
    "dbl-circ": "circle",
    "double-circle": "circle",
    "fr-circ": "circle",
    "framed-circle": "circle",
    "stop": "circle",
    "cyl": "cylinder",
    "cylinder": "cylinder",
    "database": "cylinder",
    "db": "cylinder",
    "h-cyl": "cylinder",
    "horizontal-cylinder": "cylinder",
    "lin-cyl": "cylinder",
    "lined-cylinder": "cylinder",
    "diam": "rhombus",
    "decision": "rhombus",
    "diamond": "rhombus",
    "question": "rhombus",
    "hex": "hexagon",
    "hexagon": "hexagon",
    "prepare": "hexagon",
    "fr-rect": "subroutine",
    "framed-rectangle": "subroutine",
    "subproc": "subroutine",
    "subprocess": "subroutine",
    "subroutine": "subroutine",
    "lean-r": "parallelogram",
    "lean-l": "parallelogram",
    "in-out": "parallelogram",
    "lean-right": "parallelogram",
    "lean-left": "parallelogram",
    "out-in": "parallelogram",
    "trap-t": "trapezoid",
    "trap-b": "trapezoid",
    "trapezoid": "trapezoid",
    "inv-trapezoid": "trapezoid",
    "manual": "trapezoid",
    "priority": "trapezoid",
}


def classify_shape(expression: str) -> str:
    """Return the normalized Mermaid shape family for a node suffix."""
    for opening, closing, shape in SHAPE_FOR_DELIMITERS:
        if expression.startswith(opening) and expression.endswith(closing):
            return shape
    return "rect"


def _strip_class_suffix(text: str) -> str:
    """Drop Mermaid's `:::class` attachment; source styling is discarded."""
    mask = _top_level_mask(text)
    index = mask.find(":::")
    if index == -1:
        return text
    end = index + 3
    while end < len(text) and (text[end].isalnum() or text[end] in "_-"):
        end += 1
    return (text[:index] + text[end:]).strip()


def _parse_expanded_attributes(text: str) -> tuple[str, str] | None:
    """Normalize Mermaid v11.3+ ``@{ ... }`` node attributes.

    Only semantic label/shape data crosses the trust boundary. Image URLs,
    registered icon names, dimensions, and renderer configuration are dropped.
    """
    if not text.startswith("@{") or not text.endswith("}"):
        return None
    values: dict[str, str] = {}
    for raw_attribute in _split_top_level(text[2:-1], ","):
        key, separator, raw_value = raw_attribute.partition(":")
        if not separator:
            continue
        key = key.strip().casefold()
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", key):
            continue
        values[key] = clean_label(raw_value)
    shape_name = values.get("shape", "").casefold()
    if not shape_name:
        if "img" in values:
            shape_name = "image"
        elif "icon" in values:
            shape_name = "icon"
        else:
            shape_name = "rect"
    if not re.fullmatch(r"[a-z][a-z0-9-]*", shape_name):
        shape_name = "rect"
    shape = EXPANDED_SHAPE_FAMILIES.get(shape_name, shape_name)
    return values.get("label", ""), shape


def _parse_node_expression(expression: str) -> tuple[str, str, str] | None:
    text = _strip_class_suffix(expression.strip().rstrip(";").strip())
    if not text:
        return None
    match = re.match(r"^([\w.:-]+)", text, re.UNICODE)
    if match is None:
        return None
    node_id = match.group(1)
    rest = text[match.end() :].strip()
    if not rest:
        return node_id, node_id, "rect"
    expanded = _parse_expanded_attributes(rest)
    if expanded is not None:
        label, shape = expanded
        return node_id, label or node_id, shape
    for opening, closing, _shape in SHAPE_FOR_DELIMITERS:
        if rest.startswith(opening) and rest.endswith(closing):
            label = rest[len(opening) : len(rest) - len(closing)]
            return node_id, clean_label(label), classify_shape(rest)
    return None


@dataclass
class _Operator:
    start: int
    end: int
    label: str
    style: str
    arrowhead: str
    bidirectional: bool = False
    undirected: bool = False


def _operator_style(token: str) -> tuple[str, str, bool, bool]:
    style = "dashed" if "." in token else "thick" if "=" in token else "solid"
    arrowhead = "cross" if token.endswith("x") else "circle" if token.endswith("o") else "arrow"
    undirected = ">" not in token and not token.endswith(("x", "o"))
    bidirectional = (
        token.startswith("<") and token.endswith(">")
    ) or (token.startswith(("x", "o")) and token.endswith(("x", "o")))
    return style, arrowhead, bidirectional, undirected


def _edge_operators(text: str) -> list[_Operator]:
    mask = _top_level_mask(text)
    operators: list[_Operator] = []
    occupied: list[tuple[int, int]] = []

    # Labeled links carry the label between the opening and closing operator:
    # `A-- text -->B`, `A-. retry .-> B`, `A== critical ==> B`, and the
    # undirected forms of each. The compact form drops the spaces —
    # `B--yes-->C` — and may retain a left arrow/circle/cross marker, as in
    # `A<--yes-->B` or `A o--yes--o B`. The spaced form consumes exactly one
    # whitespace character next to each operator; any further padding falls
    # inside the label span, which `clean_label` strips, so the operator
    # boundaries are never ambiguous. For the dash and equals forms, the
    # compact label may not contain whitespace, and the operator characters
    # themselves may not open one (keeping `A----->B` unlabeled and
    # `A --o B --> C` two separate links). The dotted form's closing operator
    # always opens with a literal `.`, which a dash/equals label can't
    # produce, so its compact label may contain internal whitespace (as in
    # `A-.next candidate.->B`) without that ambiguity.
    text_edge = re.compile(
        r"(?P<opening>"
        r"<(?:--|==)"
        r"|(?<![\w.:-])[xo](?:--|==)"
        r"|(?:--|==)"
        r")"
        r"(?:\s(?P<spaced>.+?)\s|(?![-=.\s])(?P<compact>[^\s|<>]+?))"
        r"(?P<closing>-{2,}>|--[xo]|=+>|={2,}|-{3,})"
    )
    dotted_edge = re.compile(
        r"(?P<opening>"
        r"<-\."
        r"|(?<![\w.:-])[xo]-\."
        r"|-\."
        r")"
        r"(?:\s(?P<spaced>.+?)\s|(?![-=.\s])(?P<compact>[^\n|<>]+?))"
        r"(?P<closing>\.-+[>xo]|\.-+)"
    )
    trailing_operator = re.compile(
        r"(?:\.-+[>xo]|\.-+|-{2,}>|--[xo]|=+>|={2,}|-{3,})"
        r"(?:\|[^|\n]*\|)?\s*$"
    )
    for edge_pattern in (text_edge, dotted_edge):
        for match in edge_pattern.finditer(mask):
            opening = match.group("opening")
            operator_start = match.start()
            if opening.startswith(("x", "o")):
                prefix = mask[:operator_start]
                if not prefix.strip() or trailing_operator.search(prefix):
                    # Here x/o is the endpoint before a regular opening
                    # operator, not a left marker: `x--yes-->B` or
                    # `A-->x--go-->B`.
                    operator_start += 1
                    opening = opening[1:]
            token = opening + match.group("closing")
            style, arrowhead, bidirectional, undirected = _operator_style(token)
            # Read the label from the whole span between the operators rather
            # than from the matched group. The mask blanks quoted spans, so a
            # quoted label — `A-- "text" -->B` — leaves the spaced group
            # nothing but blanks to settle on, and slicing that group returns
            # a stray quote instead of the text. `clean_label` strips the
            # padding and quotes.
            operators.append(
                _Operator(
                    operator_start,
                    match.end(),
                    clean_label(text[match.end("opening") : match.start("closing")]),
                    style,
                    arrowhead,
                    bidirectional,
                    undirected,
                )
            )
            occupied.append((operator_start, match.end()))

    pattern = re.compile(
        r"[xo][-=.]+[xo]|<[-=.]+>|-+\.-+>|=+>|-+(?:>|x|o)|-+\.-+|={3,}|-{3,}"
    )
    for match in pattern.finditer(mask):
        if any(start <= match.start() < end for start, end in occupied):
            continue
        token = match.group()
        end = match.end()
        label = ""
        if end < len(text) and text[end] == "|":
            close = text.find("|", end + 1)
            if close != -1:
                label = clean_label(text[end + 1 : close])
                end = close + 1
        style, arrowhead, bidirectional, undirected = _operator_style(token)
        operators.append(
            _Operator(
                match.start(), end, label, style, arrowhead, bidirectional, undirected
            )
        )
        occupied.append((match.start(), end))
    return sorted(operators, key=lambda operator: operator.start)


def _endpoint_group(
    diagram: Diagram, text: str, parent: str | None
) -> list[str] | None:
    identifiers: list[str] = []
    for raw in _split_top_level(text.strip(), "&"):
        parsed = _parse_node_expression(raw)
        if parsed is None:
            return None
        node_id, label, shape = parsed
        diagram.add_node(node_id, label, shape, parent)
        identifiers.append(node_id)
    return identifiers or None


STYLE_DIRECTIVES = ("style ", "classDef ", "class ", "linkStyle ")


def _discard_nonsemantic(diagram: Diagram, text: str) -> bool:
    lowered = text.casefold()
    if any(lowered.startswith(prefix.casefold()) for prefix in STYLE_DIRECTIVES):
        diagram.discarded["style_directives"] += 1
        return True
    if lowered.startswith("click "):
        diagram.discarded["click_handlers"] += 1
        return True
    return False


def _parse_flowchart(
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
) -> None:
    containers: list[str] = []
    for line_number, raw in _logical_statements(lines[header_position + 1 :]):
        text = raw.strip()
        if not text:
            continue
        lowered = text.casefold()
        if _discard_nonsemantic(diagram, text):
            continue
        if lowered.startswith("direction "):
            if not containers:
                direction = text.split(maxsplit=1)[1].upper()
                if direction in {"TD", "TB", "LR", "RL", "BT"}:
                    diagram.direction = direction
            continue
        if lowered.startswith("subgraph "):
            spec = text.split(maxsplit=1)[1].strip()
            parsed = _parse_node_expression(spec)
            if parsed is None:
                generated = f"subgraph-{len([node for node in diagram.nodes if node.container]) + 1}"
                node_id, label = generated, clean_label(spec)
            else:
                node_id, label, _shape = parsed
            parent = containers[-1] if containers else None
            diagram.add_node(node_id, label, "container", parent, container=True)
            containers.append(node_id)
            continue
        if lowered == "end":
            if containers:
                containers.pop()
            continue

        operators = _edge_operators(text)
        parent = containers[-1] if containers else None
        if operators:
            segments: list[str] = []
            cursor = 0
            for operator in operators:
                segments.append(text[cursor : operator.start])
                cursor = operator.end
            segments.append(text[cursor:])
            if len(segments) != len(operators) + 1:
                _fail(f"malformed edge at line {line_number}")
            groups = [_endpoint_group(diagram, segment, parent) for segment in segments]
            if any(group is None for group in groups):
                _fail(f"malformed edge at line {line_number}")
            valid_groups = [group for group in groups if group is not None]
            for index, operator in enumerate(operators):
                for source in valid_groups[index]:
                    for target in valid_groups[index + 1]:
                        diagram.add_edge(
                            source,
                            target,
                            operator.label,
                            operator.style,
                            operator.arrowhead,
                            operator.bidirectional,
                            operator.undirected,
                        )
            continue
        if re.search(r"(?:--|==|-.).*?(?:>|x|o|-)", _top_level_mask(text)):
            _fail(f"malformed edge at line {line_number}")
        parsed = _parse_node_expression(text)
        if parsed is not None:
            node_id, label, shape = parsed
            diagram.add_node(node_id, label, shape, parent)


def _parse_sequence(
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
) -> None:
    fragment_stack: list[dict[str, Any]] = []
    participant_re = re.compile(
        r"^(?:create\s+)?(participant|actor)\s+"
        r"(?:\"([^\"]+)\"|'([^']+)'|([\w.:-]+))"
        r"(?:\s+as\s+(.+))?$",
        re.I,
    )
    # Endpoints may be bare ids or multi-word names introduced by a quoted
    # `participant "Alice Smith"` declaration; the lazy id keeps `A-->>B`
    # from swallowing dashes into the source.
    message_re = re.compile(
        r"^([\w.:-]+?(?: [\w.:-]+)*?)(?:\(\))?\s*"
        r"(<<--?>>|--?>>|--?>|--?\)|--?x)"
        r"\s*[+-]?\s*(?:\(\))?([\w.:-]+?(?: [\w.:-]+)*?)\s*:\s*(.*)$"
    )
    for line_number, raw in lines[header_position + 1 :]:
        text = raw.strip()
        if not text:
            continue
        lowered = text.casefold()
        if _discard_nonsemantic(diagram, text):
            continue
        participant = participant_re.match(text)
        if participant:
            kind = participant.group(1).casefold()
            quoted = participant.group(2) or participant.group(3)
            bare = participant.group(4)
            alias = participant.group(5)
            if quoted is not None:
                # `participant "Alice Smith" as A` — messages use the alias,
                # the quoted string is the display name.
                node_id = alias or quoted
                label = quoted
            else:
                # `participant A as Alice` — the bare token is the id.
                node_id = bare
                label = alias or bare
            diagram.add_node(
                node_id,
                clean_label(label),
                "actor" if kind == "actor" else "lifeline",
            )
            continue
        fragment = re.match(r"^(alt|opt|loop|par|critical|break)\b\s*(.*)$", text, re.I)
        if fragment:
            entry = {
                "kind": fragment.group(1).casefold(),
                "label": clean_label(fragment.group(2)),
                "line": line_number,
                "depth": len(fragment_stack),
                "regions": [],
            }
            diagram.fragments.append(entry)
            fragment_stack.append(entry)
            continue
        region = re.match(r"^(else|and|option)\b\s*(.*)$", text, re.I)
        if region and fragment_stack:
            fragment_stack[-1]["regions"].append(clean_label(region.group(2)))
            continue
        if lowered == "end":
            if fragment_stack:
                fragment_stack.pop()
            continue
        if lowered.startswith(("activate ", "deactivate ", "+", "-")):
            continue
        if lowered.startswith("note "):
            _, separator, note = text.partition(":")
            diagram.notes.append(clean_label(note if separator else text[5:]))
            continue
        message = message_re.match(text)
        if message:
            source, token, target, label = message.groups()
            # Auto-add endpoints only when undeclared, so an earlier
            # `actor`/`participant` declaration keeps its shape and label.
            for endpoint in (source, target):
                if endpoint not in diagram.node_map:
                    diagram.add_node(endpoint, endpoint, "lifeline")
            if token.endswith("x"):
                arrowhead = "cross"
            elif token.endswith(")"):
                arrowhead = "async"
            elif token.endswith(">>"):
                arrowhead = "arrow"
            else:  # `->` / `-->` are open arrows with no arrowhead
                arrowhead = "none"
            diagram.add_edge(
                source,
                target,
                clean_label(label),
                "dashed"
                if token.startswith("--") or token.startswith("<<--")
                else "solid",
                arrowhead,
                bidirectional=token.startswith("<<"),
                undirected=arrowhead == "none",
            )
            continue
        if re.search(r"<<--?>>|--?>>|--?>|--?\)|--?x", text):
            _fail(f"malformed edge at line {line_number}")


def _state_endpoint(
    diagram: Diagram,
    token: str,
    role: str,
    parent: str | None,
) -> str | None:
    value = _strip_class_suffix(token.strip())
    if value == "[*]":
        prefix = "start" if role == "source" else "end"
        count = sum(node.id.startswith("__" + prefix) for node in diagram.nodes)
        node_id = f"__{prefix}_{count + 1}"
        diagram.add_node(node_id, f"[{prefix}]", prefix, parent)
        return node_id
    parsed = _parse_node_expression(value)
    if parsed is None:
        return None
    node_id, label, shape = parsed
    diagram.add_node(node_id, label, "state" if shape == "rect" else shape, parent)
    return node_id


def _parse_state(
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
) -> None:
    containers: list[str] = []
    descriptions: dict[str, list[str]] = {}
    pending_descriptions = diagram._state_descriptions
    for line_number, raw in lines[header_position + 1 :]:
        text = raw.strip()
        if not text:
            continue
        if _discard_nonsemantic(diagram, text):
            continue
        if text == "}":
            if containers:
                containers.pop()
            continue
        parent = containers[-1] if containers else None
        direction_match = re.match(r"^direction\s+(TD|TB|LR|RL|BT)$", text, re.I)
        if direction_match and not containers:
            diagram.direction = direction_match.group(1).upper()
            continue
        composite = re.match(r"^state\s+([\w.:-]+)\s*\{$", text, re.I)
        if composite:
            node_id = composite.group(1)
            diagram.add_node(node_id, node_id, "container", parent, container=True)
            containers.append(node_id)
            continue
        alias = re.match(r'^state\s+"(.*?)"\s+as\s+([\w.:-]+)\s*(\{)?$', text, re.I)
        if alias:
            label, node_id, opening = alias.groups()
            diagram.add_node(node_id, clean_label(label), "container" if opening else "state", parent, container=bool(opening))
            # A renaming alias discards earlier descriptions; later ones build on it.
            if node_id not in pending_descriptions:
                descriptions.pop(node_id, None)
            if opening:
                containers.append(node_id)
            continue
        stereotype = re.match(
            r"^state\s+([\w.:-]+)\s+<<(fork|join|choice)>>$", text, re.I
        )
        if stereotype:
            diagram.add_node(
                stereotype.group(1), stereotype.group(1), stereotype.group(2).casefold(), parent
            )
            continue
        if "-->" in text:
            source_text, target_text = text.split("-->", 1)
            label = ""
            label_separator = re.search(r"(?<!:):(?!:)", target_text)
            if label_separator:
                label = target_text[label_separator.end() :]
                target_text = target_text[: label_separator.start()]
            source = _state_endpoint(diagram, source_text, "source", parent)
            target = _state_endpoint(diagram, target_text, "target", parent)
            if source is None or target is None:
                _fail(f"malformed edge at line {line_number}")
            diagram.add_edge(source, target, clean_label(label))
            continue
        description = re.match(r"^([A-Za-z_][\w.-]*)\s*:\s*(.+)$", text)
        if description:
            node_id, label = description.group(1), clean_label(description.group(2))
            if node_id not in descriptions:
                existing = diagram.node_map.get(node_id)
                descriptions[node_id] = [existing.label] if existing and existing.label != node_id else []
            descriptions[node_id].append(label)
            diagram.add_node(node_id, label, "state", parent)
            pending_descriptions[node_id] = descriptions[node_id]
            continue
        plain = re.match(r"^state\s+([\w.:-]+)$", text, re.I)
        if plain:
            diagram.add_node(plain.group(1), plain.group(1), "state", parent)

    # Materialize each accumulated label once; later explicit aliases still win.
    for node_id, parts in pending_descriptions.items():
        label = "\n".join(parts)
        if label:
            diagram.node_map[node_id].label = label
    pending_descriptions.clear()


def _parse_er(
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
) -> None:
    current: Node | None = None
    relationship = re.compile(
        r"^([A-Za-z_][\w.-]*)\s+(\S*(?:--|\.\.)\S*)\s+"
        r"([A-Za-z_][\w.-]*)\s*(?::\s*(.*))?$"
    )
    for line_number, raw in lines[header_position + 1 :]:
        text = raw.strip()
        if not text:
            continue
        if _discard_nonsemantic(diagram, text):
            continue
        if text == "}":
            current = None
            continue
        direction_match = re.match(r"^direction\s+(TD|TB|LR|RL|BT)$", text, re.I)
        if direction_match and current is None:
            diagram.direction = direction_match.group(1).upper()
            continue
        entity = re.match(r"^([A-Za-z_][\w.-]*)\s*\{$", text)
        if entity:
            current = diagram.add_node(entity.group(1), entity.group(1), "table")
            continue
        if current is not None:
            current.fields.append(clean_label(text))
            continue
        edge = relationship.match(text)
        if edge:
            source, cardinality, target, relationship_label = edge.groups()
            diagram.add_node(source, source, "table")
            diagram.add_node(target, target, "table")
            left, separator, right = cardinality.partition("--")
            if not separator:
                left, separator, right = cardinality.partition("..")
            label_parts = [f"{left} {separator} {right}".strip()]
            if relationship_label:
                label_parts.append(clean_label(relationship_label))
            diagram.add_edge(
                source,
                target,
                " · ".join(label_parts),
                "dashed" if separator == ".." else "solid",
                "cardinality",
                undirected=True,
            )
            continue
        if "--" in text or ".." in text:
            _fail(f"malformed edge at line {line_number}")


def _bounded_statements(
    lines: list[tuple[int, str]], header_position: int
) -> list[tuple[int, str]]:
    """Non-empty stripped lines after the header, each within the statement cap."""
    statements: list[tuple[int, str]] = []
    for line_number, raw in lines[header_position + 1 :]:
        text = raw.strip()
        if not text:
            continue
        if len(text) > MAX_STATEMENT_CHARS:
            _statement_too_long(line_number)
        statements.append((line_number, text))
    return statements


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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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
    diagram: Diagram, lines: list[tuple[int, str]], header_position: int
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


PARSERS = {
    "flowchart": _parse_flowchart,
    "sequenceDiagram": _parse_sequence,
    "stateDiagram-v2": _parse_state,
    "erDiagram": _parse_er,
    "gantt": _parse_gantt,
    "classDiagram": _parse_class,
    "quadrantChart": _parse_quadrant,
    "timeline": _parse_timeline,
    "journey": _parse_journey,
    "kanban": _parse_kanban,
    "sankey": _parse_sankey,
    "treemap-beta": _parse_treemap,
    "radar-beta": _parse_radar,
    "xychart": _parse_xychart,
    "mindmap": _parse_mindmap,
    "C4Context": _parse_c4,
    "C4Container": _parse_c4,
    "C4Component": _parse_c4,
    "C4Dynamic": _parse_c4,
    "C4Deployment": _parse_c4,
    "architecture-beta": _parse_architecture,
    "pie": _parse_pie,
    "gitGraph": _parse_gitgraph,
}


# Header pattern -> canonical kind and default direction, for the grammars added
# after the core seven. Aliases follow what Mermaid's own detectors accept.
HEADERS = (
    (r"timeline", "timeline", "LR"),
    (r"journey", "journey", "LR"),
    (r"kanban", "kanban", "LR"),
    (r"sankey(?:-beta)?", "sankey", "LR"),
    (r"treemap(?:-beta)?", "treemap-beta", "TD"),
    (r"radar-beta", "radar-beta", "none"),
    (r"xychart(?:-beta)?", "xychart", "TD"),
    (r"mindmap", "mindmap", "TD"),
    (r"C4Context", "C4Context", "TD"),
    (r"C4Container", "C4Container", "TD"),
    (r"C4Component", "C4Component", "TD"),
    (r"C4Dynamic", "C4Dynamic", "TD"),
    (r"C4Deployment", "C4Deployment", "TD"),
    (r"architecture-beta", "architecture-beta", "TD"),
    (r"pie", "pie", "none"),
    (r"gitGraph", "gitGraph", "LR"),
)
# Kinds whose IR is records rather than a graph; unconnected nodes are normal.
RECORD_KINDS = {
    "gantt",
    "quadrantChart",
    "timeline",
    "journey",
    "kanban",
    "treemap-beta",
    "radar-beta",
    "xychart",
    "pie",
}


def parse_block(block: SourceBlock) -> Diagram:
    lines = _prepared_lines(block)
    kind, direction, header_position = _kind_and_direction(lines)
    diagram = Diagram(block.index, kind, block.source_line, direction=direction)
    PARSERS[kind](diagram, lines, header_position)
    _finalize_degrees(diagram)
    return diagram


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
        if edge.source in adjacency and edge.target in adjacency:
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


def shape_family(shape: str) -> str:
    return "container" if shape == "container" else shape


def analyze(diagram: Diagram) -> dict[str, Any]:
    containers = [node for node in diagram.nodes if node.container or node.children]
    leaves = [node for node in diagram.nodes if not (node.container or node.children)]
    shapes: dict[str, int] = {}
    for node in diagram.nodes:
        family = shape_family(node.shape)
        shapes[family] = shapes.get(family, 0) + 1

    def name(node: Node) -> str:
        return node.label.replace("\n", " · ") or node.id

    hubs = [
        {"id": node.id, "label": name(node), "degree": node.in_degree + node.out_degree}
        for node in sorted(
            leaves,
            key=lambda item: (item.in_degree + item.out_degree, item.id),
            reverse=True,
        )[:5]
        if node.in_degree + node.out_degree > 0
    ]
    entry_points = [name(node) for node in leaves if node.out_degree and not node.in_degree]
    terminals = [name(node) for node in leaves if node.in_degree and not node.out_degree]
    # Gantt tasks, quadrant points, chart series and other records are complete
    # as they stand, so "unconnected" would wrongly mark them as droppable.
    orphans = (
        []
        if diagram.kind in RECORD_KINDS
        else [name(node) for node in leaves if not node.in_degree and not node.out_degree]
    )
    # A class diagram with no operations and no inheritance/realization is ER.
    uml_content = any(
        "(" in member for node in diagram.nodes for member in node.fields
    ) or any(edge.arrowhead in {"inheritance", "realization"} for edge in diagram.edges)
    candidates = {
        "flowchart": ["flowchart" if shapes.get("rhombus") else "architecture", "architecture"],
        "sequenceDiagram": ["sequence"],
        "stateDiagram-v2": ["state machine"],
        "erDiagram": ["ER / data model"],
        "gantt": ["gantt"],
        "classDiagram": ["UML class", "ER / data model"]
        if uml_content
        else ["ER / data model", "UML class"],
        "quadrantChart": ["quadrant"],
        "timeline": ["timeline"],
        "journey": ["user journey"],
        "kanban": ["kanban"],
        "sankey": ["Sankey"],
        "treemap-beta": ["treemap"],
        "radar-beta": ["radar"],
        "xychart": ["line" if shapes.get("line") and not shapes.get("bar") else "bar", "line"],
        "mindmap": ["tree", "nested"],
        "C4Context": ["architecture"],
        "C4Container": ["architecture"],
        "C4Component": ["architecture"],
        "C4Dynamic": ["architecture", "sequence"],
        "C4Deployment": ["deployment", "architecture"],
        "architecture-beta": ["architecture", "deployment"],
        "pie": ["bar"],
        "gitGraph": ["swimlane", "timeline"],
    }[diagram.kind]
    node_budget, edge_budget = BUDGETS.get(diagram.kind, DEFAULT_BUDGET)
    candidates = list(dict.fromkeys(candidates))
    collapsible = [
        {
            "id": node.id,
            "label": name(node),
            "children": len(node.children),
            "child_labels": [
                name(diagram.node_map[child])
                for child in node.children
                if child in diagram.node_map
            ][:8],
        }
        for node in containers
        if node.children
    ]
    collapsible.sort(key=lambda item: item["children"], reverse=True)
    drawable = len(leaves)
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
    """One header entry. A block that was not selected is parsed only to
    describe it, so a failure there is listed instead of ending the run."""
    diagram = next((item for item in selected if item.index == block.index), None)
    if diagram is None:
        try:
            diagram = parse_block(block)
        except ExtractError as error:
            return f"[{block.index}] unparsed: {_escape_markdown(str(error))}"
    return f"[{diagram.index}] {diagram.kind} ({len(diagram.nodes)}n/{len(diagram.edges)}e)"


def digest(
    path: Path,
    blocks: list[SourceBlock],
    selected: list[Diagram],
    max_rows: int,
) -> str:
    output = [f"# Mermaid IR — {path.name}", ""]
    output.append(
        f"{len(blocks)} diagram(s): "
        + ", ".join(_block_summary(block, selected) for block in blocks)
    )
    for diagram in selected:
        info = analyze(diagram)
        output.extend(
            [
                "",
                f"## Diagram {diagram.index} — {diagram.kind}",
                "",
                f"- source layout: none (Mermaid is layout-free); direction: {diagram.direction}",
                f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
                f"{info['containers']} containers, depth {info['max_depth']}",
                f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, "
                f"{info['edges_dangling']} dangling), cycle: {info['has_cycle']}",
                f"- shapes: {info['shapes']}",
                f"- type candidates: {', '.join(info['type_candidates'])}",
                f"- budget: nodes {'OVER' if info['over_node_budget'] else 'ok'} "
                f"(max {info['node_budget']}), "
                f"edges {'OVER' if info['over_edge_budget'] else 'ok'} "
                f"(max {info['edge_budget']})",
            ]
        )
        if diagram.meta:
            output.append(
                "- meta: "
                + "; ".join(
                    f"{key}: {_escape_table(value)}" for key, value in diagram.meta.items()
                )
            )
        if diagram.discarded["style_directives"] or diagram.discarded["click_handlers"]:
            output.append(
                f"- discarded: {diagram.discarded['style_directives']} style directives, "
                f"{diagram.discarded['click_handlers']} click handlers"
            )
        if diagram.unsupported_lines:
            shown = ", ".join(str(line) for line in diagram.unsupported_lines[:12])
            more = len(diagram.unsupported_lines) - 12
            output.append(
                f"- unsupported (not in IR; ledger each): "
                f"{len(diagram.unsupported_lines)} statement(s) at line(s) {shown}"
                + (f" … +{more} more" if more > 0 else "")
            )
        if diagram.fragments:
            fragments = ", ".join(
                f"{item['kind']}({_escape_markdown(item['label'] or 'unlabeled')})"
                for item in diagram.fragments
            )
            output.append(f"- fragments: {fragments}")
        if diagram.notes:
            output.append(
                f"- notes: {'; '.join(_escape_markdown(note) for note in diagram.notes[:6])}"
            )
        if info["hubs"]:
            output.append(
                "- hubs (focal candidates): "
                + ", ".join(
                    f"{_escape_markdown(hub['label'])}({hub['degree']})"
                    for hub in info["hubs"]
                )
            )
        if info["entry_points"]:
            output.append(
                f"- entry points: {', '.join(_escape_markdown(label) for label in info['entry_points'])}"
            )
        if info["terminals"]:
            output.append(
                f"- terminals: {', '.join(_escape_markdown(label) for label in info['terminals'])}"
            )
        if info["orphans"]:
            output.append(
                f"- unconnected: {', '.join(_escape_markdown(label) for label in info['orphans'])}"
            )
        if info["collapsible_groups"]:
            output.append("- collapsible groups (simplify here first):")
            for group in info["collapsible_groups"]:
                output.append(
                    f"  - {_escape_markdown(group['label'])} — {group['children']} children: "
                    + ", ".join(_escape_markdown(label) for label in group["child_labels"])
                )

        output.extend(
            [
                "",
                "### Nodes",
                "",
                "| id | label | shape | depth | parent | deg | fields |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        for node in diagram.nodes[:max_rows]:
            output.append(
                f"| {_escape_table(node.id)} | {_escape_table(node.label)} | {node.shape} | "
                f"{node.depth} | {node.parent or '-'} | {node.in_degree}/{node.out_degree} | "
                f"{_escape_table('; '.join(node.fields)) or '-'} |"
            )
        if len(diagram.nodes) > max_rows:
            output.append(
                f"| … | +{len(diagram.nodes) - max_rows} more (use --json) | | | | | |"
            )

        output.extend(
            [
                "",
                "### Edges",
                "",
                "| source | target | label | style |",
                "|---|---|---|---|",
            ]
        )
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
            output.append(
                f"| … | +{len(diagram.edges) - max_rows} more (use --json) | | |"
            )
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
                    "source_line": diagram.source_line,
                    "direction": diagram.direction,
                    "analysis": analyze(diagram),
                    "meta": diagram.meta,
                    "discarded": diagram.discarded,
                    "unsupported_lines": diagram.unsupported_lines,
                    "fragments": diagram.fragments,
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
    """Pick blocks before parsing, so a bad block fails only when selected."""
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
        print(f"mermaid_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help=".mmd, .mermaid, or Markdown with mermaid fences")
    parser.add_argument(
        "--diagram", help="diagram index or 'all' (default: first diagram)"
    )
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument(
        "--max-rows",
        type=int,
        default=40,
        help="rows per table in the Markdown digest (default 40)",
    )
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        _fail("--max-rows must be at least 1")

    path = Path(args.file)
    if not path.is_file():
        _fail(f"{path}: no such file")
    blocks = load_blocks(path)
    selected = [parse_block(block) for block in select_blocks(blocks, args.diagram)]
    output = (
        to_json(path, blocks, selected)
        if args.json
        else digest(path, blocks, selected, args.max_rows)
    )
    if args.out:
        try:
            Path(args.out).write_text(output, encoding="utf-8")
        except OSError as error:
            _fail(f"cannot write {args.out}: {error}")
        print(f"wrote {args.out} ({len(output)} bytes)")
    else:
        sys.stdout.write(output if output.endswith("\n") else output + "\n")
    return 0


if __name__ == "__main__":
    _configure_stdout_utf8()
    raise SystemExit(main())
