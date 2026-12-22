---
description: Export an Inkline HTML file to .svg and .png next to the source
argument-hint: <html-file> [--svg-only|--png-only] [--scale=N] [--output=<path>] [--registry] [--pdf] [--pptx[=<deck.pptx>]] [--carousel[=<preset>]] [--mermaid[=<file.mmd>]] [--drawio[=<file.drawio>]] [--embed=<site>]
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - Glob
---

Export the diagram at `$1`.

Follow [`export.md`](../skills/inkline/references/export.md); do not rebuild its steps here. For SVG, run `skills/inkline/scripts/export_svg.py` when it is there, because it carries the page CSS into the file and namespaces the `<defs>` ids. With `--registry`, also follow [`export-registry.md`](../skills/inkline/references/export-registry.md), which is a separate job from drawing images.

Arguments as typed: `$ARGUMENTS`

## Which files to write

| Flag | What it writes |
|---|---|
| none | `.svg` and `.png` beside the source |
| `--svg-only` | the SVG alone; Playwright is not used |
| `--png-only` | the PNG alone |
| `--scale=1\|2\|3` | changes the PNG device scale factor (default 2) |
| `--output=<path>` | changes the base path; each format adds its extension |
| `--registry` | `<basename>.registry.json`, the `data-block-*` record of every block; no Playwright |
| `--pdf` | also `<basename>.pdf`, one vector page the size of the viewBox, with `scripts/export_pdf.py` (needs Playwright) |
| `--pptx[=<deck.pptx>]` | also a one-slide deck with `scripts/export_pptx.py`; it uses the SVG and the PNG, so it excludes `--svg-only` and `--png-only` |
| `--carousel[=<preset>]` | PNG slides and one PDF with `scripts/export_carousel.py` (needs Playwright). Presets: `social-square` (default), `social-portrait`, `social-story`, `video-thumbnail`, `social-og`. Several HTML files give one slide each; a single file needs `data-step` markers |
| `--mermaid[=<file.mmd>]` | editable Mermaid with `scripts/export_mermaid.py`; node diagrams become a `flowchart`, lifeline diagrams a `sequenceDiagram`, and Mermaid chooses the layout; no Playwright |
| `--drawio[=<file.drawio>]` | editable draw.io with `scripts/export_drawio.py`, with layout and colours kept; no Playwright |
| `--embed=<site>` | prints paste-ready code for `github`, `mkdocs`, `docusaurus`, `starlight`, `astro`, `vitepress`, `notion` or `confluence`, per `references/embed.md` |

`--registry`, `--mermaid` and `--drawio` replace the default pair: without `--svg-only` or `--png-only`, only the files they name are written. A call with `--registry` and no image flag must succeed on a machine that has no Playwright, so do not check for it.

## Stop or refuse

1. No source path: ask which `.html` file. Do not guess.
2. The source is `assets/index.html` (a gallery with many SVGs): refuse and ask for one diagram file.
3. The source has no `<svg>`: refuse and write nothing.
4. A PNG is wanted and Playwright is missing: show the install line from `export.md` word for word and stop. Never install it yourself.
5. `--scale` other than 1, 2 or 3: reject it.
6. Both `--svg-only` and `--png-only`: reject them, they exclude each other.
7. `--registry` and the source has no `data-block-id`: refuse. Write no empty or partial registry.
8. `--mermaid` or `--drawio` exits 2 because there are no nodes and connectors (a chart, timeline or map): give the one-line reason and offer SVG or PNG. Always pass on every `not exported:` line.

At the end, report each output path and its size.
