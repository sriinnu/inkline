---
description: Export a inkline HTML file to SVG and PNG
argument-hint: "<html-file> [--svg-only|--png-only] [--scale=N] [--output=<path>] [--registry] [--pdf] [--pptx[=<deck.pptx>]] [--carousel[=<preset>]] [--mermaid[=<file.mmd>]] [--drawio[=<file.drawio>]] [--embed=<site>]"
---

Export diagram HTML at `$1` to `.svg` or `.png`. Locate available `inkline` skill using its `SKILL.md` path advertised by Pi. Read that `SKILL.md`, then read `references/export.md` relative to its directory. Treat that reference as source of truth. For SVG output, prefer `scripts/export_svg.py` relative to the skill directory when available. Do not assume the package lives under the current working directory. If `--registry` is present, also read `references/export-registry.md` relative to the same directory and follow it to emit the metadata sidecar — a separate procedure from the SVG/PNG rasterization above.

Full argument string: `$ARGUMENTS`

## Defaults

- With no format flags, or with `--svg-only`/`--png-only`/`--scale`/`--output` but no `--registry`: produce both `.svg` and `.png` next to source (for example, `diagram.html` → `diagram.svg` + `diagram.png`).
- Render PNG at `device_scale_factor=2`.
- `--mermaid` and/or `--drawio` without `--svg-only`/`--png-only` produce only those files, like `--registry`.
- `--registry` given alone, with neither `--svg-only` nor `--png-only` also present, produces only the registry JSON — the SVG/PNG defaults above do not apply, and Playwright is never required. Add `--svg-only` and/or `--png-only` explicitly to also get an image.

## Flags

- `--svg-only` — emit SVG only. Skip Playwright.
- `--png-only` — emit PNG only.
- `--scale=1`, `--scale=2`, or `--scale=3` — override PNG device scale factor.
- `--output=<path>` — override output base path; append format extension.
- `--registry` — emit `<basename>.registry.json`, a metadata sidecar of every block's `data-block-*` attributes. Never needs Playwright. Used alone (see Defaults) it is the only output; combine with `--svg-only` and/or `--png-only` to also produce an image.
- `--pdf` — also emit `<basename>.pdf`, a vector page the size of the viewBox, via the skill's `scripts/export_pdf.py` (needs Playwright, like PNG).
- `--pptx[=<deck.pptx>]` — also package the SVG and PNG into a one-slide deck (default `<basename>.pptx`) via `scripts/export_pptx.py`. It needs both images, so it cannot be combined with `--svg-only`/`--png-only`.
- `--carousel[=<preset>]` — emit PNG slides plus one PDF via the skill's `scripts/export_carousel.py` (preset `social-square` by default, or `social-portrait`, `social-story`, `video-thumbnail`; needs Playwright). Several html files give one slide each; one file needs `data-step` markers. See `export.md` § Carousel export procedure.
- `--mermaid[=<file.mmd>]` — also emit editable Mermaid source (default `<basename>.mmd`) via the skill's `scripts/export_mermaid.py`. Node-and-connector diagrams become a `flowchart`, lifeline diagrams a `sequenceDiagram`; Mermaid re-lays it out. Never needs Playwright.
- `--drawio[=<file.drawio>]` — also emit an editable draw.io file (default `<basename>.drawio`) via `scripts/export_drawio.py`, keeping Inkline's layout and colors. Never needs Playwright.
- `--embed=<site>` — after exporting, print paste-ready embed code for `github`, `mkdocs`, `docusaurus`, `starlight`, `astro`, `vitepress`, `notion` or `confluence`, following `references/embed.md`.

## Required behavior

1. No source path → ask user which `.html` file to export. Do not guess.
2. Source is `assets/index.html` → refuse; ask for specific diagram file.
3. Source lacks `<svg>` → refuse; write nothing.
4. PNG requested without Playwright → show install instruction from reference verbatim; stop. Do not auto-install.
5. `--scale` outside {1, 2, 3} → reject.
6. Both `--svg-only` and `--png-only` supplied → reject them as mutually exclusive.
7. `--registry` requested but source has no `data-block-id` attributes → refuse; write nothing. Per the export-registry reference's edge-case section.
8. `--registry` is the only flag given (no `--svg-only`/`--png-only`) → emit only the registry JSON; do not also produce SVG/PNG and do not check for Playwright.
9. `--mermaid`/`--drawio` on a diagram without node-and-connector structure (script exits 2) → relay the one-line reason; offer SVG/PNG. Relay every `not exported:` line.

After export, report output paths plus sizes.
