#!/usr/bin/env python3
"""Generate alt text and a text equivalent for an Inkline diagram.

    python alt_text.py diagram.html                # alt, description, text equivalent
    python alt_text.py diagram.svg --json          # the same as JSON
    python alt_text.py diagram.html --markdown     # <details> block for a README

Three outputs, each for a different place:

  alt          one line (125 characters at most) for ``alt=""``: the SVG's
               <title>, plus the diagram type when the <desc> names one.
  description  the SVG's <desc>, for a caption or aria-describedby.
  long         a structured text equivalent: zones with their members, then
               connectors as "A -> B (label)" in reading order, or a sequence
               diagram as numbered messages. Capped at 40 lines with a "+N more"
               note. Read back from the drawing by ``svg_model.py``; unlabelled
               shapes, unlabelled self-loops and repeats are left out, as are unlabelled
               plain lines in a plan, blueprint, map or section. Charts and other
               drawings without named nodes and connectors get no ``long``
               (their <desc> is the equivalent).

Everything read from the file is untrusted text: nothing is rendered or run,
control characters become spaces, and --markdown escapes every label so
brackets, backticks and HTML cannot change the block's structure.
Exit 2 with a one-line message when the input cannot be read.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svg_model import Model, ModelError, _load_svg, load_model  # noqa: E402

MAX_ALT = 125
MAX_LINES = 40
MAX_LABEL = 80
TYPE_RE = re.compile(r"^\s*(?:an?\s+|the\s+)?([A-Za-z][\w/&-]*(?:\s+[A-Za-z][\w/&-]*){0,2}?)\s+"
                     r"(diagram|chart|map|timeline|graph|plot|matrix|blueprint)\b", re.IGNORECASE)
KIND_WORDS = ("diagram", "chart", "map", "timeline", "graph", "plot", "matrix", "blueprint")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f  ]")
ARROWS = {"forward": "→", "both": "↔", "undirected": "—"}
# Plans, blueprints, maps and sections draw walls, lanes, guide lines and detail
# leaders as plain strokes; an unlabelled one there is layout, not a relationship.
LAYOUT_RE = re.compile(r"\b(plan|blueprint|map|section)\b", re.IGNORECASE)


def fail(message: str) -> None:
    print(f"alt_text: {message}", file=sys.stderr)
    sys.exit(2)


def clean(value: str, limit: int = 0) -> str:
    value = " ".join(CONTROL_RE.sub(" ", value).split())
    if limit and len(value) > limit:
        value = value[: limit - 1].rstrip() + "…"
    return value


def read_labels(path: Path) -> tuple[str, str]:
    """(title, desc) of the first <svg>, from its direct children only."""
    _page, svg = _load_svg(path)
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as error:
        raise ModelError(f"SVG is not well-formed: {error}") from error
    found = {"title": "", "desc": ""}
    for child in root:
        name = child.tag.rsplit("}", 1)[-1] if isinstance(child.tag, str) else ""
        if name in found and not found[name]:
            found[name] = clean("".join(child.itertext()))
    return found["title"], found["desc"]


def diagram_type(title: str, desc: str, model: Model | None = None) -> str:
    """The type the <desc> names ("architecture diagram"), else ''."""
    found = TYPE_RE.match(desc)
    if found:
        words = found.group(1).split()
        # "Sequence diagram", not "Showing sequence diagram": drop leading verbs/filler.
        words = [w for w in words if w.lower() not in ("a", "an", "the")]
        return " ".join(words + [found.group(2)]).lower()
    if model is not None and model.kind == "sequence":
        return "sequence diagram"
    return ""


def make_alt(title: str, desc: str, model: Model | None = None, fallback: str = "") -> str:
    title = title or fallback
    kind = diagram_type(title, desc, model)
    lowered = title.lower()
    if kind and not any(word in lowered for word in KIND_WORDS) and kind.split()[0] not in lowered:
        suffix = f" ({kind})"
        if len(title) + len(suffix) <= MAX_ALT:
            title += suffix
    if len(title) > MAX_ALT:
        cut = title[: MAX_ALT - 1]
        title = (cut.rsplit(" ", 1)[0] if " " in cut[MAX_ALT // 2:] else cut).rstrip(" ,;:-") + "…"
    return title


def alt_for(path: Path) -> str:
    """Short alt text for an SVG or HTML file; '' when it has no title."""
    title, desc = read_labels(path)
    return make_alt(title, desc) if title else ""


# ------------------------------------------------------------ text equivalent
Section = tuple[str, list[str], bool]   # heading, items, ordered


def _label(box) -> str:
    """The box's name, or '' when it has none worth reading (no letters or digits)."""
    name = clean(box.label or box.text.replace("\n", " "), MAX_LABEL)
    return name if any(c.isalnum() for c in name) else ""


def _name(box) -> str:
    return _label(box) or "unnamed"


def _order(box) -> tuple[float, float]:
    return (round(box.y), box.x)


