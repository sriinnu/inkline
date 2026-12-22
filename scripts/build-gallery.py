#!/usr/bin/env python3
"""Build assets/index.html, the gallery: an index of the drawings beside one open drawing.

    python scripts/build-gallery.py [--check]

GROUPS below is the order of the index. The one-line purpose of a type comes from
catalog.json, and a drawing's colour buttons from the files that exist, so an example
cannot be listed with a version it does not have.
"""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pageshell

SKILL = Path(__file__).resolve().parent.parent / "skills" / "inkline"
ASSETS = SKILL / "assets"
OUT = ASSETS / "index.html"

# (file id, name, [(file id, name) of the drawings that belong to it])
GROUPS = {
    "Systems": [
        ("architecture", "Architecture", [("datalake", "Data lake"), ("import-drawio", "Import · draw.io"), ("paved-road-animated", "Secure paved road · animated"), ("pattern-multi-agent", "Multi-agent topology"), ("pattern-ai-dossier", "AI system dossier")]),
        ("architecture-delta", "Architecture delta", []),
        ("it-state", "IT current-state", []),
        ("high-level", "High-Level", [("high-level-vertical", "High-Level / Parametric")]),
        ("deployment", "Deployment", []),
        ("dependency", "Dependency graph", [("pattern-causal-dag", "Causal DAG"), ("pattern-supply-chain", "Supply chain / SBOM exposure"), ("pattern-content-provenance", "Content provenance (C2PA)")]),
        ("data-flow", "Data flow", [("queue-animated", "Fan-in queue · animated"), ("pattern-agent-attack-path", "Agent attack path"), ("pattern-digital-twin", "Digital twin sync")]),
        ("dp-integration", "DP integration", []),
        ("medallion", "Medallion", []),
        ("db-schema", "Database schema", []),
        ("er", "ER", []),
        ("uml-class", "UML class", []),
        ("dp-security-matrix", "DP security matrix", [("pattern-agent-permissions", "Agent tool and permission map")]),
    ],
    "Behaviour": [
        ("flowchart", "Flowchart", [("import-mermaid", "Import · Mermaid"), ("import-excalidraw", "Import · Excalidraw"), ("policy-trace-animated", "Policy trace · animated"), ("flowchart-threads", "Counted")]),
        ("sequence", "Sequence", [("sequence-oauth", "OAuth")]),
        ("state", "State", [("state-lifecycle", "Lifecycle"), ("alarm-lifecycle", "Alarm lifecycle")]),
        ("swimlane", "Swimlane", [("pattern-product-passport", "Digital product passport")]),
        ("process", "Process", []),
        ("service-blueprint", "Service blueprint", []),
        ("event-model", "Event model", []),
        ("trace", "Trace waterfall", []),
        ("loop", "Loop", [("loop-terminal", "Terminal")]),
        ("causal-loop", "Causal loop", []),
        ("schematic-map", "Schematic map", []),
    ],
    "Planning and people": [
        ("timeline", "Timeline", []),
        ("gantt", "Gantt", []),
        ("kanban", "Kanban", []),
        ("story-map", "Story map", []),
        ("journey", "User journey", []),
        ("org-chart", "Org chart", []),
        ("quadrant", "Quadrant", [("quadrant-consultant", "Consultant")]),
        ("wardley", "Wardley map", []),
        ("value-stream", "Value stream map", []),
        ("fishbone", "Fishbone", []),
        ("bowtie", "Bowtie", []),
    ],
    "Structure": [
        ("tree", "Tree", [("tree-block-decomposition", "Block decomposition"), ("pattern-fault-tree", "Attack tree / fault tree"), ("pattern-safety-case", "Safety case (GSN)"), ("uns-tree", "MQTT topic tree")]),
        ("nested", "Nested", []),
        ("layers", "Layers", [("pattern-autonomy-ladder", "Autonomy ladder"), ("purdue-layers", "Purdue levels")]),
        ("pyramid", "Pyramid", []),
        ("venn", "Venn", []),
        ("exploded", "Exploded axonometric", [("exploded-espresso", "Espresso machine"), ("exploded-bike-hub", "Bicycle hub"), ("exploded-water-filter", "Water filter"), ("exploded-on-device", "On-device assistant"), ("exploded-espresso-animated", "Espresso machine, animated"), ("exploded-bike-hub-animated", "Bicycle hub, animated"), ("exploded-water-filter-animated", "Water filter, animated"), ("exploded-on-device-animated", "On-device assistant, animated")]),
        ("axonometric-plan", "Axonometric plan", [("axonometric-plan-bakery", "Bakery"), ("axonometric-plan-repair-workshop", "Repair workshop"), ("axonometric-plan-harbour", "Harbour"), ("axonometric-plan-bakery-animated", "Bakery, animated"), ("axonometric-plan-repair-workshop-animated", "Repair workshop, animated"), ("axonometric-plan-harbour-animated", "Harbour, animated"), ("pattern-robot-cell", "Robot cell layout")]),
        ("section", "Section", []),
    ],
    "Numbers": [
        ("bar", "Bar", [("pattern-context-window", "Context window budget")]),
        ("waterfall", "Waterfall", []),
        ("treemap", "Treemap", [("marimekko", "Marimekko")]),
        ("heatmap", "Heatmap", [("pattern-post-quantum", "Post-quantum migration")]),
        ("line", "Line", [("slopegraph", "Slopegraph"), ("ridgeline", "Ridgeline"), ("streamgraph", "Streamgraph"), ("bump", "Bump")]),
        ("distribution", "Distribution", []),
        ("fan-chart", "Fan chart", []),
        ("scatter", "Scatter", [("bubble", "Bubble"), ("beeswarm", "Beeswarm"), ("pattern-eval-frontier", "Eval frontier")]),
        ("sankey", "Sankey", []),
        ("radar", "Radar", []),
        ("polar", "Polar", []),
        ("flame", "Flame graph", []),
    ],
    "Engineering": [
        ("pid", "P&ID", []),
        ("single-line", "Electrical single-line", []),
        ("quantum-circuit", "Quantum circuit", []),
    ],
}

