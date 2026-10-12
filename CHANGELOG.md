# Changelog

All notable changes to Inkline are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
