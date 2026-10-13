# Changelog

All notable changes to Inkline are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
