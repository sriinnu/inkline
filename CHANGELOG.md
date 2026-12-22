# Changelog

All notable changes to Inkline are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.6.0] - 2026-12-22

Inkline now draws 58 types of diagram and knows 35 patterns, with new ones for AI agents, safety, compliance and industry. Every example is redrawn, and the generic icons are our own.

**If you are upgrading:**

- Animated pages made from the old `template-motion.html` need the new motion controller copied in, or the checks reject them.
- Pages with web fonts now also load Paper Mono from `cdn.jsdelivr.net`. Allow that address if your network or content security policy blocks it.
- The named exploded and axonometric-plan examples, such as `example-exploded-phone.html`, are replaced by new ones, so links to them break.

### Added

- **Twelve visual types** (47–58): trace waterfall, event model, bowtie, distribution, causal loop, flame graph, schematic map, value stream map, P&ID, electrical single-line, fan chart, and quantum circuit. Each ships light, dark and full examples, a gallery tab and a data contract. See ADR 0018.
- **Sixteen semantic patterns** (20–35), each with a gallery example: multi-agent topology, agent tool and permission map, context window budget, agent attack path, eval frontier, attack tree / fault tree, causal DAG, AI system dossier, supply chain / SBOM exposure, digital product passport, safety case (GSN), content provenance (C2PA), post-quantum migration, autonomy ladder, digital twin sync, robot cell layout.
- **Threads**, a primitive for flows that were counted: one line is one real item, and slim posts replace boxes (`primitive-threads.md`, ADR 0019). Value stream and bowtie are drawn with it, the multi-agent example uses it, and Flowchart gets a counted example in light, dark and full. `inkline_draw.py` gains `bundle()`, `dots()`, `post()` and `numeral()`.
- `verify-type-contracts.py` recomputes the twelve types and the thread figures from their declared data, and compares the printed numbers, the drawn shapes and the budgets with them. Its test breaks a drawing for every check and fails when a check has never been seen failing.
- Routing tests for everyday requests that share a word with a specialist type ("architecture of our forecast service").
- `AGENTS.md` and `CLAUDE.md`: working rules for coding agents in this repository.
- `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), issue templates for bugs and feature requests, and a pull request template.

### Changed

- **The fifty generic icons are our own.** Server, database, queue, pod and the rest are now drawn for Inkline: a thin line and one solid part. They replace the Tabler icons under the same names, and the sources are in `scripts/icons/`.
- **Hop, Pentaho, Dagster, SAS and Stata are name tiles**, the first two letters in a box, under the same names. Their logos came from websites and we could not confirm that we may redistribute them. `build-icons.py` no longer accepts a logo by web address. The other brand logos are unchanged.
- **Every example has been redrawn** with subjects of our own: a parcel locker, a repair café, a village radio station. The page around the drawing is new, and `scripts/pageshell.py` keeps all of them the same. Exploded and axonometric-plan examples have new file names.
- **Paper Mono** replaces IBM Plex Mono for technical text. It loads from one pinned jsDelivr address, so a page with web fonts now also contacts `cdn.jsdelivr.net`. `--offline` fails until that `@font-face` is removed too. IBM Plex Mono stays as the second family for Cyrillic.
- The type references, guides, importers, exporters, verifiers and tests have been rewritten in our own words and structure. The credit for the project Inkline began from is unchanged in `LICENSE`, `THIRD_PARTY_LICENSES.md` and the README.
- The gallery (`assets/index.html`) is a searchable index beside one open drawing. `scripts/build-gallery.py` builds it from the catalog.
- The motion controller in `template-motion.html` was rewritten. Copy it again into any animated page you made from the old template, or the checks will reject the page.
- The high-level banner uses three steps from the palette, so no example needs an exception in `lint-skin.py`.
- The checks and import tools exit with status 2 for a file they cannot read.
- `run-all.py` also checks that the gallery and the example pages match their builders.
- Specialist examples (P&ID, single-line, bowtie, safety case and similar) say on the page that their figures are samples.
- Install docs and `install.py` no longer assume a private repo: the no-checkout install pipes `install.py` from `raw.githubusercontent.com` with `curl` (or `irm` on Windows PowerShell). It clones with plain `git`, so it works with no `gh auth login`.
- The README and `docs/getting-started.md` start with one install command, name the route and the check for each of 21 agents, and explain how to add Inkline to any other agent or to one project.
- `SECURITY.md` names GitHub private vulnerability reporting as the way to report, and supports the latest release rather than a pinned version.
- `animation.md`: a process that repeats per item (a queue, a pipeline, a request loop) shows its repetition in the complete frame, with several items in flight and a return-edge label, instead of replaying the run with swapped IDs.

### Fixed

- `install.py install` gave OpenCode its own copy and then skipped `~/.agents/skills`, so Cursor, Gemini CLI and the others that only read that folder got nothing. OpenCode and Qwen Code now use the shared copy when one of those agents is present, as Codex already did.
- `install.py install cline` (or `kiro`, `qwen`, `opencode`, `ribhu`) refused when the agent had no command on PATH, which is normal for an editor extension. Naming the agent is now enough.
- The PNG recipe in `export.md` made pictures one pixel too wide when the drawing did not start on a whole pixel. It also accepts a scale such as 1.5.
- `--diagram` and a malformed draw.io file ended in a traceback for some input. Both now exit with status 2 and a message.
- `/inkline:export-diagram` did not say that `--svg-only` and `--png-only` exclude each other.
- `package-skill.py` refused to build the Claude chat zip once the new examples passed the 200-file limit. It now packs only the examples that `pick_type.py` can load, and `test-package-skill.py` checks the limit.
- The return arrow in the architecture example ran behind its own label. The label now sits below the line.
- README: the current routing scores, the missing `/from-repo` and `/diff` commands, and the 35 patterns.
- `SKILL.md` said "Forty-four visual types" while the catalog held 46. `verify-docs-sync.py` now checks every type and pattern count in the main documents against the catalog.
- Mermaid export (`export_mermaid.py`) failed to start on Python 3.10 and 3.11 with a `SyntaxError`: a backslash inside an f-string expression is only valid from 3.12. Inkline supports 3.10 and newer, and CI runs 3.10.
- `test-install.py` failed when the interpreter or checkout path contained "claude" (for example `~/claude/inkline`): it searched the dry-run output for the bare word. It now matches plan lines.
- `alt_text.py` read the leader from a Section's detail inset as a connection ("Payments — Fraud score"). Unlabelled plain lines in a section are now treated as layout, as they already were in a plan, blueprint or map. A drawing whose only shape text is a number no longer gets long text ("Ungrouped: 2").

## [1.5.0] - 2026-10-25

### Added

- **Section** (type 46): one path cut open like an architectural section, to scale. A grade line is the datum, storeys stack above and below it sized by a measured value, rooms that run in parallel share a floor so slack shows as headroom, and level markers, a scale bar, a title block and a lettered detail inset reconcile with the declared numbers. Ships light, dark and full examples, a blueprint-lens variant (move across the ink to see the dimensioned blueprint; no JavaScript, shut in every export), `build-section-examples.py`, `verify-section.py` with a mutation test, a gallery tab and ADR 0017.

### Fixed

- `alt_text.py` read layout strokes as connections in drawings that are not box-and-arrow graphs, so Wardley maps, journeys, axonometric plans, service blueprints and line charts got long text such as "unnamed — unnamed" or "Kitchen — Kitchen". Unlabelled shapes, unlabelled self-loops and repeated lines are now left out, as are unlabelled plain lines in a plan, blueprint or map; a drawing left with nothing named gets no long text, as charts already did. A labelled self-loop ("API Gateway → API Gateway (VERIFY RETRY)") is kept.

## [1.4.0] - 2026-10-22

### Added

- **Five semantic patterns** on existing types (the pattern count is 19; the type count stays 45): Threat model with trust boundaries and STRIDE callouts (Data flow), Now / next / later roadmap (Kanban), OKR / KPI tree (Tree), RACI matrix (DP security matrix), and Study flow for PRISMA / CONSORT (Flowchart). Each has primitives, a budget, anti-patterns and a static fallback in `semantic-patterns.md`, a routing row in SKILL.md, and catalog keywords; held-out routing scores are unchanged.
- **Social and video size presets:** `social-portrait` (1080×1350, 4:5), `social-story` (1080×1920, 9:16, with the top and bottom 250px kept clear for platform UI) and `video-thumbnail` (1280×720, with a `thumbnail` type ramp for viewing at ~320px wide), in the output-spec size and destination tables. `social-portrait` is the one viewBox exempt from the 4px grid, because feeds need exactly 4:5.
- **Carousel export:** `scripts/export_carousel.py` and a procedure in `export.md` write PNG slides at a social preset, one per input file or a progressive reveal from one diagram's `data-step` markers, plus an optional multi-page PDF for LinkedIn document carousels; `/inkline:export-diagram --carousel`. It refuses to guess a split when a diagram has no steps.
- **Alt text and text equivalents:** `scripts/alt_text.py` writes short alt text, the description and a capped structured text equivalent (zones, `A → B (label)` connections, numbered sequence messages), with `--json` and an escaped `--markdown` `<details>` block for READMEs. `embed_snippet.py` defaults its alt to the generated text and gains `--long`; `self_check.py` flags a filler `<desc>` (a repeat of the title, a placeholder, or under 20 characters).

### Fixed

- `svg_model.py` ignored `fill-opacity` on text, so on an SVG written by `export_svg.py` the faint step numerals ("01", "02") were taken as node names. Mermaid and draw.io export and alt text now read an exported SVG the same as its HTML.

## [1.3.0] - 2026-10-22

### Added

- **Mermaid import:** the legacy `stateDiagram` header parses as `stateDiagram-v2`, and 11 more grammars map onto existing types: `timeline`, `journey`, `kanban`, `sankey`, `treemap`, `radar-beta`, `xychart` (bar/line), `mindmap` (tree), the C4 family and `architecture-beta` (architecture/deployment), and `pie` (bar). Values stay inert strings in `fields`/`meta`, and lines a parser does not model go to the fidelity ledger. Fixtures: `sample-mermaid-grammars.md`, `sample-state-legacy.mmd`.
- **Infrastructure import:** `/inkline:import-infra` and `scripts/infra_extract.py` read Docker Compose, Kubernetes manifests, Terraform and CloudFormation (a file or a whole repo) into the shared import IR, with every edge marked `verified` (declared in the source) or `inferred`. They never run infrastructure tooling and never open `.env*`, keys, `*.tfstate*` or `*.tfvars`; secret-looking values are redacted, and size, depth and YAML alias limits bound the work. `/inkline:from-repo` uses it for runtime wiring. Covered by `scripts/verify-infra-import.py`.
- **Mermaid import:** `gitGraph` (branches as swimlane lanes; commits, merges, cherry-picks, tags and commit types), routed to swimlane or timeline. Mermaid's own errors (duplicate commits, unknown branches, empty merges) exit 2.
- **`/inkline:diff`** (`scripts/diagram_diff.py`): diff two Inkline HTML files, any two import sources, or git revisions (`--git REV:PATH`, read with `git cat-file` so no textconv or filter runs) into an architecture-delta digest with an added/removed/changed/moved/rewired ledger and a budget check. Covered by `scripts/verify-diagram-diff.py`.
- **Service blueprint** (type 45): customer, frontstage and backstage layers across stages, split by a line of visibility. Ships light, dark and full examples, `verify-service-blueprint.py` with a mutation test, a gallery tab and ADR 0016.
- **Semantic patterns:** ML training / serving pipeline and RAG pipeline (data flow), agent loop (loop), incident timeline / postmortem (timeline), and runbook decision flow (flowchart). The type picker routes to them.
- **Mermaid and draw.io export:** `export_mermaid.py` and `export_drawio.py` (`/inkline:export-diagram --mermaid` / `--drawio`) turn a drawn diagram back into editable source: a Mermaid `flowchart` with subgraphs or a `sequenceDiagram` with fragments and notes, or draw.io XML that keeps Inkline's layout, colors and fonts. Both read the drawing with a shared `svg_model.py`, list what they drop, and escape labels as untrusted text. `scripts/test-export-mermaid-drawio.py` round-trips 10 examples and hostile labels through both importers.
- **PDF and PowerPoint export:** `scripts/export_pdf.py` prints a diagram to a vector PDF page the size of its viewBox, with fonts embedded, in light or dark (needs Playwright, like PNG). `scripts/export_pptx.py` packages exported SVG + PNG pairs into a deck, one fitted slide each, with the title in the notes and alt text; it uses only the standard library. `/inkline:export-diagram` gains `--pdf` and `--pptx`. Covered by `scripts/test-export-pdf.py` and `scripts/test-export-pptx.py`.
- **Doc-site embeds:** `references/embed.md` and `scripts/embed_snippet.py` print paste-ready, theme-aware embed code for GitHub, MkDocs Material, Docusaurus, Starlight/Astro and VitePress, and upload instructions for Notion and Confluence. `/inkline:export-diagram --embed=<site>` prints it after exporting. Covered by `scripts/test-embed-snippet.py`.
- **tldraw import:** `/inkline:import-tldraw` reads `.tldr` (tldraw v2+): geo shapes, notes, text, frames as containers, groups, and arrows from binding records or older `boundShapeId` props. Rich text is flattened to plain text, `--page N|NAME|all` selects pages, and media, URLs and freehand strokes are counted and dropped. Covered by `scripts/verify-tldraw-import.py`.
- **Visio import:** `/inkline:import-visio` reads `.vsdx` in memory under entry-count, size and compression-ratio caps, rejects unsafe entry names and DOCTYPE/ENTITY, and never opens macros or embedded objects. Shapes, connector glue, containers and groups map to the shared IR, with `--page` support; legacy `.vsd` is refused with "save as .vsdx". Covered by `scripts/verify-visio-import.py`.
- **Structurizr import:** `/inkline:import-structurizr` reads Structurizr DSL and workspace JSON, one diagram per view: landscape, context, container and component views as architecture (scope drawn as a boundary), deployment views as deployment, dynamic views as sequence. Relationships on inner elements are lifted to what a view shows and drawn as implied. `!include`, `!script`, `!plugin`, `!docs` and `${…}` substitutions go to the fidelity ledger and are never followed or run. Covered by `scripts/verify-structurizr-import.py`.
- **BPMN import:** `/inkline:import-bpmn` reads BPMN 2.0 XML: pools and lanes (nested too) as a swimlane, a single process as a flowchart; message flows dashed, data associations dotted, default and conditional flows marked; boundary events, sub-processes, call activities and annotations kept. DOCTYPE and ENTITY declarations (XXE, entity expansion) are refused, script bodies are never output, and `import` targets are never followed. Covered by `scripts/verify-bpmn-import.py`.
- **PlantUML import:** `/inkline:import-plantuml` and `scripts/plantuml_extract.py` read `@startuml` blocks (sequence, class, component/deployment, use case, state, activity, C4-PlantUML macros) plus `@startmindmap`/`@startwbs` into the shared import IR. `!include`, `!define`, `!procedure` and other preprocessor lines are never followed or evaluated; each goes to the fidelity ledger. Covered by `scripts/verify-plantuml-import.py`.
- **Graphviz DOT import:** `/inkline:import-dot` and `scripts/dot_extract.py` read `graph`/`digraph`/`strict`, `cluster_*` subgraphs as containers, edge chains, defaults, ports, and record and HTML labels (flattened to inert text) without running Graphviz. Covered by `scripts/verify-dot-import.py`.
- **Schema import:** `/inkline:import-schema` and `scripts/schema_extract.py` read SQL DDL (PostgreSQL, MySQL/MariaDB, SQLite, including dumps and migration folders replayed in order), Prisma schemas and dbt lineage (`manifest.json`, or `ref()`/`source()` in model files) into the shared import IR. Typed columns route to the database schema type, untyped ones to ER, and dbt lineage to data flow, medallion or dependency. Relationships are `verified` when declared and `inferred` when guessed from `<name>_id` columns. It never connects to a database, runs dbt or Prisma, or renders Jinja; defaults, data rows, comments and connection URLs are never read out; `.env*`, `profiles.yml` and key files are never opened. Covered by `scripts/verify-schema-import.py`.
- **CI import:** `/inkline:import-ci` and `scripts/ci_extract.py` read GitHub Actions workflows (a file, a `.github/workflows` folder or a repo) into the shared import IR: jobs, verified `needs` edges, reusable workflows (never fetched), matrix shape and triggers. Expressions stay inert text and are never evaluated; `secrets.*` references are masked, and `env`/`with`/`run` content is counted, never read out. Covered by `scripts/verify-ci-import.py`.
- **API spec import:** `/inkline:import-api` and `scripts/api_extract.py` read OpenAPI 3.x, Swagger 2.0 and AsyncAPI 2/3 into the shared import IR: tag groups, security schemes, response links, callbacks, webhooks and channels with send/receive direction; `--view sequence` emits a call flow. Remote `$ref`s are never fetched, local ones are depth- and cycle-capped, and server credentials, examples and defaults are withheld. Covered by `scripts/verify-api-import.py`.
- `self_check.py` reports painted content that overflows an SVG's viewBox by more than 2px (ported from diagram-design).
- **More agents in the installer:** `install.py` installs into Kiro, Qwen Code and Cline folders, and reports which agents read the shared `~/.agents/skills` folder (Gemini CLI, Copilot, Cursor, Windsurf, Roo, Kilo, Factory Droid, Goose, Zed, Junie, Augment, Amp, plus Codex, OpenCode and Pi). `npx skills add sriinnu/inkline -g -s inkline` is documented as the no-Python route. Covered by `scripts/test-install.py`.

### Fixed

- Mermaid labels decode entity codes (`#59;`, `#quot;`) as inert text, and plain quoted labels keep `*x*` / `_x_` (emphasis is stripped only from markdown-string labels).
- SVG export refuses comments a browser closes early (`<!-->`, `<!--->`, `--!>`) instead of hiding the live markup after them, and keeps comment-looking text inside CSS strings (ported from diagram-design).
- draw.io import skips cells hidden with `visible="0"` (on the cell or its layer) and reports the count; `--page` with non-ASCII digits and an unwritable `--out` now exit 2 with a clear message.
- Excalidraw import: text bound to a frame or other non-shape stays a text node instead of being dropped, and very deep JSON nesting exits 2 instead of crashing.
- `install.py install` installed the Codex plugin and then skipped `~/.agents/skills` as a duplicate, so agents that only read the shared folder never got Inkline. The shared folder now wins, and the Codex plugin is skipped because Codex reads that folder too.

