#!/usr/bin/env python3
"""Export an Inkline diagram to editable Mermaid source.

    python export_mermaid.py diagram.html                # Mermaid to stdout
    python export_mermaid.py diagram.html --out d.mmd    # write a file
    python export_mermaid.py diagram.html --markdown     # fenced block for a README

Node-and-connector diagrams (architecture, flowchart, dependency, state, ER,
deployment, data flow ...) become a ``flowchart`` with subgraphs for zones;
diagrams with lifelines become a ``sequenceDiagram`` with alt / loop / opt
fragments and notes. Structure is read back from the drawing by
``svg_model.py``; positions, colors and the Inkline skin do not survive the
trip, because Mermaid lays out its own graph. What is dropped is listed on
stderr.

Labels are untrusted text: every one is escaped with Mermaid's entity codes so
quotes, brackets, pipes, ``%%`` and HTML cannot change the source's structure.
Exit 2 with a one-line message when the input is not a node-and-connector
diagram (charts, timelines, maps) or cannot be read.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svg_model import Box, Model, ModelError, load_model  # noqa: E402

# Mermaid's own entity syntax (`#name;` / `#code;`), which it decodes before
# rendering. Inside a double-quoted label these are the only characters that
# can end the string or turn into markup; a literal `#word;` would be read as
# an entity, so its `#` is encoded too.
ENTITY = {"&": "#amp;", '"': "#quot;", "<": "#lt;", ">": "#gt;"}
# Sequence participants, messages and notes are unquoted and run to the end of
# the statement, so the statement separator goes as well.
BARE_ENTITY = {**ENTITY, ";": "#59;"}
CODE_RE = re.compile(r"#(?=\w+;)")


def _escape(text: str, table: dict[str, str]) -> str:
    out = []
    for ch in CODE_RE.sub("\x00", text.replace("\r\n", "\n").replace("\r", "\n")):
        if ch == "\x00":
            out.append("#35;")
        elif ch == "\n":
            out.append("<br>")
        elif ch in table:
            out.append(table[ch])
        elif ord(ch) < 32 or ch in "\u2028\u2029\x7f":
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def quoted(text: str) -> str:
    return '"' + _escape(text, ENTITY) + '"'


def bare(text: str) -> str:
    # `%%` opens a comment only at the start of a statement; a leading space keeps it inert.
    return _escape(text, BARE_ENTITY).strip() or "#32;"


SHAPES = {
    "rect": ("[", "]"),
    "stadium": ("([", "])"),
    "rhombus": ("{", "}"),
    "circle": ("((", "))"),
    "start": ("((", "))"),
    "end": ("(((", ")))"),
}


LINKS = {
    ("forward", False): "-->", ("forward", True): "-.->",
    ("both", False): "<-->", ("both", True): "<-.->",
    ("undirected", False): "---", ("undirected", True): "-.-",
}
LABELED_LINKS = {
    ("forward", False): ("--", "-->"), ("forward", True): ("-.", ".->"),
    ("both", False): ("<--", "-->"), ("both", True): ("<-.", ".->"),
    ("undirected", False): ("--", "---"), ("undirected", True): ("-.", ".-"),
}


def _node(box: Box) -> str:
    opening, closing = SHAPES.get(box.shape, ("[", "]"))
    label = box.text or " "
    return f"{box.id}{opening}{quoted(label)}{closing}"


def _direction(model: Model) -> str:
    """LR when most connectors run sideways, else TB (Mermaid's default)."""
    sideways = upright = 0
    for edge in model.edges:
        dx = abs(edge.target.cx - edge.source.cx)
        dy = abs((edge.target.y + edge.target.h / 2) - (edge.source.y + edge.source.h / 2))
        sideways += dx > dy
        upright += dy >= dx
    return "LR" if sideways > upright else "TB"


def _class_defs(model: Model, boxes: list[Box]) -> list[str]:
    lines: list[str] = []
    styles: dict[tuple[str, str, bool], list[str]] = {}
    for box in boxes:
        if box.fill or box.stroke:
            styles.setdefault((box.fill, box.stroke, box.dashed), []).append(box.id)
    for index, ((fill, stroke, dashed), ids) in enumerate(styles.items(), 1):
        parts = []
        if fill:
            parts.append(f"fill:{fill}")
        if stroke:
            parts.append(f"stroke:{stroke}")
        if dashed:
            parts.append("stroke-dasharray:4 3")
        lines.append(f"  classDef s{index} {','.join(parts)}")
        lines.append(f"  class {','.join(ids)} s{index}")
    return lines


def flowchart(model: Model) -> list[str]:
    lines = [f"flowchart {_direction(model)}"]
    children: dict[int, list[Box]] = {}
    containers = {id(b) for b in model.containers}
    exported = {id(b) for b in model.nodes} | containers
    for box in model.containers + model.nodes:
        parent = box.parent
        while parent is not None and id(parent) not in containers:
            parent = parent.parent
        children.setdefault(id(parent) if parent is not None else 0, []).append(box)

    def emit(key: int, depth: int) -> None:
        for box in children.get(key, []):
            pad = "  " * depth
            if id(box) in containers:
                lines.append(f"{pad}subgraph {box.id}[{quoted(box.label or ' ')}]")
                emit(id(box), depth + 1)
                lines.append(f"{pad}end")
            else:
                lines.append(f"{pad}{_node(box)}")

    emit(0, 1)
    for edge in model.edges:
        if id(edge.source) not in exported or id(edge.target) not in exported:
            continue
        kind = "undirected" if edge.undirected else "both" if edge.bidirectional else "forward"
        if edge.label:
            left, right = LABELED_LINKS[kind, edge.dashed]
            lines.append(f"  {edge.source.id} {left} {quoted(edge.label)} {right} {edge.target.id}")
        else:
            lines.append(f"  {edge.source.id} {LINKS[kind, edge.dashed]} {edge.target.id}")
    lines.extend(_class_defs(model, model.nodes))
    return lines


def sequence(model: Model) -> list[str]:
    lines = ["sequenceDiagram"]
    for box in model.participants:
        kind = "actor" if box.shape == "circle" else "participant"
        lines.append(f"  {kind} {box.id} as {bare(box.text or box.id)}")
    events: list[tuple[float, int, str]] = []
    for frame in model.frames:
        guard = f" {bare(frame.guard)}" if frame.guard else ""
        events.append((frame.y0, 0, f"{frame.operator}{guard}"))
        for y, text in frame.elses:
            keyword = "and" if frame.operator == "par" else "option" if frame.operator == "critical" else "else"
            events.append((y, 1, f"{keyword} {bare(text)}" if text else keyword))
        events.append((frame.y1, 3, "end"))
    for message in model.messages:
        arrow = "-->>" if message.dashed else "->>"
        text = bare(message.label) if message.label else ""
        events.append((message.y, 2, f"{message.source.id}{arrow}{message.target.id}: {text}".rstrip()))
    for note in model.notes:
        where = f"over {','.join(b.id for b in note.over[:2])}" if note.side == "over" else f"{note.side} of {note.over[0].id}"
        events.append((note.y, 2, f"Note {where}: {bare(note.text)}"))
    depth = 1
    for _, order, text in sorted(events, key=lambda e: (e[0], e[1])):
        if order == 3:
            depth = max(1, depth - 1)
        lines.append("  " * (depth - (1 if order == 1 else 0)) + text)
        if order == 0:
            depth += 1
    return lines


def to_mermaid(model: Model) -> str:
    if model.kind == "sequence":
        if not model.messages:
            raise ModelError("found lifelines but no messages between them")
        body = sequence(model)
    else:
        if not model.nodes:
            raise ModelError("no nodes found: this is not a node-and-connector diagram "
                             "(export charts, timelines and maps as svg or png)")
        body = flowchart(model)
    header = ["%% Exported by Inkline (export_mermaid.py). Layout and skin are Mermaid's own."]
    if model.title:
        title = re.sub(r"\s+", " ", model.title)
        header = ["---", f"title: {json.dumps(title)}", "---"] + header
    return "\n".join(header + body) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("input", type=Path, help="Inkline .html or .svg")
    parser.add_argument("--out", type=Path, help="write here instead of stdout")
    parser.add_argument("--markdown", action="store_true", help="wrap in a ```mermaid fence")
    parser.add_argument("--quiet", action="store_true", help="do not list what was dropped")
    args = parser.parse_args(argv)
    try:
        model = load_model(args.input)
        text = to_mermaid(model)
    except ModelError as error:
        print(f"export_mermaid: {error}", file=sys.stderr)
        return 2
    if args.markdown:
        text = "```mermaid\n" + text + "```\n"
    if args.out:
        try:
            args.out.write_text(text, encoding="utf-8", newline="\n")
        except OSError as error:
            print(f"export_mermaid: cannot write {args.out}: {error.strerror or error}", file=sys.stderr)
            return 2
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(text)
    if not args.quiet:
        for entry in model.ledger:
            print(f"export_mermaid: not exported: {entry}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
