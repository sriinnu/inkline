#!/usr/bin/env python3
"""Round-trip Inkline diagrams through the Mermaid and draw.io exporters.

Each shipped example is read into a model, exported, then parsed back with the
plugin's own importers (mermaid_extract.py, drawio_extract.py). Node, zone and
edge counts and every label must survive both trips. Hostile labels must come
back as the same text and must not add nodes, cells or statements. Inputs that
are not node-and-connector diagrams, or declare entities, exit 2.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "inkline"
SCRIPTS = SKILL / "scripts"
ASSETS = SKILL / "assets"
sys.path.insert(0, str(SCRIPTS))
from svg_model import load_model  # noqa: E402

# asset: (kind, nodes or participants, zones or frames, edges or messages)
EXPECTED = {
    "example-architecture.html": ("graph", 5, 1, 5),
    "example-architecture-dark.html": ("graph", 5, 1, 5),
    "example-flowchart.html": ("graph", 7, 0, 6),
    "example-state.html": ("graph", 6, 0, 6),
    "example-dependency.html": ("graph", 9, 0, 12),
    "example-data-flow.html": ("graph", 5, 0, 4),
    "example-deployment.html": ("graph", 6, 8, 4),
    "example-er.html": ("graph", 4, 0, 3),
    "example-sequence.html": ("sequence", 4, 0, 6),
    "example-sequence-oauth.html": ("sequence", 3, 1, 8),
}
HOSTILE = [
    'say "hi" <b>bold</b> & [x] {y} (z)',
    "a | b ; c %% not a comment",
    "#quot; stays #lt;literal#gt;",
    "end",
    "subgraph",
    "]]></diagram><mxCell id=\"evil\"/>",
    "--> B; click A call evil()",
]
NUMERIC_CODE = re.compile(r"#(\d+);")


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPTS / script), *args],
                          capture_output=True, text=True, encoding="utf-8")


def mermaid_text(label: str) -> str:
    # Mermaid renders its numeric entity codes (`#59;`); mermaid_extract keeps them verbatim.
    return NUMERIC_CODE.sub(lambda m: chr(int(m.group(1))), label)


def import_mermaid(source: Path) -> dict:
    out = run("mermaid_extract.py", str(source), "--json")
    if out.returncode != 0:
        fail(f"mermaid_extract rejected {source.name}: {out.stderr.strip()}\n{source.read_text(encoding='utf-8')}")
    diagrams = json.loads(out.stdout)["diagrams"]
    if len(diagrams) != 1:
        fail(f"{source.name}: expected one Mermaid diagram, got {len(diagrams)}")
    return diagrams[0]


def import_drawio(source: Path) -> dict:
    out = run("drawio_extract.py", str(source), "--json")
    if out.returncode != 0:
        fail(f"drawio_extract rejected {source.name}: {out.stderr.strip()}")
    pages = json.loads(out.stdout)["pages"]
    if len(pages) != 1:
        fail(f"{source.name}: expected one draw.io page, got {len(pages)}")
    return pages[0]


def check_graph(name: str, model, mermaid: dict, drawio: dict) -> None:
    want_nodes = Counter(box.text for box in model.nodes)
    want_zones = Counter(box.label for box in model.containers)
    labels = {box.id: box.text or box.label for box in model.nodes + model.containers}
    want_edges = Counter((labels[e.source.id], labels[e.target.id], e.label) for e in model.edges)

    m_nodes = {n["id"]: n for n in mermaid["nodes"]}
    # An empty Mermaid label (start / end markers) reads back as the node id.
    m_label = {i: "" if n["label"] == i else mermaid_text(n["label"]) for i, n in m_nodes.items()}
    got = Counter(m_label[i] for i, n in m_nodes.items() if not n["container"])
    if got != want_nodes:
        fail(f"{name} → Mermaid nodes {dict(got)} != {dict(want_nodes)}")
    got = Counter(m_label[i] for i, n in m_nodes.items() if n["container"])
    if got != want_zones:
        fail(f"{name} → Mermaid subgraphs {dict(got)} != {dict(want_zones)}")
    got = Counter((m_label[e["source"]], m_label[e["target"]], mermaid_text(e["label"])) for e in mermaid["edges"])
    if got != want_edges:
        fail(f"{name} → Mermaid edges {dict(got)} != {dict(want_edges)}")
    for box in model.nodes + model.containers:
        parent = box.parent
        while parent is not None and parent not in model.containers:
            parent = parent.parent
        if (m_nodes[box.id]["parent"] or None) != (parent.id if parent else None):
            fail(f"{name} → Mermaid lost the zone of {box.id}")

    d_nodes = {n["id"]: n for n in drawio["nodes"]}
    got = Counter(n["label"] for n in d_nodes.values() if not n["container"])
    if got != want_nodes:
        fail(f"{name} → draw.io nodes {dict(got)} != {dict(want_nodes)}")
    got = Counter(n["label"] for n in d_nodes.values() if n["container"])
    if got != want_zones:
        fail(f"{name} → draw.io containers {dict(got)} != {dict(want_zones)}")
    got = Counter((d_nodes[e["source"]]["label"], d_nodes[e["target"]]["label"], e["label"]) for e in drawio["edges"])
    if got != want_edges:
        fail(f"{name} → draw.io edges {dict(got)} != {dict(want_edges)}")
    for box in model.nodes:
        node = d_nodes[box.id]
        if abs(node["x"] - box.x) > 1 or abs(node["y"] - box.y) > 1 or abs(node["w"] - box.w) > 1:
            fail(f"{name} → draw.io moved {box.id}: {node} vs {box.x},{box.y} {box.w}×{box.h}")


def check_sequence(name: str, model, mermaid: dict, drawio: dict) -> None:
    labels = {box.id: box.text for box in model.participants}
    want = [(labels[m.source.id], labels[m.target.id], m.label) for m in model.messages]
    m_label = {n["id"]: mermaid_text(n["label"]) for n in mermaid["nodes"]}
    if sorted(m_label.values()) != sorted(labels.values()):
        fail(f"{name} → Mermaid participants {sorted(m_label.values())} != {sorted(labels.values())}")
    got = [(m_label[e["source"]], m_label[e["target"]], mermaid_text(e["label"])) for e in mermaid["edges"]]
    if got != want:
        fail(f"{name} → Mermaid messages out of order or relabeled:\n{got}\n{want}")
    kinds = [f.get("kind") or f.get("type") for f in mermaid["fragments"]]
    for frame in model.frames:
        if frame.operator not in json.dumps(kinds):
            fail(f"{name} → Mermaid lost the {frame.operator} fragment: {mermaid['fragments']}")
    lifelines = {n["id"]: n["label"] for n in drawio["nodes"] if n["id"] in labels}
    if lifelines != labels:
        fail(f"{name} → draw.io lifelines {lifelines} != {labels}")
    got = Counter((lifelines[e["source"]], lifelines[e["target"]], e["label"]) for e in drawio["edges"])
    if got != Counter(want):
        fail(f"{name} → draw.io messages {dict(got)} != {dict(Counter(want))}")


def hostile_svg() -> str:
    def esc(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 400">',
             '<defs><marker id="a" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">'
             '<polygon points="0 0, 8 3, 0 6"/></marker></defs>',
             '<rect width="100%" height="100%" fill="#f7f5f0"/>']
    for index, label in enumerate(HOSTILE):
        x = 40 + index * 160
        parts.append(f'<rect x="{x}" y="160" width="120" height="56" rx="6" fill="#ffffff" stroke="#1b2733"/>')
        parts.append(f'<text x="{x + 60}" y="192" font-size="12" font-weight="600" text-anchor="middle">{esc(label)}</text>')
        if index:
            parts.append(f'<line x1="{x - 40}" y1="188" x2="{x}" y2="188" stroke="#475a6b" marker-end="url(#a)"/>')
            parts.append(f'<text x="{x - 20}" y="180" font-size="8" text-anchor="middle">{esc(HOSTILE[index - 1][:6])}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name, (kind, nodes, zones, edges) in EXPECTED.items():
            model = load_model(ASSETS / name)
            counts = (model.kind, len(model.participants if kind == "sequence" else model.nodes),
                      len(model.frames if kind == "sequence" else model.containers),
                      len(model.messages if kind == "sequence" else model.edges))
            if counts != (kind, nodes, zones, edges):
                fail(f"{name}: read {counts}, expected {(kind, nodes, zones, edges)}; ledger: {model.ledger}")
            mmd, drawio = work / f"{name}.mmd", work / f"{name}.drawio"
            for script, target in (("export_mermaid.py", mmd), ("export_drawio.py", drawio)):
                out = run(script, str(ASSETS / name), "--out", str(target), "--quiet")
                if out.returncode != 0:
                    fail(f"{script} {name} exited {out.returncode}: {out.stderr.strip()}")
            check = check_sequence if kind == "sequence" else check_graph
            check(name, model, import_mermaid(mmd), import_drawio(drawio))

        source = work / "hostile.svg"
        source.write_text(hostile_svg(), encoding="utf-8")
        model = load_model(source)
        if [box.text for box in model.nodes] != HOSTILE or len(model.edges) != len(HOSTILE) - 1:
            fail(f"hostile fixture read wrong: {[b.text for b in model.nodes]}, {len(model.edges)} edges")
        out = run("export_mermaid.py", str(source), "--out", str(work / "hostile.mmd"), "--quiet")
        run("export_drawio.py", str(source), "--out", str(work / "hostile.drawio"), "--quiet")
        mermaid_source = (work / "hostile.mmd").read_text(encoding="utf-8")
        if "click" in mermaid_source.split("\n", 1)[0] or re.search(r"^\s*(click|%%(?! Exported))", mermaid_source, re.M):
            fail(f"a label became a Mermaid statement:\n{mermaid_source}")
        check_graph("hostile labels", model, import_mermaid(work / "hostile.mmd"), import_drawio(work / "hostile.drawio"))
        cells = re.findall(r"<mxCell ", (work / "hostile.drawio").read_text(encoding="utf-8"))
        if len(cells) != 2 + len(HOSTILE) + len(HOSTILE) - 1 or "evil" in re.sub(r'value="[^"]*"', "", (work / "hostile.drawio").read_text(encoding="utf-8")):
            fail("a label added draw.io cells or escaped its attribute")

        for refused, why in ((ASSETS / "example-timeline.html", "not a node-and-connector diagram"),):
            for script in ("export_mermaid.py", "export_drawio.py"):
                out = run(script, str(refused), "--out", str(work / "refused.out"))
                if out.returncode != 2 or len(out.stderr.strip().splitlines()) != 1:
                    fail(f"{script} must refuse {refused.name} with exit 2 and one line: {out.returncode} {out.stderr!r}")
        entity = work / "entity.svg"
        entity.write_text('<!DOCTYPE svg [<!ENTITY x "boom">]><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
                          '<text>&x;</text></svg>', encoding="utf-8")
        for script in ("export_mermaid.py", "export_drawio.py"):
            out = run(script, str(entity), "--out", str(work / "entity.out"))
            if out.returncode != 2 or (work / "entity.out").exists():
                fail(f"{script} must refuse a DOCTYPE/ENTITY input: {out.returncode} {out.stderr!r}")
    print(f"OK export mermaid/drawio: {len(EXPECTED)} examples and hostile labels round-trip through both importers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
