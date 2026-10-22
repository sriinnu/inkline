#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from a Structurizr workspace.

Trust boundary: this program parses bounded text. It never runs Structurizr,
a JVM, a script, or a plugin; never follows `!include`, `!docs`, `!adrs`, or
any URL; never substitutes `!constant` / `!var` values; and never fetches
anything. Every identifier, name, description, technology, and tag is
untrusted data and is emitted only as inert text. Styles, themes, branding,
URLs, and properties are counted and discarded.

Inputs:
- Structurizr DSL (`.dsl`): `workspace { model { … } views { … } }` with
  person, softwareSystem, container, component, group, element,
  deploymentEnvironment, deploymentNode, infrastructureNode,
  containerInstance, softwareSystemInstance, and `->` relationships.
- Structurizr workspace JSON (`.json`), as exported by Structurizr.

Each view becomes one diagram (`--diagram N|all`). Relationships are lifted
to the elements a view shows (Structurizr's implied relationships) and
marked `implied`. systemLandscape / systemContext / container / component /
custom views route to architecture (C4 levels), deployment to deployment,
and dynamic to sequence. A workspace without views gets one landscape view.

Usage:
    python3 structurizr_extract.py <file> [--diagram N|all] [--json]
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
MAX_JSON_DEPTH = 64
MAX_ELEMENTS = 2000
MAX_RELATIONSHIPS = 5000
MAX_VIEWS = 200
MAX_NODES = 2000
MAX_EDGES = 5000
MAX_LABEL_CHARS = 2000
BUDGETS = {"architecture": (9, 12), "deployment": (12, 14), "sequence": (8, 14)}

# `!` directives that would pull in or compute content. None is ever followed or evaluated.
PREPROCESSOR = {
    "!include", "!script", "!plugin", "!docs", "!adrs", "!constant", "!const", "!var",
    "!ref", "!components", "!elements", "!relationships",
}
IGNORED_BLOCKS = {
    "styles", "theme", "themes", "branding", "terminology", "properties", "perspectives",
    "configuration", "users", "animation", "archetypes", "deploymentgroup", "healthcheck",
}
STYLE_STATEMENTS = {"theme", "themes", "autolayout", "default", "animation"}
VIEW_KINDS = {"systemlandscape", "systemcontext", "container", "component", "deployment", "dynamic", "custom"}
SKIPPED_VIEW_KINDS = {"filtered", "image"}
C4_LEVEL = {
    "systemLandscape": "landscape", "systemContext": "context", "container": "container",
    "component": "component", "custom": "custom",
}
DIRECTIONS = {"tb": "TD", "bt": "BT", "lr": "LR", "rl": "RL"}
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _configure_stdout_utf8() -> None:
    """Emit digests as UTF-8 even when Windows selects a legacy codepage."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="strict")


class ExtractError(Exception):
    """An input the extractor refuses. `main()` reports it and exits 2."""


def _fail(message: str) -> NoReturn:
    raise ExtractError(message)


def _clean(value: Any) -> str:
    text = CONTROL_CHARS.sub("", str(value)).replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(" ".join(part.split()) for part in text.split("\n")).strip()
    return text if len(text) <= MAX_LABEL_CHARS else text[:MAX_LABEL_CHARS] + "…"


# --------------------------------------------------------------------------- #
# Workspace model (shared by the DSL and JSON readers)
# --------------------------------------------------------------------------- #


@dataclass
class Element:
    id: str
    kind: str  # person, softwareSystem, container, component, element, deploymentNode, ...
    name: str
    parent: str | None = None
    description: str = ""
    technology: str = ""
    tags: list[str] = field(default_factory=list)
    group: str | None = None
    environment: str = ""
    instance_of: str | None = None
    line: int = 0


@dataclass
class Relationship:
    id: str
    source: str
    target: str
    description: str = ""
    technology: str = ""
    implied: bool = False
    line: int = 0


@dataclass
class View:
    kind: str
    key: str
    scope: str | None = None
    environment: str | None = None
    title: str = ""
    direction: str = "TD"
    includes: list[str] = field(default_factory=list)
    excludes: list[str] = field(default_factory=list)
    steps: list[tuple[str, str, str, str]] = field(default_factory=list)  # source, target, description, technology
    element_ids: list[str] | None = None  # JSON views list their elements explicitly
    relationship_ids: list[str] | None = None
    line: int = 0


@dataclass
class Workspace:
    name: str = ""
    format: str = "dsl"
    elements: dict[str, Element] = field(default_factory=dict)
    relationships: list[Relationship] = field(default_factory=list)
    groups: dict[str, str] = field(default_factory=dict)  # group id -> name
    group_parent: dict[str, str | None] = field(default_factory=dict)
    views: list[View] = field(default_factory=list)
    skipped_views: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    unsupported_lines: list[int] = field(default_factory=list)
    discarded: dict[str, int] = field(
        default_factory=lambda: {
            "style_directives": 0,
            "links_and_properties": 0,
            "preprocessor_directives": 0,
            "unsupported_statements": 0,
            "documentation": 0,
            "substitutions_left_inert": 0,
        }
    )

    def add_element(self, element: Element) -> Element:
        if len(self.elements) >= MAX_ELEMENTS:
            _fail(f"element limit exceeded (max {MAX_ELEMENTS})")
        self.elements[element.id] = element
        return element

    def add_relationship(self, relationship: Relationship) -> None:
        if len(self.relationships) >= MAX_RELATIONSHIPS:
            _fail(f"relationship limit exceeded (max {MAX_RELATIONSHIPS})")
        self.relationships.append(relationship)

    def add_view(self, view: View) -> None:
        if len(self.views) >= MAX_VIEWS:
            _fail(f"view limit exceeded (max {MAX_VIEWS})")
        self.views.append(view)

    def unsupported(self, line: int, what: str) -> None:
        self.discarded["unsupported_statements"] += 1
        if line and len(self.unsupported_lines) < 200:
            self.unsupported_lines.append(line)
        if len(self.notes) < 40:
            self.notes.append(f"line {line}: {what} not supported" if line else f"{what} not supported")


# --------------------------------------------------------------------------- #
# DSL lexer
# --------------------------------------------------------------------------- #


@dataclass
class Token:
    kind: str  # word, string, lbrace, rbrace, arrow, equals, newline
    value: str
    line: int


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    index, line, length = 0, 1, len(text)

    def push(kind: str, value: str, at: int) -> None:
        if len(tokens) >= MAX_TOKENS:
            _fail(f"token limit exceeded (max {MAX_TOKENS})")
        tokens.append(Token(kind, value, at))

    at_line_start = True
    while index < length:
        char = text[index]
        if char == "\n":
            push("newline", "", line)
            line += 1
            index += 1
            at_line_start = True
            continue
        if char in " \t\r﻿":
            index += 1
            continue
        if char == "\\" and text.startswith("\n", index + 1):
            index += 2  # line continuation
            line += 1
            continue
        if char == "\\" and text.startswith("\r\n", index + 1):
            index += 3
            line += 1
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            if end < 0:
                _fail(f"unterminated comment (line {line})")
            line += text.count("\n", index, end)
            index = end + 2
            continue
        if text.startswith("//", index) or (char == "#" and at_line_start):
            end = text.find("\n", index)
            index = length if end < 0 else end
            continue
        at_line_start = False
        if text.startswith('"""', index):
            end = text.find('"""', index + 3)
            if end < 0:
                _fail(f"unterminated text block (line {line})")
            push("string", text[index + 3:end], line)
            line += text.count("\n", index, end)
            index = end + 3
            continue
        if char == '"':
            start_line = line
            index += 1
            chunk: list[str] = []
            while True:
                if index >= length or text[index] == "\n":
                    _fail(f"unterminated string (line {start_line})")
                if text[index] == "\\" and index + 1 < length and text[index + 1] in '"\\':
                    chunk.append(text[index + 1])
                    index += 2
                    continue
                if text[index] == '"':
                    index += 1
                    break
                chunk.append(text[index])
                index += 1
            push("string", "".join(chunk), start_line)
            continue
        if char == "{":
            push("lbrace", "{", line)
            index += 1
            continue
        if char == "}":
            push("rbrace", "}", line)
            index += 1
            continue
        if text.startswith("->", index):
            push("arrow", "->", line)
            index += 2
            continue
        if char == "=":
            push("equals", "=", line)
            index += 1
            continue
        match = re.compile(r"[^\s{}\"=]+").match(text, index)
        if match is None:
            _fail(f"unexpected character {char!r} (line {line})")
        word = match.group(0)
        # `a->b` written without spaces still splits around the arrow.
        if "->" in word and word != "->":
            head, _, _rest = word.partition("->")
            if head:
                push("word", head, line)
            push("arrow", "->", line)
            index += len(head) + 2
            continue
        push("word", word, line)
        index = match.end()
    push("newline", "", line)
    return tokens


def statements(tokens: list[Token]) -> list[tuple[list[Token], str | None]]:
    """Split tokens into statements. Each ends at a newline, `{` (opens), or `}` (closes)."""
    result: list[tuple[list[Token], str | None]] = []
    current: list[Token] = []
    for token in tokens:
        if token.kind == "newline":
            if current:
                result.append((current, None))
                current = []
        elif token.kind == "lbrace":
            result.append((current, "open"))
            current = []
        elif token.kind == "rbrace":
            if current:
                result.append((current, None))
                current = []
            result.append(([token], "close"))
        else:
            current.append(token)
    if current:
        result.append((current, None))
    return result


# --------------------------------------------------------------------------- #
# DSL parser
# --------------------------------------------------------------------------- #

ELEMENT_KEYWORDS = {
    "person": "person", "softwaresystem": "softwareSystem", "container": "container",
    "component": "component", "element": "element", "deploymentnode": "deploymentNode",
    "infrastructurenode": "infrastructureNode",
}
ALLOWED_PARENTS = {
    "person": {None, "group"},
    "softwareSystem": {None, "group"},
    "element": {None, "group"},
    "container": {"softwareSystem", "group-in-softwareSystem"},
    "component": {"container", "group-in-container"},
    "deploymentNode": {"deploymentEnvironment", "deploymentNode", "group-in-deploymentEnvironment"},
    "infrastructureNode": {"deploymentNode"},
}


@dataclass
class Frame:
    kind: str  # workspace, model, element, group, environment, views, view, ignore
    element: str | None = None
    group: str | None = None
    environment: str = ""
    view: View | None = None
    line: int = 0


class DslParser:
    def __init__(self, workspace: Workspace) -> None:
        self.ws = workspace
        self.hierarchical = False
        self.identifiers: dict[str, str] = {}  # identifier -> element id
        self.ambiguous: set[str] = set()
        self.relationship_ids: dict[str, int] = {}
        self.pending: list[tuple[str, str, str, str, str | None, int, str | None]] = []  # source, target, desc, tech, id, line, scope
        self.stack: list[Frame] = [Frame("root")]
        self.counter = 0
        self.environments: dict[str, str] = {}  # identifier or name -> environment name

    # -- helpers ---------------------------------------------------------- #

    def _new_id(self, prefix: str) -> str:
        self.counter += 1
        return f"{prefix}:{self.counter}"

    def _context_element(self) -> Element | None:
        for frame in reversed(self.stack):
            if frame.kind == "element" and frame.element:
                return self.ws.elements[frame.element]
        return None

    def _current_group(self) -> str | None:
        for frame in reversed(self.stack):
            if frame.kind == "group":
                return frame.group
            if frame.kind in {"element", "model", "environment"}:
                return None
        return None

    def _current_environment(self) -> str:
        for frame in reversed(self.stack):
            if frame.kind == "environment":
                return frame.environment
        return ""

    def resolve(self, reference: str, line: int, scope: str | None = None) -> str:
        if reference == "this":
            element = self._context_element()
            if element is None:
                _fail(f"'this' used outside an element (line {line})")
            return element.id
        if not re.fullmatch(r"[A-Za-z0-9_.]+", reference):
            _fail(f"invalid identifier {reference[:40]!r} (line {line})")
        # Hierarchical identifiers resolve relative to the enclosing element first.
        while self.hierarchical and scope and ":" not in scope:
            if f"{scope}.{reference}" in self.identifiers:
                return self.identifiers[f"{scope}.{reference}"]
            scope = scope.rpartition(".")[0]
        if reference in self.ambiguous:
            _fail(f"ambiguous identifier {reference!r}; use the hierarchical name (line {line})")
        if reference in self.identifiers:
            return self.identifiers[reference]
        _fail(f"unknown identifier {reference[:60]!r} (line {line})")

    def _values(self, tokens: list[Token], line: int) -> list[str]:
        values: list[str] = []
        for token in tokens:
            if token.kind not in {"string", "word"}:
                _fail(f"unexpected {token.value!r} (line {line})")
            values.append(token.value)
        return values

    def _parent_kind(self) -> str | None:
        top = self.stack[-1]
        if top.kind == "element" and top.element:
            return self.ws.elements[top.element].kind
        if top.kind == "group":
            for frame in reversed(self.stack[:-1]):
                if frame.kind == "element" and frame.element:
                    return "group-in-" + self.ws.elements[frame.element].kind
                if frame.kind == "environment":
                    return "group-in-deploymentEnvironment"
                if frame.kind == "model":
                    return "group"
            return "group"
        if top.kind == "environment":
            return "deploymentEnvironment"
        return None

    # -- entry ------------------------------------------------------------ #

    def parse(self, text: str) -> None:
        for tokens, brace in statements(tokenize(text)):
            if brace == "close":
                self.close(tokens[0].line)
                continue
            if not tokens:
                if brace == "open":
                    self.open(Frame("ignore", line=self.stack[-1].line))
                continue
            self.statement(tokens, brace == "open")
        if len(self.stack) != 1:
            _fail(f"block opened on line {self.stack[-1].line} is missing its closing '}}'")
        self.resolve_pending()

    def open(self, frame: Frame) -> None:
        if len(self.stack) > MAX_NESTING:
            _fail(f"blocks nested deeper than {MAX_NESTING} (line {frame.line})")
        self.stack.append(frame)

    def close(self, line: int) -> None:
        if len(self.stack) == 1:
            _fail(f"unexpected '}}' (line {line})")
        self.stack.pop()

    def statement(self, tokens: list[Token], opens: bool) -> None:
        line = tokens[0].line
        frame = self.stack[-1]
        head = tokens[0].value.lower() if tokens[0].kind == "word" else ""
        if frame.kind == "ignore":
            if opens:
                self.open(Frame("ignore", line=line))
            return
        if head.startswith("!"):
            self.directive(head, tokens, opens, line)
            return
        handler = {
            "root": self.in_root, "workspace": self.in_workspace, "model": self.in_model,
            "element": self.in_model, "group": self.in_model, "environment": self.in_model,
            "views": self.in_views, "view": self.in_view,
        }[frame.kind]
        handler(tokens, opens, line, head)

    def ignore_block(self, opens: bool, line: int, style: bool = False) -> None:
        if style:
            self.ws.discarded["style_directives"] += 1
        if opens:
            self.open(Frame("ignore", line=line))

    def directive(self, head: str, tokens: list[Token], opens: bool, line: int) -> None:
        if head == "!identifiers":
            mode = tokens[1].value.lower() if len(tokens) > 1 else ""
            if mode not in {"flat", "hierarchical"}:
                _fail(f"!identifiers must be 'flat' or 'hierarchical' (line {line})")
            self.hierarchical = mode == "hierarchical"
            self.ws.meta["identifiers"] = mode
            return
        if head == "!impliedrelationships":
            self.ws.meta["implied relationships"] = _clean(" ".join(token.value for token in tokens[1:]))[:80]
            return
        if head in {"!element", "!extend"} and len(tokens) == 2 and opens:
            element_id = self.resolve(tokens[1].value, line)
            self.open(Frame("element", element=element_id, line=line))
            return
        if head in {"!docs", "!adrs"}:
            self.ws.discarded["documentation"] += 1
        self.ws.discarded["preprocessor_directives"] += 1
        target = _clean(" ".join(token.value for token in tokens[1:]))[:120]
        if len(self.ws.notes) < 40:
            known = head if head in PREPROCESSOR else f"{head} (unknown directive)"
            self.ws.notes.append(f"line {line}: {known} {target} — not followed or evaluated".rstrip())
        self.ignore_block(opens, line)

    def in_root(self, tokens: list[Token], opens: bool, line: int, head: str) -> None:
        if head != "workspace":
            _fail(f"expected 'workspace' (line {line})")
        values = self._values(tokens[1:], line)
        if values and values[0].lower() == "extends":
            self.ws.discarded["preprocessor_directives"] += 1
            self.ws.notes.append(f"line {line}: workspace extends {_clean(' '.join(values[1:2]))} — not followed")
            values = values[2:]
        self.ws.name = _clean(values[0]) if values else ""
        if not opens:
            _fail(f"workspace needs a '{{' block (line {line})")
        self.open(Frame("workspace", line=line))

    def in_workspace(self, tokens: list[Token], opens: bool, line: int, head: str) -> None:
        if head == "model" and opens:
            self.open(Frame("model", line=line))
        elif head == "views" and opens:
            self.open(Frame("views", line=line))
        elif head in {"name", "description"}:
            if head == "name" and len(tokens) > 1:
                self.ws.name = _clean(tokens[1].value)
        elif head in IGNORED_BLOCKS:
            self.ignore_block(opens, line, style=head in {"configuration", "properties"})
        else:
            self.ws.unsupported(line, f"workspace statement '{_clean(tokens[0].value)[:40]}'")
            self.ignore_block(opens, line)

    def in_model(self, tokens: list[Token], opens: bool, line: int, head: str) -> None:
        identifier = None
        if len(tokens) >= 3 and tokens[1].kind == "equals":
            if tokens[0].kind != "word":
                _fail(f"identifier must be a bare word (line {line})")
            identifier = tokens[0].value
            tokens = tokens[2:]
            head = tokens[0].value.lower() if tokens[0].kind == "word" else ""
        arrow = next((index for index, token in enumerate(tokens) if token.kind == "arrow"), None)
        if arrow is not None:
            self.relationship(tokens, arrow, identifier, line)
            self.ignore_block(opens, line)
            return
        if head in ELEMENT_KEYWORDS:
            self.element(ELEMENT_KEYWORDS[head], tokens, identifier, opens, line)
            return
        if head in {"containerinstance", "softwaresysteminstance"}:
            self.instance(head, tokens, identifier, opens, line)
            return
        if head == "deploymentenvironment":
            values = self._values(tokens[1:], line)
            if not values:
                _fail(f"deploymentEnvironment needs a name (line {line})")
            name = _clean(values[0])
            self.environments[name] = name
            if identifier:
                self.environments[identifier] = name
            if opens:
                self.open(Frame("environment", environment=name, line=line))
            return
        if head == "group":
            values = self._values(tokens[1:], line)
            group_id = self._new_id("group")
            self.ws.groups[group_id] = _clean(values[0]) if values else "Group"
            self.ws.group_parent[group_id] = self._current_group()
            if opens:
                self.open(Frame("group", group=group_id, line=line))
            return
        element = self._context_element() if self.stack[-1].kind == "element" else None
        if element is not None and head in {"description", "technology", "tags", "tag"}:
            values = [_clean(value) for value in self._values(tokens[1:], line)]
            if head == "description" and values:
                element.description = values[0]
            elif head == "technology" and values:
                element.technology = values[0]
            else:
                for value in values:
                    element.tags += [tag.strip() for tag in value.split(",") if tag.strip()]
            return
        if head in {"url", "properties", "perspectives", "instances", "healthcheck"}:
            self.ws.discarded["links_and_properties"] += 1
            self.ignore_block(opens, line)
            return
        if head in IGNORED_BLOCKS or head in {"enterprise"}:
            if head == "enterprise" and opens:
                self.ws.meta["enterprise"] = _clean(tokens[1].value) if len(tokens) > 1 else ""
                self.open(Frame("group", group=None, line=line))
                return
            self.ignore_block(opens, line)
            return
        self.ws.unsupported(line, f"model statement '{_clean(tokens[0].value)[:40]}'")
        self.ignore_block(opens, line)

    def element(self, kind: str, tokens: list[Token], identifier: str | None, opens: bool, line: int) -> None:
        parent_kind = self._parent_kind()
        if parent_kind not in ALLOWED_PARENTS[kind]:
            where = parent_kind or "model"
            _fail(f"{kind} is not allowed inside {where} (line {line})")
        values = [_clean(value) for value in self._values(tokens[1:], line)]
        if not values:
            _fail(f"{kind} needs a name (line {line})")
        parent = self._context_element()
        element = Element(
            id=self._new_id("el"), kind=kind, name=values[0], line=line,
            parent=parent.id if parent is not None and kind not in {"person", "softwareSystem", "element"} else None,
            group=self._current_group(), environment=self._current_environment(),
        )
        if kind == "element":
            element.technology = values[1] if len(values) > 1 else ""
            rest = values[2:]
        elif kind in {"person", "softwareSystem"}:
            rest = values[1:]
            if rest:
                element.description = rest[0]
            rest = rest[1:]
        else:
            rest = values[1:]
            if rest:
                element.description = rest[0]
            if len(rest) > 1:
                element.technology = rest[1]
            rest = rest[2:]
        if kind == "element" and rest:
            element.description, rest = rest[0], rest[1:]
        if rest:
            element.tags = [tag.strip() for tag in rest[0].split(",") if tag.strip()]
        if kind == "deploymentNode" and len(rest) > 1:
            self.ws.discarded["links_and_properties"] += 1
        if identifier is not None:
            # Hierarchical names need the parent's identifier, not its generated id.
            self._register_named(identifier, element, line)
        self.ws.add_element(element)
        if opens:
            self.open(Frame("element", element=element.id, line=line))

    def _register_named(self, identifier: str, element: Element, line: int) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_]+", identifier):
            _fail(f"invalid identifier {identifier[:40]!r} (line {line})")
        parent = self._context_element()
        full = identifier
        if self.hierarchical and parent is not None and ":" not in parent.id:
            full = f"{parent.id}.{identifier}"
        if full in self.identifiers:
            _fail(f"duplicate identifier {full!r} (line {line})")
        element.id = full
        self.identifiers[full] = full
        if full != identifier:
            if identifier in self.identifiers and self.identifiers[identifier] != full:
                self.ambiguous.add(identifier)
            else:
                self.identifiers[identifier] = full

    def instance(self, head: str, tokens: list[Token], identifier: str | None, opens: bool, line: int) -> None:
        parent = self._context_element()
        if parent is None or parent.kind != "deploymentNode":
            _fail(f"{tokens[0].value} must be inside a deploymentNode (line {line})")
        if len(tokens) < 2 or tokens[1].kind != "word":
            _fail(f"{tokens[0].value} needs an element identifier (line {line})")
        target = self.resolve(tokens[1].value, line)
        expected = "container" if head == "containerinstance" else "softwareSystem"
        if self.ws.elements[target].kind != expected:
            _fail(f"{tokens[0].value} must reference a {expected} (line {line})")
        instance = Element(
            id=self._new_id("instance"), kind="containerInstance" if expected == "container" else "softwareSystemInstance",
            name=self.ws.elements[target].name, parent=parent.id, environment=self._current_environment(),
            instance_of=target, technology=self.ws.elements[target].technology, line=line,
        )
        if identifier is not None:
            self._register_named(identifier, instance, line)
        self.ws.add_element(instance)
        if opens:
            self.open(Frame("element", element=instance.id, line=line))

    def relationship(self, tokens: list[Token], arrow: int, identifier: str | None, line: int) -> None:
        before, after = tokens[:arrow], tokens[arrow + 1:]
        if len(before) > 1 or (before and before[0].kind != "word"):
            _fail(f"relationship source must be one identifier (line {line})")
        if before:
            source_ref = before[0].value
        else:
            element = self._context_element()
            if element is None:
                _fail(f"relationship without a source outside an element (line {line})")
            source_ref = "this"
        if not after or after[0].kind != "word":
            _fail(f"relationship needs a destination identifier (line {line})")
        values = [_clean(value) for value in self._values(after[1:], line)]
        # A resolved `this` is stored with a "=" prefix so the deferred pass never re-resolves it.
        source = "=" + self.resolve(source_ref, line) if source_ref == "this" else source_ref
        scope = self._context_element()
        self.pending.append((source, after[0].value, values[0] if values else "",
                             values[1] if len(values) > 1 else "", identifier, line,
                             scope.id if scope is not None else None))

    def resolve_pending(self) -> None:
        for source_ref, target_ref, description, technology, identifier, line, scope in self.pending:
            source = source_ref[1:] if source_ref.startswith("=") else self.resolve(source_ref, line, scope)
            target = self.resolve(target_ref, line, scope)
            if source == target:
                _fail(f"relationship from an element to itself (line {line})")
            self.ws.add_relationship(Relationship(
                id=identifier or f"r{len(self.ws.relationships) + 1}", source=source, target=target,
                description=description, technology=technology, line=line,
            ))

    # -- views ------------------------------------------------------------ #

    def in_views(self, tokens: list[Token], opens: bool, line: int, head: str) -> None:
        if head in VIEW_KINDS:
            view = self.view(head, tokens, line)
            self.ws.add_view(view)
            if opens:
                self.open(Frame("view", view=view, line=line))
            return
        if head in SKIPPED_VIEW_KINDS:
            self.ws.skipped_views.append(f"{tokens[0].value} (line {line})")
            self.ws.unsupported(line, f"{tokens[0].value} view")
            self.ignore_block(opens, line)
            return
        if head in IGNORED_BLOCKS or head in STYLE_STATEMENTS:
            self.ignore_block(opens, line, style=True)
            return
        self.ws.unsupported(line, f"views statement '{_clean(tokens[0].value)[:40]}'")
        self.ignore_block(opens, line)

    def view(self, head: str, tokens: list[Token], line: int) -> View:
        kind = {"systemlandscape": "systemLandscape", "systemcontext": "systemContext"}.get(head, head)
        values = self._values(tokens[1:], line)
        view = View(kind=kind, key="", line=line)
        if kind in {"systemContext", "container", "component"}:
            if not values:
                _fail(f"{tokens[0].value} view needs a scope identifier (line {line})")
            view.scope = values.pop(0)
        elif kind == "deployment":
            if len(values) < 2:
                _fail(f"deployment view needs a scope and an environment (line {line})")
            view.scope, view.environment = values[0], values[1]
            values = values[2:]
        elif kind == "dynamic":
            if not values:
                _fail(f"dynamic view needs a scope (line {line})")
            view.scope = values.pop(0)
        if values:
            view.key = _clean(values[0])[:120]
        if len(values) > 1:
            view.title = _clean(values[1])[:200]
        if not view.key:
            view.key = f"{kind}-{len(self.ws.views) + 1}"
        return view

    def in_view(self, tokens: list[Token], opens: bool, line: int, head: str) -> None:
        view = self.stack[-1].view
        assert view is not None
        if head in {"include", "exclude"}:
            values = [token.value for token in tokens[1:]]
            (view.includes if head == "include" else view.excludes).extend(values)
            return
        if head == "autolayout":
            direction = tokens[1].value.lower() if len(tokens) > 1 else "tb"
            view.direction = DIRECTIONS.get(direction, "TD")
            self.ws.discarded["style_directives"] += 1
            return
        if head in {"title", "description"}:
            if head == "title" and len(tokens) > 1:
                view.title = _clean(tokens[1].value)[:200]
            return
        if view.kind == "dynamic":
            arrow = next((index for index, token in enumerate(tokens) if token.kind == "arrow"), None)
            if arrow is not None:
                if arrow != 1 or tokens[0].kind != "word" or len(tokens) < 3 or tokens[2].kind != "word":
                    _fail(f"dynamic step must be 'source -> destination \"description\"' (line {line})")
                values = [_clean(value) for value in self._values(tokens[3:], line)]
                view.steps.append((tokens[0].value, tokens[2].value, values[0] if values else "",
                                   values[1] if len(values) > 1 else ""))
                return
            if opens and not tokens:
                return
        if head in {"default", "animation", "properties"} or head in IGNORED_BLOCKS:
            self.ignore_block(opens, line, style=True)
            return
        self.ws.unsupported(line, f"view statement '{_clean(tokens[0].value)[:40]}'")
        self.ignore_block(opens, line)


