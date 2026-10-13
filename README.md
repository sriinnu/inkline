<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-light.svg">
    <img src="assets/logo.svg" alt="Inkline logo" width="112">
  </picture>
</p>

<h1 align="center">Inkline</h1>

<p align="center"><em>Diagrams drawn in one confident line.</em></p>

<p align="center"><strong>New here?</strong> Start with <a href="docs/getting-started.md">Getting started</a>: install for your agent, first diagram, export, update. The <a href="https://github.com/sriinnu/inkline/wiki">wiki</a> covers diagram types, export, brand profiles, troubleshooting and contributing.</p>

Inkline is a diagram skill for Claude Code, Codex, Pi, OpenChamber/OpenCode and ribhu. It turns a plain-language description into an editorial diagram: a single
self-contained HTML file with inline SVG, exportable to SVG or PNG, always in the same house style.

## Install

Step-by-step per agent, with checks, updates and troubleshooting: **[docs/getting-started.md](docs/getting-started.md)**. Quick reference:

**Fastest:** one command installs Inkline into every agent it finds on this machine, each through its own route:

```bash
python3 scripts/install.py                 # status: which agents you have, where Inkline is installed
python3 scripts/install.py install         # install everywhere (or name agents: install codex ribhu)
python3 scripts/install.py update          # later, update everywhere
```

No checkout? Pipe it straight from GitHub (needs `gh auth login`, because the repo is private):

```bash
gh api -H "Accept: application/vnd.github.raw" repos/sriinnu/inkline/contents/scripts/install.py | python3 - install
```

One skill folder (`skills/inkline/`) serves every host; each host gets only the thin adapter it needs.
The repo is private, so the installing machine needs GitHub access to `sriinnu/inkline` (for example `gh auth login`).

| Host | Install | Commands |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add sriinnu/inkline` then `claude plugin install inkline@inkline` | `/inkline:export-diagram`, `/inkline:import-*`, `/inkline:profile`, `/inkline:doctor` |
| **Codex** | `codex plugin marketplace add sriinnu/inkline` then `codex plugin add inkline@inkline` | skill only; ask in chat |
| **Pi** | `pi install git:github.com/sriinnu/inkline` | `/export-diagram`, `/import-mermaid`, `/import-drawio`, `/import-excalidraw`, `/profile`, `/doctor` |
| **OpenChamber / OpenCode** | `python scripts/install-skill.py opencode` | skill only; ask in chat |
| **ribhu** | `/skills add sriinnu/inkline --skill inkline` inside ribhu, or `python scripts/install-skill.py ribhu` then `/skills allow inkline` | `/inkline-export`, `/inkline-import-*`, `/inkline-profile`, `/inkline-doctor` |
| **Anything that reads `~/.agents/skills`** (Cursor, Cline, …) | `python scripts/install-skill.py agents` | skill only |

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
| `/inkline:export-diagram <file.html>` | Export a diagram to `.svg` and/or `.png` |
| `/inkline:import-mermaid` | Redraw Mermaid source as an Inkline diagram |
| `/inkline:import-drawio` | Redraw a `.drawio` file |
| `/inkline:import-excalidraw` | Redraw an `.excalidraw` board |
| `/inkline:profile` | Save, load or switch brand profiles (per client or project) |
| `/inkline:doctor` | Check that the environment is ready |
| `/inkline:from-repo [path] [focus]` | Map a repository and draw an overview + detail diagram set |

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

## How Inkline picks a diagram

Agents don't read all 44 type references. `skills/inkline/scripts/pick_type.py "<request>"` scores the request against a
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

Architecture decisions are recorded in [`docs/adr/`](docs/adr/). The full contributor guide is on the [wiki](https://github.com/sriinnu/inkline/wiki/Contributing).

## License

MIT, see [LICENSE](LICENSE). Inkline grew out of Cathryn Lavery's MIT-licensed diagram-design; third-party
notices are in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