def build_sections(model: Model, layout: bool = False) -> list[Section]:
    sections: list[Section] = []
    if model.kind == "sequence":
        names = [_name(p) for p in sorted(model.participants, key=lambda b: b.x)]
        sections.append(("Participants", [", ".join(names)], False))
        items = []
        for message in sorted(model.messages, key=lambda m: m.y):
            line = f"{_name(message.source)} → {_name(message.target)}"
            label = clean(message.label, MAX_LABEL)
            items.append(f"{line}: {label}" if label else line)
        sections.append(("Messages in order", items, True))
        frames = [f"{clean(f.operator, 20)}{(': ' + clean(f.guard, MAX_LABEL)) if f.guard else ''}"
                  for f in sorted(model.frames, key=lambda f: f.y0)]
        if frames:
            sections.append(("Fragments", frames, False))
        return sections

    # Only labelled shapes are worth reading out: an unlabelled box, a connector
    # with an unlabelled end, an unlabelled one drawn from a shape back to itself
    # (a plan's room outline, a chart's gridline) and repeats say nothing to a
    # listener. A labelled self-loop ("VERIFY RETRY") stays.
    members: dict[int, list[str]] = {}
    for box in model.nodes:
        if box.parent is not None and _label(box):
            members.setdefault(id(box.parent), []).append(_label(box))
    for box in model.containers:
        if box.parent is not None and _label(box):
            members.setdefault(id(box.parent), []).append(_label(box) + " (group)")
    groups = []
    for box in sorted(model.containers, key=_order):
        inside = members.get(id(box), [])
        if _label(box):
            groups.append(f"{_label(box)}: " + (", ".join(inside) if inside else "empty"))
        elif inside:
            groups.append("Unlabelled group: " + ", ".join(inside))
    if groups:
        sections.append(("Groups", groups, False))
    loose = [_label(b) for b in sorted(model.nodes, key=_order) if b.parent is None and _label(b)]
    if loose:
        sections.append(("Ungrouped", [", ".join(loose)], False))
    edges = sorted(model.edges, key=lambda e: (*_order(e.source), *_order(e.target)))
    items = []
    for edge in edges:
        source, target = _label(edge.source), _label(edge.target)
        label = clean(edge.label, MAX_LABEL)
        if not source or not target or (not label and (source == target or layout and edge.undirected)):
            continue
        arrow = ARROWS["both" if edge.bidirectional else "undirected" if edge.undirected else "forward"]
        item = f"{source} {arrow} {target}" + (f" ({label})" if label else "")
        if item not in items:
            items.append(item)
    if items:
        sections.append(("Connections", items, False))
    if [title for title, _, _ in sections] == ["Ungrouped"] and not any(c.isalpha() for name in loose for c in name):
        return []  # bare numbers in shapes ("2") say nothing without names or connections
    return sections


def cap(sections: list[Section], limit: int = MAX_LINES) -> list[Section]:
    """Keep at most ``limit`` lines (headings count), ending with a "+N more" note."""
    total = sum(1 + len(items) for _h, items, _o in sections)
    if total <= limit:
        return sections
    budget = limit - 1
    kept: list[Section] = []
    dropped = 0
    for heading, items, ordered in sections:
        room = budget - 1
        if room < 1:
            dropped += len(items)
            continue
        take = items[:room]
        budget -= 1 + len(take)
        dropped += len(items) - len(take)
        kept.append((heading, take, ordered))
    kept.append(("", [f"+{dropped} more"], False))
    return kept


def long_lines(sections: list[Section]) -> list[str]:
    lines: list[str] = []
    for heading, items, ordered in sections:
        if heading:
            lines.append(f"{heading}:")
        for number, item in enumerate(items, 1):
            lines.append(f"  {number}. {item}" if ordered else f"  - {item}" if heading else item)
    return lines


# ------------------------------------------------------------------- output
def md_escape(text: str) -> str:
    """Inert in Markdown and HTML: entity-encode markup, then backslash-escape syntax."""
    text = html.escape(text, quote=False)
    return re.sub(r"([\\`*_{}\[\]()#+!|~=-])", r"\\\1", text)


def to_markdown(desc: str, sections: list[Section]) -> str:
    out = ["<details>", "<summary>Text description</summary>", ""]
    if desc:
        out += [md_escape(desc), ""]
    for heading, items, ordered in sections:
        if heading:
            out += [f"**{md_escape(heading)}**", ""]
        for number, item in enumerate(items, 1):
            out.append(f"{number}. {md_escape(item)}" if ordered else f"- {md_escape(item)}")
        out.append("")
    out.append("</details>")
    return "\n".join(out) + "\n"


def analyse(path: Path) -> dict:
    """alt, description, long (a string), and the sections behind it."""
    title, desc = read_labels(path)
    try:
        model: Model | None = load_model(path)
        sections = cap(build_sections(model, layout=bool(LAYOUT_RE.search(desc))))
    except ModelError:
        model, sections = None, []
    alt = make_alt(title, desc, model, fallback=path.stem.replace("-", " ").replace("_", " "))
    return {"alt": alt, "description": desc, "long": "\n".join(long_lines(sections)), "sections": sections}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("input", type=Path, help="Inkline .html or .svg")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="print alt, description and long as JSON")
    mode.add_argument("--markdown", action="store_true", help="print a <details> block for a README")
    args = parser.parse_args(argv)
    try:
        result = analyse(args.input)
    except ModelError as error:
        fail(str(error))
    if not result["long"]:
        print("alt_text: no nodes and connectors found; the description is the text equivalent", file=sys.stderr)
    sys.stdout.reconfigure(encoding="utf-8")
    if args.json:
        print(json.dumps({k: result[k] for k in ("alt", "description", "long")}, ensure_ascii=False, indent=2))
    elif args.markdown:
        sys.stdout.write(to_markdown(result["description"], result["sections"]))
    else:
        print(f"alt: {result['alt']}")
        print(f"description: {result['description']}")
        if result["long"]:
            print("long:")
            print("\n".join("  " + line for line in result["long"].splitlines()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
