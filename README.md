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
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots/flowchart-threads-dark.png">
    <img src="docs/assets/screenshots/flowchart-threads.png" alt="Counted flowchart: 32 requests drawn as 32 lines, of which 19 go to the assistant, 9 to support and 4 to a manager" width="760">
  </picture>
  <br><em>"32 requests came in. Show who answered them." One line is one request, so you can count them.</em>
</p>

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/assets/screenshots/sequence.png" alt="Sequence diagram of borrowing a book: a reader, a kiosk, the catalogue and a mail receipt nobody waits for"><br><b>Sequence</b></td>
    <td align="center" width="33%"><img src="docs/assets/screenshots/service-blueprint.png" alt="Service blueprint of buying new glasses, with a recut lens below the line of visibility"><br><b>Service blueprint</b></td>
    <td align="center" width="33%"><img src="docs/assets/screenshots/sankey.png" alt="Sankey diagram of a house's electricity for a year, from grid and roof to warm rooms, kilometres and lost heat"><br><b>Sankey</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/screenshots/wardley.png" alt="Wardley map of what a village radio station stands on, from listeners down to electricity"><br><b>Wardley map</b></td>
    <td align="center"><img src="docs/assets/screenshots/axonometric-plan.png" alt="Axonometric floor plan of a branch library with the reading room highlighted"><br><b>Axonometric plan</b></td>
    <td align="center"><img src="docs/assets/screenshots/journey.png" alt="Patient journey with a bad knee over five stages, with a mood curve that is lowest at home"><br><b>User journey</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/screenshots/value-stream.png" alt="Value stream map: working steps as solid blocks and the waits between them as threads on one time axis"><br><b>Value stream map</b></td>
    <td align="center"><img src="docs/assets/screenshots/bowtie.png" alt="Bowtie: 25 attempts end at the barrier that stopped them, and 2 become leaks"><br><b>Bowtie</b></td>
    <td align="center"><img src="docs/assets/screenshots/multi-agent.png" alt="Multi-agent topology: six tasks go to three agents, meet in one branch, and a reviewer sends one back"><br><b>Multi-agent topology</b></td>
  </tr>
</table>

<p align="center">In the last row, one line is one real item too.<br>58 types and 35 patterns in all: see them in the <a href="https://github.com/sriinnu/inkline/wiki/Gallery">gallery</a>.</p>

## Install

One command installs Inkline into every coding agent it finds on your machine:

```bash
curl -fsSL https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python3 - install
```

On Windows PowerShell:

```powershell
irm https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python - install
```

Start a new session in your agent and ask for a diagram. To update later, run the same command with `update` in place of `install`.

