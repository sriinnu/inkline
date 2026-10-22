#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from PlantUML text.

Trust boundary: this program parses bounded text. It never runs PlantUML, Java,
or Graphviz, never renders, and never fetches or opens anything. Preprocessor
directives (`!include`, `!includeurl`, `!import`, `!define`, `!procedure`,
`!function`, `!theme`, `!if`, ...) are never followed or evaluated: each is
counted, its line goes to the fidelity ledger, and the body of a definition is
skipped. Every label, note, and link is untrusted data and is emitted only as
inert text; styling, skinparams, and links are counted and discarded.

`@startuml` blocks are classified the way PlantUML reads them, by content:
sequence, class (and entity), component, deployment, use case, state, activity
(new and legacy syntax, drawn as a flowchart), and C4-PlantUML macros.
`@startmindmap` and `@startwbs` become trees. Statements a parser does not
model are listed with their line numbers for the fidelity ledger. Inputs may
be .puml/.plantuml/.pu/.iuml/.wsd files with one or more blocks, or Markdown
with fenced ``plantuml``/``puml`` blocks.

Usage:
    python3 plantuml_extract.py <file> [--diagram N|all] [--json]
                                [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, unsupported, malformed, or over limits.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, NoReturn


MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_NODES = 2000
MAX_EDGES = 5000
MAX_STATEMENT_CHARS = 4096
MAX_NESTING = 40
MAX_NOTES = 200
MARKDOWN_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
FENCE_LANGUAGES = {"plantuml", "puml", "uml"}
SUPPORTED_STARTS = {"uml", "mindmap", "wbs"}
DEFAULT_BUDGET = (9, 12)
BUDGETS = {"class": (7, 8), "mindmap": (12, 14), "wbs": (12, 14)}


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
            "preprocessor_directives": 0,
            "layout_edges": 0,
        }
    )
    _nodes_by_id: dict[str, Node] = field(default_factory=dict, init=False, repr=False)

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
            if label and label != node_id:
                existing.label = label
            if shape != "rect" and existing.shape in {"rect", ""}:
                existing.shape = shape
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

    def add_edge(self, source: str, target: str, label: str = "", style: str = "solid",
                 arrowhead: str = "arrow", bidirectional: bool = False, undirected: bool = False) -> Edge:
        if len(self.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        edge = Edge(f"e{len(self.edges) + 1}", source, target, label, style, arrowhead,
                    bidirectional, undirected, len(self.edges) + 1)
        self.edges.append(edge)
        return edge

    def note(self, text: str) -> None:
        if text and len(self.notes) < MAX_NOTES:
            self.notes.append(text)


def _record_unsupported(diagram: Diagram, line_number: int) -> None:
    """Keep a ledger entry for a statement the grammar does not model."""
    diagram.discarded["unsupported_statements"] += 1
    diagram.unsupported_lines.append(line_number)


# --------------------------------------------------------------------------- #
# Source blocks and preparation
# --------------------------------------------------------------------------- #


@dataclass
class SourceBlock:
    index: int
    start: str  # uml, mindmap, wbs, or an unsupported @start tag
    lines: list[tuple[int, str]]
    source_line: int


START = re.compile(r"^\s*@start(\w+)\b(.*)$", re.I)
END = re.compile(r"^\s*@end(\w+)\b", re.I)
FENCE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})\s*([\w-]*)[^\n]*$")


def _read_bounded(path: Path) -> str:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)
    except OSError as error:
        _fail(f"{path}: {error.strerror or 'cannot read'}")
    if len(data) > MAX_SOURCE_BYTES:
        _fail(f"source exceeds the {MAX_SOURCE_BYTES // (1024 * 1024)} MiB limit")
    try:
        return data.decode("utf-8").lstrip("\ufeff")
    except UnicodeDecodeError:
        _fail(f"{path.name}: source is not valid UTF-8 text")


def _split_starts(lines: list[tuple[int, str]], first_index: int, bare_ok: bool) -> list[SourceBlock]:
    blocks: list[SourceBlock] = []
    current: SourceBlock | None = None
    for number, raw in lines:
        if current is None:
            match = START.match(raw)
            if match:
                current = SourceBlock(first_index + len(blocks), match.group(1).casefold(), [], number)
            continue
        end = END.match(raw)
        if end:
            blocks.append(current)
            current = None
            continue
        current.lines.append((number, raw))
    if current is not None:
        _fail(f"line {current.source_line}: @start{current.start} has no matching @end{current.start}")
    if not blocks and bare_ok and any(raw.strip() for _, raw in lines):
        blocks.append(SourceBlock(first_index, "uml", lines, lines[0][0] if lines else 1))
    return blocks


def load_blocks(path: Path) -> list[SourceBlock]:
    text = _read_bounded(path)
    all_lines = list(enumerate(text.splitlines(), start=1))
    if path.suffix.casefold() not in MARKDOWN_SUFFIXES:
        blocks = _split_starts(all_lines, 0, bare_ok=False)
        if not blocks:
            _fail("no @startuml/@startmindmap/@startwbs block found")
        return blocks
    blocks = []
    index = 0
    while index < len(all_lines):
        match = FENCE.match(all_lines[index][1])
        if not match:
            index += 1
            continue
        marker, language = match.group(2), match.group(3).casefold()
        end = index + 1
        while end < len(all_lines) and not all_lines[end][1].strip().startswith(marker):
            end += 1
        if language in FENCE_LANGUAGES:
            blocks.extend(_split_starts(all_lines[index + 1 : end], len(blocks), bare_ok=True))
        index = end + 1
    if not blocks:
        _fail("no PlantUML block found (expected a ```plantuml or ```puml fence)")
    return blocks


PREPROCESSOR_BLOCKS = {
    "!procedure": "!endprocedure", "!unquoted procedure": "!endprocedure",
    "!function": "!endfunction", "!unquoted function": "!endfunction",
    "!definelong": "!enddefinelong",
}