def parse_dsl(text: str) -> tuple[Workspace, DslParser]:
    workspace = Workspace(format="dsl")
    workspace.discarded["substitutions_left_inert"] = len(re.findall(r"\$\{[^}\n]*\}", text))
    parser = DslParser(workspace)
    parser.parse(text)
    if workspace.name:
        workspace.meta["workspace"] = workspace.name
    return workspace, parser


# --------------------------------------------------------------------------- #
# Workspace JSON reader
# --------------------------------------------------------------------------- #


def _check_json_depth(value: Any) -> None:
    stack: list[tuple[Any, int]] = [(value, 1)]
    while stack:
        item, depth = stack.pop()
        if depth > MAX_JSON_DEPTH:
            _fail(f"JSON nested deeper than {MAX_JSON_DEPTH}")
        if isinstance(item, dict):
            stack.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            stack.extend((child, depth + 1) for child in item)


def _text(value: Any) -> str:
    return _clean(value) if isinstance(value, (str, int, float)) else ""


def _tags(value: Any) -> list[str]:
    return [tag.strip() for tag in _text(value).split(",") if tag.strip()]


def parse_json(text: str) -> Workspace:
    try:
        data = json.loads(text)
    except RecursionError:
        _fail(f"JSON nested deeper than {MAX_JSON_DEPTH}")
    except json.JSONDecodeError as error:
        _fail(f"malformed JSON (line {error.lineno})")
    _check_json_depth(data)
    if not isinstance(data, dict) or not isinstance(data.get("model"), dict):
        _fail("not a Structurizr workspace (no 'model' object)")
    workspace = Workspace(format="json", name=_text(data.get("name")))
    if workspace.name:
        workspace.meta["workspace"] = workspace.name
    model = data["model"]
    if model.get("enterprise"):
        workspace.meta["enterprise"] = _text(model["enterprise"].get("name") if isinstance(model["enterprise"], dict) else "")
    if "documentation" in data:
        workspace.discarded["documentation"] += 1
    raw_relationships: list[dict] = []

    def ident(item: dict) -> str:
        value = item.get("id")
        if not isinstance(value, (str, int)) or not str(value).strip():
            _fail("element without an id")
        return _clean(value)[:120]

    def take(item: Any, kind: str, parent: str | None, environment: str = "") -> Element | None:
        if not isinstance(item, dict):
            return None
        element = Element(
            id=ident(item), kind=kind, name=_text(item.get("name")) or ident(item), parent=parent,
            description=_text(item.get("description")), technology=_text(item.get("technology")),
            tags=[tag for tag in _tags(item.get("tags")) if tag not in {"Element", kind[0].upper() + kind[1:]}],
            environment=_text(item.get("environment")) or environment,
        )
        if item.get("group"):
            element.group = "group:" + _text(item["group"])[:120]
            workspace.groups[element.group] = _text(item["group"])
            workspace.group_parent[element.group] = None
        if item.get("url") or item.get("properties") or item.get("perspectives"):
            workspace.discarded["links_and_properties"] += 1
        if element.id in workspace.elements:
            _fail(f"duplicate element id {element.id!r}")
        workspace.add_element(element)
        for relationship in item.get("relationships") or []:
            if isinstance(relationship, dict):
                raw_relationships.append(relationship)
        return element

    for person in model.get("people") or []:
        take(person, "person", None)
    for system in model.get("softwareSystems") or []:
        owner = take(system, "softwareSystem", None)
        for container in (system.get("containers") or []) if owner else []:
            holder = take(container, "container", owner.id)
            for component in (container.get("components") or []) if holder else []:
                take(component, "component", holder.id)
    for custom in model.get("customElements") or []:
        take(custom, "element", None)

    def deployment(node: Any, parent: str | None, depth: int) -> None:
        if depth > MAX_NESTING:
            _fail(f"deployment nodes nested deeper than {MAX_NESTING}")
        element = take(node, "deploymentNode", parent)
        if element is None:
            return
        for infrastructure in node.get("infrastructureNodes") or []:
            take(infrastructure, "infrastructureNode", element.id, element.environment)
        for key, kind, ref in (("containerInstances", "containerInstance", "containerId"),
                               ("softwareSystemInstances", "softwareSystemInstance", "softwareSystemId")):
            for raw in node.get(key) or []:
                instance = take(raw, kind, element.id, element.environment)
                if instance is None:
                    continue
                target = _text(raw.get(ref))
                if target not in workspace.elements:
                    _fail(f"{kind} {instance.id!r} references unknown element {target[:60]!r}")
                instance.instance_of = target
                instance.name = workspace.elements[target].name
        for child in node.get("children") or []:
            deployment(child, element.id, depth + 1)

    for node in model.get("deploymentNodes") or []:
        deployment(node, None, 1)
    for raw in raw_relationships:
        source, target = _text(raw.get("sourceId")), _text(raw.get("destinationId"))
        if source not in workspace.elements or target not in workspace.elements:
            workspace.unsupported(0, f"relationship {_text(raw.get('id'))[:40]} with a missing end")
            continue
        workspace.add_relationship(Relationship(
            id=_text(raw.get("id")) or f"r{len(workspace.relationships) + 1}", source=source, target=target,
            description=_text(raw.get("description")), technology=_text(raw.get("technology")),
            implied=bool(raw.get("linkedRelationshipId")),
        ))
    views = data.get("views") if isinstance(data.get("views"), dict) else {}
    kinds = (
        ("systemLandscapeViews", "systemLandscape", None), ("systemContextViews", "systemContext", "softwareSystemId"),
        ("containerViews", "container", "softwareSystemId"), ("componentViews", "component", "containerId"),
        ("deploymentViews", "deployment", "softwareSystemId"), ("dynamicViews", "dynamic", "elementId"),
        ("customViews", "custom", None),
    )
    for key, kind, scope_key in kinds:
        for raw in views.get(key) or []:
            if not isinstance(raw, dict):
                continue
            view = View(kind=kind, key=_text(raw.get("key"))[:120] or f"{kind}-{len(workspace.views) + 1}",
                        title=_text(raw.get("title") or raw.get("description"))[:200])
            if scope_key:
                view.scope = _text(raw.get(scope_key)) or None
            if kind == "deployment":
                view.environment = _text(raw.get("environment")) or None
            layout = raw.get("automaticLayout")
            if isinstance(layout, dict):
                rank = _text(layout.get("rankDirection")).lower().replace("_", "").replace("to", "")
                view.direction = {"leftright": "LR", "rightleft": "RL", "bottomtop": "BT"}.get(rank, "TD")
            elements = [item.get("id") for item in raw.get("elements") or [] if isinstance(item, dict)]
            view.element_ids = [_text(item) for item in elements if _text(item) in workspace.elements] or None
            references = [item for item in raw.get("relationships") or [] if isinstance(item, dict)]
            if kind == "dynamic":
                by_id = {relationship.id: relationship for relationship in workspace.relationships}
                ordered = sorted(references, key=lambda item: _order_key(item.get("order")))
                for item in ordered:
                    relationship = by_id.get(_text(item.get("id")))
                    if relationship is None:
                        workspace.unsupported(0, f"dynamic step {_text(item.get('id'))[:40]} with no relationship")
                        continue
                    view.steps.append((relationship.source, relationship.target,
                                       _text(item.get("description")) or relationship.description,
                                       relationship.technology))
            else:
                view.relationship_ids = [_text(item.get("id")) for item in references] or None
            workspace.add_view(view)
    for key in ("filteredViews", "imageViews"):
        for raw in views.get(key) or []:
            workspace.skipped_views.append(f"{key[:-5]} {_text(raw.get('key') if isinstance(raw, dict) else '')[:60]}")
            workspace.unsupported(0, f"{key[:-5]} view")
    for key in ("styles", "themes", "branding", "terminology", "configuration"):
        if views.get(key):
            workspace.discarded["style_directives"] += 1
    return workspace