## [1.2.0] - 2026-10-13

### Added

- **Mermaid import:** `gantt`, `classDiagram` and `quadrantChart`, redrawn as the existing Gantt, UML class and Quadrant types. Unsupported statements in these grammars are listed in the fidelity ledger instead of dropped.
- **One installer for every agent:** `scripts/install.py` shows which agents you have and where Inkline is installed, then installs, updates or removes it through each agent's own route (Claude Code and Codex plugins, Pi package, OpenCode and ribhu skill folders). It also runs without a checkout, piped from `gh api`.
- **One command for every check:** `scripts/run-all.py` discovers every verify, test and lint script, passes the arguments each one needs, and fails loudly on a new script it cannot run. CI runs it on every push and pull request, with the render and PNG checks in a Playwright job.
- **`scripts/verify-docs-sync.py`**, which ADR 0002 and ADR 0004 named but the repo never had: the skill description must name every catalog type and stay within 1,024 characters, SKILL.md links and anchors must resolve, font URLs must agree, and versions must match.
- **A third frozen routing benchmark**, `pick-type-blind3.json`: 66 requests in English, German, Spanish and French, written by an author who never saw the catalog or the router.
- **PNG color scheme:** the export snippet takes `light` or `dark`, so an auto-theme diagram can be captured in either palette.
- Routing for pie and donut charts (drawn as sorted bars), mind maps (drawn as trees), C4 context, network diagrams, and common German diagram names; guidance for pie and mind map requests in the bar and tree references.

