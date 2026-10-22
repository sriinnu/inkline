# Export to PNG / SVG

Convert a generated diagram HTML file into a portable `.svg` and/or `.png` next to it. **Manual only — never run unprompted.**

## Trigger

Load this file when:

- The user invokes `/inkline:export-diagram <html-file>` (the plugin's slash command — defined in `commands/export-diagram.md` at the repo root).
- The user asks in natural language to export, save, rasterize, convert, or download a diagram in `.svg` or `.png` form. Typical phrasings:
  - "export this as PNG"
  - "save as SVG"
  - "give me a PNG of that diagram"
  - "rasterize it"
  - "convert to png and svg"
  - "export a PDF" / "print it to PDF" (§ PDF export procedure)
  - "put these in a PowerPoint" / "make a deck of these" (§ PPTX export procedure)
  - "give me this as Mermaid" / "open it in draw.io" / "make it editable" (§ Mermaid and draw.io export procedure)

To embed an export in a docs site or README, load [embed.md](embed.md) after exporting.

The slash command is a thin wrapper that delegates here — both paths run the same procedure below.

## Scope

Both formats are **diagram-only** — just the `<svg>` node. Editorial wrappers (header, summary cards, footer in `-full` variants) are intentionally dropped: the export deliverable is the diagram itself, suitable for Figma, slides, social cards, or blog images.

The SVG-only export keeps the source `<title>` and `<desc>` with the diagram. Their per-diagram and per-variant prefixed IDs keep accessible names unique when several figures share a page.

Inlining several exported SVGs in one host document also requires namespaced `<defs>` IDs (markers, patterns, gradients, filters, clip paths, masks, symbols). The export procedure prefixes those IDs with the source file slug and rewrites matching `url(#…)` / `href="#…"` references, so a light figure next to its `-dark` twin does not silently share arrowheads. The accessible-name guarantee alone is not enough.

**Themes.** A light or dark source exports in that palette. An auto-theme source (`theme="auto"`, one file that follows the viewer) exports one SVG whose dark palette stays inside `@media (prefers-color-scheme: dark)`, so the SVG follows the viewer too. A PNG is a raster and cannot follow the viewer: it captures light by default, and the PNG procedure below takes `dark` to capture the dark palette.

If the user explicitly asks for "a screenshot of the whole page including the cards", that's a different request — fall back to a normal full-page screenshot via the user's OS or browser.

## SVG export procedure

**Prefer the packaged helper.** From this skill's directory run:

```
python3 scripts/export_svg.py <html-file> [<out.svg>] [--system-fonts]
```

`--system-fonts` skips the Google Fonts `@import` (step 5) so the SVG makes no network request; use it when the skin's font source is `system` (see [style-guide.md § Font source](style-guide.md#font-source)). The diagram CSS still carries over.

That script is the source of truth for the transform below (CSS carry-forward, defs ID namespacing, rgba normalization, and the class-without-style gate). Reimplement only when the helper is unavailable; keep the behaviour identical.

### Manual algorithm (what the helper does)

1. Read the source HTML file.
2. Extract the **first** `<svg ...>...</svg>` block. Use a multiline regex anchored on `<svg` and `</svg>`. Most generated diagrams have only one SVG; if there are multiple, the first is the diagram (gallery files are an exception — see *Edge cases*).
3. Make it standalone:
   - Ensure the opening tag has `xmlns="http://www.w3.org/2000/svg"`. Add it if missing.
   - Refuse a comment that a browser closes early (`<!-->`, `<!--->`, or one containing `--!>`): the markup after it is live in the page, so rewriting it as an XML comment would hide content. Ask the user to fix it in the source.
   - Ensure a `viewBox` is present. The skill's templates always include one; warn the user if absent rather than guessing.
   - Preserve `role="img"`, `aria-labelledby`, and the first-child `<title>` / `<desc>` exactly as authored.
   - Rewrite HTML-only attribute syntax as XML: a valueless attribute (`<g data-motion-item>`) becomes `data-motion-item=""`, and an unquoted value gets double quotes. Known named HTML character references in labels and attributes become equivalent XML-safe text (for example, `&nbsp;` becomes a nonbreaking space). HTML's legacy names such as `&copy` and `&nbsp` also decode without the semicolon, except inside an attribute value when the next character is a letter, digit, or `=`, as browsers do. Decode once and escape XML delimiters; already escaped references remain escaped. Comments, CDATA and raw style/script content stay as written; style/script opening-tag attributes follow the same reference conversion as other attributes.
   - Set `id="<slug>-root"` on the opening `<svg>` tag, where `<slug>` is the source basename without extension (e.g. `example-loop.html` → `example-loop`). This ID scopes carried CSS so several inlined figures do not leak rules into each other. When replacing an existing SVG root ID, retarget whole CSS ID tokens for that root in the carried CSS, including escaped identifier spellings; compound selectors such as `.diagram#original` remain bound to the root without adding another ancestor. Descendant IDs and quoted selector values remain unchanged; an unescaped dot belongs to a class selector, not to the ID token.
4. **Carry page CSS into the SVG.** Class-styled diagrams (the loop family, process, medallion, data-flow, and others) declare fills and type in the page `<style>` block — `.station`, `.hub`, `.node-name`, and so on. Extracting the bare `<svg>` without those rules yields black boxes. Copy the page's diagram rules into a `<style>` inside `<defs>`, then:
   - Strip CSS comments first, so a comment in front of a rule does not become part of its selector. Comment markers inside quoted strings (`content: "/* x */"`) are text and stay.
   - Re-scope `:root { … }` custom properties onto `#<slug>-root` so the figure keeps its own tokens.
   - Start selectors that begin at the `<svg>` element at the root instead: `svg .zone` becomes `#<slug>-root .zone` and `svg text` becomes `#<slug>-root text`. The exported root element is the `<svg>` itself, so `#<slug>-root svg .zone` would match nothing.
   - Prefix every other kept selector with `#<slug>-root ` (e.g. `.station` → `#example-loop-root .station`).
   - **Drop** page chrome: `*`, `html`, `body`, `main`, `h1`/`h2`/`h3`, `p`, `.frame`, `.eyebrow`, `.summary`, `.card(s)`, `.footer`, `.header`, and the bare `svg { min-width: … }` layout rule. Only the bare `svg` selector is layout; `svg .zone` and `svg text` are diagram rules (see above). Those must not follow a fragment.
   - Carry `color` and `font-family` from the dropped `body` rule onto `#<slug>-root`. SVG content inherits both: `stroke="currentColor"` reads `color`, and text without its own font rule reads `font-family`.
   - **XML-escape** the carried CSS text (`&` → `&amp;`, `<` → `&lt;`) before inserting it into the SVG. Rule bodies can contain XML-sensitive characters (e.g. `content: "R&D"`); a bare `&` makes the standalone file fail to parse.
5. Inject Google Fonts `@import` so the SVG renders with correct typography in a browser. **XML-escape the `&` separators as `&amp;`** — a standalone `.svg` is parsed as strict XML, where a bare `&` starts an entity reference and makes the whole file fail to parse. (Don't copy the raw URL from the HTML `<link href>`; that ampersand form is only valid in HTML.) Merge into the same `<defs>` `<style>` as the carried rules (don't add a second `<defs>`). If a new `<defs>` is needed, insert it after the existing leading `<title>` and `<desc>` so the first-child accessible-title contract is preserved:
     ```svg
     <defs>
       <style>@import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400&amp;family=IBM+Plex+Sans:wght@400;500;600&amp;family=IBM+Plex+Mono:wght@400;500;600;700&amp;family=Noto+Serif:ital@0;1&amp;family=Noto+Sans+KR:wght@400;500;600&amp;family=Noto+Serif+KR:wght@400&amp;family=Noto+Sans+TC:wght@400;500;600&amp;family=Noto+Serif+TC:wght@400&amp;display=swap');
       /* …scoped diagram rules… */
       </style>
       <!-- existing markers / patterns stay here -->
     </defs>
     ```
6. **Namespace `<defs>` IDs.** Prefix every referenceable defs ID — on `marker`, `pattern`, `linearGradient`, `radialGradient`, `filter`, `clipPath`, `mask`, and `symbol` — with `<slug>-`, and rewrite matching `url(#…)` and `href="#…"` / `xlink:href="#…"` references. Preserve URL quotes and match fragment IDs case-sensitively (the CSS `url` keyword remains case-insensitive). Rewrite **longest-id-first** so `arrow-accent` is not clipped by a shorter `arrow` rule. Quoted local URLs (`url("#arrow")`, `url('#arrow')`, including XML-escaped quotes in attributes) follow the same rewrite as unquoted URLs. Unrelated fragment IDs and non-local URLs remain unchanged. Example: `id="arrow"` in `example-loop.html` becomes `id="example-loop-arrow"` with `marker-end="url(#example-loop-arrow)"`.
7. Normalize colors for strict SVG 1.1 consumers. This design system's tokens are authored as `rgba(...)` (see `style-guide.md`) and render correctly wherever colors are read as CSS — browsers, Figma, Illustrator. PowerPoint's SVG importer does not: it treats `rgba(...)` and `transparent` as unrecognized and paints them **opaque black**, turning a barely-there tint into a solid block that swallows the label inside it. The transform is lossless (every replacement renders identically to the original in a browser), so apply it to presentation attributes before writing the file:

   ```python
   import re

   svg = re.sub(
       r'(fill|stroke)="rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d*\.?\d+)\s*\)"',
       lambda m: '{0}="#{1:02x}{2:02x}{3:02x}" {0}-opacity="{4}"'.format(
           m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5)
       ),
       svg,
   )
   svg = re.sub(r'(fill|stroke)="transparent"', r'\1="none"', svg)
   ```

   The `\s*` around each channel tolerates a spaced `rgba(27, 39, 51, 0.03)` as well as the compact `rgba(27,39,51,0.03)` the templates normally use; `\d*\.?\d+` accepts an alpha value with or without a leading zero (both `0.03` and `.03` appear in shipped tokens). Matching is scoped to the `fill="..."` / `stroke="..."` presentation attribute. Class-styled diagrams may still carry `rgba(...)` inside the embedded `<style>` block via custom properties (e.g. `--accent-tint`); that form is correct in browsers and in Figma/Illustrator, and is out of scope for this presentation-attribute pass. (A brand's onboarded palette in `style-guide.md` could in principle add a third notation such as `hsl()`; none exists in any shipped token today, so this pass doesn't handle it — extend the regex if one is ever introduced.)
8. **Gate:** if the exported SVG still contains `class=` but no diagram CSS rules, stop and fix the CSS carry step — that fragment will render as black boxes. A fonts-only `<style>` (Google Fonts `@import` with no rules) does **not** satisfy the gate.
9. Prepend `<?xml version="1.0" encoding="UTF-8"?>\n` so the file is well-formed XML.
10. Write to `<basename>.svg` next to the source (e.g. `example-architecture.html` → `example-architecture.svg`). Honour an explicit output path if the user provides one.

### Caveat to surface to the user

Tools that don't fetch remote fonts at import time (offline Illustrator, some Figma import paths, older SVG viewers) will substitute typography. The SVG renders correctly in any modern browser. For pixel-perfect portability, recommend the PNG export.

## PNG export procedure

Render **the original HTML** (not the extracted SVG) and screenshot only the `<svg>` element's bounding box. This keeps font loading reliable (already wired in the source HTML) while satisfying the "diagram only" rule. The PNG always has a **transparent background** (`omit_background=True`) so it can be placed on any slide or doc colour without a white halo. For motion-enabled HTML, append `?motion=static`, await `document.fonts.ready`, and assert the motion root has `data-frame="static"` before capture; never export at an arbitrary wall-clock delay.

### Detection

Before running anything, verify Playwright is installed in the Python interpreter
you will use for the export. Try:

```
python3 -c "import playwright"
```

If that fails, try `python -c "import playwright"` (the usual command on
Windows). Use whichever interpreter passes the import for the rasterization
command below. If both imports fail, surface this exact instruction to the user
and stop:

> Playwright is not available. PNG export requires an approved Playwright
> installation and a compatible browser to be provisioned by the host
> environment; the skill never installs runtime dependencies automatically.
> Then ask me to export again.

Don't auto-install. The user asked for one feature, not a system change.

### Rasterize

Write the snippet below to a temp file and run it with the interpreter that
passed detection: `python3 <tmp.py> <src.html> <out.png> [scale] [light|dark]` or
`python <tmp.py> <src.html> <out.png> [scale] [light|dark]`:

```python
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
import sys, pathlib

src, out = sys.argv[1], sys.argv[2]
scale = int(sys.argv[3]) if len(sys.argv) > 3 else 2
scheme = sys.argv[4] if len(sys.argv) > 4 else "light"
if scheme not in ("light", "dark"):
    raise SystemExit("color scheme must be 'light' or 'dark'")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(device_scale_factor=scale, color_scheme=scheme)
    page.goto(pathlib.Path(src).resolve().as_uri() + "?motion=static", wait_until="domcontentloaded")
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except PlaywrightTimeoutError:
        # proxied networks may stall webfont subrequests past any deadline;
        # cancel the outstanding load so the capture below can't block on it again
        page.evaluate("window.stop()")
        page.wait_for_timeout(4000)
        print("warning: webfont request stalled - captured with fallback typography; the PNG may not match the intended fonts", file=sys.stderr)
    page.evaluate("document.fonts.ready")
    if not page.locator("[data-motion-root]").evaluate_all(
        "roots => roots.every(root => root.dataset.frame === 'static')"
    ):
        raise RuntimeError("motion export requires a complete static frame")
    svg = page.locator("svg").first
    # Release every clipping ancestor (local scroller, overflow:hidden chrome)
    # so an SVG wider than its frame is captured whole.
    svg.evaluate("el => { for (let a = el.parentElement; a; a = a.parentElement) a.style.setProperty('overflow', 'visible', 'important'); }")
    svg.screenshot(path=out, omit_background=True)
    browser.close()
```

If the `networkidle` wait times out (a stalled font or stylesheet behind a proxy), the snippet cancels the outstanding load with `window.stop()` and captures with fallback typography, printing a warning to stderr — pass that warning on to the user. Any other error propagates and fails the export normally. The URL requests the complete static motion frame, waits for font readiness, and rejects a motion root that has not reached `data-frame="static"`; ordinary script-free diagrams need no motion root.

Default `device_scale_factor=2` for crisp output. Accept `1` for compact assets or `3` for print/retina hero use, passed as a third CLI arg. The fourth arg picks the color scheme the page renders in: `light` (default) or `dark`. It only changes an auto-theme source; a light or dark source renders in its own palette either way. For both palettes of an auto-theme diagram, export twice, to `<name>.png` and `<name>-dark.png`.

The overflow release matters for the wide presets. `min-width` equals the viewBox width (see [`output-spec.md`](output-spec.md)), so a `doc-wide` or `slide-16x9` SVG is 1280px inside a 1200px frame, and its `.diagram-container` scroller clips the last 80px on screen. The screenshot covers the SVG's box but not what an ancestor clipped, so without the release the PNG comes out full size with a blank right edge. This is the screen-side counterpart of the templates' `@media print` rule.

### Output naming

`example-architecture.html` → `example-architecture.png`, written next to the source. Honour explicit user-provided paths. The rasterizer encodes the absolute source path as a file URI, so literal `#` and `%` characters in filenames remain filename content.

## PDF export procedure

A vector PDF of the diagram only: Chromium prints the original HTML, text stays text, and the web fonts the source loads are embedded. From this skill's directory:

```
python3 scripts/export_pdf.py <diagram.html> [<out.pdf>] [--scheme light|dark]
```

The page is exactly the `viewBox` (1 CSS px = 0.75 pt), with no margins; the page ground stays painted, so `--scheme dark` of an auto-theme source keeps its dark paper. Default output is `<name>.pdf`, or `<name>-dark.pdf` with `--scheme dark`. It needs Playwright, detected as in § PNG export procedure: without it the script prints the same install instruction and exits 2. Surface that verbatim; never install. It applies the PNG snippet's stalled-font fallback and static motion frame rules, and refuses the gallery and files without an `<svg>` `viewBox`.

## PPTX export procedure

A deck with one slide per diagram. Export each diagram to SVG **and** PNG first (PowerPoint shows the SVG and needs the PNG as its fallback), then:

```
python3 scripts/export_pptx.py <out.pptx> <a.svg> [<b.svg> ...] [--slide 16x9|4x3] [--background RRGGBB]
```

Each SVG's PNG is found by name (`a.svg` → `a.png`). The picture is centred and fitted inside a 5% margin at the `viewBox` aspect; the SVG `<title>` goes in the speaker notes and, with `<desc>`, in the alt text. Use `--background` with the skin's paper colour for a dark-palette export, since the PNG is transparent. The writer uses only the standard library (no python-pptx, no Playwright of its own) and errors exit 2 with one line. For a deck that should be built in a slide tool instead, hand over the SVGs.

## Carousel export procedure

A social carousel: one PNG per slide at a social preset, and optionally one multi-page PDF (the format LinkedIn document carousels take). From this skill's directory:

```
python3 scripts/export_carousel.py <a.html> [<b.html> ...] [--preset social-square|social-portrait|social-story|video-thumbnail|social-og]
                                   [--out-dir DIR] [--pdf [FILE]] [--scale 2] [--scheme light|dark] [--background RRGGBB]
```

Slides come from, in order of preference: several input files, one slide each, each shown complete; or one diagram with step markers (`data-motion-item data-step="N"`, see [`animation.md`](animation.md)), where slide k shows steps 1..k and the last slide shows everything. Any other input stops with exit 2 and a message; it never guesses a split. At most 20 slides.

Each diagram is scaled to fit inside the preset's margins (40px, 64px for `social-og`, plus the 250px top and bottom story reserve), centred and never cropped, on the page's own paper colour (`--background` overrides). A diagram whose aspect does not suit the preset gets a warning when it would fill under 40% of the frame; redraw it at that preset instead. Default preset is `social-square`; PNGs are `<name>-01.png`, `<name>-02.png`, ... in `<name>-carousel/` at `preset × --scale` (2160×2160 for the default). `--pdf` adds `<name>.pdf` there, one page per slide, built from the slide PNGs. It needs Playwright, detected as in § PNG export procedure; without it the script prints the install instruction and exits 2. Surface that verbatim; never install. Pages load with `?motion=static` and the same stalled-font fallback as PDF export, and the input is only rendered, never evaluated.

## Mermaid and draw.io export procedure

Editable source instead of a picture, for a README that renders Mermaid or a team that maintains diagrams in draw.io. No Playwright; from this skill's directory:

```
python3 scripts/export_mermaid.py <diagram.html> [--out <file.mmd>] [--markdown]
python3 scripts/export_drawio.py <diagram.html> [--out <file.drawio>]
```

Both read the drawn structure back with `scripts/svg_model.py`: boxes holding text are nodes, boxes holding boxes are zones, arrows attached to boxes are edges, text on a connector is its label. Dashed vertical lifelines hanging from boxes make it a sequence: participants, messages in order, `alt`/`loop`/`opt`/`par`/`critical`/`break` frames with their `else` guards, and notes.

| | Mermaid | draw.io |
|---|---|---|
| Output | `flowchart` (zones as subgraphs) or `sequenceDiagram`; default stdout, `--markdown` wraps it in a fence | uncompressed `.drawio` XML, default `<name>.drawio`; diffs cleanly in git |
| Layout | Mermaid's own; positions are not kept | kept: every node, zone, bend and label where Inkline drew it, in its colors and fonts |
| Styling | one `classDef` per fill/stroke pair | native shapes (rounded, stadium, rhombus, ellipse, UML lifeline, frame, note) |

What cannot be expressed (the legend, free annotations, rotated or skewed groups, chart marks) is listed on stderr as `not exported: …`; relay it. Charts, timelines, maps and other diagrams without node-and-connector structure exit 2 with one line; export those as SVG or PNG. Labels are untrusted text: Mermaid output escapes them with Mermaid's entity codes (`#quot;`, `#lt;`, `#59;` …) so no label can end a string, open a comment or add a statement; draw.io output HTML-escapes them for `html=1` labels. Inputs that declare XML entities are refused.

Re-importing either file with `/inkline:import-mermaid` or `/inkline:import-drawio` returns the same nodes, zones, edges and labels (`scripts/test-export-mermaid-drawio.py` checks this on the shipped examples).

## Alt text and text equivalent

An exported image needs its words too. `python3 scripts/alt_text.py <diagram.html|.svg> [--json | --markdown]` prints the short `alt` (125 characters at most: the `<title>`, plus the type the `<desc>` names), the `<desc>`, and a structured text equivalent read back with `svg_model.py`: groups and members, then `A → B (label)` connections, or numbered sequence messages, capped at 40 lines with a `+N more` note. Charts and maps have no nodes and connectors, so they get alt and description only. `--markdown` emits a collapsible `<details>` block for a README; every label is escaped and nothing is rendered. Pass the `alt` on when handing over an image; `embed_snippet.py` already does.

## Sizing the export

The PNG's pixel dimensions are the SVG's `viewBox` × `device_scale_factor`. So the size decision was already made when the diagram was drawn — see [`output-spec.md` §2](output-spec.md) for the presets. Export only picks the multiplier.

| Destination | Scale | Result from a 1280×720 `viewBox` |
|---|---|---|
| Docs, README, wiki | 2 | 2560×1440 |
| Slide deck (projected) | 2 | 2560×1440 |
| Print / PDF handout | 3, or `export_pdf.py` for vector | 3840×2160 |
| Inline thumbnail, email | 1 | 1280×720 |

### Hitting an exact pixel size

When the user needs specific dimensions (an OG card at exactly 1200×630, a slide image at 1920×1080), compute the scale factor instead of guessing — Playwright accepts fractional values:

```
scale = target_width / viewBox_width
```

A 960-wide `viewBox` at a 1200px target is `scale=1.25`. Two rules:

- **Never scale below 1** to hit a small target — that soft-focuses the type. Redraw at a smaller preset instead.
- **Never scale past 4** — beyond that you're upscaling a layout that was designed for a smaller canvas; redraw at `slide-16x9` or a print preset.

If the target aspect ratio doesn't match the `viewBox` aspect ratio, say so and offer to redraw at the matching preset. Padding or cropping a finished diagram to fit a frame is not an export operation — it breaks the 40px safe margin.

## Edge cases

- **Source is `assets/index.html`** (the gallery, multiple SVGs in one file): refuse the export and ask the user which specific diagram file they meant. Don't guess.
- **No `<svg>` block found**: the source isn't a diagram file. Tell the user; don't write anything.
- **Surrounding HTML matters to the user**: they want cards/header in the image. Tell them this skill exports diagrams only, and recommend a browser-based full-page screenshot (or a separate PDF print).
- **Source is missing fonts at runtime**: Playwright will substitute, the screenshot will look off. Check that the source HTML has the `<link href="...fonts.googleapis.com...">` tag in `<head>`. If absent, the file isn't from a current template — fix the source rather than working around it in export.

## What this command never does

- Modifies the source HTML.
- Adds export buttons or `<script>` tags. Static diagrams remain script-free; an already motion-enabled source may retain the scoped controller from [`animation.md`](animation.md), but export never injects another controller.
- Auto-emits `.svg`, `.png`, `.mmd` or `.drawio` alongside HTML generation. Manual on every call.
- Embeds an HTML wrapper (cards, headers) into the SVG via `foreignObject`. Too fragile across renderers.