def _order_key(value: Any) -> tuple[int, ...]:
    parts = re.findall(r"\d+", str(value or ""))
    return tuple(int(part) for part in parts) or (10**9,)


# --------------------------------------------------------------------------- #
# Views -> diagrams
# --------------------------------------------------------------------------- #


@dataclass
class Node:
    id: str
    label: str = ""
    shape: str = "service"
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
    technology: str = ""
    style: str = "solid"
    implied: bool = False
    order: int = 0


@dataclass
class Diagram:
    index: int
    kind: str
    key: str
    title: str = ""
    direction: str = "TD"
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def node_map(self) -> dict[str, Node]:
        return {node.id: node for node in self.nodes}


def _shape(element: Element) -> str:
    tags = {tag.lower() for tag in element.tags}
    technology = element.technology.lower()
    if element.kind == "person":
        return "person"
    if element.kind == "softwareSystem":
        return "external-system" if tags & {"external", "external system"} else "system"
    if element.kind in {"container", "component", "containerInstance"}:
        if tags & {"database", "db", "datastore", "store"} or re.search(r"\b(postgres(?:ql)?|mysql|mariadb|sqlite|sql|mongo(?:db)?|redis|database|dynamodb|cassandra)\b", technology):
            return "store"
        if tags & {"queue", "topic", "message bus"} or re.search(r"\b(kafka|rabbitmq|sqs|queue|nats)\b", technology):
            return "queue"
        return "component" if element.kind == "component" else "service"
    return {"deploymentNode": "node", "infrastructureNode": "infrastructure",
            "softwareSystemInstance": "system", "element": "element"}.get(element.kind, "element")