- **Only one agent:** add its name, for example `install claude` or `install agents`. Add `--dry-run` to see the commands first.
- **From a clone:** `python3 scripts/install.py` shows which agents you have and where Inkline is installed.
- **No Python:** `npx skills add sriinnu/inkline -g -s inkline` installs the skill without the slash commands. Import and export still need Python.
- **Agent not listed below, or one project only:** see [any other agent](docs/getting-started.md#any-other-agent) and [one project only](docs/getting-started.md#one-project-only).

Each agent's steps, checks, updates and removal are in **[docs/getting-started.md](docs/getting-started.md)**.

| Host | Install | Commands |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add sriinnu/inkline` then `claude plugin install inkline@inkline` | `/inkline:export-diagram`, `/inkline:import-*`, `/inkline:from-repo`, `/inkline:diff`, `/inkline:profile`, `/inkline:doctor` |
| **Codex** | `codex plugin marketplace add sriinnu/inkline` then `codex plugin add inkline@inkline` | skill only; ask in chat |
| **Pi** | `pi install git:github.com/sriinnu/inkline` | `/export-diagram`, `/import-mermaid`, `/import-drawio`, `/import-excalidraw`, `/import-tldraw`, `/import-visio`, `/import-structurizr`, `/import-bpmn`, `/import-plantuml`, `/import-dot`, `/import-infra`, `/import-schema`, `/import-ci`, `/import-api`, `/from-repo`, `/diff`, `/profile`, `/doctor` |
| **ribhu** | `/skills add sriinnu/inkline --skill inkline` inside ribhu, or `install.py install ribhu` then `/skills allow inkline` | `/inkline-export`, `/inkline-import-*`, `/inkline-from-repo`, `/inkline-diff`, `/inkline-profile`, `/inkline-doctor` |
| **Cursor, GitHub Copilot, Gemini CLI, Windsurf, Roo Code, Kilo, Factory Droid, Goose, Zed, Junie, Augment, Amp** | `install.py install agents`: one copy in `~/.agents/skills`, which they all read | skill only; ask in chat |
| **OpenCode / OpenChamber, Kiro, Qwen Code, Cline** | `install.py install opencode` (or `kiro`, `qwen`, `cline`) | skill only; ask in chat |
| **claude.ai** (chat and Cowork) | upload a zip: [steps](docs/getting-started.md#claudeai-chat-and-cowork) | skill only; ask in chat |

`install.py` in the table is `python3 scripts/install.py` in a clone, or the piped command above. Use one route for each agent, or it lists the skill twice.
Codex, OpenCode, Pi and Qwen Code also read `~/.agents/skills`.

One skill folder (`skills/inkline/`) serves every host, and each host gets only the thin adapter it needs. To work on Inkline itself,
add `--link`: the folder-based agents then use your clone, so edits apply at once.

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

**35 patterns** put a behaviour on top of a type: threat model, RAG pipeline, incident timeline, multi-agent topology,
agent permissions, safety case, SBOM exposure and more ([`semantic-patterns.md`](skills/inkline/references/semantic-patterns.md)).

**Counted flows:** give the numbers ("32 requests, 4 need a manager") and Inkline can draw one line for each real item
([`primitive-threads.md`](skills/inkline/references/primitive-threads.md)).

**Icons:** fifty of our own for servers, queues, pods, files and the like, plus the logos of common tools
([`primitive-icons.md`](skills/inkline/references/primitive-icons.md)).

## The Inkline look

| Token | Light | Dark | Role |
|---|---|---|---|
| `paper` | `#f7f5f0` drafting-paper | `#1b2733` | Background |
| `ink` | `#1b2733` blueprint-ink | `#f7f5f0` | Text and primary strokes |
| `muted` | `#475a6b` slate | `#c3c8cc` | Secondary text, arrows |
| `accent` | `#0d7a6a` teal-ink | `#4cc4ad` | The one focal element |
| `link` | `#3b4fb8` | `#8b9cf0` | External / API calls |

Type: **Fraunces** for titles, **IBM Plex Sans** for labels, **Paper Mono** for technical detail.
One accent color, on one or two elements, hairline rules, generous whitespace.

## How Inkline picks a diagram

Agents don't read all 58 type references. `skills/inkline/scripts/pick_type.py "<request>"` scores the request against a
curated catalog (`references/catalog.json`: keywords per type, behavior patterns and domain variants, plus terms
generated from each reference) and names the 2–3 files to load. When it isn't confident it says so, and the agent reads
the one-page `references/catalog.md` instead. Routing is measured on two independent, frozen request sets
(`scripts/fixtures/pick-type-blind2.json` and `blind3.json`, the second in four languages): the first pick is right
for **73% of both**, and **94% when the router is confident**. About half of requests fall below the
confidence bar, and for those the agent reads the catalog page.

**Industrial pack:** UNS / MQTT topic tree, Purdue / ISA-95 levels, ISA-18.2 alarm lifecycle
([`pack-industrial.md`](skills/inkline/references/pack-industrial.md)).

## Make it yours

- **Restyle:** every color and font lives in [`skills/inkline/references/style-guide.md`](skills/inkline/references/style-guide.md). Change it there, then run `python scripts/verify-contrast.py`.
- **Per-client looks:** use `/inkline:profile` instead of editing the default.
- **Better routing:** add trigger phrases to `skills/inkline/references/catalog.json`, run `python scripts/build-catalog.py`, then `python scripts/test-pick-type.py`. Never tune on `pick-type-blind2.json` or `pick-type-blind3.json`; they are the honest score.
- **Draw in code:** `skills/inkline/scripts/inkline_draw.py` (see its docstring) enforces the connector rules and writes light, dark or auto-theme files.
- **New diagram type or pattern:** [`AGENTS.md`](AGENTS.md) lists every file it needs. Copy an existing type as a starting point, and run `python scripts/build-catalog.py` after you change the catalog.

## Develop

Python 3.10+, standard library only. Every check lives in `scripts/`, and one command runs them all; CI runs the same
command on every pull request and every push to `main` (`.github/workflows/checks.yml`):

```bash
python scripts/run-all.py          # every verify, test and lint script (-k <name> to filter, --list to preview)
claude plugin validate .
python scripts/package-skill.py   # dist/inkline-skill.zip for Claude chat (Settings → Capabilities → Skills)
```

What changed in each release is in [CHANGELOG.md](CHANGELOG.md). Architecture decisions are recorded in [`docs/adr/`](docs/adr/). To contribute, read [CONTRIBUTING.md](CONTRIBUTING.md); everyone follows the [code of conduct](CODE_OF_CONDUCT.md).

## License

MIT, see [LICENSE](LICENSE). Inkline grew out of Cathryn Lavery's MIT-licensed diagram-design; third-party
notices are in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
