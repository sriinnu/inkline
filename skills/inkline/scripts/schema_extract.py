#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from database schemas and dbt lineage.

Trust boundary: this program parses bounded text. It never executes, renders,
fetches, or connects to anything: no database, no `dbt`, no `prisma`, no Jinja.
Every name, type, and label is untrusted data and is emitted only as inert text.
Values are never emitted: DEFAULT expressions, CHECK bodies, comments, INSERT
and COPY rows, Prisma `@default` and datasource URLs, and dbt SQL, descriptions,
and owners are skipped. `.env*`, key, and `profiles.yml` files are never opened.

Sources (auto-detected from a file or a directory):
  sql     SQL DDL: CREATE / ALTER / DROP / RENAME TABLE in PostgreSQL, MySQL/MariaDB,
          or SQLite dialect, including pg_dump and mysqldump output and migration
          folders (applied in path order)
  prisma  Prisma schema (*.prisma, one file or a multi-file schema folder)
  dbt     dbt lineage from target/manifest.json, or from model files' ref() and
          source() calls when there is no manifest

The output mirrors infra_extract.py: one diagram per source kind found, each with
nodes, edges, an `analysis` block, and a Markdown digest. Every node and edge
carries `data["evidence"]`: `verified` (declared in the source) or `inferred`
(a `<name>_id` column matching a table without a declared key, or a table or
model that is referenced but never defined).

Usage:
    python3 schema_extract.py <file-or-dir> [--source auto|sql|prisma|dbt]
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


MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_MANIFEST_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 96 * 1024 * 1024
MAX_FILES = 500
MAX_WALK_ENTRIES = 20000
MAX_WALK_DEPTH = 12
MAX_NODES = 2000
MAX_EDGES = 5000
MAX_STATEMENTS = 100000
MAX_TOKENS = 200000
MAX_PAREN_DEPTH = 64
MAX_COLUMNS = 1000
MAX_LABEL = 120
MAX_TYPE = 48
COLUMNS_SHOWN = 12
SOURCES = ("sql", "prisma", "dbt")
SUPPORTED = "SQL DDL (*.sql), Prisma (*.prisma), dbt (manifest.json or model files)"
SKIP_DIRS = {
    ".git", "node_modules", "vendor", ".venv", "venv", "__pycache__",
    "dbt_packages", "dbt_modules", "logs", ".terraform",
}
DBT_NON_MODEL_DIRS = {"macros", "tests", "analyses", "analysis"}
DEFAULT_SCHEMAS = {"public", "dbo", "main"}
# Budgets from the type references: (max nodes, max edges).
BUDGETS = {
    "db-schema": (5, 6),
    "er": (9, 12),
    "dependency": (9, 14),
    "data-flow": (9, 12),
    "medallion": (9, 12),
}
DB_SCHEMA_MAX_COLUMNS = 8
LAYER_SETS = (
    ("bronze", "silver", "gold"),
    ("raw", "staging", "intermediate", "marts"),
)