def _fields(element: Element) -> list[str]:
    values = [f"element: {element.kind}"]
    if element.technology:
        values.append(f"technology: {element.technology}")
    if element.description:
        values.append(f"description: {element.description}")
    if element.tags:
        values.append("tags: " + ", ".join(element.tags[:8]))
    if element.instance_of:
        values.append(f"instance of: {element.instance_of}")
    return values


class ViewBuilder:
    def __init__(self, workspace: Workspace, resolver: DslParser | None) -> None:
        self.ws = workspace
        self.resolver = resolver

    def ref(self, reference: str | None, line: int) -> str | None:
        if reference is None or reference == "*":
            return None
        if reference in self.ws.elements:
            return reference
        if self.resolver is not None:
            return self.resolver.resolve(reference, line)
        _fail(f"view references unknown element {reference[:60]!r}")

    def ancestors(self, element_id: str) -> list[str]:
        chain, seen = [], set()
        current: str | None = element_id
        while current is not None and current not in seen:
            seen.add(current)
            chain.append(current)
            current = self.ws.elements[current].parent if current in self.ws.elements else None
        return chain

    def system_of(self, element_id: str) -> str | None:
        return next((item for item in self.ancestors(element_id)
                     if self.ws.elements[item].kind == "softwareSystem"), None)

    def lift(self, visible: set[str], relationships: list[Relationship]) -> list[tuple[str, str, Relationship, bool]]:
        lifted: dict[tuple[str, str], tuple[str, str, Relationship, bool]] = {}
        for relationship in relationships:
            source = next((item for item in self.ancestors(relationship.source) if item in visible), None)
            target = next((item for item in self.ancestors(relationship.target) if item in visible), None)
            if source is None or target is None or source == target:
                continue
            if target in self.ancestors(source) or source in self.ancestors(target):
                continue
            implied = relationship.implied or (source, target) != (relationship.source, relationship.target)
            key = (source, target)
            if key not in lifted or (lifted[key][3] and not implied):
                lifted[key] = (source, target, relationship, implied)
        return list(lifted.values())

    def build(self, view: View, index: int) -> Diagram:
        diagram = Diagram(index=index, kind=view.kind, key=view.key, title=view.title, direction=view.direction)
        if self.ws.name:
            diagram.meta["workspace"] = self.ws.name
        if view.kind in C4_LEVEL:
            diagram.meta["c4 level"] = C4_LEVEL[view.kind]
        if view.kind == "dynamic":
            return self.dynamic(view, diagram)
        boundaries: list[str] = []
        visible: set[str]
        elements = self.ws.elements
        people_and_systems = {key for key, item in elements.items() if item.kind in {"person", "softwareSystem", "element"}}
        external: set[str] = set()
        if view.element_ids is not None:
            visible = set(view.element_ids)
            scope = self.ref(view.scope, view.line) if view.scope else None
            if scope and view.kind in {"container", "component"}:
                boundaries.append(scope)
        elif view.kind == "systemLandscape" or view.kind == "custom":
            visible = set(people_and_systems)
        elif view.kind == "systemContext":
            scope = self.ref(view.scope, view.line)
            if scope is None or elements[scope].kind != "softwareSystem":
                _fail(f"systemContext view {view.key!r} must be scoped to a softwareSystem")
            visible = set(people_and_systems)
            external = visible - {scope}
            diagram.meta["scope"] = elements[scope].name
        elif view.kind == "container":
            scope = self.ref(view.scope, view.line)
            if scope is None or elements[scope].kind != "softwareSystem":
                _fail(f"container view {view.key!r} must be scoped to a softwareSystem")
            inner = {key for key, item in elements.items() if item.kind == "container" and item.parent == scope}
            visible = inner | (people_and_systems - {scope})
            external = visible - inner
            boundaries.append(scope)
            diagram.meta["scope"] = elements[scope].name
        elif view.kind == "component":
            scope = self.ref(view.scope, view.line)
            if scope is None or elements[scope].kind != "container":
                _fail(f"component view {view.key!r} must be scoped to a container")
            system = elements[scope].parent
            inner = {key for key, item in elements.items() if item.kind == "component" and item.parent == scope}
            siblings = {key for key, item in elements.items()
                        if item.kind == "container" and item.parent == system and key != scope}
            visible = inner | siblings | (people_and_systems - {system})
            external = visible - inner
            boundaries.append(scope)
            diagram.meta["scope"] = elements[scope].name
        elif view.kind == "deployment":
            return self.deployment(view, diagram)
        else:
            visible = set(people_and_systems)
        visible = self.apply_filters(view, visible, diagram)
        if view.relationship_ids is not None:
            by_id = {relationship.id: relationship for relationship in self.ws.relationships}
            chosen = [by_id[item] for item in view.relationship_ids if item in by_id]
            edges = [(item.source, item.target, item, item.implied) for item in chosen
                     if item.source in visible and item.target in visible]
        else:
            edges = self.lift(visible, self.ws.relationships)
            # `include *` keeps outside elements only when they touch the view's scope.
            if external and view.element_ids is None and ("*" in view.includes or not view.includes):
                inner = visible - external
                touching = {end for source, target, _, _ in edges if source in inner or target in inner
                            for end in (source, target)}
                visible = inner | (visible & external & touching)
                edges = self.lift(visible, self.ws.relationships)
        self.emit(diagram, visible, boundaries, edges)
        return diagram

    def apply_filters(self, view: View, visible: set[str], diagram: Diagram) -> set[str]:
        explicit: set[str] = set()
        expressions = 0
        for value in view.includes:
            if value == "*":
                continue
            if re.fullmatch(r"[A-Za-z0-9_\-.]+", value) and self._known(value):
                explicit.add(self.ref(value, view.line) or "")
            else:
                expressions += 1
        removed: set[str] = set()
        for value in view.excludes:
            if re.fullmatch(r"[A-Za-z0-9_\-.]+", value) and self._known(value):
                removed.add(self.ref(value, view.line) or "")
            else:
                expressions += 1
        if expressions:
            diagram.notes.append(f"{expressions} include/exclude expression(s) not evaluated; drew include *")
            self.ws.discarded["unsupported_statements"] += expressions
        if explicit and "*" not in view.includes:
            visible = (visible & explicit) | {item for item in explicit if item in self.ws.elements}
        return visible - removed

    def _known(self, value: str) -> bool:
        if value in self.ws.elements:
            return True
        if self.resolver is None:
            return False
        return value in self.resolver.identifiers

    def deployment(self, view: View, diagram: Diagram) -> Diagram:
        environment = view.environment or ""
        if self.resolver is not None:
            environment = self.resolver.environments.get(environment, environment)
        diagram.meta["environment"] = environment
        scope = self.ref(view.scope, view.line) if view.scope not in {None, "*"} else None
        if scope is not None:
            diagram.meta["scope"] = self.ws.elements[scope].name
        elements = self.ws.elements
        in_env = {key for key, item in elements.items()
                  if item.kind in {"deploymentNode", "infrastructureNode", "containerInstance", "softwareSystemInstance"}
                  and item.environment == environment}
        if not any(elements[key].kind == "deploymentNode" for key in in_env):
            _fail(f"deployment view {view.key!r} names an environment with no deployment nodes")
        leaves = {key for key in in_env if elements[key].kind != "deploymentNode"}
        if scope is not None:
            leaves = {key for key in leaves if elements[key].kind == "infrastructureNode"
                      or self.system_of(elements[key].instance_of or "") == scope
                      or elements[key].instance_of == scope}
        keep = set(leaves)
        for leaf in leaves:
            keep.update(item for item in self.ancestors(leaf) if item in in_env)
        instances: dict[str, list[str]] = {}
        for key in leaves:
            target = elements[key].instance_of
            if target:
                instances.setdefault(target, []).append(key)
        lifted: dict[tuple[str, str], tuple[str, str, Relationship, bool]] = {}
        for relationship in self.ws.relationships:
            if relationship.source in keep and relationship.target in keep:
                lifted.setdefault((relationship.source, relationship.target),
                                  (relationship.source, relationship.target, relationship, relationship.implied))
                continue
            source_owner = next((item for item in self.ancestors(relationship.source) if item in instances), None)
            target_owner = next((item for item in self.ancestors(relationship.target) if item in instances), None)
            if source_owner is None or target_owner is None or source_owner == target_owner:
                continue
            for source in instances[source_owner]:
                for target in instances[target_owner]:
                    lifted.setdefault((source, target), (source, target, relationship, True))
        self.emit(diagram, keep, [], list(lifted.values()), deployment=True)
        return diagram

    def dynamic(self, view: View, diagram: Diagram) -> Diagram:
        scope = self.ref(view.scope, view.line) if view.scope not in {None, "*"} else None
        if scope is not None:
            diagram.meta["scope"] = self.ws.elements[scope].name
        participants: list[str] = []
        edges: list[tuple[str, str, Relationship, bool]] = []
        for order, (source_ref, target_ref, description, technology) in enumerate(view.steps, start=1):
            source = self.ref(source_ref, view.line)
            target = self.ref(target_ref, view.line)
            if source is None or target is None:
                _fail(f"dynamic view {view.key!r} step {order} needs two elements")
            for item in (source, target):
                if item not in participants:
                    participants.append(item)
            model = next((relationship for relationship in self.ws.relationships
                          if (relationship.source, relationship.target) == (source, target)), None)
            relationship = Relationship(
                id=f"step-{order}", source=source, target=target,
                description=description or (model.description if model else ""),
                technology=technology or (model.technology if model else ""),
            )
            edges.append((source, target, relationship, False))
        if not edges:
            diagram.notes.append("dynamic view has no steps")
        self.emit(diagram, set(participants), [], edges, ordered=participants, keep_duplicates=True)
        diagram.meta["participants"] = str(len(participants))
        return diagram

    def emit(self, diagram: Diagram, visible: set[str], boundaries: list[str],
             edges: list[tuple[str, str, Relationship, bool]], deployment: bool = False,
             ordered: list[str] | None = None, keep_duplicates: bool = False) -> None:
        elements = self.ws.elements
        order = ordered or [key for key in elements if key in visible]
        nodes: dict[str, Node] = {}

        def add(node: Node) -> Node:
            if len(nodes) >= MAX_NODES:
                _fail(f"node limit exceeded (max {MAX_NODES})")
            nodes[node.id] = node
            diagram.nodes.append(node)
            return node

        for boundary in boundaries:
            element = elements[boundary]
            add(Node(id=boundary, label=element.name, shape="boundary", container=True, fields=_fields(element)))
        groups_used: dict[str, Node] = {}

        def parent_for(element: Element) -> str | None:
            if deployment:
                return element.parent if element.parent in visible else None
            boundary = next((item for item in self.ancestors(element.id)[1:] if item in boundaries), None)
            group = element.group
            if group and group in self.ws.groups:
                if group not in groups_used:
                    groups_used[group] = add(Node(id=group, label=self.ws.groups[group] or "Group", shape="group",
                                                  container=True, parent=boundary, fields=["element: group"]))
                return group
            return boundary

        for key in order:
            element = elements[key]
            add(Node(id=key, label=element.name, shape="node" if element.kind == "deploymentNode" else _shape(element),
                     container=element.kind == "deploymentNode", fields=_fields(element)))
        for key in order:
            node = nodes[key]
            node.parent = parent_for(elements[key])
        for node in diagram.nodes:
            if node.parent is not None and node.parent in nodes:
                nodes[node.parent].children.append(node.id)
                nodes[node.parent].container = True
        for node in diagram.nodes:
            depth, current, seen = 0, node.parent, set()
            while current is not None and current in nodes and current not in seen:
                seen.add(current)
                depth += 1
                current = nodes[current].parent
            node.depth = depth
        for count, (source, target, relationship, implied) in enumerate(edges, start=1):
            if len(diagram.edges) >= MAX_EDGES:
                _fail(f"edge limit exceeded (max {MAX_EDGES})")
            diagram.edges.append(Edge(
                id=relationship.id if not keep_duplicates and not implied else f"e{count}",
                source=source, target=target, label=relationship.description,
                technology=relationship.technology, style="dashed" if implied and deployment else "solid",
                implied=implied, order=count,
            ))
            nodes[source].out_degree += 1
            nodes[target].in_degree += 1