CSS = """\
    @@FACE@@
    * { box-sizing: border-box; margin: 0; }
    :root {
      --paper: #f7f5f0; --shade: #ebe8e0; --ink: #1b2733; --muted: #475a6b; --rule: rgba(27,39,51,0.14); --accent: #0d7a6a;
      --sans: 'IBM Plex Sans', system-ui, sans-serif; --serif: 'Fraunces', serif; --mono: 'Paper Mono', ui-monospace, monospace;
    }
    body { display: grid; grid-template: 100dvh / 272px minmax(0, 1fr); background: var(--paper); color: var(--ink); font: 400 14px/1.45 var(--sans); }
    button, input { font: inherit; color: inherit; }
    :focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
    [hidden] { display: none !important; }
    .index { display: flex; flex-direction: column; min-height: 0; border-right: 1px solid var(--rule); }
    .index header { padding: 20px 20px 12px; }
    h1 { font: 400 26px/1.2 var(--serif); }
    #find { width: 100%; height: 40px; margin-top: 12px; padding: 0 12px; border: 1px solid var(--muted); border-radius: 0; background: #ffffff; }
    #find::placeholder { color: var(--muted); }
    #type-tabs { flex: 1; min-height: 0; padding: 0 0 24px; overflow-y: auto; }
    #type-tabs h2 { position: sticky; top: 0; padding: 12px 20px 4px; background: var(--paper); font: 600 13px/1.4 var(--sans); }
    #type-tabs .tab { display: block; width: 100%; min-height: 30px; padding: 4px 20px; border: 0; background: none; color: var(--muted); text-align: left; cursor: pointer; }
    #type-tabs .tab[data-parent-type] { padding-left: 36px; font-size: 13px; }
    #type-tabs .tab:hover { background: var(--shade); color: var(--ink); }
    #type-tabs .tab[aria-pressed="true"] { background: var(--ink); color: var(--paper); }
    #none { padding: 12px 20px; color: var(--muted); }
    main { display: flex; flex-direction: column; min-width: 0; min-height: 0; }
    .bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 24px; min-height: 64px; padding: 10px 24px; border-bottom: 1px solid var(--rule); }
    #purpose { flex: 1 1 320px; max-width: 72ch; color: var(--muted); }
    #purpose b { color: var(--ink); font-weight: 600; }
    #variant-tabs { display: flex; }
    #variant-tabs .tab { min-width: 56px; height: 36px; margin-left: -1px; padding: 0 14px; border: 1px solid var(--muted); background: none; cursor: pointer; }
    #variant-tabs .tab[aria-pressed="true"] { background: var(--ink); color: var(--paper); }
    .bar a { color: var(--accent); text-underline-offset: 3px; }
    .side { display: flex; align-items: center; gap: 20px; }
    #preview { flex: 1; width: 100%; min-height: 0; border: 0; }
    @media (max-width: 760px) {
      body { grid-template: 228px minmax(0, 1fr) / minmax(0, 1fr); height: 100dvh; }
      .index { border-right: 0; border-bottom: 2px solid var(--ink); }
      .index header { display: flex; align-items: center; gap: 16px; padding: 12px 16px 8px; }
      #find { margin: 0; }
      #type-tabs .tab { min-height: 40px; }
      .bar { padding: 8px 16px; }
      #purpose { display: none; }
    }
"""