### Changed

- The routing test now reports top-1 accuracy and the low-confidence rate next to precision and top-3, and gates all four. Honest numbers on the two frozen sets: 68% and 71% top-1, with about half of requests below the confidence bar, so the agent falls back to `catalog.md` for them.
- The skill description names pie, mind map, C4, network diagrams and the text formats it can redraw from (PlantUML, D2, OpenAPI, Terraform, SQL DDL, CSV, JSON). SKILL.md §11 says how to handle those sources.

### Fixed

- **SVG export of 15 shipped examples:** a nested icon `<svg>` cut the root short, and comments containing `--` were not valid XML. The root is now matched by tag depth and comments are made XML-safe; every shipped example now exports, and a test exports all of them.
- **Auto-theme diagrams exported with dark colors applied unconditionally:** the dark palette lost its `@media (prefers-color-scheme: dark)` wrapper. `@media` and `@supports` blocks are now kept and scoped, so the exported SVG follows the viewer.
- A dead SKILL.md anchor to the quadrant consultant variant.
- SKILL.md metadata version now matches the plugin version.

### Security

- Icon sources in `scripts/build-icons.py` are pinned to immutable commits and an exact npm version.
- `SECURITY.md` describes how to report a vulnerability privately.

## [1.1.0] - 2026-10-12