# --------------------------------------------------------------------------- #
# Loading, analysis, and output
# --------------------------------------------------------------------------- #


def _read_bounded(path: Path) -> str:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)
    except OSError as error:
        _fail(f"{path}: {error.strerror or 'cannot read'}")
    if len(data) > MAX_SOURCE_BYTES:
        _fail(f"source exceeds the {MAX_SOURCE_BYTES // (1024 * 1024)} MiB limit")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        _fail(f"{path.name}: source is not valid UTF-8 text")


def load(path: Path) -> tuple[Workspace, list[Diagram]]:
    text = _read_bounded(path)
    stripped = text.lstrip()
    if stripped.startswith("{"):
        workspace = parse_json(text)
        resolver: DslParser | None = None
    elif re.match(r"(?i)workspace\b", stripped) or re.search(r"(?im)^\s*workspace\b", text):
        workspace, resolver = parse_dsl(text)
    else:
        _fail("no Structurizr workspace found (expected DSL 'workspace { … }' or workspace JSON)")
    if not workspace.elements:
        _fail("workspace model has no elements")
    builder = ViewBuilder(workspace, resolver)
    views = workspace.views
    if not views:
        views = [View(kind="systemLandscape", key="model")]
        workspace.notes.append("no views defined; drew the system landscape of the model")
    diagrams = [builder.build(view, index) for index, view in enumerate(views)]
    return workspace, diagrams