SCRIPT = """\
    const list = document.getElementById("type-tabs");
    const looks = document.getElementById("variant-tabs");
    const preview = document.getElementById("preview");
    const drawings = [...list.querySelectorAll(".tab")];
    const state = { type: "architecture", variant: "" };

    function show() {
      const tab = drawings.find((t) => t.dataset.type === state.type);
      const has = tab.dataset.has.split(" ");
      if (!has.includes(state.variant || "light")) state.variant = "";
      drawings.forEach((t) => t.setAttribute("aria-pressed", t === tab));
      looks.querySelectorAll(".tab").forEach((t) => {
        t.hidden = !has.includes(t.dataset.variant || "light");
        t.setAttribute("aria-pressed", t.dataset.variant === state.variant);
      });
      looks.hidden = has.length < 2;
      const src = `example-${state.type}${state.variant}.html`;
      preview.src = src;
      preview.title = tab.textContent.trim();
      document.getElementById("open-raw").href = src;
      document.getElementById("purpose").replaceChildren(
        Object.assign(document.createElement("b"), { textContent: tab.textContent.trim() }),
        tab.title ? ` ${tab.title}` : "");
    }
    function pick(change) {
      Object.assign(state, change);
      show();
      history.replaceState(null, "", `#${state.type}${state.variant}`);
    }
    function fromHash() {
      const [, id, look] = location.hash.match(/^#(.+?)(-dark|-full)?$/) || [];
      if (drawings.some((t) => t.dataset.type === id)) Object.assign(state, { type: id, variant: look || "" });
      show();
      drawings.find((t) => t.dataset.type === state.type).scrollIntoView({ block: "center" });
    }
    list.addEventListener("click", (e) => { const t = e.target.closest(".tab"); if (t) pick({ type: t.dataset.type }); });
    looks.addEventListener("click", (e) => { const t = e.target.closest(".tab"); if (t) pick({ variant: t.dataset.variant }); });
    list.addEventListener("keydown", (e) => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      const shown = drawings.filter((t) => !t.hidden);
      const next = step && shown[shown.indexOf(document.activeElement) + step];
      if (next) { e.preventDefault(); next.focus(); }
    });
    document.getElementById("find").addEventListener("input", (e) => {
      const words = e.target.value.toLowerCase().split(/\\s+/).filter(Boolean);
      drawings.forEach((t) => {
        const text = `${t.textContent} ${t.title} ${t.dataset.words || ""} ${t.dataset.parentType || ""}`.toLowerCase();
        t.hidden = !words.every((w) => text.includes(w));
      });
      list.querySelectorAll("section").forEach((s) => { s.hidden = !s.querySelector(".tab:not([hidden])"); });
      document.getElementById("none").hidden = drawings.some((t) => !t.hidden);
    });
    addEventListener("hashchange", fromHash);
    fromHash();
"""