### Added

- **Type router:** `scripts/pick_type.py` ranks a request against the curated `references/catalog.json` (keywords per type, semantic pattern and domain variant, plus terms generated from each reference) and names the only files to load. `references/catalog.md` is the no-Python fallback. Measured on an independent, frozen set: 93% precision when confident, right type in the top 3 for 83%.
- **Drawing helper:** `scripts/inkline_draw.py` builds diagrams from roles and geometry, layers them correctly, rejects diagonal connectors, places labels with the §6 gap, flags label/node overlaps, and writes `light`, `dark` or `auto` (one file that follows the viewer's color scheme).
- **`/inkline:from-repo`** (Pi `/from-repo`, ribhu `/inkline-from-repo`): map a repository with evidence marks (verified / documented / inferred) and draw an overview plus detail set.
- **Industrial pack** (`references/pack-industrial.md`): UNS / MQTT topic tree, Purdue / ISA-95 levels, ISA-18.2 alarm lifecycle, with examples built by `scripts/build-industrial-examples.py`.

### Changed

- `SKILL.md` routes type selection through the picker instead of embedding the 44-row table (~7.6k → ~6.3k tokens).

### Fixed

- Axonometric, exploded and treemap tests now pass on Windows (`python -I` import path, UTF-8 console output); the axonometric generator carried the pre-rebrand palette.

## [1.0.0] - 2026-10-12

### Added

- First Inkline release: 44 editorial diagram types as self-contained HTML/SVG, PNG/SVG export, and draw.io, Mermaid and Excalidraw import.
- Inkline skin: drafting-paper ground, blueprint-ink, a single teal-ink accent; every role clears WCAG contrast in light and dark.
- Inkline typography: Fraunces (titles, callouts), IBM Plex Sans (labels), IBM Plex Mono (technical sublabels).
- Inkline logo: a lowercase "i" whose teal dot is a diagram node and whose stem sweeps into a tapered ink line (`assets/logo.svg`, light variant `logo-light.svg`, `favicon.svg`, wordmarks).
- Hosts: Claude Code and Codex plugins, a Pi package (`prompts/`), ribhu slash-command extensions, and `scripts/install-skill.py` for OpenChamber/OpenCode, ribhu and `~/.agents/skills`.
- Commands: `/inkline:export-diagram`, `/inkline:import-drawio`, `/inkline:import-mermaid`, `/inkline:import-excalidraw`, `/inkline:profile`, `/inkline:doctor`.