def _has_cycle(diagram: Diagram) -> bool:
    adjacency: dict[str, list[str]] = {node.id: [] for node in diagram.nodes}
    for edge in diagram.edges:
        adjacency.setdefault(edge.source, []).append(edge.target)
    state: dict[str, int] = {}
    for start in adjacency:
        if state.get(start):
            continue
        stack: list[tuple[str, Any]] = [(start, iter(adjacency[start]))]
        state[start] = 1
        while stack:
            node, targets = stack[-1]
            for target in targets:
                if state.get(target) == 1:
                    return True
                if not state.get(target):
                    state[target] = 1
                    stack.append((target, iter(adjacency.get(target, []))))
                    break
            else:
                state[node] = 2
                stack.pop()
    return False


def _type_candidates(diagram: Diagram) -> list[str]:
    if diagram.kind == "dynamic":
        return ["sequence", "architecture"]
    if diagram.kind == "deployment":
        return ["deployment", "architecture"]
    return ["architecture", "dependency graph"]


def analyze(diagram: Diagram) -> dict[str, Any]:
    containers = [node for node in diagram.nodes if node.container or node.children]
    leaves = [node for node in diagram.nodes if not (node.container or node.children)]
    shapes: dict[str, int] = {}
    for node in diagram.nodes:
        shapes[node.shape] = shapes.get(node.shape, 0) + 1
    names = {node.id: node.label for node in diagram.nodes}
    hubs = [
        {"id": node.id, "label": node.label, "degree": node.in_degree + node.out_degree}
        for node in sorted(leaves, key=lambda item: (item.in_degree + item.out_degree, item.id), reverse=True)[:5]
        if node.in_degree + node.out_degree > 0
    ]
    candidates = _type_candidates(diagram)
    node_budget, edge_budget = BUDGETS.get(candidates[0], (9, 12))
    collapsible = sorted(
        (
            {"id": node.id, "label": node.label, "children": len(node.children),
             "child_labels": [names.get(child, child) for child in node.children][:8]}
            for node in containers if node.children
        ),
        key=lambda item: item["children"], reverse=True,
    )
    return {
        "nodes_total": len(diagram.nodes),
        "nodes_drawable": len(leaves),
        "containers": len(containers),
        "leaves": len(leaves),
        "edges_total": len(diagram.edges),
        "edges_labeled": sum(bool(edge.label) for edge in diagram.edges),
        "edges_implied": sum(edge.implied for edge in diagram.edges),
        "edges_dangling": 0,
        "max_depth": max((node.depth for node in diagram.nodes), default=0),
        "shapes": dict(sorted(shapes.items(), key=lambda item: (-item[1], item[0]))),
        "has_cycle": _has_cycle(diagram),
        "hubs": hubs,
        "entry_points": [node.label for node in leaves if node.out_degree and not node.in_degree][:6],
        "terminals": [node.label for node in leaves if node.in_degree and not node.out_degree][:6],
        "orphans": [node.label for node in leaves if not node.in_degree and not node.out_degree][:6],
        "type_candidates": candidates,
        "collapsible_groups": collapsible[:8],
        "node_budget": node_budget,
        "edge_budget": edge_budget,
        "over_node_budget": len(leaves) > node_budget,
        "over_edge_budget": len(diagram.edges) > edge_budget,
    }


