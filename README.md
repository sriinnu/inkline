<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-light.svg">
    <img src="assets/logo.svg" alt="Inkline logo" width="112">
  </picture>
</p>

<h1 align="center">Inkline</h1>

<p align="center"><em>Diagrams drawn in one confident line.</em></p>

<p align="center"><strong>New here?</strong> Start with <a href="docs/getting-started.md">Getting started</a>: install for your agent, first diagram, export, update. The <a href="https://github.com/sriinnu/inkline/wiki">wiki</a> covers diagram types, export, brand profiles, troubleshooting and contributing.</p>

Inkline is a diagram skill for Claude Code, Codex, Pi, OpenChamber/OpenCode, ribhu and every agent that reads `~/.agents/skills`. It turns a plain-language description into an editorial diagram: a single
self-contained HTML file with inline SVG, exportable to SVG, PNG, PDF, PowerPoint, Mermaid or draw.io, always in the same house style.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots/architecture-dark.png">
    <img src="docs/assets/screenshots/architecture.png" alt="Architecture diagram: reader requests move through Cloudflare to an Astro origin, an MDX bundle and a content CMS" width="760">
  </picture>
  <br><em>"Draw the architecture of our content site": one file, light and dark.</em>
</p>

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/assets/screenshots/sequence.png" alt="Sequence diagram of a cold-cache article request from reader through Cloudflare to an Astro origin"><br><b>Sequence</b></td>
    <td align="center" width="33%"><img src="docs/assets/screenshots/service-blueprint.png" alt="Service blueprint of a trial-to-paid path, with customer and frontstage actions above a line of visibility"><br><b>Service blueprint</b></td>
    <td align="center" width="33%"><img src="docs/assets/screenshots/sankey.png" alt="Sankey diagram of a month of CI minutes splitting into test, build and lint stages, then into outcomes"><br><b>Sankey</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/screenshots/wardley.png" alt="Wardley map of an AI assistant product's value chain against evolution"><br><b>Wardley map</b></td>
    <td align="center"><img src="docs/assets/screenshots/axonometric-plan.png" alt="Axonometric floor plan of an office level with the meeting room highlighted"><br><b>Axonometric plan</b></td>
    <td align="center"><img src="docs/assets/screenshots/journey.png" alt="User journey of a new trial user across five stages, with a sentiment curve"><br><b>User journey</b></td>
  </tr>
</table>

<p align="center">58 types in all: see every one in the <a href="https://github.com/sriinnu/inkline/wiki/Gallery">gallery</a>.</p>

## Install

Step-by-step per agent, with checks, updates and troubleshooting: **[docs/getting-started.md](docs/getting-started.md)**. Quick reference:

**Fastest:** one command installs Inkline into every agent it finds on this machine, each through its own route:

```bash
python3 scripts/install.py                 # status: which agents you have, where Inkline is installed
python3 scripts/install.py install         # install everywhere (or name agents: install codex ribhu)
python3 scripts/install.py update          # later, update everywhere
```

No checkout? Pipe it straight from GitHub:

```bash
curl -fsSL https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python3 - install
```

On Windows PowerShell: `irm https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python - install`. No Python? `npx skills add sriinnu/inkline -g -s inkline`
installs the skill folder for the agents it detects (skill only, no slash commands).

`~/.agents/skills` is one shared folder read by Codex, Gemini CLI, GitHub Copilot, Cursor, Windsurf, Roo, Kilo, Factory Droid, Goose, OpenCode, Pi, Zed, Junie,
Augment and Amp, so the installer
uses it for all of them and skips the Codex plugin when it does; Kiro, Qwen Code and Cline get their own folders.

One skill folder (`skills/inkline/`) serves every host; each host gets only the thin adapter it needs.