def _strip_comments(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Remove `'` line comments and `/' ... '/` block comments."""
    output: list[tuple[int, str]] = []
    in_block = False
    for number, raw in lines:
        text = raw
        if in_block:
            end = text.find("'/")
            if end < 0:
                continue
            text = text[end + 2 :]
            in_block = False
        while True:
            start = text.find("/'")
            if start < 0:
                break
            end = text.find("'/", start + 2)
            if end < 0:
                text = text[:start]
                in_block = True
                break
            text = text[:start] + text[end + 2 :]
        stripped = text.strip()
        if stripped.startswith("'"):
            continue
        if len(stripped) > MAX_STATEMENT_CHARS:
            _fail(f"line {number}: statement exceeds {MAX_STATEMENT_CHARS} characters")
        output.append((number, stripped))
    return output


def prepare(diagram: Diagram, block: SourceBlock) -> list[tuple[int, str]]:
    """Drop comments, preprocessor directives, styling, and notes; keep content.

    Titles, legends, and notes are collected as inert text. Everything removed
    is counted, and every preprocessor line goes to the ledger.
    """
    lines = _strip_comments(block.lines)
    output: list[tuple[int, str]] = []
    skip_until: tuple[str, ...] | None = None
    collect: tuple[str, list[str], re.Pattern[str]] | None = None
    style_depth = 0
    includes: list[str] = []
    for number, text in lines:
        if not text:
            continue
        lowered = text.casefold()
        if skip_until is not None:
            _record_unsupported(diagram, number)
            if lowered.startswith(skip_until):
                skip_until = None
            continue
        if collect is not None:
            kind, parts, closing = collect
            if closing.match(text):
                body = clean_label("\n".join(parts))
                if kind == "title":
                    diagram.meta["title"] = body
                elif kind in {"legend", "caption", "header", "footer"}:
                    diagram.meta[kind] = body
                else:
                    diagram.note(body)
                collect = None
            else:
                parts.append(text)
            continue
        if style_depth:
            style_depth += text.count("{") - text.count("}")
            if lowered.startswith("</style>"):
                style_depth = 0
            style_depth = max(style_depth, 0)
            continue
        if text.startswith("!"):
            diagram.discarded["preprocessor_directives"] += 1
            _record_unsupported(diagram, number)
            directive = re.match(r"!(\w+)(?:\s+(.*))?", text)
            name = directive.group(1).casefold() if directive else ""
            if name.startswith("include") or name == "import":
                target = (directive.group(2) or "").strip() if directive else ""
                includes.append(_clip(target, 120))
            for opening, closing in PREPROCESSOR_BLOCKS.items():
                if lowered.startswith(opening):
                    skip_until = (closing,)
            continue
        if lowered.startswith("<style>"):
            diagram.discarded["style_directives"] += 1
            style_depth = 0 if "</style>" in lowered else 1
            continue
        if re.match(r"^skinparam\b", text, re.I):
            diagram.discarded["style_directives"] += 1
            if text.endswith("{"):
                style_depth = 1
            continue
        if re.match(r"^(hide|show|scale|skin|set\s+namespaceseparator|allow_?mixing|mainframe|"
                    r"autonumber|newpage|hide\s+footbox|page|ditaa|together\s*$|sprite)\b", text, re.I):
            diagram.discarded["style_directives"] += 1
            if lowered.startswith("sprite") and "{" in text and "}" not in text:
                skip_until = ("}",)
            continue
        direction = re.match(r"^(left to right|top to bottom) direction$", text, re.I)
        if direction:
            diagram.direction = "LR" if direction.group(1).casefold().startswith("left") else "TD"
            continue
        single = re.match(r"^(title|caption|header|footer|legend)\b(?:\s+(?:left|right|center|top|bottom))*\s*:?\s*(.*)$", text, re.I)
        if single and single.group(2) and single.group(1).casefold() in {"title", "caption"}:
            diagram.meta[single.group(1).casefold()] = clean_label(single.group(2))
            continue
        if single and single.group(1).casefold() in {"header", "footer"} and single.group(2):
            diagram.meta[single.group(1).casefold()] = clean_label(single.group(2))
            continue
        if single and not single.group(2):
            kind = single.group(1).casefold()
            closing = re.compile(rf"^end\s*{kind}$", re.I)
            collect = (kind, [], closing)
            continue
        note = _note(text)
        if note is not None:
            inline, multi = note
            if multi:
                collect = ("note", [inline] if inline else [], re.compile(r"^end\s*[hr]?note$", re.I))
            else:
                diagram.note(clean_label(inline))
            continue
        if re.match(r"^url\s+(of|for)\b", text, re.I):
            diagram.discarded["click_handlers"] += 1
            continue
        output.append((number, text))
    if collect is not None:
        _fail(f"unterminated {collect[0]} block (missing 'end {collect[0]}')")
    if includes:
        diagram.meta["includes (not followed)"] = ", ".join(includes[:6]) + (" …" if len(includes) > 6 else "")
    return output


def _note(text: str) -> tuple[str, bool] | None:
    match = re.match(
        r"^(?:floating\s+)?[hr]?note\b(?:\s+(?:left|right|top|bottom|over|of|on|across|as)\b[^:\"]*)*"
        r"(?:\s*\"(?P<quoted>[^\"]*)\"(?:\s+as\s+\w+)?)?\s*(?::\s*(?P<body>.*))?$",
        text,
        re.I,
    )
    if match is None:
        return None
    if match.group("quoted") is not None:
        return match.group("quoted"), False
    if match.group("body") is not None:
        return match.group("body"), False
    return "", True


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "…"


def clean_label(value: str) -> str:
    """Flatten PlantUML Creole and HTML-ish markup without interpreting it."""
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        text = text[1:-1]
    text = text.replace("\\n", "\n").replace("%newline()", "\n")
    text = re.sub(r"\[\[[^\]]*\]\]", "", text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<\$?[\w#:=,.\- ]*>", "", text)
    text = re.sub(r"</[\w]*>", "", text)
    text = html.unescape(text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"//(.*?)//", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)
    text = re.sub(r"~~(.*?)~~", r"\1", text)
    text = re.sub(r'""(.*?)""', r"\1", text)
    text = re.sub(r"--(.+?)--", r"\1", text)
    text = text.replace('\\"', '"')
    return _clip("\n".join(" ".join(part.split()) for part in text.splitlines()).strip(), 2000)


# --------------------------------------------------------------------------- #
# Shared declaration and relation grammar
# --------------------------------------------------------------------------- #

IDENT = r"[\w$@][\w$@]*(?:\.[\w$@]+)*"
ENDPOINT = (
    rf"(?:\"[^\"]*\"|\[\*\]|\[H\*?\]|\(\*[a-z]*\)|\[[^\]]*\]|\([^()]*\)|:[^:]+:|={2,}[^=]+={2,}|{IDENT})"
)
LEFT_HEADS = r"<\|:|<\||<<|<|\*|o|\+|#|x|\}|\^|\\\\|\\|//|/|0\)|\(0|0|\(\)|\(|\|o|\|\||\}o|\}\|"
RIGHT_HEADS = r":\|>|\|>|>>|>|\*|o|\+|#|x|\{|\^|\\\\|\\|//|/|\(0|0\)|0|\(\)|\)|o\||\|\||o\{|\|\{"
ARROW = (
    rf"(?P<lh>{LEFT_HEADS})?"
    r"(?P<body>[-.]+(?:\[[^\]]*\])?(?:(?:up|down|left|right|le|ri|do|u|d|l|r)(?=[-.\[]))?(?:\[[^\]]*\])?[-.]*)"
    rf"(?P<rh>{RIGHT_HEADS})?"
)
RELATION = re.compile(
    rf"^(?P<a>{ENDPOINT})\s*(?:\"(?P<am>[^\"]*)\"\s*)?{ARROW}\s*(?:\"(?P<bm>[^\"]*)\"\s*)?"
    rf"(?P<b>{ENDPOINT})\s*(?:<<[^>]*>>\s*)?(?:#[\w#]*\s*)?(?::\s*(?P<label>.*))?$"
)
HEAD_NAMES = {
    "|>": "inheritance", "<|": "inheritance", ":|>": "inheritance", "<|:": "inheritance",
    "^": "inheritance", "*": "composition", "o": "aggregation", "+": "nested", "#": "arrow",
    "x": "cross", ">": "arrow", "<": "arrow", ">>": "async", "<<": "async", "\\": "async",
    "\\\\": "async", "/": "async", "//": "async", "{": "many", "}": "many", "|o": "one",
    "o|": "one", "||": "one", "}o": "many", "}|": "many", "o{": "many", "|{": "many",
    "0": "interface", "0)": "interface", "(0": "interface", "()": "interface", "(": "interface",
    ")": "interface",
}


def _arrow_marks(match: re.Match[str], kind: str) -> tuple[str, str, bool, bool, bool, bool]:
    """Return style, arrowhead, swap, bidirectional, undirected, hidden."""
    body = match.group("body")
    bracket = " ".join(re.findall(r"\[([^\]]*)\]", body)).casefold()
    hidden = "hidden" in bracket
    style = "dashed" if "." in re.sub(r"\[[^\]]*\]", "", body) or "dashed" in bracket else "solid"
    if "dotted" in bracket:
        style = "dotted"
    elif "bold" in bracket or "thickness" in bracket:
        style = "thick" if style == "solid" else style
    left, right = match.group("lh"), match.group("rh")
    if left and right:
        return style, HEAD_NAMES.get(right, "arrow"), False, True, False, hidden
    if left:
        head = HEAD_NAMES.get(left, "arrow")
        if head in {"composition", "aggregation", "nested"}:
            # A whole-part marker sits on the whole; keep the declared order.
            return style, head, False, False, False, hidden
        return style, _dashed_head(head, style, kind), True, False, False, hidden
    if right:
        head = HEAD_NAMES.get(right, "arrow")
        return style, _dashed_head(head, style, kind), False, False, False, hidden
    return style, "none", False, False, True, hidden


def _dashed_head(head: str, style: str, kind: str) -> str:
    if style != "solid" and kind == "class":
        return {"inheritance": "realization", "arrow": "dependency"}.get(head, head)
    return head


def _strip_outside_quotes(text: str, pattern: str, counter: Callable[[int], None] | None = None) -> str:
    parts = re.split(r'("[^"]*")', text)
    for index in range(0, len(parts), 2):
        parts[index], count = re.subn(pattern, " ", parts[index])
        if counter and count:
            counter(count)
    return "".join(parts)


def _description_colon(text: str) -> int | None:
    """Index of a `name : description` colon outside quotes and `:actor:` tokens."""
    quoted = False
    start = 0
    if text.startswith(":"):
        end = text.find(":", 1)
        if end < 0:
            return None
        start = end + 1
    for index in range(start, len(text)):
        char = text[index]
        if char == '"':
            quoted = not quoted
        elif char == ":" and not quoted and text[index + 1 : index + 2] != ":" and text[index - 1 : index] != ":":
            return index
    return None


@dataclass
class Declaration:
    id: str
    label: str
    stereotypes: list[str]
    opens: bool
    description: str = ""


def parse_declaration(diagram: Diagram, rest: str) -> Declaration | None:
    """Parse `"Label" as Id`, `Id as "Label"`, `[Label]`, `Id <<s>> #color {`."""
    text = rest.strip()
    opens = text.endswith("{")
    if opens:
        text = text[:-1].rstrip()
    description = ""
    colon = _description_colon(text)
    if colon is not None:
        description = text[colon + 1 :]
        text = text[:colon].rstrip()

    def count_links(count: int) -> None:
        diagram.discarded["click_handlers"] += count

    text = _strip_outside_quotes(text, r"\[\[[^\]]*\]\]", count_links)
    stereotypes = [clean_label(item) for item in re.findall(r"<<\s*(.*?)\s*>>", text)]
    text = _strip_outside_quotes(text, r"<<.*?>>")
    text = _strip_outside_quotes(text, r"(?:^|\s)##?(?:\[[^\]]*\])?[\w.:;,/|\\-]*")
    text = _strip_outside_quotes(text, r"\s(?:order\s+-?\d+|\$[\w]+(?:\s*=\s*\S+)?)")
    text = " ".join(text.split())
    if not text:
        return None
    quoted = r"\"[^\"]*\"|\[[^\]]*\]|\([^()]*\)|:[^:]+:"
    match = re.fullmatch(rf"(?P<q>{quoted})\s+as\s+(?P<id>{IDENT})", text)
    if match:
        return Declaration(match.group("id"), clean_label(match.group("q")[1:-1]), stereotypes, opens, description)
    match = re.fullmatch(rf"(?P<id>{IDENT})\s+as\s+(?P<q>{quoted})", text)
    if match:
        return Declaration(match.group("id"), clean_label(match.group("q")[1:-1]), stereotypes, opens, description)
    match = re.fullmatch(rf"(?P<label>{IDENT})\s+as\s+(?P<id>{IDENT})", text)
    if match:
        return Declaration(match.group("id"), clean_label(match.group("label")), stereotypes, opens, description)
    match = re.fullmatch(rf"(?P<q>{quoted})", text)
    if match:
        label = clean_label(match.group("q")[1:-1])
        return Declaration(label, label, stereotypes, opens, description)
    match = re.fullmatch(rf"(?P<id>{IDENT})", text)
    if match:
        return Declaration(match.group("id"), match.group("id"), stereotypes, opens, description)
    return None


class Builder:
    """Shared node/edge resolution for the graph-shaped PlantUML grammars."""

    def __init__(self, diagram: Diagram) -> None:
        self.diagram = diagram
        self.stack: list[str | None] = []
        self.by_label: dict[str, str] = {}
        self.terminals = 0

    @property
    def parent(self) -> str | None:
        for item in reversed(self.stack):
            if item is not None:
                return item
        return None

    def push(self, container: str | None) -> None:
        if len(self.stack) >= MAX_NESTING:
            _fail(f"containers nested deeper than {MAX_NESTING}")
        self.stack.append(container)

    def pop(self) -> bool:
        if not self.stack:
            return False
        self.stack.pop()
        return True

    def declare(self, declaration: Declaration, shape: str, container: bool = False) -> Node:
        node = self.diagram.add_node(declaration.id, declaration.label, shape, self.parent, container)
        if declaration.label:
            self.by_label.setdefault(declaration.label, declaration.id)
        for stereotype in declaration.stereotypes:
            entry = f"«{stereotype}»"
            if stereotype and entry not in node.fields:
                node.fields.append(entry)
        if declaration.description:
            node.fields.append(clean_label(declaration.description))
        return node

    def endpoint(self, token: str, role: str, default_shape: str = "rect") -> str:
        token = token.strip()
        if token in {"[*]", "(*)"} or re.fullmatch(r"\(\*[a-z]*\)", token):
            prefix = "start" if role == "source" else "end"
            if token.startswith("(*") and role == "source":
                existing = [node.id for node in self.diagram.nodes if node.id.startswith("__start")]
                if existing:
                    return existing[0]
            self.terminals += 1
            node_id = f"__{prefix}_{self.terminals}"
            self.diagram.add_node(node_id, f"[{prefix}]", prefix, self.parent)
            return node_id
        if token in {"[H]", "[H*]"}:
            node_id = "__history" + ("_deep" if "*" in token else "")
            self.diagram.add_node(node_id, "history", "history", self.parent)
            return node_id
        shape = default_shape
        if token.startswith('"'):
            label = clean_label(token[1:-1])
        elif token.startswith("[") and token.endswith("]"):
            label, shape = clean_label(token[1:-1]), "component"
        elif token.startswith("(") and token.endswith(")"):
            label, shape = clean_label(token[1:-1]), "usecase"
        elif token.startswith(":") and token.endswith(":"):
            label, shape = clean_label(token[1:-1]), "actor"
        elif token.startswith("=="):
            label, shape = token.strip("= ").strip(), "fork"
        else:
            if token in self.diagram.node_map:
                return token
            label = token
        node_id = self.by_label.get(label, label)
        if node_id in self.diagram.node_map:
            return node_id
        self.diagram.add_node(node_id, label, shape, self.parent)
        self.by_label.setdefault(label, node_id)
        return node_id

    def relation(self, text: str, kind: str, default_shape: str = "rect") -> bool:
        match = RELATION.match(text)
        if match is None:
            return False
        style, arrowhead, swap, bidirectional, undirected, hidden = _arrow_marks(match, kind)
        if hidden:
            self.diagram.discarded["layout_edges"] += 1
            return True
        source = self.endpoint(match.group("a"), "target" if swap else "source", default_shape)
        target = self.endpoint(match.group("b"), "source" if swap else "target", default_shape)
        if swap:
            source, target = target, source
        label = clean_label(re.sub(r"\s*[<>]\s*$|^\s*[<>]\s*", "", match.group("label") or ""))
        multiplicity = [item for item in (match.group("am"), match.group("bm")) if item]
        if multiplicity:
            self.diagram.note(
                f"multiplicity {source} {match.group('am') or '-'} … {match.group('bm') or '-'} {target}"
            )
        self.diagram.add_edge(source, target, label, style, arrowhead, bidirectional, undirected)
        return True


# --------------------------------------------------------------------------- #
# Diagram kind detection
# --------------------------------------------------------------------------- #

C4_ELEMENT = re.compile(
    r"^(Person|System|Container|Component|Deployment_Node|Node|Boundary|Enterprise_Boundary|"
    r"System_Boundary|Container_Boundary)(?:Db|Queue)?(?:_Ext)?(?:_L|_R)?\s*\(",
    re.I,
)
C4_RELATION = re.compile(r"^(Bi)?Rel(?:Index)?(?:_\w+)?\s*\(", re.I)
CLASS_KEYWORDS = (
    "abstract class", "abstract", "class", "interface", "enum", "annotation", "entity", "record",
    "struct", "protocol", "exception", "metaclass", "stereotype", "dataclass",
)
SEQUENCE_ONLY = re.compile(
    r"^(participant|boundary|control|collections|activate|deactivate|destroy|create|return|"
    r"alt|else|opt|loop|par|par2|break|critical|group|ref\s+over|box|end\s+box|==.*==|\.\.\..*|\|\|\|?\d*\|?\|?)\b",
    re.I,
)
COMPONENT_KEYWORDS = (
    "component", "node", "cloud", "package", "folder", "frame", "rectangle", "artifact", "storage",
    "card", "file", "stack", "agent", "hexagon", "port", "portin", "portout", "label", "person",
    "database", "queue", "interface", "device", "process", "action", "circle",
)
DEPLOYMENT_KEYWORDS = {"node", "cloud", "device", "artifact", "stack", "storage", "frame"}


def detect_kind(lines: list[tuple[int, str]]) -> str:
    scores = {"c4": 0, "activity": 0, "legacy-activity": 0, "state": 0, "class": 0, "usecase": 0,
              "sequence": 0, "component": 0}
    for _, text in lines:
        lowered = text.casefold()
        first = lowered.split(None, 1)[0] if lowered.split() else ""
        if C4_ELEMENT.match(text) or C4_RELATION.match(text):
            scores["c4"] += 5
        if re.match(r"^:.*", text) or lowered in {"start", "stop", "end", "kill", "detach"} or re.match(
            r"^(if|elseif|while|switch|repeat\s+while)\s*\(|^(repeat|fork|fork again|end fork|split|endif|endwhile|"
            r"end merge|endswitch)\b|^\|[^|]+\|[^|]*$|^partition\b",
            lowered,
        ):
            scores["activity"] += 3
        if "(*" in text and RELATION.match(text) or re.match(r"^-+>", text):
            scores["legacy-activity"] += 4
        if first == "state" or "[*]" in text:
            scores["state"] += 3
        if any(lowered.startswith(keyword + " ") or lowered == keyword for keyword in CLASS_KEYWORDS):
            scores["class"] += 3 if first not in {"entity", "interface"} else 1
        if re.search(r"<\|--|--\|>|<\|\.\.|\.\.\|>|\*--|--\*|o--|--o|\}o--|--o\{|\|\|--|--\|\{", text):
            scores["class"] += 2
        if first == "usecase" or re.match(r"^\([^*][^()]*\)", text) or re.search(r"[-.>]\s*\([^*][^()]*\)\s*(:|$)", text):
            scores["usecase"] += 3
        if first == "actor" or re.match(r"^:[^:]+:", text):
            scores["usecase"] += 1
            scores["sequence"] += 1
        if SEQUENCE_ONLY.match(text):
            scores["sequence"] += 3
        if re.match(rf"^({IDENT}|\"[^\"]+\")\s*[ox]?<?<?-{{1,2}}(?:\[[^\]]*\])?-?>?>?[ox]?\s*({IDENT}|\"[^\"]+\")\s*(\+\+|--|\*\*|!!)?\s*:", text):
            scores["sequence"] += 1
        if first in COMPONENT_KEYWORDS:
            scores["component"] += 2 if first not in {"database", "queue", "interface", "person"} else 1
        if re.search(r"\[[^\]*H]+\]\s*[-.<]|[-.>]\s*\[[^\]*H]+\]", text) or re.match(r"^\[[^\]*]+\]", text):
            scores["component"] += 3
    order = ["c4", "activity", "legacy-activity", "state", "class", "usecase", "component", "sequence"]
    best = max(order, key=lambda name: (scores[name], -order.index(name)))
    if scores[best] == 0:
        return "sequence"
    return best


# --------------------------------------------------------------------------- #
# Grammar parsers
# --------------------------------------------------------------------------- #


def _close_brace(builder: Builder, text: str) -> bool:
    if text == "}":
        builder.pop()
        return True
    return False


def parse_sequence(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = Builder(diagram)
    fragments: list[dict[str, Any]] = []
    boxes: list[str] = []
    participant = re.compile(
        r"^(?:create\s+)?(participant|actor|boundary|control|entity|database|collections|queue)\s+(.+)$", re.I
    )
    message = re.compile(
        r"^(?P<a>\"[^\"]+\"|[\w$@.]+|\[|\?)\s*"
        r"(?P<arrow>(?P<lh>[ox]?(?:<<|<|\\\\|\\|//|/))?-{1,2}(?:\[[^\]]*\])?-?(?P<rh>(?:>>|>|\\\\|\\|//|/)[ox]?)?)\s*"
        r"(?P<b>\"[^\"]+\"|[\w$@.]+|\]|\?)\s*(?:(?:\+\+|--|\*\*|!!)\s*)*(?::\s*(?P<label>.*))?$"
    )
    for number, text in lines:
        lowered = text.casefold()
        declared = participant.match(text)
        if declared:
            declaration = parse_declaration(diagram, declared.group(2))
            if declaration is None:
                _fail(f"line {number}: malformed participant")
            keyword = declared.group(1).casefold()
            node = builder.declare(declaration, "actor" if keyword == "actor" else "lifeline")
            if keyword not in {"participant", "actor"} and keyword not in node.fields:
                node.fields.append(keyword)
            if boxes:
                diagram.add_node(node.id, parent=boxes[-1])
            continue
        box = re.match(r"^box\b\s*(.*)$", text, re.I)
        if box:
            label = clean_label(_strip_outside_quotes(box.group(1), r"(?:^|\s)#[\w]+")) or f"box {len(boxes) + 1}"
            node_id = f"box-{sum(node.id.startswith('box-') for node in diagram.nodes) + 1}"
            diagram.add_node(node_id, label, "container", None, container=True)
            boxes.append(node_id)
            continue
        if re.match(r"^end\s*box$", lowered):
            if boxes:
                boxes.pop()
            continue
        fragment = re.match(r"^(alt|opt|loop|par2?|break|critical|group)\b\s*(.*)$", text, re.I)
        if fragment:
            if len(fragments) >= MAX_NESTING:
                _fail(f"line {number}: fragments nested deeper than {MAX_NESTING}")
            entry = {"kind": fragment.group(1).casefold(), "label": clean_label(re.sub(r"^#\w+\s*", "", fragment.group(2))),
                     "line": number, "depth": len(fragments), "regions": []}
            diagram.fragments.append(entry)
            fragments.append(entry)
            continue
        region = re.match(r"^(else|also)\b\s*(.*)$", text, re.I)
        if region and fragments:
            fragments[-1]["regions"].append(clean_label(region.group(2)))
            continue
        if lowered == "end":
            if fragments:
                fragments.pop()
            continue
        reference = re.match(r"^ref\s+over\s+([^:]+?)\s*(?::\s*(.*))?$", text, re.I)
        if reference:
            diagram.fragments.append({"kind": "ref", "label": clean_label(reference.group(2) or ""),
                                      "line": number, "depth": len(fragments), "regions": []})
            continue
        divider = re.match(r"^==\s*(.*?)\s*==$", text)
        if divider:
            diagram.fragments.append({"kind": "divider", "label": clean_label(divider.group(1)),
                                      "line": number, "depth": len(fragments), "regions": []})
            continue
        if re.match(r"^(\.\.\..*|\|\|\d*\|\|?|\|\|\|)$", text) or re.match(r"^(activate|deactivate|destroy)\b", lowered):
            continue
        sent = message.match(text)
        if sent:
            ends = []
            for key, side in (("a", "left"), ("b", "right")):
                token = sent.group(key)
                if token in {"[", "]", "?"}:
                    node_id = f"__outside_{side}"
                    diagram.add_node(node_id, "(outside)", "boundary")
                    ends.append(node_id)
                else:
                    label = clean_label(token[1:-1]) if token.startswith('"') else token
                    node_id = builder.by_label.get(label, label)
                    if node_id not in diagram.node_map:
                        diagram.add_node(node_id, label, "lifeline", boxes[-1] if boxes else None)
                    ends.append(node_id)
            left, right = sent.group("lh"), sent.group("rh")
            if not left and not right:
                _record_unsupported(diagram, number)
                continue
            source, target = ends
            if left and not right:
                source, target = target, source
            head = (right or left or "").strip("ox<>") or ">"
            tip = right or left or ""
            arrowhead = "cross" if "x" in tip else "circle" if "o" in tip else "async" if head in {"\\", "\\\\", "/", "//"} or ">>" in tip or "<<" in tip else "arrow"
            dashed = "--" in sent.group("arrow")
            diagram.add_edge(source, target, clean_label(sent.group("label") or ""), "dashed" if dashed else "solid",
                             arrowhead, bidirectional=bool(left and right))
            continue
        if re.match(r"^return\b", lowered):
            _record_unsupported(diagram, number)
            continue
        _record_unsupported(diagram, number)


CLASS_DECLARATION = re.compile(
    r"^(abstract\s+class|abstract|class|interface|enum|annotation|entity|record|struct|protocol|exception|"
    r"metaclass|stereotype|dataclass)\s+(.+)$",
    re.I,
)
CONTAINER_KEYWORDS = re.compile(
    r"^(package|namespace|together|node|folder|frame|cloud|database|rectangle|card|component|"
    r"queue|stack|storage|artifact|file|agent|hexagon|boundary)\b\s*(.*)$",
    re.I,
)


def _generic_open(builder: Builder, diagram: Diagram, number: int, text: str, shape_for: Callable[[str], str]) -> bool:
    """`package X {`, `node "N" as n {`, `together {` push a container (or a grouping)."""
    match = CONTAINER_KEYWORDS.match(text)
    if match is None or not text.endswith("{"):
        return False
    keyword = match.group(1).casefold()
    rest = match.group(2)
    if keyword == "together" or not rest.strip("{ "):
        builder.push(None)
        return True
    declaration = parse_declaration(diagram, rest)
    if declaration is None:
        _fail(f"line {number}: malformed {keyword} block")
    node = builder.declare(declaration, "container", container=True)
    if keyword not in {"package", "namespace", "rectangle"} and keyword not in node.fields:
        node.fields.append(keyword)
    node.shape = "container"
    builder.push(declaration.id)
    return True


def parse_class(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = Builder(diagram)
    body: Node | None = None
    for number, text in lines:
        if body is not None:
            if text == "}":
                body = None
                continue
            if re.fullmatch(r"[-=._]{2,}.*?[-=._]{0,}", text) and not re.search(r"\w", text.strip("-=._ ")):
                continue
            member = clean_label(re.sub(r"^\{(static|abstract|classifier|field|method)\}\s*", lambda m: "{" + m.group(1) + "} ", text))
            if member:
                body.fields.append(member)
            continue
        declared = CLASS_DECLARATION.match(text)
        if declared:
            keyword = " ".join(declared.group(1).casefold().split())
            rest = declared.group(2)
            extends = re.search(r"\s(extends|implements)\s+(.+?)(?=\s(?:extends|implements)\s|\s*\{?$)", rest, re.I)
            parents: list[tuple[str, str]] = []
            for relation in re.finditer(r"\s(extends|implements)\s+([\w$@.,\s]+?)(?=\s(?:extends|implements)\s|\s*\{|$)", rest, re.I):
                for name in relation.group(2).split(","):
                    if name.strip():
                        parents.append((relation.group(1).casefold(), name.strip()))
            if extends:
                rest = rest[: extends.start()] + (" {" if rest.rstrip().endswith("{") else "")
            generic = re.search(r"<(?!<)[^<>]*>(?=\s|$|\{)", rest)
            if generic and "<<" not in rest[generic.start() - 1 : generic.start() + 1]:
                rest = rest[: generic.start()] + rest[generic.end():]
            declaration = parse_declaration(diagram, rest)
            if declaration is None:
                _fail(f"line {number}: malformed {keyword} declaration")
            node = builder.declare(declaration, "entity" if keyword == "entity" else "class")
            if keyword not in {"class"}:
                marker = f"«{keyword}»"
                if marker not in node.fields:
                    node.fields.insert(0, marker)
            for relation, name in parents:
                target = builder.endpoint(name, "target", "class")
                diagram.add_edge(node.id, target, "", "solid" if relation == "extends" else "dashed",
                                 "inheritance" if relation == "extends" else "realization")
            if declaration.opens:
                body = node
                if text.rstrip().endswith("}") and text.count("{") == text.count("}"):
                    body = None
            continue
        if _generic_open(builder, diagram, number, text, lambda keyword: "container"):
            continue
        if _close_brace(builder, text):
            continue
        member = re.match(rf"^({IDENT})\s*:\s*(.+)$", text)
        if member and member.group(1) in diagram.node_map and not RELATION.match(text):
            diagram.node_map[member.group(1)].fields.append(clean_label(member.group(2)))
            continue
        if builder.relation(text, "class", "class"):
            continue
        _record_unsupported(diagram, number)


def parse_component(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = Builder(diagram)
    shapes = {
        "database": "cylinder", "queue": "queue", "cloud": "cloud", "node": "node", "actor": "actor",
        "person": "actor", "interface": "interface", "circle": "interface", "component": "component",
        "artifact": "artifact", "storage": "cylinder", "file": "document", "folder": "folder",
        "usecase": "usecase", "port": "port", "portin": "port", "portout": "port", "hexagon": "hexagon",
    }
    keywords = "|".join(sorted(set(COMPONENT_KEYWORDS) | {"actor", "usecase", "boundary", "control",
                                                          "entity", "collections"}, key=len, reverse=True))
    declaration_re = re.compile(rf"^({keywords})\s+(.+)$", re.I)
    for number, text in lines:
        if _generic_open(builder, diagram, number, text, lambda keyword: "container"):
            continue
        if _close_brace(builder, text):
            continue
        lollipop = re.match(r"^\(\)\s+(.+)$", text)
        if lollipop:
            declaration = parse_declaration(diagram, lollipop.group(1))
            if declaration is not None:
                builder.declare(declaration, "interface")
                continue
        declared = declaration_re.match(text)
        if declared and not RELATION.match(text):
            declaration = parse_declaration(diagram, declared.group(2))
            if declaration is None:
                _fail(f"line {number}: malformed {declared.group(1).casefold()} declaration")
            keyword = declared.group(1).casefold()
            node = builder.declare(declaration, shapes.get(keyword, "rect"))
            if keyword not in shapes and keyword not in node.fields and keyword != "rectangle":
                node.fields.insert(0, keyword)
            continue
        bracket = re.match(r"^(\[[^\]]+\])(?:\s+as\s+([\w$@.]+))?\s*(?:<<.*>>)?\s*(?:#\S+)?$", text)
        if bracket:
            label = clean_label(bracket.group(1)[1:-1])
            node_id = bracket.group(2) or label
            builder.declare(Declaration(node_id, label, [], False), "component")
            continue
        if builder.relation(text, "component", "rect"):
            continue
        _record_unsupported(diagram, number)


def parse_usecase(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = Builder(diagram)
    declaration_re = re.compile(r"^(actor|usecase|person)\s+(.+)$", re.I)
    for number, text in lines:
        if _generic_open(builder, diagram, number, text, lambda keyword: "container"):
            continue
        if _close_brace(builder, text):
            continue
        declared = declaration_re.match(text)
        if declared and not RELATION.match(text):
            declaration = parse_declaration(diagram, declared.group(2))
            if declaration is None:
                _fail(f"line {number}: malformed {declared.group(1).casefold()} declaration")
            builder.declare(declaration, "usecase" if declared.group(1).casefold() == "usecase" else "actor")
            continue
        standalone = re.match(r"^(\([^()]+\)|:[^:]+:)(?:\s+as\s+([\w$@.]+))?$", text)
        if standalone:
            token = standalone.group(1)
            label = clean_label(token[1:-1])
            builder.declare(Declaration(standalone.group(2) or label, label, [], False),
                            "usecase" if token.startswith("(") else "actor")
            continue
        if builder.relation(text, "usecase", "rect"):
            continue
        _record_unsupported(diagram, number)
    diagram.note("use-case diagram: no native Inkline type; redraw actors and goals as a flowchart, or ledger it")


def parse_state(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = Builder(diagram)
    stereotypes = {"choice": "choice", "fork": "fork", "join": "join", "start": "start", "end": "end",
                   "history": "history", "history*": "history", "entrypoint": "start", "exitpoint": "end",
                   "inputpin": "port", "outputpin": "port", "expansioninput": "port", "expansionoutput": "port"}
    for number, text in lines:
        if _close_brace(builder, text):
            continue
        if text in {"--", "||"}:
            diagram.note("concurrent regions inside a composite state are flattened")
            continue
        declared = re.match(r"^state\s+(.+)$", text, re.I)
        if declared:
            rest = declared.group(1)
            special = re.search(r"<<\s*(\w+\*?)\s*>>", rest)
            declaration = parse_declaration(diagram, rest)
            if declaration is None:
                _fail(f"line {number}: malformed state")
            shape = "container" if declaration.opens else stereotypes.get(special.group(1).casefold(), "state") if special else "state"
            node = builder.declare(Declaration(declaration.id, declaration.label, [], declaration.opens,
                                               declaration.description), shape, declaration.opens)
            if declaration.opens:
                node.shape = "container"
                builder.push(declaration.id)
            continue
        if builder.relation(text, "state", "state"):
            continue
        description = re.match(rf"^({IDENT})\s*:\s*(.+)$", text)
        if description:
            node = diagram.add_node(description.group(1), "", "state", builder.parent)
            node.fields.append(clean_label(description.group(2)))
            continue
        _record_unsupported(diagram, number)


def parse_legacy_activity(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = Builder(diagram)
    last: str | None = None
    for number, text in lines:
        continuation = re.match(r"^(-+(?:\[[^\]]*\])?(?:up|down|left|right)?-*>)\s*(.+)$", text)
        if continuation and last is not None:
            target_text = continuation.group(2)
            label = ""
            if target_text.startswith("["):
                close = target_text.find("]")
                label, target_text = target_text[1:close], target_text[close + 1 :].strip()
            target = builder.endpoint(target_text, "target", "rect")
            style = "dashed" if "." in continuation.group(1) else "solid"
            diagram.add_edge(last, target, clean_label(label), style, "arrow")
            last = target
            continue
        bracketed = re.match(rf"^(?P<a>{ENDPOINT})\s*(?P<arrow>-+(?:up|down|left|right)?-*>)\s*\[(?P<label>[^\]]*)\]\s*(?P<b>{ENDPOINT})$", text)
        if bracketed:
            source = builder.endpoint(bracketed.group("a"), "source")
            target = builder.endpoint(bracketed.group("b"), "target")
            diagram.add_edge(source, target, clean_label(bracketed.group("label")))
            last = target
            continue
        match = RELATION.match(text)
        if match:
            builder.relation(text, "activity", "rect")
            last = diagram.edges[-1].target if diagram.edges else last
            continue
        _record_unsupported(diagram, number)
    for node in diagram.nodes:
        if node.shape == "rect":
            node.shape = "round"


class ActivityBuilder:
    """Turn the sequential new-syntax activity grammar into a flowchart graph."""

    def __init__(self, diagram: Diagram) -> None:
        self.diagram = diagram
        self.frontier: list[tuple[str, str]] = []
        self.frames: list[dict[str, Any]] = []
        self.lanes: dict[str, str] = {}
        self.lane: str | None = None
        self.groups: list[str] = []
        self.counter = 0
        self.pending_label = ""

    def parent(self) -> str | None:
        return self.groups[-1] if self.groups else self.lane

    def node(self, label: str, shape: str) -> str:
        self.counter += 1
        node_id = f"{shape}-{self.counter}"
        self.diagram.add_node(node_id, label, shape, self.parent())
        return node_id

    def connect(self, target: str) -> None:
        for source, label in self.frontier:
            self.diagram.add_edge(source, target, label or self.pending_label)
        self.pending_label = ""
        self.frontier = [(target, "")]

    def push(self, frame: dict[str, Any]) -> None:
        if len(self.frames) >= MAX_NESTING:
            _fail(f"activity blocks nested deeper than {MAX_NESTING}")
        self.frames.append(frame)

    def frame(self, kind: str, number: int) -> dict[str, Any]:
        if not self.frames or self.frames[-1]["kind"] != kind:
            _fail(f"line {number}: unmatched end of {kind}")
        return self.frames[-1]


def parse_activity(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = ActivityBuilder(diagram)
    action_parts: list[str] | None = None
    action_line = 0
    for number, text in lines:
        if action_parts is not None:
            if re.search(r"[;|<>/\]}]$", text):
                action_parts.append(text[:-1])
                builder.connect(builder.node(clean_label("\n".join(action_parts)), "rect"))
                action_parts = None
            else:
                action_parts.append(text)
            continue
        lowered = text.casefold()
        lane = re.match(r"^\|(?:#?[\w#]+\|)?([^|]+)\|$", text)
        if lane:
            name = clean_label(lane.group(1))
            if name not in builder.lanes:
                node_id = f"lane-{len(builder.lanes) + 1}"
                diagram.add_node(node_id, name, "container", None, container=True)
                builder.lanes[name] = node_id
            builder.lane = builder.lanes[name]
            continue
        if lowered == "start":
            node = builder.node("start", "start")
            builder.frontier = [(node, "")]
            continue
        if lowered in {"stop", "end"}:
            builder.connect(builder.node(lowered, "end"))
            builder.frontier = []
            continue
        if lowered in {"kill", "detach", "break"}:
            if lowered == "kill":
                builder.connect(builder.node("kill", "end"))
            builder.frontier = []
            continue
        action = re.match(r"^(?:#[\w#]+)?:(.*)$", text, re.S)
        if action:
            body = action.group(1)
            if re.search(r"[;|<>/\]}]$", body):
                builder.connect(builder.node(clean_label(body[:-1]), "rect"))
            else:
                action_parts = [body]
                action_line = number
            continue
        arrow = re.match(r"^-+(?:\[[^\]]*\])?-*>\s*(.*?);?$", text)
        if arrow:
            builder.pending_label = clean_label(arrow.group(1))
            continue
        condition = re.match(r"^if\s*\((.*?)\)\s*(?:then\s*(?:\((.*)\))?|is\s*\((.*)\)\s*then)?$", text, re.I)
        if condition:
            decision = builder.node(clean_label(condition.group(1)), "rhombus")
            builder.connect(decision)
            builder.push({"kind": "if", "decision": decision, "ends": [], "else": False})
            builder.frontier = [(decision, clean_label(condition.group(2) or condition.group(3) or ""))]
            continue
        elseif = re.match(r"^else\s*if\s*\((.*?)\)\s*(?:then\s*(?:\((.*)\))?)?$", text, re.I)
        if elseif:
            frame = builder.frame("if", number)
            frame["ends"].extend(builder.frontier)
            decision = builder.node(clean_label(elseif.group(1)), "rhombus")
            diagram.add_edge(frame["decision"], decision, "")
            frame["decision"] = decision
            builder.frontier = [(decision, clean_label(elseif.group(2) or ""))]
            continue
        otherwise = re.match(r"^else\b\s*(?:\((.*)\))?$", text, re.I)
        if otherwise:
            frame = builder.frame("if", number)
            frame["ends"].extend(builder.frontier)
            frame["else"] = True
            builder.frontier = [(frame["decision"], clean_label(otherwise.group(1) or ""))]
            continue
        if re.match(r"^end\s*if$", lowered):
            frame = builder.frame("if", number)
            builder.frames.pop()
            ends = frame["ends"] + builder.frontier
            if not frame["else"]:
                ends.append((frame["decision"], ""))
            builder.frontier = ends
            continue
        switch = re.match(r"^switch\s*\((.*)\)$", text, re.I)
        if switch:
            decision = builder.node(clean_label(switch.group(1)), "rhombus")
            builder.connect(decision)
            builder.push({"kind": "switch", "decision": decision, "ends": [], "open": False})
            builder.frontier = []
            continue
        case = re.match(r"^case\s*\((.*)\)$", text, re.I)
        if case:
            frame = builder.frame("switch", number)
            frame["ends"].extend(builder.frontier)
            builder.frontier = [(frame["decision"], clean_label(case.group(1)))]
            continue
        if re.match(r"^end\s*switch$", lowered):
            frame = builder.frame("switch", number)
            builder.frames.pop()
            builder.frontier = frame["ends"] + builder.frontier
            continue
        loop = re.match(r"^while\s*\((.*?)\)\s*(?:is\s*\((.*)\))?$", text, re.I)
        if loop:
            decision = builder.node(clean_label(loop.group(1)), "rhombus")
            builder.connect(decision)
            builder.push({"kind": "while", "decision": decision})
            builder.frontier = [(decision, clean_label(loop.group(2) or ""))]
            continue
        endloop = re.match(r"^end\s*while\s*(?:\((.*)\))?$", text, re.I)
        if endloop:
            frame = builder.frame("while", number)
            builder.frames.pop()
            for source, label in builder.frontier:
                diagram.add_edge(source, frame["decision"], label or builder.pending_label, "dashed")
            builder.pending_label = ""
            builder.frontier = [(frame["decision"], clean_label(endloop.group(1) or ""))]
            continue
        if lowered == "repeat" or re.match(r"^repeat\s*:", text, re.I):
            builder.push({"kind": "repeat", "entry": None, "count": builder.counter})
            if lowered != "repeat":
                body = text.split(":", 1)[1]
                builder.connect(builder.node(clean_label(body.rstrip(";")), "rect"))
            continue
        repeat_end = re.match(r"^repeat\s*while\s*\((.*?)\)\s*(?:is\s*\((.*?)\))?\s*(?:not\s*\((.*?)\))?$", text, re.I)
        if repeat_end:
            frame = builder.frame("repeat", number)
            builder.frames.pop()
            decision = builder.node(clean_label(repeat_end.group(1)), "rhombus")
            builder.connect(decision)
            first = f"rect-{frame['count'] + 1}"
            if first in diagram.node_map:
                diagram.add_edge(decision, first, clean_label(repeat_end.group(2) or ""), "dashed")
            builder.frontier = [(decision, clean_label(repeat_end.group(3) or ""))]
            continue
        if re.match(r"^(fork|split)$", lowered):
            bar = builder.node(lowered, "fork")
            builder.connect(bar)
            builder.push({"kind": lowered, "bar": bar, "ends": []})
            continue
        again = re.match(r"^(fork|split)\s+again$", lowered)
        if again:
            frame = builder.frame(again.group(1), number)
            frame["ends"].extend(builder.frontier)
            builder.frontier = [(frame["bar"], "")]
            continue
        join = re.match(r"^end\s*(fork|split|merge)\b.*$", lowered)
        if join:
            kind = "split" if join.group(1) == "split" else "fork"
            frame = builder.frame(kind, number)
            builder.frames.pop()
            builder.frontier = frame["ends"] + builder.frontier
            builder.connect(builder.node("join", "fork"))
            continue
        group = re.match(r"^(partition|group|package|rectangle|card)\s+(.+?)\s*\{?$", text, re.I)
        if group:
            label = clean_label(_strip_outside_quotes(group.group(2), r"(?:^|\s)#[\w]+"))
            builder.counter += 1
            node_id = f"group-{builder.counter}"
            diagram.add_node(node_id, label, "container", builder.parent(), container=True)
            if len(builder.groups) >= MAX_NESTING:
                _fail(f"line {number}: groups nested deeper than {MAX_NESTING}")
            builder.groups.append(node_id)
            continue
        if text == "}" or re.match(r"^end\s*group$", lowered):
            if builder.groups:
                builder.groups.pop()
            continue
        _record_unsupported(diagram, number)
    if action_parts is not None:
        _fail(f"line {action_line}: activity action is missing its closing ';'")
    if builder.frames:
        _fail(f"unclosed '{builder.frames[-1]['kind']}' block")


def _c4_arguments(text: str) -> list[str]:
    """Split a macro argument list on top-level commas, keeping quoted commas."""
    arguments: list[str] = []
    current: list[str] = []
    depth = 0
    quoted = False
    for char in text:
        if char == '"':
            quoted = not quoted
        elif not quoted and char == "(":
            depth += 1
        elif not quoted and char == ")":
            depth -= 1
        if char == "," and not quoted and depth == 0:
            arguments.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    arguments.append("".join(current).strip())
    return arguments


def parse_c4(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    builder = Builder(diagram)
    call = re.compile(r"^(\w+)\s*\((.*)\)\s*(\{)?$")
    deployment = False
    for number, text in lines:
        if _close_brace(builder, text):
            continue
        match = call.match(text)
        if match is None:
            _record_unsupported(diagram, number)
            continue
        name, body, opens = match.group(1), match.group(2), bool(match.group(3))
        lowered = name.casefold()
        positional: list[str] = []
        named: dict[str, str] = {}
        for argument in _c4_arguments(body):
            keyed = re.match(r"^\$(\w+)\s*=\s*(.*)$", argument)
            if keyed:
                named[keyed.group(1).casefold()] = clean_label(keyed.group(2))
            else:
                positional.append(clean_label(argument))
        if "link" in named:
            diagram.discarded["click_handlers"] += 1
        if C4_RELATION.match(text):
            if lowered.startswith("relindex") or lowered.startswith("birelindex"):
                positional = positional[1:]
            if len(positional) < 2:
                _fail(f"line {number}: {name} needs a source and a target")
            source = builder.endpoint(positional[0], "source")
            target = builder.endpoint(positional[1], "target")
            label = positional[2] if len(positional) > 2 else named.get("label", "")
            technology = positional[3] if len(positional) > 3 else named.get("techn", "")
            if technology:
                label = f"{label} [{technology}]" if label else f"[{technology}]"
            if "_back" in lowered:
                source, target = target, source
            diagram.add_edge(source, target, label, "solid", "arrow", bidirectional=lowered.startswith("birel"))
            continue
        if lowered.startswith("lay_"):
            diagram.discarded["layout_edges"] += 1
            continue
        if C4_ELEMENT.match(text):
            if not positional or not positional[0]:
                _fail(f"line {number}: {name} needs an alias")
            alias = positional[0]
            label = positional[1] if len(positional) > 1 and positional[1] else named.get("label", alias)
            container = lowered.endswith("boundary") or lowered.startswith(("deployment_node", "node")) or opens
            if lowered.startswith(("deployment_node", "node")):
                deployment = True
            shape = ("container" if container else "actor" if lowered.startswith("person")
                     else "cylinder" if "db" in lowered else "queue" if "queue" in lowered else "rect")
            node = builder.declare(Declaration(alias, label, [], opens), shape, container)
            fields: list[str] = []
            kind = re.sub(r"(_ext|_l|_r)+$", "", lowered)
            fields.append(f"kind: {kind}")
            if lowered.endswith("_ext") or "_ext_" in lowered:
                fields.append("external")
            if lowered.startswith(("container", "component")) and not lowered.endswith("boundary"):
                technology = positional[2] if len(positional) > 2 else named.get("techn", "")
                description = positional[3] if len(positional) > 3 else named.get("descr", "")
            elif lowered.startswith(("deployment_node", "node")) or lowered == "boundary":
                technology = positional[2] if len(positional) > 2 else named.get("type", "")
                description = positional[3] if len(positional) > 3 else named.get("descr", "")
            else:
                technology = named.get("type", "")
                description = positional[2] if len(positional) > 2 else named.get("descr", "")
            if technology:
                fields.append(f"technology: {technology}")
            if description:
                fields.append(f"description: {description}")
            for item in fields:
                if item not in node.fields:
                    node.fields.append(item)
            if opens:
                builder.push(alias)
            continue
        diagram.discarded["style_directives"] += 1
    if deployment:
        diagram.meta["c4 level"] = "deployment"
    includes = diagram.meta.get("includes (not followed)", "")
    level = re.search(r"C4_(Context|Container|Component|Dynamic|Deployment)", includes)
    if level:
        diagram.meta["c4 level"] = level.group(1).casefold()


def parse_tree(diagram: Diagram, lines: list[tuple[int, str]]) -> None:
    stack: list[tuple[int, str]] = []
    parts: list[str] | None = None
    pending: tuple[int, str] | None = None
    counter = 0
    side = ""

    def add(depth: int, label: str, shape: str, number: int) -> None:
        nonlocal counter
        while stack and stack[-1][0] >= depth:
            stack.pop()
        if depth > 1 and not stack:
            _fail(f"line {number}: item at depth {depth} has no parent")
        counter += 1
        node_id = f"topic-{counter}"
        parent = stack[-1][1] if stack else None
        node = diagram.add_node(node_id, label, shape)
        if side:
            node.fields.append(f"side: {side}")
        if parent is not None:
            diagram.add_edge(parent, node_id)
        if len(stack) >= MAX_NESTING:
            _fail(f"line {number}: tree nested deeper than {MAX_NESTING}")
        stack.append((depth, node_id))

    for number, text in lines:
        if parts is not None:
            if text.endswith(";"):
                parts.append(text[:-1])
                assert pending is not None
                add(pending[0], clean_label("\n".join(parts)), pending[1], number)
                parts = None
            else:
                parts.append(text)
            continue
        if re.match(r"^(left|right)\s+side$", text, re.I):
            side = text.split()[0].casefold()
            continue
        item = re.match(r"^([*+\-#]+)(\[[^\]]*\])?(_)?\s*(?:<<.*?>>\s*)?(.*)$", text)
        if item is None or len(set(item.group(1))) != 1:
            _record_unsupported(diagram, number)
            continue
        depth = len(item.group(1))
        shape = "text" if item.group(3) else "rect"
        body = item.group(4)
        if body.startswith(":") and not body.endswith(";"):
            parts = [body[1:]]
            pending = (depth, shape)
            continue
        if body.startswith(":"):
            body = body[1:-1]
        add(depth, clean_label(body), shape, number)
    if parts is not None:
        _fail("multi-line item is missing its closing ';'")


PARSERS: dict[str, Callable[[Diagram, list[tuple[int, str]]], None]] = {
    "sequence": parse_sequence,
    "class": parse_class,
    "component": parse_component,
    "deployment": parse_component,
    "usecase": parse_usecase,
    "state": parse_state,
    "activity": parse_activity,
    "legacy-activity": parse_legacy_activity,
    "c4": parse_c4,
    "mindmap": parse_tree,
    "wbs": parse_tree,
}


def parse_block(block: SourceBlock) -> Diagram:
    if block.start not in SUPPORTED_STARTS:
        hint = " (use dot_extract.py for Graphviz)" if block.start == "dot" else ""
        _fail(f"@start{block.start} is not supported{hint}; supported: @startuml, @startmindmap, @startwbs")
    diagram = Diagram(block.index, block.start, block.source_line)
    lines = prepare(diagram, block)
    if block.start == "uml":
        kind = detect_kind(lines)
        if kind == "component":
            first_words = {text.split(None, 1)[0].casefold() for _, text in lines if text.split()}
            if first_words & DEPLOYMENT_KEYWORDS:
                kind = "deployment"
        diagram.kind = kind
    PARSERS[diagram.kind](diagram, lines)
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


def _type_candidates(diagram: Diagram, shapes: dict[str, int]) -> list[str]:
    kind = diagram.kind
    if kind == "class":
        uml = any("(" in item for node in diagram.nodes for item in node.fields) or any(
            edge.arrowhead in {"inheritance", "realization"} for edge in diagram.edges
        )
        entities = shapes.get("entity", 0) >= max(1, shapes.get("class", 0))
        if entities and not uml:
            return ["ER / data model", "db-schema", "UML class"]
        return ["UML class", "ER / data model"] if uml else ["ER / data model", "UML class"]
    if kind == "activity":
        lanes = any(node.id.startswith("lane-") for node in diagram.nodes)
        return ["swimlane", "flowchart"] if lanes else ["flowchart", "process"]
    if kind == "c4":
        level = diagram.meta.get("c4 level", "")
        if level == "deployment":
            return ["deployment", "architecture"]
        if level == "dynamic":
            return ["architecture", "sequence"]
        return ["architecture", "high-level"]
    return {
        "sequence": ["sequence"],
        "component": ["architecture", "dependency graph"],
        "deployment": ["deployment", "architecture"],
        "usecase": ["flowchart", "architecture"],
        "state": ["state machine"],
        "legacy-activity": ["flowchart", "process"],
        "mindmap": ["tree", "nested"],
        "wbs": ["tree", "org chart"],
    }[kind]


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
    entry_points = [name(node) for node in leaves if node.out_degree and not node.in_degree]
    terminals = [name(node) for node in leaves if node.in_degree and not node.out_degree]
    orphans = [name(node) for node in leaves if not node.in_degree and not node.out_degree]
    candidates = _type_candidates(diagram, shapes)
    node_budget, edge_budget = BUDGETS.get(diagram.kind, DEFAULT_BUDGET)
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
    diagram = next((item for item in selected if item.index == block.index), None)
    if diagram is None:
        try:
            diagram = parse_block(block)
        except ExtractError as error:
            return f"[{block.index}] unparsed: {_escape_markdown(str(error))}"
    return f"[{diagram.index}] {diagram.kind} ({len(diagram.nodes)}n/{len(diagram.edges)}e)"


def digest(path: Path, blocks: list[SourceBlock], selected: list[Diagram], max_rows: int) -> str:
    output = [f"# PlantUML IR — {path.name}", ""]
    output.append(f"{len(blocks)} diagram(s): " + ", ".join(_block_summary(block, selected) for block in blocks))
    for diagram in selected:
        info = analyze(diagram)
        output.extend(
            [
                "",
                f"## Diagram {diagram.index} — {diagram.kind}",
                "",
                f"- source layout: none (PlantUML lays out at render time); direction: {diagram.direction}",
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
        discarded = diagram.discarded
        if discarded["style_directives"] or discarded["click_handlers"] or discarded["layout_edges"]:
            output.append(
                f"- discarded: {discarded['style_directives']} style directives, "
                f"{discarded['click_handlers']} links, {discarded['layout_edges']} layout-only edges"
            )
        if discarded["preprocessor_directives"]:
            output.append(
                f"- preprocessor: {discarded['preprocessor_directives']} directive(s) not followed or evaluated "
                "(ledger each)"
            )
        if diagram.unsupported_lines:
            shown = ", ".join(str(line) for line in diagram.unsupported_lines[:12])
            more = len(diagram.unsupported_lines) - 12
            output.append(
                f"- unsupported (not in IR; ledger each): {len(diagram.unsupported_lines)} statement(s) at line(s) {shown}"
                + (f" … +{more} more" if more > 0 else "")
            )
        if diagram.fragments:
            fragments = ", ".join(
                f"{item['kind']}({_escape_markdown(item['label'] or 'unlabeled')})" for item in diagram.fragments[:12]
            )
            output.append(f"- fragments: {fragments}")
        if diagram.notes:
            output.append(f"- notes: {'; '.join(_escape_markdown(note) for note in diagram.notes[:6])}")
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
    if selector is None:
        return blocks[:1]
    if selector == "all":
        supported = [block for block in blocks if block.start in SUPPORTED_STARTS]
        if not supported:
            _fail("no supported diagram (@startuml, @startmindmap, @startwbs) in this file")
        return supported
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
        print(f"plantuml_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    except RecursionError:
        print("plantuml_extract: input nests too deeply", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help=".puml/.plantuml/.pu/.iuml/.wsd file, or Markdown with plantuml fences")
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
