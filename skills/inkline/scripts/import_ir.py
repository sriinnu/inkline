#!/usr/bin/env python3
"""Shared plumbing for the text importers built on infra_extract.py.

ci_extract.py and api_extract.py reuse infra_extract's IR (Node, Edge,
Diagram), its bounded YAML subset, and its bounded reader; this module adds the
digest and JSON output they share, with a per-extractor title and type
candidates. Nothing here executes, fetches, or resolves its input.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import infra_extract as ix  # noqa: E402  (sibling module; -I drops the script dir)

Diagram = ix.Diagram
Edge = ix.Edge
ExtractError = ix.ExtractError
fail = ix._fail
clean = ix._clean
d = ix._d
l = ix._l  # noqa: E741
read_bounded = ix._read_bounded
parse_yaml_documents = ix.parse_yaml_documents
select_diagrams = ix.select_diagrams
configure_stdout_utf8 = ix._configure_stdout_utf8
SECRET_FILE = ix.SECRET_FILE
SECRET_NAME = ix.SECRET_NAME
SKIP_DIRS = ix.SKIP_DIRS
MAX_FILES = ix.MAX_FILES
MAX_TOTAL_BYTES = ix.MAX_TOTAL_BYTES
MAX_WALK_ENTRIES = ix.MAX_WALK_ENTRIES
MAX_WALK_DEPTH = ix.MAX_WALK_DEPTH
MAX_EDGES = ix.MAX_EDGES
_esc = ix._escape_markdown
_esc_table = ix._escape_table
_fmt = ix._format_value


def finalize(diagram: Diagram) -> None:
    ix._finalize_degrees(diagram)


def analyze(diagram: Diagram) -> dict[str, Any]:
    info = ix.analyze(diagram)
    info["type_candidates"] = list(diagram.meta.get("type_candidates", info["type_candidates"]))
    return info


def walk(root: Path, accept: Callable[[Path], bool]) -> tuple[list[Path], list[str]]:
    """Bounded, sorted directory walk that never follows links or opens secret files."""
    found: list[Path] = []
    notes: list[str] = []
    seen = 0
    stack: list[tuple[Path, int]] = [(root, 0)]
    while stack:
        folder, depth = stack.pop()
        try:
            entries = sorted(folder.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for entry in entries:
            seen += 1
            if seen > MAX_WALK_ENTRIES:
                fail(f"directory walk exceeds {MAX_WALK_ENTRIES} entries")
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name not in SKIP_DIRS and depth < MAX_WALK_DEPTH:
                    stack.append((entry, depth + 1))
                continue
            if SECRET_FILE.search(entry.name):
                continue
            if accept(entry):
                found.append(entry)
                if len(found) > MAX_FILES:
                    fail(f"more than {MAX_FILES} candidate files")
    found.sort(key=lambda p: p.as_posix())
    return found, notes


def digest(title: str, path: Path, diagrams: list[Diagram], selected: list[Diagram], max_rows: int) -> str:
    out = [f"# {title} — {_esc(path.name or str(path))}", ""]
    out.append(
        f"{len(diagrams)} diagram(s): "
        + ", ".join(f"[{x.index}] {_esc(x.kind)} ({len(x.nodes)}n/{len(x.edges)}e)" for x in diagrams)
    )
    for diagram in selected:
        info = analyze(diagram)
        ev = info["evidence"]
        out.extend(
            [
                "",
                f"## Diagram {diagram.index} — {_esc(diagram.kind)}",
                "",
                "- source layout: none (text source is layout-free)",
                f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
                f"{info['containers']} containers, depth {info['max_depth']}",
                f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled), cycle: {info['has_cycle']}",
                f"- evidence: nodes {ev['nodes']['verified']} verified / {ev['nodes']['inferred']} inferred; "
                f"edges {ev['edges']['verified']} verified / {ev['edges']['inferred']} inferred",
                f"- shapes: {info['shapes']}",
                f"- type candidates: {', '.join(info['type_candidates'])}",
                f"- budget: nodes {'OVER' if info['over_node_budget'] else 'ok'} (max 9), "
                f"edges {'OVER' if info['over_edge_budget'] else 'ok'} (max 12)",
                "- withheld: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in diagram.discarded.items()),
            ]
        )
        for key, value in diagram.meta.items():
            if key == "type_candidates":
                continue
            out.append(f"- {_esc(key)}: {_esc(_fmt(value))}")
        if diagram.notes:
            out.append("- fidelity ledger (not drawn):")
            for note in diagram.notes[:max_rows]:
                out.append(f"  - {_esc(note)}")
            if len(diagram.notes) > max_rows:
                out.append(f"  - … +{len(diagram.notes) - max_rows} more (use --json)")
        if info["hubs"]:
            out.append("- hubs (focal candidates): "
                       + ", ".join(f"{_esc(h['label'])}({h['degree']})" for h in info["hubs"]))
        for key, label in (("entry_points", "entry points"), ("terminals", "terminals"), ("orphans", "unconnected")):
            if info[key]:
                out.append(f"- {label}: {', '.join(_esc(x) for x in info[key])}")
        out.extend(["", "### Nodes", "", "| id | label | shape | depth | parent | deg | evidence | details |",
                    "|---|---|---|---|---|---|---|---|"])
        for node in diagram.nodes[:max_rows]:
            details = [f"{k}={_fmt(v)}" for k, v in node.data.items() if k != "evidence"]
            out.append(
                f"| {_esc_table(node.id)} | {_esc_table(node.label)} | {node.shape} | {node.depth} | "
                f"{_esc_table(node.parent or '-')} | {node.in_degree}/{node.out_degree} | "
                f"{node.data.get('evidence', 'verified')} | {_esc_table('; '.join(details)) or '-'} |"
            )
        if len(diagram.nodes) > max_rows:
            out.append(f"| … | +{len(diagram.nodes) - max_rows} more (use --json) | | | | | | |")
        out.extend(["", "### Edges", "", "| # | source | target | label | style | evidence |",
                    "|---|---|---|---|---|---|"])
        names = ix._display_names(diagram)
        for edge in diagram.edges[:max_rows]:
            out.append(
                f"| {edge.order} | {_esc_table(names.get(edge.source, edge.source))} | "
                f"{_esc_table(names.get(edge.target, edge.target))} | {_esc_table(edge.label) or '-'} | "
                f"{edge.style} {edge.arrowhead} | {edge.data.get('evidence', 'verified')} |"
            )
        if len(diagram.edges) > max_rows:
            out.append(f"| … | +{len(diagram.edges) - max_rows} more (use --json) | | | | |")
    out.append("")
    return "\n".join(out)


def to_json(path: Path, diagrams: list[Diagram], selected: list[Diagram]) -> str:
    return json.dumps(
        {
            "source": str(path),
            "diagrams_total": len(diagrams),
            "diagrams": [
                {
                    "index": x.index,
                    "kind": x.kind,
                    "source_line": x.source_line,
                    "direction": x.direction,
                    "analysis": analyze(x),
                    "discarded": x.discarded,
                    "notes": x.notes,
                    "meta": {k: v for k, v in x.meta.items() if k != "type_candidates"},
                    "nodes": [asdict(n) for n in x.nodes],
                    "edges": [asdict(e) for e in x.edges],
                }
                for x in selected
            ],
        },
        indent=2,
        ensure_ascii=False,
    )


def emit(output: str, out_path: str | None) -> None:
    if out_path:
        try:
            Path(out_path).write_text(output, encoding="utf-8")
        except OSError as error:
            fail(f"cannot write {out_path}: {error.strerror or error}")
        print(f"wrote {out_path} ({len(output)} bytes)")
    else:
        sys.stdout.write(output if output.endswith("\n") else output + "\n")


def guarded(prog: str, run: Callable[[], int]) -> int:
    """Run an extractor; every refusal becomes one stderr line and exit 2."""
    try:
        return run()
    except ExtractError as error:
        print(f"{prog}: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    except RecursionError:
        print(f"{prog}: input nesting too deep", file=sys.stderr)
        raise SystemExit(2) from None