def _escape_markdown(text: str) -> str:
    encoded = html.escape(text, quote=False)
    return re.sub(r"([\\`*{}\[\]()#+\-.!_|>])", r"\\\1", encoded)


def _escape_table(text: str) -> str:
    return _escape_markdown(text.replace("\n", " ⏎ "))


def digest(path: Path, workspace: Workspace, diagrams: list[Diagram], selected: list[Diagram], max_rows: int) -> str:
    output = [f"# Structurizr IR — {path.name}", ""]
    output.append(f"workspace: {_escape_markdown(workspace.name) or '-'} ({workspace.format}); "
                  f"{len(workspace.elements)} element(s), {len(workspace.relationships)} relationship(s)")
    output.append(f"{len(diagrams)} diagram(s): " + ", ".join(
        f"[{item.index}] {item.kind} {_escape_markdown(item.key)} ({len(item.nodes)}n/{len(item.edges)}e)"
        for item in diagrams))
    if workspace.skipped_views:
        output.append("- views not drawn: " + ", ".join(_escape_markdown(item) for item in workspace.skipped_views[:10]))
    discarded = workspace.discarded
    output.append(
        f"- discarded: {discarded['style_directives']} style/layout statement(s), "
        f"{discarded['links_and_properties']} url/property block(s), {discarded['documentation']} docs/ADR link(s)"
    )
    if discarded["preprocessor_directives"]:
        output.append(f"- preprocessor: {discarded['preprocessor_directives']} directive(s) not followed or evaluated")
    if discarded["substitutions_left_inert"]:
        output.append(f"- substitutions: {discarded['substitutions_left_inert']} ${{…}} reference(s) left as literal text")
    if discarded["unsupported_statements"]:
        output.append(f"- unsupported: {discarded['unsupported_statements']} statement(s) on lines "
                      + ", ".join(str(line) for line in workspace.unsupported_lines[:20]))
    if workspace.notes:
        output.append("- ledger: " + "; ".join(_escape_markdown(note) for note in workspace.notes[:12]))
    for diagram in selected:
        info = analyze(diagram)
        heading = f"## Diagram {diagram.index} — {diagram.kind} view {_escape_markdown(diagram.key)}"
        output.extend([
            "", heading, "",
            f"- source layout: discarded; direction: {diagram.direction}",
            f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
            f"{info['containers']} containers, depth {info['max_depth']}",
            f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, {info['edges_implied']} implied), "
            f"cycle: {info['has_cycle']}",
            f"- shapes: {info['shapes']}",
            f"- type candidates: {', '.join(info['type_candidates'])}",
            f"- budget: nodes {'OVER' if info['over_node_budget'] else 'ok'} (max {info['node_budget']}), "
            f"edges {'OVER' if info['over_edge_budget'] else 'ok'} (max {info['edge_budget']})",
        ])
        if diagram.title:
            output.append(f"- title: {_escape_markdown(diagram.title)}")
        if diagram.meta:
            output.append("- meta: " + "; ".join(f"{key}: {_escape_table(value)}" for key, value in diagram.meta.items()))
        if diagram.notes:
            output.append("- notes: " + "; ".join(_escape_markdown(note) for note in diagram.notes[:8]))
        if info["hubs"]:
            output.append("- hubs (focal candidates): " + ", ".join(
                f"{_escape_markdown(hub['label'])}({hub['degree']})" for hub in info["hubs"]))
        if info["orphans"]:
            output.append(f"- unconnected: {', '.join(_escape_markdown(label) for label in info['orphans'])}")
        if info["collapsible_groups"]:
            output.append("- collapsible groups (simplify here first):")
            for group in info["collapsible_groups"]:
                output.append(f"  - {_escape_markdown(group['label'])} — {group['children']} children: "
                              + ", ".join(_escape_markdown(label) for label in group["child_labels"]))
        output.extend(["", "### Nodes", "", "| id | label | shape | depth | parent | deg | fields |",
                       "|---|---|---|---|---|---|---|"])
        for node in diagram.nodes[:max_rows]:
            output.append(
                f"| {_escape_table(node.id)} | {_escape_table(node.label)} | {node.shape} | {node.depth} | "
                f"{_escape_table(node.parent) if node.parent else '-'} | {node.in_degree}/{node.out_degree} | "
                f"{_escape_table('; '.join(node.fields)) or '-'} |"
            )
        if len(diagram.nodes) > max_rows:
            output.append(f"| … | +{len(diagram.nodes) - max_rows} more (use --json) | | | | | |")
        names = {node.id: node.label.split("\n")[0] for node in diagram.nodes}
        header = "| # | source | target | label | technology | marks |" if diagram.kind == "dynamic" \
            else "| source | target | label | technology | marks |"
        output.extend(["", "### Edges", "", header, "|---" * (header.count("|") - 1) + "|"])
        for edge in diagram.edges[:max_rows]:
            marks = [edge.style] + (["implied"] if edge.implied else [])
            cells = [_escape_table(names.get(edge.source, edge.source)), _escape_table(names.get(edge.target, edge.target)),
                     _escape_table(edge.label) or "-", _escape_table(edge.technology) or "-", " ".join(marks)]
            if diagram.kind == "dynamic":
                cells.insert(0, str(edge.order))
            output.append("| " + " | ".join(cells) + " |")
        if len(diagram.edges) > max_rows:
            output.append(f"| … | +{len(diagram.edges) - max_rows} more (use --json) |")
    output.append("")
    return "\n".join(output)