SECRET_FILE = re.compile(
    r"^\.env|\.pem$|\.key$|\.p12$|\.pfx$|^id_(rsa|ed25519|ecdsa)|^profiles\.ya?ml$|^\.pgpass$|^\.my\.cnf$",
    re.I,
)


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
        default_factory=lambda: {
            "values_withheld": 0,
            "data_statements_skipped": 0,
            "statements_not_modeled": 0,
        }
    )
    _nodes_by_id: dict[str, Node] = field(default_factory=dict, init=False, repr=False)
    _edges_by_key: dict[tuple[str, str], Edge] = field(default_factory=dict, init=False, repr=False)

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

    def link(
        self,
        source: str,
        target: str,
        label: str = "",
        evidence: str = "verified",
        arrowhead: str = "arrow",
        data: dict[str, Any] | None = None,
    ) -> None:
        if source == target or source not in self._nodes_by_id or target not in self._nodes_by_id:
            return
        label = _clean(label, 60)
        existing = self._edges_by_key.get((source, target))
        if existing is not None:
            if evidence == "verified" and existing.data.get("evidence") == "inferred":
                existing.label, existing.style = label, "solid"
                existing.data = {**(data or {}), "evidence": "verified"}
            elif evidence == existing.data.get("evidence") and label and label not in existing.label.split("; "):
                existing.label = _clean(f"{existing.label}; {label}" if existing.label else label)
            return
        if len(self.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        edge = Edge(
            id=f"e{len(self.edges) + 1}",
            source=source,
            target=target,
            label=label,
            style="solid" if evidence == "verified" else "dashed",
            arrowhead=arrowhead,
            order=len(self.edges) + 1,
            data={**(data or {}), "evidence": evidence},
        )
        self.edges.append(edge)
        self._edges_by_key[(source, target)] = edge


@dataclass
class SourceFile:
    rel: str
    kind: str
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
    return _CONTROL.sub(" ", value).strip()[:limit]


def _d(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _l(value: Any) -> list:
    return value if isinstance(value, list) else []


def _line_at(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


# ---------------------------------------------------------------------------
# Schema model shared by SQL and Prisma
# ---------------------------------------------------------------------------


@dataclass
class Column:
    name: str
    type: str = ""
    pk: bool = False
    unique: bool = False
    not_null: bool = False


@dataclass
class ForeignKey:
    columns: list[str]
    target: Any  # a Table once resolved, else the referenced name parts
    target_columns: list[str] = field(default_factory=list)
    name: str = ""
    on_delete: str = ""
    many_to_many: bool = False


@dataclass
class Table:
    parts: list[str]
    schema: str = ""
    kind: str = "table"
    defined: bool = True
    source: str = ""
    columns: dict[str, Column] = field(default_factory=dict)
    primary_key: list[str] = field(default_factory=list)
    uniques: list[tuple[str, ...]] = field(default_factory=list)
    fks: list[ForeignKey] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def display(self) -> str:
        parts = self.parts
        if len(parts) >= 2 and parts[-2].casefold() in DEFAULT_SCHEMAS:
            parts = parts[-1:]
        return ".".join(parts[-2:])

    def add_column(self, column: Column) -> None:
        if len(self.columns) >= MAX_COLUMNS and column.name.casefold() not in self.columns:
            _fail(f"{self.display}: column limit exceeded (max {MAX_COLUMNS})")
        self.columns[column.name.casefold()] = column


def _key(parts: list[str]) -> str:
    folded = [p.casefold() for p in parts]
    if len(folded) >= 2 and folded[-2] in DEFAULT_SCHEMAS:
        folded = folded[-1:]
    return ".".join(folded[-2:])


class Registry:
    """Tables by key; renames keep object identity so resolved keys follow them."""

    def __init__(self) -> None:
        self.tables: dict[str, Table] = {}

    def find(self, parts: list[str]) -> Table | None:
        table = self.tables.get(_key(parts))
        if table is not None:
            return table
        last = parts[-1].casefold()
        matches = [t for t in self.tables.values() if t.parts[-1].casefold() == last]
        return matches[0] if len(matches) == 1 else None

    def get_or_stub(self, parts: list[str], source: str) -> Table:
        table = self.find(parts)
        if table is None:
            table = Table(parts=list(parts), schema=_schema_of(parts), defined=False, source=source)
            self.tables[_key(parts)] = table
        return table

    def define(self, table: Table) -> Table:
        key = _key(table.parts)
        existing = self.tables.get(key)
        if existing is not None and not existing.defined:
            # A stub created by an earlier reference: fill it in place so references follow.
            existing.parts, existing.schema, existing.defined = table.parts, table.schema, True
            existing.source, existing.kind, existing.extra = table.source, table.kind, table.extra
            existing.columns, existing.primary_key = table.columns, table.primary_key
            existing.uniques, existing.fks = table.uniques, existing.fks + table.fks
            return existing
        self.tables[key] = table
        return table

    def drop(self, parts: list[str]) -> bool:
        table = self.find(parts)
        if table is None:
            return False
        del self.tables[next(k for k, v in self.tables.items() if v is table)]
        for other in self.tables.values():
            other.fks = [fk for fk in other.fks if fk.target is not table]
        return True

    def rename(self, table: Table, parts: list[str]) -> None:
        del self.tables[next(k for k, v in self.tables.items() if v is table)]
        if len(parts) == 1 and len(table.parts) > 1:
            parts = table.parts[:-1] + parts
        table.parts, table.schema = list(parts), _schema_of(parts)
        self.tables[_key(parts)] = table


def _schema_of(parts: list[str]) -> str:
    if len(parts) >= 2 and parts[-2].casefold() not in DEFAULT_SCHEMAS:
        return parts[-2]
    return ""


# ---------------------------------------------------------------------------
# SQL: statement splitter
# ---------------------------------------------------------------------------

_SQL_SPECIAL = re.compile(r"--|/\*|['\"`\[;]|\$(?:[^\W\d]\w*)?\$")
_SQL_LEAD = re.compile(r"(?:\s|\\[^\n]*|--[^\n]*|/\*.*?\*/)*", re.S)  # blanks, comments, psql meta lines
_COPY_STDIN = re.compile(r"\s*COPY\b[^;]*?\bFROM\s+STDIN\b", re.I)
_COPY_END = re.compile(r"^\\\.[ \t\r]*$", re.M)
_MYSQL_HINT = re.compile(r"`|\bENGINE\s*=|\bAUTO_INCREMENT\b|\bUNSIGNED\b", re.I)
_QUOTED = {
    False: {
        "'": re.compile(r"'(?:[^']|'')*'"),
        '"': re.compile(r'"(?:[^"]|"")*"'),
        "`": re.compile(r"`(?:[^`]|``)*`"),
        "[": re.compile(r"\[[^\]]*\]"),
    },
    True: {
        "'": re.compile(r"'(?:[^'\\]|''|\\.)*'", re.S),
        '"': re.compile(r'"(?:[^"\\]|""|\\.)*"', re.S),
        "`": re.compile(r"`(?:[^`]|``)*`"),
        "[": re.compile(r"\[[^\]]*\]"),
    },
}


def split_sql(text: str, rel: str, mysql: bool) -> list[tuple[int, str]]:
    """Split on top-level `;`. Comments become spaces and dollar-quoted bodies become ''."""
    statements: list[tuple[int, str]] = []
    pos, n = 0, len(text)
    while pos < n:
        pos = _SQL_LEAD.match(text, pos).end()
        if pos >= n:
            break
        start, parts, seg = pos, [], pos
        while True:
            hit = _SQL_SPECIAL.search(text, pos)
            if hit is None:
                parts.append(text[seg:])
                pos = n
                break
            token = hit.group()
            if token == ";":
                parts.append(text[seg:hit.start()])
                pos = hit.end()
                break
            if token in ("'", '"', "`", "["):
                quoted = _QUOTED[mysql][token].match(text, hit.start())
                if quoted is None:
                    if token == "[":
                        pos = hit.end()
                        continue
                    _fail(f"{rel}:{_line_at(text, hit.start())}: unterminated {token} quote")
                pos = quoted.end()
                continue
            if token == "--":
                end = text.find("\n", hit.end())
                end = n if end < 0 else end
                filler = " "
            elif token == "/*":
                end = text.find("*/", hit.end())
                if end < 0:
                    _fail(f"{rel}:{_line_at(text, hit.start())}: unterminated /* comment")
                end += 2
                filler = " "
            else:
                end = text.find(token, hit.end())
                if end < 0:
                    _fail(f"{rel}:{_line_at(text, hit.start())}: unterminated {token} quoted body")
                end += len(token)
                filler = " '' "
            parts.append(text[seg:hit.start()])
            parts.append(filler)
            pos = seg = end
        statement = "".join(parts)
        if statement.strip():
            if len(statements) >= MAX_STATEMENTS:
                _fail(f"{rel}: statement limit exceeded (max {MAX_STATEMENTS})")
            statements.append((_line_at(text, start), statement))
            if _COPY_STDIN.match(statement):
                end_marker = _COPY_END.search(text, pos)
                pos = n if end_marker is None else end_marker.end()
    return statements


# ---------------------------------------------------------------------------
# SQL: tokens and parser
# ---------------------------------------------------------------------------


@dataclass
class Tok:
    kind: str  # id, qid, str, num, p
    value: str


_TOKEN = {
    False: re.compile(
        r"""\s+
        |(?P<qid>"(?:[^"]|"")*"|`(?:[^`]|``)*`|\[[^\]]*\])
        |(?P<str>[EeNnBbXx]?'(?:[^']|'')*')
        |(?P<id>[^\W\d][\w$]*)
        |(?P<num>\d[\w.]*)
        |(?P<p>::|.)""",
        re.S | re.X,
    ),
    True: re.compile(
        r"""\s+
        |(?P<qid>`(?:[^`]|``)*`|\[[^\]]*\])
        |(?P<str>[EeNnBbXx]?'(?:[^'\\]|''|\\.)*'|"(?:[^"\\]|""|\\.)*")
        |(?P<id>[^\W\d][\w$]*)
        |(?P<num>\d[\w.]*)
        |(?P<p>::|.)""",
        re.S | re.X,
    ),
}


def tokenize(statement: str, mysql: bool, where: str) -> list[Tok]:
    tokens: list[Tok] = []
    for match in _TOKEN[mysql].finditer(statement):
        kind = match.lastgroup
        if kind is None:
            continue
        value = match.group()
        if kind == "qid":
            quote = value[0]
            inner = value[1:-1]
            value = inner if quote == "[" else inner.replace(quote * 2, quote)
        tokens.append(Tok(kind, value))
        if len(tokens) > MAX_TOKENS:
            _fail(f"{where}: statement exceeds {MAX_TOKENS} tokens")
    return tokens


def _name_of(tok: Tok | None) -> str | None:
    """An identifier's text; a MySQL "double-quoted" string counts in a name position."""
    if tok is None:
        return None
    if tok.kind in ("id", "qid"):
        return tok.value
    if tok.kind == "str" and tok.value.startswith('"'):
        return tok.value[1:-1].replace('""', '"')
    return None


def _kw(tok: Tok | None) -> str:
    return tok.value.upper() if tok is not None and tok.kind == "id" else ""


def _is_p(tok: Tok | None, value: str) -> bool:
    return tok is not None and tok.kind == "p" and tok.value == value


class Cursor:
    def __init__(self, tokens: list[Tok], where: str) -> None:
        self.t = tokens
        self.i = 0
        self.where = where

    def peek(self, offset: int = 0) -> Tok | None:
        index = self.i + offset
        return self.t[index] if index < len(self.t) else None

    def kw(self, offset: int = 0) -> str:
        return _kw(self.peek(offset))

    def done(self) -> bool:
        return self.i >= len(self.t)

    def accept(self, *words: str) -> bool:
        if all(self.kw(k) == word for k, word in enumerate(words)):
            self.i += len(words)
            return True
        return False

    def ident(self) -> str | None:
        name = _name_of(self.peek())
        if name is not None:
            self.i += 1
        return name

    def qname(self) -> list[str]:
        first = self.ident()
        if first is None:
            _fail(f"{self.where}: expected a table name")
        parts = [first]
        while _is_p(self.peek(), ".") and len(parts) < 4:
            self.i += 1
            part = self.ident()
            if part is None:
                _fail(f"{self.where}: expected a name after '.'")
            parts.append(part)
        return parts

    def group(self) -> list[Tok]:
        """Return the tokens inside the parenthesized group at the cursor."""
        if not _is_p(self.peek(), "("):
            _fail(f"{self.where}: expected '('")
        depth, start = 0, self.i
        while self.i < len(self.t):
            tok = self.t[self.i]
            self.i += 1
            if tok.kind == "p" and tok.value == "(":
                depth += 1
                if depth > MAX_PAREN_DEPTH:
                    _fail(f"{self.where}: parentheses nested deeper than {MAX_PAREN_DEPTH}")
            elif tok.kind == "p" and tok.value == ")":
                depth -= 1
                if depth == 0:
                    return self.t[start + 1:self.i - 1]
        _fail(f"{self.where}: unbalanced parentheses")

    def skip_group(self) -> None:
        if _is_p(self.peek(), "("):
            self.group()


def split_commas(tokens: list[Tok], where: str) -> list[list[Tok]]:
    parts: list[list[Tok]] = [[]]
    depth = 0
    for tok in tokens:
        if tok.kind == "p" and tok.value == "(":
            depth += 1
            if depth > MAX_PAREN_DEPTH:
                _fail(f"{where}: parentheses nested deeper than {MAX_PAREN_DEPTH}")
        elif tok.kind == "p" and tok.value == ")":
            depth -= 1
        elif depth == 0 and tok.kind == "p" and tok.value == ",":
            parts.append([])
            continue
        parts[-1].append(tok)
    return [part for part in parts if part]


def _name_list(tokens: list[Tok], where: str) -> list[str]:
    names = []
    for part in split_commas(tokens, where):
        name = _name_of(part[0])
        if name is not None:
            names.append(name)
    return names


def _type_text(tokens: list[Tok]) -> str:
    out = ""
    for tok in tokens:
        text = "'…'" if tok.kind == "str" else tok.value
        if not out:
            out = text
        elif text in ("(", ")", ",", "[", "]", "::", ".") or out.endswith(("(", "[", "::", ".")):
            out += text
        else:
            out += " " + text
    return _clean(out, MAX_TYPE)


_COLUMN_STOP = {
    "CONSTRAINT", "PRIMARY", "REFERENCES", "NOT", "NULL", "DEFAULT", "UNIQUE", "CHECK",
    "GENERATED", "COLLATE", "AUTO_INCREMENT", "AUTOINCREMENT", "IDENTITY", "COMMENT",
    "CHARSET", "VISIBLE", "INVISIBLE", "ON", "AS", "STORED", "FIRST", "AFTER",
}
_ON_DELETE = {"CASCADE": "cascade", "RESTRICT": "restrict", "SET NULL": "set null",
              "SET DEFAULT": "set default", "NO ACTION": "no action"}


def _references(cur: Cursor, columns: list[str], name: str = "") -> ForeignKey:
    target = cur.qname()
    target_columns = _name_list(cur.group(), cur.where) if _is_p(cur.peek(), "(") else []
    fk = ForeignKey(columns=columns, target=target, target_columns=target_columns, name=name)
    while not cur.done():
        if cur.accept("ON", "DELETE"):
            for words, action in _ON_DELETE.items():
                if cur.accept(*words.split()):
                    fk.on_delete = action
                    break
        elif cur.accept("ON", "UPDATE"):
            for words in _ON_DELETE:
                if cur.accept(*words.split()):
                    break
        elif cur.kw() in ("MATCH", "DEFERRABLE", "INITIALLY", "NOT", "DEFERRED", "IMMEDIATE",
                          "FULL", "PARTIAL", "SIMPLE", "VALID", "ENFORCED"):
            cur.i += 1
        else:
            break
    return fk


def parse_column(tokens: list[Tok], table: Table, where: str) -> None:
    name = _name_of(tokens[0])
    if name is None:
        return
    column = Column(name=_clean(name))
    end, depth = 1, 0
    while end < len(tokens):
        tok = tokens[end]
        if depth == 0 and tok.kind == "id":
            word = tok.value.upper()
            if word in _COLUMN_STOP or (word == "CHARACTER" and _kw(tokens[end + 1] if end + 1 < len(tokens) else None) == "SET"):
                break
        if tok.kind == "p" and tok.value == "(":
            depth += 1
        elif tok.kind == "p" and tok.value == ")":
            depth -= 1
        end += 1
    column.type = _type_text(tokens[1:end])
    cur = Cursor(tokens[end:], where)
    constraint = ""
    while not cur.done():
        if _is_p(cur.peek(), "("):
            cur.group()
        elif cur.accept("CONSTRAINT"):
            constraint = cur.ident() or ""
        elif cur.accept("PRIMARY", "KEY"):
            column.pk, column.not_null = True, True
        elif cur.accept("NOT", "NULL"):
            column.not_null = True
        elif cur.accept("UNIQUE"):
            column.unique = True
        elif cur.accept("REFERENCES"):
            table.fks.append(_references(cur, [column.name], _clean(constraint)))
        else:
            cur.i += 1
    table.add_column(column)
    if column.pk and column.name not in table.primary_key:
        table.primary_key = [column.name]


def _is_table_constraint(part: list[Tok]) -> bool:
    first = _kw(part[0])
    second = _kw(part[1]) if len(part) > 1 else ""
    second_tok = part[1] if len(part) > 1 else None
    if first in ("CONSTRAINT", "CHECK", "EXCLUDE", "FULLTEXT", "SPATIAL"):
        return True
    if first in ("PRIMARY", "FOREIGN"):
        return second == "KEY"
    if first == "UNIQUE":
        return _is_p(second_tok, "(") or second in ("KEY", "INDEX")
    if first in ("KEY", "INDEX"):
        return _is_p(second_tok, "(") or (len(part) > 2 and _is_p(part[2], "("))
    return False


def parse_table_constraint(cur: Cursor, table: Table) -> None:
    name = ""
    if cur.accept("CONSTRAINT"):
        name = _clean(cur.ident() or "")
    if cur.accept("PRIMARY", "KEY"):
        while cur.kw() in ("CLUSTERED", "NONCLUSTERED", "USING", "BTREE", "HASH"):
            cur.i += 1
        columns = _name_list(cur.group(), cur.where)
        table.primary_key = columns
        for column in columns:
            if column.casefold() in table.columns:
                table.columns[column.casefold()].pk = True
    elif cur.accept("FOREIGN", "KEY"):
        if not _is_p(cur.peek(), "("):
            name = name or _clean(cur.ident() or "")
        columns = _name_list(cur.group(), cur.where)
        if cur.accept("REFERENCES"):
            table.fks.append(_references(cur, columns, name))
    elif cur.accept("UNIQUE"):
        cur.accept("KEY") or cur.accept("INDEX")
        if not _is_p(cur.peek(), "("):
            cur.ident()
        if _is_p(cur.peek(), "("):
            columns = tuple(c.casefold() for c in _name_list(cur.group(), cur.where))
            table.uniques.append(columns)
            if len(columns) == 1 and columns[0] in table.columns:
                table.columns[columns[0]].unique = True


_CREATE_TABLE = re.compile(
    r"\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:GLOBAL|LOCAL)\s+)?"
    r"(?:(?:TEMP|TEMPORARY|UNLOGGED|FOREIGN)\s+)?TABLE\b",
    re.I,
)
_ALTER_TABLE = re.compile(r"\s*ALTER\s+TABLE\b", re.I)
_DROP_TABLE = re.compile(r"\s*DROP\s+TABLE\b", re.I)
_RENAME_TABLE = re.compile(r"\s*RENAME\s+TABLE\b", re.I)
_CREATE_ENUM = re.compile(r"\s*CREATE\s+TYPE\s+[^;]*?\bAS\s+ENUM\b", re.I)
_DATA_STATEMENT = re.compile(r"\s*(?:INSERT|COPY|UPDATE|DELETE|REPLACE|MERGE|UPSERT|LOAD)\b", re.I)
_SETUP_STATEMENT = re.compile(
    r"\s*(?:SET|BEGIN|COMMIT|START|END|USE|LOCK|UNLOCK|SELECT\s+pg_catalog\.set_config|PRAGMA)\b", re.I
)
_LEADING_WORDS = re.compile(r"\s*([A-Za-z]+)(?:\s+(?:OR\s+REPLACE\s+)?(?:UNIQUE\s+)?([A-Za-z]+))?")


class SqlState:
    def __init__(self) -> None:
        self.registry = Registry()
        self.enums: list[str] = []
        self.not_modeled: dict[str, int] = {}
        self.data_statements = 0
        self.partitions = 0
        self.files: list[str] = []
        self.dialects: set[str] = set()


def _note_not_modeled(state: SqlState, statement: str) -> None:
    words = _LEADING_WORDS.match(statement)
    label = " ".join(w.upper() for w in (words.groups() if words else ()) if w) or "?"
    label = _clean(label, 30)
    state.not_modeled[label] = state.not_modeled.get(label, 0) + 1


def apply_sql(state: SqlState, text: str, rel: str) -> None:
    mysql = bool(_MYSQL_HINT.search(text))
    state.dialects.add("mysql" if mysql else "standard")
    state.files.append(rel)
    for line, statement in split_sql(text, rel, mysql):
        where = f"{rel}:{line}"
        if _CREATE_TABLE.match(statement):
            _create_table(state, tokenize(statement, mysql, where), where)
        elif _ALTER_TABLE.match(statement):
            _alter_table(state, tokenize(statement, mysql, where), where)
        elif _DROP_TABLE.match(statement):
            cur = Cursor(tokenize(statement, mysql, where), where)
            cur.accept("DROP", "TABLE")
            cur.accept("IF", "EXISTS")
            for part in split_commas(cur.t[cur.i:], where):
                part_cur = Cursor(part, where)
                if _name_of(part[0]) is not None:
                    state.registry.drop(part_cur.qname())
        elif _RENAME_TABLE.match(statement):
            cur = Cursor(tokenize(statement, mysql, where), where)
            cur.accept("RENAME", "TABLE")
            for part in split_commas(cur.t[cur.i:], where):
                part_cur = Cursor(part, where)
                old = part_cur.qname()
                if part_cur.accept("TO"):
                    table = state.registry.find(old)
                    if table is not None:
                        state.registry.rename(table, part_cur.qname())
        elif _CREATE_ENUM.match(statement):
            cur = Cursor(tokenize(statement, mysql, where), where)
            cur.accept("CREATE", "TYPE")
            state.enums.append(_clean(".".join(cur.qname()), 60))
        elif _DATA_STATEMENT.match(statement):
            state.data_statements += 1
        elif not _SETUP_STATEMENT.match(statement):
            _note_not_modeled(state, statement)


def _create_table(state: SqlState, tokens: list[Tok], where: str) -> None:
    cur = Cursor(tokens, where)
    cur.accept("CREATE")
    cur.accept("OR", "REPLACE")
    while cur.kw() in ("GLOBAL", "LOCAL", "TEMP", "TEMPORARY", "UNLOGGED", "FOREIGN"):
        cur.i += 1
    cur.accept("TABLE")
    cur.accept("IF", "NOT", "EXISTS")
    parts = [_clean(p, 80) for p in cur.qname()]
    if cur.accept("PARTITION", "OF"):
        state.partitions += 1
        return
    table = Table(parts=parts, schema=_schema_of(parts), source=where)
    if _is_p(cur.peek(), "("):
        for part in split_commas(cur.group(), where):
            if _is_table_constraint(part):
                parse_table_constraint(Cursor(part, where), table)
            elif _kw(part[0]) == "LIKE":
                like = Cursor(part[1:], where)
                if not like.done():
                    table.extra["like"] = _clean(".".join(like.qname()), 80)
            else:
                parse_column(part, table, where)
    elif cur.accept("AS") or cur.kw() == "SELECT":
        table.extra["created_as"] = "query"
    while not cur.done():
        if cur.accept("INHERITS"):
            inherits = _name_list(cur.group(), where) if _is_p(cur.peek(), "(") else []
            if inherits:
                table.extra["inherits"] = _clean(", ".join(inherits), 80)
        else:
            cur.i += 1
    for column in table.primary_key:
        if column.casefold() in table.columns:
            table.columns[column.casefold()].pk = True
    state.registry.define(table)


def _alter_table(state: SqlState, tokens: list[Tok], where: str) -> None:
    cur = Cursor(tokens, where)
    cur.accept("ALTER", "TABLE")
    cur.accept("IF", "EXISTS")
    cur.accept("ONLY")
    parts = [_clean(p, 80) for p in cur.qname()]
    if _is_p(cur.peek(), "*"):
        cur.i += 1
    table = state.registry.get_or_stub(parts, where)
    for action in split_commas(cur.t[cur.i:], where):
        act = Cursor(action, where)
        if act.accept("ADD"):
            if _is_table_constraint(action[1:]):
                parse_table_constraint(act, table)
            else:
                act.accept("COLUMN")
                act.accept("IF", "NOT", "EXISTS")
                if not act.done():
                    parse_column(act.t[act.i:], table, where)
        elif act.accept("DROP"):
            if act.accept("CONSTRAINT") or act.accept("FOREIGN", "KEY"):
                act.accept("IF", "EXISTS")
                name = (act.ident() or "").casefold()
                table.fks = [fk for fk in table.fks if fk.name.casefold() != name]
            elif act.accept("PRIMARY", "KEY"):
                for column in table.columns.values():
                    column.pk = False
                table.primary_key = []
            elif act.kw() in ("INDEX", "KEY", "CHECK"):
                pass
            else:
                act.accept("COLUMN")
                act.accept("IF", "EXISTS")
                name = (act.ident() or "").casefold()
                table.columns.pop(name, None)
                table.fks = [fk for fk in table.fks if name not in (c.casefold() for c in fk.columns)]
        elif act.accept("RENAME"):
            if act.accept("TO") or act.accept("AS"):
                state.registry.rename(table, act.qname())
            elif act.accept("CONSTRAINT"):
                pass
            else:
                act.accept("COLUMN")
                old = act.ident()
                if old is not None and act.accept("TO"):
                    _rename_column(table, old, act.ident() or old)
        elif act.accept("MODIFY"):
            act.accept("COLUMN")
            if not act.done():
                parse_column(act.t[act.i:], table, where)
        elif act.accept("CHANGE"):
            act.accept("COLUMN")
            old = act.ident()
            if old is not None and not act.done():
                table.columns.pop(old.casefold(), None)
                parse_column(act.t[act.i:], table, where)
        elif act.accept("ALTER"):
            act.accept("COLUMN")
            name = act.ident()
            column = table.columns.get((name or "").casefold())
            if column is None:
                continue
            if act.accept("TYPE") or act.accept("SET", "DATA", "TYPE"):
                stop = act.i
                while stop < len(act.t) and _kw(act.t[stop]) not in ("USING", "COLLATE"):
                    stop += 1
                column.type = _type_text(act.t[act.i:stop])
            elif act.accept("SET", "NOT", "NULL"):
                column.not_null = True
            elif act.accept("DROP", "NOT", "NULL"):
                column.not_null = False
        else:
            state.not_modeled["ALTER TABLE (other)"] = state.not_modeled.get("ALTER TABLE (other)", 0) + 1


def _rename_column(table: Table, old: str, new: str) -> None:
    column = table.columns.pop(old.casefold(), None)
    if column is None:
        return
    column.name = _clean(new)
    table.columns[column.name.casefold()] = column
    swap = lambda names: [column.name if n.casefold() == old.casefold() else n for n in names]
    table.primary_key = swap(table.primary_key)
    for fk in table.fks:
        fk.columns = swap(fk.columns)


# ---------------------------------------------------------------------------
# Prisma
# ---------------------------------------------------------------------------

_PRISMA_BLOCK = re.compile(r"^(model|enum|view|type|datasource|generator)\s+([^\W\d]\w*)\s*\{\s*$")
_PRISMA_FIELD = re.compile(
    r"^([^\W\d]\w*)\s+([^\W\d]\w*(?:\.[^\W\d]\w*)?)(\([^)]*\))?(\[\])?(\?)?(?:\s+(.*))?$"
)
_PRISMA_LIST = r"\[([^\]]*)\]"


def _strip_prisma_comment(line: str) -> str:
    in_string = escaped = False
    for index, char in enumerate(line):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif line.startswith("//", index):
            return line[:index]
    return line


def _attribute_args(text: str, name: str) -> str | None:
    """Return the balanced argument text of `name(...)` in an attribute string, else None."""
    match = re.search(re.escape(name) + r"\s*\(", text)
    if match is None:
        return None
    depth, start = 0, match.end() - 1
    in_string = False
    for index in range(start, len(text)):
        char = text[index]
        if char == '"' and text[index - 1] != "\\":
            in_string = not in_string
        elif not in_string and char == "(":
            depth += 1
        elif not in_string and char == ")":
            depth -= 1
            if depth == 0:
                return text[start + 1:index]
    return None


def _prisma_names(args: str, key: str | None = None) -> list[str]:
    if key is not None:
        match = re.search(rf"\b{key}\s*:\s*{_PRISMA_LIST}", args)
    else:
        match = re.match(rf"\s*{_PRISMA_LIST}", args)
    if match is None:
        return []
    return [_clean(name.split("(")[0].strip(), 80) for name in match.group(1).split(",") if name.strip()]


def _prisma_string(args: str, key: str | None = None) -> str:
    pattern = rf"\b{key}\s*:\s*\"([^\"]*)\"" if key else r"^\s*\"([^\"]*)\""
    match = re.search(pattern, args)
    return _clean(match.group(1), 80) if match else ""


@dataclass
class PrismaBlock:
    kind: str
    name: str
    line: int
    rel: str
    lines: list[tuple[int, str]] = field(default_factory=list)


def scan_prisma(text: str, rel: str) -> list[PrismaBlock]:
    blocks: list[PrismaBlock] = []
    current: PrismaBlock | None = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = _strip_prisma_comment(raw).strip()
        if not line:
            continue
        if current is None:
            match = _PRISMA_BLOCK.match(line)
            if match:
                current = PrismaBlock(match.group(1), _clean(match.group(2), 80), number, rel)
            elif line != "}":
                _fail(f"{rel}:{number}: expected a model, enum, view, type, datasource, or generator block")
            continue
        if line == "}":
            blocks.append(current)
            current = None
        elif line.endswith("{") and _PRISMA_BLOCK.match(line):
            _fail(f"{rel}:{number}: block opened before '{current.name}' was closed")
        else:
            current.lines.append((number, line))
    if current is not None:
        _fail(f"{rel}:{current.line}: block '{current.name}' is never closed")
    return blocks


def build_prisma_tables(files: list[SourceFile], registry: Registry) -> dict[str, Any]:
    blocks = [block for sf in files for block in scan_prisma(sf.text, sf.rel)]
    enums = [b.name for b in blocks if b.kind == "enum"]
    models = {b.name: b for b in blocks if b.kind in ("model", "view", "type")}
    withheld = sum(1 for b in blocks if b.kind == "datasource" for _, ln in b.lines if ln.startswith("url"))
    relation_fields: list[tuple[Table, str, str, bool, str]] = []
    pending: list[tuple[Table, PrismaBlock]] = []
    for block in models.values():
        table = Table(parts=[block.name], kind=block.kind, source=f"{block.rel}:{block.line}")
        if block.kind != "model":
            table.extra["kind"] = "view" if block.kind == "view" else "composite type"
        registry.define(table)
        pending.append((table, block))
    for table, block in pending:
        for number, line in block.lines:
            where = f"{block.rel}:{number}"
            if line.startswith("@@"):
                for key in ("id", "unique"):
                    args = _attribute_args(line, f"@@{key}")
                    if args is not None and line.startswith(f"@@{key}"):
                        names = _prisma_names(args, "fields") or _prisma_names(args)
                        if key == "id":
                            table.primary_key = names
                        else:
                            table.uniques.append(tuple(n.casefold() for n in names))
                map_args = _attribute_args(line, "@@map")
                if map_args is not None and line.startswith("@@map"):
                    table.extra["table"] = _prisma_string(map_args) or _prisma_string(map_args, "name")
                schema_args = _attribute_args(line, "@@schema")
                if schema_args is not None and line.startswith("@@schema"):
                    table.schema = _prisma_string(schema_args)
                continue
            match = _PRISMA_FIELD.match(line)
            if match is None:
                _fail(f"{where}: cannot read this field line")
            name, type_name, _args, is_list, optional, attributes = match.groups()
            attributes = attributes or ""
            if type_name in models and models[type_name].kind != "type":
                relation = _attribute_args(attributes, "@relation") or ""
                relation_fields.append((table, _clean(name, 80), type_name, bool(is_list), relation))
                continue
            column = Column(
                name=_clean(name, 80),
                type=_clean(type_name + ("[]" if is_list else ""), MAX_TYPE),
                pk="@id" in re.findall(r"@\w+", attributes),
                unique="@unique" in re.findall(r"@\w+", attributes),
                not_null=not optional,
            )
            table.add_column(column)
            if column.pk:
                table.primary_key = [column.name]
    for column_table, _ in pending:
        for column in column_table.primary_key:
            if column.casefold() in column_table.columns:
                column_table.columns[column.casefold()].pk = True
    implicit_done: set[tuple[str, str, str]] = set()
    for table, field_name, target_name, is_list, relation in relation_fields:
        target = registry.find([target_name])
        if target is None:
            continue
        columns = _prisma_names(relation, "fields")
        if columns:
            fk = ForeignKey(
                columns=columns,
                target=target,
                target_columns=_prisma_names(relation, "references"),
                name=_prisma_string(relation) or _prisma_string(relation, "name"),
            )
            on_delete = re.search(r"\bonDelete\s*:\s*(Cascade|Restrict|NoAction|SetNull|SetDefault)\b", relation)
            if on_delete:
                fk.on_delete = re.sub(r"(?<!^)([A-Z])", r" \1", on_delete.group(1)).lower()
            table.fks.append(fk)
            continue
        if not is_list:
            continue
        relation_name = _prisma_string(relation) or _prisma_string(relation, "name")
        back = [
            entry for entry in relation_fields
            if entry[0] is target and entry[2] == table.parts[-1] and entry[3]
            and not _prisma_names(entry[4], "fields")
            and (_prisma_string(entry[4]) or _prisma_string(entry[4], "name")) == relation_name
            and entry[1] != field_name
        ]
        if back or (target is table and relation_name):
            pair = tuple(sorted((table.parts[-1], target.parts[-1])))
            key = (pair[0], pair[1], relation_name)
            if key not in implicit_done:
                implicit_done.add(key)
                table.fks.append(ForeignKey(columns=[], target=target, many_to_many=True, name=relation_name))
    return {"enums": enums, "withheld": withheld, "files": [sf.rel for sf in files]}


# ---------------------------------------------------------------------------
# Schema diagram (SQL and Prisma)
# ---------------------------------------------------------------------------

_ID_SUFFIX = re.compile(r"^(.+?)(?:_id|Id|ID)$")


def _plural_candidates(stem: str) -> list[str]:
    stem = stem.casefold().rstrip("_")
    names = [stem, stem + "s", stem + "es"]
    if stem.endswith("y"):
        names.append(stem[:-1] + "ies")
    return names


def build_schema_diagram(kind: str, registry: Registry, infer: bool) -> Diagram:
    diagram = Diagram(index=0, kind=kind, direction="LR")
    tables = list(registry.tables.values())
    for table in tables:
        for fk in table.fks:
            if isinstance(fk.target, list):
                fk.target = registry.get_or_stub(fk.target, table.source)
    tables = list(registry.tables.values())
    schemas = sorted({t.schema for t in tables}, key=str.casefold)
    zoned = len(schemas) > 1
    if zoned:
        for schema in schemas:
            label = schema or "(default schema)"
            diagram.add_node(f"schema:{schema}", label, shape="zone", container=True,
                             data={"role": "schema"})
    ids: dict[int, str] = {}
    seen_ids: set[str] = set()
    for table in tables:
        node_id = _key(table.parts) if table.kind == "table" else table.parts[-1]
        if node_id in seen_ids:
            node_id = f"{node_id}#{len(seen_ids)}"
        seen_ids.add(node_id)
        ids[id(table)] = node_id
    typed = 0
    for table in tables:
        fk_columns = {c.casefold() for fk in table.fks for c in fk.columns}
        node_data: dict[str, Any] = {"columns": len(table.columns)}
        if not table.defined:
            node_data["evidence"] = "inferred"
            node_data["defined"] = False
        if table.source:
            node_data["source"] = table.source
        if table.schema:
            node_data["schema"] = table.schema
        node_data.update(table.extra)
        node = diagram.add_node(
            ids[id(table)],
            table.display if table.kind == "table" else table.parts[-1],
            shape="table" if table.kind in ("table", "model") else "table-view",
            parent=f"schema:{table.schema}" if zoned else None,
            data=node_data,
        )
        for column in table.columns.values():
            typed += bool(column.type)
            markers = [m for m, on in (("PK", column.pk), ("FK", column.name.casefold() in fk_columns),
                                       ("UK", column.unique and not column.pk)) if on]
            text = " ".join(x for x in (column.name, column.type, " ".join(markers)) if x)
            if not column.not_null and not column.pk and column.type:
                text += " (nullable)"
            node.fields.append(_clean(text))
    self_refs: dict[str, list[str]] = {}
    for table in tables:
        source_id = ids[id(table)]
        for fk in table.fks:
            target_id = ids.get(id(fk.target))
            if target_id is None:
                continue
            if fk.many_to_many:
                label = "many-to-many" + (f" ({fk.name})" if fk.name else "")
                if target_id == source_id:
                    self_refs.setdefault(source_id, []).append(label)
                diagram.link(source_id, target_id, label, "verified", "cardinality",
                             {"cardinality": "many-to-many", "optional": True})
                continue
            columns = [c.casefold() for c in fk.columns]
            one_to_one = (sorted(columns) == sorted(c.casefold() for c in table.primary_key)) or any(
                sorted(columns) == sorted(u) for u in table.uniques
            ) or (len(columns) == 1 and columns[0] in table.columns and table.columns[columns[0]].unique)
            optional = any(c in table.columns and not table.columns[c].not_null for c in columns)
            target_columns = fk.target_columns or fk.target.primary_key or ["(key)"]
            label = f"{', '.join(fk.columns)} → {', '.join(target_columns)}"
            if target_id == source_id:
                self_refs.setdefault(source_id, []).append(label)
                continue
            data = {"cardinality": "one-to-one" if one_to_one else "many-to-one", "optional": optional}
            if fk.on_delete:
                data["on_delete"] = fk.on_delete
            diagram.link(source_id, target_id, label, "verified", "cardinality", data)
    inferred = 0
    if infer:
        by_name: dict[str, Table] = {}
        for table in tables:
            by_name.setdefault(table.parts[-1].casefold(), table)
        for table in tables:
            declared = {c.casefold() for fk in table.fks for c in fk.columns}
            for column in table.columns.values():
                if column.name.casefold() in declared or column.name.casefold() == "id":
                    continue
                if column.pk and len(table.primary_key) == 1:
                    continue
                match = _ID_SUFFIX.match(column.name)
                if match is None:
                    continue
                target = next((by_name[n] for n in _plural_candidates(match.group(1)) if n in by_name), None)
                if target is None or target is table:
                    continue
                before = len(diagram.edges)
                diagram.link(ids[id(table)], ids[id(target)], f"{column.name} (by name)", "inferred",
                             "cardinality", {"cardinality": "many-to-one", "optional": not column.not_null})
                inferred += len(diagram.edges) - before
    for node_id, labels in self_refs.items():
        diagram.node_map[node_id].data["self_reference"] = "; ".join(labels)[:MAX_LABEL]
    total_columns = sum(len(t.columns) for t in tables)
    diagram.meta["typed_columns"] = f"{typed}/{total_columns}"
    diagram.meta["column_types"] = "present" if total_columns and typed * 2 >= total_columns else "absent"
    if inferred:
        diagram.notes.append(f"{inferred} relationship(s) inferred from <name>_id column names, not declared keys")
    stubs = [t.display for t in tables if not t.defined]
    if stubs:
        diagram.notes.append(f"{len(stubs)} referenced table(s) not defined in these files: " + ", ".join(stubs[:6]))
    return diagram


def build_sql(files: list[SourceFile]) -> Diagram:
    state = SqlState()
    for sf in sorted(files, key=lambda f: f.rel):
        apply_sql(state, sf.text, sf.rel)
    if not state.registry.tables:
        _fail("no CREATE TABLE statements found")
    diagram = build_schema_diagram("sql", state.registry, infer=True)
    diagram.meta["files"] = state.files
    diagram.meta["dialect"] = "mysql" if state.dialects == {"mysql"} else (
        "mixed" if len(state.dialects) > 1 else "postgresql/sqlite/standard")
    if state.enums:
        diagram.meta["enum types"] = state.enums[:20]
    if state.not_modeled:
        top = sorted(state.not_modeled.items(), key=lambda item: (-item[1], item[0]))[:8]
        diagram.meta["not modeled"] = {key: value for key, value in top}
    diagram.discarded["data_statements_skipped"] = state.data_statements
    diagram.discarded["statements_not_modeled"] = sum(state.not_modeled.values())
    if state.partitions:
        diagram.notes.append(f"{state.partitions} partition table(s) folded into their parent")
    if state.data_statements:
        diagram.notes.append(f"{state.data_statements} data statement(s) (INSERT/COPY/...) skipped unread")
    return diagram


def build_prisma(files: list[SourceFile]) -> Diagram:
    registry = Registry()
    info = build_prisma_tables(files, registry)
    if not registry.tables:
        _fail("no Prisma models found")
    diagram = build_schema_diagram("prisma", registry, infer=False)
    diagram.meta["files"] = info["files"]
    if info["enums"]:
        diagram.meta["enums"] = info["enums"][:20]
    diagram.discarded["values_withheld"] = info["withheld"]
    if info["withheld"]:
        diagram.notes.append("datasource url withheld (never read out)")
    return diagram


# ---------------------------------------------------------------------------
# dbt lineage
# ---------------------------------------------------------------------------

_DBT_MODEL = re.compile(r"\{\{-?\s*(?:ref|source)\s*\(")
_DBT_REF = re.compile(
    r"""\bref\s*\(\s*(['"])([^'"\n]{1,200})\1\s*(?:,\s*(['"])([^'"\n]{1,200})\3\s*)?"""
    r"""(?:,\s*v(?:ersion)?\s*=\s*[^)\n]{0,40})?\)"""
)
_DBT_SOURCE = re.compile(r"""\bsource\s*\(\s*(['"])([^'"\n]{1,200})\1\s*,\s*(['"])([^'"\n]{1,200})\3\s*\)""")
_DBT_SNAPSHOT = re.compile(r"\{%-?\s*snapshot\s+([^\W\d]\w*)\s*-?%\}")
_JINJA_COMMENT = re.compile(r"\{#.*?#\}", re.S)
_SQL_LINE_COMMENT = re.compile(r"--[^\n]*")
_DDL = re.compile(r"\b(?:CREATE|ALTER)\s+(?:[A-Za-z]+\s+){0,3}TABLE\b", re.I)


def _is_manifest(text: str) -> bool:
    return '"dbt_schema_version"' in text[:8192]


def _layers(groups: list[str]) -> list[str]:
    firsts = {g.split("/")[0].casefold() for g in groups if g}
    for layer_set in LAYER_SETS:
        present = [name for name in layer_set if name in firsts]
        if len(present) >= 2:
            return present
    return []


def _add_groups(diagram: Diagram, groups: list[str]) -> None:
    for group in dict.fromkeys(g for g in groups if g):
        diagram.add_node(f"group:{group}", group, shape="zone", container=True, data={"role": "group"})


def build_dbt_manifest(sf: SourceFile) -> Diagram:
    try:
        manifest = json.loads(sf.text)
    except ValueError as error:
        _fail(f"{sf.rel}: not valid JSON ({error.msg} at line {error.lineno})")
    if not isinstance(manifest, dict):
        _fail(f"{sf.rel}: manifest is not a JSON object")
    project = _clean(_d(manifest.get("metadata")).get("project_name"), 80)
    entries: dict[str, dict[str, Any]] = {}
    tests = other = 0
    for uid, node in _d(manifest.get("nodes")).items():
        node = _d(node)
        resource = node.get("resource_type")
        if resource in ("test", "unit_test"):
            tests += 1
            continue
        if resource not in ("model", "seed", "snapshot"):
            other += 1
            continue
        fqn = [_clean(x, 60) for x in _l(node.get("fqn")) if isinstance(x, str)]
        package = _clean(node.get("package_name"), 60)
        if package and project and package != project:
            group = f"package {package}"
        else:
            group = "/".join(fqn[1:-1]) if len(fqn) > 2 else ""
        config = _d(node.get("config"))
        data = {"resource": resource}
        materialized = _clean(config.get("materialized"), 30)
        if materialized and resource == "model":
            data["materialized"] = materialized
        entries[_clean(uid, 200)] = {
            "label": _clean(node.get("name"), 80) or _clean(uid, 80),
            "group": group, "data": data, "shape": "cylinder" if resource == "seed" else "rect",
            "deps": _l(_d(node.get("depends_on")).get("nodes")),
        }
    for uid, source in _d(manifest.get("sources")).items():
        source = _d(source)
        source_name = _clean(source.get("source_name"), 60)
        entries[_clean(uid, 200)] = {
            "label": f"{source_name}.{_clean(source.get('name'), 60)}",
            "group": f"source {source_name}", "data": {"resource": "source"}, "shape": "cylinder", "deps": [],
        }
    for uid, exposure in _d(manifest.get("exposures")).items():
        exposure = _d(exposure)
        data = {"resource": "exposure"}
        kind = _clean(exposure.get("type"), 30)
        if kind:
            data["exposure_type"] = kind
        entries[_clean(uid, 200)] = {
            "label": _clean(exposure.get("name"), 80) or _clean(uid, 80), "group": "exposures",
            "data": data, "shape": "terminal", "deps": _l(_d(exposure.get("depends_on")).get("nodes")),
        }
    if not entries:
        _fail(f"{sf.rel}: manifest has no models, seeds, snapshots, sources, or exposures")
    diagram = Diagram(index=0, kind="dbt", direction="LR")
    groups = [entry["group"] for entry in entries.values()]
    _add_groups(diagram, groups)
    for uid, entry in entries.items():
        diagram.add_node(uid, entry["label"], entry["shape"],
                         parent=f"group:{entry['group']}" if entry["group"] else None, data=entry["data"])
    for uid, entry in entries.items():
        for dep in entry["deps"]:
            if isinstance(dep, str) and dep in entries:
                diagram.link(dep, uid)
    diagram.meta["files"] = [sf.rel]
    diagram.meta["lineage from"] = "manifest.json"
    if project:
        diagram.meta["project"] = project
    layers = _layers([g for g in groups if not g.startswith(("source ", "package ", "exposures"))])
    if layers:
        diagram.meta["layers"] = layers
    if tests:
        diagram.notes.append(f"{tests} test(s) not drawn")
    if other:
        diagram.notes.append(f"{other} analysis/operation node(s) not drawn")
    return diagram


def build_dbt_models(files: list[SourceFile]) -> Diagram:
    diagram = Diagram(index=0, kind="dbt", direction="LR")
    models: list[tuple[str, str, str, str, list[tuple[str, str]]]] = []
    for sf in sorted(files, key=lambda f: f.rel):
        text = _SQL_LINE_COMMENT.sub(" ", _JINJA_COMMENT.sub(" ", sf.text))
        parts = sf.rel.split("/")
        folder = parts[parts.index("models") + 1:-1] if "models" in parts[:-1] else parts[:-1]
        snapshot = _DBT_SNAPSHOT.search(text)
        name = _clean(snapshot.group(1) if snapshot else Path(parts[-1]).stem, 80)
        resource = "snapshot" if snapshot else "model"
        deps: list[tuple[str, str]] = []
        for match in _DBT_REF.finditer(text):
            deps.append(("model", _clean(match.group(4) or match.group(2), 80)))
        for match in _DBT_SOURCE.finditer(text):
            deps.append(("source", f"{_clean(match.group(2), 60)}.{_clean(match.group(4), 60)}"))
        models.append((name, resource, "/".join(_clean(p, 40) for p in folder), sf.rel, deps))
    defined = {name for name, *_ in models}
    groups = [group for _, _, group, _, _ in models]
    sources = sorted({dep for *_, deps in models for kind, dep in deps if kind == "source"})
    groups += [f"source {s.split('.')[0]}" for s in sources]
    _add_groups(diagram, groups)
    for source in sources:
        diagram.add_node(f"source.{source}", source, "cylinder", parent=f"group:source {source.split('.')[0]}",
                         data={"resource": "source"})
    for name, resource, group, rel, _ in models:
        diagram.add_node(f"model.{name}", name, parent=f"group:{group}" if group else None,
                         data={"resource": resource, "source": rel})
    undefined = 0
    for name, _, _, _, deps in models:
        for kind, dep in deps:
            if kind == "model" and dep not in defined:
                if f"model.{dep}" not in diagram.node_map:
                    undefined += 1
                diagram.add_node(f"model.{dep}", dep, data={"resource": "unknown", "evidence": "inferred",
                                                            "defined": False})
            diagram.link(f"{kind}.{dep}", f"model.{name}")
    diagram.meta["files"] = [sf.rel for sf in files]
    diagram.meta["lineage from"] = "model files (ref/source calls; Jinja not rendered)"
    layers = _layers([g for g in groups if not g.startswith("source ")])
    if layers:
        diagram.meta["layers"] = layers
    if undefined:
        diagram.notes.append(f"{undefined} ref() target(s) not in these files (seeds, package or disabled models)")
    diagram.notes.append("no manifest.json: lineage read from ref()/source() text; dynamic refs are missed")
    return diagram


def build_dbt(files: list[SourceFile]) -> Diagram:
    manifests = [f for f in files if f.rel.rsplit("/", 1)[-1].lower().endswith(".json")]
    if manifests:
        diagram = build_dbt_manifest(manifests[0])
        skipped = len(files) - 1
        if skipped:
            diagram.notes.append(f"{skipped} other dbt file(s) ignored in favour of {manifests[0].rel}")
        return diagram
    return build_dbt_models(files)


BUILDERS = {"sql": build_sql, "prisma": build_prisma, "dbt": build_dbt}


# ---------------------------------------------------------------------------
# Input: classification and bounded directory walk
# ---------------------------------------------------------------------------


def _read_bounded(path: Path, label: str, limit: int) -> str:
    try:
        with path.open("rb") as source:
            data = source.read(limit + 1)
    except OSError as error:
        _fail(f"{label}: {error.strerror or error}")
    if len(data) > limit:
        _fail(f"{label}: file exceeds the {limit // (1024 * 1024)} MiB limit")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        _fail(f"{label}: source is not valid UTF-8 text")


def _kind_of(rel: str, text: str) -> str | None:
    name = rel.rsplit("/", 1)[-1].lower()
    if name.endswith(".prisma"):
        return "prisma"
    if name.endswith(".json"):
        return "dbt" if _is_manifest(text) else None
    if name.endswith(".sql"):
        if _DBT_MODEL.search(text) or _DBT_SNAPSHOT.search(text):
            folders = {p.casefold() for p in rel.split("/")[:-1]}
            return None if folders & DBT_NON_MODEL_DIRS else "dbt"
        if "{{" in text or "{%" in text:
            return None
        return "sql" if _DDL.search(text) else None
    return None


def _limit_for(name: str) -> int:
    return MAX_MANIFEST_BYTES if name.lower().endswith(".json") else MAX_FILE_BYTES


@dataclass
class Scan:
    files: list[SourceFile] = field(default_factory=list)
    skipped_secret: int = 0
    skipped_oversize: int = 0
    skipped_unrecognized: int = 0
    skipped_unreadable: int = 0
    truncated: bool = False

    def notes(self) -> list[str]:
        notes: list[str] = []
        if self.skipped_secret:
            notes.append(f"{self.skipped_secret} secret-bearing file(s) were not opened")
        if self.skipped_oversize:
            notes.append(f"{self.skipped_oversize} oversized file(s) were skipped")
        if self.skipped_unreadable:
            notes.append(f"{self.skipped_unreadable} file(s) were not valid UTF-8 and were skipped")
        if self.skipped_unrecognized:
            notes.append(f"{self.skipped_unrecognized} .sql/.json file(s) held no schema or lineage")
        if self.truncated:
            notes.append("directory walk stopped at its file or size cap")
        return notes


def collect(path: Path, source: str) -> Scan:
    forced = None if source == "auto" else source
    scan = Scan()
    if path.is_file():
        if SECRET_FILE.search(path.name):
            _fail(f"{path.name}: refusing to read a secret-bearing file")
        if not path.name.lower().endswith((".sql", ".prisma", ".json")):
            _fail(f"{path.name}: unsupported file type (supported: {SUPPORTED})")
        text = _read_bounded(path, path.name, _limit_for(path.name))
        kind = _kind_of(path.name, text)
        if forced == "sql" and path.name.lower().endswith(".sql"):
            kind = "sql"
        if kind is None:
            _fail(f"{path.name}: no tables, models, or dbt lineage found (supported: {SUPPORTED})")
        if forced and kind != forced:
            _fail(f"{path.name}: this is a {kind} source, not {forced}")
        scan.files.append(SourceFile(path.name, kind, text))
        return scan
    if not path.is_dir():
        _fail(f"{path}: no such file or directory")
    visited = total = 0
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
            if SECRET_FILE.search(entry.name):
                scan.skipped_secret += 1
                continue
            lower = entry.name.lower()
            rel = Path(entry.path).relative_to(path).as_posix()
            in_target = "target" in rel.split("/")[:-1]
            if lower == "manifest.json":
                pass
            elif in_target or not lower.endswith((".sql", ".prisma")):
                continue
            try:
                size = entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
            if size > _limit_for(lower):
                scan.skipped_oversize += 1
                continue
            total += size
            if total > MAX_TOTAL_BYTES:
                scan.truncated = True
                break
            try:
                text = _read_bounded(Path(entry.path), rel, _limit_for(lower))
            except ExtractError:
                scan.skipped_unreadable += 1
                continue
            kind = _kind_of(rel, text)
            if kind is None:
                if lower.endswith(".sql") or lower == "manifest.json":
                    scan.skipped_unrecognized += 1
                continue
            if forced and kind != forced:
                continue
            scan.files.append(SourceFile(rel, kind, text))
        pending.extend(subdirs)
    return scan


def _finalize_degrees(diagram: Diagram) -> None:
    nodes = diagram.node_map
    for edge in diagram.edges:
        nodes[edge.source].out_degree += 1
        nodes[edge.target].in_degree += 1


def build_diagrams(scan: Scan, source: str, direct: bool) -> list[Diagram]:
    diagrams: list[Diagram] = []
    for kind in SOURCES:
        files = [f for f in scan.files if f.kind == kind]
        if not files:
            continue
        try:
            diagram = BUILDERS[kind](files)
        except ExtractError as error:
            if direct:
                raise
            scan_note = f"{kind}: skipped ({error})"
            diagram = None
            for other in diagrams:
                other.notes.append(scan_note)
            continue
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
        label = "schema or lineage" if source == "auto" else source
        _fail(f"no {label} files found (supported: {SUPPORTED}){suffix}")
    return diagrams


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------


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
    seen: dict[str, int] = {}
    for node in diagram.nodes:
        seen[node.label] = seen.get(node.label, 0) + 1
    return {n.id: (n.label if seen[n.label] == 1 else n.id) for n in diagram.nodes}


def _type_candidates(diagram: Diagram, drawable: int) -> list[str]:
    if diagram.kind in ("sql", "prisma"):
        return ["db-schema", "er"] if diagram.meta.get("column_types") == "present" else ["er", "db-schema"]
    if diagram.meta.get("layers"):
        return ["data-flow", "medallion", "dependency"]
    if drawable > BUDGETS["data-flow"][0]:
        return ["dependency", "data-flow"]
    return ["data-flow", "dependency"]


def analyze(diagram: Diagram) -> dict[str, Any]:
    containers = [n for n in diagram.nodes if n.container or n.children]
    leaves = [n for n in diagram.nodes if not (n.container or n.children)]
    shapes: dict[str, int] = {}
    for node in diagram.nodes:
        shapes[node.shape] = shapes.get(node.shape, 0) + 1
    display = _display_names(diagram)
    hubs = [
        {"id": n.id, "label": display[n.id], "degree": n.in_degree + n.out_degree}
        for n in sorted(leaves, key=lambda x: (x.in_degree + x.out_degree, x.id), reverse=True)[:5]
        if n.in_degree + n.out_degree > 0
    ]
    entry_points = [display[n.id] for n in leaves if n.out_degree and not n.in_degree]
    terminals = [display[n.id] for n in leaves if n.in_degree and not n.out_degree]
    orphans = [display[n.id] for n in leaves if not n.in_degree and not n.out_degree]
    drawable = len(leaves)
    candidates = _type_candidates(diagram, drawable)
    max_nodes, max_edges = BUDGETS[candidates[0]]
    wide = [
        {"label": display[n.id], "columns": len(n.fields)}
        for n in leaves
        if candidates[0] == "db-schema" and len(n.fields) > DB_SCHEMA_MAX_COLUMNS
    ]
    collapsible = [
        {
            "id": n.id,
            "label": display[n.id],
            "children": len(n.children),
            "child_labels": [display[c] for c in n.children if c in diagram.node_map][:8],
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
        "budget": {"type": candidates[0], "max_nodes": max_nodes, "max_edges": max_edges},
        "wide_tables": wide[:8],
        "over_node_budget": drawable > max_nodes,
        "over_edge_budget": len(diagram.edges) > max_edges,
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
    output = [f"# Schema IR — {_escape_markdown(path.name or str(path))}", ""]
    output.append(
        f"{len(diagrams)} diagram(s): "
        + ", ".join(f"[{d.index}] {d.kind} ({len(d.nodes)}n/{len(d.edges)}e)" for d in diagrams)
    )
    for diagram in selected:
        info = analyze(diagram)
        ev = info["evidence"]
        budget = info["budget"]
        output.extend(
            [
                "",
                f"## Diagram {diagram.index} — {diagram.kind}",
                "",
                "- source layout: none (schemas and lineage are layout-free)",
                f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
                f"{info['containers']} containers, depth {info['max_depth']}",
                f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled, "
                f"{info['edges_dangling']} dangling), cycle: {info['has_cycle']}",
                f"- evidence: nodes {ev['nodes']['verified']} verified / {ev['nodes']['inferred']} inferred; "
                f"edges {ev['edges']['verified']} verified / {ev['edges']['inferred']} inferred",
                f"- shapes: {info['shapes']}",
                f"- type candidates: {', '.join(info['type_candidates'])}",
                f"- budget ({budget['type']}): nodes {'OVER' if info['over_node_budget'] else 'ok'} "
                f"(max {budget['max_nodes']}), edges {'OVER' if info['over_edge_budget'] else 'ok'} "
                f"(max {budget['max_edges']})",
                f"- withheld: {diagram.discarded['values_withheld']} value(s) never read out, "
                f"{diagram.discarded['data_statements_skipped']} data statement(s) skipped, "
                f"{diagram.discarded['statements_not_modeled']} statement(s) not modeled",
            ]
        )
        if info["wide_tables"]:
            output.append(
                f"- wide tables (over {DB_SCHEMA_MAX_COLUMNS} columns; show key columns + overflow row): "
                + ", ".join(f"{_escape_markdown(w['label'])}({w['columns']})" for w in info["wide_tables"])
            )
        for key, value in diagram.meta.items():
            output.append(f"- {key}: {_escape_markdown(_format_value(value))}")
        if diagram.notes:
            output.append(f"- notes: {'; '.join(_escape_markdown(n) for n in diagram.notes[:8])}")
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
        with_columns = [n for n in diagram.nodes if n.fields]
        if with_columns:
            output.extend(["", "### Columns", ""])
            for node in with_columns[:max_rows]:
                shown = ", ".join(_escape_markdown(f) for f in node.fields[:COLUMNS_SHOWN])
                more = len(node.fields) - COLUMNS_SHOWN
                output.append(
                    f"- {_escape_markdown(node.label)}: {shown}" + (f" … +{more} more" if more > 0 else "")
                )
        output.extend(
            ["", "### Edges", "", "| source | target | label | style | cardinality | evidence |",
             "|---|---|---|---|---|---|"]
        )
        names = _display_names(diagram)
        for edge in diagram.edges[:max_rows]:
            cardinality = edge.data.get("cardinality", "-")
            if edge.data.get("optional"):
                cardinality += " (optional)"
            output.append(
                f"| {_escape_table(names.get(edge.source, edge.source))} | "
                f"{_escape_table(names.get(edge.target, edge.target))} | "
                f"{_escape_table(edge.label) or '-'} | {edge.style} {edge.arrowhead} | "
                f"{_escape_table(cardinality)} | {edge.data.get('evidence', 'verified')} |"
            )
        if len(diagram.edges) > max_rows:
            output.append(f"| … | +{len(diagram.edges) - max_rows} more (use --json) | | | | |")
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
    if selector.isdecimal():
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
        print(f"schema_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    except RecursionError:
        print("schema_extract: input nesting too deep", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path", help="a schema file, a dbt manifest, or a directory to walk")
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
    diagrams = build_diagrams(scan, args.source, path.is_file())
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
