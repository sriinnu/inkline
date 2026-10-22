#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from infrastructure-as-code.

Trust boundary: this program parses bounded text. It never executes, renders,
fetches, or resolves anything: no includes, no module sources, no remote refs,
no templates. Every name, label and value is untrusted data and is emitted only
as inert text. Secret values are never emitted: Secret data, env values, tfvars,
and `.env` / key / state files are neither printed nor (for the files) opened.

Sources (auto-detected from a file or a directory):
  compose    Docker Compose (compose.y*ml, docker-compose*.y*ml)
  k8s        Kubernetes manifests, multi-document and Helm-rendered output
  terraform  *.tf resource / data / module blocks (brace scanner, not full HCL)
  cfn        CloudFormation / SAM, YAML or JSON

The output mirrors mermaid_extract.py: one diagram per source kind found, each
with nodes, edges, an `analysis` block, and a Markdown digest. Every node and
edge carries `data["evidence"]` of `verified` (explicit declaration or
reference) or `inferred` (name or host heuristics).

Usage:
    python3 infra_extract.py <file-or-dir> [--source auto|compose|k8s|terraform|cfn]
                             [--diagram N|all] [--json] [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, unsupported, malformed, or over limits.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, NoReturn


MAX_FILE_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_FILES = 300
MAX_WALK_ENTRIES = 20000
MAX_WALK_DEPTH = 12
MAX_NODES = 2000
MAX_EDGES = 5000
MAX_YAML_DEPTH = 40
MAX_YAML_LINES = 100000
MAX_YAML_NODES = 100000
MAX_YAML_DOCS = 1000
MAX_HCL_DEPTH = 24
MAX_LABEL = 120
SOURCES = ("compose", "k8s", "terraform", "cfn")
SKIP_DIRS = {".git", "node_modules", "vendor", ".terraform", ".venv", "__pycache__"}
SUPPORTED = "Docker Compose, Kubernetes manifests, Terraform (*.tf), CloudFormation/SAM"

SECRET_FILE = re.compile(
    r"^\.env|\.pem$|\.key$|\.p12$|\.pfx$|\.tfstate|\.tfvars|^id_(rsa|ed25519|ecdsa)",
    re.I,
)
SECRET_NAME = re.compile(
    r"PASSWORD|PASSWD|SECRET|TOKEN|KEY|CREDENTIAL|PRIVATE|(?:^|_)PWD(?:$|_)", re.I
)
COMPOSE_NAME = re.compile(r"^(?:compose|docker-compose[^/]*)\.ya?ml$", re.I)


def _configure_stdout_utf8() -> None:
    """Emit digests as UTF-8 even when Windows selects a legacy codepage."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="strict")


class ExtractError(Exception):
    """An input the extractor refuses. `main()` reports it and exits 2."""


def _fail(message: str) -> NoReturn:
    raise ExtractError(message)


# ---------------------------------------------------------------------------
# IR
# ---------------------------------------------------------------------------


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
    data: dict[str, Any] = field(default_factory=dict)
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
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Diagram:
    index: int
    kind: str
    source_line: int = 1
    direction: str = "LR"
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    fragments: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)
    discarded: dict[str, int] = field(
        default_factory=lambda: {"secret_values_withheld": 0, "includes_not_followed": 0}
    )
    _nodes_by_id: dict[str, Node] = field(default_factory=dict, init=False, repr=False)
    _edge_keys: set = field(default_factory=set, init=False, repr=False)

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
        data: dict[str, Any] | None = None,
    ) -> Node:
        existing = self._nodes_by_id.get(node_id)
        if existing is not None:
            if data:
                if data.get("evidence", "verified") == "verified" and existing.data.get(
                    "evidence"
                ) == "inferred":
                    existing.data = dict(data)
                    existing.data.setdefault("evidence", "verified")
                    existing.label = label or existing.label
                    existing.shape = shape
                    if parent in self._nodes_by_id and existing.parent is None:
                        existing.parent = parent
                        existing.depth = self._nodes_by_id[parent].depth + 1
                        self._nodes_by_id[parent].children.append(node_id)
                        self._nodes_by_id[parent].container = True
                else:
                    for key, value in data.items():
                        existing.data.setdefault(key, value)
            return existing
        if len(self.nodes) >= MAX_NODES:
            _fail(f"node limit exceeded (max {MAX_NODES})")
        parent_node = self._nodes_by_id.get(parent) if parent else None
        node = Node(
            id=node_id,
            label=label or node_id,
            shape=shape,
            parent=parent if parent_node is not None else None,
            depth=(parent_node.depth + 1) if parent_node is not None else 0,
            container=container,
            data=dict(data or {}),
        )
        node.data.setdefault("evidence", "verified")
        self.nodes.append(node)
        self._nodes_by_id[node_id] = node
        if parent_node is not None:
            parent_node.children.append(node_id)
            parent_node.container = True
        return node

    def link(self, source: str, target: str, label: str = "", evidence: str = "verified") -> None:
        if source == target or source not in self._nodes_by_id or target not in self._nodes_by_id:
            return
        key = (source, target)
        if key in self._edge_keys:
            return
        if len(self.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        self._edge_keys.add(key)
        self.edges.append(
            Edge(
                id=f"e{len(self.edges) + 1}",
                source=source,
                target=target,
                label=_clean(label, 60),
                style="solid" if evidence == "verified" else "dashed",
                order=len(self.edges) + 1,
                data={"evidence": evidence},
            )
        )


@dataclass
class SourceFile:
    rel: str
    kind: str
    docs: list[Any] = field(default_factory=list)
    text: str = ""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

_CONTROL = re.compile(r"[\x00-\x1f\x7f  ]+")


def _clean(value: Any, limit: int = MAX_LABEL) -> str:
    """Flatten any scalar to inert single-line text."""
    if isinstance(value, bool):
        value = "true" if value else "false"
    elif isinstance(value, (int, float)):
        value = str(value)
    if not isinstance(value, str):
        return ""
    text = _CONTROL.sub(" ", value).strip()
    return text[:limit]


def _d(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _l(value: Any) -> list:
    return value if isinstance(value, list) else []


def _scrub_image(value: str) -> str:
    if "@" in value and not re.search(r"@sha\d+:", value):
        value = value.rsplit("@", 1)[1]
    return value


def _hosts_in(value: str) -> list[str]:
    """Hostnames named by a value; used only for matching, never emitted."""
    hosts: list[str] = []
    for token in re.split(r"[\s,;|]+", value[:2048]):
        if not token:
            continue
        token = re.sub(r"^[A-Za-z][A-Za-z0-9+.\-]*://", "", token)
        authority = re.split(r"[/?#]", token, maxsplit=1)[0]
        if "@" in authority:
            authority = authority.rsplit("@", 1)[1]
        host = authority.split(":", 1)[0].strip("[]\"'")
        if host and re.fullmatch(r"[A-Za-z0-9_.\-]+", host):
            hosts.append(host)
    return hosts


# ---------------------------------------------------------------------------
# Bounded YAML subset
# ---------------------------------------------------------------------------

CFN_FUNCS = {
    "Sub", "Join", "Select", "Split", "If", "Equals", "Not", "And", "Or",
    "FindInMap", "Base64", "Cidr", "GetAZs", "ImportValue", "Transform", "Length",
    "ToJsonString",
}


def _strip_comment(line: str) -> str:
    quote: str | None = None
    i = 0
    n = len(line)
    while i < n:
        c = line[i]
        if quote:
            if quote == '"' and c == "\\":
                i += 2
                continue
            if c == quote:
                if quote == "'" and line[i + 1 : i + 2] == "'":
                    i += 2
                    continue
                quote = None
        elif c in "\"'" and (i == 0 or line[i - 1] in " \t[{,"):
            quote = c
        elif c == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
        i += 1
    return line


def _scan_quoted(text: str, start: int) -> int:
    """Index after the closing quote of the string opening at `start`, or -1."""
    quote = text[start]
    i = start + 1
    n = len(text)
    while i < n:
        c = text[i]
        if quote == '"' and c == "\\":
            i += 2
            continue
        if c == quote:
            if quote == "'" and text[i + 1 : i + 2] == "'":
                i += 2
                continue
            return i + 1
        i += 1
    return -1


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "/": "/", " ": " "}


def _unquote(text: str) -> str:
    quote = text[0]
    body = text[1:-1]
    if quote == "'":
        return body.replace("''", "'")
    out: list[str] = []
    i = 0
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            if nxt in "xuU":
                width = {"x": 2, "u": 4, "U": 8}[nxt]
                digits = body[i + 2 : i + 2 + width]
                try:
                    out.append(chr(int(digits, 16)))
                    i += 2 + width
                    continue
                except (ValueError, OverflowError):
                    pass
            out.append(_ESCAPES.get(nxt, nxt))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _plain(text: str) -> Any:
    if text in ("null", "Null", "NULL", "~"):
        return None
    if text in ("true", "True", "TRUE"):
        return True
    if text in ("false", "False", "FALSE"):
        return False
    if re.fullmatch(r"[-+]?\d{1,18}", text):
        return int(text)
    return text


def _apply_tag(tag: str, value: Any) -> Any:
    if tag.startswith("!"):
        return value
    if tag == "Ref":
        return {"Ref": value}
    if tag == "Condition":
        return {"Condition": value}
    if tag == "GetAtt":
        if isinstance(value, str):
            value = value.split(".", 1)
        return {"Fn::GetAtt": value}
    if tag in CFN_FUNCS:
        return {f"Fn::{tag}": value}
    return value


def _flow_balanced(text: str) -> bool:
    depth = 0
    seen = False
    quote: str | None = None
    i = 0
    while i < len(text):
        c = text[i]
        if quote:
            if quote == '"' and c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'" and (i == 0 or text[i - 1] in " \t[{,:"):
            quote = c
        elif c in "[{":
            depth += 1
            seen = True
        elif c in "]}":
            depth -= 1
        i += 1
    return seen and depth <= 0 and quote is None


class _Yaml:
    def __init__(self, lines: list[str], base: int, name: str) -> None:
        self.lines = lines
        self.base = base
        self.name = name
        self.i = 0
        self.anchors: dict[str, Any] = {}
        self.sizes: dict[str, int] = {}
        self.count = 0

    def err(self, message: str) -> NoReturn:
        _fail(f"{self.name}:{self.base + self.i + 1}: {message}")

    def tick(self, amount: int = 1) -> None:
        self.count += amount
        if self.count > MAX_YAML_NODES:
            self.err(
                f"YAML expands beyond {MAX_YAML_NODES} nodes (alias bomb or oversized document)"
            )

    def peek(self) -> tuple[int, str] | None:
        while self.i < len(self.lines):
            raw = self.lines[self.i]
            content = _strip_comment(raw).strip()
            if not content:
                self.i += 1
                continue
            indent = len(raw) - len(raw.lstrip(" "))
            if raw[indent : indent + 1] == "\t":
                self.err("tab used for indentation")
            return indent, content
        return None

    def document(self) -> Any:
        first = self.peek()
        if first is None:
            return None
        result = self.block(first[0], 0)
        if self.peek() is not None:
            self.err("unexpected content (bad indentation?)")
        return result

    def block(self, indent: int, depth: int) -> Any:
        if depth > MAX_YAML_DEPTH:
            self.err(f"nesting deeper than {MAX_YAML_DEPTH} levels")
        _, content = self.peek()  # type: ignore[misc]
        if content == "-" or content.startswith("- "):
            return self.sequence(indent, depth)
        if self.keysplit(content) is not None:
            return self.mapping(indent, depth)
        self.i += 1
        return self.value(content, indent - 1, False, False, depth)

    def sequence(self, indent: int, depth: int) -> list:
        items: list[Any] = []
        self.tick()
        while True:
            p = self.peek()
            if p is None or p[0] < indent:
                break
            if p[0] > indent:
                self.err("bad indentation")
            content = p[1]
            if not (content == "-" or content.startswith("- ")):
                break
            rest = content[1:]
            offset = 1 + (len(rest) - len(rest.lstrip(" ")))
            if not rest.strip():
                self.i += 1
                items.append(self.nested(indent, False, depth))
            else:
                raw = self.lines[self.i]
                self.lines[self.i] = " " * (indent + offset) + raw[indent + offset :]
                items.append(self.block(indent + offset, depth + 1))
            self.tick()
        return items

    def mapping(self, indent: int, depth: int) -> dict:
        result: dict[str, Any] = {}
        self.tick()
        while True:
            p = self.peek()
            if p is None or p[0] < indent:
                break
            if p[0] > indent:
                self.err("bad indentation")
            content = p[1]
            if content == "-" or content.startswith("- "):
                break
            split = self.keysplit(content)
            if split is None:
                self.err("expected `key: value`")
            key, rest = split
            self.i += 1
            value = self.value(rest, indent, True, True, depth)
            if key == "<<":
                sources = value if isinstance(value, list) else [value]
                for source in sources:
                    if isinstance(source, dict):
                        for k, v in source.items():
                            result.setdefault(k, v)
            else:
                result[key] = value
            self.tick()
        return result

    def keysplit(self, content: str) -> tuple[str, str] | None:
        first = content[0]
        if first in "\"'":
            end = _scan_quoted(content, 0)
            if end < 0:
                return None
            tail = content[end:].lstrip(" ")
            if tail.startswith(":") and (len(tail) == 1 or tail[1] == " "):
                return _unquote(content[:end]), tail[1:]
            return None
        if first in "[{!*&|>%@`":
            return None
        index = content.find(": ")
        if index < 0:
            if content.endswith(":"):
                index = len(content) - 1
            else:
                return None
        key = content[:index].rstrip()
        if not key:
            return None
        return key, content[index + 1 :]

    def nested(self, pind: int, in_map: bool, depth: int) -> Any:
        p = self.peek()
        if p is None:
            return None
        if p[0] > pind:
            return self.block(p[0], depth + 1)
        if in_map and p[0] == pind and (p[1] == "-" or p[1].startswith("- ")):
            return self.block(pind, depth + 1)
        return None

    def value(self, rest: str, pind: int, cont: bool, in_map: bool, depth: int) -> Any:
        rest = rest.strip()
        anchor: str | None = None
        tag: str | None = None
        while True:
            if rest.startswith("&"):
                m = re.match(r"&(\S+)\s*(.*)$", rest)
                anchor, rest = m.group(1), m.group(2)  # type: ignore[union-attr]
            elif rest.startswith("!"):
                m = re.match(r"!(\S*)\s*(.*)$", rest)
                tag, rest = m.group(1), m.group(2)  # type: ignore[union-attr]
            else:
                break
        start = self.count
        if rest == "":
            result = self.nested(pind, in_map, depth)
        elif rest[0] == "*":
            name = rest[1:].split()[0] if rest[1:].split() else ""
            if name not in self.anchors:
                self.err(f"unknown alias *{_clean(name, 40)}")
            self.tick(self.sizes[name])
            result = self.anchors[name]
        elif rest[0] in "|>":
            result = self.block_scalar(rest, pind)
        elif rest[0] in "[{":
            text = rest
            guard = 0
            while not _flow_balanced(text):
                if self.i >= len(self.lines) or guard > 2000:
                    self.err("unterminated flow collection")
                text += " " + _strip_comment(self.lines[self.i]).strip()
                self.i += 1
                guard += 1
            flow = _Flow(text, self, depth)
            result = flow.parse()
        elif rest[0] in "\"'":
            text = rest
            end = _scan_quoted(text, 0)
            guard = 0
            while end < 0:
                if self.i >= len(self.lines) or guard > 2000:
                    self.err("unterminated quoted string")
                text += " " + self.lines[self.i].strip()
                self.i += 1
                guard += 1
                end = _scan_quoted(text, 0)
            if text[end:].strip():
                self.err("unexpected text after quoted string")
            result = _unquote(text[:end])
        else:
            text = rest
            if cont:
                while True:
                    p = self.peek()
                    if p is None or p[0] <= pind:
                        break
                    text += " " + p[1]
                    self.i += 1
            result = _plain(text)
        self.tick()
        if tag:
            result = _apply_tag(tag, result)
        if anchor:
            self.anchors[anchor] = result
            self.sizes[anchor] = max(1, self.count - start)
        return result

    def block_scalar(self, header: str, pind: int) -> str:
        m = re.match(r"^([|>])([+-]?)(\d?)([+-]?)\s*$", header)
        if not m:
            self.err("bad block scalar header")
        style = m.group(1)
        chomp = m.group(2) or m.group(4)
        out: list[str] = []
        block_indent: int | None = None
        while self.i < len(self.lines):
            raw = self.lines[self.i]
            if not raw.strip():
                out.append("")
                self.i += 1
                continue
            indent = len(raw) - len(raw.lstrip(" "))
            if block_indent is None:
                if indent <= pind:
                    break
                block_indent = indent
            if indent < block_indent:
                break
            out.append(raw[block_indent:])
            self.i += 1
        trailing = 0
        while out and out[-1] == "":
            out.pop()
            trailing += 1
        if style == "|":
            text = "\n".join(out)
        else:
            pieces: list[str] = []
            for line in out:
                if line == "":
                    pieces.append("\n")
                elif pieces and pieces[-1] != "\n":
                    pieces.append(" " + line)
                else:
                    pieces.append(line)
            text = "".join(pieces)
        if chomp == "-":
            return text
        if chomp == "+":
            return text + "\n" * (1 + trailing)
        return text + "\n" if text else ""


class _Flow:
    """Flow collections: [a, b] and {k: v}."""

    def __init__(self, text: str, parent: _Yaml, depth: int) -> None:
        self.s = text
        self.i = 0
        self.p = parent
        self.base_depth = depth

    def ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t":
            self.i += 1

    def parse(self) -> Any:
        result = self.item(0, False)
        self.ws()
        if self.i != len(self.s):
            self.p.err("unexpected text after flow collection")
        return result

    def item(self, depth: int, key: bool) -> Any:
        if depth + self.base_depth > MAX_YAML_DEPTH:
            self.p.err(f"nesting deeper than {MAX_YAML_DEPTH} levels")
        self.ws()
        s = self.s
        if self.i >= len(s):
            self.p.err("unterminated flow collection")
        c = s[self.i]
        self.p.tick()
        if c == "[":
            self.i += 1
            items: list[Any] = []
            while True:
                self.ws()
                if self.i >= len(s):
                    self.p.err("unterminated flow sequence")
                if s[self.i] == "]":
                    self.i += 1
                    return items
                items.append(self.item(depth + 1, False))
                self.ws()
                if self.i < len(s) and s[self.i] == ",":
                    self.i += 1
        if c == "{":
            self.i += 1
            result: dict[str, Any] = {}
            while True:
                self.ws()
                if self.i >= len(s):
                    self.p.err("unterminated flow mapping")
                if s[self.i] == "}":
                    self.i += 1
                    return result
                k = self.item(depth + 1, True)
                self.ws()
                value: Any = None
                if self.i < len(s) and s[self.i] == ":":
                    self.i += 1
                    self.ws()
                    if self.i < len(s) and s[self.i] not in ",}":
                        value = self.item(depth + 1, False)
                result[str(k) if not isinstance(k, (dict, list)) else "?"] = value
                self.ws()
                if self.i < len(s) and s[self.i] == ",":
                    self.i += 1
        if c in "\"'":
            end = _scan_quoted(s, self.i)
            if end < 0:
                self.p.err("unterminated quoted string")
            text = _unquote(s[self.i : end])
            self.i = end
            return text
        if c == "*":
            m = re.compile(r"\*([^\s,\]\}]+)").match(s, self.i)
            name = m.group(1) if m else ""
            if name not in self.p.anchors:
                self.p.err(f"unknown alias *{_clean(name, 40)}")
            self.p.tick(self.p.sizes[name])
            self.i = m.end()  # type: ignore[union-attr]
            return self.p.anchors[name]
        if c == "!":
            m = re.compile(r"!(\S*?)(?=[\s,\]\}]|$)").match(s, self.i)
            tag = m.group(1) if m else ""
            self.i = m.end() if m else self.i + 1
            return _apply_tag(tag, self.item(depth + 1, key))
        if c == "&":
            m = re.compile(r"&([^\s,\]\}]+)").match(s, self.i)
            name = m.group(1) if m else ""
            self.i = m.end() if m else self.i + 1
            start = self.p.count
            value = self.item(depth + 1, key)
            self.p.anchors[name] = value
            self.p.sizes[name] = max(1, self.p.count - start)
            return value
        j = self.i
        while j < len(s):
            ch = s[j]
            if ch in ",]}":
                break
            if key and ch == ":" and (j + 1 >= len(s) or s[j + 1] in " ,]}"):
                break
            j += 1
        text = s[self.i : j].strip()
        self.i = j
        return _plain(text) if text else None


def parse_yaml_documents(text: str, name: str) -> list[Any]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if len(lines) > MAX_YAML_LINES:
        _fail(f"{name}: more than {MAX_YAML_LINES} lines")
    chunks: list[tuple[int, list[str]]] = []
    current: list[str] = []
    start = 0
    for index, line in enumerate(lines):
        if line.startswith("---") and (len(line) == 3 or line[3] in " \t"):
            if any(item.strip() and not item.lstrip().startswith("#") for item in current):
                chunks.append((start, current))
            rest = line[3:].strip()
            current = [rest] if rest and not rest.startswith("#") else []
            start = index + 1
        elif line.startswith("...") and len(line) == 3:
            if any(item.strip() and not item.lstrip().startswith("#") for item in current):
                chunks.append((start, current))
            current = []
            start = index + 1
        elif line.startswith("%") and not current:
            continue
        else:
            if not current:
                start = index
            current.append(line)
    if any(item.strip() and not item.lstrip().startswith("#") for item in current):
        chunks.append((start, current))
    if len(chunks) > MAX_YAML_DOCS:
        _fail(f"{name}: more than {MAX_YAML_DOCS} YAML documents")
    documents: list[Any] = []
    for base, chunk in chunks:
        try:
            documents.append(_Yaml(chunk, base, name).document())
        except RecursionError:
            _fail(f"{name}: nesting too deep")
    return documents


# ---------------------------------------------------------------------------
# Reading files
# ---------------------------------------------------------------------------


def _read_bounded(path: Path, label: str) -> str:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_FILE_BYTES + 1)
    except OSError as error:
        _fail(f"{label}: {error.strerror or error}")
    if len(data) > MAX_FILE_BYTES:
        _fail(f"{label}: file exceeds the {MAX_FILE_BYTES // 1024} KiB limit")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        _fail(f"{label}: source is not valid UTF-8 text")


def _is_template(text: str) -> bool:
    return "{{" in text and "AWSTemplateFormatVersion" not in text and "AWS::" not in text


def _is_cfn(doc: Any) -> bool:
    if not isinstance(doc, dict):
        return False
    resources = doc.get("Resources")
    if "AWSTemplateFormatVersion" in doc and isinstance(resources, dict):
        return True
    if isinstance(resources, dict):
        return any(
            isinstance(v, dict) and isinstance(v.get("Type"), str) and v["Type"].startswith(
                ("AWS::", "Custom::", "Alexa::")
            )
            for v in list(resources.values())[:50]
        )
    return False


def _k8s_docs(docs: list[Any]) -> list[dict]:
    found: list[dict] = []
    for doc in docs:
        if isinstance(doc, dict) and isinstance(doc.get("apiVersion"), str) and isinstance(
            doc.get("kind"), str
        ):
            if doc["kind"].endswith("List") and isinstance(doc.get("items"), list):
                found.extend(
                    i for i in doc["items"] if isinstance(i, dict) and isinstance(i.get("kind"), str)
                )
            else:
                found.append(doc)
    return found


def _is_compose(doc: Any, name: str) -> bool:
    if not isinstance(doc, dict):
        return False
    if isinstance(doc.get("services"), dict):
        return True
    return bool(COMPOSE_NAME.match(name)) and any(k in doc for k in ("volumes", "networks"))


def classify(rel: str, text: str, forced: str | None, direct: bool) -> SourceFile | None:
    """Return a SourceFile, None when unrecognized (dir mode), or fail (direct)."""
    name = rel.rsplit("/", 1)[-1]
    lower = name.lower()
    if lower.endswith(".tf"):
        if forced not in (None, "terraform"):
            if direct:
                _fail(f"{name}: not a {forced} file")
            return None
        return SourceFile(rel, "terraform", text=text)
    if forced == "terraform":
        if direct:
            _fail(f"{name}: not a Terraform file (expected *.tf)")
        return None
    if _is_template(text):
        if direct:
            _fail(f"{name}: template file (contains '{{{{'); render it first, then import the output")
        return None
    if lower.endswith(".json"):
        try:
            docs = [json.loads(text)]
        except (ValueError, RecursionError):
            if direct:
                _fail(f"{name}: invalid JSON")
            return None
    else:
        docs = parse_yaml_documents(text, name) if direct else _try_yaml(text, name)
        if docs is None:
            return None
    kinds: list[str] = []
    if any(_is_cfn(d) for d in docs):
        kinds.append("cfn")
    k8s = _k8s_docs(docs)
    if k8s:
        kinds.append("k8s")
    if any(_is_compose(d, name) for d in docs):
        kinds.append("compose")
    if forced:
        if forced not in kinds:
            if direct:
                _fail(f"{name}: not a {forced} file")
            return None
        kind = forced
    elif kinds:
        kind = kinds[0]
    else:
        if direct:
            _fail(f"{name}: not a recognized infrastructure file (supported: {SUPPORTED})")
        return None
    if kind == "k8s":
        docs = k8s
    elif kind == "cfn":
        docs = [d for d in docs if _is_cfn(d)][:1]
    else:
        docs = [d for d in docs if _is_compose(d, name)][:1]
    return SourceFile(rel, kind, docs=docs)


def _try_yaml(text: str, name: str) -> list[Any] | None:
    if not re.search(r"services:|kind:|Resources:|AWSTemplateFormatVersion", text):
        return None
    try:
        return parse_yaml_documents(text, name)
    except ExtractError:
        return None


@dataclass
class Scan:
    files: list[SourceFile] = field(default_factory=list)
    skipped_secret: int = 0
    skipped_template: int = 0
    skipped_oversize: int = 0
    skipped_unrecognized: int = 0
    truncated: bool = False

    def notes(self) -> list[str]:
        notes: list[str] = []
        if self.skipped_secret:
            notes.append(f"{self.skipped_secret} secret-bearing file(s) were not opened")
        if self.skipped_template:
            notes.append(f"{self.skipped_template} templated file(s) containing '{{{{' were skipped")
        if self.skipped_oversize:
            notes.append(f"{self.skipped_oversize} oversized file(s) were skipped")
        if self.skipped_unrecognized:
            notes.append(f"{self.skipped_unrecognized} yaml/json file(s) were not infrastructure")
        if self.truncated:
            notes.append("directory walk stopped at its file or size cap")
        return notes


def collect(path: Path, source: str) -> Scan:
    forced = None if source == "auto" else source
    scan = Scan()
    if path.is_file():
        if SECRET_FILE.search(path.name):
            _fail(f"{path.name}: refusing to read a secret-bearing file")
        suffix = path.suffix.lower()
        if suffix not in (".tf", ".yml", ".yaml", ".json"):
            _fail(f"{path.name}: unsupported file type (supported: {SUPPORTED})")
        text = _read_bounded(path, path.name)
        sf = classify(path.name, text, forced, True)
        assert sf is not None
        scan.files.append(sf)
        return scan
    if not path.is_dir():
        _fail(f"{path}: no such file or directory")
    visited = 0
    total = 0
    pending: list[tuple[Path, int]] = [(path, 0)]
    while pending and not scan.truncated:
        directory, depth = pending.pop(0)
        try:
            entries = sorted(os.scandir(directory), key=lambda e: e.name)
        except OSError:
            continue
        subdirs: list[tuple[Path, int]] = []
        for entry in entries:
            visited += 1
            if visited > MAX_WALK_ENTRIES or len(scan.files) >= MAX_FILES:
                scan.truncated = True
                break
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if entry.name not in SKIP_DIRS and depth < MAX_WALK_DEPTH:
                        subdirs.append((Path(entry.path), depth + 1))
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
            except OSError:
                continue
            lower = entry.name.lower()
            if not lower.endswith((".tf", ".yml", ".yaml", ".json")):
                if SECRET_FILE.search(entry.name):
                    scan.skipped_secret += 1
                continue
            if SECRET_FILE.search(entry.name):
                scan.skipped_secret += 1
                continue
            try:
                size = entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
            if size > MAX_FILE_BYTES:
                scan.skipped_oversize += 1
                continue
            total += size
            if total > MAX_TOTAL_BYTES:
                scan.truncated = True
                break
            rel = Path(entry.path).relative_to(path).as_posix()
            try:
                text = _read_bounded(Path(entry.path), rel)
            except ExtractError:
                scan.skipped_unrecognized += 1
                continue
            if lower.endswith(".json") and '"Resources"' not in text and '"apiVersion"' not in text:
                continue
            if _is_template(text) and not lower.endswith(".tf"):
                scan.skipped_template += 1
                continue
            sf = classify(rel, text, forced, False)
            if sf is None:
                if lower.endswith((".yml", ".yaml", ".json")):
                    scan.skipped_unrecognized += 1
                continue
            scan.files.append(sf)
        pending.extend(subdirs)
    return scan


# ---------------------------------------------------------------------------
# Docker Compose
# ---------------------------------------------------------------------------


def _port_text(entry: Any) -> str:
    if isinstance(entry, dict):
        pub = _clean(entry.get("published"), 12)
        tgt = _clean(entry.get("target"), 12)
        return f"{pub}:{tgt}" if pub else tgt
    return _clean(entry, 40)


def _env_pairs(value: Any) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, item in value.items():
            pairs.append((_clean(key, 80), item if isinstance(item, str) else _clean(item, 200)))
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                name, _, val = item.partition("=")
                pairs.append((_clean(name, 80), val))
    return [(n, v) for n, v in pairs if n][:200]


def build_compose(files: list[SourceFile]) -> Diagram:
    diagram = Diagram(0, "compose")
    multi = len(files) > 1
    for sf in files:
        doc = _d(sf.docs[0]) if sf.docs else {}
        prefix = f"{sf.rel.rsplit('.', 1)[0]}/" if multi else ""
        services = _d(doc.get("services"))
        volumes_decl = _d(doc.get("volumes"))
        networks_decl = _d(doc.get("networks"))
        if doc.get("include") is not None:
            diagram.discarded["includes_not_followed"] += len(_l(doc.get("include"))) or 1
        for net in networks_decl:
            name = _clean(net, 80)
            diagram.add_node(prefix + "net:" + name, name, "container", None, True,
                             {"kind": "network", "file": sf.rel})
        for vol in volumes_decl:
            name = _clean(vol, 80)
            diagram.add_node(prefix + "vol:" + name, name, "cylinder", None, False,
                             {"kind": "volume", "file": sf.rel})
        for kind, key in (("secret", "secrets"), ("config", "configs")):
            for item in _d(doc.get(key)):
                name = _clean(item, 80)
                diagram.add_node(f"{prefix}{kind}:{name}", name, "document", None, False,
                                 {"kind": kind, "file": sf.rel})
        names = {_clean(n, 80): n for n in services}
        for raw_name, spec in services.items():
            name = _clean(raw_name, 80)
            spec = _d(spec)
            nets = spec.get("networks")
            net_names = [_clean(n, 80) for n in (nets if isinstance(nets, (list, dict)) else [])]
            net_names = [n for n in net_names if n]
            parent = None
            if net_names and net_names[0] != "default":
                parent = prefix + "net:" + net_names[0]
                diagram.add_node(parent, net_names[0], "container", None, True,
                                 {"kind": "network", "file": sf.rel})
            pairs = _env_pairs(spec.get("environment"))
            data: dict[str, Any] = {"kind": "service", "file": sf.rel, "evidence": "verified"}
            image = _clean(spec.get("image"), 200)
            if image:
                data["image"] = _scrub_image(image)
            build = spec.get("build")
            if isinstance(build, dict):
                build = build.get("context")
            if build is not None and _clean(build, 200):
                data["build"] = _clean(build, 200)
            ports = [_port_text(p) for p in _l(spec.get("ports"))[:30]]
            if ports:
                data["ports"] = [p for p in ports if p]
            if net_names:
                data["networks"] = net_names
            if pairs:
                data["env_names"] = [n for n, _ in pairs][:40]
                diagram.discarded["secret_values_withheld"] += sum(
                    1 for n, v in pairs if SECRET_NAME.search(n)
                )
            env_files = spec.get("env_file")
            if env_files:
                data["env_files"] = len(env_files) if isinstance(env_files, list) else 1
            sid = prefix + name
            diagram.add_node(sid, name, "rect", parent, False, data)
        for raw_name, spec in services.items():
            name = _clean(raw_name, 80)
            spec = _d(spec)
            sid = prefix + name

            def stub(target: str) -> str:
                tid = prefix + _clean(target, 80)
                diagram.add_node(tid, _clean(target, 80), "rect", None, False,
                                 {"kind": "service", "external": True, "evidence": "inferred"})
                return tid

            deps = spec.get("depends_on")
            if isinstance(deps, dict):
                for dep, detail in deps.items():
                    cond = _clean(_d(detail).get("condition"), 30)
                    diagram.link(sid, stub(dep), f"depends_on ({cond})" if cond else "depends_on")
            else:
                for dep in _l(deps):
                    if isinstance(dep, str):
                        diagram.link(sid, stub(dep), "depends_on")
            for link in _l(spec.get("links")):
                if isinstance(link, str):
                    diagram.link(sid, stub(link.split(":", 1)[0]), "link")
            for src in _l(spec.get("volumes_from")):
                if isinstance(src, str):
                    diagram.link(sid, stub(src.split(":", 1)[0].removeprefix("service:")), "volumes_from")
            mode = spec.get("network_mode")
            if isinstance(mode, str) and mode.startswith("service:"):
                diagram.link(sid, stub(mode[8:]), "network_mode")
            for entry in _l(spec.get("volumes")):
                source = target = ""
                if isinstance(entry, str):
                    parts = entry.split(":")
                    if len(parts) >= 2:
                        source, target = parts[0], parts[1]
                elif isinstance(entry, dict):
                    if entry.get("type") in (None, "volume", "bind") and isinstance(entry.get("source"), str):
                        source = entry["source"]
                        target = _clean(entry.get("target"), 60)
                if not source:
                    continue
                named = (
                    source in volumes_decl
                    or not (source.startswith((".", "/", "~")) or "/" in source or "\\" in source
                            or re.match(r"^[A-Za-z]$", source))
                )
                if named:
                    vid = prefix + "vol:" + _clean(source, 80)
                    diagram.add_node(vid, _clean(source, 80), "cylinder", None, False,
                                     {"kind": "volume", "evidence": "inferred"})
                    diagram.link(sid, vid, target)
            for kind, key in (("secret", "secrets"), ("config", "configs")):
                for item in _l(spec.get(key)):
                    ref = item.get("source") if isinstance(item, dict) else item
                    if isinstance(ref, str):
                        tid = f"{prefix}{kind}:{_clean(ref, 80)}"
                        diagram.add_node(tid, _clean(ref, 80), "document", None, False,
                                         {"kind": kind, "evidence": "inferred"})
                        diagram.link(sid, tid, kind)
            for env_name, env_value in _env_pairs(spec.get("environment")):
                if SECRET_NAME.search(env_name) or not isinstance(env_value, str):
                    continue
                for host in _hosts_in(env_value):
                    if host in names and prefix + _clean(host, 80) != sid:
                        diagram.link(sid, prefix + _clean(host, 80), env_name, "inferred")
        diagram.meta.setdefault("files", []).append(sf.rel)
    return diagram


# ---------------------------------------------------------------------------
# Kubernetes
# ---------------------------------------------------------------------------

WORKLOADS = {"Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob", "ReplicaSet", "Pod"}
HANDLED = WORKLOADS | {"Service", "Ingress", "ConfigMap", "Secret", "PersistentVolumeClaim", "Namespace"}


@dataclass
class K8sResource:
    kind: str
    name: str
    ns: str
    doc: dict
    file: str
    id: str = ""


def _pod_spec(kind: str, doc: dict) -> dict:
    spec = _d(doc.get("spec"))
    if kind == "Pod":
        return spec
    if kind == "CronJob":
        spec = _d(_d(spec.get("jobTemplate")).get("spec"))
    return _d(_d(spec.get("template")).get("spec"))


def _pod_labels(kind: str, doc: dict) -> dict:
    if kind == "Pod":
        return _d(_d(doc.get("metadata")).get("labels"))
    spec = _d(doc.get("spec"))
    if kind == "CronJob":
        spec = _d(_d(spec.get("jobTemplate")).get("spec"))
    return _d(_d(_d(spec.get("template")).get("metadata")).get("labels"))


def build_k8s(files: list[SourceFile]) -> Diagram:
    diagram = Diagram(0, "k8s")
    resources: list[K8sResource] = []
    ignored: dict[str, int] = {}
    explicit_ns = False
    for sf in files:
        for doc in sf.docs:
            kind = _clean(doc.get("kind"), 60)
            meta = _d(doc.get("metadata"))
            name = _clean(meta.get("name"), 80)
            if kind == "Namespace" and name:
                explicit_ns = True
                resources.append(K8sResource(kind, name, name, doc, sf.rel))
                continue
            if kind not in HANDLED:
                ignored[kind or "?"] = ignored.get(kind or "?", 0) + 1
                continue
            if not name:
                continue
            ns = _clean(meta.get("namespace"), 63)
            if ns:
                explicit_ns = True
            resources.append(K8sResource(kind, name, ns or "default", doc, sf.rel))
        diagram.meta.setdefault("files", []).append(sf.rel)
    use_ns = explicit_ns
    counts: dict[tuple[str, str], set] = {}
    for r in resources:
        if r.kind != "Namespace":
            counts.setdefault((r.kind, r.name), set()).add(r.ns)
    for r in resources:
        if r.kind == "Namespace":
            continue
        base = f"{r.kind.lower()}/{r.name}"
        r.id = f"{r.ns}/{base}" if len(counts[(r.kind, r.name)]) > 1 else base
    if use_ns:
        for r in resources:
            if r.kind == "Namespace":
                diagram.add_node("ns:" + r.name, r.name, "container", None, True,
                                 {"kind": "namespace", "file": r.file})
        for r in resources:
            if r.kind != "Namespace":
                diagram.add_node("ns:" + r.ns, r.ns, "container", None, True,
                                 {"kind": "namespace", "evidence": "inferred"})
    shapes = {"Service": "hexagon", "Ingress": "hexagon", "ConfigMap": "document",
              "Secret": "document", "PersistentVolumeClaim": "cylinder"}
    for r in resources:
        if r.kind == "Namespace":
            continue
        spec = _d(r.doc.get("spec"))
        data: dict[str, Any] = {"kind": r.kind, "file": r.file, "evidence": "verified"}
        if use_ns:
            data["namespace"] = r.ns
        if r.kind in WORKLOADS:
            pod = _pod_spec(r.kind, r.doc)
            containers = [_d(c) for c in _l(pod.get("containers")) + _l(pod.get("initContainers"))]
            images = [_scrub_image(_clean(c.get("image"), 200)) for c in containers if c.get("image")]
            if images:
                data["images"] = images[:8]
            ports = [
                f"{_clean(_d(p).get('containerPort'), 8)}"
                for c in containers for p in _l(c.get("ports"))
                if _d(p).get("containerPort") is not None
            ]
            if ports:
                data["ports"] = ports[:20]
            env_names = [
                _clean(_d(e).get("name"), 80)
                for c in containers for e in _l(c.get("env")) if _d(e).get("name")
            ]
            if env_names:
                data["env_names"] = env_names[:40]
                diagram.discarded["secret_values_withheld"] += sum(
                    1 for n in env_names if SECRET_NAME.search(n)
                )
            if isinstance(spec.get("replicas"), int) and not isinstance(spec["replicas"], bool):
                data["replicas"] = spec["replicas"]
            if r.kind == "CronJob":
                data["schedule"] = _clean(spec.get("schedule"), 40)
        elif r.kind == "Service":
            data["service_type"] = _clean(spec.get("type"), 20) or "ClusterIP"
            data["ports"] = [
                _clean(_d(p).get("port"), 8) for p in _l(spec.get("ports"))[:20] if _d(p).get("port") is not None
            ]
        elif r.kind == "Ingress":
            hosts = [_clean(_d(x).get("host"), 100) for x in _l(spec.get("rules"))]
            data["hosts"] = [h for h in hosts if h][:10]
        elif r.kind == "ConfigMap":
            data["keys"] = len(_d(r.doc.get("data"))) + len(_d(r.doc.get("binaryData")))
        elif r.kind == "Secret":
            n = len(_d(r.doc.get("data"))) + len(_d(r.doc.get("stringData")))
            diagram.discarded["secret_values_withheld"] += n
            data["keys"] = n
        diagram.add_node(
            r.id, r.name, shapes.get(r.kind, "rect"), ("ns:" + r.ns) if use_ns else None, False, data
        )
    by_key = {(r.kind, r.ns, r.name): r for r in resources if r.kind != "Namespace"}
    services = [r for r in resources if r.kind == "Service"]
    workloads = [r for r in resources if r.kind in WORKLOADS]

    def ensure(kind: str, ns: str, name: str) -> str | None:
        name = _clean(name, 80)
        if not name:
            return None
        found = by_key.get((kind, ns, name))
        if found:
            return found.id
        counted = counts.get((kind, name))
        ident = f"{ns}/{kind.lower()}/{name}" if counted and ns not in counted else f"{kind.lower()}/{name}"
        diagram.add_node(ident, name, shapes.get(kind, "rect"), ("ns:" + ns) if use_ns else None,
                         False, {"kind": kind, "external": True, "evidence": "inferred"})
        return ident

    selects: set[tuple[str, str]] = set()
    for svc in services:
        selector = {k: v for k, v in _d(_d(svc.doc.get("spec")).get("selector")).items()
                    if isinstance(k, str) and isinstance(v, (str, int, bool))}
        if not selector:
            continue
        for w in workloads:
            if w.ns != svc.ns:
                continue
            labels = _pod_labels(w.kind, w.doc)
            if all(str(labels.get(k)) == str(v) for k, v in selector.items() if k in labels) and all(
                k in labels for k in selector
            ):
                diagram.link(svc.id, w.id, "selector")
                selects.add((svc.id, w.id))
    for r in resources:
        if r.kind != "Ingress":
            continue
        spec = _d(r.doc.get("spec"))
        backends: list[tuple[Any, str]] = []

        def backend_name(b: Any) -> Any:
            b = _d(b)
            return _d(b.get("service")).get("name") or b.get("serviceName")

        if spec.get("defaultBackend") or spec.get("backend"):
            backends.append((backend_name(spec.get("defaultBackend") or spec.get("backend")), "default"))
        for rule in _l(spec.get("rules")):
            for p in _l(_d(_d(_d(rule).get("http"))).get("paths")):
                backends.append((backend_name(_d(p).get("backend")), _clean(_d(p).get("path"), 60) or "/"))
        for name, label in backends:
            target = ensure("Service", r.ns, name) if isinstance(name, str) else None
            if target:
                diagram.link(r.id, target, label)
    for w in workloads:
        pod = _pod_spec(w.kind, w.doc)
        containers = [_d(c) for c in _l(pod.get("containers")) + _l(pod.get("initContainers"))]
        refs: list[tuple[str, Any, str]] = []
        for c in containers:
            for ef in _l(c.get("envFrom")):
                ef = _d(ef)
                refs.append(("ConfigMap", _d(ef.get("configMapRef")).get("name"), "envFrom"))
                refs.append(("Secret", _d(ef.get("secretRef")).get("name"), "envFrom"))
            for e in _l(c.get("env")):
                vf = _d(_d(e).get("valueFrom"))
                refs.append(("ConfigMap", _d(vf.get("configMapKeyRef")).get("name"), "env"))
                refs.append(("Secret", _d(vf.get("secretKeyRef")).get("name"), "env"))
        for vol in _l(pod.get("volumes")):
            vol = _d(vol)
            refs.append(("ConfigMap", _d(vol.get("configMap")).get("name"), "volume"))
            refs.append(("Secret", _d(vol.get("secret")).get("secretName"), "volume"))
            refs.append(("PersistentVolumeClaim", _d(vol.get("persistentVolumeClaim")).get("claimName"), "volume"))
            for src in _l(_d(vol.get("projected")).get("sources")):
                src = _d(src)
                refs.append(("ConfigMap", _d(src.get("configMap")).get("name"), "volume"))
                refs.append(("Secret", _d(src.get("secret")).get("name"), "volume"))
        for kind, name, label in refs:
            if isinstance(name, str):
                target = ensure(kind, w.ns, name)
                if target:
                    diagram.link(w.id, target, label)
        svc_index = {(s.ns, s.name): s for s in services}
        for c in containers:
            for e in _l(c.get("env")):
                e = _d(e)
                env_name = _clean(e.get("name"), 80)
                value = e.get("value")
                if not env_name or SECRET_NAME.search(env_name) or not isinstance(value, str):
                    continue
                for host in _hosts_in(value):
                    parts = host.split(".")
                    ns = w.ns
                    if len(parts) >= 3 and parts[2] == "svc":
                        ns = parts[1]
                    elif len(parts) == 2:
                        ns = parts[1]
                    target_svc = svc_index.get((ns, parts[0]))
                    if target_svc and (target_svc.id, w.id) not in selects:
                        diagram.link(w.id, target_svc.id, env_name, "inferred")
    if ignored:
        diagram.notes.append(
            "ignored kinds: "
            + ", ".join(f"{k} ({v})" for k, v in sorted(ignored.items())[:12])
        )
    return diagram


# ---------------------------------------------------------------------------
# Terraform
# ---------------------------------------------------------------------------


class _Unbalanced(Exception):
    pass


_SPECIAL = re.compile(r"[{}\"#/<]")
_HEREDOC = re.compile(r"<<-?([A-Za-z_][\w]*)[ \t]*\r?\n")
_STRING_MARK = re.compile(r"[\\\"$%\n]")


class _Hcl:
    def __init__(self, text: str) -> None:
        self.t = text
        self.n = len(text)

    def lex(self, i: int, depth: int, segs: list[str]) -> int:
        """Lex code until the unmatched `}`; returns the index after it."""
        if depth > MAX_HCL_DEPTH:
            raise _Unbalanced()
        t, n = self.t, self.n
        level = 0
        run = i
        while True:
            m = _SPECIAL.search(t, i)
            if m is None:
                raise _Unbalanced()
            j = m.start()
            c = t[j]
            if c == "{":
                level += 1
                i = j + 1
            elif c == "}":
                if level == 0:
                    segs.append(t[run:j])
                    return j + 1
                level -= 1
                i = j + 1
            elif c == '"':
                segs.append(t[run:j])
                i = self.string(j + 1, depth + 1, segs)
                run = i
            elif c == "#" or (c == "/" and t.startswith("//", j)):
                segs.append(t[run:j])
                k = t.find("\n", j)
                i = n if k < 0 else k
                run = i
            elif c == "/" and t.startswith("/*", j):
                segs.append(t[run:j])
                k = t.find("*/", j + 2)
                i = n if k < 0 else k + 2
                run = i
            elif c == "<":
                h = _HEREDOC.match(t, j)
                if h is None:
                    i = j + 1
                else:
                    segs.append(t[run:j])
                    i = self.heredoc(h, depth + 1, segs)
                    run = i
            else:
                i = j + 1

    def string(self, i: int, depth: int, segs: list[str]) -> int:
        t = self.t
        while True:
            m = _STRING_MARK.search(t, i)
            if m is None:
                return self.n
            j = m.start()
            c = t[j]
            if c == "\\":
                i = j + 2
            elif c == '"':
                return j + 1
            elif c == "\n":
                return j
            elif t.startswith("$${", j) or t.startswith("%%{", j):
                i = j + 3
            elif t.startswith("${", j) or t.startswith("%{", j):
                i = self.lex(j + 2, depth + 1, segs)
            else:
                i = j + 1

    def heredoc(self, match: re.Match, depth: int, segs: list[str]) -> int:
        t, n = self.t, self.n
        ident = match.group(1)
        pos = match.end()
        while pos < n:
            eol = t.find("\n", pos)
            end = n if eol < 0 else eol
            if t[pos:end].strip() == ident:
                return end
            k = pos
            while True:
                j = t.find("${", k, end)
                if j < 0:
                    break
                if j > 0 and t[j - 1] == "$":
                    k = j + 2
                    continue
                k = self.lex(j + 2, depth + 1, segs)
                if k > end:
                    break
            pos = max(k, end) if k > end else end + 1
        return n


_TF_HEADER = re.compile(
    r"(resource|data|module|provider|variable|output|locals|terraform|moved|import|check|removed)\b"
    r"((?:[ \t]+(?:\"[^\"\n]*\"|[A-Za-z_][\w\-]*))*)[ \t]*\{"
)
_TF_TOKEN = re.compile(r"[ \t]*(?:#|//)[^\n]*|/\*.*?\*/|\s+", re.S)
_TF_LABEL = re.compile(r"\"([^\"\n]*)\"|([A-Za-z_][\w\-]*)")
_TF_REF = re.compile(
    r"(?P<assign>(?<![\w.\-])[A-Za-z_][\w\-]*(?=[ \t]*=(?![=>])))"
    r"|(?P<ref>(?<![\w.\-])(?:data\.)?[A-Za-z_][\w\-]*\.[A-Za-z_][\w\-]*)"
)
_TF_DEPENDS = re.compile(r"depends_on\s*=\s*\[([^\]]*)\]")
STORE_HINT = re.compile(
    r"db_instance|rds|s3_bucket|dynamodb|storage|volume|ebs|efs|disk|sql|redis|elasticache|bigquery|cosmos",
    re.I,
)


@dataclass
class TfBlock:
    kind: str
    labels: list[str]
    raw: str
    code: str
    line: int
    file: str


def scan_terraform(text: str, rel: str) -> tuple[list[TfBlock], int]:
    blocks: list[TfBlock] = []
    h = _Hcl(text)
    n = len(text)
    i = 0
    unparsed = 0
    last = 0
    line = 1
    while i < n:
        m = _TF_TOKEN.match(text, i)
        if m and m.end() > i:
            i = m.end()
            continue
        m = _TF_HEADER.match(text, i)
        if m is None:
            k = text.find("\n", i)
            i = n if k < 0 else k + 1
            unparsed += 1
            continue
        line += text.count("\n", last, i)
        last = i
        segs: list[str] = []
        try:
            end = h.lex(m.end(), 0, segs)
        except (_Unbalanced, RecursionError):
            _fail(f"{rel}: unbalanced braces in block starting at line {line}")
        labels = [a or b for a, b in _TF_LABEL.findall(m.group(2))]
        blocks.append(TfBlock(m.group(1), labels, text[m.end() : end - 1], "\n".join(segs), line, rel))
        i = end
    return blocks, unparsed


def build_terraform(files: list[SourceFile]) -> Diagram:
    diagram = Diagram(0, "terraform")
    all_blocks: list[TfBlock] = []
    skipped: dict[str, int] = {}
    unparsed = 0
    for sf in files:
        blocks, bad = scan_terraform(sf.text, sf.rel)
        unparsed += bad
        all_blocks.extend(blocks)
        diagram.meta.setdefault("files", []).append(sf.rel)

    def scope_of(rel: str) -> str:
        return rel.rsplit("/", 1)[0] if "/" in rel else "."

    scopes = sorted({scope_of(b.file) for b in all_blocks})
    multi_scope = len(scopes) > 1
    multi_file = len({b.file for b in all_blocks}) > 1

    def container_for(b: TfBlock) -> str | None:
        if multi_scope:
            scope = scope_of(b.file)
            cid = "module:" + scope
            diagram.add_node(cid, "root" if scope == "." else scope, "container", None, True,
                             {"kind": "module_scope"})
            return cid
        if multi_file:
            cid = "file:" + b.file
            diagram.add_node(cid, b.file.rsplit("/", 1)[-1], "container", None, True, {"kind": "file"})
            return cid
        return None

    ids: dict[tuple[str, str], str] = {}
    declared: list[tuple[TfBlock, str, str]] = []
    for b in all_blocks:
        if b.kind in ("resource", "data") and len(b.labels) >= 2:
            key = f"{b.labels[0]}.{b.labels[1]}" if b.kind == "resource" else f"data.{b.labels[0]}.{b.labels[1]}"
        elif b.kind == "module" and b.labels:
            key = f"module.{b.labels[0]}"
        else:
            skipped[b.kind] = skipped.get(b.kind, 0) + 1
            continue
        key = _clean(key, 160)
        scope = scope_of(b.file)
        node_id = key if (not multi_scope or scope == ".") else f"{scope}:{key}"
        data: dict[str, Any] = {"kind": b.kind, "file": b.file, "line": b.line, "evidence": "verified"}
        shape = "rect"
        if b.kind in ("resource", "data"):
            data["type"] = _clean(b.labels[0], 80)
            data["provider"] = _clean(b.labels[0].split("_", 1)[0], 40)
            if b.kind == "data":
                shape = "document"
            elif STORE_HINT.search(b.labels[0]):
                shape = "cylinder"
        else:
            src = re.search(r"\bsource\s*=\s*\"([^\"\n]{0,200})\"", b.raw)
            if src:
                data["source"] = _scrub_image(src.group(1)) if "://" not in src.group(1) else re.sub(
                    r"(?<=//)[^/@\s]*@", "", src.group(1)
                )
        if re.search(r"^\s*count\s*=", b.raw, re.M):
            data["count"] = True
        if re.search(r"^\s*for_each\s*=", b.raw, re.M):
            data["for_each"] = True
        node_label = key.split(".", 1)[-1] if b.kind == "module" else key
        diagram.add_node(node_id, node_label, shape, container_for(b), False, data)
        ids[(scope, key)] = node_id
        declared.append((b, scope, key))
    for b, scope, key in declared:
        me = ids[(scope, key)]
        code = b.code
        dep_refs: list[str] = []
        m = _TF_DEPENDS.search(code)
        if m:
            dep_refs = [r.group("ref") for r in _TF_REF.finditer(m.group(1)) if r.group("ref")]
            code = code[: m.start()] + " " + code[m.end() :]
        label = ""
        for token in _TF_REF.finditer(code):
            if token.group("assign"):
                label = token.group("assign")
                continue
            target = ids.get((scope, token.group("ref")))
            if target:
                diagram.link(me, target, label)
        for ref in dep_refs:
            target = ids.get((scope, ref))
            if target:
                diagram.link(me, target, "depends_on")
    if skipped:
        diagram.notes.append(
            "not drawn: " + ", ".join(f"{k} ({v})" for k, v in sorted(skipped.items()))
            + " (variables, outputs, locals and providers are not nodes)"
        )
    if unparsed:
        diagram.notes.append(f"{unparsed} top-level line(s) were not recognized HCL blocks")
    return diagram


# ---------------------------------------------------------------------------
# CloudFormation / SAM
# ---------------------------------------------------------------------------

CFN_STORE = re.compile(r"::(?:S3::Bucket|DynamoDB::|RDS::|EFS::|ElastiCache::|Redshift::|DocDB::|Neptune::)")


def _cfn_refs(value: Any, resources: dict) -> list[str]:
    found: list[str] = []
    stack = [value]
    visits = 0
    while stack:
        item = stack.pop()
        visits += 1
        if visits > 50000:
            break
        if isinstance(item, dict):
            for key, child in item.items():
                if key == "Ref" and isinstance(child, str):
                    if child in resources:
                        found.append(child)
                elif key == "Fn::GetAtt":
                    target = child[0] if isinstance(child, list) and child else (
                        child.split(".", 1)[0] if isinstance(child, str) else None
                    )
                    if isinstance(target, str) and target in resources:
                        found.append(target)
                elif key == "Fn::Sub":
                    text = child[0] if isinstance(child, list) and child else child
                    if isinstance(text, str):
                        for name in re.findall(r"\$\{([^}!]+)\}", text):
                            base = name.split(".", 1)[0]
                            if base in resources:
                                found.append(base)
                    if isinstance(child, list):
                        stack.extend(child[1:])
                else:
                    stack.append(child)
        elif isinstance(item, list):
            stack.extend(item)
    return found


def build_cfn(files: list[SourceFile]) -> Diagram:
    diagram = Diagram(0, "cfn")
    multi = len(files) > 1
    for sf in files:
        doc = _d(sf.docs[0]) if sf.docs else {}
        resources = {k: _d(v) for k, v in _d(doc.get("Resources")).items() if isinstance(k, str)}
        prefix = f"{sf.rel.rsplit('.', 1)[0]}/" if multi else ""
        parent = None
        if multi:
            parent = "file:" + sf.rel
            diagram.add_node(parent, sf.rel.rsplit("/", 1)[-1], "container", None, True, {"kind": "file"})
        for logical, res in resources.items():
            rtype = _clean(res.get("Type"), 80)
            data: dict[str, Any] = {"kind": "resource", "type": rtype, "file": sf.rel, "evidence": "verified"}
            if rtype.startswith("AWS::"):
                data["service"] = rtype.split("::")[1] if rtype.count("::") >= 1 else ""
            diagram.add_node(prefix + _clean(logical, 120), _clean(logical, 120),
                             "cylinder" if CFN_STORE.search(rtype) else "rect", parent, False, data)
        for logical, res in resources.items():
            me = prefix + _clean(logical, 120)
            for key, value in _d(res.get("Properties")).items():
                for target in dict.fromkeys(_cfn_refs(value, resources)):
                    diagram.link(me, prefix + _clean(target, 120), _clean(key, 60))
            dep = res.get("DependsOn")
            for target in ([dep] if isinstance(dep, str) else _l(dep)):
                if isinstance(target, str) and target in resources:
                    diagram.link(me, prefix + _clean(target, 120), "DependsOn")
        transform = doc.get("Transform")
        if isinstance(transform, str) and transform.startswith("AWS::Serverless"):
            diagram.meta["transform"] = _clean(transform, 60)
        diagram.meta.setdefault("files", []).append(sf.rel)
    return diagram


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

BUILDERS = {
    "compose": build_compose,
    "k8s": build_k8s,
    "terraform": build_terraform,
    "cfn": build_cfn,
}


def _finalize_degrees(diagram: Diagram) -> None:
    nodes = diagram.node_map
    for edge in diagram.edges:
        nodes[edge.source].out_degree += 1
        nodes[edge.target].in_degree += 1


def build_diagrams(scan: Scan, source: str) -> list[Diagram]:
    diagrams: list[Diagram] = []
    for kind in SOURCES:
        files = [f for f in scan.files if f.kind == kind]
        if not files:
            continue
        diagram = BUILDERS[kind](files)
        diagram.index = len(diagrams)
        diagram.notes.extend(scan.notes())
        files_seen = diagram.meta.get("files", [])
        diagram.meta["file_count"] = len(files_seen)
        diagram.meta["files"] = files_seen[:20]
        _finalize_degrees(diagram)
        diagrams.append(diagram)
    if not diagrams:
        detail = scan.notes()
        suffix = f" ({'; '.join(detail)})" if detail else ""
        label = "infrastructure" if source == "auto" else source
        _fail(f"no {label} files found (supported: {SUPPORTED}){suffix}")
    return diagrams


def _has_cycle(nodes: list[Node], edges: list[Edge]) -> bool:
    adjacency: dict[str, list[str]] = {node.id: [] for node in nodes}
    for edge in edges:
        adjacency[edge.source].append(edge.target)
    state: dict[str, int] = {}
    for start in adjacency:
        if state.get(start):
            continue
        stack = [(start, iter(adjacency[start]))]
        state[start] = 1
        while stack:
            node_id, targets = stack[-1]
            for target in targets:
                if state.get(target) == 1:
                    return True
                if not state.get(target):
                    state[target] = 1
                    stack.append((target, iter(adjacency[target])))
                    break
            else:
                state[node_id] = 2
                stack.pop()
    return False


def _display_names(diagram: Diagram) -> dict[str, str]:
    """Label when unique in the diagram, else the id (a Service and a Deployment may share one)."""
    seen: dict[str, int] = {}
    for node in diagram.nodes:
        seen[node.label] = seen.get(node.label, 0) + 1
    return {n.id: (n.label if seen[n.label] == 1 else n.id) for n in diagram.nodes}


def analyze(diagram: Diagram) -> dict[str, Any]:
    containers = [n for n in diagram.nodes if n.container or n.children]
    leaves = [n for n in diagram.nodes if not (n.container or n.children)]
    shapes: dict[str, int] = {}
    for node in diagram.nodes:
        shapes[node.shape] = shapes.get(node.shape, 0) + 1

    display = _display_names(diagram)

    def name(node: Node) -> str:
        return display[node.id]

    hubs = [
        {"id": n.id, "label": name(n), "degree": n.in_degree + n.out_degree}
        for n in sorted(leaves, key=lambda x: (x.in_degree + x.out_degree, x.id), reverse=True)[:5]
        if n.in_degree + n.out_degree > 0
    ]
    entry_points = [name(n) for n in leaves if n.out_degree and not n.in_degree]
    terminals = [name(n) for n in leaves if n.in_degree and not n.out_degree]
    orphans = [name(n) for n in leaves if not n.in_degree and not n.out_degree]
    drawable = len(leaves)
    candidates = ["deployment", "architecture"]
    if diagram.kind == "cfn":
        candidates = ["architecture", "deployment"]
    if diagram.kind == "terraform" and (drawable > 9 or len(diagram.edges) > 12):
        candidates.append("dependency")
    collapsible = [
        {
            "id": n.id,
            "label": name(n),
            "children": len(n.children),
            "child_labels": [name(diagram.node_map[c]) for c in n.children if c in diagram.node_map][:8],
        }
        for n in containers
        if n.children
    ]
    collapsible.sort(key=lambda item: item["children"], reverse=True)
    evidence = {"nodes": {"verified": 0, "inferred": 0}, "edges": {"verified": 0, "inferred": 0}}
    for node in diagram.nodes:
        evidence["nodes"][node.data.get("evidence", "verified")] += 1
    for edge in diagram.edges:
        evidence["edges"][edge.data.get("evidence", "verified")] += 1
    return {
        "nodes_total": len(diagram.nodes),
        "nodes_drawable": drawable,
        "containers": len(containers),
        "leaves": len(leaves),
        "edges_total": len(diagram.edges),
        "edges_labeled": sum(bool(e.label) for e in diagram.edges),
        "edges_dangling": 0,
        "max_depth": max((n.depth for n in diagram.nodes), default=0),
        "shapes": dict(sorted(shapes.items(), key=lambda item: (-item[1], item[0]))),
        "has_cycle": _has_cycle(diagram.nodes, diagram.edges),
        "evidence": evidence,
        "hubs": hubs,
        "entry_points": entry_points[:6],
        "terminals": terminals[:6],
        "orphans": orphans[:6],
        "type_candidates": candidates,
        "collapsible_groups": collapsible[:8],
        "over_node_budget": drawable > 9,
        "over_edge_budget": len(diagram.edges) > 12,
    }


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def _escape_markdown(text: str) -> str:
    encoded = html.escape(text, quote=False)
    return re.sub(r"([\\`*{}\[\]()#+\-.!_|>])", r"\\\1", encoded)


def _escape_table(text: str) -> str:
    return _escape_markdown(_CONTROL.sub(" ", text))


def _format_value(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(_format_value(item) for item in value)
    if isinstance(value, dict):
        return ", ".join(f"{key}={_format_value(item)}" for key, item in value.items())
    return str(value)


def digest(path: Path, diagrams: list[Diagram], selected: list[Diagram], max_rows: int) -> str:
    output = [f"# Infra IR — {_escape_markdown(path.name or str(path))}", ""]
    output.append(
        f"{len(diagrams)} diagram(s): "
        + ", ".join(f"[{d.index}] {d.kind} ({len(d.nodes)}n/{len(d.edges)}e)" for d in diagrams)
    )
    for diagram in selected:
        info = analyze(diagram)
        ev = info["evidence"]
        output.extend(
            [
                "",
                f"## Diagram {diagram.index} — {diagram.kind}",
                "",
                "- source layout: none (infrastructure is layout-free)",
                f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
                f"{info['containers']} containers, depth {info['max_depth']}",
                f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, "
                f"{info['edges_dangling']} dangling), cycle: {info['has_cycle']}",
                f"- evidence: nodes {ev['nodes']['verified']} verified / {ev['nodes']['inferred']} inferred; "
                f"edges {ev['edges']['verified']} verified / {ev['edges']['inferred']} inferred",
                f"- shapes: {info['shapes']}",
                f"- type candidates: {', '.join(info['type_candidates'])}",
                f"- budget: nodes {'OVER' if info['over_node_budget'] else 'ok'} (max 9), "
                f"edges {'OVER' if info['over_edge_budget'] else 'ok'} (max 12)",
                f"- withheld: {diagram.discarded['secret_values_withheld']} secret value(s) never read out, "
                f"{diagram.discarded['includes_not_followed']} include(s) not followed",
            ]
        )
        for key, value in diagram.meta.items():
            output.append(f"- {key}: {_escape_markdown(_format_value(value))}")
        if diagram.notes:
            output.append(f"- notes: {'; '.join(_escape_markdown(n) for n in diagram.notes[:6])}")
        if info["hubs"]:
            output.append(
                "- hubs (focal candidates): "
                + ", ".join(f"{_escape_markdown(h['label'])}({h['degree']})" for h in info["hubs"])
            )
        for key, label in (("entry_points", "entry points"), ("terminals", "terminals"), ("orphans", "unconnected")):
            if info[key]:
                output.append(f"- {label}: {', '.join(_escape_markdown(x) for x in info[key])}")
        if info["collapsible_groups"]:
            output.append("- collapsible groups (simplify here first):")
            for group in info["collapsible_groups"]:
                output.append(
                    f"  - {_escape_markdown(group['label'])} — {group['children']} children: "
                    + ", ".join(_escape_markdown(x) for x in group["child_labels"])
                )
        output.extend(
            ["", "### Nodes", "", "| id | label | shape | depth | parent | deg | evidence | details |",
             "|---|---|---|---|---|---|---|---|"]
        )
        for node in diagram.nodes[:max_rows]:
            details = [f"{k}={_format_value(v)}" for k, v in node.data.items() if k != "evidence"]
            output.append(
                f"| {_escape_table(node.id)} | {_escape_table(node.label)} | {node.shape} | "
                f"{node.depth} | {_escape_table(node.parent or '-')} | {node.in_degree}/{node.out_degree} | "
                f"{node.data.get('evidence', 'verified')} | {_escape_table('; '.join(details)) or '-'} |"
            )
        if len(diagram.nodes) > max_rows:
            output.append(f"| … | +{len(diagram.nodes) - max_rows} more (use --json) | | | | | | |")
        output.extend(
            ["", "### Edges", "", "| source | target | label | style | evidence |", "|---|---|---|---|---|"]
        )
        names = _display_names(diagram)
        for edge in diagram.edges[:max_rows]:
            output.append(
                f"| {_escape_table(names.get(edge.source, edge.source))} | "
                f"{_escape_table(names.get(edge.target, edge.target))} | "
                f"{_escape_table(edge.label) or '-'} | {edge.style} {edge.arrowhead} | "
                f"{edge.data.get('evidence', 'verified')} |"
            )
        if len(diagram.edges) > max_rows:
            output.append(f"| … | +{len(diagram.edges) - max_rows} more (use --json) | | | |")
    output.append("")
    return "\n".join(output)


def to_json(path: Path, diagrams: list[Diagram], selected: list[Diagram]) -> str:
    return json.dumps(
        {
            "source": str(path),
            "diagrams_total": len(diagrams),
            "diagrams": [
                {
                    "index": d.index,
                    "kind": d.kind,
                    "source_line": d.source_line,
                    "direction": d.direction,
                    "analysis": analyze(d),
                    "discarded": d.discarded,
                    "fragments": d.fragments,
                    "notes": d.notes,
                    "meta": d.meta,
                    "nodes": [asdict(n) for n in d.nodes],
                    "edges": [asdict(e) for e in d.edges],
                }
                for d in selected
            ],
        },
        indent=2,
        ensure_ascii=False,
    )


def select_diagrams(diagrams: list[Diagram], selector: str | None) -> list[Diagram]:
    if selector is None:
        return diagrams[:1]
    if selector == "all":
        return diagrams
    if selector.isdigit():
        index = int(selector)
        picked = [d for d in diagrams if d.index == index]
        if not picked:
            _fail(f"no diagram with index {index} (have 0..{len(diagrams) - 1})")
        return picked
    _fail("--diagram must be an index or 'all'")


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except ExtractError as error:
        print(f"infra_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    except RecursionError:
        print("infra_extract: input nesting too deep", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path", help="an infrastructure file or a directory to walk")
    parser.add_argument("--source", default="auto", choices=("auto",) + SOURCES,
                        help="force one source kind (default: auto-detect)")
    parser.add_argument("--diagram", help="diagram index or 'all' (default: first diagram)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40,
                        help="rows per table in the Markdown digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        _fail("--max-rows must be at least 1")
    path = Path(args.path)
    scan = collect(path, args.source)
    diagrams = build_diagrams(scan, args.source)
    selected = select_diagrams(diagrams, args.diagram)
    output = to_json(path, diagrams, selected) if args.json else digest(path, diagrams, selected, args.max_rows)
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