def to_json(path: Path, workspace: Workspace, diagrams: list[Diagram], selected: list[Diagram]) -> str:
    return json.dumps(
        {
            "source": str(path),
            "format": workspace.format,
            "workspace": workspace.name,
            "diagrams_total": len(diagrams),
            "discarded": workspace.discarded,
            "unsupported_lines": workspace.unsupported_lines,
            "skipped_views": workspace.skipped_views,
            "ledger": workspace.notes,
            "meta": workspace.meta,
            "diagrams": [
                {
                    "index": diagram.index,
                    "kind": diagram.kind,
                    "key": diagram.key,
                    "title": diagram.title,
                    "direction": diagram.direction,
                    "analysis": analyze(diagram),
                    "meta": diagram.meta,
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


def select(diagrams: list[Diagram], selector: str | None) -> list[Diagram]:
    if selector is None:
        return diagrams[:1]
    if selector == "all":
        return diagrams
    if selector.isdecimal():
        index = int(selector)
        if index >= len(diagrams):
            _fail(f"no diagram with index {index} (have 0..{len(diagrams) - 1})")
        return [diagrams[index]]
    _fail("--diagram must be an index or 'all'")


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except ExtractError as error:
        print(f"structurizr_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    except RecursionError:
        print("structurizr_extract: input nests too deeply", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help="Structurizr DSL (.dsl) or workspace JSON (.json)")
    parser.add_argument("--diagram", help="view index or 'all' (default: first view)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40, help="rows per table in the Markdown digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        _fail("--max-rows must be at least 1")
    path = Path(args.file)
    if not path.is_file():
        _fail(f"{path}: no such file")
    workspace, diagrams = load(path)
    selected = select(diagrams, args.diagram)
    output = to_json(path, workspace, diagrams, selected) if args.json else digest(path, workspace, diagrams, selected, args.max_rows)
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
