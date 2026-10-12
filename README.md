<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-light.svg">
    <img src="assets/logo.svg" alt="Inkline logo" width="112">
  </picture>
</p>

<h1 align="center">Inkline</h1>

<p align="center"><em>Diagrams drawn in one confident line.</em></p>

Inkline is a Claude Code plugin that turns a plain-language description into an editorial diagram: a single
self-contained HTML file with inline SVG, exportable to SVG or PNG, always in the same house style.

## Install

```bash
claude plugin marketplace add sriinnu/inkline
claude plugin install inkline@inkline
```

The repo is private, so the installing machine needs GitHub access to `sriinnu/inkline` (for example `gh auth login`).

From a local checkout instead: `claude plugin marketplace add <path-to-inkline>`.

## Use

Just ask: *"draw an architecture diagram of the order service"*, *"sequence diagram of our OAuth login"*,
*"Gantt for the Q1 roadmap"*. The `inkline` skill picks the right type and layout.

| Command | What it does |
|---|---|
| `/inkline:export-diagram <file.html>` | Export a diagram to `.svg` and/or `.png` |
| `/inkline:import-mermaid` | Redraw Mermaid source as an Inkline diagram |
| `/inkline:import-drawio` | Redraw a `.drawio` file |
| `/inkline:import-excalidraw` | Redraw an `.excalidraw` board |
| `/inkline:profile` | Save, load or switch brand profiles (per client or project) |
| `/inkline:doctor` | Check that the environment is ready |

**44 types:** architecture, architecture delta, flowchart, sequence, state machine, ER, DB schema, UML class,
timeline, Gantt, swimlane, kanban, user journey, story map, deployment, dependency graph, data flow, medallion,
layer stack, exploded axonometric, axonometric plan, tree, org chart, nested, Venn, quadrant, pyramid/funnel,
radar, polar, bar, dumbbell, waterfall, line, slopegraph, ridgeline, streamgraph, bump, scatter, bubble,
beeswarm, heatmap, treemap, marimekko, Sankey, fishbone, Wardley map, and more.

## The Inkline look

| Token | Light | Dark | Role |
|---|---|---|---|
| `paper` | `#f7f5f0` drafting-paper | `#1b2733` | Background |
| `ink` | `#1b2733` blueprint-ink | `#f7f5f0` | Text and primary strokes |
| `muted` | `#475a6b` slate | `#c3c8cc` | Secondary text, arrows |
| `accent` | `#0d7a6a` teal-ink | `#4cc4ad` | The one focal element |
| `link` | `#3b4fb8` | `#8b9cf0` | External / API calls |

Type: **Fraunces** for titles, **IBM Plex Sans** for labels, **IBM Plex Mono** for technical detail.
One accent per diagram, hairline rules, generous whitespace.

## Make it yours

- **Restyle:** every color and font lives in [`skills/inkline/references/style-guide.md`](skills/inkline/references/style-guide.md). Change it there, then run `python scripts/verify-contrast.py`.
- **Per-client looks:** use `/inkline:profile` instead of editing the default.
- **New diagram type:** add `skills/inkline/references/type-<name>.md` (layout rules) and `skills/inkline/assets/example-<name>.html` (a reference rendering), then list it in the type table in `skills/inkline/SKILL.md`. Copy an existing type as a starting point.

## Develop

Python 3.10+. Checks live in `scripts/`:

```bash
python scripts/verify-contrast.py
python scripts/lint-skin.py --all --baseline
claude plugin validate .
```

## License

MIT, see [LICENSE](LICENSE). Inkline grew out of Cathryn Lavery's MIT-licensed diagram-design; third-party
notices are in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