| Host | Install | Commands |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add sriinnu/inkline` then `claude plugin install inkline@inkline` | `/inkline:export-diagram`, `/inkline:import-*`, `/inkline:profile`, `/inkline:doctor` |
| **Codex** | `codex plugin marketplace add sriinnu/inkline` then `codex plugin add inkline@inkline` | skill only; ask in chat |
| **Pi** | `pi install git:github.com/sriinnu/inkline` | `/export-diagram`, `/import-mermaid`, `/import-drawio`, `/import-excalidraw`, `/import-tldraw`, `/import-visio`, `/import-structurizr`, `/import-bpmn`, `/import-plantuml`, `/import-dot`, `/import-infra`, `/import-schema`, `/import-ci`, `/import-api`, `/diff`, `/profile`, `/doctor` |
| **OpenChamber / OpenCode** | `python scripts/install-skill.py opencode` | skill only; ask in chat |
| **ribhu** | `/skills add sriinnu/inkline --skill inkline` inside ribhu, or `python scripts/install-skill.py ribhu` then `/skills allow inkline` | `/inkline-export`, `/inkline-import-*`, `/inkline-profile`, `/inkline-doctor` |
| **Kiro / Qwen Code / Cline** | `python scripts/install-skill.py kiro` (or `qwen`, `cline`) | skill only |
| **Anything that reads `~/.agents/skills`** (Gemini CLI, Copilot, Cursor, Windsurf, …) | `python scripts/install-skill.py agents` | skill only |

`install-skill.py` copies by default; add `--link` to link a checkout so edits apply live, and `--uninstall` to remove.
It only ever replaces a previous Inkline install. Install each host from one route: OpenCode, for example, also scans
`~/.agents/skills`, so `opencode` plus `agents` would list the skill twice.

### Where each adapter lives

| Path | Used by |
|---|---|
| `.claude-plugin/` + `commands/` | Claude Code |
| `.codex-plugin/` + `.agents/plugins/marketplace.json` | Codex |
| `prompts/` (+ `skills/` by convention) | Pi |
| `hosts/ribhu/extensions/*.json` | ribhu slash commands |

## Use

Just ask: *"draw an architecture diagram of the order service"*, *"sequence diagram of our OAuth login"*,
*"Gantt for the Q1 roadmap"*. The `inkline` skill picks the right type and layout.

| Command | What it does |
|---|---|
| `/inkline:export-diagram <file.html>` | Export a diagram to `.svg`, `.png`, `.pdf` or a `.pptx` deck, or editable Mermaid (`--mermaid`) and draw.io (`--drawio`); `--embed=<site>` prints doc-site embed code |
| `/inkline:import-mermaid` | Redraw Mermaid source as an Inkline diagram |
| `/inkline:import-drawio` | Redraw a `.drawio` file |
| `/inkline:import-excalidraw` | Redraw an `.excalidraw` board |
| `/inkline:import-tldraw` | Redraw a tldraw `.tldr` board (`--page` picks pages) |
| `/inkline:import-visio` | Redraw a Visio `.vsdx` drawing (`--page` picks pages; re-save legacy `.vsd` first) |
| `/inkline:import-structurizr` | Redraw a Structurizr DSL or workspace JSON model, one diagram per view (C4 views as architecture, deployment as deployment, dynamic as sequence) |
| `/inkline:import-bpmn` | Redraw a BPMN 2.0 process or collaboration (pools and lanes as a swimlane, a single process as a flowchart) |
| `/inkline:import-plantuml` | Redraw PlantUML (sequence, class, component, deployment, state, activity, C4, mindmap) as an Inkline diagram |
| `/inkline:import-dot` | Redraw a Graphviz DOT graph as an Inkline architecture, dependency or flowchart diagram |
| `/inkline:import-schema` | Redraw SQL DDL (Postgres, MySQL, SQLite), a Prisma schema or dbt lineage as a database schema, ER or data-flow diagram |
| `/inkline:import-ci` | Redraw GitHub Actions workflows as a job dependency pipeline (jobs, `needs`, reusable workflows) |
| `/inkline:import-api` | Redraw an OpenAPI, Swagger or AsyncAPI spec as an architecture diagram, or a call-flow sequence |
| `/inkline:import-infra` | Redraw Docker Compose, Kubernetes, Terraform or CloudFormation as an architecture or deployment diagram |
| `/inkline:diff <before> <after>` | Compare two diagrams, sources, or git revisions as an architecture delta |
| `/inkline:profile` | Save, load or switch brand profiles (per client or project) |
| `/inkline:doctor` | Check that the environment is ready |
| `/inkline:from-repo [path] [focus]` | Map a repository and draw an overview + detail diagram set |

**58 types:** architecture, architecture delta, flowchart, sequence, state machine, ER, DB schema, UML class,
timeline, Gantt, swimlane, kanban, user journey, service blueprint, section, story map, deployment, dependency graph, data flow, medallion,
layer stack, exploded axonometric, axonometric plan, tree, org chart, nested, Venn, quadrant, pyramid/funnel,
radar, polar, bar, dumbbell, waterfall, line, slopegraph, ridgeline, streamgraph, bump, scatter, bubble,
beeswarm, heatmap, treemap, marimekko, Sankey, fishbone, Wardley map, trace waterfall, event model, bowtie,
distribution, causal loop, flame graph, schematic map, value stream map, P&ID, electrical single-line, fan chart,
quantum circuit, and more.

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

## How Inkline picks a diagram

Agents don't read all 58 type references. `skills/inkline/scripts/pick_type.py "<request>"` scores the request against a
curated catalog (`references/catalog.json`: keywords per type, behavior patterns and domain variants, plus terms
generated from each reference) and names the 2–3 files to load. When it isn't confident it says so, and the agent reads
the one-page `references/catalog.md` instead. Routing is measured on two independent, frozen request sets
(`scripts/fixtures/pick-type-blind2.json` and `blind3.json`, the second in four languages): the first pick is right
for **68% and 71%**, and **93–94% when the router is confident**. About half of requests fall below the
confidence bar, and for those the agent reads the catalog page.

**Industrial pack:** UNS / MQTT topic tree, Purdue / ISA-95 levels, ISA-18.2 alarm lifecycle
([`pack-industrial.md`](skills/inkline/references/pack-industrial.md)).

## Make it yours

- **Restyle:** every color and font lives in [`skills/inkline/references/style-guide.md`](skills/inkline/references/style-guide.md). Change it there, then run `python scripts/verify-contrast.py`.
- **Per-client looks:** use `/inkline:profile` instead of editing the default.
- **Better routing:** add trigger phrases to `skills/inkline/references/catalog.json`, run `python scripts/build-catalog.py`, then `python scripts/test-pick-type.py`. Never tune on `pick-type-blind2.json`; it is the honest score.
- **Draw in code:** `skills/inkline/scripts/inkline_draw.py` (see its docstring) enforces the connector rules and writes light, dark or auto-theme files.
- **New diagram type:** add `skills/inkline/references/type-<name>.md` (layout rules) and `skills/inkline/assets/example-<name>.html` (a reference rendering), then add it to `skills/inkline/references/catalog.json` and run `python scripts/build-catalog.py`. Copy an existing type as a starting point.

## Develop

Python 3.10+, standard library only. Every check lives in `scripts/`, and one command runs them all; CI runs the same
command on every push and pull request (`.github/workflows/checks.yml`):

```bash
python scripts/run-all.py          # every verify, test and lint script (-k <name> to filter, --list to preview)
claude plugin validate .
python scripts/package-skill.py   # dist/inkline-skill.zip for Claude chat (Settings → Capabilities → Skills)
```

Architecture decisions are recorded in [`docs/adr/`](docs/adr/). To contribute, read [CONTRIBUTING.md](CONTRIBUTING.md); everyone follows the [code of conduct](CODE_OF_CONDUCT.md).

## License

MIT, see [LICENSE](LICENSE). Inkline grew out of Cathryn Lavery's MIT-licensed diagram-design; third-party
notices are in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
