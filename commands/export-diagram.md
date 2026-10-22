---
description: Export a inkline HTML file to .svg and .png next to the source
argument-hint: <html-file> [--svg-only|--png-only] [--scale=N] [--output=<path>] [--registry] [--pdf] [--pptx[=<deck.pptx>]] [--carousel[=<preset>]] [--mermaid[=<file.mmd>]] [--drawio[=<file.drawio>]] [--embed=<site>]
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - Glob
---

Export the diagram HTML at `$1` to `.svg` and/or `.png`, following the procedure documented in [`skills/inkline/references/export.md`](../skills/inkline/references/export.md). Treat that reference as the source of truth — don't reimplement the logic here. For SVG output, prefer running the packaged helper at `skills/inkline/scripts/export_svg.py` when available (it implements the CSS carry-forward and defs ID namespacing steps). If `--registry` is present, also follow [`skills/inkline/references/export-registry.md`](../skills/inkline/references/export-registry.md) to emit the metadata sidecar — a separate procedure from the SVG/PNG rasterization above.

Full argument string: `$ARGUMENTS`

## Defaults

- **With no format flags, or with `--svg-only`/`--png-only`/`--scale`/`--output` but no `--registry`:** produce **both** `.svg` and `.png` next to the source (e.g. `diagram.html` → `diagram.svg` + `diagram.png`).
- PNG renders at `device_scale_factor=2`.
- **`--mermaid` and/or `--drawio` without `--svg-only`/`--png-only`** produce only those files, like `--registry`; add an image flag to get an image as well.
- **`--registry` given by itself, with neither `--svg-only` nor `--png-only` also present, produces *only* the registry JSON.** The SVG/PNG defaults above do not also apply, and Playwright is never required for a registry-only call. To get an image alongside the registry, add `--svg-only` and/or `--png-only` explicitly.

## Flags

- `--svg-only` — emit only the SVG. Skip Playwright entirely.
- `--png-only` — emit only the PNG.
- `--scale=1` / `--scale=2` / `--scale=3` — override the PNG device scale factor. Default `2`.
- `--output=<path>` — override the output base path; the format extension is appended. Applies to both formats when both are produced.
- `--registry` — emit `<basename>.registry.json`, a metadata sidecar of every block's `data-block-*` attributes. Follows [`skills/inkline/references/export-registry.md`](../skills/inkline/references/export-registry.md), a procedure independent of the SVG/PNG rasterization above — it never needs Playwright. Used alone (see Defaults), it is the *only* output produced. Combine with `--svg-only` and/or `--png-only` to also produce an image in the same call.
- `--pdf` — also emit `<basename>.pdf`, a vector page the size of the viewBox, via the skill's `scripts/export_pdf.py` (needs Playwright, like PNG).
- `--pptx[=<deck.pptx>]` — also package the SVG and PNG into a one-slide deck (default `<basename>.pptx`) via `scripts/export_pptx.py`. It needs both images, so it cannot be combined with `--svg-only`/`--png-only`.
- `--carousel[=<preset>]` — emit PNG slides plus one PDF via the skill's `scripts/export_carousel.py` (preset `social-square` by default, or `social-portrait`, `social-story`, `video-thumbnail`; needs Playwright). Several html files give one slide each; one file needs `data-step` markers. See `export.md` § Carousel export procedure.
- `--mermaid[=<file.mmd>]` — also emit editable Mermaid source (default `<basename>.mmd`) via the skill's `scripts/export_mermaid.py`. Node-and-connector diagrams become a `flowchart`, lifeline diagrams a `sequenceDiagram`; Mermaid re-lays it out. Never needs Playwright.
- `--drawio[=<file.drawio>]` — also emit an editable draw.io file (default `<basename>.drawio`) via `scripts/export_drawio.py`, keeping Inkline's layout and colors. Never needs Playwright.
- `--embed=<site>` — after exporting, print paste-ready embed code for `github`, `mkdocs`, `docusaurus`, `starlight`, `astro`, `vitepress`, `notion` or `confluence`, following `references/embed.md`.

## Required behaviour

1. **No source path provided** → ask the user which `.html` file to export. Don't guess.
2. **Source is `assets/index.html`** (the gallery, multiple SVGs in one file) → refuse and ask which specific diagram file. Per the reference's edge-case section.
3. **Source has no `<svg>` block** → refuse and tell the user; don't write anything.
4. **PNG requested but Playwright not installed** → surface the install instruction from the reference verbatim and stop. Do **not** auto-install.
5. **PNG requested with `--scale` outside {1,2,3}** → reject; valid values are 1, 2, 3.
6. **`--registry` requested but source has no `data-block-id` attributes** → refuse and tell the user; don't emit an empty or partial registry file. Per the export-registry reference's edge-case section.
7. **`--registry` is the only flag given** (no `--svg-only`/`--png-only`) → emit only the registry JSON. Do not also produce SVG/PNG, and do not check for Playwright — a registry-only call must succeed on a host that doesn't have it installed at all.
8. **`--mermaid`/`--drawio` source has no node-and-connector structure** (a chart, timeline or map: the script exits 2) → tell the user, relay the one-line reason, and offer SVG/PNG instead. Relay every `not exported:` line the script prints.

After producing the outputs, report the file paths and sizes back to the user.