def entry(slug: str, name: str, purpose: str = "", parent: str = "", words: str = "") -> str:
    has = [look or "light" for look in ("", "-dark", "-full") if (ASSETS / f"example-{slug}{look}.html").is_file()]
    if "light" not in has:
        raise SystemExit(f"build-gallery: example-{slug}.html does not exist")
    of = f' data-parent-type="{parent}"' if parent else ""
    tip = f' title="{html.escape(purpose)}"' if purpose else ""
    also = f' data-words="{html.escape(words)}"' if words else ""
    return (f'          <button type="button" class="tab" data-type="{slug}"{of} data-has="{" ".join(has)}"{tip}{also} '
            f'aria-pressed="false">{html.escape(name)}</button>')


def build() -> str:
    catalog = json.loads((SKILL / "references" / "catalog.json").read_text(encoding="utf-8"))
    purpose = {t["id"]: t["use_when"] for t in catalog["types"]}
    words = {t["id"]: " ".join(dict.fromkeys(" ".join(t["keywords"]).split())) for t in catalog["types"]}
    listed = [slug for rows in GROUPS.values() for slug, _, _ in rows]
    if sorted(listed) != sorted(purpose):
        raise SystemExit(f"build-gallery: GROUPS and catalog.json differ on {sorted(set(listed) ^ set(purpose))}")
    sections = []
    for group, rows in GROUPS.items():
        tabs = []
        for slug, name, children in rows:
            tabs.append(entry(slug, name, purpose[slug], words=words[slug]))
            tabs += [entry(child, label, parent=slug) for child, label in children]
        sections.append(f"        <section>\n          <h2>{group}</h2>\n" + "\n".join(tabs) + "\n        </section>")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Inkline gallery</title>
  <link href="{pageshell.FONTS}" rel="stylesheet">
  <style>
{CSS.replace("@@FACE@@", pageshell.PAPER_MONO)}  </style>
</head>
<body>
  <nav class="index" aria-label="Drawings">
    <header>
      <h1>Inkline</h1>
      <input id="find" type="search" placeholder="Find a drawing" aria-label="Find a drawing">
    </header>
    <div id="type-tabs">
{chr(10).join(sections)}
      <p id="none" hidden>No drawing matches. Try a broader word.</p>
    </div>
  </nav>
  <main>
    <div class="bar">
      <p id="purpose" aria-live="polite"></p>
      <div class="side">
        <div id="variant-tabs" role="group" aria-label="Version">
          <button type="button" class="tab" data-variant="">Light</button>
          <button type="button" class="tab" data-variant="-dark">Dark</button>
          <button type="button" class="tab" data-variant="-full">Full page</button>
        </div>
        <a id="open-raw" href="example-architecture.html" target="_blank" rel="noopener">Open file</a>
        <a href="icons.html" target="_blank" rel="noopener">Icons</a>
      </div>
    </div>
    <iframe id="preview" src="example-architecture.html" title="Architecture"></iframe>
  </main>
  <script>
{SCRIPT}  </script>
</body>
</html>
"""


def main() -> int:
    page = build()
    if "--check" in sys.argv[1:]:
        if OUT.read_text(encoding="utf-8") != page:
            print("index.html is out of date: run python scripts/build-gallery.py")
            return 1
        print("OK the gallery matches its builder")
        return 0
    OUT.write_text(page, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(SKILL.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
